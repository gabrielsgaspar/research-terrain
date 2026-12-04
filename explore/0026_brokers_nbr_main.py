"""Main run for idea 0026: health claims after a SAMU base, without towns served from next door.

Idea 0026 (`research/ideas/0026-brokers-neighbours.md`, "Design"), campaign
`research/campaigns/0027-brokers-neighbours/campaign.md` step s3 (its run is step s4), adopted by
fork f1 (no linear trend for the treated towns), decisions 0001, 0003 and 0011 (national
exploration half). Candidacies, treatment, the neighbour first unit and the neighbour drop are read
as in `explore/0026_brokers_nbr_gate.py`, whose functions are loaded, not copied. Per town and
cycle (2004-2024) it keeps the counts of councillor candidacies whose ballot name claims a health
or another service, then fits a stacked difference-in-differences (Cengiz, Dube, Lindner and
Zipperer 2019): OLS on the shares, Poisson on the counts and on the long frame of both types (the
triple difference). Only counts and estimates are written. Nothing here is a finding.
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

import polars as pl

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.poisson import PoissonFit, fepois
from terrain.storage import GCSStore

REPO = Path(__file__).resolve().parents[1]


def _load_script(name: str, file: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, REPO / "explore" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


nbr = _load_script("brokers_nbr_main_gate", "0026_brokers_nbr_gate.py")
main_run = nbr.main_run
gate = nbr.gate

COUNCIL = main_run.COUNCIL
COHORT_OF = main_run.COHORT_OF
LAST_CYCLE = main_run.LAST_CYCLE
CELL_TIMES = main_run.CELL_TIMES
YEARS = tuple(range(2004, 2028, 4))  # councillor cycles read: 2004-2024
SHARE_OUTCOMES = ("diff", "share_health", "share_other")
COUNT_NAMES = ("health", "other", "ddd")
NEIGHBOUR_COLUMNS = nbr.NEIGHBOUR_COLUMNS
FE_TOWN, FE_CYCLE = "key_stack_town", "key_stack_cycle"
FE_TOWN_TYPE, FE_CYCLE_TYPE = "key_stack_town_type", "key_stack_cycle_type"


# --- Town-cycle counts


def count_panel(cands: pl.DataFrame) -> pl.DataFrame:
    """Per town and cycle (2004-2024): counts `n_cand`, `n_health`, `n_other`, shares and `diff`.

    Councillors, main election, one row per candidacy key. No row for a town-cycle without a
    councillor candidacy.
    """
    rows = gate.candidacies(cands).filter(
        (pl.col("cd_cargo") == COUNCIL) & pl.col("ano_eleicao").is_in(YEARS)
    )
    joined = gate.classify_rows(rows).select(
        "cd_ibge", pl.col("year").cast(pl.Int64).alias("cycle"), "health", "other"
    )
    return (
        joined.group_by("cd_ibge", "cycle")
        .agg(
            pl.len().alias("n_cand"),
            pl.col("health").sum().cast(pl.Int64).alias("n_health"),
            pl.col("other").sum().cast(pl.Int64).alias("n_other"),
        )
        .with_columns(
            (pl.col("n_health") / pl.col("n_cand")).alias("share_health"),
            (pl.col("n_other") / pl.col("n_cand")).alias("share_other"),
        )
        .with_columns((pl.col("share_health") - pl.col("share_other")).alias("diff"))
    )


# --- Stacks


def main_stacks(panel: pl.DataFrame, members: pl.DataFrame) -> pl.DataFrame:
    """Kept towns, cycles G-12 to min(G+4, 2024), with `e`, `treat_post` and the fixed-effect keys.

    No treated trend (fork f1).
    """
    kept = members.filter(pl.col("kept")).select("cd_ibge", "stack", "treated")
    frame = panel.join(kept, on="cd_ibge", how="inner").with_columns(
        (pl.col("cycle") - pl.col("stack")).alias("e")
    )
    frame = frame.filter(
        (pl.col("e") >= -12)
        & (pl.col("cycle") <= pl.min_horizontal(pl.col("stack") + 4, pl.lit(LAST_CYCLE)))
    )
    return frame.with_columns(
        (pl.col("treated") * (pl.col("e") >= 0).cast(pl.Int64)).alias("treat_post"),
        pl.format("{}_{}", pl.col("stack"), pl.col("cd_ibge")).alias(FE_TOWN),
        pl.format("{}_{}", pl.col("stack"), pl.col("cycle")).alias(FE_CYCLE),
    ).sort("stack", "cd_ibge", "cycle")


def long_frame(stacked: pl.DataFrame) -> pl.DataFrame:
    """Two rows per town, cycle and stack: type health (`h` = 1, `y` = `n_health`) and other."""
    parts = []
    for kind, column, h in (("health", "n_health", 1), ("other", "n_other", 0)):
        parts.append(
            stacked.with_columns(
                pl.lit(kind).alias("type"),
                pl.col(column).cast(pl.Float64).alias("y"),
                pl.lit(h).cast(pl.Int64).alias("h"),
            )
        )
    out = pl.concat(parts, how="vertical_relaxed").with_columns(
        (pl.col("treat_post") * pl.col("h")).alias("treat_post_h")
    )
    return out.with_columns(
        pl.format("{}_{}", pl.col(FE_TOWN), pl.col("type")).alias(FE_TOWN_TYPE),
        pl.format("{}_{}", pl.col(FE_CYCLE), pl.col("type")).alias(FE_CYCLE_TYPE),
    ).sort("stack", "cd_ibge", "cycle", "type")


# --- Fits


def _count_fit(
    frame: pl.DataFrame, y: str, regs: list[str], coef: str, fe: list[str]
) -> PoissonFit:
    return fepois(frame, y=y, x=regs, fe=fe, coef=coef, cluster="cd_ibge")


def _count_entry(fit_: PoissonFit) -> dict[str, Any]:
    return {
        "coef": main_run._finite(fit_.b),
        "se": main_run._finite(fit_.se),
        "p": main_run._finite(fit_.p),
        "n_obs": fit_.n_obs,
    }


def _att_entry(fit_: dict[str, Any]) -> dict[str, Any]:
    return {k: fit_[k] for k in ("coef", "se", "p", "n_obs", "n_towns")}


def count_fits(stacked: pl.DataFrame) -> dict[str, PoissonFit]:
    """Poisson fits through `terrain.poisson.fepois`: health, other, and the triple difference."""
    fe = [FE_TOWN, FE_CYCLE]
    fits = {
        "health": _count_fit(stacked, "n_health", ["treat_post"], "treat_post", fe),
        "other": _count_fit(stacked, "n_other", ["treat_post"], "treat_post", fe),
    }
    fits["ddd"] = _count_fit(
        long_frame(stacked),
        "y",
        ["treat_post", "treat_post_h"],
        "treat_post_h",
        [FE_TOWN_TYPE, FE_CYCLE_TYPE],
    )
    return fits


# --- Results


def _pre(stacked: pl.DataFrame) -> pl.DataFrame:
    """Treated towns at e = -4, one row per town and stack."""
    return stacked.filter((pl.col("treated") == 1) & (pl.col("e") == -4))


def _mean(frame: pl.DataFrame, column: str) -> float:
    return float(frame[column].mean() or 0.0) if frame.height else 0.0


def build_results(
    cands: pl.DataFrame,
    samu: pl.DataFrame,
    nbrs: pl.DataFrame,
    half: frozenset[str],
) -> dict[str, Any]:
    """Nested dicts, so a kill rule's dotted path (`power.mde_share`) resolves."""
    treat = restrict(main_run.treatment(samu), half)
    nbrs_half = restrict(nbrs, half)  # the neighbour side is not restricted: SAMU only
    members = nbr.membership(treat, nbr.neighbour_first(samu, nbrs_half))
    stacked = main_stacks(count_panel(cands), members)

    att = {y: main_run.fit(stacked, y, ["treat_post"])["treat_post"] for y in SHARE_OUTCOMES}
    first_2012 = treat.filter(pl.col("first") == 2012).select("cd_ibge")
    att_no2012 = main_run.fit(
        stacked.join(first_2012, on="cd_ibge", how="anti"), "diff", ["treat_post"]
    )
    counts = count_fits(stacked)
    estimates: dict[str, Any] = {
        "att": {y: _att_entry(att[y]) for y in SHARE_OUTCOMES},
        "count": {name: _count_entry(counts[name]) for name in COUNT_NAMES},
        "att_no2012": {"diff": _att_entry(att_no2012["treat_post"])},
    }
    estimates["finite"] = main_run.finite_all(estimates)

    pre = _pre(stacked)
    baseline = _mean(pre, "share_health")
    pw = main_run.power(baseline, att["diff"]["se"])
    pw["baseline_n_health"] = _mean(pre, "n_health")

    sample: dict[str, Any] = {"controls": {}}
    for g in COHORT_OF:
        sub = members.filter((pl.col("stack") == g) & pl.col("kept"))
        sample[f"cohort_{g}"] = sub.filter(pl.col("treated") == 1).height
        sample["controls"][str(g)] = sub.filter(pl.col("treated") == 0).height
    sample["n_clusters"] = att["diff"]["n_towns"]

    return {
        "estimates": estimates,
        "count_fit": {name: counts[name].path for name in COUNT_NAMES},
        "power": pw,
        "sample": sample,
        "cells": main_run._cells(stacked),
        "means": {
            "pre": {
                "share_health": baseline,
                "share_other": _mean(pre, "share_other"),
                "n_health": pw["baseline_n_health"],
                "n_other": _mean(pre, "n_other"),
            }
        },
    }


# --- Summary


def _f(value: float | None, digits: int = 4) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def _line(label: str, fit_: dict[str, Any]) -> str:
    return f"- {label}: coef {_f(fit_['coef'])}, se {_f(fit_['se'])}, p {_f(fit_['p'])}"


def summarize(results: dict[str, Any]) -> str:
    est, pw, sm, means = (results[k] for k in ("estimates", "power", "sample", "means"))
    att, cnt, paths = est["att"], est["count"], results["count_fit"]
    lines = [
        "Main run of campaign 0027 (idea 0026), fork f1 (no treated trend), on the exploration "
        "half only. Stacked difference-in-differences of the share, and of the count, of "
        "councillor candidacies whose ballot name claims a health service, after the first SAMU "
        "unit is based in town, without the towns served from a neighbour's earlier base. Claims "
        "of other services in the same town and cycle are the within-town control. Counts and "
        "estimates only: no ballot name is written.",
        "",
        "## Main estimate (ATT on `diff` = share health minus share other)",
        "",
        _line("`diff`", att["diff"]) + f", n_obs {att['diff']['n_obs']}, "
        f"towns {att['diff']['n_towns']}",
        "",
        "## Separate ATTs (shares of candidacies)",
        "",
        _line("`share_health`", att["share_health"]),
        _line("`share_other`", att["share_other"]),
        "",
        "## Count fits (Poisson, `terrain.poisson.fepois`)",
        "",
        _line("health count", cnt["health"]) + f", n_obs {cnt['health']['n_obs']}, "
        f"fitted by `{paths['health']}`",
        _line("other count", cnt["other"]) + f", n_obs {cnt['other']['n_obs']}, "
        f"fitted by `{paths['other']}`",
        _line("triple difference (`treat_post_h`)", cnt["ddd"]) + f", n_obs {cnt['ddd']['n_obs']}, "
        f"fitted by `{paths['ddd']}`",
        "",
        "## Check without the towns first treated in 2012",
        "",
        "SAMU vehicles entered CNES in a wave in 2012 (`data/contracts/samu_panel.md`, "
        '"Known limits").',
        "",
        _line("`diff`", est["att_no2012"]["diff"])
        + f", n_obs {est['att_no2012']['diff']['n_obs']}, "
        f"towns {est['att_no2012']['diff']['n_towns']}",
        "",
        "## Power and sample",
        "",
        f"- Baseline share of health claims in kept treated towns at e = -4: "
        f"{_f(pw['baseline_share_health'])} (mean count {_f(pw['baseline_n_health'])}).",
        f"- Standard error of the main ATT: {_f(pw['se_diff'])}; minimum detectable effect "
        f"{_f(pw['mde_level'])} (level), {_f(pw['mde_share'])} (share of the baseline; 99 means "
        "no information).",
        f"- Kept treated towns: cohort 2016 {sm['cohort_2016']}, 2020 {sm['cohort_2020']}, 2024 "
        f"{sm['cohort_2024']}; clusters in the main fit {sm['n_clusters']}.",
        f"- Mean share at e = -4, treated towns: health {_f(means['pre']['share_health'])}, "
        f"other {_f(means['pre']['share_other'])}.",
        f"- All estimates finite: {est['finite']}.",
        "",
        "## Limits",
        "",
        "- Only the first ring of neighbours is dropped.",
        "- The kept towns are not all towns.",
        "- There are three pre-period points.",
        "- A ballot name is a public claim, not the practice.",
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

        cands, samu = nbr.load_all(read, half)
        nbrs = read("neighbours", NEIGHBOUR_COLUMNS)
    results = build_results(cands, samu, nbrs, half)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
