"""Tests for explore/0025_culture_gate.py, on synthetic frames built here (idea 0025, s1)."""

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
    "culture_gate", REPO / "explore" / "0025_culture_gate.py"
)
cg = importlib.util.module_from_spec(SPEC)
sys.modules["culture_gate"] = cg
SPEC.loader.exec_module(cg)

SEEDS = [1, 2, 3, 4, 5]
POP = 10_000.0


# --- Synthetic inputs


def mayor_rows(election, cd_ibge, party_a, party_b, margin, **cov):
    """The two finalist rows of one race; `party_a` has `margin`."""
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


def make_data(seed, plant_female=False, plant_share=False, per_election=450):
    """Races of three kinds (both, one, none of the parties). Every predetermined value is a
    linear function of |margin|, so with nothing planted the jump is 0 and the p is 1; the planted
    jump is in `fin_female` or in the culture share."""
    rng = np.random.default_rng(seed)
    c = float(rng.uniform(0.5, 2.0))
    panel, spend = [], []
    for e in cg.ELECTIONS:
        for i in range(per_election):
            kind = i % 3
            m = float(rng.uniform(-0.2, 0.2))
            town = f"{e - 2000:02d}{i:05d}"
            parties = [("10", "20"), ("10" if i % 2 else "20", "5"), ("7", "8")][kind]
            a = abs(m)
            female = float(m > 0) if plant_female else 0.2 + c * a
            panel += mayor_rows(
                e,
                town,
                *parties,
                m,
                fin_female=female,
                fin_higher_ed=0.3 + c * a,
                party_held_mayor_lag=0.4 + c * a,
                fin_age=40.0 + 20 * c * a,
                ln_pop=9.0 + c * a,
            )
            total = POP * math.exp(5 + 2 * c * a)
            share = 0.02 + 0.05 * c * a + (0.1 if plant_share and m > 0 else 0.0)
            spend += spend_rows(town, range(2005, 2020), total, share * total)
    return pl.DataFrame(panel), pl.DataFrame(spend)


# --- Done when 1: races, the loaded model, validity


def test_races_keep_only_one_finalist_of_10_or_20_as_one_row():
    rows = []
    rows += mayor_rows(2012, "1500001", "10", "20", 0.05)  # both
    rows += mayor_rows(2012, "1500002", "10", "5", 0.05)  # one: party 10 kept
    rows += mayor_rows(2012, "1500003", "7", "20", -0.04)  # one: party 20 kept
    rows += mayor_rows(2012, "1500004", "7", "8", 0.05)  # none
    kept = cg.races(pl.DataFrame(rows))
    assert kept.height == 2
    assert dict(zip(kept["cd_ibge"], kept["party"], strict=True)) == {
        "1500002": "10",
        "1500003": "20",
    }
    # the party-20 row of the third race has margin +0.04 (the other finalist has -0.04)
    assert dict(zip(kept["cd_ibge"], kept["margin"], strict=True)) == {
        "1500002": 0.05,
        "1500003": 0.04,
    }


def test_the_model_is_the_loaded_0012_module_and_the_file_is_unchanged():
    assert cg.ig.__name__ == "culture_incumbency_gate"
    assert cg.ig.H == cg.H == 0.135
    assert cg.ig.KERNEL == "triangular"
    panel, spend = make_data(1, plant_female=True)
    table = cg.race_table(panel, cg.pre_period(spend))
    own = cg.ig.fit(table, "fin_female", 0.135, [list(cg.ELECTIONS)])
    got = cg.compute(panel, spend, n_draws=50)
    cov = got["validity"]["covariates"]["fin_female"]
    assert cov["b"] == float(own["b"][0])
    assert cov["se"] == float(own["se"][0])
    assert cov["units"] == own["n_units"]
    assert got["counts"]["races_h"] == table.filter(pl.col("margin").abs() < 0.135).height
    # the 0012 file itself does not name this design's covariates
    source = (REPO / "explore" / "0012_incumbency_gate.py").read_text(encoding="utf-8")
    assert "ln_spend_pc_lag" not in source


@pytest.mark.parametrize("seed", SEEDS)
def test_a_planted_jump_in_fin_female_gives_a_small_omnibus_p(seed):
    panel, spend = make_data(seed, plant_female=True)
    got = cg.compute(panel, spend, n_draws=300, seed=seed)
    assert got["validity"]["omnibus_p"] < 0.05
    assert got["validity"]["min_p_covariate"] == "fin_female"


@pytest.mark.parametrize("seed", SEEDS)
def test_without_a_jump_the_omnibus_p_is_not_small(seed):
    panel, spend = make_data(seed)
    got = cg.compute(panel, spend, n_draws=300, seed=seed)
    assert got["validity"]["omnibus_p"] >= 0.05
    assert set(got["validity"]["covariates"]) == set(cg.COVARIATES)
    assert got["placebo"]["fail"] == 0
    assert got["estimates"]["finite"] is True


def test_counts_by_election_party_and_pre_period():
    rows = []
    rows += mayor_rows(2008, "1500001", "10", "5", 0.10)
    rows += mayor_rows(2008, "1500002", "20", "5", -0.05)
    rows += mayor_rows(2008, "1500003", "20", "5", 0.30)  # outside h
    rows += mayor_rows(2020, "1500001", "10", "5", 0.134)
    rows += mayor_rows(2020, "1500002", "10", "5", 0.135)  # |margin| = h is outside
    spend = pl.DataFrame(spend_rows("1500001", range(2005, 2008), 100.0, 5.0))
    table = cg.race_table(pl.DataFrame(rows), cg.pre_period(spend))
    got = cg.counts(table)
    assert got["races_h"] == 3
    assert got["races_all"] == 5
    assert got["by_election"] == {"e2008": 2, "e2012": 0, "e2016": 0, "e2020": 1}
    assert got["by_party"] == {"p10": 2, "p20": 1}
    assert got["with_share_lag"] == 1  # only the 2008 race of town 1500001 has a spending year
    assert got["with_pre_share"] == 1


# --- Done when 2: pre-period


def one_town(culture, total, pop=1000.0, reported=(True, True, True)):
    rows = []
    for y, cu, to, rep in zip((2005, 2006, 2007), culture, total, reported, strict=True):
        rows += spend_rows("1500001", [y], to, cu, reported=rep, pop=pop)
    return pl.DataFrame(rows)


def test_pre_period_matches_a_hand_computation():
    spend = one_town([10.0, 40.0, 30.0], [100.0, 200.0, 300.0])
    got = cg.pre_period(spend, elections=(2008,)).row(0, named=True)
    assert got["share_lag"] == pytest.approx(30 / 300)
    assert got["pre_share"] == pytest.approx((10 + 40 + 30) / (100 + 200 + 300))
    assert got["ln_spend_pc_lag"] == pytest.approx(math.log(300 / 1000))
    assert got["election"] == 2008


def test_a_year_that_does_not_count_gives_nulls():
    # unreported middle year: the pre-period is null, the lag is not
    got = cg.pre_period(
        one_town([10.0, 40.0, 30.0], [100.0, 200.0, 300.0], reported=(True, False, True)), (2008,)
    ).row(0, named=True)
    assert got["pre_share"] is None
    assert got["share_lag"] == pytest.approx(0.1)
    # unreported lag year: everything is null
    got = cg.pre_period(
        one_town([10.0, 40.0, 30.0], [100.0, 200.0, 300.0], reported=(True, True, False)), (2008,)
    ).row(0, named=True)
    assert got["share_lag"] is None
    assert got["pre_share"] is None
    assert got["ln_spend_pc_lag"] is None
    # zero total in the lag year
    got = cg.pre_period(one_town([10.0, 40.0, 0.0], [100.0, 200.0, 0.0]), (2008,)).row(
        0, named=True
    )
    assert got["share_lag"] is None
    assert got["pre_share"] is None
    assert got["ln_spend_pc_lag"] is None
    # zero population: only the log is null
    got = cg.pre_period(one_town([10.0, 40.0, 30.0], [100.0, 200.0, 300.0], pop=0.0), (2008,)).row(
        0, named=True
    )
    assert got["ln_spend_pc_lag"] is None
    assert got["share_lag"] == pytest.approx(0.1)
    # a missing year (no 2005 row) makes the pre-period null
    missing = one_town([10.0, 40.0, 30.0], [100.0, 200.0, 300.0]).filter(pl.col("year") > 2005)
    got = cg.pre_period(missing, (2008,)).row(0, named=True)
    assert got["pre_share"] is None
    assert got["share_lag"] == pytest.approx(0.1)


def test_a_zero_culture_line_counts_as_zero():
    got = cg.pre_period(one_town([0.0, 0.0, 0.0], [100.0, 200.0, 300.0]), (2008,)).row(
        0, named=True
    )
    assert got["share_lag"] == 0.0
    assert got["pre_share"] == 0.0


def test_spending_rows_of_2020_or_later_are_never_used():
    base = one_town([10.0, 40.0, 30.0], [100.0, 200.0, 300.0])
    wild = pl.DataFrame(spend_rows("1500001", range(2020, 2024), 1.0, 1e9))
    both = pl.concat([base, wild])
    clean = pl.DataFrame(
        [
            {
                "cd_ibge": r["cd_ibge"],
                "year": r["year"],
                "reported": r["reported"],
                "total_spending": r["total_spending"],
                "culture": r["culture"],
                "population": r["population"],
            }
            for r in both.to_dicts()
        ]
    )

    def read(manifest, pattern, columns):
        assert manifest == "culture_spending_panel"
        return clean.select(columns)

    half = frozenset({"1500001"})
    loaded = cg.load_spending(read, half)
    assert loaded["year"].max() == 2007  # the 2020-2023 rows are gone
    assert loaded.height == base.height
    # an election of 2024 would read 2021-2023 if the filter were absent: it finds nothing
    assert cg.pre_period(both, (2020, 2024)).equals(
        cg.pre_period(base, (2020, 2024)), null_equal=True
    )
    for e in (2008, 2012):
        assert cg.pre_period(both, (e,)).equals(cg.pre_period(base, (e,)), null_equal=True)


def test_results_do_not_change_when_2020_rows_are_added():
    panel, spend = make_data(2, plant_share=True)
    extra = spend.filter(pl.col("year") == 2019).with_columns(
        pl.lit(2021).cast(pl.Int64).alias("year"),
        (pl.col("culture") * 50 + 7).alias("culture"),
        (pl.col("total_spending") * 0.01 + 1).alias("total_spending"),
    )
    more = pl.concat([spend, extra])

    def reader(frame, half_frame):
        def read(manifest, pattern, columns):
            if manifest == "mayor_incumbency_panel":
                e = int(re.search(r"panel_(\d{4})", pattern).group(1))
                return half_frame.filter(pl.col("election") == e).select(columns)
            return frame.select(columns)

        return read

    half = frozenset(spend["cd_ibge"].unique().to_list())
    a = cg.build(reader(spend, panel), half, n_draws=60)
    b = cg.build(reader(more, panel), half, n_draws=60)
    a["coverage"] = b["coverage"] = None
    assert a == b


# --- Done when 3: placebo


@pytest.mark.parametrize(
    ("b", "p", "sd", "fail"),
    [
        (0.2, 0.01, 0.5, 1),  # big and significant
        (0.2, 0.30, 0.5, 0),  # big, not significant
        (0.05, 0.01, 0.5, 0),  # small, significant
        (0.05, 0.30, 0.5, 0),  # small, not significant
        (-0.2, 0.01, 0.5, 1),  # the sign does not matter
        (0.125, 0.01, 0.5, 0),  # |b| = 0.25 x sd is not above
    ],
)
def test_placebo_fail_four_combinations(b, p, sd, fail):
    assert cg.placebo_fail(b, p, sd) == fail
    assert type(cg.placebo_fail(b, p, sd)) is int


def test_placebo_fail_refuses_a_non_finite_input():
    with pytest.raises(cg.GateError):
        cg.placebo_fail(float("nan"), 0.01, 0.5)


@pytest.mark.parametrize("seed", SEEDS)
def test_a_jump_in_the_lagged_share_fails_the_placebo(seed):
    panel, spend = make_data(seed, plant_share=True)
    got = cg.compute(panel, spend, n_draws=200, seed=seed)
    assert got["placebo"]["fail"] == 1
    assert abs(got["placebo"]["b"]) > 0.25 * got["placebo"]["sd"]


# --- Done when 4: power


def test_mde_sd_formula_and_the_zero_sd_case():
    assert cg.mde_sd(0.5, 2.0) == pytest.approx(2.80 * 0.5 / 2.0)
    assert cg.mde_sd(0.5, 0.0) == 99.0
    assert math.isnan(cg.mde_sd(float("nan"), 2.0))


@pytest.mark.parametrize("seed", SEEDS)
def test_power_block_on_a_built_case(seed):
    panel, spend = make_data(seed)
    table = cg.race_table(panel, cg.pre_period(spend))
    draws = cg.ig.sign_draws(cg.ig.n_races(table), 100, seed)
    got = cg.power_block(table, draws)
    b_draws = cg.ig.ri_draws(table, "pre_share", cg.H, [list(cg.ELECTIONS)], draws, (1.0,))
    sd_b = float(np.std(b_draws[np.isfinite(b_draws)], ddof=1))
    inside = table.filter(pl.col("margin").abs() < cg.H)["pre_share"].drop_nulls().to_numpy()
    sd_y = float(np.std(inside, ddof=1))
    assert got["sd_b"] == pytest.approx(sd_b)
    assert got["mde"] == pytest.approx(2.80 * sd_b)
    assert got["sd_y"] == pytest.approx(sd_y)
    assert got["mde_sd"] == pytest.approx(2.80 * sd_b / sd_y)
    assert got["mean_y"] == pytest.approx(float(inside.mean()))


def test_power_block_gives_99_when_pre_share_does_not_vary():
    panel, _ = make_data(1, per_election=60)
    towns = panel["cd_ibge"].unique().to_list()
    spend = pl.DataFrame([r for t in towns for r in spend_rows(t, range(2005, 2020), 100.0, 5.0)])
    table = cg.race_table(panel, cg.pre_period(spend))
    draws = cg.ig.sign_draws(cg.ig.n_races(table), 40, 1)
    got = cg.power_block(table, draws)
    assert got["sd_y"] == pytest.approx(0.0, abs=1e-12) or got["sd_y"] == 0
    if got["sd_y"] == 0:
        assert got["mde_sd"] == 99.0


# --- Done when 5: read columns


def test_read_columns_hold_nothing_forbidden():
    for column in cg.READ_COLUMNS_MAYOR:
        assert not column.endswith("_next")
        assert column != "party_next"
        assert not column.startswith("amend_")
    assert "difusao_cultural" not in cg.READ_COLUMNS_SPEND
    assert cg.READ_COLUMNS_MAYOR == [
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
    ]
    assert cg.READ_COLUMNS_SPEND == [
        "cd_ibge",
        "year",
        "reported",
        "total_spending",
        "culture",
        "population",
    ]


# --- Done when 6: the exploration half


def test_restrict_drops_rows_outside_the_half_from_both_inputs():
    panel, spend = make_data(3, per_election=60)
    towns = sorted(panel["cd_ibge"].unique().to_list())
    half = frozenset(towns[::2])
    asked = []

    def read(manifest, pattern, columns):
        asked.append((manifest, list(columns)))
        if manifest == "mayor_incumbency_panel":
            e = int(re.search(r"panel_(\d{4})", pattern).group(1))
            return panel.filter(pl.col("election") == e).select(columns)
        return spend.select(columns)

    mayor = cg.load_mayor(read, half)
    town_year = cg.load_spending(read, half)
    assert set(mayor["cd_ibge"].unique().to_list()) <= half
    assert set(town_year["cd_ibge"].unique().to_list()) <= half
    assert mayor.height == panel.filter(pl.col("cd_ibge").is_in(sorted(half))).height
    assert town_year.height == spend.filter(pl.col("cd_ibge").is_in(sorted(half))).height
    assert ("mayor_incumbency_panel", cg.READ_COLUMNS_MAYOR) in asked
    assert ("culture_spending_panel", cg.READ_COLUMNS_SPEND) in asked
    # nothing outside the half reaches the counts
    got = cg.build(read, half, n_draws=30)
    assert got["coverage"]["towns"] == len(half)


# --- Done when 7: results keys and types


@pytest.mark.parametrize("seed", SEEDS)
def test_results_json_has_every_rule_field_with_its_type(seed, tmp_path):
    panel, spend = make_data(seed, per_election=150)
    got = cg.compute(panel, spend, n_draws=60, seed=seed)
    cg.write_results(tmp_path, cg.summarize(got), got)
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
    for field in cg.RULE_FIELDS:
        assert at(field) is not None
    for field in ("races_all", "with_share_lag", "with_pre_share"):
        assert type(at(f"counts.{field}")) is int
    for e in cg.ELECTIONS:
        assert type(at(f"counts.by_election.e{e}")) is int
    for p in ("p10", "p20"):
        assert type(at(f"counts.by_party.{p}")) is int
    for name in cg.COVARIATES:
        for k in ("b", "se", "ri_p"):
            assert type(at(f"validity.covariates.{name}.{k}")) is float
        assert type(at(f"validity.covariates.{name}.units")) is int
    for k in ("towns", "town_years_reported", "town_years"):
        assert type(at(f"coverage.{k}")) is int
    summary = (tmp_path / "summary.md").read_text(encoding="utf-8")
    assert "function 13 is a budget line" in summary.lower()
    assert "is a finding" in summary  # "Nothing on the exploration half is a finding."


def test_a_rule_field_that_cannot_be_computed_raises():
    panel, spend = make_data(1, per_election=30)
    with pytest.raises(cg.GateError):
        cg.compute(panel.filter(pl.col("margin").abs() > 0.5), spend, n_draws=20)
