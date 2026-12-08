"""Tests for explore/0042_mayor_gate.py, on synthetic frames built here (idea 0042, s1)."""

import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from terrain.explore import EXPLORE_LIST, EXPLORE_LIST_NON_AMAZON, write_results
from terrain.storage import MemoryStore

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("mayor_gate", REPO / "explore" / "0042_mayor_gate.py")
gate = importlib.util.module_from_spec(SPEC)
sys.modules["mayor_gate"] = gate
SPEC.loader.exec_module(gate)

SEEDS = [1, 2, 3, 4, 5]
TA, TB = "1500107", "1500206"  # Amazon exploration towns
TC, TD = "3550308", "3304557"  # exploration towns outside the Amazon
OUT = "9900001"  # not in either list
PY_SCHEMA = {
    "t0": pl.Int64,
    "deputy_id": pl.Int64,
    "cd_ibge": pl.Utf8,
    "year": pl.Int64,
    "author_linked": pl.Boolean,
    "paid_now_any": pl.Boolean,
}
MAYOR_SCHEMA = {
    "cd_ibge": pl.Utf8,
    "election": pl.Int64,
    "win": pl.Boolean,
    "finalist_eligible": pl.Boolean,
}


def prow(dep, town, year, paid, linked=True, t0=2018):
    return {
        "t0": t0,
        "deputy_id": dep,
        "cd_ibge": town,
        "year": year,
        "author_linked": linked,
        "paid_now_any": paid,
    }


def mrow(town, election, elig, win=True):
    return {"cd_ibge": town, "election": election, "win": win, "finalist_eligible": elig}


def py_frame(rows):
    return pl.DataFrame(rows, schema=PY_SCHEMA)


def mayor_frame(rows):
    return pl.DataFrame(rows, schema=MAYOR_SCHEMA)


def write_inputs(tmp_path, py, m16, m20, extra_py=None, extra_mayor=None):
    store = MemoryStore()
    store.create(EXPLORE_LIST, f"code_ibge\n{TA}\n{TB}\n".encode())
    store.create(EXPLORE_LIST_NON_AMAZON, f"code_ibge\n{TC}\n{TD}\n".encode())
    paths = {}
    items = (("pair_years", py), ("panel_2016", m16), ("panel_2020", m20))
    for name, frame in items:
        if name == "pair_years" and extra_py:
            frame = frame.with_columns(**extra_py)
        if name != "pair_years" and extra_mayor:
            frame = frame.with_columns(**extra_mayor)
        local = tmp_path / f"{name}_src.parquet"
        frame.write_parquet(local)
        remote = f"data/derived/x/h/{name}.parquet"
        store.create(remote, local)
        paths[name] = remote
    return store, paths


def run_gate(tmp_path, py, m16, m20, **extra):
    store, paths = write_inputs(tmp_path, py, m16, m20, **extra)
    return gate.run(store, paths)


def two_by_two():
    """One deputy, towns TA (eligible) and TB (not), years 2019 and 2020, both under mterm 2016.

    D is 1 only for TA in 2020. Payment is 1 only for TA in 2019.
    """
    py = py_frame(
        [
            prow(1, TA, 2019, True),
            prow(1, TA, 2020, False),
            prow(1, TB, 2019, False),
            prow(1, TB, 2020, False),
        ]
    )
    m16 = mayor_frame([mrow(TA, 2016, True), mrow(TB, 2016, False)])
    m20 = mayor_frame([mrow(TA, 2020, False), mrow(TB, 2020, False)])
    return py, m16, m20


def mixed_inputs():
    """Every kind of row the fit rows keep or leave out, plus a town outside the lists."""
    py = py_frame(
        [
            prow(1, TA, 2016, True),  # year 2016: out
            prow(1, TA, 2017, True),  # elig (2016 winner) -> P = 1
            prow(1, TA, 2018, None),  # null payment
            prow(1, TA, 2020, False),  # 2016 winner eligible -> D = 1
            prow(1, TA, 2020, True, linked=False, t0=2014),  # unlinked: out, not counted
            prow(1, TA, 2021, False),  # 2020 winner not eligible
            prow(1, TA, 2024, True),
            prow(1, TA, 2025, True),  # year 2025: out
            prow(1, TB, 2019, True),  # 2016 winner not eligible
            prow(1, TB, 2021, True),  # 2020 winner eligible -> P = 1
            prow(1, TB, 2024, False),  # -> D = 1
            prow(1, TC, 2018, True),  # winner with null eligibility
            prow(1, TD, 2018, True),  # no winner row
            prow(1, OUT, 2020, True),  # outside the lists
            prow(1, OUT, 2021, True),
        ]
    )
    m16 = mayor_frame(
        [
            mrow(TA, 2016, True),
            mrow(TA, 2016, True, win=False),
            mrow(TB, 2016, False),
            mrow(TC, 2016, None),
            mrow(OUT, 2016, True),
            mrow(OUT, 2016, True),  # two winners, but outside the lists: dropped first
        ]
    )
    m20 = mayor_frame([mrow(TA, 2020, False), mrow(TB, 2020, True), mrow(OUT, 2020, True)])
    return py, m16, m20


# --- Item 1: restrict


def test_towns_outside_the_lists_are_dropped(tmp_path):
    _, results = run_gate(tmp_path, *mixed_inputs())
    cov = results["coverage"]
    assert cov["towns"] == 2  # TA and TB; OUT is gone
    assert cov["rows_f"] == 7
    assert cov["rows_by_year"]["2020"] == 1  # the OUT row of 2020 is not counted


# --- Item 2: r2_fe by hand


def test_r2_fe_indicator_by_pm_is_one():
    df = pl.DataFrame(
        {
            "t0": [1, 1, 1, 1],
            "deputy_id": [1, 1, 1, 1],
            "cd_ibge": ["a", "a", "b", "b"],
            "mterm": [2016, 2016, 2016, 2016],
            "year": [2019, 2020, 2019, 2020],
        }
    )
    groups = [gate.group_codes(df, gate.PM), gate.group_codes(df, gate.DYEAR)]
    assert gate.r2_fe(np.array([1.0, 1.0, 0.0, 0.0]), groups) == pytest.approx(1.0)


def test_r2_fe_interaction_matches_hand_value():
    df = pl.DataFrame(
        {
            "t0": [1, 1, 1, 1],
            "deputy_id": [1, 1, 1, 1],
            "cd_ibge": ["a", "a", "b", "b"],
            "mterm": [2016, 2016, 2016, 2016],
            "year": [2019, 2020, 2019, 2020],
        }
    )
    groups = [gate.group_codes(df, gate.PM), gate.group_codes(df, gate.DYEAR)]
    # x is 1 in one cell: variance 0.1875; residual variance 0.0625; R2 = 2/3
    assert gate.r2_fe(np.array([0.0, 1.0, 0.0, 0.0]), groups) == pytest.approx(2 / 3, abs=1e-8)


# --- Item 3: F, mterm, counters, D and P


def test_fit_rows_counters_d_and_p(tmp_path):
    _, results = run_gate(tmp_path, *mixed_inputs())
    cov = results["coverage"]
    assert cov["rows_f"] == 7
    assert cov["rows_no_winner"] == 1  # TD
    assert cov["rows_null_elig"] == 1  # TC
    assert cov["rows_null_payment"] == 1  # TA 2018
    assert cov["rows_by_year"] == {
        "2017": 1,
        "2018": 0,
        "2019": 1,
        "2020": 1,
        "2021": 2,
        "2022": 0,
        "2023": 0,
        "2024": 2,
    }
    assert cov["d_pair_years"] == 2  # TA 2020 and TB 2024
    assert cov["d_towns"] == 2
    assert cov["d_by_year"] == {"2020": 1, "2024": 1}
    assert cov["p_pair_years"] == 2  # TA 2017 and TB 2021
    assert cov["elig_share_by_year"]["2021"] == pytest.approx(0.5)  # TA out, TB in
    assert cov["rows_per_town_year"] == pytest.approx(1.0)
    assert cov["deputies"] == 1
    assert cov["cells"] == 4  # TA x 2016, TA x 2020, TB x 2016, TB x 2020


def test_mterm_takes_the_right_winner():
    py = py_frame([prow(1, TA, 2020, True), prow(1, TA, 2021, True)])
    m16 = mayor_frame([mrow(TA, 2016, True)])
    m20 = mayor_frame([mrow(TA, 2020, False)])
    rows, counters = gate.fit_rows(py, {2016: m16, 2020: m20})
    by_year = {r["year"]: r for r in rows.iter_rows(named=True)}
    assert by_year[2020]["mterm"] == 2016 and by_year[2020]["elig"] is True
    assert by_year[2021]["mterm"] == 2020 and by_year[2021]["elig"] is False
    assert by_year[2020]["D"] == 1.0 and by_year[2021]["D"] == 0.0
    assert counters == {"rows_no_winner": 0, "rows_null_elig": 0, "rows_null_payment": 0}


def test_two_winners_in_one_file_raise(tmp_path):
    py, m16, m20 = two_by_two()
    m16 = pl.concat([m16, mayor_frame([mrow(TA, 2016, False)])])
    with pytest.raises(ValueError, match="more than one winner"):
        run_gate(tmp_path, py, m16, m20)


# --- Item 4: numbers by hand


def test_hand_values_on_a_two_by_two_panel(tmp_path):
    summary, results = run_gate(tmp_path, *two_by_two())
    cov, out, pw = results["coverage"], results["outcome"], results["power"]
    assert cov["d_pair_years"] == 1
    assert cov["d_towns"] == 1
    assert out["n"] == 4
    assert out["base"] == pytest.approx(0.25)
    assert out["resid_sd"] == pytest.approx(0.25, abs=1e-8)
    assert pw["d_share"] == pytest.approx(0.25)
    assert pw["v"] == pytest.approx(0.0625, abs=1e-8)
    assert pw["r2"] == pytest.approx(2 / 3, abs=1e-8)
    se = 0.25 / math.sqrt(4 * 0.0625)
    assert pw["se"] == pytest.approx(se, abs=1e-7)
    assert pw["mde"] == pytest.approx(gate.Z * se, abs=1e-7)
    assert pw["mde_inflated"] == pytest.approx(gate.Z * se * 1.75, abs=1e-7)
    assert pw["mde_share"] == pytest.approx(gate.Z * se * 1.75 / 0.25, abs=1e-6)
    assert pw["mde_share_raw"] == pytest.approx(gate.Z * se / 0.25, abs=1e-6)
    assert pw["margin"] == pytest.approx(gate.Z * se * 1.75 / (0.25 * 0.25), abs=1e-6)
    assert "nothing here is a finding" in summary.lower()


def test_mde_share_is_99_when_every_row_is_treated(tmp_path):
    py = py_frame([prow(1, TA, 2020, True), prow(2, TA, 2024, False), prow(1, TB, 2020, True)])
    m16 = mayor_frame([mrow(TA, 2016, True), mrow(TB, 2016, True)])
    m20 = mayor_frame([mrow(TA, 2020, True), mrow(TB, 2020, True)])
    _, results = run_gate(tmp_path, py, m16, m20)
    assert results["power"]["d_share"] == 1.0
    assert results["power"]["mde_share"] == 99.0
    assert results["estimates"]["finite"] is True


def test_mde_share_is_99_when_nothing_is_paid(tmp_path):
    py, m16, m20 = two_by_two()
    py = py.with_columns(paid_now_any=pl.lit(False))
    _, results = run_gate(tmp_path, py, m16, m20)
    assert results["outcome"]["base"] == 0.0
    assert results["power"]["mde_share"] == 99.0
    assert results["estimates"]["finite"] is True


# --- Item 5: invariance


def test_negated_eligibility_leaves_outcome_moments(tmp_path):
    py, m16, m20 = two_by_two()
    _, base = run_gate(tmp_path, py, m16, m20)

    def flip(df):
        return df.with_columns(finalist_eligible=~pl.col("finalist_eligible"))

    other = tmp_path / "flipped"
    other.mkdir()
    _, flipped = run_gate(other, py, flip(m16), flip(m20))
    assert flipped["outcome"] == base["outcome"]


def test_forbidden_columns_change_nothing(tmp_path):
    inputs = mixed_inputs()
    _, base = run_gate(tmp_path, *inputs)
    other = tmp_path / "extra"
    other.mkdir()
    n16, n20 = inputs[1].height, inputs[2].height
    extra_py = {
        "mention": pl.lit(True),
        "mentions": pl.lit(7),
        "paid_now": pl.lit(123.0),
        "paid_next": pl.lit(5.0),
        "pix_next": pl.lit(9.0),
    }
    extra_mayor = {
        "amend_after_total": pl.lit(1.0),
        "amend_after_pix": pl.lit(2.0),
        "margin": pl.lit(0.5),
        "party_wins_next": pl.lit(True),
    }
    assert n16 > 0 and n20 > 0
    _, changed = run_gate(other, *inputs, extra_py=extra_py, extra_mayor=extra_mayor)
    assert changed == base


# --- Item 6: strict V


def random_inputs(seed):
    rng = np.random.default_rng(seed)
    towns = [TA, TB, TC, TD]
    rows = []
    for dep in range(1, 7):
        for town in towns:
            for year in range(2017, 2025):
                if rng.random() < 0.85:
                    rows.append(prow(dep, town, year, bool(rng.random() < 0.4)))
    m16 = mayor_frame([mrow(t, 2016, bool(rng.random() < 0.6)) for t in towns])
    m20 = mayor_frame([mrow(t, 2020, bool(rng.random() < 0.6)) for t in towns])
    return py_frame(rows), m16, m20


@pytest.mark.parametrize("seed", SEEDS)
def test_strict_v_is_not_above_v(tmp_path, seed):
    py, m16, m20 = random_inputs(seed)
    _, results = run_gate(tmp_path, py, m16, m20)
    assert results["power"]["v"] > 0
    assert results["power_strict"]["v"] <= results["power"]["v"] + 1e-12


# --- Item 7: keys and finiteness


def test_results_keys_and_finite_flag(tmp_path):
    summary, results = run_gate(tmp_path, *two_by_two())
    assert set(results) == {
        "thresholds",
        "coverage",
        "outcome",
        "power",
        "power_strict",
        "power_idea",
        "estimates",
    }
    assert "d_pair_years" in results["coverage"]
    assert "d_towns" in results["coverage"]
    assert "mde_share" in results["power"]
    assert results["estimates"]["finite"] is True
    out = tmp_path / "out"
    write_results(out, summary, results)
    written = json.loads((out / "results.json").read_text(encoding="utf-8"))
    assert written["power"]["mde_share"] == results["power"]["mde_share"]


def test_finite_is_false_when_f_is_empty(tmp_path):
    py = py_frame([prow(1, TA, 2016, True)])
    _, m16, m20 = two_by_two()
    _, results = run_gate(tmp_path, py, m16, m20)
    assert results["coverage"]["rows_f"] == 0
    assert results["power"]["mde_share"] == 99.0
    assert results["estimates"]["finite"] is False


# --- Item 8: random inputs, five seeds


@pytest.mark.parametrize("seed", SEEDS)
def test_random_panel_counts_and_moments(tmp_path, seed):
    py, m16, m20 = random_inputs(seed)
    _, results = run_gate(tmp_path, py, m16, m20)
    elig = {
        (r["cd_ibge"], r["election"]): r["finalist_eligible"]
        for df in (m16, m20)
        for r in df.iter_rows(named=True)
    }
    d = 0
    towns = set()
    paid = []
    for r in py.iter_rows(named=True):
        term = 2016 if r["year"] <= 2020 else 2020
        paid.append(r["paid_now_any"])
        if elig[(r["cd_ibge"], term)] and r["year"] in (2020, 2024):
            d += 1
            towns.add(r["cd_ibge"])
    assert results["coverage"]["d_pair_years"] == d
    assert results["coverage"]["d_towns"] == len(towns)
    assert results["outcome"]["n"] == py.height
    assert results["outcome"]["base"] == pytest.approx(sum(paid) / len(paid))
    assert results["outcome"]["resid_sd"] > 0
    assert results["estimates"]["finite"] is True
