"""Tests for explore/0025_culture_gate_change_f1.py, on synthetic frames built here (fork f1)."""

import importlib.util
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "culture_gate_change_f1", REPO / "explore" / "0025_culture_gate_change_f1.py"
)
fk = importlib.util.module_from_spec(SPEC)
sys.modules["culture_gate_change_f1"] = fk
SPEC.loader.exec_module(fk)
pg = fk.parent

SEEDS = [1, 2, 3, 4, 5]
POP = 10_000.0


def mayor_rows(election, cd_ibge, party_a, party_b, margin, **cov):
    base = {
        "election": election,
        "cd_ibge": cd_ibge,
        "uf": "PA",
        "fin_female": 0.0,
        "fin_age": 50.0,
        "fin_higher_ed": 0.0,
        "party_held_mayor_lag": 0.0,
        "ln_pop": 9.0,
        "bench_fed": 1.0,
        **cov,
    }
    return [
        {**base, "party": party_a, "margin": margin, "win": margin > 0},
        {**base, "party": party_b, "margin": -margin, "win": margin < 0},
    ]


def spend_rows(cd_ibge, years, total, culture, reported=True, pop=POP):
    return [
        {
            "cd_ibge": cd_ibge,
            "year": y,
            "reported": reported,
            "total_spending": total,
            "culture": culture,
            "population": pop,
        }
        for y in years
    ]


def make_data(seed, per_election=300, plant_share=False):
    rng = np.random.default_rng(seed)
    c = float(rng.uniform(0.5, 2.0))
    panel, spend = [], []
    for e in pg.ELECTIONS:
        for i in range(per_election):
            m = float(rng.uniform(-0.2, 0.2))
            town = f"{e - 2000:02d}{i:05d}"
            parties = [("10", "20"), ("10" if i % 2 else "20", "5"), ("7", "8")][i % 3]
            a = abs(m)
            panel += mayor_rows(
                e,
                town,
                *parties,
                m,
                fin_female=0.2 + c * a,
                fin_higher_ed=0.3 + c * a,
                party_held_mayor_lag=0.4 + c * a,
                fin_age=40.0 + 20 * c * a,
                ln_pop=9.0 + c * a,
            )
            for y in range(2005, 2020):
                total = POP * math.exp(5 + 2 * c * a) * (1 + 0.1 * (y % 3))
                share = 0.02 + 0.05 * c * a + 0.01 * ((y * (i + 1)) % 5)
                share += 0.1 if plant_share and m > 0 else 0.0
                spend += spend_rows(town, [y], total, share * total)
    return pl.DataFrame(panel), pl.DataFrame(spend)


def one_town(culture, total, reported=(True, True, True)):
    rows = []
    for y, cu, to, rep in zip((2005, 2006, 2007), culture, total, reported, strict=True):
        rows += spend_rows("1500001", [y], to, cu, reported=rep)
    return pl.DataFrame(rows)


def reader(panel, spend):
    def read(manifest, pattern, columns):
        if manifest == "mayor_incumbency_panel":
            e = int(re.search(r"panel_(\d{4})", pattern).group(1))
            return panel.filter(pl.col("election") == e).select(columns)
        return spend.select(columns)

    return read


# --- Done when 1: the parent is loaded and its functions are called


def test_the_parent_is_loaded_and_its_functions_are_called(monkeypatch):
    assert pg.__name__ == "culture_gate_parent_change_f1"
    source = (REPO / "explore" / "0025_culture_gate_change_f1.py").read_text(encoding="utf-8")
    assert "def race_table" not in source
    assert "def validity" not in source
    assert "def placebo_block" not in source
    assert "def races" not in source
    panel, spend = make_data(1, per_election=60)
    calls = []
    for name in ("race_table", "validity", "placebo_block", "coverage"):
        real = getattr(pg, name)

        def spy(*a, _real=real, _name=name, **k):
            calls.append(_name)
            return _real(*a, **k)

        monkeypatch.setattr(pg, name, spy)
    real_races = pg.races

    def spy_races(*a, **k):
        calls.append("races")
        return real_races(*a, **k)

    monkeypatch.setattr(pg, "races", spy_races)
    fk.compute(panel, spend, n_draws=20)
    assert {"race_table", "races", "validity", "placebo_block", "coverage"} <= set(calls)


# --- Done when 2: pre_change


def test_pre_change_matches_a_hand_computation():
    spend = one_town([10.0, 40.0, 30.0], [100.0, 200.0, 300.0])
    got = fk.pre_change(spend, (2008,)).row(0, named=True)
    assert got["pre_change"] == pytest.approx((40 + 30) / (200 + 300) - 10 / 100)
    assert got["pre_share"] == pytest.approx(80 / 600)


@pytest.mark.parametrize("bad", [0, 1, 2])
def test_pre_change_is_null_when_a_year_does_not_count(bad):
    rep = [True, True, True]
    rep[bad] = False
    got = fk.pre_change(
        one_town([10.0, 40.0, 30.0], [100.0, 200.0, 300.0], reported=tuple(rep)), (2008,)
    ).row(0, named=True)
    assert got["pre_change"] is None
    assert got["pre_share"] is None
    totals = [100.0, 200.0, 300.0]
    totals[bad] = 0.0
    zero = fk.pre_change(one_town([10.0, 40.0, 30.0], totals), (2008,)).row(0, named=True)
    assert zero["pre_change"] is None
    assert zero["pre_share"] is None
    missing = one_town([10.0, 40.0, 30.0], [100.0, 200.0, 300.0]).filter(
        pl.col("year") != 2005 + bad
    )
    got = fk.pre_change(missing, (2008,)).row(0, named=True)
    assert got["pre_change"] is None


@pytest.mark.parametrize("seed", SEEDS)
def test_pre_change_is_non_null_on_exactly_the_rows_where_pre_share_is(seed):
    _, spend = make_data(seed, per_election=40)
    rng = np.random.default_rng(seed)
    keep = rng.random(spend.height) > 0.1
    spend = spend.with_columns(
        pl.Series("reported", keep),
        pl.when(pl.Series(keep))
        .then(pl.col("total_spending"))
        .otherwise(0.0)
        .alias("total_spending"),
    )
    got = fk.pre_change(spend)
    assert got["pre_share"].is_null().to_list() == got["pre_change"].is_null().to_list()
    assert got["pre_change"].is_not_null().sum() > 0
    assert got["pre_change"].is_null().sum() > 0


# --- Done when 3: 2020 and later rows are never used


@pytest.mark.parametrize("seed", SEEDS)
def test_extreme_rows_of_2020_or_later_change_nothing(seed):
    panel, spend = make_data(seed, per_election=60, plant_share=True)
    extra = spend.filter(pl.col("year") == 2019).with_columns(
        pl.lit(2021).cast(pl.Int64).alias("year"),
        (pl.col("culture") * 50 + 7).alias("culture"),
        (pl.col("total_spending") * 0.01 + 1).alias("total_spending"),
    )
    half = frozenset(spend["cd_ibge"].unique().to_list())
    a = fk.build(reader(panel, spend), half, n_draws=30)
    b = fk.build(reader(panel, pl.concat([spend, extra])), half, n_draws=30)
    a["coverage"] = b["coverage"] = None
    assert a == b
    both = pl.concat([spend, extra])
    assert fk.pre_change(both, (2020,)).equals(fk.pre_change(spend, (2020,)), null_equal=True)


# --- Done when 4: power


@pytest.mark.parametrize("seed", SEEDS)
def test_power_block_on_a_built_case(seed):
    panel, spend = make_data(seed)
    table = pg.race_table(panel, fk.pre_change(spend))
    draws = pg.ig.sign_draws(pg.ig.n_races(table), 80, seed)
    got = fk.power_block(table, draws)
    b_draws = pg.ig.ri_draws(table, "pre_change", pg.H, [list(pg.ELECTIONS)], draws, (1.0,))
    sd_b = float(np.std(b_draws[np.isfinite(b_draws)], ddof=1))
    inside = table.filter(pl.col("margin").abs() < pg.H).drop_nulls(["pre_share", "pre_change"])
    sd_level = float(np.std(inside["pre_share"].to_numpy(), ddof=1))
    sd_change = float(np.std(inside["pre_change"].to_numpy(), ddof=1))
    assert got["sd_b"] == pytest.approx(sd_b)
    assert got["mde"] == pytest.approx(pg.MDE_K * sd_b)
    assert got["sd_y"] == pytest.approx(sd_level)
    assert got["mde_sd"] == pytest.approx(pg.MDE_K * sd_b / sd_level)
    assert got["sd_change"] == pytest.approx(sd_change)
    assert got["sd_change"] != pytest.approx(got["sd_y"])
    assert got["mean_y"] == pytest.approx(float(inside["pre_change"].mean()))


def test_power_block_gives_no_power_when_the_level_share_does_not_vary():
    panel, _ = make_data(1, per_election=60)
    towns = panel["cd_ibge"].unique().to_list()
    spend = pl.DataFrame([r for t in towns for r in spend_rows(t, range(2005, 2020), 100.0, 50.0)])
    table = pg.race_table(panel, fk.pre_change(spend))
    draws = pg.ig.sign_draws(pg.ig.n_races(table), 40, 1)
    got = fk.power_block(table, draws)
    assert got["sd_y"] == 0
    assert got["mde_sd"] == pg.NO_POWER == 99.0


# --- Done when 5: blocks equal the parent's


@pytest.mark.parametrize("seed", SEEDS)
def test_counts_validity_and_placebo_equal_the_parents(seed):
    panel, spend = make_data(seed, plant_share=True)
    mine = fk.compute(panel, spend, n_draws=60, seed=seed)
    theirs = pg.compute(panel, spend, n_draws=60, seed=seed)
    counts = dict(mine["counts"])
    assert counts.pop("with_pre_change") == theirs["counts"]["with_pre_share"]
    rest = dict(theirs["counts"])
    rest.pop("with_pre_share")
    assert counts == rest
    assert mine["validity"] == theirs["validity"]
    assert mine["placebo"] == theirs["placebo"]
    assert mine["coverage"] == theirs["coverage"]
    assert "with_pre_share" not in mine["counts"]


# --- Done when 6: the exploration half


def test_restrict_drops_rows_outside_the_half_from_both_inputs():
    panel, spend = make_data(3, per_election=60)
    towns = sorted(panel["cd_ibge"].unique().to_list())
    half = frozenset(towns[::2])
    got = fk.build(reader(panel, spend), half, n_draws=20)
    assert got["coverage"]["towns"] == len(half)
    mayor = pg.load_mayor(reader(panel, spend), half)
    assert set(mayor["cd_ibge"].unique().to_list()) <= half
    inside = panel.filter(pl.col("cd_ibge").is_in(sorted(half)))
    assert got["counts"]["races_all"] <= inside.height


def test_the_main_function_uses_the_exploration_half():
    source = (REPO / "explore" / "0025_culture_gate_change_f1.py").read_text(encoding="utf-8")
    assert "exploration_municipalities(store, national=True)" in source
    assert "restrict(" in source


# --- Done when 7 and 8: results keys and types


@pytest.mark.parametrize("seed", SEEDS)
def test_results_json_has_every_key_with_its_type(seed, tmp_path):
    panel, spend = make_data(seed, per_election=150)
    got = fk.compute(panel, spend, n_draws=40, seed=seed)
    fk.write_results(tmp_path, fk.summarize(got), got)
    data = json.loads((tmp_path / "results.json").read_text(encoding="utf-8"))

    def keys(node):
        if isinstance(node, dict):
            for k, v in node.items():
                assert "." not in k
                keys(v)

    keys(data)

    def at(path):
        node = data
        for part in path.split("."):
            node = node[part]
        return node

    assert type(at("counts.races_h")) is int
    assert type(at("power.mde_sd")) is float
    assert type(at("validity.omnibus_p")) is float
    assert type(at("placebo.fail")) is int
    assert type(at("estimates.finite")) is bool
    for field in pg.RULE_FIELDS:
        assert at(field) is not None
    for field in ("sd_b", "mde", "sd_y", "sd_change", "mean_y"):
        assert type(at(f"power.{field}")) is float
    assert type(at("power.n_units")) is int
    for field in ("races_all", "with_share_lag", "with_pre_change"):
        assert type(at(f"counts.{field}")) is int
    summary = (tmp_path / "summary.md").read_text(encoding="utf-8")
    assert "fork f1" in summary
    assert "`pre_change`" in summary and "scaled by the SD of the level share" in summary
    assert "SD of `pre_change`" in summary
    assert "with `pre_change`" in summary and "with_pre_share" not in summary
    assert "This is a fork result, not a finding." in summary
    assert "function 13 is a budget line" in summary.lower()
    assert "A balance test that passes is not proof of balance." in summary


def test_a_rule_field_that_cannot_be_computed_raises():
    panel, spend = make_data(1, per_election=30)
    with pytest.raises(fk.GateError):
        fk.compute(panel.filter(pl.col("margin").abs() > 0.5), spend, n_draws=20)
