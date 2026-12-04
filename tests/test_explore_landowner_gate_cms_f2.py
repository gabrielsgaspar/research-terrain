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


fork = _load("landowner_gate_cms_f2", "0017_landowner_gate_cms_f2.py")
parent = fork.parent
SEEDS = range(5)
DRAWS = 100


def code(i: int) -> str:
    return f"15{i:05d}"


def make_data(seed: int, races: int = 150) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Panel rows per race and election; incumbency rows: the CMS finalist and the other one."""
    rng = np.random.default_rng(seed)
    panel_rows, cov_rows = [], []
    for e in parent.ELECTIONS:
        for i in range(races):
            m = float(rng.uniform(-0.2, 0.2))
            n_cms = int(rng.integers(0, 3))
            panel_rows.append(
                {
                    "election": e,
                    "cd_ibge": code(i),
                    "uf": "PA",
                    "northeast": int(rng.integers(0, 2)),
                    "main_cycle": 1,
                    "n_in_assets": 2,
                    "n_rural": int(rng.integers(0, 3)),
                    "n_cms": n_cms,
                    "margin_rural": float(rng.uniform(-0.2, 0.2)),
                    "party_rural": 11,
                    "margin_cms": m,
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
            for party, margin in ((11, m), (12, -m)):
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
                        "margin": margin,
                    }
                )
    return pl.DataFrame(panel_rows, infer_schema_length=None), pl.DataFrame(
        cov_rows, infer_schema_length=None
    )


def draws_for(panel: pl.DataFrame) -> np.ndarray:
    return parent.sign_draws(parent.n_races(fork.prepare_cms(panel)), draws=DRAWS)


def keys(node, prefix=""):
    if isinstance(node, dict):
        out = set()
        for k, v in node.items():
            out |= keys(v, f"{prefix}{k}.")
        return out
    return {prefix.rstrip(".")}


def test_constants_and_columns():
    assert fork.READ_COLUMNS == parent.READ_COLUMNS
    assert fork.COVARIATE_COLUMNS == [*parent.COVARIATE_COLUMNS, "margin"]
    for name in fork.READ_COLUMNS + fork.COVARIATE_COLUMNS:
        assert not name.endswith("_next")
        assert "post" not in name
    assert (fork.H, fork.KERNEL, fork.SEED, fork.DRAWS) == (0.135, "triangular", 20261203, 2000)
    assert fork.RULE_FIELDS == parent.RULE_FIELDS


def test_the_fork_defines_no_copy_of_the_parent_estimator():
    source = (REPO / "explore" / "0017_landowner_gate_cms_f2.py").read_text(encoding="utf-8")
    assert "importlib" in source
    for name in ("def fit(", "def ri_draws(", "def ri_p(", "def kernel_weights(", "def flip("):
        assert name not in source


@pytest.mark.parametrize("seed", SEEDS)
def test_the_sample_is_2012_to_2020_rows_with_one_cms_finalist(seed):
    panel, _ = make_data(seed)
    table = fork.prepare_cms(panel)
    expected = panel.filter(pl.col("election").is_in([2012, 2016, 2020]) & (pl.col("n_cms") == 1))
    assert table.height == expected.height > 0
    assert set(table["election"].to_list()) <= {2012, 2016, 2020}
    assert set(table["n_cms"].to_list()) == {1}
    assert table.sort("election", "cd_ibge")["margin"].to_list() == (
        expected.sort("election", "cd_ibge")["margin_cms"].to_list()
    )


@pytest.mark.parametrize("seed", SEEDS)
def test_zero_or_two_finalists_and_2008_2024_are_in_no_fit(seed, monkeypatch):
    panel, covariates = make_data(seed)
    allowed = panel.filter(pl.col("election").is_in([2012, 2016, 2020]) & (pl.col("n_cms") == 1))
    allowed_races = {(e, c) for e, c in zip(allowed["election"], allowed["cd_ibge"], strict=True)}
    used: list[set[tuple[int, str]]] = []
    original = parent._sample

    def spy(table, *args, **kwargs):
        sample = original(table, *args, **kwargs)
        used.append(
            {
                (e, c)
                for e, c, r in zip(table["election"], table["cd_ibge"], table["race"], strict=True)
                if r in set(sample.rid.tolist())
            }
        )
        return sample

    monkeypatch.setattr(parent, "_sample", spy)
    fork.build_results(panel, covariates, draws_for(panel))
    assert used
    for races in used:
        assert races <= allowed_races


@pytest.mark.parametrize("seed", SEEDS)
def test_join_matches_by_margin_and_leaves_unmatched_races_null(seed):
    panel, covariates = make_data(seed, races=30)
    table = fork.prepare_cms(panel)
    # race 0: remove its incumbency rows (no match); race 1: shift one margin within tolerance;
    # race 2: shift it beyond tolerance (no match).
    target = table.sort("election", "cd_ibge").head(3)
    (e0, c0), (e1, c1), (e2, c2) = (
        (r["election"], r["cd_ibge"]) for r in target.iter_rows(named=True)
    )
    m1 = float(target["margin"][1])
    m2 = float(target["margin"][2])
    keep = ~((pl.col("election") == e0) & (pl.col("cd_ibge") == c0))
    cov = covariates.filter(keep).with_columns(
        pl.when((pl.col("election") == e1) & (pl.col("cd_ibge") == c1) & (pl.col("party") == 11))
        .then(m1 + 5e-10)
        .when((pl.col("election") == e2) & (pl.col("cd_ibge") == c2) & (pl.col("party") == 11))
        .then(m2 + 1e-6)
        .otherwise(pl.col("margin"))
        .alias("margin")
    )
    cov = cov.filter(
        ~((pl.col("election") == e2) & (pl.col("cd_ibge") == c2) & (pl.col("party") == 12))
    )
    joined = fork.join_covariates_cms(table, cov)
    assert joined.height == table.height
    assert joined.select("election", "cd_ibge").unique().height == table.height

    def row(e, c):
        return joined.filter((pl.col("election") == e) & (pl.col("cd_ibge") == c)).row(
            0, named=True
        )

    assert row(e0, c0)["joined"] is None and row(e0, c0)["fin_age"] is None
    assert row(e1, c1)["joined"] is True and row(e1, c1)["fin_age"] is not None
    assert row(e2, c2)["joined"] is None and row(e2, c2)["fin_age"] is None
    # the sample's margin is the CMS margin, never the incumbency one
    assert joined.sort("election", "cd_ibge")["margin"].to_list() == (
        table.sort("election", "cd_ibge")["margin"].to_list()
    )
    unjoined = int(joined.filter(pl.col("joined").is_null()).height)
    assert 2 <= unjoined
    # a matched race takes the covariates of the finalist whose margin equals margin_cms
    full = fork.join_covariates_cms(table, covariates)
    one = full.row(0, named=True)
    source = covariates.filter(
        (pl.col("election") == one["election"])
        & (pl.col("cd_ibge") == one["cd_ibge"])
        & (pl.col("party") == 11)
    ).row(0, named=True)
    assert one["fin_age"] == source["fin_age"]
    assert "ln_pop" in full.columns and "ln_farm_ha" in full.columns


def test_a_tied_race_stays_one_row_with_null_covariates():
    panel, covariates = make_data(0, races=10)
    table = fork.prepare_cms(panel)
    first = table.sort("election", "cd_ibge").row(0, named=True)
    panel = panel.with_columns(
        pl.when((pl.col("election") == first["election"]) & (pl.col("cd_ibge") == first["cd_ibge"]))
        .then(0.0)
        .otherwise(pl.col("margin_cms"))
        .alias("margin_cms")
    )
    covariates = covariates.with_columns(
        pl.when((pl.col("election") == first["election"]) & (pl.col("cd_ibge") == first["cd_ibge"]))
        .then(0.0)
        .otherwise(pl.col("margin"))
        .alias("margin")
    )
    table = fork.prepare_cms(panel)
    joined = fork.join_covariates_cms(table, covariates)
    assert joined.height == table.height
    tied = joined.filter(
        (pl.col("election") == first["election"]) & (pl.col("cd_ibge") == first["cd_ibge"])
    )
    assert tied.height == 1 and tied["joined"][0] is None


@pytest.mark.parametrize("seed", SEEDS)
def test_rows_outside_the_half_are_dropped_before_anything_else(seed):
    panel, covariates = make_data(seed, races=20)
    half = frozenset(code(i) for i in range(10))

    def read_panel(name: str, columns: list[str]) -> pl.DataFrame:
        return panel.filter(pl.col("election") == int(name.split("_")[1])).select(columns)

    def read_cov(name: str, columns: list[str]) -> pl.DataFrame:
        return covariates.filter(pl.col("election") == int(name.split("_")[1])).select(columns)

    asked: list[list[str]] = []

    def spy(name: str, columns: list[str]) -> pl.DataFrame:
        asked.append(list(columns))
        return read_cov(name, columns)

    loaded = parent.load_panel(read_panel, half)
    cov_loaded = fork.load_covariates(spy, half)
    assert asked and all(a == fork.COVARIATE_COLUMNS for a in asked)
    for frame in (loaded, cov_loaded):
        seen = set(frame["cd_ibge"].to_list())
        assert seen and seen <= half
    assert set(cov_loaded.columns) == set(fork.COVARIATE_COLUMNS)


@pytest.mark.parametrize("seed", SEEDS)
def test_results_carry_every_parent_key_and_parse_as_strict_json(seed):
    panel, covariates = make_data(seed)
    draws = draws_for(panel)
    results = fork.build_results(panel, covariates, draws)
    parent_results = parent.build_results(panel, covariates.drop("margin"), draws_parent(panel))
    assert keys(parent_results) <= keys(results)
    assert results["design"]["h"] == 0.135
    assert results["design"]["draws"] == DRAWS
    assert json.loads(json.dumps(results, allow_nan=False)) == results
    assert results["counts"]["races_h"] == results["counts"]["cms_races_h"]
    assert results["counts"]["unjoined_h"] == 0


def draws_parent(panel: pl.DataFrame) -> np.ndarray:
    return parent.sign_draws(parent.n_races(parent.prepare(panel)), draws=DRAWS)


@pytest.mark.parametrize("seed", SEEDS)
def test_the_summary_names_fork_f2_step_s2_and_the_cms_measure(seed):
    panel, covariates = make_data(seed)
    results = fork.build_results(panel, covariates, draws_for(panel))
    text = fork.summarize(results)
    assert "fork f2 of step s2" in text
    assert "CMS" in text
    assert "step s1" not in text
    assert "`n_rural` 1" not in text
    assert "never a finding" in text


def test_a_kill_rule_field_that_is_not_a_number_raises(monkeypatch):
    panel, covariates = make_data(0)
    monkeypatch.setattr(
        parent, "power_at", lambda *a, **k: {"sd": None, "mde": None, "mde_no_control": None}
    )
    with pytest.raises(fork.GateError):
        fork.build_results(panel, covariates, draws_for(panel))
