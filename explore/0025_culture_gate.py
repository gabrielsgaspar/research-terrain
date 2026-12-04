"""The culture gate: counts, validity, lagged-share placebo and power (idea 0025, s1).

Idea 0025 (`research/ideas/0025-pentecostal-mayors-culture.md`), campaign
`research/campaigns/0026-pentecostal-culture/`, step s1 (its run is step s2). Decisions 0017
(bandwidth fixed in advance, validity by the design's own model), 0011 and 0003 (national
exploration half only: every input is restricted to it right after it is read, before anything
else).

Close mayoral races with exactly one finalist from PRB/Republicanos (10) or PSC (20), by the model
of `explore/0012_incumbency_gate.py` (loaded, not rewritten) at h = 0.135. It reads no spending of
a term: for each election e only years up to e-1 are used, and `town_year` rows of 2020 or later
are dropped as they are read. `pre_share` (culture share of spending in years e-3 to e-1) stands in
for the term outcome. Only counts and estimates are written, never a name.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import re
import sys
import tempfile
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.storage import GCSStore

REPO = Path(__file__).resolve().parents[1]
MANIFESTS = REPO / "data" / "manifests" / "build"


def _load(name: str, file: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, REPO / "explore" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses look the module up by name
    spec.loader.exec_module(module)
    return module


# The model: prepare, sign_draws, flip, kernel_weights, fit, ri_draws, ri_p, balance_at.
ig = _load("culture_incumbency_gate", "0012_incumbency_gate.py")

# The only columns read: no `*_next`, no `party_next`, no `amend_*`, no `difusao_cultural`.
READ_COLUMNS_MAYOR = [
    "election",
    "cd_ibge",
    "uf",
    "party",
    "margin",
    "win",
    "fin_female",
    "fin_age",
    "fin_higher_ed",
    "party_held_mayor_lag",
    "ln_pop",
    "bench_fed",
]
READ_COLUMNS_SPEND = ["cd_ibge", "year", "reported", "total_spending", "culture", "population"]

PARTIES = ("10", "20")
ELECTIONS = (2008, 2012, 2016, 2020)
H = 0.135
DRAWS = 2000
SEED = 20261204
MAX_YEAR = 2019  # no spending row of 2020 or later is ever used
MIN_YEAR = 2005
MDE_K = 2.80  # z 0.975 + z 0.80
PLACEBO_SHARE = 0.25
PLACEBO_P = 0.05
NO_POWER = 99.0
COVARIATES = (
    "fin_female",
    "fin_higher_ed",
    "party_held_mayor_lag",
    "fin_age",
    "ln_pop",
    "ln_spend_pc_lag",
)
RULE_FIELDS = (
    "counts.races_h",
    "power.mde_sd",
    "validity.omnibus_p",
    "placebo.fail",
    "estimates.finite",
)

Read = Callable[[str, str, list[str]], pl.DataFrame]


class GateError(Exception):
    """The inputs cannot support the gate, or a kill-rule field could not be computed."""


def extend_balance() -> None:
    """Teach the loaded 0012 module's `BALANCE` the covariates of this design (in memory only)."""
    group = tuple(ELECTIONS)
    for name in ("party_held_mayor_lag", "ln_pop", "ln_spend_pc_lag"):
        ig.BALANCE[name] = (name, group)


extend_balance()


# --- Reading: every file is restricted to the exploration half right after it is read


def _text(frame: pl.DataFrame) -> pl.DataFrame:
    return frame.with_columns(pl.col("cd_ibge").cast(pl.Utf8))


def load_mayor(read: Read, half: frozenset[str]) -> pl.DataFrame:
    """The four mayor panels (2008-2020), restricted, with `election` as Int64."""
    parts = []
    for e in ELECTIONS:
        frame = restrict(
            read("mayor_incumbency_panel", rf"panel_{e}\.parquet$", list(READ_COLUMNS_MAYOR)),
            half,
        )
        parts.append(_text(frame).with_columns(pl.col("election").cast(pl.Int64)))
    return pl.concat(parts, how="vertical_relaxed")


def load_spending(read: Read, half: frozenset[str]) -> pl.DataFrame:
    """`town_year` restricted, then only rows with `year` <= 2019."""
    frame = restrict(
        read("culture_spending_panel", r"town_year\.parquet$", list(READ_COLUMNS_SPEND)), half
    )
    return _text(frame).filter(pl.col("year").cast(pl.Int64) <= MAX_YEAR)


# --- Pre-period


def pre_period(spend: pl.DataFrame, elections: Sequence[int] = ELECTIONS) -> pl.DataFrame:
    """Per town and election e, from years up to e-1 only.

    Gives `share_lag`, `pre_share` and `ln_spend_pc_lag`. A year counts only if `reported` is
    true and `total_spending` is above 0.
    """
    sp = spend.select(
        pl.col("cd_ibge").cast(pl.Utf8),
        pl.col("year").cast(pl.Int64),
        pl.col("culture").cast(pl.Float64),
        pl.col("total_spending").cast(pl.Float64).alias("total"),
        pl.col("population").cast(pl.Float64).alias("pop"),
        (pl.col("reported").fill_null(False) & (pl.col("total_spending") > 0))
        .fill_null(False)
        .alias("ok"),
    ).filter(pl.col("year") <= MAX_YEAR)
    frames = []
    for e in elections:
        lag = sp.filter(pl.col("year") == e - 1).select(
            "cd_ibge",
            pl.when(pl.col("ok") & pl.col("culture").is_not_null())
            .then(pl.col("culture") / pl.col("total"))
            .otherwise(None)
            .cast(pl.Float64)
            .alias("share_lag"),
            pl.when(pl.col("ok") & (pl.col("pop") > 0))
            .then((pl.col("total") / pl.col("pop")).log())
            .otherwise(None)
            .cast(pl.Float64)
            .alias("ln_spend_pc_lag"),
        )
        win = (
            sp.filter(pl.col("year").is_between(e - 3, e - 1))
            .group_by("cd_ibge")
            .agg(
                (pl.col("ok") & pl.col("culture").is_not_null()).sum().alias("_n"),
                pl.col("culture").sum().alias("_c"),
                pl.col("total").sum().alias("_t"),
            )
            .select(
                "cd_ibge",
                pl.when(pl.col("_n") == 3)
                .then(pl.col("_c") / pl.col("_t"))
                .otherwise(None)
                .cast(pl.Float64)
                .alias("pre_share"),
            )
        )
        both = lag.join(win, on="cd_ibge", how="full", coalesce=True)
        frames.append(both.with_columns(pl.lit(e).cast(pl.Int64).alias("election")))
    out = pl.concat(frames, how="vertical_relaxed")
    return out.select("cd_ibge", "election", "share_lag", "pre_share", "ln_spend_pc_lag").sort(
        "cd_ibge", "election"
    )


# --- Races


def races(panel: pl.DataFrame) -> pl.DataFrame:
    """One row per race with exactly one finalist of party 10 or 20: that finalist's row."""
    flagged = panel.with_columns(
        pl.col("party").cast(pl.Utf8).is_in(list(PARTIES)).fill_null(False).alias("_target")
    )
    count = flagged.group_by("election", "cd_ibge").agg(pl.col("_target").sum().alias("_n"))
    kept = flagged.join(count, on=["election", "cd_ibge"], how="left")
    return kept.filter(pl.col("_target") & (pl.col("_n") == 1)).drop("_target", "_n")


def race_table(panel: pl.DataFrame, pre: pl.DataFrame) -> pl.DataFrame:
    """The kept races with the pre-period columns, and `race` as the 0012 module numbers it."""
    kept = races(panel).join(pre, on=["cd_ibge", "election"], how="left")
    return ig.prepare(kept)


def _inside(table: pl.DataFrame) -> pl.DataFrame:
    return table.filter(pl.Series(ig.kernel_weights(ig._col(table, "margin"), H, "triangular") > 0))


def counts(table: pl.DataFrame) -> dict[str, Any]:
    inside = _inside(table)
    party = inside.get_column("party").cast(pl.Utf8)
    return {
        "races_h": int(inside.height),
        "races_all": int(table.height),
        "by_election": {
            f"e{e}": int(inside.filter(pl.col("election") == e).height) for e in ELECTIONS
        },
        "by_party": {f"p{p}": int((party == p).sum()) for p in PARTIES},
        "with_share_lag": int(inside.filter(pl.col("share_lag").is_not_null()).height),
        "with_pre_share": int(inside.filter(pl.col("pre_share").is_not_null()).height),
    }


# --- Estimates


def _rows(table: pl.DataFrame, y: str) -> np.ndarray:
    """`y` over the rows a fit uses: inside h, finite."""
    values = ig._col(_inside(table), y)
    return values[np.isfinite(values)]


def _sd(values: np.ndarray) -> float:
    return float(np.std(values, ddof=1)) if values.size > 1 else float("nan")


def _estimate(table: pl.DataFrame, y: str, draws: np.ndarray) -> dict[str, Any]:
    groups = [list(ELECTIONS)]
    result = ig.fit(table, y, H, groups)
    return {
        "b": float(result["b"][0]),
        "se": float(result["se"][0]),
        "draws": ig.ri_draws(table, y, H, groups, draws, (1.0,)),
        "n_units": int(result["n_units"]),
    }


def validity(table: pl.DataFrame, draws: np.ndarray) -> dict[str, Any]:
    """The decision 0017 point 2 test, by the 0012 module's `balance_at`."""
    out = ig.balance_at(table, draws, H, "triangular", COVARIATES)
    return {
        "omnibus_p": out["omnibus_p"],
        "min_p": out["min_p"],
        "min_p_covariate": out["min_p_covariate"],
        "covariates": {
            name: {"b": v["b"], "se": v["se"], "ri_p": v["ri_p"], "units": v["n_units"]}
            for name, v in out["covariates"].items()
        },
    }


def placebo_fail(b: float, p: float, sd: float) -> int:
    """1 if |b| > 0.25 x sd and the randomisation p < 0.05, else 0."""
    if not (math.isfinite(b) and math.isfinite(p) and math.isfinite(sd)):
        raise GateError("the placebo b, its p or its SD is not a finite number")
    return int(abs(b) > PLACEBO_SHARE * sd and p < PLACEBO_P)


def mde_sd(sd_b: float, sd_y: float) -> float:
    """MDE in SDs of Y: 2.80 x sd_b / sd_y, or 99 if sd_y is 0."""
    if sd_y == 0:
        return NO_POWER
    if not (math.isfinite(sd_b) and math.isfinite(sd_y)):
        return float("nan")
    return MDE_K * sd_b / sd_y


def placebo_block(table: pl.DataFrame, draws: np.ndarray) -> dict[str, Any]:
    e = _estimate(table, "share_lag", draws)
    p = ig.ri_p(e["b"], e["draws"])
    sd = _sd(_rows(table, "share_lag"))
    ready = math.isfinite(e["b"]) and math.isfinite(p) and math.isfinite(sd)
    return {
        "b": e["b"],
        "se": e["se"],
        "ri_p": p,
        "n_units": e["n_units"],
        "sd": sd,
        "fail": placebo_fail(e["b"], p, sd) if ready else None,
    }


def power_block(table: pl.DataFrame, draws: np.ndarray) -> dict[str, Any]:
    e = _estimate(table, "pre_share", draws)
    sd_b = _sd(e["draws"][np.isfinite(e["draws"])])
    values = _rows(table, "pre_share")
    sd_y = _sd(values)
    return {
        "sd_b": sd_b,
        "mde": MDE_K * sd_b,
        "sd_y": sd_y,
        "mde_sd": mde_sd(sd_b, sd_y),
        "mean_y": float(values.mean()) if values.size else float("nan"),
        "n_units": e["n_units"],
    }


def coverage(spend: pl.DataFrame) -> dict[str, Any]:
    years = spend.filter(pl.col("year").cast(pl.Int64).is_between(MIN_YEAR, MAX_YEAR))
    return {
        "towns": int(spend.get_column("cd_ibge").n_unique()),
        "town_years_reported": int(years.filter(pl.col("reported").fill_null(False)).height),
        "town_years": int(years.height),
    }


def _get(results: dict[str, Any], dotted: str) -> Any:
    node: Any = results
    for part in dotted.split("."):
        node = node[part]
    return node


def compute(
    panel: pl.DataFrame, spend: pl.DataFrame, n_draws: int = DRAWS, seed: int = SEED
) -> dict[str, Any]:
    """Everything the gate reports. Raises `GateError` if a rule field is not a number."""
    table = race_table(panel, pre_period(spend))
    draws = ig.sign_draws(ig.n_races(table), n_draws, seed)
    results: dict[str, Any] = {
        "counts": counts(table),
        "validity": validity(table, draws),
        "placebo": placebo_block(table, draws),
        "power": power_block(table, draws),
        "coverage": coverage(spend),
    }
    finite = all(ig._all_finite(results[k]) for k in ("validity", "placebo", "power"))
    results["estimates"] = {"finite": bool(finite)}
    results = ig._clean(results)
    for field in RULE_FIELDS:
        value = _get(results, field)
        if value is None:
            raise GateError(f"kill-rule field {field} is not a finite number")
    return results


def build(read: Read, half: frozenset[str], n_draws: int = DRAWS) -> dict[str, Any]:
    """Read every input (restricted as it is read), then compute."""
    spend = load_spending(read, half)
    panel = load_mayor(read, half)
    return compute(panel, spend, n_draws)


# --- Summary


def _fmt(value: Any, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def summarize(results: dict[str, Any]) -> str:
    c, val, plc, pw, cov = (
        results["counts"],
        results["validity"],
        results["placebo"],
        results["power"],
        results["coverage"],
    )
    lines = [
        "Gate of campaign 0026, step s1 (idea 0025). Exploration half only; counts and "
        "estimates, no names.",
        "",
        f"- Design: close mayoral races with exactly one PRB/Republicanos (10) or PSC (20) "
        f"finalist; the 0012 gate's model, h = {H}, triangular kernel, errors clustered by town, "
        f"{DRAWS} re-flips (seed {SEED}). Sources: `mayor_incumbency_panel`, "
        "`culture_spending_panel` (years up to 2019 only; decisions 0017, 0011, 0003).",
        "",
        "## Counts",
        "",
        f"Races inside h: {c['races_h']} (all races {c['races_all']}); with `share_lag` "
        f"{c['with_share_lag']}, with `pre_share` {c['with_pre_share']}.",
        f"By party: PRB/Republicanos {c['by_party']['p10']}, PSC {c['by_party']['p20']}.",
        "",
        "| Election | races inside h |",
        "| --- | --- |",
    ]
    lines += [f"| {e} | {c['by_election'][f'e{e}']} |" for e in ELECTIONS]
    lines += [
        "",
        "## Validity (decision 0017 point 2)",
        "",
        "| Covariate | b | SE | randomisation p | rows |",
        "| --- | --- | --- | --- | --- |",
    ]
    for name, v in val["covariates"].items():
        lines.append(
            f"| {name} | {_fmt(v['b'])} | {_fmt(v['se'])} | {_fmt(v['ri_p'])} | {v['units']} |"
        )
    lines += [
        "",
        f"Omnibus p {_fmt(val['omnibus_p'])}; smallest p {_fmt(val['min_p'])} "
        f"({val['min_p_covariate'] or 'n/a'}).",
        "",
        "## Placebo (decision 0017 point 3)",
        "",
        f"Y = `share_lag`: b {_fmt(plc['b'])}, SE {_fmt(plc['se'])}, randomisation p "
        f"{_fmt(plc['ri_p'])}, SD {_fmt(plc['sd'])}, rows {plc['n_units']}. The placebo fails "
        f"(placebo.fail = 1) if |b| > 0.25 x SD and p < 0.05. Result: placebo.fail = "
        f"{plc['fail']}.",
        "",
        "## Power",
        "",
        f"`pre_share` (culture share of spending in years e-3 to e-1) stands in for the term "
        f"outcome; no spending of a term is read. SD of the re-flip draws {_fmt(pw['sd_b'])}; "
        f"MDE = 2.80 x SD = {_fmt(pw['mde'])}; SD of `pre_share` {_fmt(pw['sd_y'])}; "
        f"MDE in SD {_fmt(pw['mde_sd'])}; mean {_fmt(pw['mean_y'])}.",
        "",
        "## Coverage",
        "",
        f"Exploration-half towns {cov['towns']}; town-years 2005-2019 {cov['town_years']}, "
        f"of which reported {cov['town_years_reported']}. All finite: "
        f"{results['estimates']['finite']}.",
        "",
        "## Caveats",
        "",
        "- A balance test that passes is not proof of balance.",
        "- Function 13 is a budget line, not a festival.",
        "- Nothing on the exploration half is a finding.",
    ]
    return "\n".join(lines)


# --- Entry point


def _paths(manifest: str, pattern: str) -> list[str]:
    data = json.loads((MANIFESTS / f"{manifest}.json").read_text(encoding="utf-8"))
    hits = sorted(
        f["path"]
        for f in data["files"]
        if re.search(pattern, f["path"]) and not f["path"].startswith("sealed/")
    )
    if not hits:
        raise SystemExit(f"{manifest}: no file matches {pattern}")
    return hits


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:

        def read(manifest: str, pattern: str, columns: list[str]) -> pl.DataFrame:
            remote = _paths(manifest, pattern)[0]
            local = Path(tmp) / Path(remote).name
            store.download(remote, local)
            frame = pl.read_parquet(local, columns=columns)
            local.unlink()
            return frame

        results = build(read, half)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
