"""The budget-power link gate: join, median, balance, placebos and power (idea 0014, s1).

Idea 0014 (`research/ideas/0014-seat-holders-and-incumbency.md`), decisions 0017 (validity by the
estimator), 0003 and 0011 (national scope), campaign `research/campaigns/0016-budget-power-link/
campaign.md`, step s1; step s2 runs it through `explore-run`. The national exploration half only:
every panel file is restricted to it right after it is read, before anything else.

For the mayoral races of 2016 and 2020 each finalist party is joined to its federal deputies who
hold seats (`amendments_panel`, cycles A and B). S is the seat holders' share of the party's
votes in the town (sum of `share_t0`), P the party's own share (`party_share_t0`). At the fixed
bandwidth h = 0.135 with a triangular kernel the script counts the join and the races per cell,
fixes the median and terciles of S, tests the balance of five predetermined covariates, estimates
two placebo jumps and computes the minimum detectable L1 contrast. The estimator is that of
`0012_incumbency_main.py` and `0012_incumbency_gate.py`, loaded with importlib, not copied.

It reads no column measured at e+4 and no post-window money: `MAYOR_COLUMNS` and `AMEND_COLUMNS`
hold the only columns taken from the two panels. Step s3 loads this script and reuses its
functions. Nothing on the exploration half is a finding.
"""

from __future__ import annotations

import argparse
import importlib.util
import math
import os
import sys
import tempfile
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.storage import GCSStore

_REPO = Path(__file__).resolve().parents[1]


def _load(name: str, file: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, _REPO / "explore" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


main12 = _load("link_gate_main12", "0012_incumbency_main.py")
gate12 = main12.gate

H = gate12.H
KERNEL = gate12.KERNEL
DRAWS = gate12.DRAWS
SEED = gate12.SEED
PTOL = gate12.PTOL
ELECTIONS = (2016, 2020)
CYCLE_OF = {2016: "A", 2020: "B"}
ESTIMATOR = "explore/0012_incumbency_main.py"

# The only columns read: nothing measured at e+4, no post-window money, no outcome.
MAYOR_COLUMNS = [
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
    "finalist_eligible",
]
AMEND_COLUMNS = [
    "cycle",
    "m",
    "cd_ibge",
    "deputy",
    "deputy_party",
    "deputy_elected",
    "population_m",
    "margin",
    "share_t0",
    "party_share_t0",
    "amend_pre_total",
]
L1_GROUPS = [["2016_0"], ["2016_1"], ["2020_0"], ["2020_1"]]
L1_WEIGHTS = (-0.5, 0.5, -0.5, 0.5)
CELL_NAMES = {
    "2016_0": "e2016_low",
    "2016_1": "e2016_high",
    "2020_0": "e2020_low",
    "2020_1": "e2020_high",
}
BIN_EDGES = [0.0, 0.02, 0.05, 0.10, 0.15, 0.20, 0.30, 0.40, 0.50, 0.75, 1.0]
BALANCE = ("fin_female", "fin_age", "fin_higher_ed", "finalist_eligible", "ln_pop")
STAND_IN = "party_held_mayor_lag"
PLACEBOS = (STAND_IN, "pre_money_pc")
MDE_K = 2.80  # z 0.975 + z 0.80: two-sided alpha 0.05, power 80%
PLACEBO_SD = 0.25
PLACEBO_P = 0.05
MARGIN_TOL = 1e-9
S_ABOVE_P = 1e-12


# --- Reading


def _columns(base: Sequence[str], extra: Sequence[str]) -> list[str]:
    return list(base) + [c for c in extra if c not in base]


def load_mayor(
    read: Callable[[str, list[str]], pl.DataFrame],
    half: frozenset[str],
    columns: Sequence[str] = (),
) -> pl.DataFrame:
    """`panel_2016` and `panel_2020`, each restricted to the exploration half right after reading.

    `read(name, columns)` returns one file of `mayor_incumbency_panel`; `columns` are extra
    columns (step s3's outcomes).
    """
    cols = _columns(MAYOR_COLUMNS, columns)
    parts = []
    for election in ELECTIONS:
        frame = restrict(read(f"panel_{election}", list(cols)), half)
        parts.append(
            frame.with_columns(
                pl.col("cd_ibge").cast(pl.Utf8),
                pl.col("election").cast(pl.Int64),
                pl.col("party").cast(pl.Utf8),
            )
        )
    return pl.concat(parts, how="vertical_relaxed")


def load_amendments(
    read: Callable[[str, list[str]], pl.DataFrame],
    half: frozenset[str],
    columns: Sequence[str] = (),
) -> pl.DataFrame:
    """`panel_A` (m = 2016) and `panel_B` (m = 2020), each restricted right after reading."""
    cols = _columns(AMEND_COLUMNS, columns)
    parts = []
    for cycle in CYCLE_OF.values():
        frame = restrict(read(f"panel_{cycle}", list(cols)), half)
        parts.append(
            frame.with_columns(
                pl.col("cd_ibge").cast(pl.Utf8),
                pl.col("m").cast(pl.Int64),
                pl.col("deputy_party").cast(pl.Utf8),
                pl.col("deputy").cast(pl.Utf8),
            )
        )
    return pl.concat(parts, how="vertical_relaxed")


# --- The join and the measure


def party_cells(amend: pl.DataFrame) -> pl.DataFrame:
    """One row per (`m`, `cd_ibge`, `deputy_party`): S, P and the cell's other fields.

    S = sum of `share_t0`; P = `party_share_t0` of the first row after sorting by `deputy`;
    `p_varies` is true where P is not the same on every row of the cell.
    """
    rows = amend.sort("deputy", maintain_order=True)
    return rows.group_by(["m", "cd_ibge", "deputy_party"], maintain_order=True).agg(
        pl.col("cycle").first(),
        pl.col("share_t0").cast(pl.Float64).sum().alias("S"),
        pl.col("party_share_t0").cast(pl.Float64).first().alias("P"),
        (pl.col("party_share_t0").n_unique() > 1).alias("p_varies"),
        pl.len().cast(pl.Int64).alias("n_deputies"),
        (~pl.col("deputy_elected").fill_null(True)).sum().cast(pl.Int64).alias("n_substitutes"),
        pl.col("amend_pre_total").cast(pl.Float64).sum().alias("pre_money"),
        pl.col("population_m").cast(pl.Float64).first(),
        pl.col("margin").cast(pl.Float64).first().alias("margin_amend"),
    )


def _rate(found: int, cells: int) -> float:
    return found / cells if cells else float("nan")


def join(mayor: pl.DataFrame, cells: pl.DataFrame) -> tuple[pl.DataFrame, dict[str, Any]]:
    """The mayor rows with `joined`, `S`, `P`, `pre_money`, `population_m`, `n_deputies`,
    `n_substitutes`, and the join counts.

    The join is on `election` = `m`, `cd_ibge` and the party number as an integer (`strict=False`;
    a value that does not parse is counted and does not join). A row with no cell has S = 0 and a
    null P. Raises if there are no cells.
    """
    if cells.height == 0:
        raise gate12.GateError("there are no party cells in the amendments panel")
    mayor = mayor.with_columns(pl.col("party").cast(pl.Int64, strict=False).alias("party_int"))
    cells = cells.with_columns(
        pl.col("deputy_party").cast(pl.Int64, strict=False).alias("party_int")
    )
    unparsed = int(
        mayor.filter(pl.col("party").is_not_null() & pl.col("party_int").is_null()).height
    )
    unparsed += int(
        cells.filter(pl.col("deputy_party").is_not_null() & pl.col("party_int").is_null()).height
    )
    keys = ["election", "cd_ibge", "party_int"]
    renamed = cells.rename({"m": "election"})
    if renamed.drop_nulls("party_int").select(keys).is_duplicated().any():
        raise gate12.GateError("two party cells of one town have the same party number")
    found = renamed.join(mayor.select(keys).unique(), on=keys, how="semi")
    table = mayor.join(
        renamed.select(
            *keys,
            pl.lit(True).alias("joined"),
            "S",
            "P",
            "pre_money",
            "population_m",
            "n_deputies",
            "n_substitutes",
            "margin_amend",
        ),
        on=keys,
        how="left",
    ).with_columns(
        pl.col("joined").fill_null(False),
        pl.col("S").fill_null(0.0),
        pl.col("n_deputies").fill_null(0),
        pl.col("n_substitutes").fill_null(0),
    )
    by_cycle = {}
    for cycle in CYCLE_OF.values():
        n_cells = int(renamed.filter(pl.col("cycle") == cycle).height)
        n_found = int(found.filter(pl.col("cycle") == cycle).height)
        by_cycle[cycle] = {"cells": n_cells, "found": n_found, "rate": _rate(n_found, n_cells)}
    mismatch = table.filter(
        pl.col("joined") & ((pl.col("margin") - pl.col("margin_amend")).abs() > MARGIN_TOL)
    ).height
    counts = {
        "join_rate": _rate(found.height, renamed.height),
        "join_cells": int(renamed.height),
        "join_found": int(found.height),
        "join_by_cycle": by_cycle,
        "party_unparsed": unparsed,
        "margin_mismatch": int(mismatch),
        "p_varies": int(cells["p_varies"].sum()),
    }
    return table.drop("party_int"), counts


def add_cells(table: pl.DataFrame, median_s: float) -> pl.DataFrame:
    """Adds `high` (1 if S >= `median_s`, else 0; null off the joined rows) and `cell`."""
    joined = pl.col("joined")
    high = pl.when(joined).then((pl.col("S") >= median_s).cast(pl.Int64)).otherwise(None)
    return table.with_columns(high.alias("high")).with_columns(
        pl.when(joined)
        .then(pl.col("election").cast(pl.Utf8) + "_" + pl.col("high").cast(pl.Utf8))
        .otherwise(None)
        .alias("cell")
    )


def tercile(s: Any, cuts: Sequence[float]) -> Any:
    """0 if S is below the first cut, 1 if below the second, else 2 (an int, or an array)."""
    a = np.asarray(s, dtype=float)
    out = (a >= cuts[0]).astype(int) + (a >= cuts[1]).astype(int)
    return int(out) if out.ndim == 0 else out


def placebo_fail(b: float, p: float, sd: float) -> int:
    """1 if |b| > 0.25 x sd and the randomisation p < 0.05, else 0."""
    if not (math.isfinite(b) and math.isfinite(p) and math.isfinite(sd)):
        raise gate12.GateError("the placebo b, its p or its sd is not a finite number")
    return int(abs(b) > PLACEBO_SD * sd and p < PLACEBO_P)


# --- Counts and the measure


def inside(table: pl.DataFrame) -> pl.DataFrame:
    """Rows with |margin| < h (a row at exactly h has weight 0)."""
    weight = gate12.kernel_weights(gate12._col(table, "margin"), H, KERNEL)
    return table.filter(pl.Series(weight > 0, dtype=pl.Boolean))


def joined_inside(table: pl.DataFrame) -> pl.DataFrame:
    return inside(table).filter(pl.col("joined"))


def measure_cuts(table: pl.DataFrame) -> tuple[float, list[float]]:
    """The median and the 1/3 and 2/3 quantiles of S over joined rows inside h, years pooled."""
    s = gate12._col(joined_inside(table), "S")
    if s.size == 0:
        raise gate12.GateError("no joined row inside the bandwidth: no median of S")
    return float(np.median(s)), [float(q) for q in np.quantile(s, [1 / 3, 2 / 3])]


def _bins(values: np.ndarray) -> list[int]:
    # shares are in [0, 1]; a sum of shares can overshoot 1 by rounding, so cap it
    return [int(v) for v in np.histogram(np.minimum(values, 1.0), bins=BIN_EDGES)[0]]


def measure_at(table: pl.DataFrame, median_s: float, cuts: list[float]) -> dict[str, Any]:
    rows = joined_inside(table)
    out: dict[str, Any] = {
        "median_s": median_s,
        "tercile_cuts": cuts,
        "bin_edges": BIN_EDGES,
        "s_bins": {},
        "p_bins": {},
        "s_mean": {},
        "p_mean": {},
        "n_s_above_p": {},
    }
    for e in ELECTIONS:
        sub = rows.filter(pl.col("election") == e)
        s, p = gate12._col(sub, "S"), gate12._col(sub, "P")
        out["s_bins"][f"e{e}"] = _bins(s)
        out["p_bins"][f"e{e}"] = _bins(p[np.isfinite(p)])
        out["s_mean"][f"e{e}"] = float(s.mean()) if s.size else float("nan")
        out["p_mean"][f"e{e}"] = float(np.nanmean(p)) if np.isfinite(p).any() else float("nan")
        out["n_s_above_p"][f"e{e}"] = int(np.sum(s > p + S_ABOVE_P))
    return out


def cell_counts(table: pl.DataFrame) -> dict[str, Any]:
    """Races and rows per cell inside h; `min_cell_races` is the smallest of the four (k5)."""
    rows = joined_inside(table)
    races, n_rows = {}, {}
    for key, name in CELL_NAMES.items():
        sub = rows.filter(pl.col("cell") == key)
        races[name] = int(sub["race"].n_unique()) if sub.height else 0
        n_rows[name] = int(sub.height)
    return {"cell_races": races, "cell_rows": n_rows, "min_cell_races": min(races.values())}


def election_counts(table: pl.DataFrame) -> dict[str, Any]:
    rows = inside(table)
    out: dict[str, dict[str, int]] = {
        k: {}
        for k in (
            "joined_rows_h",
            "no_seat_rows_h",
            "both_joined_races_h",
            "substitute_rows_h",
            "joined_bench0",
        )
    }
    for e in ELECTIONS:
        sub = rows.filter(pl.col("election") == e)
        joined = sub.filter(pl.col("joined"))
        both = (
            joined.group_by("race").len().filter(pl.col("len") == 2).height if joined.height else 0
        )
        out["joined_rows_h"][f"e{e}"] = int(joined.height)
        out["no_seat_rows_h"][f"e{e}"] = int(sub.height - joined.height)
        out["both_joined_races_h"][f"e{e}"] = int(both)
        out["substitute_rows_h"][f"e{e}"] = int(joined.filter(pl.col("n_substitutes") > 0).height)
        out["joined_bench0"][f"e{e}"] = int(joined.filter(pl.col("bench_fed") == 0).height)
    return out


# --- Estimates: the L1 contrast


def contrast(table: pl.DataFrame, y: str, draws: np.ndarray) -> tuple[dict[str, Any], np.ndarray]:
    """The L1 contrast for `y` (the 0012 `estimate`), and its draws under every re-flip."""
    est = main12.estimate(table, y, L1_GROUPS, L1_WEIGHTS, cell="cell")
    b_draws = gate12.ri_draws(table, y, H, L1_GROUPS, draws, L1_WEIGHTS, KERNEL, "cell")
    est["ri_p"] = gate12.ri_p(est["b"], b_draws)
    return est, b_draws


def balance_at(table: pl.DataFrame, draws: np.ndarray) -> dict[str, Any]:
    """The L1 contrast in each predetermined covariate, and the omnibus p over the five (k2)."""
    cov_out: dict[str, Any] = {}
    p_obs = np.full(len(BALANCE), np.nan)
    p_draw = np.full((draws.shape[0], len(BALANCE)), np.inf)
    for j, name in enumerate(BALANCE):
        est, b_draws = contrast(table, name, draws)
        p_obs[j] = est["ri_p"]
        p_draw[:, j] = gate12._draw_p(b_draws)
        cov_out[name] = {
            "b": est["b"],
            "se": est["se"],
            "ri_p": est["ri_p"],
            "n_units": est["n_units"],
            "n_races": est["n_races"],
        }
    if not np.isfinite(p_obs).any():
        raise gate12.GateError("no balance p could be computed")
    j = int(np.nanargmin(p_obs))
    omnibus = (1 + int(np.sum(p_draw.min(axis=1) <= p_obs[j] + PTOL))) / (draws.shape[0] + 1)
    return {
        "omnibus_p": omnibus,
        "min_p": float(p_obs[j]),
        "min_p_covariate": BALANCE[j],
        "covariates": cov_out,
    }


def with_pre_money_pc(table: pl.DataFrame) -> pl.DataFrame:
    """`pre_money_pc` = ln(1 + `pre_money` / `population_m`); null if population is null or 0."""
    population = pl.col("population_m").cast(pl.Float64)
    ok = population.is_not_null() & (population > 0) & pl.col("pre_money").is_not_null()
    return table.with_columns(
        pl.when(ok)
        .then((1.0 + pl.col("pre_money") / population).log())
        .otherwise(None)
        .alias("pre_money_pc")
    )


def _sd(table: pl.DataFrame, y: str) -> float:
    values = gate12._col(joined_inside(table), y)
    values = values[np.isfinite(values)]
    return float(np.std(values, ddof=1)) if values.size > 1 else float("nan")


def placebo_at(table: pl.DataFrame, draws: np.ndarray) -> tuple[dict[str, Any], np.ndarray]:
    """The two placebo jumps (k3), and the re-flip draws of the stand-in's contrast (for power)."""
    out: dict[str, Any] = {}
    stand_in_draws = np.array([])
    fails = []
    for name in PLACEBOS:
        est, b_draws = contrast(table, name, draws)
        if name == STAND_IN:
            stand_in_draws = b_draws
        sd = _sd(table, name)
        fail_one = placebo_fail(est["b"], est["ri_p"], sd)
        fails.append(fail_one)
        out[name] = {
            "b": est["b"],
            "se": est["se"],
            "ri_p": est["ri_p"],
            "n_units": est["n_units"],
            "n_races": est["n_races"],
            "sd": sd,
            "bound": PLACEBO_SD * sd,
            "fail_one": fail_one,
        }
    out["pre_money_pc"]["n_null"] = int(joined_inside(table)["pre_money_pc"].is_null().sum())
    out["fail"] = int(any(fails))
    return out, stand_in_draws


def power_at(table: pl.DataFrame, stand_in_draws: np.ndarray) -> dict[str, Any]:
    """The L1 contrast's MDE with `party_held_mayor_lag` as a stand-in for any 0/1 outcome (k4)."""
    finite = stand_in_draws[np.isfinite(stand_in_draws)]
    sd = float(np.std(finite, ddof=1)) if finite.size > 1 else float("nan")
    rows = joined_inside(table).filter(pl.col(STAND_IN).is_not_null())
    mean = float(gate12._col(rows, STAND_IN).mean()) if rows.height else float("nan")
    var = mean * (1 - mean)
    scale = math.sqrt(0.25 / var) if math.isfinite(var) and var > 0 else float("nan")
    return {
        "sd_link": sd,
        "var_stand_in": var,
        "scale": scale,
        "mde_link": MDE_K * sd * scale,
        "mean_stand_in": mean,
    }


# --- Results

REQUIRED = (
    "counts.join_rate",
    "balance.omnibus_p",
    "placebo.fail",
    "power.mde_link",
    "counts.min_cell_races",
    "measure.median_s",
    "measure.tercile_cuts",
)


def build_results(
    mayor: pl.DataFrame, amend: pl.DataFrame, draws: np.ndarray | None = None
) -> tuple[pl.DataFrame, dict[str, Any]]:
    """The prepared table and every number. Raises `GateError` if a k1-k5 field is missing."""
    table, join_counts = join(mayor, party_cells(amend))
    table = gate12.prepare(table)
    if draws is None:
        draws = gate12.sign_draws(gate12.n_races(table))
    gate12._check_draws(table, draws)
    median_s, cuts = measure_cuts(table)
    table = with_pre_money_pc(add_cells(table, median_s))
    placebo, stand_in_draws = placebo_at(table, draws)
    results: dict[str, Any] = {
        "design": {
            "h": H,
            "kernel": KERNEL,
            "seed": SEED,
            "draws": int(draws.shape[0]),
            "estimator": ESTIMATOR,
        },
        "counts": {**join_counts, **cell_counts(table), **election_counts(table)},
        "measure": measure_at(table, median_s, cuts),
        "balance": balance_at(table, draws),
        "placebo": placebo,
        "power": power_at(table, stand_in_draws),
    }
    finite = all(gate12._all_finite(results[k]) for k in ("measure", "balance", "placebo", "power"))
    results["estimates"] = {"finite": finite}
    results = gate12._clean(results)
    for field in REQUIRED:
        value = gate12._get(results, field)
        if value is None or (isinstance(value, list) and None in value):
            raise gate12.GateError(f"kill-rule field {field} is not a finite number")
    return table, results


# --- Summary


def _f(value: Any, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def summarize(results: dict[str, Any]) -> str:
    d, c, m = results["design"], results["counts"], results["measure"]
    bal, plc, pw = results["balance"], results["placebo"], results["power"]
    lines = [
        f"Design: h = {d['h']}, {d['kernel']} kernel, seed {d['seed']}, {d['draws']} re-flips; "
        f"estimator `{d['estimator']}`, loaded and not copied (idea 0014, decision 0017). "
        f"All numbers finite: {results['estimates']['finite']}.",
        "",
        "## The join",
        "",
        f"Party cells of the amendment panel found in the incumbency panel: {c['join_found']} of "
        f"{c['join_cells']} (rate {_f(c['join_rate'])}).",
        "",
        "| Cycle | cells | found | rate |",
        "| --- | --- | --- | --- |",
    ]
    for cycle, v in c["join_by_cycle"].items():
        lines.append(f"| {cycle} | {v['cells']} | {v['found']} | {_f(v['rate'])} |")
    lines += [
        "",
        f"Margin check: {c['margin_mismatch']} joined rows with a margin that differs from the "
        f"cell's. Party numbers not parsed: {c['party_unparsed']}. Cells whose P differs between "
        f"deputies: {c['p_varies']}.",
        "",
        "## The measure S (seat holders' share), joined rows inside h",
        "",
        f"Median of S (2016 and 2020 pooled): {_f(m['median_s'], 4)}. Terciles cut at "
        f"{_f(m['tercile_cuts'][0], 4)} and {_f(m['tercile_cuts'][1], 4)}.",
        "",
        f"Bins (left-closed, the last closed): edges {m['bin_edges']}.",
        "",
        "| Election | variable | counts in the ten bins | mean |",
        "| --- | --- | --- | --- |",
    ]
    for e in ELECTIONS:
        k = f"e{e}"
        lines.append(f"| {e} | S | {m['s_bins'][k]} | {_f(m['s_mean'][k])} |")
        lines.append(f"| {e} | P | {m['p_bins'][k]} | {_f(m['p_mean'][k])} |")
    lines += [
        "",
        "| Election | joined rows | no seat holder | races with both rows joined | "
        "rows with a substitute | joined rows with bench_fed 0 | rows with S > P |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for e in ELECTIONS:
        k = f"e{e}"
        lines.append(
            f"| {e} | {c['joined_rows_h'][k]} | {c['no_seat_rows_h'][k]} "
            f"| {c['both_joined_races_h'][k]} | {c['substitute_rows_h'][k]} "
            f"| {c['joined_bench0'][k]} | {m['n_s_above_p'][k]} |"
        )
    lines += [
        "",
        "S and P have different denominators, so S > P is reported, not an error.",
        "",
        "## Races and rows per cell inside h",
        "",
        "| Cell | races | rows |",
        "| --- | --- | --- |",
    ]
    for name in CELL_NAMES.values():
        lines.append(f"| {name} | {c['cell_races'][name]} | {c['cell_rows'][name]} |")
    lines += [
        "",
        f"Smallest cell: {c['min_cell_races']} races.",
        "",
        "## Balance (L1 contrast, high minus low)",
        "",
        "| Covariate | b | SE | randomisation p | rows | races |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for name, v in bal["covariates"].items():
        lines.append(
            f"| {name} | {_f(v['b'])} | {_f(v['se'])} | {_f(v['ri_p'])} "
            f"| {v['n_units']} | {v['n_races']} |"
        )
    lines += [
        "",
        f"Omnibus p {_f(bal['omnibus_p'])}; smallest p {_f(bal['min_p'])} "
        f"({bal['min_p_covariate']}).",
        "",
        "## Placebos",
        "",
        "| Variable | b | SE | randomisation p | SD | bound (0.25 SD) | fail | rows | races |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for name in PLACEBOS:
        v = plc[name]
        lines.append(
            f"| {name} | {_f(v['b'])} | {_f(v['se'])} | {_f(v['ri_p'])} | {_f(v['sd'])} "
            f"| {_f(v['bound'])} | {v['fail_one']} | {v['n_units']} | {v['n_races']} |"
        )
    lines += [
        "",
        f"`pre_money_pc` is null on {plc['pre_money_pc']['n_null']} joined rows inside h "
        f"(population null or 0). placebo.fail = {plc['fail']}.",
        "",
        "## Power",
        "",
        f"SD of the contrast over the re-flip draws {_f(pw['sd_link'])}; MDE = 2.80 x SD x "
        f"sqrt(0.25 / p(1 - p)) = {_f(pw['mde_link'])}. The MDE uses `party_held_mayor_lag` as a "
        f"stand-in (mean {_f(pw['mean_stand_in'])}), scaled to any 0/1 outcome; the real "
        "outcome is not read here.",
        "",
        "## Caveats",
        "",
        "- S is not randomised.",
        "- The idea was formed after campaign 0014's main run, on the same exploration half.",
        "- A balance test that passes is not proof of balance.",
        "- Nothing on the exploration half is a finding.",
    ]
    return "\n".join(lines)


# --- Entry point


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:

        def reader(manifest: str) -> Callable[[str, list[str]], pl.DataFrame]:
            def read(name: str, columns: list[str]) -> pl.DataFrame:
                remote = gate12._paths(manifest, rf"{name}\.parquet$")[0]
                local = Path(tmp) / Path(remote).name
                store.download(remote, local)
                frame = restrict(pl.read_parquet(local, columns=columns), half)
                local.unlink()
                return frame

            return read

        mayor = load_mayor(reader("mayor_incumbency_panel"), half)
        amend = load_amendments(reader("amendments_panel"), half)
    _, results = build_results(mayor, amend)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
