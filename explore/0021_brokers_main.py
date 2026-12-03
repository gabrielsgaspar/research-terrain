"""Main run for idea 0021: health-service ballot names after a SAMU base (campaign 0022, s3).

Idea 0021 (`research/ideas/0021-brokers-on-the-ballot.md`, "Design"), campaign
`research/campaigns/0022-brokers-on-the-ballot/campaign.md` (its run is step s4), decisions 0001
and 0011 (national exploration half). Candidacies, claims and SAMU treatment are read as in
`explore/0021_brokers_gate.py`, whose loading functions are imported. Council votes come from
`tse_results`. Per town and cycle (2004-2024) it builds the health and other claim shares of
councillor candidacies and of the council vote, then fits a stacked difference-in-differences
(Cengiz, Dube, Lindner and Zipperer 2019) with `pyfixest.feols`. Only counts and estimates are
written. Nothing on the exploration half is a finding.
"""

from __future__ import annotations

import argparse
import importlib.util
import math
import os
import sys
import tempfile
import warnings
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


gate = _load_script("brokers_main_gate", "0021_brokers_gate.py")

KEY = ["ano_eleicao", "cd_eleicao", "sg_ue", "sq_candidato"]
VOTE_COLUMNS = [*KEY, "cd_cargo", "nr_turno", "qt_votos_nominais", "cd_ibge"]
COUNCIL = 13
YEARS = tuple(range(2004, 2028, 4))
LAST_CYCLE = 2024
COHORT_OF = {2016: (2012, 2015), 2020: (2016, 2019), 2024: (2020, 2023)}
EARLY_YEARS = range(2005, 2012)
FIRST_YEARS = range(2012, 2025)
Z_MDE = 2.8  # 1.96 + 0.84: 5% two-sided, 80% power
MDE_NONE = 99.0
OUTCOMES = ("diff", "share_health", "share_other", "vote_diff", "vote_health", "vote_other")
EVENT_OUTCOMES = ("diff", "share_health")
EVENT_TIMES = {"e_m12": -12, "e_m8": -8, "e_0": 0, "e_4": 4}
CELL_TIMES = {"e_m12": -12, "e_m8": -8, "e_m4": -4, "e_0": 0, "e_4": 4}
FE = "stack^cd_ibge + stack^cycle"


# --- Reading


def load_votes(
    read_votes: Callable[[int, list[str]], pl.DataFrame], half: frozenset[str]
) -> pl.DataFrame:
    """Councillor round-1 nominal votes per candidacy key, exploration half, years 2004-2024.

    Each year is restricted right after reading and summed over zones before the next is read.
    """
    parts = []
    for year in YEARS:
        raw = restrict(read_votes(year, VOTE_COLUMNS), half)
        rows = raw.with_columns(pl.col("cd_cargo").cast(pl.Int64, strict=False)).filter(
            (pl.col("cd_cargo") == COUNCIL) & (pl.col("nr_turno") == 1)
        )
        parts.append(
            rows.group_by(KEY).agg(pl.col("qt_votos_nominais").sum().cast(pl.Int64).alias("votes"))
        )
    if not parts:
        return pl.DataFrame(schema={**dict.fromkeys(KEY, pl.Utf8), "votes": pl.Int64})
    return pl.concat(parts, how="vertical_relaxed")


# --- Town-cycle outcomes


def claimed(cands: pl.DataFrame, votes: pl.DataFrame) -> pl.DataFrame:
    """One row per councillor candidacy 2004-2024: town, cycle, claim flags and votes."""
    # Candidacy keys are Int32 in the parquet files and votes may differ: both sides get Int64.
    rows = (
        gate.candidacies(cands)
        .filter((pl.col("cd_cargo") == COUNCIL) & pl.col("ano_eleicao").is_in(YEARS))
        .cast({"ano_eleicao": pl.Int64, "cd_eleicao": pl.Int64})
    )
    # `classify_rows` keeps row order and drops the key, so the key is joined back by position.
    flags = pl.concat([rows.select(KEY), gate.classify_rows(rows)], how="horizontal")
    joined = flags.join(
        votes.select(*KEY, "votes").cast({"ano_eleicao": pl.Int64, "cd_eleicao": pl.Int64}),
        on=KEY,
        how="left",
    )
    return joined.select(
        "cd_ibge",
        pl.col("ano_eleicao").alias("cycle"),
        "health",
        "other",
        pl.col("votes").fill_null(0).cast(pl.Float64),
    )


def outcomes(rows: pl.DataFrame) -> pl.DataFrame:
    """One row per town and cycle with the six outcomes; no councillor candidacy, no row."""
    out = rows.group_by("cd_ibge", "cycle").agg(
        pl.len().alias("n"),
        pl.col("health").sum().alias("h"),
        pl.col("other").sum().alias("o"),
        pl.col("votes").sum().alias("v"),
        (pl.col("votes") * pl.col("health")).sum().alias("vh"),
        (pl.col("votes") * pl.col("other")).sum().alias("vo"),
    )
    return out.select(
        "cd_ibge",
        pl.col("cycle").cast(pl.Int64),
        (pl.col("h") / pl.col("n")).alias("share_health"),
        (pl.col("o") / pl.col("n")).alias("share_other"),
        pl.when(pl.col("v") > 0)
        .then(pl.col("vh") / pl.col("v"))
        .otherwise(0.0)
        .alias("vote_health"),
        pl.when(pl.col("v") > 0)
        .then(pl.col("vo") / pl.col("v"))
        .otherwise(0.0)
        .alias("vote_other"),
    ).with_columns(
        (pl.col("share_health") - pl.col("share_other")).alias("diff"),
        (pl.col("vote_health") - pl.col("vote_other")).alias("vote_diff"),
    )


# --- Treatment


def treatment(samu: pl.DataFrame) -> pl.DataFrame:
    """Per town of the SAMU panel: `early`, `first` (2012-2024) and cohort G (null: never)."""
    towns = samu.select("cd_ibge").unique()
    active = samu.filter(pl.col("n_mobile_urgency") > 0)
    early = (
        active.filter(pl.col("year").is_in(EARLY_YEARS))
        .select("cd_ibge")
        .unique()
        .with_columns(pl.lit(True).alias("early"))
    )
    first = (
        active.filter(pl.col("year").is_in(FIRST_YEARS))
        .group_by("cd_ibge")
        .agg(pl.col("year").min().cast(pl.Int64).alias("first"))
    )
    out = (
        towns.join(early, on="cd_ibge", how="left")
        .join(first, on="cd_ibge", how="left")
        .with_columns(pl.col("early").fill_null(False))
    )
    cohort: pl.Expr | None = None
    for g, (low, high) in COHORT_OF.items():
        hit = pl.col("first").is_between(low, high)
        cohort = pl.when(hit).then(g) if cohort is None else cohort.when(hit).then(g)
    assert cohort is not None
    return out.with_columns(
        pl.when(pl.col("early"))
        .then(None)
        .otherwise(cohort.otherwise(None))
        .cast(pl.Int64)
        .alias("cohort")
    ).sort("cd_ibge")


# --- Stacks


def stacks(panel: pl.DataFrame, treat: pl.DataFrame) -> pl.DataFrame:
    """The three stacks, one copy per cohort G, with `treated`, `e` and `treat_post`.

    Window: cycles G-12 to min(G+4, 2024). Treated: towns of cohort G. Clean controls: towns that
    are not early and are never treated within the data or of a cohort after the window's last
    cycle.
    """
    frames = []
    for g in COHORT_OF:
        last = min(g + 4, LAST_CYCLE)
        treated = (
            treat.filter(pl.col("cohort") == g).select("cd_ibge").with_columns(treated=pl.lit(1))
        )
        clean = (
            treat.filter(
                ~pl.col("early") & (pl.col("cohort").is_null() | (pl.col("cohort") > last))
            )
            .select("cd_ibge")
            .with_columns(treated=pl.lit(0))
        )
        members = pl.concat([treated, clean]).with_columns(pl.col("treated").cast(pl.Int64))
        frame = panel.join(members, on="cd_ibge", how="inner").filter(
            pl.col("cycle").is_between(g - 12, last)
        )
        frames.append(
            frame.with_columns(
                pl.lit(g).cast(pl.Int64).alias("stack"),
                (pl.col("cycle") - g).alias("e"),
            ).with_columns(
                (pl.col("treated") * (pl.col("e") >= 0).cast(pl.Int64)).alias("treat_post"),
                *[
                    (pl.col("treated") * (pl.col("e") == k).cast(pl.Int64)).alias(f"ev_{name[2:]}")
                    for name, k in EVENT_TIMES.items()
                ],
            )
        )
    return pl.concat(frames, how="vertical_relaxed")


# --- Fits


def _finite(value: Any) -> float | None:
    if value is None:
        return None
    value = float(value)
    return value if math.isfinite(value) else None


def _empty() -> dict[str, Any]:
    return {"coef": None, "se": None, "p": None}


def fit(frame: pl.DataFrame, outcome: str, regs: list[str]) -> dict[str, dict[str, Any]]:
    """`pyfixest.feols`, errors clustered by `cd_ibge`. A failed or dropped term is all nulls.

    Adds `n_obs` and `n_towns` (towns in the rows fitted) to every term.
    """
    out: dict[str, dict[str, Any]] = {r: _empty() for r in regs}
    data = frame.filter(pl.col(outcome).is_not_null())
    if data.height == 0 or not regs:
        return {r: {**v, "n_obs": 0, "n_towns": 0} for r, v in out.items()}
    n_obs, n_towns = data.height, data["cd_ibge"].n_unique()
    try:
        import pyfixest as pf

        formula = f"{outcome} ~ {' + '.join(regs)} | {FE}"
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            model = pf.feols(formula, data=data, vcov={"CRV1": "cd_ibge"})
        coef, se, pvalue = model.coef(), model.se(), model.pvalue()
        for r in regs:
            if r in coef.index:
                out[r] = {"coef": _finite(coef[r]), "se": _finite(se[r]), "p": _finite(pvalue[r])}
    except Exception:  # noqa: BLE001  pyfixest raises many types; a failed fit is nulls
        pass
    return {r: {**v, "n_obs": n_obs, "n_towns": n_towns} for r, v in out.items()}


def att(frame: pl.DataFrame, outcome: str) -> dict[str, Any]:
    return fit(frame, outcome, ["treat_post"])["treat_post"]


def event(frame: pl.DataFrame, outcome: str) -> dict[str, dict[str, Any]]:
    """Treated x (e = k) for k in -12, -8, 0, 4; e = -4 is the reference.

    All four keys are always written; an event time with no treated row maps to `{}`.
    """
    names = [n for n in EVENT_TIMES if frame[f"ev_{n[2:]}"].sum() > 0]
    fits = fit(frame, outcome, [f"ev_{n[2:]}" for n in names])
    return {
        n: {k: fits[f"ev_{n[2:]}"][k] for k in ("coef", "se", "p")} if n in names else {}
        for n in EVENT_TIMES
    }


def finite_all(estimates: dict[str, Any]) -> bool:
    """True when every `coef`, `se` and `p` under `estimates` is a finite number."""

    def walk(node: Any) -> bool:
        if isinstance(node, dict):
            return all((_ok(v) if k in ("coef", "se", "p") else walk(v)) for k, v in node.items())
        return True

    def _ok(v: Any) -> bool:
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)

    return walk(estimates)


# --- Results


def _pre(stacked: pl.DataFrame) -> pl.DataFrame:
    """Treated towns at e = -4, one row per town and stack."""
    return stacked.filter((pl.col("treated") == 1) & (pl.col("e") == -4))


def power(baseline: float, se_diff: float | None) -> dict[str, Any]:
    se_diff = _finite(se_diff)
    level = None if se_diff is None else Z_MDE * se_diff
    share = MDE_NONE if baseline == 0 or level is None else level / baseline
    return {
        "baseline_share_health": baseline,
        "se_diff": se_diff,
        "mde_level": level,
        "mde_share": share,
    }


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
            for name, k in CELL_TIMES.items()
        }
    return out


def build_results(cands: pl.DataFrame, votes: pl.DataFrame, samu: pl.DataFrame) -> dict[str, Any]:
    """Nested dicts, so a kill rule's dotted path (`power.mde_share`) resolves."""
    treat = treatment(samu)
    stacked = stacks(outcomes(claimed(cands, votes)), treat)
    no2012 = treat.filter(pl.col("first") == 2012).select("cd_ibge")
    att_fits = {y: att(stacked, y) for y in OUTCOMES}
    estimates: dict[str, Any] = {
        "att": {y: att_fits[y] for y in OUTCOMES},
        "event": {y: event(stacked, y) for y in EVENT_OUTCOMES},
        "att_no2012": att(stacked.join(no2012, on="cd_ibge", how="anti"), "diff"),
    }
    estimates["finite"] = finite_all(estimates)
    pre = _pre(stacked)
    pre_health = pre["share_health"].mean() if pre.height else 0.0
    pre_other = pre["share_other"].mean() if pre.height else 0.0
    baseline = float(pre_health or 0.0)
    towns = treat.filter(~pl.col("early"))
    sample: dict[str, Any] = {
        f"cohort_{g}": towns.filter(pl.col("cohort") == g).height for g in COHORT_OF
    }
    sample["controls_never"] = towns.filter(pl.col("cohort").is_null()).height
    sample["early_left_out"] = treat.filter(pl.col("early")).height
    sample["n_clusters"] = att_fits["diff"]["n_towns"]
    return {
        "estimates": estimates,
        "power": power(baseline, att_fits["diff"]["se"]),
        "sample": sample,
        "cells": _cells(stacked),
        "means": {
            "pre": {"share_health": baseline, "share_other": float(pre_other or 0.0)},
        },
    }


# --- Summary


def _f(value: float | None, digits: int = 4) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def _line(label: str, fit_: dict[str, Any]) -> str:
    return f"- {label}: coef {_f(fit_['coef'])}, se {_f(fit_['se'])}, p {_f(fit_['p'])}"


def summarize(results: dict[str, Any]) -> str:
    est, pw, sm, means = (results[k] for k in ("estimates", "power", "sample", "means"))
    att_ = est["att"]
    lines = [
        "Main run of campaign 0022 (idea 0021) on the exploration half only. Stacked "
        "difference-in-differences of the share of councillor candidacies, and of the council "
        "vote, whose ballot name claims a health service, after the first SAMU unit is based in "
        "town. Other-service claims in the same town and cycle are the within-town control. "
        "Counts and estimates only: no ballot name is written.",
        "",
        "## Main estimate (ATT on `diff` = share health minus share other)",
        "",
        _line("`diff`", att_["diff"]) + f", n_obs {att_['diff']['n_obs']}, "
        f"towns {att_['diff']['n_towns']}",
        "",
        "## Separate ATTs (shares of candidacies)",
        "",
        _line("`share_health`", att_["share_health"]),
        _line("`share_other`", att_["share_other"]),
        "",
        "## Vote ATTs (shares of the council vote)",
        "",
        _line("`vote_diff`", att_["vote_diff"]),
        _line("`vote_health`", att_["vote_health"]),
        _line("`vote_other`", att_["vote_other"]),
        "",
        "## Event study, pre-period coefficients (parallel-trends check; e = -4 is the reference)",
        "",
    ]
    for outcome in EVENT_OUTCOMES:
        for name in ("e_m12", "e_m8"):
            fit_ = est["event"][outcome].get(name)
            lines.append(
                _line(f"`{outcome}`, {name}", fit_) if fit_ else f"- `{outcome}`, {name}: none"
            )
    lines += [
        "",
        "## Check without the towns first treated in 2012",
        "",
        "SAMU vehicles entered CNES in a wave in 2012 (`data/contracts/samu_panel.md`, "
        '"Known limits").',
        "",
        _line("`diff`", est["att_no2012"]) + f", n_obs {est['att_no2012']['n_obs']}, "
        f"towns {est['att_no2012']['n_towns']}",
        "",
        "## Power and sample",
        "",
        f"- Baseline share of health claims in treated towns at e = -4: "
        f"{_f(pw['baseline_share_health'])}.",
        f"- Standard error of the main ATT: {_f(pw['se_diff'])}; minimum detectable effect "
        f"{_f(pw['mde_level'])} (level), {_f(pw['mde_share'])} (share of the baseline; 99 means "
        "no information).",
        f"- Towns: cohort 2016 {sm['cohort_2016']}, 2020 {sm['cohort_2020']}, 2024 "
        f"{sm['cohort_2024']}; never treated within the data {sm['controls_never']}; early "
        f"(left out) {sm['early_left_out']}; clusters in the main fit {sm['n_clusters']}.",
        f"- Mean share at e = -4, treated towns: health {_f(means['pre']['share_health'])}, "
        f"other {_f(means['pre']['share_other'])}.",
        f"- All estimates finite: {est['finite']}.",
        "",
        "## Limits",
        "",
        "- Towns served from a neighbour's base sit among the controls.",
        "- A ballot name is a public claim, not the practice.",
        "",
        "Nothing on the exploration half is a finding.",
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
    }
    with tempfile.TemporaryDirectory() as tmp:

        def fetch(manifest: str, pattern: str, columns: list[str]) -> pl.DataFrame:
            remote = gate._paths(manifest, pattern)[0]
            local = Path(tmp) / Path(remote).name
            store.download(remote, local)
            frame = pl.read_parquet(local, columns=columns)
            local.unlink()
            return frame

        def read(name: str, columns: list[str]) -> pl.DataFrame:
            manifest, pattern = files[name]
            return fetch(manifest, pattern, columns)

        def read_votes(year: int, columns: list[str]) -> pl.DataFrame:
            return fetch("tse_results", rf"candidate_votes_{year}\.parquet$", columns)

        cands, samu = gate.load(read, half)
        votes = load_votes(read_votes, half)
    results = build_results(cands, votes, samu)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
