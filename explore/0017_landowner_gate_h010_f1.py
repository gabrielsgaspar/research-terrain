"""Fork f1 of step s2: the landowner-mayors gate at h = 0.10 (triangular kernel).

Idea 0017 (`research/ideas/0017-landowner-mayors.md`), campaign 0019
(`research/campaigns/0019-landowner-mayors/campaign.md`), fork f1 of step s2, decisions 0015
(forks) and 0017 (validity by the estimator, point 5: the declared robustness bandwidths). It
loads `explore/0017_landowner_gate.py` and runs its counts, balance, placebo and power blocks with
`h = 0.10` in place of `h = 0.135`. Nothing else differs: same data, columns, sample, seed,
re-flips, covariates, stand-in outcome and control. The exploration half only. s2's kill rules
apply unchanged. A fork's result is never a finding.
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
SEED = parent.SEED
DRAWS = parent.DRAWS
MAIN = parent.MAIN
RULE_FIELDS = parent.RULE_FIELDS
GateError = parent.GateError

H = 0.10
KERNEL = parent.KERNEL

PARENT_SOURCE = "campaign 0019 step s1"
FORK_SOURCE = (
    "campaign 0019 fork f1 of step s2, at h = 0.10 instead of h = 0.135 "
    "(a fork's result is never a finding)"
)


def build_results(
    panel: pl.DataFrame, covariates: pl.DataFrame, draws: np.ndarray
) -> dict[str, Any]:
    """Everything the gate reports, at h = 0.10. Raises `GateError` if a k1-k4 field fails."""
    table = parent.join_covariates(parent.prepare(panel), covariates)
    parent._check_draws(table, draws)
    results: dict[str, Any] = {
        "design": {"h": H, "kernel": KERNEL, "seed": SEED, "draws": int(draws.shape[0])},
        "counts": parent.counts_at(table, panel, H, KERNEL),
        "balance": parent.balance_at(table, draws, H, KERNEL),
        "placebo": parent.placebo_at(table, draws, H, KERNEL),
        "power": parent.power_at(table, draws, H, KERNEL),
    }
    finite = all(parent._all_finite(results[key]) for key in ("balance", "placebo", "power"))
    results["estimates"] = {"finite": finite}
    results = parent._clean(results)
    for field in RULE_FIELDS:
        value = parent._get(results, field)
        if value is None or isinstance(value, bool) or not isinstance(value, (int, float)):
            raise GateError(f"kill-rule field {field} is not a finite number")
    return results


def summarize(results: dict[str, Any]) -> str:
    """The parent's summary, with its source line saying this is fork f1 of step s2."""
    text = parent.summarize(results)
    if PARENT_SOURCE not in text:
        raise GateError("the parent summary no longer names its source line")
    return text.replace(PARENT_SOURCE, FORK_SOURCE)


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
