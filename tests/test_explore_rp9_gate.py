"""Tests for explore/0033_rp9_gate.py, on synthetic frames built here (idea 0033, s1)."""

import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from terrain.power import mde_from_se

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("rp9_gate", REPO / "explore" / "0033_rp9_gate.py")
gate = importlib.util.module_from_spec(SPEC)
sys.modules["rp9_gate"] = gate
SPEC.loader.exec_module(gate)

SEEDS = [1, 2, 3, 4, 5]
DRAWS = 3
RP9_SCHEMA = {
    "cd_ibge": pl.Utf8,
    "year": pl.Int64,
    "population": pl.Float64,
    **{c: pl.Float64 for c in gate.READ_COLUMNS_RP9[3:]},
}
PANEL_SCHEMA = {
    "election": pl.Int64,
    "cd_ibge": pl.Utf8,
    "uf": pl.Utf8,
    "party": pl.Utf8,
    "margin": pl.Float64,
    "win": pl.Boolean,
    "party_wins_next": pl.Float64,
}


# --- Synthetic inputs


def town_rows(town, pop, values=None):
    """Five rows (2020-2024) of one town; `values` maps (column, year) to reais.

    The population of every year but 2020 is twice `pop`, so a wrong year shows.
    """
    values = values or {}
    rows = []
    for year in range(2020, 2025):
        row = {"cd_ibge": town, "year": year}
        row["population"] = None if pop is None else (pop if year == 2020 else pop * 2)
        for column in gate.READ_COLUMNS_RP9[3:]:
            row[column] = float(values.get((column, year), 0.0))
        rows.append(row)
    return rows


def rp9_frame(rows):
    return pl.DataFrame(rows, schema=RP9_SCHEMA)


def race(election, town, uf, margin, parties=("a", "b"), next_value=0.0):
    base = {
        "election": election,
        "cd_ibge": town,
        "uf": uf,
        "party_wins_next": next_value,
    }
    return [
        {**base, "party": parties[0], "margin": margin, "win": margin > 0},
        {**base, "party": parties[1], "margin": -margin, "win": margin < 0},
    ]


def panel_frame(rows):
    return pl.DataFrame(rows, schema=PANEL_SCHEMA)


def make_readers(panel, rp9, log=None):
    def read_mayor(name, columns):
        if log is not None:
            log.append(list(columns))
        election = int(name.split("_")[1])
        return panel.filter(pl.col("election") == election)

    def read_rp9(columns):
        if log is not None:
            log.append(list(columns))
        return rp9

    return read_mayor, read_rp9


def towns_frame(values):
    """A towns table with every exposure set from (z_pre, z_nat); None = null population."""
    rows = []
    for town, pair in values.items():
        z_pre, z_nat = (None, None) if pair is None else pair
        rows.append({"cd_ibge": town, **{name: None for name in gate.EXPOSURES}})
        rows[-1].update({"z_pre": z_pre, "z_term": z_pre, "z_nat": z_nat})
        rows[-1].update({"z_pre_all": z_pre, "z_nat_all": z_nat})
        rows[-1].update({"z_pre_agreed": z_pre, "z_nat_agreed": z_nat})
    schema = {"cd_ibge": pl.Utf8, **{name: pl.Float64 for name in gate.EXPOSURES}}
    return pl.DataFrame(rows, schema=schema)


NOTES = (
    "budget_years=(2020, 2021, 2022), years=2020-2024, towns=5571; "
    "paid_2020: rows=1, value_brl=1000.00, matched_brl=900.00, matched_share=0.9000, "
    "df_brl=300.00, gov_brl=100.00; "
    "paid_2021: rows=1, value_brl=2000.00, matched_brl=900.00, matched_share=0.4500, "
    "df_brl=300.00, gov_brl=200.00; "
    "paid_2022: rows=1, value_brl=3000.00, matched_brl=900.00, matched_share=0.3000, "
    "df_brl=300.00, gov_brl=300.00; "
    "paid_2023: rows=1, value_brl=4000.00, matched_brl=900.00, matched_share=0.2250, "
    "df_brl=300.00, gov_brl=400.00; "
    "paid_2024: rows=1, value_brl=5000.00, matched_brl=900.00, matched_share=0.1800, "
    "df_brl=300.00, gov_brl=500.00; "
    "agreed_2020: rows=1, value_brl=100.00, matched_brl=10.00, matched_share=0.1000, df_brl=0.00; "
    "agreed_2021: rows=1, value_brl=200.00, matched_brl=20.00, matched_share=0.1000, df_brl=0.00; "
    "agreed_2022: rows=1, value_brl=300.00, matched_brl=30.00, matched_share=0.1000, df_brl=0.00; "
    "agreed_2023: rows=1, value_brl=400.00, matched_brl=40.00, matched_share=0.1000, df_brl=0.00; "
    "agreed_2024: rows=1, value_brl=500.00, matched_brl=50.00, matched_share=0.1000, df_brl=0.00; "
    "paid_dropped_no_municipality=2020:1662,2021:725; "
    "exploration_half: rows=13915, towns=2783"
)


def synth(seed, n_towns=80, zero_agreed=False):
    """Random panel and RP9 frames: 80 towns, four elections, a few null populations."""
    rng = np.random.default_rng(seed)
    towns = [f"{1100000 + i}" for i in range(n_towns)]
    panel_rows, rp9_rows = [], []
    for e in gate.NATIONAL_ELECTIONS:
        for i, town in enumerate(towns):
            parties = tuple(str(p) for p in rng.integers(0, 3, size=2))
            margin = float(rng.uniform(-0.3, 0.3))
            panel_rows += race(e, town, f"U{i % 4}", margin, parties)
    for i, town in enumerate(towns):
        values = {}
        for column in gate.READ_COLUMNS_RP9[3:]:
            if zero_agreed and "agreed" in column:
                continue
            for year in range(2020, 2025):
                if rng.random() < 0.6:
                    values[(column, year)] = float(rng.exponential(1000.0))
        pop = None if i < 3 else float(rng.integers(500, 20_000))
        rp9_rows += town_rows(town, pop, values)
    return panel_frame(panel_rows), rp9_frame(rp9_rows), frozenset(towns)


# --- 1. Exposures by hand


def _exposure_frame():
    rows = []
    t1 = {
        ("rp9_gov_paid_jan_sep", 2020): 100,
        ("rp9_gov_paid", 2020): 500,
        ("rp9_gov_paid", 2021): 200,
        ("rp9_gov_paid", 2022): 300,
        ("rp9_gov_paid", 2023): 400,
        ("rp9_gov_paid_jan_sep", 2024): 50,
        # decoys that must not enter: jan-sep of 2021-2023, the full 2024, and all/agreed money
        ("rp9_gov_paid", 2024): 8888,
        ("rp9_gov_paid_jan_sep", 2021): 7777,
        ("rp9_gov_paid_jan_sep", 2022): 1,
        ("rp9_gov_paid_jan_sep", 2023): 1,
    }
    rows += town_rows("1000001", 1000.0, t1)
    for town, jan_sep in (("1000002", 200), ("1000003", 300), ("1000004", 400), ("1000005", 10000)):
        rows += town_rows(town, 1000.0, {("rp9_gov_paid_jan_sep", 2020): jan_sep})
    big = {("rp9_gov_paid_jan_sep", 2020): 5e6, ("rp9_gov_paid", 2020): 5e6}
    rows += town_rows("1000006", None, big)  # null population: every exposure null
    rows += town_rows("1000007", 1000.0, {})  # only zeros
    rows += town_rows("1000008", 0.0, big)  # population 0: every exposure null
    rows += town_rows("9000000", 1.0, {("rp9_gov_paid_jan_sep", 2020): 1e12})  # outside the lists
    return rp9_frame(rows)


def test_exposures_by_hand_and_restrict_drops_outside_towns():
    half = frozenset(f"100000{i}" for i in range(1, 9))
    read_mayor, read_rp9 = make_readers(panel_frame([]), _exposure_frame())
    _, rp9 = gate.load_inputs(read_mayor, read_rp9, half)
    assert "9000000" not in set(rp9["cd_ibge"])
    towns, caps = gate.exposures(rp9)
    by = {r["cd_ibge"]: r for r in towns.to_dicts()}
    # z_pre: positives 0.1, 0.2, 0.3, 0.4, 10; the 0.99 quantile is 0.4 + 0.96 x (10 - 0.4)
    cap = 0.4 + 0.96 * (10 - 0.4)
    assert caps["z_pre"] == pytest.approx(cap)
    assert by["1000001"]["z_pre"] == pytest.approx(0.1)
    assert by["1000001"]["z_term"] == pytest.approx((200 + 300 + 400 + 50) / 1000)
    assert by["1000001"]["z_nat"] == pytest.approx((500 + 200 + 300 + 400 + 50) / 1000)
    assert by["1000005"]["z_pre"] == pytest.approx(cap)  # above the cap: set to the cap
    assert by["1000004"]["z_pre"] == pytest.approx(0.4)
    for name in gate.EXPOSURES:
        assert by["1000006"][name] is None  # null 2020 population
        assert by["1000008"][name] is None  # population 0
        assert by["1000007"][name] == 0.0  # only zeros stay 0
    assert by["1000007"]["z_nat_all"] == 0.0
    # the outside town's 1e12 never reached the cap
    assert caps["z_pre"] < 100


def test_exposures_all_agreed_zero_has_no_cap():
    rp9 = rp9_frame(town_rows("1000001", 10.0) + town_rows("1000002", 10.0))
    towns, caps = gate.exposures(rp9)
    assert math.isnan(caps["z_pre_agreed"])
    assert towns["z_pre_agreed"].to_list() == [0.0, 0.0]


# --- 2. Coverage and CVs by hand


def _race_rows():
    panel = []
    panel += race(2008, "1", "A", 0.5) + race(2008, "3", "A", 0.0)  # town 3: a tie in 2008
    panel += race(2012, "2", "A", 0.2)
    panel += race(2016, "1", "A", 0.05) + race(2016, "4", "A", 0.5)
    panel += race(2020, "1", "A", 0.05) + race(2020, "2", "A", -0.10)
    panel += race(2020, "4", "A", 0.02) + race(2020, "3", "A", 0.30)
    towns = towns_frame({"1": (1.0, 4.0), "2": (3.0, 2.0), "3": (5.0, 6.0), "4": None})
    return gate.race_rows(panel_frame(panel), towns)


def test_coverage_and_cvs_by_hand():
    rows = _race_rows()
    assert rows["national"].height == 8  # the tie has no winner row
    assert rows["ties"] == {2008: 1, 2012: 0, 2016: 0, 2020: 0}
    assert rows["close"][2020].height == 6  # towns 1, 2, 4; town 3 is outside h
    cov = gate.coverage(rows)
    assert cov["row_share_national"] == pytest.approx(6 / 8)
    assert cov["row_share_close"] == pytest.approx(4 / 6)
    assert cov["row_share"] == pytest.approx(4 / 6)  # the smaller of the two
    assert cov["by_election"] == {
        "2008": pytest.approx(1.0),
        "2012": pytest.approx(1.0),
        "2016": pytest.approx(0.5),
        "2020": pytest.approx(0.75),
    }
    spread = gate.cvs(rows)
    # z_pre over the covered 2020 close rows: 1, 1, 3, 3 -> mean 2, variance 4/3
    assert spread["cv_close"] == pytest.approx(math.sqrt(4 / 3) / 2)
    # z_nat over the covered national rows: 4, 2, 4, 4, 2, 6 -> mean 11/3, sum of squares 102/9
    assert spread["cv_nat"] == pytest.approx(math.sqrt(102 / 9 / 5) / (11 / 3))
    assert spread["cv_close_2016"] == pytest.approx(0.0)  # one covered 2016 race: both rows 1.0
    assert set(spread["cv_reported"]) == {"z_pre_all", "z_pre_agreed", "z_nat_all", "z_nat_agreed"}


def test_cv_of_a_zero_mean_is_not_finite():
    assert math.isnan(gate.cv(np.zeros(5)))
    assert math.isnan(gate.cv(np.array([1.0])))


# --- 3. The manifest notes


def test_value_shares_by_hand():
    shares = gate.value_shares(NOTES)
    assert shares["rp9_value_share_gov"] == pytest.approx(1500 / 15000)
    assert shares["rp9_value_share_agreed"] == pytest.approx(150 / 1500)


@pytest.mark.parametrize("missing", ["paid_2023", "agreed_2022"])
def test_value_shares_raise_on_a_missing_year(missing):
    cut = "; ".join(p for p in NOTES.split("; ") if not p.startswith(missing + ":"))
    with pytest.raises(gate.GateError, match=missing):
        gate.value_shares(cut)


# --- 4. The primary design


@pytest.mark.parametrize(
    ("cv_close", "cv_nat", "se_national", "powered", "primary", "close", "national"),
    [
        (2.0, 1.0, 0.01, 2, "close", 1, 1),
        (2.0, 1.0, 0.10, 1, "close", 1, 0),
        (1.0, 1.0, 0.01, 1, "national", 0, 1),
        (1.0, 1.0, 0.10, 0, "none", 0, 0),
        (1.45, 1.0, 0.10, 1, "close", 1, 0),  # exactly at the bar
    ],
)
def test_decide_four_cases(cv_close, cv_nat, se_national, powered, primary, close, national):
    out = gate.decide(cv_close, cv_nat, 0.05, se_national)
    assert out["close_powered"] == close
    assert out["national_powered"] == national
    assert out["powered_designs"] == powered
    assert out["primary"] == primary
    assert out["effect_national"] == pytest.approx(0.072 * cv_nat)
    assert out["shortfall_national"] == pytest.approx(mde_from_se(se_national) - 0.072 * cv_nat)
    assert out["shortfall_close"] == pytest.approx(mde_from_se(0.05) - 0.072 * cv_close)


def test_decide_with_a_missing_number_powers_nothing():
    out = gate.decide(float("nan"), float("nan"), float("nan"), float("nan"))
    assert (out["close_powered"], out["national_powered"], out["primary"]) == (0, 0, "none")


# --- 5. No *_next column is read


def _results(seed, next_value, extra_next=True):
    panel, rp9, half = synth(seed)
    panel = panel.with_columns(pl.lit(next_value).alias("party_wins_next"))
    if extra_next:
        panel = panel.with_columns(pl.lit(next_value).alias("finalist_wins_next"))
    log = []
    panel, rp9 = gate.load_inputs(*make_readers(panel, rp9, log), half)
    return gate.build_results(panel, rp9, NOTES, DRAWS), log


@pytest.mark.parametrize("seed", SEEDS)
def test_changing_a_next_column_changes_no_result(seed):
    first, log = _results(seed, 0.0)
    second, _ = _results(seed, 1.0)
    assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)
    for columns in log:
        assert not any(c.endswith("_next") for c in columns)
    assert log[0] == gate.READ_COLUMNS_MAYOR


def test_load_inputs_selects_only_the_listed_columns():
    panel, rp9, half = synth(1)
    panel, rp9 = gate.load_inputs(*make_readers(panel, rp9), half)
    assert panel.columns == gate.READ_COLUMNS_MAYOR
    assert rp9.columns == gate.READ_COLUMNS_RP9
    assert set(panel["election"].unique()) == set(gate.NATIONAL_ELECTIONS)


# --- 6. The result keys


@pytest.mark.parametrize("seed", SEEDS)
def test_results_have_every_key(seed):
    results, _ = _results(seed, 0.0)
    assert set(results) == {"coverage", "exposure", "power", "counts", "estimates"}
    assert {"row_share", "row_share_national", "row_share_close", "by_election"} <= set(
        results["coverage"]
    )
    assert {"rp9_value_share_gov", "rp9_value_share_agreed"} <= set(results["coverage"])
    assert set(results["exposure"]) == set(gate.EXPOSURES)
    for block in results["exposure"].values():
        assert set(block) == {"cap", "n_towns", "n_positive", "mean_towns", "sd_towns"}
    power = results["power"]
    for key in (
        "swing bar cv_close_min cv_close cv_nat cv_close_2016 cv_term_close cv_reported "
        "effect_close se_close mde_close shortfall_close effect_national se_national "
        "mde_national shortfall_national close_powered national_powered powered_designs "
        "primary noise_draws noise_seed"
    ).split():
        assert key in power
    assert power["powered_designs"] == power["close_powered"] + power["national_powered"]
    assert (power["swing"], power["bar"], power["cv_close_min"]) == (0.216, 0.072, 1.45)
    assert results["estimates"]["finite"] is True
    assert results["counts"]["towns"]["with_population"] == 77
    json.dumps(results)  # serialisable, no NaN left


def test_finite_is_false_for_an_exposure_that_is_zero_everywhere():
    panel, rp9, half = synth(2, zero_agreed=True)
    panel, rp9 = gate.load_inputs(*make_readers(panel, rp9), half)
    results = gate.build_results(panel, rp9, NOTES, DRAWS)
    assert results["power"]["cv_reported"]["z_pre_agreed"] is None
    assert results["estimates"]["finite"] is False


def test_summary_states_what_the_issue_requires():
    results, _ = _results(1, 0.0)
    text = gate.summarize(results)
    for phrase in (
        "reads no re-election outcome",
        "0 by construction",
        "about 78%",
        "Federal District",
        "Nothing here is a finding",
        "Primary design",
    ):
        assert phrase in text


# --- 7. Seeds and the fixed noise draws


@pytest.mark.parametrize("seed", SEEDS)
def test_two_calls_give_the_same_standard_errors(seed):
    panel, rp9, half = synth(seed)
    panel, rp9 = gate.load_inputs(*make_readers(panel, rp9), half)
    towns, _ = gate.exposures(rp9)
    rows = gate.race_rows(panel, towns)
    close, national = rows["close"][2020], rows["national"]
    a, b = gate.close_power(close, 4), gate.close_power(close, 4)
    assert a == b and math.isfinite(a) and a > 0
    c, d = gate.national_power(national, 4), gate.national_power(national, 4)
    assert c == d and math.isfinite(c) and c > 0
    assert gate.close_power(close, 4, seed=7) != a  # the seed matters
    assert gate.SEED == 20261206 and gate.DRAWS == 200


def test_standardise_uses_ddof_one():
    z = gate.standardise(np.array([1.0, 2.0, 3.0]))
    assert z.tolist() == pytest.approx([-1.0, 0.0, 1.0])
    assert np.isnan(gate.standardise(np.array([2.0, 2.0]))).all()
