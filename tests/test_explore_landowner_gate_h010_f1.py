import importlib.util
import json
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


fork = _load("landowner_gate_h010_f1", "0017_landowner_gate_h010_f1.py")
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
                    "itr_pre": 1.0,
                    "itr_lag": 1.0,
                    "itr_lag_control": 1.0,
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


def test_constants_match_the_parent_except_the_bandwidth():
    assert fork.H == 0.10
    assert fork.KERNEL == parent.KERNEL == "triangular"
    assert fork.SEED == parent.SEED == 20261203
    assert fork.DRAWS == parent.DRAWS == 2000
    assert fork.MAIN == parent.MAIN
    assert fork.RULE_FIELDS == parent.RULE_FIELDS


def test_the_fork_defines_no_copy_of_the_parent_estimator():
    source = (REPO / "explore" / "0017_landowner_gate_h010_f1.py").read_text(encoding="utf-8")
    assert "importlib" in source
    for name in ("def fit(", "def ri_draws(", "def ri_p(", "def kernel_weights(", "def flip("):
        assert name not in source


def test_the_columns_are_the_parents():
    assert fork.READ_COLUMNS == parent.READ_COLUMNS
    assert fork.COVARIATE_COLUMNS == parent.COVARIATE_COLUMNS


@pytest.mark.parametrize("seed", SEEDS)
def test_every_count_fit_and_reflip_gets_h_010(seed, monkeypatch):
    seen: dict[str, list[float]] = {"fit": [], "ri_draws": [], "counts_at": []}
    for name in seen:
        original = getattr(parent, name)

        def wrapper(*args, _name=name, _original=original, **kwargs):
            h = args[2] if _name != "counts_at" else args[2]
            seen[_name].append(h)
            return _original(*args, **kwargs)

        monkeypatch.setattr(parent, name, wrapper)
    panel, covariates = make_data(seed)
    fork.build_results(panel, covariates, draws_for(panel))
    for name, values in seen.items():
        assert values, name
        assert set(values) == {0.10}, name


@pytest.mark.parametrize("seed", SEEDS)
def test_rows_at_or_beyond_h_are_in_no_fit_and_the_count_is_exact(seed, monkeypatch):
    panel, covariates = make_data(seed)
    table = parent.join_covariates(parent.prepare(panel), covariates)
    margin = table["margin"].to_numpy()
    weights = parent.kernel_weights(margin, fork.H, fork.KERNEL)
    assert np.all(weights[np.abs(margin) >= 0.10] == 0)
    assert np.all(weights[np.abs(margin) < 0.10] > 0)

    rows_used: list[int] = []
    original = parent._sample

    def spy(*args, **kwargs):
        sample = original(*args, **kwargs)
        rows_used.append(int(np.max(np.abs(sample.margin), initial=0.0) >= 0.10))
        return sample

    monkeypatch.setattr(parent, "_sample", spy)
    results = fork.build_results(panel, covariates, draws_for(panel))
    assert rows_used and sum(rows_used) == 0
    expected = int(np.sum(np.abs(margin) < 0.10))
    assert results["counts"]["races_h"] == expected
    assert results["power"]["n_units"] <= expected


@pytest.mark.parametrize("seed", SEEDS)
def test_the_results_carry_every_parent_key_and_parse_as_strict_json(seed):
    panel, covariates = make_data(seed)
    draws = draws_for(panel)
    results = fork.build_results(panel, covariates, draws)
    assert results["design"]["h"] == 0.1
    assert results["design"]["kernel"] == "triangular"
    assert results["design"]["seed"] == parent.SEED
    assert results["design"]["draws"] == DRAWS
    original = parent.build_results(panel, covariates, draws)
    assert keys(results) == keys(original)
    assert json.loads(json.dumps(results, allow_nan=False)) == results


@pytest.mark.parametrize("seed", SEEDS)
def test_rows_outside_the_half_are_dropped_before_anything_else(seed):
    panel, covariates = make_data(seed, races=20)
    half = frozenset(code(i) for i in range(10))
    seen: list[set[str]] = []

    def read_panel(name: str, columns: list[str]) -> pl.DataFrame:
        return panel.filter(pl.col("election") == int(name.split("_")[1])).select(columns)

    def read_cov(name: str, columns: list[str]) -> pl.DataFrame:
        return covariates.filter(pl.col("election") == int(name.split("_")[1])).select(columns)

    loaded = parent.load_panel(fork.restricted(read_panel, half), half)
    cov_loaded = parent.load_covariates(fork.restricted(read_cov, half), half)
    for frame in (loaded, cov_loaded):
        seen.append(set(frame["cd_ibge"].to_list()))
        assert seen[-1] <= half
        assert seen[-1]
    assert parent.prepare(loaded).height == 10 * len(parent.MAIN)


def test_the_loaders_read_only_the_parents_columns():
    panel, covariates = make_data(0, races=5)
    asked: list[list[str]] = []

    def read(name: str, columns: list[str]) -> pl.DataFrame:
        asked.append(list(columns))
        source = panel if columns == parent.READ_COLUMNS else covariates
        return source.filter(pl.col("election") == int(name.split("_")[1])).select(columns)

    half = frozenset(code(i) for i in range(5))
    fork.parent.load_panel(fork.restricted(read, half), half)
    fork.parent.load_covariates(fork.restricted(read, half), half)
    assert asked[0] == parent.READ_COLUMNS
    assert asked[-1] == parent.COVARIATE_COLUMNS


@pytest.mark.parametrize("seed", SEEDS)
def test_the_summary_names_fork_f1_step_s2_and_h(seed):
    panel, covariates = make_data(seed)
    results = fork.build_results(panel, covariates, draws_for(panel))
    text = fork.summarize(results)
    assert "fork f1 of step s2" in text
    assert "h = 0.1," in text
    assert "h = 0.10" in text
    assert "step s1" not in text
    assert "never a finding" in text


def test_a_kill_rule_field_that_is_not_a_number_raises(monkeypatch):
    panel, covariates = make_data(0)
    monkeypatch.setattr(
        parent, "power_at", lambda *a, **k: {"sd": None, "mde": None, "mde_no_control": None}
    )
    with pytest.raises(fork.GateError):
        fork.build_results(panel, covariates, draws_for(panel))
