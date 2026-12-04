"""The landowner-mayors gate: counts, validity, the lagged placebo and power (idea 0017, s1).

Idea 0017 (`research/ideas/0017-landowner-mayors.md`), decisions 0017 (validity by the estimator),
0003 and 0011 (national scope, exploration half), campaign
`research/campaigns/0019-landowner-mayors/campaign.md`, step s1. The national exploration half
only: every panel file is restricted to it right after it is read, before anything else.

The sample is the close mayoral races of 2012, 2016 and 2020 where exactly one of the two
finalists holds rural land or cattle (`n_rural` 1). A race has one row: the rural finalist's
margin (`margin_rural`, that finalist's votes minus the other's, over the valid votes); the rural
finalist wins when the margin is above 0. At the fixed bandwidth h = 0.135 with a triangular
kernel the script counts the races, tests the balance of predetermined covariates with the
design's own weighted model, estimates the placebo jump in the log ITR per hectare of year e-1,
and computes the minimum detectable effect on log ITR per hectare from a stand-in outcome read
before the term. It reads no column measured after the election: `READ_COLUMNS` and
`COVARIATE_COLUMNS` hold the only columns taken from the two panels. Step s3 loads this script
and reuses its functions.

A re-flip multiplies a race's margin by one sign and recomputes `win` as flipped margin > 0;
|margin| does not change, so the kernel weights do not either. The 2,000 sign vectors (seed
20261203) are drawn once and reused for every estimate. The model is, per cell c (the election),
a_c + g_c margin + d_c win margin [+ k_c control], plus one `win` coefficient b_G per group G of
cells, fitted by weighted least squares with the kernel weights, standard errors clustered by
`cd_ibge` (CR1). Nothing on the exploration half is a finding.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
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

# The only columns read from `landowner_mayor_panel`: no outcome after the election.
READ_COLUMNS = [
    "election",
    "cd_ibge",
    "uf",
    "northeast",
    "main_cycle",
    "n_in_assets",
    "n_rural",
    "n_cms",
    "margin_rural",
    "party_rural",
    "margin_cms",
    "population_e",
    "farm_ha",
    "itr_pre",
    "itr_lag",
    "itr_lag_control",
    "ln_itr_ha_pre",
    "ln_itr_ha_lag",
    "ln_itr_ha_lag_control",
    "ln_itr_pc_pre",
    "at_risk",
]
# The only columns read from `mayor_incumbency_panel`: no `*_next`, no amendment money.
COVARIATE_COLUMNS = [
    "election",
    "cd_ibge",
    "party",
    "fin_female",
    "fin_age",
    "fin_higher_ed",
    "finalist_eligible",
    "party_held_mayor_lag",
]
ELECTIONS = (2008, 2012, 2016, 2020, 2024)
MAIN = (2012, 2016, 2020)
H = 0.135
KERNEL = "triangular"
DRAWS = 2000
SEED = 20261203
MDE_K = 2.80  # z 0.975 + z 0.80: two-sided alpha 0.05, power 80%
PLACEBO_B = 0.15
PLACEBO_P = 0.05
EDGE = 1e-12
PTOL = 1e-12
BALANCE = (
    "fin_female",
    "fin_age",
    "fin_higher_ed",
    "finalist_eligible",
    "party_held_mayor_lag",
    "ln_pop",
    "ln_farm_ha",
)
PLACEBO_REPORTED = ("ln_itr_pc_pre", "at_risk")
RULE_FIELDS = (
    "counts.races_h",
    "power.mde",
    "balance.omnibus_p",
    "placebo.fail",
)
FIT_FIELDS = ("b", "se", "ri_p", "n_units", "n_races")


class GateError(Exception):
    """The inputs cannot support the gate, or a kill-rule field could not be computed."""


# --- Reading


def _typed(frame: pl.DataFrame) -> pl.DataFrame:
    return frame.with_columns(pl.col("cd_ibge").cast(pl.Utf8), pl.col("election").cast(pl.Int64))


def load_panel(
    read: Callable[[str, list[str]], pl.DataFrame],
    half: frozenset[str],
    columns: list[str] = READ_COLUMNS,
) -> pl.DataFrame:
    """The five election panels, each restricted to the exploration half right after it is read.

    `read(name, columns)` returns one file of `landowner_mayor_panel` (`panel_2008` ...).
    """
    parts = [
        _typed(restrict(read(f"panel_{election}", list(columns)), half)) for election in ELECTIONS
    ]
    return pl.concat(parts, how="vertical_relaxed")


def load_covariates(
    read: Callable[[str, list[str]], pl.DataFrame], half: frozenset[str]
) -> pl.DataFrame:
    """The 2012-2020 panels of `mayor_incumbency_panel`, each restricted right after it is read."""
    parts = [
        _typed(restrict(read(f"panel_{election}", list(COVARIATE_COLUMNS)), half))
        for election in MAIN
    ]
    return pl.concat(parts, how="vertical_relaxed")


# --- Preparing the panel


def prepare(
    panel: pl.DataFrame,
    margin: str = "margin_rural",
    n_col: str = "n_rural",
    elections: Sequence[int] = MAIN,
) -> pl.DataFrame:
    """The sample, one row per race: `n_col` 1 rows of `elections` with a margin.

    Adds `margin`, `win` (margin > 0; a tie is not a win) and `race` = 0..R-1 over sorted
    (`election`, `cd_ibge`).
    """
    rows = panel.filter(
        pl.col("election").is_in(list(elections))
        & (pl.col(n_col).cast(pl.Float64) == 1)
        & pl.col(margin).is_not_null()
    ).with_columns(pl.col(margin).cast(pl.Float64).alias("margin"))
    rows = rows.sort("election", "cd_ibge")
    if rows.select("election", "cd_ibge").unique().height != rows.height:
        raise GateError("a race has more than one row: (election, cd_ibge) must be unique")
    return rows.with_columns(
        (pl.col("margin") > 0).alias("win"),
        pl.int_range(pl.len(), dtype=pl.Int64).alias("race"),
    )


def join_covariates(table: pl.DataFrame, covariates: pl.DataFrame) -> pl.DataFrame:
    """Add the rural finalist's covariates (join on election, cd_ibge, `party_rural` = `party`).

    An unjoined race keeps null covariates and a null `joined`. Adds `ln_pop` and `ln_farm_ha`
    (null when the value is 0, below 0 or null).
    """
    right = (
        covariates.select(COVARIATE_COLUMNS)
        .with_columns(
            pl.col("party").cast(pl.Utf8).alias("party_key"), pl.lit(True).alias("joined")
        )
        .drop("party")
    )
    if right.select("election", "cd_ibge", "party_key").unique().height != right.height:
        raise GateError("the incumbency panel has two rows for one (election, cd_ibge, party)")
    left = table.with_columns(pl.col("party_rural").cast(pl.Utf8).alias("party_key"))
    joined = left.join(right, on=["election", "cd_ibge", "party_key"], how="left").drop("party_key")
    if joined.height != table.height:
        raise GateError("the covariate join changed the number of races")

    def log_of(name: str) -> pl.Expr:
        value = pl.col(name).cast(pl.Float64)
        return pl.when(value > 0).then(value.log()).otherwise(None)

    return joined.with_columns(
        log_of("population_e").alias("ln_pop"), log_of("farm_ha").alias("ln_farm_ha")
    )


def n_races(table: pl.DataFrame) -> int:
    return table.select("election", "cd_ibge").unique().height


def sign_draws(races: int, draws: int = DRAWS, seed: int = SEED) -> np.ndarray:
    """One (`draws`, `races`) matrix of +1/-1, the same for every estimate."""
    rng = np.random.default_rng(seed)
    return (rng.integers(0, 2, size=(draws, races), dtype=np.int8) * 2 - 1).astype(np.int8)


def flip(margin: np.ndarray, race: np.ndarray, signs: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Re-flip: margin x the sign of its race, and `win` = flipped margin > 0.

    `signs` holds one sign per race, either one vector or a (draws, races) matrix.
    """
    flipped = signs[..., race].astype(float) * margin
    return flipped, flipped > 0


def kernel_weights(margin: Sequence[float] | np.ndarray, h: float, kernel: str) -> np.ndarray:
    """Kernel weight per row; 0 means the row is not in the fit.

    Triangular: 1 - |m| / h where |m| < h. Uniform: 1 where |m| <= h (+ 1e-12).
    """
    m = np.abs(np.asarray(margin, dtype=float))
    with np.errstate(invalid="ignore"):
        if kernel == "triangular":
            return np.where(m < h, 1.0 - m / h, 0.0)
        if kernel == "uniform":
            return np.where(m <= h + EDGE, 1.0, 0.0)
    raise GateError(f"unknown kernel {kernel!r}")


def _col(table: pl.DataFrame, name: str) -> np.ndarray:
    return table.get_column(name).cast(pl.Float64).fill_null(float("nan")).to_numpy()


def _check_draws(table: pl.DataFrame, draws: np.ndarray) -> None:
    if draws.ndim != 2 or draws.shape[1] != n_races(table):
        raise GateError(f"draws must have one column per race ({n_races(table)})")


# --- The model and randomisation inference


class Sample:
    """Rows of one fit: y, margin, kernel weight, race, cluster, cell and control, with groups."""

    def __init__(
        self,
        y: np.ndarray,
        margin: np.ndarray,
        weight: np.ndarray,
        rid: np.ndarray,
        cluster: np.ndarray,
        cell: np.ndarray,
        groups: Sequence[Sequence[Any]],
        n_null_y: int = 0,
        control: np.ndarray | None = None,
    ) -> None:
        self.y = y
        self.margin = margin
        self.weight = weight
        self.rid = rid
        self.control = control
        _, self.cluster = np.unique(cluster, return_inverse=True)
        self.n = int(y.size)
        self.g = int(self.cluster.max() + 1) if self.n else 0
        used = sorted({c for grp in groups for c in grp})
        self.masks = [(cell == c).astype(float) for c in used]
        self.group_masks = [np.isin(cell, list(grp)).astype(float) for grp in groups]
        self.n_groups = len(groups)
        self.k = (3 + (control is not None)) * len(used) + self.n_groups
        self.n_null_y = n_null_y

    def design(self, margin: np.ndarray) -> np.ndarray:
        """(n, K): per cell 1, margin, win x margin, control; then one win column per group."""
        win = (margin > 0).astype(float)
        cols = []
        for mask in self.masks:
            cols += [mask, mask * margin, mask * win * margin]
            if self.control is not None:
                cols.append(mask * self.control)
        cols += [win * mask for mask in self.group_masks]
        return np.column_stack(cols)


def _sample(
    table: pl.DataFrame,
    y: str,
    h: float,
    groups: Sequence[Sequence[Any]],
    kernel: str,
    cell: str,
    control: str | None = None,
) -> Sample:
    used = sorted({c for grp in groups for c in grp})
    margin_all = _col(table, "margin")
    inside = (kernel_weights(margin_all, h, kernel) > 0) & np.asarray(
        table.get_column(cell).is_in(used).fill_null(False).to_numpy()
    )
    sub = table.filter(pl.Series(inside))
    y_ok = sub.get_column(y).cast(pl.Float64).is_finite().fill_null(False)
    n_null = int(sub.height - y_ok.sum())
    ok = y_ok
    if control is not None:
        ok = ok & sub.get_column(control).cast(pl.Float64).is_finite().fill_null(False)
    sub = sub.filter(ok)
    margin = _col(sub, "margin")
    return Sample(
        _col(sub, y),
        margin,
        kernel_weights(margin, h, kernel),
        sub["race"].to_numpy(),
        sub["cd_ibge"].to_numpy(),
        sub.get_column(cell).to_numpy(),
        groups,
        n_null,
        _col(sub, control) if control is not None else None,
    )


def _solve(gram: np.ndarray, xy: np.ndarray) -> np.ndarray | None:
    """The normal-equation solution, or None if the system is singular."""
    if np.linalg.matrix_rank(gram) < gram.shape[0]:
        return None
    return np.linalg.solve(gram, xy)


def fit(
    table: pl.DataFrame,
    y: str,
    h: float,
    groups: Sequence[Sequence[Any]],
    kernel: str = KERNEL,
    cell: str = "election",
    control: str | None = None,
) -> dict[str, Any]:
    """The weighted model for column `y` on rows inside the kernel at `h` with a finite `y`.

    `groups` is a list of groups of `cell` values; rows outside every group are dropped. With
    `control`, rows need a finite control too, and each cell gets its own slope on it. Returns
    `b` and `se` (one per group), `cov` (their covariance matrix), `n_units`, `n_races` and
    `n_null_y` (rows in the kernel and the groups that have no Y). A singular design gives NaN.
    SEs are clustered by `cd_ibge` (CR1), factor G_c/(G_c-1) x (N-1)/(N-K).
    """
    sample = _sample(table, y, h, groups, kernel, cell, control)
    n_groups = len(groups)
    out: dict[str, Any] = {
        "b": np.full(n_groups, np.nan),
        "se": np.full(n_groups, np.nan),
        "cov": np.full((n_groups, n_groups), np.nan),
        "n_units": sample.n,
        "n_races": int(np.unique(sample.rid).size),
        "n_null_y": sample.n_null_y,
    }
    if sample.n <= sample.k:
        return out
    x = sample.design(sample.margin)
    gram = x.T @ (x * sample.weight[:, None])
    beta = _solve(gram, x.T @ (sample.weight * sample.y))
    if beta is None:
        return out
    out["b"] = beta[-n_groups:].copy()
    if sample.g < 2:
        return out
    resid = sample.y - x @ beta
    scores = x * (sample.weight * resid)[:, None]
    sums = np.column_stack(
        [np.bincount(sample.cluster, weights=scores[:, i]) for i in range(sample.k)]
    )
    bread = np.linalg.inv(gram)
    factor = sample.g / (sample.g - 1) * (sample.n - 1) / (sample.n - sample.k)
    cov = factor * (bread @ (sums.T @ sums) @ bread)
    out["cov"] = cov[-n_groups:, -n_groups:]
    var = np.diag(out["cov"])
    out["se"] = np.sqrt(np.where(var >= 0, var, np.nan))
    return out


def ri_draws(
    table: pl.DataFrame,
    y: str,
    h: float,
    groups: Sequence[Sequence[Any]],
    draws: np.ndarray,
    weights: Sequence[float],
    kernel: str = KERNEL,
    cell: str = "election",
    control: str | None = None,
) -> np.ndarray:
    """The draws of `weights` . b: the model refitted under every re-flip (NaN where singular)."""
    sample = _sample(table, y, h, groups, kernel, cell, control)
    w = np.asarray(weights, dtype=float)
    if w.size != len(groups):
        raise GateError("weights must have one entry per group")
    out = np.full(draws.shape[0], np.nan)
    if sample.n <= sample.k:
        return out
    wy = sample.weight * sample.y
    for i in range(draws.shape[0]):
        flipped, _ = flip(sample.margin, sample.rid, draws[i])
        x = sample.design(flipped)
        beta = _solve(x.T @ (x * sample.weight[:, None]), x.T @ wy)
        if beta is not None:
            out[i] = float(w @ beta[-len(groups) :])
    return out


def ri_p(observed: float, b_draws: np.ndarray) -> float:
    """(1 + #{|draw| >= |observed|}) / (draws + 1); NaN if the observed value is not finite."""
    if not math.isfinite(observed):
        return float("nan")
    with np.errstate(invalid="ignore"):
        hits = int(np.sum(np.abs(b_draws) >= abs(observed) - PTOL))
    return (1 + hits) / (b_draws.size + 1)


def _draw_p(b_draws: np.ndarray) -> np.ndarray:
    """Each draw's own p: #{draws with |b| >= its |b|} / (draws + 1); inf where not finite."""
    abs_draw = np.abs(b_draws)
    out = np.full(b_draws.size, np.inf)
    finite = np.isfinite(abs_draw)
    ordered = np.sort(abs_draw[finite])
    at_least = ordered.size - np.searchsorted(ordered, abs_draw[finite], side="left")
    out[finite] = at_least / (b_draws.size + 1)
    return out


# --- Counts, balance, placebo, power


def in_kernel(table: pl.DataFrame, h: float, kernel: str = KERNEL) -> pl.DataFrame:
    return table.filter(pl.Series(kernel_weights(_col(table, "margin"), h, kernel) > 0))


def _finite_rows(table: pl.DataFrame, *names: str) -> pl.DataFrame:
    mask = np.ones(table.height, dtype=bool)
    for name in names:
        mask &= np.isfinite(_col(table, name))
    return table.filter(pl.Series(mask, dtype=pl.Boolean))


def _close_rows(panel: pl.DataFrame, election: Sequence[int], n_col: str, margin: str, h: float):
    rows = panel.filter(
        pl.col("election").is_in(list(election)) & (pl.col(n_col).cast(pl.Float64) == 1)
    )
    return rows.filter(pl.Series(kernel_weights(_col(rows, margin), h, KERNEL) > 0))


def counts_at(
    table: pl.DataFrame, panel: pl.DataFrame, h: float, kernel: str = KERNEL
) -> dict[str, Any]:
    """The counts at `h` (k1): `table` is the sample (one row per race), `panel` every row read."""
    sub = in_kernel(table, h, kernel)
    out: dict[str, Any] = {"races_h": int(sub.height)}
    for e in MAIN:
        out[f"races_h_e{e}"] = int(sub.filter(pl.col("election") == e).height)
    out["races_h_northeast"] = int(
        sub.filter(pl.col("northeast").cast(pl.Float64).fill_null(0) == 1).height
    )
    out["wins_h"] = int(sub.filter(pl.col("win")).height)
    out["cms_races_h"] = int(_close_rows(panel, MAIN, "n_cms", "margin_cms", h).height)
    out["with_stand_in_h"] = int(_finite_rows(sub, "ln_itr_ha_lag", "ln_itr_ha_lag_control").height)
    out["with_itr_pre_h"] = int(_finite_rows(sub, "ln_itr_ha_pre").height)
    out["unjoined_h"] = int(sub.filter(pl.col("joined").is_null()).height)
    for e in (2008, 2024):
        out[f"races_h_e{e}"] = int(_close_rows(panel, (e,), "n_rural", "margin_rural", h).height)
    return out


def _fit_block(
    table: pl.DataFrame, draws: np.ndarray, y: str, h: float, kernel: str
) -> tuple[dict[str, Any], np.ndarray]:
    """b, se, RI p, units and races of one outcome in one group of every main election."""
    groups = [list(MAIN)]
    result = fit(table, y, h, groups, kernel)
    b, se = float(result["b"][0]), float(result["se"][0])
    b_draws = ri_draws(table, y, h, groups, draws, (1.0,), kernel)
    block = {
        "b": b,
        "se": se,
        "ri_p": ri_p(b, b_draws),
        "n_units": result["n_units"],
        "n_races": result["n_races"],
    }
    return block, b_draws


def balance_at(
    table: pl.DataFrame,
    draws: np.ndarray,
    h: float,
    kernel: str = KERNEL,
    covariates: Sequence[str] = BALANCE,
) -> dict[str, Any]:
    """The jump at the cutoff in each predetermined covariate, with randomisation p-values (k3).

    A row with a null covariate leaves that covariate only. The omnibus p is (1 + #{draws whose
    smallest p <= the observed smallest p}) / (draws + 1), each draw's p taken from the same draws.
    """
    names = list(covariates)
    cov_out: dict[str, Any] = {}
    p_obs = np.full(len(names), np.nan)
    p_draw = np.full((draws.shape[0], len(names)), np.inf)
    for j, name in enumerate(names):
        block, b_draws = _fit_block(table, draws, name, h, kernel)
        p_obs[j] = block["ri_p"]
        p_draw[:, j] = _draw_p(b_draws)
        cov_out[name] = block
    out: dict[str, Any] = {
        "omnibus_p": float("nan"),
        "min_p": float("nan"),
        "min_p_covariate": None,
        "covariates": cov_out,
    }
    if np.isfinite(p_obs).any():
        j = int(np.nanargmin(p_obs))
        out["min_p"] = float(p_obs[j])
        out["min_p_covariate"] = names[j]
        draw_min = p_draw.min(axis=1)
        out["omnibus_p"] = (1 + int(np.sum(draw_min <= p_obs[j] + PTOL))) / (draws.shape[0] + 1)
    return out


def placebo_fail(b: float, p: float) -> int:
    """1 if |b| > 0.15 and the randomisation p < 0.05, else 0 (k4)."""
    if not (math.isfinite(b) and math.isfinite(p)):
        raise GateError("the placebo b or its p is not a finite number")
    return int(abs(b) > PLACEBO_B and p < PLACEBO_P)


def placebo_at(
    table: pl.DataFrame, draws: np.ndarray, h: float, kernel: str = KERNEL
) -> dict[str, Any]:
    """The jump in the log ITR per hectare of year e-1 (k4); two reported-only outcomes follow."""
    main, _ = _fit_block(table, draws, "ln_itr_ha_pre", h, kernel)
    out: dict[str, Any] = {
        "fail": placebo_fail(main["b"], main["ri_p"])
        if math.isfinite(main["b"]) and math.isfinite(main["ri_p"])
        else None,
        **main,
    }
    for name in PLACEBO_REPORTED:
        out[name], _ = _fit_block(table, draws, name, h, kernel)
    return out


def power_at(
    table: pl.DataFrame, draws: np.ndarray, h: float, kernel: str = KERNEL
) -> dict[str, Any]:
    """The MDE on log ITR per hectare from the stand-in outcome read before the term (k2).

    Y = `ln_itr_ha_lag` with the control `ln_itr_ha_lag_control`, one group of every main
    election. MDE = 2.80 x SD (ddof 1) of the finite re-flip draws of b.
    """
    groups = [list(MAIN)]
    control = "ln_itr_ha_lag_control"
    fitted = fit(table, "ln_itr_ha_lag", h, groups, kernel, control=control)
    with_control = ri_draws(
        table, "ln_itr_ha_lag", h, groups, draws, (1.0,), kernel, control=control
    )
    without = ri_draws(table, "ln_itr_ha_lag", h, groups, draws, (1.0,), kernel)

    def sd_of(values: np.ndarray) -> float:
        finite = values[np.isfinite(values)]
        return float(np.std(finite, ddof=1)) if finite.size > 1 else float("nan")

    sd = sd_of(with_control)
    return {
        "sd": sd,
        "mde": MDE_K * sd,
        "mde_no_control": MDE_K * sd_of(without),
        "n_races": fitted["n_races"],
        "n_units": fitted["n_units"],
    }


# --- Results


def _all_finite(value: Any) -> bool:
    if isinstance(value, dict):
        return all(_all_finite(v) for v in value.values())
    if isinstance(value, (list, tuple)):
        return all(_all_finite(v) for v in value)
    if value is None:
        return False
    if isinstance(value, (float, np.floating)):
        return bool(np.isfinite(value))
    return True


def _clean(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): _clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value]
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (float, np.floating)):
        return float(value) if np.isfinite(value) else None
    if isinstance(value, np.integer):
        return int(value)
    return value


def _get(results: dict[str, Any], dotted: str) -> Any:
    node: Any = results
    for part in dotted.split("."):
        node = node[part]
    return node


def build_results(
    panel: pl.DataFrame, covariates: pl.DataFrame, draws: np.ndarray
) -> dict[str, Any]:
    """Everything the gate reports. Raises `GateError` if a k1-k4 field is not a number."""
    table = join_covariates(prepare(panel), covariates)
    _check_draws(table, draws)
    results: dict[str, Any] = {
        "design": {"h": H, "kernel": KERNEL, "seed": SEED, "draws": int(draws.shape[0])},
        "counts": counts_at(table, panel, H),
        "balance": balance_at(table, draws, H),
        "placebo": placebo_at(table, draws, H),
        "power": power_at(table, draws, H),
    }
    finite = all(_all_finite(results[key]) for key in ("balance", "placebo", "power"))
    results["estimates"] = {"finite": finite}
    results = _clean(results)
    for field in RULE_FIELDS:
        value = _get(results, field)
        if value is None or isinstance(value, bool) or not isinstance(value, (int, float)):
            raise GateError(f"kill-rule field {field} is not a finite number")
    return results


# --- Summary


def _fmt(value: float | None, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def _fit_row(label: str, v: dict[str, Any]) -> str:
    return (
        f"| {label} | {_fmt(v['b'])} | {_fmt(v['se'])} | {_fmt(v['ri_p'])} "
        f"| {v['n_units']} | {v['n_races']} |"
    )


def summarize(results: dict[str, Any]) -> str:
    d, c, bal = results["design"], results["counts"], results["balance"]
    plc, power = results["placebo"], results["power"]
    lines = [
        "## Design",
        "",
        f"h = {d['h']}, {d['kernel']} kernel, seed {d['seed']}, {d['draws']} re-flips. "
        "Sample: close mayoral races of 2012, 2016 and 2020 with exactly one rural finalist "
        "(`n_rural` 1), one row per race (the rural finalist's margin), national exploration half. "
        "Source: idea 0017, campaign 0019 step s1, decision 0017. Fixed before any data was read.",
        f"Races at h: {c['races_h']}; omnibus balance p {_fmt(bal['omnibus_p'])}; "
        f"placebo.fail {plc['fail']}; MDE {_fmt(power['mde'])} log points; "
        f"all finite: {results['estimates']['finite']}.",
        "",
        "## Counts",
        "",
        "| Count | Races |",
        "| --- | --- |",
    ]
    lines += [f"| {key} | {value} |" for key, value in c.items()]
    lines += [
        "",
        "## Balance",
        "",
        "| Covariate | b | SE | randomisation p | rows | races |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    lines += [_fit_row(name, v) for name, v in bal["covariates"].items()]
    lines += [
        "",
        f"Omnibus p {_fmt(bal['omnibus_p'])}; smallest p {_fmt(bal['min_p'])} "
        f"({bal['min_p_covariate'] or 'n/a'}).",
        "",
        "## Placebo: jump in the log ITR per hectare of year e-1",
        "",
        f"b {_fmt(plc['b'])}, SE {_fmt(plc['se'])}, randomisation p {_fmt(plc['ri_p'])}, "
        f"{plc['n_units']} rows in {plc['n_races']} races. placebo.fail = {plc['fail']} "
        "(1 only if |b| > 0.15 and p < 0.05).",
        "",
        "| Outcome (reported only) | b | SE | randomisation p | rows | races |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    lines += [_fit_row(name, plc[name]) for name in PLACEBO_REPORTED]
    lines += [
        "",
        "## Power",
        "",
        f"SD of b over the re-flip draws {_fmt(power['sd'])}; MDE = 2.80 x SD = "
        f"{_fmt(power['mde'])} log points ({_fmt(power['mde_no_control'])} without the control), "
        f"{power['n_units']} rows in {power['n_races']} races. The MDE uses the stand-in outcome "
        "read before the term (`ln_itr_ha_lag`, control `ln_itr_ha_lag_control`); the real outcome "
        "is not read here.",
        "",
        "## Caveats",
        "",
        "- A balance test that passes is not proof of balance.",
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


def _reader(store: GCSStore, manifest: str, tmp: str) -> Callable[[str, list[str]], pl.DataFrame]:
    def read(name: str, columns: list[str]) -> pl.DataFrame:
        remote = _paths(manifest, rf"{name}\.parquet$")[0]
        local = Path(tmp) / f"{manifest}_{Path(remote).name}"
        store.download(remote, local)
        frame = pl.read_parquet(local, columns=columns)
        local.unlink()
        return frame

    return read


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:
        panel = load_panel(_reader(store, "landowner_mayor_panel", tmp), half)
        covariates = load_covariates(_reader(store, "mayor_incumbency_panel", tmp), half)
    draws = sign_draws(n_races(prepare(panel)))
    results = build_results(panel, covariates, draws)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
