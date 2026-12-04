import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

REPO = Path(__file__).resolve().parents[1]


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, REPO / "explore" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


fork = _load("landowner_gate_pc_f3", "0017_landowner_gate_pc_f3.py")
parent = fork.parent
SEEDS = range(5)
DRAWS = 100


def code(i: int) -> str:
    return f"15{i:05d}"


def make_data(seed: int, races: int = 150) -> tuple[pl.DataFrame, pl.DataFrame]:
    """One panel row per race and election, and the incumbency panel (two rows per race)."""
    rng = np.random.default_rng(seed)
    panel_rows, cov_rows = [], []
    for e in parent.ELECTIONS:
        for i in range(races):
            m = float(rng.uniform(-0.2, 0.2))
            panel_rows.append(
                {
                    "election": e,
                    "cd_ibge": code(i),
                    "uf": "PA",
                    "northeast": int(rng.integers(0, 2)),
                    "main_cycle": 1,
                    "n_in_assets": 2,
                    "n_rural": 1,
                    "n_cms": int(rng.integers(0, 2)),
                    "margin_rural": m,
                    "party_rural": 11,
                    "margin_cms": float(rng.uniform(-0.2, 0.2)),
                    "population_e": float(np.exp(rng.normal(9, 1))),
                    "farm_ha": float(np.exp(rng.normal(8, 1))),
                    "itr_pre": float(np.exp(rng.normal(8, 1))),
                    "itr_lag": float(np.exp(rng.normal(8, 1))),
                    "itr_lag_control": float(np.exp(rng.normal(8, 1))),
                    "ln_itr_ha_pre": float(rng.normal(0, 1)),
                    "ln_itr_ha_lag": float(rng.normal(0, 1)),
                    "ln_itr_ha_lag_control": float(rng.normal(0, 1)),
                    "ln_itr_pc_pre": float(rng.normal(0, 1)),
                    "at_risk": bool(rng.integers(0, 2)),
                }
            )
            for party in (11, 12):
                cov_rows.append(
                    {
                        "election": e,
                        "cd_ibge": code(i),
                        "party": party,
                        "fin_female": bool(rng.integers(0, 2)),
                        "fin_age": float(np.round(rng.normal(50, 8))),
                        "fin_higher_ed": bool(rng.integers(0, 2)),
                        "finalist_eligible": bool(rng.integers(0, 2)),
                        "party_held_mayor_lag": bool(rng.integers(0, 2)),
                    }
                )
    return pl.DataFrame(panel_rows, infer_schema_length=None), pl.DataFrame(
        cov_rows, infer_schema_length=None
    )


def draws_for(panel: pl.DataFrame) -> np.ndarray:
    return parent.sign_draws(parent.n_races(parent.prepare(panel)), draws=DRAWS)


def keys(node, prefix=""):
    if isinstance(node, dict):
        out = set()
        for k, v in node.items():
            out |= keys(v, f"{prefix}{k}.")
        return out
    return {prefix.rstrip(".")}


def test_constants_and_columns_are_the_parents():
    assert fork.H == parent.H == 0.135
    assert fork.KERNEL == parent.KERNEL == "triangular"
    assert fork.SEED == parent.SEED == 20261203
    assert fork.DRAWS == parent.DRAWS == 2000
    assert fork.MAIN == parent.MAIN
    assert fork.RULE_FIELDS == parent.RULE_FIELDS
    assert fork.READ_COLUMNS == parent.READ_COLUMNS
    assert fork.COVARIATE_COLUMNS == parent.COVARIATE_COLUMNS


def test_the_fork_defines_no_copy_of_the_parent_estimator():
    source = (REPO / "explore" / "0017_landowner_gate_pc_f3.py").read_text(encoding="utf-8")
    assert "importlib" in source
    for name in ("def fit(", "def ri_draws(", "def ri_p(", "def kernel_weights(", "def flip("):
        assert name not in source


@pytest.mark.parametrize("seed", SEEDS)
def test_per_capita_columns_are_log_itr_over_population(seed):
    rng = np.random.default_rng(seed)
    n = 40
    lag = rng.uniform(0.5, 1e6, n)
    control = rng.uniform(0.5, 1e6, n)
    pop = rng.uniform(100, 1e5, n)
    lag[0], lag[1], lag[2] = 0.0, -5.0, np.nan
    control[3], control[4] = 0.0, -1.0
    pop[5], pop[6], pop[7] = 0.0, -10.0, np.nan
    table = pl.DataFrame(
        {"itr_lag": lag, "itr_lag_control": control, "population_e": pop}, nan_to_null=True
    )
    out = fork.add_per_capita(table)
    got_y = out["ln_itr_pc_lag"].to_list()
    got_c = out["ln_itr_pc_lag_control"].to_list()
    for i in range(n):
        ok_y = lag[i] > 0 and pop[i] > 0
        ok_c = control[i] > 0 and pop[i] > 0
        if ok_y:
            assert got_y[i] == pytest.approx(math.log(lag[i] / pop[i]))
        else:
            assert got_y[i] is None
        if ok_c:
            assert got_c[i] == pytest.approx(math.log(control[i] / pop[i]))
        else:
            assert got_c[i] is None


@pytest.mark.parametrize("seed", SEEDS)
def test_placebo_and_power_use_the_per_capita_columns(seed, monkeypatch):
    block_y: list[str] = []
    fit_calls: list[tuple[str, str | None]] = []
    ri_calls: list[tuple[str, str | None]] = []
    originals = {name: getattr(parent, name) for name in ("_fit_block", "fit", "ri_draws")}

    def block_spy(*args, **kwargs):
        block_y.append(args[2])
        return originals["_fit_block"](*args, **kwargs)

    def fit_spy(*args, **kwargs):
        fit_calls.append((args[1], kwargs.get("control")))
        return originals["fit"](*args, **kwargs)

    def ri_spy(*args, **kwargs):
        ri_calls.append((args[1], kwargs.get("control")))
        return originals["ri_draws"](*args, **kwargs)

    monkeypatch.setattr(parent, "_fit_block", block_spy)
    monkeypatch.setattr(parent, "fit", fit_spy)
    monkeypatch.setattr(parent, "ri_draws", ri_spy)
    panel, _ = make_data(seed)
    table = fork.add_per_capita(parent.prepare(panel))
    draws = draws_for(panel)
    placebo = fork.placebo_at(table, draws, fork.H)
    assert block_y[0] == "ln_itr_pc_pre"
    assert "ln_itr_ha_pre" not in block_y
    assert set(placebo) >= {"fail", "b", "se", "ri_p", "ln_itr_pc_pre", "at_risk"}
    fit_calls.clear()
    ri_calls.clear()
    power = fork.power_at(table, draws, fork.H)
    assert ("ln_itr_pc_lag", "ln_itr_pc_lag_control") in fit_calls
    assert ("ln_itr_pc_lag", "ln_itr_pc_lag_control") in ri_calls
    assert ("ln_itr_pc_lag", None) in ri_calls
    assert all(y == "ln_itr_pc_lag" for y, _ in fit_calls + ri_calls)
    assert set(power) == {"sd", "mde", "mde_no_control", "n_races", "n_units"}
    assert power["mde"] == pytest.approx(parent.MDE_K * power["sd"])


@pytest.mark.parametrize("seed", SEEDS)
def test_counts_and_balance_equal_the_parents(seed):
    panel, covariates = make_data(seed)
    draws = draws_for(panel)
    results = fork.build_results(panel, covariates, draws)
    table = parent.join_covariates(parent.prepare(panel), covariates)
    expected_counts = parent._clean(parent.counts_at(table, panel, parent.H, parent.KERNEL))
    expected_balance = parent._clean(parent.balance_at(table, draws, parent.H, parent.KERNEL))
    assert results["counts"] == expected_counts
    assert results["balance"] == expected_balance


@pytest.mark.parametrize("seed", SEEDS)
def test_the_results_carry_every_parent_key_and_parse_as_strict_json(seed):
    panel, covariates = make_data(seed)
    draws = draws_for(panel)
    results = fork.build_results(panel, covariates, draws)
    assert results["design"]["h"] == 0.135
    assert results["design"]["seed"] == parent.SEED
    assert results["design"]["draws"] == DRAWS
    original = parent.build_results(panel, covariates, draws)
    assert keys(results) == keys(original)
    assert json.loads(json.dumps(results, allow_nan=False)) == results


@pytest.mark.parametrize("seed", SEEDS)
def test_rows_outside_the_half_are_dropped_before_anything_else(seed):
    panel, covariates = make_data(seed, races=20)
    half = frozenset(code(i) for i in range(10))

    def read_panel(name: str, columns: list[str]) -> pl.DataFrame:
        return panel.filter(pl.col("election") == int(name.split("_")[1])).select(columns)

    def read_cov(name: str, columns: list[str]) -> pl.DataFrame:
        return covariates.filter(pl.col("election") == int(name.split("_")[1])).select(columns)

    loaded = parent.load_panel(fork.restricted(read_panel, half), half)
    cov_loaded = parent.load_covariates(fork.restricted(read_cov, half), half)
    for frame in (loaded, cov_loaded):
        seen = set(frame["cd_ibge"].to_list())
        assert seen
        assert seen <= half
    assert parent.prepare(loaded).height == 10 * len(parent.MAIN)


def test_the_loaders_read_only_the_parents_columns():
    panel, covariates = make_data(0, races=5)
    asked: list[list[str]] = []

    def read(name: str, columns: list[str]) -> pl.DataFrame:
        asked.append(list(columns))
        source = panel if columns == parent.READ_COLUMNS else covariates
        return source.filter(pl.col("election") == int(name.split("_")[1])).select(columns)

    half = frozenset(code(i) for i in range(5))
    parent.load_panel(fork.restricted(read, half), half)
    parent.load_covariates(fork.restricted(read, half), half)
    assert asked[0] == parent.READ_COLUMNS
    assert asked[-1] == parent.COVARIATE_COLUMNS


@pytest.mark.parametrize("seed", SEEDS)
def test_the_summary_names_fork_f3_step_s2_and_per_inhabitant(seed):
    panel, covariates = make_data(seed)
    results = fork.build_results(panel, covariates, draws_for(panel))
    text = fork.summarize(results)
    assert "fork f3 of step s2" in text
    assert "per inhabitant" in text
    assert "step s1" not in text
    assert "never a finding" in text
    assert "per hectare of year" not in text
    assert "ln_itr_ha_lag" not in text


def test_a_kill_rule_field_that_is_not_a_number_raises(monkeypatch):
    panel, covariates = make_data(0)
    monkeypatch.setattr(
        fork, "power_at", lambda *a, **k: {"sd": None, "mde": None, "mde_no_control": None}
    )
    with pytest.raises(fork.GateError):
        fork.build_results(panel, covariates, draws_for(panel))
