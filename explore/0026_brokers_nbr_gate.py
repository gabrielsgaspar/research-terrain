"""Gate for idea 0026: treated towns left after the neighbour drop, and the pre-period placebo.

Idea 0026 (`research/ideas/0026-brokers-neighbours.md`, "Design"), campaign
`research/campaigns/0027-brokers-neighbours/campaign.md` step s1 (its run is step s2), decisions
0001, 0003 and 0011 (national exploration half). On the exploration half it drops towns that border
a town with an earlier SAMU unit and counts the treated towns left (k1), fits the main
specification on pre-period cycles only with a false treatment one cycle before the unit (the
placebo, k3), and computes the power of that fit (k2). A neighbour's SAMU years are a treatment-side
fact (decision 0003) and are read for neighbours of either half; no outcome of a town outside the
exploration half is read. No cycle at or after a stack's G is read. The 0021 scripts are loaded, not
copied, and the name rule is `terrain.servicenames` through them. Only counts and estimates are
written. Nothing here is a finding.
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import polars as pl

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.storage import GCSStore

REPO = Path(__file__).resolve().parents[1]


def _load_script(name: str, file: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, REPO / "explore" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


main_run = _load_script("brokers_nbr_gate_main", "0021_brokers_main.py")
gate = main_run.gate

COUNCIL = main_run.COUNCIL
COHORT_OF = main_run.COHORT_OF
LAST_CYCLE = main_run.LAST_CYCLE
Z_MDE = main_run.Z_MDE
MDE_NONE = main_run.MDE_NONE
PRE_YEARS = tuple(range(2004, 2024, 4))  # councillor cycles read: 2004-2020
PRE_TIMES = {"e_m12": -12, "e_m8": -8, "e_m4": -4}
NBR_YEARS = range(2005, 2025)
SAMU_COLUMNS = gate.SAMU_COLUMNS
NEIGHBOUR_COLUMNS = ["cd_ibge", "cd_ibge_neighbour"]
PLACEBO = "placebo_post"
TREND = "trend_treated"
P_LEVEL = 0.05


# --- Reading


def load_all(
    read: Callable[[str, list[str]], pl.DataFrame], half: frozenset[str]
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Candidacies restricted to the half (`gate.load`) and the whole SAMU panel, unrestricted.

    SAMU is a treatment-side fact (decision 0003): a neighbour in the other half still counts.
    """
    seen: dict[str, pl.DataFrame] = {}

    def spy(name: str, columns: list[str]) -> pl.DataFrame:
        frame = read(name, columns)
        if name == "samu_panel":
            seen["samu"] = frame
        return frame

    cands, _ = gate.load(spy, half)
    return cands, seen["samu"]


# --- Town-cycle claims


def claims_panel(cands: pl.DataFrame) -> pl.DataFrame:
    """Per town and cycle (2004-2020): `share_health`, `share_other`, `diff`.

    Councillors, main election, one row per candidacy key. No row for a town-cycle without a
    councillor candidacy.
    """
    rows = gate.candidacies(cands).filter(
        (pl.col("cd_cargo") == COUNCIL) & pl.col("ano_eleicao").is_in(PRE_YEARS)
    )
    joined = gate.classify_rows(rows).select(
        "cd_ibge", pl.col("year").cast(pl.Int64).alias("cycle"), "health", "other"
    )
    return (
        joined.group_by("cd_ibge", "cycle")
        .agg(
            pl.len().alias("n"),
            pl.col("health").sum().alias("h"),
            pl.col("other").sum().alias("o"),
        )
        .select(
            "cd_ibge",
            "cycle",
            (pl.col("h") / pl.col("n")).alias("share_health"),
            (pl.col("o") / pl.col("n")).alias("share_other"),
        )
        .with_columns((pl.col("share_health") - pl.col("share_other")).alias("diff"))
    )


# --- Neighbour drop


def neighbour_first(samu: pl.DataFrame, nbrs: pl.DataFrame) -> pl.DataFrame:
    """`nbr_first` per town with a neighbour row: smallest year (2005-2024) of a unit in any
    neighbour; null if none ever. A town with no neighbour row is not in the output."""
    first = (
        samu.filter(pl.col("year").is_in(NBR_YEARS) & (pl.col("n_mobile_urgency") > 0))
        .group_by("cd_ibge")
        .agg(pl.col("year").min().cast(pl.Int64).alias("nbr_first"))
        .rename({"cd_ibge": "cd_ibge_neighbour"})
    )
    return (
        nbrs.select("cd_ibge", "cd_ibge_neighbour")
        .join(first, on="cd_ibge_neighbour", how="left")
        .group_by("cd_ibge")
        .agg(pl.col("nbr_first").min())
    )


def membership(treat: pl.DataFrame, nbr: pl.DataFrame) -> pl.DataFrame:
    """One row per town and stack G: `treated`, and `kept` after the neighbour drop.

    Treated (cohort G): kept when `nbr_first` is null or >= its own `first`. Control (not early;
    cohort null or after the window's last cycle): kept when `nbr_first` is null or
    >= min(G+4, 2024).
    """
    base = treat.join(nbr, on="cd_ibge", how="left")
    frames = []
    for g in COHORT_OF:
        last = min(g + 4, LAST_CYCLE)
        treated = base.filter(pl.col("cohort") == g).with_columns(
            pl.lit(1).alias("treated"),
            (pl.col("nbr_first").is_null() | (pl.col("nbr_first") >= pl.col("first"))).alias(
                "kept"
            ),
        )
        controls = base.filter(
            ~pl.col("early") & (pl.col("cohort").is_null() | (pl.col("cohort") > last))
        ).with_columns(
            pl.lit(0).alias("treated"),
            (pl.col("nbr_first").is_null() | (pl.col("nbr_first") >= last)).alias("kept"),
        )
        frames.append(
            pl.concat([treated, controls], how="vertical_relaxed").select(
                "cd_ibge",
                pl.lit(g).cast(pl.Int64).alias("stack"),
                pl.col("treated").cast(pl.Int64),
                "kept",
            )
        )
    return pl.concat(frames)


# --- Pre-period stacks


def pre_stacks(panel: pl.DataFrame, members: pl.DataFrame) -> pl.DataFrame:
    """Kept towns, cycles G-12 to G-4 only, with `e`, `placebo_post` and `trend_treated`."""
    kept = members.filter(pl.col("kept")).select("cd_ibge", "stack", "treated")
    frame = (
        panel.join(kept, on="cd_ibge", how="inner")
        .with_columns((pl.col("cycle") - pl.col("stack")).alias("e"))
        .filter(pl.col("e").is_in(list(PRE_TIMES.values())))
    )
    return frame.with_columns(
        (pl.col("treated") * (pl.col("e") == -4).cast(pl.Int64)).alias(PLACEBO),
        (pl.col("treated") * pl.col("e") / 4).cast(pl.Float64).alias(TREND),
    )


# --- Placebo, power and rule


def power(baseline: float, se_placebo: float | None) -> dict[str, Any]:
    """`mde_level` = 2.8 x se; `mde_share` = level / baseline (99 if no baseline or se)."""
    se = main_run._finite(se_placebo)
    level = None if se is None else Z_MDE * se
    share = MDE_NONE if baseline == 0 or level is None else level / baseline
    return {
        "baseline_share_health": baseline,
        "se_placebo": se,
        "mde_level": level,
        "mde_share": share,
    }


def placebo_rule(fit_: dict[str, Any], mde_level: float | None) -> dict[str, Any]:
    """`fail` is 1 when |coef| > mde_level and p < 0.05; 0 when there is no finite coef."""
    coef, p = main_run._finite(fit_["coef"]), main_run._finite(fit_["p"])
    abs_coef = None if coef is None else abs(coef)
    fail = int(
        abs_coef is not None
        and p is not None
        and mde_level is not None
        and abs_coef > mde_level
        and p < P_LEVEL
    )
    return {"fail": fail, "abs_coef": abs_coef, "p": p}


def _cells(stacked: pl.DataFrame) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for g in COHORT_OF:
        sub = stacked.filter(pl.col("stack") == g)
        out[str(g)] = {
            name: {
                kind: sub.filter((pl.col("e") == k) & (pl.col("treated") == flag))[
                    "cd_ibge"
                ].n_unique()
                for kind, flag in (("treated", 1), ("control", 0))
            }
            for name, k in PRE_TIMES.items()
        }
    return out


# --- Results


def build_results(
    cands: pl.DataFrame,
    samu: pl.DataFrame,
    nbrs: pl.DataFrame,
    half: frozenset[str],
) -> dict[str, Any]:
    """Nested dicts, so a kill rule's dotted path (`k1.towns_treated_clean`) resolves."""
    treat = restrict(main_run.treatment(samu), half)
    nbrs_half = restrict(nbrs, half)  # the neighbour side is not restricted: SAMU only
    members = membership(treat, neighbour_first(samu, nbrs_half))
    stacked = pre_stacks(claims_panel(cands), members)

    fits = main_run.fit(stacked, "diff", [PLACEBO, TREND])
    placebo_fit, trend_fit = fits[PLACEBO], fits[TREND]
    estimates: dict[str, Any] = {
        "placebo": {"diff": placebo_fit},
        "trend": {"diff": {k: trend_fit[k] for k in ("coef", "se", "p")}},
    }
    estimates["finite"] = main_run.finite_all(estimates)

    at_m4 = stacked.filter((pl.col("treated") == 1) & (pl.col("e") == -4))
    baseline = float(at_m4["share_health"].mean() or 0.0) if at_m4.height else 0.0
    pw = power(baseline, placebo_fit["se"])

    by_cohort: dict[str, Any] = {}
    controls: dict[str, Any] = {}
    for g in COHORT_OF:
        sub = members.filter(pl.col("stack") == g)
        t, c = sub.filter(pl.col("treated") == 1), sub.filter(pl.col("treated") == 0)
        by_cohort[str(g)] = {"all": t.height, "kept": t.filter(pl.col("kept")).height}
        controls[str(g)] = {"all": c.height, "kept": c.filter(pl.col("kept")).height}
    k1 = {
        "towns_treated_clean": sum(v["kept"] for v in by_cohort.values()),
        "towns_treated_all": sum(v["all"] for v in by_cohort.values()),
        "by_cohort": by_cohort,
    }
    sample = {
        "controls": controls,
        "no_neighbour": treat.join(nbrs_half.select("cd_ibge").unique(), on="cd_ibge", how="anti")
        .select("cd_ibge")
        .n_unique(),
        "n_clusters": placebo_fit["n_towns"],
        "n_obs": placebo_fit["n_obs"],
    }
    return {
        "k1": k1,
        "sample": sample,
        "cells": _cells(stacked),
        "estimates": estimates,
        "power": pw,
        "placebo": placebo_rule(placebo_fit, pw["mde_level"]),
    }


# --- Summary


def _f(value: float | None, digits: int = 4) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def summarize(results: dict[str, Any]) -> str:
    k1, sm, est, pw, pl_ = (results[k] for k in ("k1", "sample", "estimates", "power", "placebo"))
    fit_, trend = est["placebo"]["diff"], est["trend"]["diff"]
    lines = [
        "Gate of campaign 0027 (idea 0026) on the exploration half only. This reads only "
        "pre-period cycles (2004-2020, each stack up to e = -4), the SAMU panel 2005-2024 and the "
        "neighbour list. Nothing here is a finding. Counts and estimates only: no ballot name is "
        "written.",
        "",
        "## Treated towns before and after the neighbour drop (k1)",
        "",
        f"- Treated towns kept: {k1['towns_treated_clean']} of {k1['towns_treated_all']} "
        "(the number the rule reads is the first).",
    ]
    for g in COHORT_OF:
        b, c = k1["by_cohort"][str(g)], sm["controls"][str(g)]
        lines.append(
            f"- Stack {g}: treated {b['kept']} of {b['all']}; controls {c['kept']} of {c['all']}."
        )
    lines += [
        f"- Exploration towns with no neighbour row: {sm['no_neighbour']}.",
        "",
        "## Placebo (false treatment at e = -4) and trend",
        "",
        f"- `placebo_post`: coef {_f(fit_['coef'])}, se {_f(fit_['se'])}, p {_f(fit_['p'])}; "
        f"n_obs {sm['n_obs']}, towns {sm['n_clusters']}.",
        f"- `trend_treated`: coef {_f(trend['coef'])}, se {_f(trend['se'])}, p {_f(trend['p'])}.",
        f"- Placebo fail: {pl_['fail']} (1 when |coef| exceeds the minimum detectable effect and "
        "p < 0.05).",
        f"- All estimates finite: {est['finite']}.",
        "",
        "## Power",
        "",
        f"- Baseline share of health claims in kept treated towns at e = -4: "
        f"{_f(pw['baseline_share_health'])}.",
        f"- Standard error of the placebo: {_f(pw['se_placebo'])}; minimum detectable effect "
        f"{_f(pw['mde_level'])} (level), {_f(pw['mde_share'])} (share of the baseline; 99 means "
        "no information).",
        "",
        "Nothing here is a finding.",
    ]
    return "\n".join(lines)


# --- Entry point


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    half = exploration_municipalities(store, national=True)
    files = {
        "candidates": ("tse_candidates", r"candidates\.parquet$"),
        "municipalities": ("municipalities", r"municipalities\.parquet$"),
        "samu_panel": ("samu_panel", r"samu_panel\.parquet$"),
        "neighbours": ("municipal_neighbours", r"neighbours\.parquet$"),
    }
    with tempfile.TemporaryDirectory() as tmp:

        def read(name: str, columns: list[str]) -> pl.DataFrame:
            manifest, pattern = files[name]
            remote = gate._paths(manifest, pattern)[0]
            local = Path(tmp) / Path(remote).name
            store.download(remote, local)
            frame = pl.read_parquet(local, columns=columns)
            local.unlink()
            return frame

        cands, samu = load_all(read, half)
        nbrs = read("neighbours", NEIGHBOUR_COLUMNS)
    results = build_results(cands, samu, nbrs, half)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
