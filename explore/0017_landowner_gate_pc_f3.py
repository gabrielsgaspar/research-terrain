"""Fork f3 of step s2: the landowner-mayors gate with the ITR outcome per inhabitant.

Idea 0017 (`research/ideas/0017-landowner-mayors.md`), campaign 0019
(`research/campaigns/0019-landowner-mayors/campaign.md`), fork f3 of step s2, decision 0015
(forks). It loads `explore/0017_landowner_gate.py` and runs its placebo and power blocks on the
ITR per inhabitant (`population_e`) in place of the ITR per hectare of farmland. The placebo
outcome is `ln_itr_pc_pre`; the power stand-in is ln(`itr_lag` / `population_e`) with control
ln(`itr_lag_control` / `population_e`). Counts, balance, h, kernel, seed, re-flips, columns and
sample are the parent's. The exploration half only. s2's kill rules apply unchanged. A fork's
result is never a finding.
"""

from __future__ import annotations

import argparse
import importlib.util
import math
import os
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.storage import GCSStore

REPO = Path(__file__).resolve().parents[1]


def _load_parent() -> Any:
    name = "landowner_gate_0017_parent"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, REPO / "explore" / "0017_landowner_gate.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


parent = _load_parent()

READ_COLUMNS = parent.READ_COLUMNS
COVARIATE_COLUMNS = parent.COVARIATE_COLUMNS
H = parent.H
KERNEL = parent.KERNEL
SEED = parent.SEED
DRAWS = parent.DRAWS
MAIN = parent.MAIN
RULE_FIELDS = parent.RULE_FIELDS
GateError = parent.GateError

PLACEBO_Y = "ln_itr_pc_pre"
POWER_Y = "ln_itr_pc_lag"
POWER_CONTROL = "ln_itr_pc_lag_control"

PARENT_SOURCE = "campaign 0019 step s1"
FORK_SOURCE = (
    "campaign 0019 fork f3 of step s2, per inhabitant instead of per hectare "
    "(a fork's result is never a finding)"
)


def add_per_capita(table: pl.DataFrame) -> pl.DataFrame:
    """Add ln(ITR / `population_e`) for the lag stand-in and its control.

    Each is null when either part is null, 0 or below 0.
    """
    population = pl.col("population_e").cast(pl.Float64)

    def per_capita(name: str) -> pl.Expr:
        itr = pl.col(name).cast(pl.Float64)
        return pl.when((itr > 0) & (population > 0)).then((itr / population).log()).otherwise(None)

    return table.with_columns(
        per_capita("itr_lag").alias(POWER_Y), per_capita("itr_lag_control").alias(POWER_CONTROL)
    )


def placebo_at(
    table: pl.DataFrame, draws: np.ndarray, h: float, kernel: str = KERNEL
) -> dict[str, Any]:
    """The jump in the log ITR per inhabitant of year e-1 (k4); reported-only outcomes follow."""
    main, _ = parent._fit_block(table, draws, PLACEBO_Y, h, kernel)
    out: dict[str, Any] = {
        "fail": parent.placebo_fail(main["b"], main["ri_p"])
        if math.isfinite(main["b"]) and math.isfinite(main["ri_p"])
        else None,
        **main,
    }
    for name in parent.PLACEBO_REPORTED:
        out[name], _ = parent._fit_block(table, draws, name, h, kernel)
    return out


def power_at(
    table: pl.DataFrame, draws: np.ndarray, h: float, kernel: str = KERNEL
) -> dict[str, Any]:
    """The MDE on log ITR per inhabitant from the stand-in outcome read before the term (k2).

    Y = ln(`itr_lag` / `population_e`) with the control ln(`itr_lag_control` / `population_e`),
    one group of every main election. MDE = 2.80 x SD (ddof 1) of the finite re-flip draws of b.
    """
    groups = [list(MAIN)]
    fitted = parent.fit(table, POWER_Y, h, groups, kernel, control=POWER_CONTROL)
    with_control = parent.ri_draws(
        table, POWER_Y, h, groups, draws, (1.0,), kernel, control=POWER_CONTROL
    )
    without = parent.ri_draws(table, POWER_Y, h, groups, draws, (1.0,), kernel)

    def sd_of(values: np.ndarray) -> float:
        finite = values[np.isfinite(values)]
        return float(np.std(finite, ddof=1)) if finite.size > 1 else float("nan")

    sd = sd_of(with_control)
    return {
        "sd": sd,
        "mde": parent.MDE_K * sd,
        "mde_no_control": parent.MDE_K * sd_of(without),
        "n_races": fitted["n_races"],
        "n_units": fitted["n_units"],
    }


def build_results(
    panel: pl.DataFrame, covariates: pl.DataFrame, draws: np.ndarray
) -> dict[str, Any]:
    """Everything the gate reports, with placebo and power per inhabitant."""
    table = add_per_capita(parent.join_covariates(parent.prepare(panel), covariates))
    parent._check_draws(table, draws)
    results: dict[str, Any] = {
        "design": {"h": H, "kernel": KERNEL, "seed": SEED, "draws": int(draws.shape[0])},
        "counts": parent.counts_at(table, panel, H, KERNEL),
        "balance": parent.balance_at(table, draws, H, KERNEL),
        "placebo": placebo_at(table, draws, H, KERNEL),
        "power": power_at(table, draws, H, KERNEL),
    }
    finite = all(parent._all_finite(results[key]) for key in ("balance", "placebo", "power"))
    results["estimates"] = {"finite": finite}
    results = parent._clean(results)
    for field in RULE_FIELDS:
        value = parent._get(results, field)
        if value is None or isinstance(value, bool) or not isinstance(value, (int, float)):
            raise GateError(f"kill-rule field {field} is not a finite number")
    return results


_REPLACEMENTS = (
    (PARENT_SOURCE, FORK_SOURCE),
    (
        "## Placebo: jump in the log ITR per hectare of year e-1",
        "## Placebo: jump in the log ITR per inhabitant of year e-1",
    ),
    (
        "(`ln_itr_ha_lag`, control `ln_itr_ha_lag_control`)",
        "(ln(`itr_lag` / `population_e`), control ln(`itr_lag_control` / `population_e`))",
    ),
    (
        "- Nothing on the exploration half is a finding.",
        "- Nothing on the exploration half is a finding.\n"
        "- `with_stand_in_h` and `with_itr_pre_h` in the counts are the parent's, per hectare.",
    ),
)


def summarize(results: dict[str, Any]) -> str:
    """The parent's summary, saying this is fork f3 of step s2 and the outcome is per inhabitant."""
    text = parent.summarize(results)
    for old, new in _REPLACEMENTS:
        if old not in text:
            raise GateError(f"the parent summary no longer contains: {old}")
        text = text.replace(old, new)
    return text


def restricted(
    read: Callable[[str, list[str]], pl.DataFrame], half: frozenset[str]
) -> Callable[[str, list[str]], pl.DataFrame]:
    """A reader that restricts each file to the exploration half right after it is read."""

    def read_restricted(name: str, columns: list[str]) -> pl.DataFrame:
        return restrict(read(name, columns), half)

    return read_restricted


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:
        panel = parent.load_panel(
            restricted(parent._reader(store, "landowner_mayor_panel", tmp), half), half
        )
        covariates = parent.load_covariates(
            restricted(parent._reader(store, "mayor_incumbency_panel", tmp), half), half
        )
    draws = parent.sign_draws(parent.n_races(parent.prepare(panel)))
    results = build_results(panel, covariates, draws)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
