"""The budget-power link, main run: L1 to L6, robustness and four figures (idea 0014, s3).

Idea 0014 (`research/ideas/0014-seat-holders-and-incumbency.md`), decisions 0017 (validity by the
estimator), 0011 (national scope) and 0001 (split sample), campaign
`research/campaigns/0016-budget-power-link/campaign.md`, step s3; step s4 runs it through
`explore-run`. The design is the gate's (`0014_link_gate.py`, loaded, not copied): h = 0.135,
triangular kernel, 2,000 race re-flips, standard errors clustered by municipality. The median and
the terciles of S are read from the gate's run record and never recomputed here. The national
exploration half only: every panel file is restricted to it right after it is read.

Estimates (nothing else is computed, referee R7): L1, L2, L3 (Holm-adjusted), L4, L5, L6, the
robustness list and the declared reading. Nothing on the exploration half is a finding.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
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
RECORDS = _REPO / "research" / "explore-runs" / "0014"
RECORD_HEAD = "# 0014_link_gate, run "


def _load(name: str, file: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, _REPO / "explore" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


gate = _load("link_main_gate", "0014_link_gate.py")
main12 = gate.main12
gate12 = gate.gate12

H = gate.H
KERNEL = gate.KERNEL
DRAWS = gate.DRAWS
SEED = gate.SEED
ELECTIONS = gate.ELECTIONS
L1_GROUPS = gate.L1_GROUPS
L1_WEIGHTS = gate.L1_WEIGHTS
GateError = gate12.GateError

# The outcomes read on top of the gate's columns (nothing else: no *_runs_next, party_next,
# amend_after_*, amend_post_pix, *_t1 or d_share).
MAYOR_OUTCOMES = ["party_wins_next", "finalist_wins_next"]
AMEND_OUTCOMES = ["amend_post_total"]
CONTROLS = ("fin_female", "fin_age", "fin_higher_ed", "ln_pop")
Z = 1.96
ALPHA = 0.05
NEAR_ZERO = 0.23
LOW_LINE = (
    "L5 is flat or negative: S does not measure access to money here, and "
    "L1 to L3 cannot be read as a link"
)
NOTE = main12.NOTE
FIGURES = (
    "binned_party_wins.png",
    "effect_by_cell.png",
    "effect_by_tercile.png",
    "money_jump_by_cell.png",
)
L6_CELLS = [f"{e}_{k}" for e in ELECTIONS for k in ("none", "low", "high")]
L6_NAMES = [f"e{e}_{k}" for e in ELECTIONS for k in ("none", "low", "high")]
L4_2016 = ([["2016_0"], ["2016_1"]], (-1.0, 1.0))
L4_2020 = ([["2020_0"], ["2020_1"]], (-1.0, 1.0))
L4_DIFF = (1.0, -1.0, -1.0, 1.0)
EST_KEYS = ("b", "se", "ci_low", "ci_high", "p_cluster", "n_units", "n_races", "n_null_y")
RI_KEYS = (*EST_KEYS, "ri_p")
L2_NAMES = [
    *[f"e{e}{suffix}" for e in ELECTIONS for suffix in ("", "_m", "_wm", "_w")],
    "win_sz",
    "win_pz",
    "sz",
    "pz",
    "sz_m",
    "pz_m",
    "win_sz_m",
    "win_pz_m",
]


# --- The gate's record


def gate_record(directory: Path) -> dict[str, Any]:
    """`run_id`, `median_s` and `tercile_cuts` of the largest `0014_link_gate` run record.

    Takes the `<id>.md` files whose first line starts with the gate's heading and that have
    `<id>.json` beside them (a fork's record has another script name). Raises if there is none,
    or if a value is missing or not finite.
    """
    found: dict[int, Path] = {}
    for md in Path(directory).glob("*.md"):
        if not md.stem.isdigit() or not md.with_suffix(".json").exists():
            continue
        lines = md.read_text(encoding="utf-8").splitlines()
        if lines and lines[0].startswith(RECORD_HEAD):
            found[int(md.stem)] = md.with_suffix(".json")
    if not found:
        raise GateError("there is no 0014_link_gate run record with a json beside it")
    run_id = max(found)
    measure = json.loads(found[run_id].read_text(encoding="utf-8")).get("measure") or {}
    median = measure.get("median_s")
    cuts = measure.get("tercile_cuts")
    if not _finite_number(median):
        raise GateError(f"run {run_id}: measure.median_s is missing or not finite")
    if not (isinstance(cuts, list) and len(cuts) == 2 and all(_finite_number(c) for c in cuts)):
        raise GateError(f"run {run_id}: measure.tercile_cuts is missing or not finite")
    return {"run_id": run_id, "median_s": float(median), "tercile_cuts": [float(c) for c in cuts]}


def _finite_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


# --- Reading


def load(
    read_mayor: Callable[[str, list[str]], pl.DataFrame],
    read_amend: Callable[[str, list[str]], pl.DataFrame],
    half: frozenset[str],
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """The two panels with the gate's columns plus the outcomes, each restricted on reading."""
    mayor = gate.load_mayor(read_mayor, half, columns=MAYOR_OUTCOMES)
    amend = gate.load_amendments(read_amend, half, columns=AMEND_OUTCOMES)
    return mayor, amend


# --- The table


def party_money(amend: pl.DataFrame) -> pl.DataFrame:
    """`post_money` per (election, town, party number): the sum of `amend_post_total`.

    Grouped by (`m`, `cd_ibge`, `deputy_party`) as the gate's `party_cells` does; null if every
    row of the cell is null.
    """
    money = pl.col("amend_post_total").cast(pl.Float64)
    grouped = amend.group_by(["m", "cd_ibge", "deputy_party"], maintain_order=True).agg(
        pl.when(money.is_not_null().any()).then(money.sum()).otherwise(None).alias("post_money")
    )
    return (
        grouped.with_columns(pl.col("deputy_party").cast(pl.Int64, strict=False).alias("party_int"))
        .rename({"m": "election"})
        .drop_nulls("party_int")
        .select("election", "cd_ibge", "party_int", "post_money")
        .unique(subset=["election", "cd_ibge", "party_int"], keep="first", maintain_order=True)
    )


def with_money(table: pl.DataFrame, amend: pl.DataFrame) -> pl.DataFrame:
    """`post_money` joined on the gate's keys, and `money_pc` = ln(1 + post_money / population_m).

    `money_pc` is null where `population_m` is null or 0, or the money is null.
    """
    keys = ["election", "cd_ibge", "party_int"]
    out = (
        table.with_columns(pl.col("party").cast(pl.Int64, strict=False).alias("party_int"))
        .join(party_money(amend), on=keys, how="left")
        .drop("party_int")
    )
    population = pl.col("population_m").cast(pl.Float64)
    ok = population.is_not_null() & (population > 0) & pl.col("post_money").is_not_null()
    return out.with_columns(
        pl.when(ok)
        .then((1.0 + pl.col("post_money") / population).log())
        .otherwise(None)
        .alias("money_pc")
    )


def add_cell6(table: pl.DataFrame) -> pl.DataFrame:
    """`cell6` = "<election>_<none|low|high>" on every row (none: no seat holder joined)."""
    level = (
        pl.when(~pl.col("joined"))
        .then(pl.lit("none"))
        .when(pl.col("high") == 1)
        .then(pl.lit("high"))
        .otherwise(pl.lit("low"))
    )
    return table.with_columns((pl.col("election").cast(pl.Utf8) + "_" + level).alias("cell6"))


def add_tercile_cell(table: pl.DataFrame, cuts: Sequence[float]) -> pl.DataFrame:
    """`cell_t` = "<election>_t<0|1|2>" on joined rows, with the gate's cuts (null elsewhere)."""
    terciles = gate.tercile(gate12._col(table, "S"), cuts)
    labels = [
        f"{e}_t{t}" if j else None
        for e, t, j in zip(
            table["election"].to_list(), terciles.tolist(), table["joined"].to_list(), strict=True
        )
    ]
    return table.with_columns(pl.Series("cell_t", labels, dtype=pl.Utf8))


def build_table(
    mayor: pl.DataFrame, amend: pl.DataFrame, median_s: float, cuts: Sequence[float]
) -> tuple[pl.DataFrame, dict[str, Any]]:
    """The gate's join and cells with `high` from the record's median, plus money and cells."""
    table, join_counts = gate.join(mayor, gate.party_cells(amend))
    table = gate12.prepare(table)
    table = gate.add_cells(table, median_s)
    table = add_cell6(add_tercile_cell(with_money(table, amend), cuts))
    return table, join_counts


# --- One estimate


def _pick(est: dict[str, Any], keys: Sequence[str]) -> dict[str, Any]:
    return {k: est[k] for k in keys if k in est}


def _interval(b: float, se: float) -> dict[str, float]:
    ok = math.isfinite(b) and math.isfinite(se)
    return {
        "b": b,
        "se": se,
        "ci_low": b - Z * se if ok else float("nan"),
        "ci_high": b + Z * se if ok else float("nan"),
        "p_cluster": main12._normal_p(b / se) if ok and se > 0 else float("nan"),
    }


def one(
    table: pl.DataFrame,
    y: str,
    groups: Sequence[Sequence[str]],
    weights: Sequence[float],
    cell: str = "cell",
    draws: np.ndarray | None = None,
    **kw: Any,
) -> dict[str, Any]:
    """`main12.estimate`: b, se, interval, clustered p, counts, and `ri_p` if `draws` is given."""
    return main12.estimate(table, y, groups, weights, cell=cell, draws=draws, **kw)


def _bs(est: dict[str, Any], names: Sequence[str]) -> dict[str, float]:
    return dict(zip(names, est["bs"], strict=True))


def eligible_rows(table: pl.DataFrame) -> pl.DataFrame:
    return table.filter(pl.col("finalist_eligible").fill_null(False))


# --- Weighted least squares with CR1 errors (L2 and the controls fit)


def wls_cr1(
    x: np.ndarray, y: np.ndarray, w: np.ndarray, cluster: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Weighted least squares; CR1 covariance by `cluster`, factor G/(G-1) x (N-1)/(N-K).

    The same factor as `gate12.fit`. NaN where the design is singular, too small, or has one
    cluster (the coefficients are still returned when only the covariance is missing).
    """
    n, k = x.shape if x.ndim == 2 else (0, 0)
    beta = np.full(k, np.nan)
    cov = np.full((k, k), np.nan)
    if n <= k or not np.isfinite(x).all():
        return beta, cov
    gram = x.T @ (x * w[:, None])
    solved = gate12._solve(gram, x.T @ (w * y))
    if solved is None:
        return beta, cov
    beta = solved
    _, cl = np.unique(cluster, return_inverse=True)
    g = int(cl.max() + 1)
    if g < 2:
        return beta, cov
    scores = x * (w * (y - x @ beta))[:, None]
    sums = np.column_stack([np.bincount(cl, weights=scores[:, i]) for i in range(k)])
    bread = np.linalg.inv(gram)
    factor = g / (g - 1) * (n - 1) / (n - k)
    return beta, factor * (bread @ (sums.T @ sums) @ bread)


def _contrast(
    beta: np.ndarray, cov: np.ndarray, index: Sequence[int], weights: Sequence[float]
) -> dict[str, float]:
    w = np.asarray(weights, dtype=float)
    b = float(w @ beta[list(index)])
    var = float(w @ cov[np.ix_(index, index)] @ w)
    return _interval(b, math.sqrt(var) if math.isfinite(var) and var >= 0 else float("nan"))


# --- L2: the win x S slope


def l2_design(
    election: np.ndarray, margin: np.ndarray, win: np.ndarray, sz: np.ndarray, pz: np.ndarray
) -> np.ndarray:
    """Per election 1[e], 1[e] margin, 1[e] win margin, 1[e] win; then the eight pooled terms."""
    cols = []
    for e in ELECTIONS:
        mask = (election == e).astype(float)
        cols += [mask, mask * margin, mask * win * margin, mask * win]
    cols += [
        win * sz,
        win * pz,
        sz,
        pz,
        sz * margin,
        pz * margin,
        win * sz * margin,
        win * pz * margin,
    ]
    return np.column_stack(cols)


def l2_sample(table: pl.DataFrame) -> dict[str, Any]:
    """Joined rows inside h with a Y, S and P; S and P standardised (ddof 1) over these rows."""
    rows = gate.joined_inside(table)
    y, s, p = (gate12._col(rows, c) for c in ("party_wins_next", "S", "P"))
    has_y = np.isfinite(y)
    ok = has_y & np.isfinite(s) & np.isfinite(p)
    keep = rows.filter(pl.Series(ok, dtype=pl.Boolean))
    y, s, p = y[ok], s[ok], p[ok]
    margin = gate12._col(keep, "margin")
    n = int(y.size)
    stand = {}
    for name, v in (("s", s), ("p", p)):
        mean = float(v.mean()) if n else float("nan")
        sd = float(v.std(ddof=1)) if n > 1 else float("nan")
        stand[f"{name}_mean"], stand[f"{name}_sd"] = mean, sd
    with np.errstate(all="ignore"):
        sz = (s - stand["s_mean"]) / stand["s_sd"]
        pz = (p - stand["p_mean"]) / stand["p_sd"]
    election = keep["election"].to_numpy()
    win = (margin > 0).astype(float)
    return {
        "x": l2_design(election, margin, win, sz, pz),
        "y": y,
        "w": gate12.kernel_weights(margin, H, KERNEL),
        "cluster": keep["cd_ibge"].to_numpy(),
        "race": keep["race"].to_numpy(),
        "names": L2_NAMES,
        "margin": margin,
        "election": election,
        "sz": sz,
        "pz": pz,
        "n_null_y": int(rows.height - has_y.sum()),
        "n_null_sp": int((has_y & ~ok).sum()),
        "standardise": stand,
    }


def l2_ri_draws(sample: dict[str, Any], draws: np.ndarray) -> np.ndarray:
    """The win x S_z coefficient refitted under every re-flip (S_z and P_z unchanged)."""
    out = np.full(draws.shape[0], np.nan)
    x0 = sample["x"]
    if x0.ndim != 2 or x0.shape[0] <= x0.shape[1] or not np.isfinite(x0).all():
        return out
    index = L2_NAMES.index("win_sz")
    w, wy = sample["w"], sample["w"] * sample["y"]
    for i in range(draws.shape[0]):
        margin, win = gate12.flip(sample["margin"], sample["race"], draws[i])
        x = l2_design(sample["election"], margin, win.astype(float), sample["sz"], sample["pz"])
        beta = gate12._solve(x.T @ (x * w[:, None]), x.T @ wy)
        if beta is not None:
            out[i] = float(beta[index])
    return out


def l2_estimate(table: pl.DataFrame, draws: np.ndarray | None = None) -> dict[str, Any]:
    sample = l2_sample(table)
    beta, cov = wls_cr1(sample["x"], sample["y"], sample["w"], sample["cluster"])
    i, j = L2_NAMES.index("win_sz"), L2_NAMES.index("win_pz")
    est = {
        **_contrast(beta, cov, [i], [1.0]),
        "n_units": int(sample["y"].size),
        "n_races": int(np.unique(sample["race"]).size),
        "n_null_y": sample["n_null_y"],
        "n_null_sp": sample["n_null_sp"],
        "standardise": sample["standardise"],
        "win_p_z": _contrast(beta, cov, [j], [1.0]),
    }
    if draws is not None:
        est["ri_p"] = gate12.ri_p(est["b"], l2_ri_draws(sample, draws))
    return est


# --- The controls fit (robustness)


def controls_sample(table: pl.DataFrame) -> dict[str, Any]:
    """The L1 model with four pooled linear controls; rows with a null control leave the fit."""
    rows = gate.joined_inside(table)
    y = gate12._col(rows, "party_wins_next")
    rows = rows.filter(pl.Series(np.isfinite(y), dtype=pl.Boolean))
    controls = np.column_stack([gate12._col(rows, c) for c in CONTROLS])
    complete = np.isfinite(controls).all(axis=1)
    n_null = int((~complete).sum())
    rows = rows.filter(pl.Series(complete, dtype=pl.Boolean))
    controls = controls[complete]
    margin = gate12._col(rows, "margin")
    win = (margin > 0).astype(float)
    cell = rows["cell"].to_numpy()
    cols, names = [], []
    for c in (g[0] for g in L1_GROUPS):
        mask = (cell == c).astype(float)
        cols += [mask, mask * margin, mask * win * margin, mask * win]
        names += [f"c{c}", f"m{c}", f"wm{c}", f"g{c}"]
    cols += [controls[:, i] for i in range(len(CONTROLS))]
    names += list(CONTROLS)
    return {
        "x": np.column_stack(cols) if rows.height else np.empty((0, len(names))),
        "y": gate12._col(rows, "party_wins_next"),
        "w": gate12.kernel_weights(margin, H, KERNEL),
        "cluster": rows["cd_ibge"].to_numpy(),
        "race": rows["race"].to_numpy(),
        "names": names,
        "n_null_controls": n_null,
    }


def controls_estimate(table: pl.DataFrame) -> dict[str, Any]:
    sample = controls_sample(table)
    beta, cov = wls_cr1(sample["x"], sample["y"], sample["w"], sample["cluster"])
    index = [sample["names"].index(f"g{g[0]}") for g in L1_GROUPS]
    return {
        **_contrast(beta, cov, index, L1_WEIGHTS),
        "n_units": int(sample["y"].size),
        "n_races": int(np.unique(sample["race"]).size),
        "n_null_controls": sample["n_null_controls"],
    }


# --- Holm and the reading


def holm(ps: Sequence[float]) -> list[float]:
    """Holm's step-down adjusted p's: (m - rank) x p, capped at 1, kept monotone. NaN stays NaN."""
    m = len(ps)
    order = sorted((i for i, p in enumerate(ps) if math.isfinite(p)), key=lambda i: ps[i])
    out = [float("nan")] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * ps[i]))
        out[i] = running
    return out


def _positive(b: float, p: float) -> int:
    return int(math.isfinite(b) and math.isfinite(p) and b > 0 and p < ALPHA)


def declared(l1: dict[str, Any], l2: dict[str, Any], l3: dict[str, Any]) -> dict[str, Any]:
    """The three randomisation p's, Holm-adjusted, and whether each is positive."""
    blocks = {"l1": l1, "l2": l2, "l3": l3}
    adjusted = holm([blocks[k]["ri_p"] for k in blocks])
    return {
        k: {"b": v["b"], "ri_p": v["ri_p"], "holm_p": p, "positive": _positive(v["b"], p)}
        for (k, v), p in zip(blocks.items(), adjusted, strict=True)
    }


def readings(
    l1: dict[str, Any], l2: dict[str, Any], l5: dict[str, Any], decl: dict[str, Any]
) -> dict[str, Any]:
    """The declared reading (idea 0014): supports, against or undecided."""
    l5_positive = _positive(l5["b"], l5["ri_p"])
    link_positive = int(decl["l1"]["positive"] == 1 or decl["l2"]["positive"] == 1)
    below = all(
        isinstance(v, (int, float)) and math.isfinite(v) and v < NEAR_ZERO
        for v in (l1["ci_high"], l2["ci_high"])
    )
    near_zero = int(below and decl["l1"]["positive"] == 0 and decl["l2"]["positive"] == 0)
    if l5_positive and link_positive:
        verdict = "supports"
    elif l5_positive and near_zero:
        verdict = "against"
    else:
        verdict = "undecided"
    return {
        "l5_positive": l5_positive,
        "link_positive": link_positive,
        "near_zero": near_zero,
        "verdict": verdict,
        "l5_flat": int(l5_positive == 0),
        "l5_flat_line": LOW_LINE if l5_positive == 0 else None,
    }


# --- The estimates


def _l6_weights(kind: str) -> np.ndarray:
    return np.array([0.5 if c.endswith(f"_{kind}") else 0.0 for c in L6_CELLS])


def l6_estimates(table: pl.DataFrame, draws: np.ndarray) -> dict[str, Any]:
    groups = [[c] for c in L6_CELLS]
    pooled = {k: _l6_weights(k) for k in ("none", "low", "high")}
    contrasts = {
        **pooled,
        "high_minus_none": pooled["high"] - pooled["none"],
        "low_minus_none": pooled["low"] - pooled["none"],
        "high_minus_low": pooled["high"] - pooled["low"],
    }
    out: dict[str, Any] = {}
    for name, w in contrasts.items():
        est = one(table, "party_wins_next", groups, w, cell="cell6", draws=draws)
        out[name] = _pick(est, RI_KEYS)
    cells = {}
    for i, name in enumerate(L6_NAMES):
        unit = np.zeros(len(L6_CELLS))
        unit[i] = 1.0
        cells[name] = _pick(one(table, "party_wins_next", groups, unit, cell="cell6"), EST_KEYS)
    out["cells"] = cells
    return out


def l5_estimates(table: pl.DataFrame, draws: np.ndarray) -> dict[str, Any]:
    y = "money_pc"
    pooled = one(table, y, L1_GROUPS, L1_WEIGHTS, draws=draws)
    e2016 = one(table, y, *L4_2016, draws=draws)
    e2020 = one(table, y, *L4_2020, draws=draws)
    cells = {}
    for key, name in gate.CELL_NAMES.items():
        cells[name] = _pick(one(table, y, [[key]], (1.0,)), EST_KEYS)
    return {
        "pooled": _pick(pooled, RI_KEYS),
        "e2016": _pick(e2016, RI_KEYS),
        "e2020": _pick(e2020, RI_KEYS),
        "cells": cells,
        "n_null": int(gate.joined_inside(table)["money_pc"].is_null().sum()),
    }


def tercile_estimates(table: pl.DataFrame) -> dict[str, Any]:
    cells = [f"{e}_t{t}" for t in range(3) for e in ELECTIONS]
    groups = [[c] for c in cells]
    weight = {t: np.array([0.5 if c.endswith(f"_t{t}") else 0.0 for c in cells]) for t in range(3)}
    out = {}
    for t in range(3):
        est = one(table, "party_wins_next", groups, weight[t], cell="cell_t")
        out[f"t{t}"] = _pick(est, EST_KEYS)
    diff = one(table, "party_wins_next", groups, weight[2] - weight[0], cell="cell_t")
    out["t2_minus_t0"] = _pick(diff, EST_KEYS)
    return out


def robustness(table: pl.DataFrame) -> dict[str, Any]:
    uniform = one(table, "party_wins_next", L1_GROUPS, L1_WEIGHTS, h=0.10, kernel="uniform")
    return {
        "terciles": tercile_estimates(table),
        "uniform_10pct": _pick(uniform, EST_KEYS),
        "controls": controls_estimate(table),
    }


def build_results(
    mayor: pl.DataFrame,
    amend: pl.DataFrame,
    record: dict[str, Any],
    draws: np.ndarray | None = None,
) -> tuple[pl.DataFrame, dict[str, Any]]:
    """The prepared table and every number. `estimates.finite` is true if all are finite."""
    table, _ = build_table(mayor, amend, record["median_s"], record["tercile_cuts"])
    if draws is None:
        draws = gate12.sign_draws(gate12.n_races(table))
    gate12._check_draws(table, draws)
    y = "party_wins_next"
    l1_est = one(table, y, L1_GROUPS, L1_WEIGHTS, draws=draws)
    l1 = {**_pick(l1_est, RI_KEYS), "bs": _bs(l1_est, gate.CELL_NAMES.values())}
    l2 = l2_estimate(table, draws)
    l3 = _pick(
        one(eligible_rows(table), "finalist_wins_next", L1_GROUPS, L1_WEIGHTS, draws=draws),
        RI_KEYS,
    )
    decl = declared(l1, l2, l3)
    diff = one(table, y, L1_GROUPS, L4_DIFF, draws=draws)
    l4 = {
        "e2016": _pick(one(table, y, *L4_2016, draws=draws), RI_KEYS),
        "e2020": _pick(one(table, y, *L4_2020, draws=draws), RI_KEYS),
        "diff": _pick(diff, RI_KEYS),
    }
    l5 = l5_estimates(table, draws)
    results: dict[str, Any] = {
        "design": {
            "h": H,
            "kernel": KERNEL,
            "seed": SEED,
            "draws": int(draws.shape[0]),
            "gate_run": record["run_id"],
            "median_s": record["median_s"],
            "tercile_cuts": record["tercile_cuts"],
        },
        "l1": l1,
        "l2": l2,
        "l3": l3,
        "declared": decl,
        "l4": l4,
        "l5": l5,
        "l6": l6_estimates(table, draws),
        "robustness": robustness(table),
        "readings": readings(l1, l2, l5["pooled"], decl),
        "counts": {
            k: v
            for k, v in gate.election_counts(table).items()
            if k in ("joined_rows_h", "no_seat_rows_h")
        },
    }
    keys = ("l1", "l2", "l3", "declared", "l4", "l5", "l6", "robustness")
    finite = all(gate12._all_finite(results[k]) for k in keys)
    results["estimates"] = {"finite": finite}
    return table, gate12._clean(results)


# --- Figures


def binned_means(
    table: pl.DataFrame, election: int, high: int, h: float = H
) -> tuple[np.ndarray, np.ndarray]:
    """Centres of the bins h/10 wide inside +-h, and the mean `party_wins_next` of each bin."""
    rows = table.filter((pl.col("election") == election) & (pl.col("high") == high))
    margin, y = gate12._col(rows, "margin"), gate12._col(rows, "party_wins_next")
    keep = np.isfinite(y) & (np.abs(margin) < h)
    edges = np.linspace(-h, h, 21)
    which = np.clip(np.digitize(margin[keep], edges) - 1, 0, 19)
    centres, means = [], []
    for i in range(20):
        sel = which == i
        if sel.any():
            centres.append(float((edges[i] + edges[i + 1]) / 2))
            means.append(float(y[keep][sel].mean()))
    return np.array(centres), np.array(means)


def _figure_binned(table: pl.DataFrame, path: Path) -> Path:
    from terrain import style

    plt = style.configure()
    fig, axes = plt.subplots(1, len(ELECTIONS), figsize=(style.WIDE[0], 2.8), sharey=True)
    for ax, e in zip(axes, ELECTIONS, strict=True):
        for high, label in ((0, "low S"), (1, "high S")):
            x, m = binned_means(table, e, high)
            ax.plot(x, m, "o", markersize=3, label=label)
        ax.axvline(0, color="grey", linewidth=0.7)
        ax.set_title(str(e))
        ax.set_xlabel("margin")
    axes[0].set_ylabel("mean party_wins_next")
    axes[0].legend(frameon=False, fontsize=7)
    main12._note(fig)
    return style.save_png(fig, path)


def write_figures(table: pl.DataFrame, results: dict[str, Any], out_dir: Path) -> int:
    """The four PNGs in `out_dir/figures/`; returns how many were written."""
    folder = out_dir / "figures"
    _figure_binned(table, folder / FIGURES[0])
    l6 = results["l6"]["cells"]
    main12._figure_intervals(
        folder / FIGURES[1],
        [n.replace("_", " ") for n in L6_NAMES],
        {"L6": main12._triples(l6, L6_NAMES)},
        "jump in party_wins_next (b)",
    )
    terciles = results["robustness"]["terciles"]
    main12._figure_intervals(
        folder / FIGURES[2],
        ["low S (t0)", "middle (t1)", "high S (t2)"],
        {"terciles": main12._triples(terciles, ["t0", "t1", "t2"])},
        "jump in party_wins_next (b)",
    )
    cells = results["l5"]["cells"]
    names = list(gate.CELL_NAMES.values())
    main12._figure_intervals(
        folder / FIGURES[3],
        [n.replace("_", " ") for n in names],
        {"L5": main12._triples(cells, names)},
        "jump in ln(1 + money per head) (b)",
    )
    return sum((folder / name).exists() for name in FIGURES)


# --- Summary


def _f(value: Any, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def _line(name: str, v: dict[str, Any]) -> str:
    interval = f"[{_f(v['ci_low'])}, {_f(v['ci_high'])}]"
    cells = [name, _f(v["b"]), _f(v["se"]), interval, _f(v.get("p_cluster")), _f(v.get("ri_p"))]
    cells += [str(v.get("n_units", "")), str(v.get("n_races", "")), str(v.get("n_null_y", ""))]
    return "| " + " | ".join(cells) + " |"


HEADER = [
    "| Estimate | b | SE | 95% interval | clustered p | RI p | rows | races | null-Y rows |",
    "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
]


def summarize(results: dict[str, Any]) -> str:
    d, decl, rd = results["design"], results["declared"], results["readings"]
    l2 = results["l2"]
    lines = [
        f"Design: h = {d['h']}, {d['kernel']} kernel, seed {d['seed']}, {d['draws']} re-flips "
        "(idea 0014, decision 0017), the design of `0014_link_gate.py`, loaded and not copied. "
        f"The median of S ({_f(d['median_s'], 4)}) and the tercile cuts "
        f"({_f(d['tercile_cuts'][0], 4)}, {_f(d['tercile_cuts'][1], 4)}) are read from the gate's "
        f"run record, run {d['gate_run']}, and never recomputed. All numbers finite: "
        f"{results['estimates']['finite']}.",
        "",
        "## Declared estimates (Holm-adjusted over L1, L2, L3)",
        "",
        *HEADER,
        _line("L1 (party wins, high minus low)", results["l1"]),
        _line("L2 (win x S_z)", l2),
        _line("L3 (finalist wins, eligible rows)", results["l3"]),
        "",
        "| Estimate | b | RI p | Holm p | positive |",
        "| --- | --- | --- | --- | --- |",
    ]
    for k in ("l1", "l2", "l3"):
        v = decl[k]
        lines.append(
            f"| {k.upper()} | {_f(v['b'])} | {_f(v['ri_p'])} | {_f(v['holm_p'])} "
            f"| {v['positive']} |"
        )
    s = l2["standardise"]
    z = l2["win_p_z"]
    lines += [
        "",
        f"L1 group b's: {', '.join(f'{k} {_f(v)}' for k, v in results['l1']['bs'].items())}.",
        f"L2 standardises S (mean {_f(s['s_mean'])}, SD {_f(s['s_sd'])}) and P (mean "
        f"{_f(s['p_mean'])}, SD {_f(s['p_sd'])}) over its {l2['n_units']} rows; {l2['n_null_sp']} "
        f"rows with a Y lost an S or P. win x P_z: b {_f(z['b'])}, SE {_f(z['se'])} (no RI p).",
        "",
        "## L4 (descriptive): party wins",
        "",
        *HEADER,
    ]
    for key, name in (("e2016", "2016 high - low"), ("e2020", "2020 high - low")):
        lines.append(_line(name, results["l4"][key]))
    lines.append(_line("2020 minus 2016", results["l4"]["diff"]))
    l5 = results["l5"]
    lines += [
        "",
        "## L5 (descriptive): money per head, ln(1 + post_money / population)",
        "",
        *HEADER,
    ]
    for key, name in (("pooled", "pooled"), ("e2016", "2016"), ("e2020", "2020")):
        lines.append(_line(name, l5[key]))
    lines += [
        "",
        f"Joined rows inside h with a null money (population null or 0): {l5['n_null']}.",
        "",
        "## L6 (descriptive): six cells",
        "",
        *HEADER,
    ]
    for key in ("none", "low", "high", "high_minus_none", "low_minus_none", "high_minus_low"):
        lines.append(_line(key, results["l6"][key]))
    rob = results["robustness"]
    lines += ["", "## Robustness (L1's contrast; no randomisation p)", "", *HEADER]
    for key in ("t0", "t1", "t2", "t2_minus_t0"):
        lines.append(_line(f"tercile {key}", rob["terciles"][key]))
    lines.append(_line("uniform kernel, 10%", rob["uniform_10pct"]))
    lines.append(_line("with controls", rob["controls"]))
    lines += [
        "",
        f"The controls fit leaves out {rob['controls']['n_null_controls']} rows with a null "
        "control.",
        "",
        "## The reading (declared in idea 0014 before the run)",
        "",
        f"l5_positive {rd['l5_positive']}, link_positive {rd['link_positive']}, near_zero "
        f"{rd['near_zero']}: verdict **{rd['verdict']}**.",
        "",
        "Rule: supports if L5 is positive (b > 0, RI p < 0.05) and L1 or L2 is positive (b > 0, "
        f"Holm p < 0.05); against if L5 is positive and both ci_high are below {NEAR_ZERO} with "
        "neither positive; else undecided.",
    ]
    if rd["l5_flat"]:
        lines += ["", LOW_LINE + "."]
    c = results["counts"]
    lines += ["", "## Counts inside h", "", "| Election | joined rows | no seat holder |"]
    lines.append("| --- | --- | --- |")
    for e in ELECTIONS:
        lines.append(f"| {e} | {c['joined_rows_h'][f'e{e}']} | {c['no_seat_rows_h'][f'e{e}']} |")
    lines += ["", "## Figures", ""]
    lines += [f"- [{name}](figures/{name})" for name in FIGURES]
    lines += [
        "",
        "## Caveats",
        "",
        "- S is not randomised.",
        "- Only two elections, both after amendments became mandatory (2015).",
        "- The money window ends in September of e+2.",
        "- S may proxy for local party organisation.",
        "- The idea was formed after campaign 0014's main run, on the same exploration half.",
        "- Nothing on the exploration half is a finding.",
    ]
    return "\n".join(lines)


def run(
    mayor: pl.DataFrame,
    amend: pl.DataFrame,
    record: dict[str, Any],
    draws: np.ndarray | None,
    out_dir: Path,
) -> tuple[str, dict[str, Any]]:
    """Estimates, the four figures in `out_dir/figures/`, and the summary text."""
    table, results = build_results(mayor, amend, record, draws)
    results["figures"] = {"count": write_figures(table, results, out_dir)}
    return summarize(results), results


# --- Entry point


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    record = gate_record(RECORDS)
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

        mayor, amend = load(reader("mayor_incumbency_panel"), reader("amendments_panel"), half)
    summary, results = run(mayor, amend, record, None, args.out_dir)
    write_results(args.out_dir, summary, results)


if __name__ == "__main__":
    main()
