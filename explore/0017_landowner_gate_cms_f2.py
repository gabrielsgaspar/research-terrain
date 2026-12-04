"""Fork f2 of step s2: the landowner-mayors gate on the CMS-rule measure.

Idea 0017 (`research/ideas/0017-landowner-mayors.md`), campaign 0019
(`research/campaigns/0019-landowner-mayors/campaign.md`), fork f2 of step s2, decisions 0015
(forks) and 0017 (validity by the estimator). It loads `explore/0017_landowner_gate.py` and runs
its counts, balance, placebo and power blocks on the races with exactly one ruralist finalist
under Caldeira, Moreira and Silva's rule (`n_cms` 1, running variable `margin_cms`) in place of
the rule-based landholder (`n_rural` 1, `margin_rural`). The covariates of that finalist are
joined from `mayor_incumbency_panel` on (`election`, `cd_ibge`) and the finalist's `margin` equal
to `margin_cms`. Nothing else differs: same h, kernel, seed, re-flips, covariates, stand-in
outcome and control. The exploration half only. s2's kill rules apply unchanged. A fork's result
is never a finding.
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
# The finalist's `margin` is the running variable: predetermined, used only to match the finalist.
COVARIATE_COLUMNS = [*parent.COVARIATE_COLUMNS, "margin"]
SEED = parent.SEED
DRAWS = parent.DRAWS
MAIN = parent.MAIN
H = parent.H
KERNEL = parent.KERNEL
RULE_FIELDS = parent.RULE_FIELDS
GateError = parent.GateError
MARGIN_TOL = 1e-9

PARENT_SOURCE = "campaign 0019 step s1"
FORK_SOURCE = (
    "campaign 0019 fork f2 of step s2, on the CMS measure instead of the rule-based landholder "
    "(a fork's result is never a finding)"
)
PARENT_SAMPLE = (
    "exactly one rural finalist (`n_rural` 1), one row per race (the rural finalist's margin)"
)
FORK_SAMPLE = (
    "exactly one ruralist finalist under the CMS rule (`n_cms` 1), one row per race "
    "(the CMS finalist's margin, `margin_cms`), this being fork f2 of step s2, on the CMS measure"
)


def load_covariates(
    read: Callable[[str, list[str]], pl.DataFrame], half: frozenset[str]
) -> pl.DataFrame:
    """The 2012-2020 incumbency panels (`COVARIATE_COLUMNS` only), restricted after each read."""
    parts = [
        parent._typed(restrict(read(f"panel_{election}", list(COVARIATE_COLUMNS)), half))
        for election in MAIN
    ]
    return pl.concat(parts, how="vertical_relaxed")


def prepare_cms(panel: pl.DataFrame) -> pl.DataFrame:
    """The sample: 2012-2020 rows with `n_cms` 1, `margin` taken from `margin_cms`."""
    return parent.prepare(panel, margin="margin_cms", n_col="n_cms")


def join_covariates_cms(table: pl.DataFrame, covariates: pl.DataFrame) -> pl.DataFrame:
    """Add the CMS finalist's covariates (join on election, cd_ibge, `margin` = `margin_cms`).

    The match is within 1e-9. A race with no match, or with two matches (a tie), keeps null
    covariates and a null `joined`; there is one row per race. Adds `ln_pop` and `ln_farm_ha`.
    """
    right = (
        covariates.select(COVARIATE_COLUMNS)
        .drop("party")
        .with_columns(pl.col("margin").cast(pl.Float64).alias("margin_inc"))
        .drop("margin")
    )
    keys = table.select("election", "cd_ibge", "margin")
    matched = (
        keys.join(right, on=["election", "cd_ibge"], how="inner")
        .filter((pl.col("margin_inc") - pl.col("margin")).abs() <= MARGIN_TOL)
        .filter(pl.len().over("election", "cd_ibge") == 1)
        .drop("margin", "margin_inc")
        .with_columns(pl.lit(True).alias("joined"))
    )
    joined = table.join(matched, on=["election", "cd_ibge"], how="left")
    if joined.height != table.height:
        raise GateError("the covariate join changed the number of races")

    def log_of(name: str) -> pl.Expr:
        value = pl.col(name).cast(pl.Float64)
        return pl.when(value > 0).then(value.log()).otherwise(None)

    return joined.with_columns(
        log_of("population_e").alias("ln_pop"), log_of("farm_ha").alias("ln_farm_ha")
    )


def counts_cms(table: pl.DataFrame, panel: pl.DataFrame) -> dict[str, Any]:
    """The parent's counts on the CMS sample; the 2008 and 2024 counts use `n_cms`."""
    out = parent.counts_at(table, panel, H, KERNEL)
    for e in (2008, 2024):
        out[f"races_h_e{e}"] = int(parent._close_rows(panel, (e,), "n_cms", "margin_cms", H).height)
    return out


def build_results(
    panel: pl.DataFrame, covariates: pl.DataFrame, draws: np.ndarray
) -> dict[str, Any]:
    """Everything the gate reports, on the CMS sample. Raises `GateError` if a k1-k4 field fails."""
    table = join_covariates_cms(prepare_cms(panel), covariates)
    parent._check_draws(table, draws)
    results: dict[str, Any] = {
        "design": {"h": H, "kernel": KERNEL, "seed": SEED, "draws": int(draws.shape[0])},
        "counts": counts_cms(table, panel),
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
    """The parent's summary, saying this is fork f2 of step s2 on the CMS measure."""
    text = parent.summarize(results)
    for old in (PARENT_SAMPLE, PARENT_SOURCE):
        if old not in text:
            raise GateError("the parent summary no longer names its sample or source line")
    return text.replace(PARENT_SAMPLE, FORK_SAMPLE).replace(PARENT_SOURCE, FORK_SOURCE)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:
        panel = parent.load_panel(parent._reader(store, "landowner_mayor_panel", tmp), half)
        covariates = load_covariates(parent._reader(store, "mayor_incumbency_panel", tmp), half)
    draws = parent.sign_draws(parent.n_races(prepare_cms(panel)))
    results = build_results(panel, covariates, draws)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
