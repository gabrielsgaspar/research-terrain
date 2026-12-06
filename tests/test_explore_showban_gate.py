import importlib.util
import json
import math
import random
import sys
from datetime import date
from pathlib import Path

import polars as pl
import pytest

from terrain.explore import (
    EXPLORE_LIST,
    EXPLORE_LIST_NON_AMAZON,
    exploration_municipalities,
)
from terrain.storage import MemoryStore

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "showban_gate", REPO / "explore" / "0034_showban_gate.py"
)
sg = importlib.util.module_from_spec(SPEC)
sys.modules["showban_gate"] = sg
SPEC.loader.exec_module(sg)

WINDOW_SCHEMA = {
    "sigla_uf": pl.Utf8,
    "cd_ibge": pl.Utf8,
    "election": pl.Int64,
    "arm": pl.Utf8,
    "months_reported": pl.Int64,
    "covered": pl.Boolean,
    "in_design": pl.Boolean,
}
TOWN_MONTH_SCHEMA = {
    "sigla_uf": pl.Utf8,
    "cd_ibge": pl.Utf8,
    "year": pl.Int64,
    "month": pl.Int64,
    "reported": pl.Boolean,
    "payments": pl.Int64,
}
PAYMENT_SCHEMA = {
    "sigla_uf": pl.Utf8,
    "cd_ibge": pl.Utf8,
    "ano": pl.Int64,
    "ym": pl.Int64,
    "vl_net": pl.Float64,
    "show_date": pl.Date,
    "payment": pl.Boolean,
    "element_rule": pl.Utf8,
    "element_from": pl.Utf8,
}
COMMITMENT_SCHEMA = {
    "cd_ibge": pl.Utf8,
    "ym": pl.Int64,
    "vl_net": pl.Float64,
    "fully_reversed": pl.Boolean,
}

STATE_CODE = {
    "MG": 31,
    "SP": 35,
    "RS": 43,
    "CE": 23,
    "PB": 25,
    "PE": 26,
    "RJ": 33,
    "SC": 42,
    "PR": 41,
}
OUTSIDER = "4199999"  # in neither exploration list
AMAZON = ["1500107"]


def town(state: str, i: int) -> str:
    return f"{STATE_CODE[state]}0{i:04d}"


def all_towns() -> list[str]:
    return [town(s, i) for s in STATE_CODE for i in range(100)]


def store_with_both_lists() -> MemoryStore:
    store = MemoryStore()
    for path, codes in ((EXPLORE_LIST, AMAZON), (EXPLORE_LIST_NON_AMAZON, all_towns())):
        text = "code_ibge\n" + "".join(f"{c}\n" for c in codes)
        store.create(path, text.encode("utf-8"))
    return store


def arm_of(election: int) -> str:
    return "municipal" if election % 4 == 0 else "general"


def win(state, election, n, in_design=True, first=0):
    return [
        {
            "sigla_uf": state,
            "cd_ibge": town(state, first + i),
            "election": election,
            "arm": arm_of(election),
            "months_reported": 36 if in_design else 30,
            "covered": in_design,
            "in_design": in_design,
        }
        for i in range(n)
    ]


def windows_frame(rows) -> pl.DataFrame:
    return pl.DataFrame(rows, schema=WINDOW_SCHEMA)


def tm(code, year, month, n, state="MG", reported=True):
    return {
        "sigla_uf": state,
        "cd_ibge": code,
        "year": year,
        "month": month,
        "reported": reported,
        "payments": n,
    }


def town_month_frame(rows) -> pl.DataFrame:
    return pl.DataFrame(rows, schema=TOWN_MONTH_SCHEMA)


def pay(state, code, ym, vl=1.0, show=None, payment=True, rule="code", frm="code"):
    return {
        "sigla_uf": state,
        "cd_ibge": code,
        "ano": ym // 100,
        "ym": ym,
        "vl_net": vl,
        "show_date": show,
        "payment": payment,
        "element_rule": rule,
        "element_from": frm,
    }


def payments_frame(rows) -> pl.DataFrame:
    return pl.DataFrame(rows, schema=PAYMENT_SCHEMA)


def commitments_frame(rows) -> pl.DataFrame:
    return pl.DataFrame(rows, schema=COMMITMENT_SCHEMA)


def commit(code, ym, vl=1.0, reversed_=False):
    return {"cd_ibge": code, "ym": ym, "vl_net": vl, "fully_reversed": reversed_}


# --- 1. Coverage


def test_coverage_counts_cells_and_the_cell_rule():
    rows = (
        win("MG", 2016, 30)  # kept
        + win("MG", 2016, 1, in_design=False, first=50)  # not covered: not counted
        + win("MG", 2020, 40)  # 2020 is never counted
        + win("CE", 2016, 29)  # 29: dropped
        + win("SC", 2010, 30)  # general arm only: kept
        + win("SC", 2016, 40)  # SC is not in the municipal arm
        + win("PR", 2016, 40)  # PR is in no arm
        + win("PR", 2010, 40)
    )
    cov, kept = sg.coverage(windows_frame(rows))
    assert cov["town_windows_municipal"] == 59
    assert cov["town_windows_general"] == 30
    assert cov["town_windows_municipal_kept"] == 30
    assert cov["town_windows_general_kept"] == 30
    assert kept.height == 60
    assert cov["by_state_arm"]["MG_municipal"] == 30
    assert cov["by_state_arm"]["CE_municipal"] == 29
    assert cov["by_state_arm"]["SC_general"] == 30
    assert "SC_municipal" not in cov["by_state_arm"]
    assert "PR_municipal" not in cov["by_state_arm"]
    assert cov["cells_dropped"] == ["CE_general", "CE_municipal", "MG_general"]
    assert cov["by_window"]["municipal_2016"] == 59
    assert cov["by_window"]["municipal_2008"] == 0
    assert cov["by_window"]["general_2010"] == 30
    assert "municipal_2020" not in cov["by_window"]
    assert cov["by_state_window"]["MG_2016"] == 30
    assert cov["measured"] == ["MG", "CE", "SC"]
    assert cov["unmeasured"] == ["SP", "RS", "PB", "PE", "RJ"]


# --- 2. Power


def hand_kept(elections=(2016,)):
    rows = []
    for e in elections:
        rows += win("MG", e, 3)
    return windows_frame(rows).select("sigla_uf", "cd_ibge", "election", "arm")


def hand_town_month(election_payments=7):
    rows = []
    # (a, c) = (2, 4), (1, 1), (3, 7): January-June counts of 2015 and 2017
    for i, (a, c) in enumerate([(2, 4), (1, 1), (3, 7)]):
        code = town("MG", i)
        rows.append(tm(code, 2015, 1, a))
        rows.append(tm(code, 2015, 8, 50))  # July-December: not read
        rows.append(tm(code, 2017, 6, c))
        rows.append(tm(code, 2016, 3, election_payments))  # election year: not read
    return town_month_frame(rows)


def test_power_by_hand():
    out = sg.power(hand_kept(), hand_town_month(), sg.MUNICIPAL_E)
    # deltas 2, 0, 4 (mean 2): ss = 8, s2 = 8 / (3 - 1) = 4, se = sqrt(0.75 * 4 / 3) = 1
    assert out["n_town_windows"] == 3
    assert out["baseline_janjun"] == pytest.approx(3.0)
    assert out["sd_delta"] == pytest.approx(2.0)
    assert out["se_level"] == pytest.approx(1.0)
    assert out["mde_level"] == pytest.approx(2.8)
    assert out["mde_share"] == pytest.approx(2.8 / 3.0)


@pytest.mark.parametrize("seed", range(5))
def test_power_ignores_election_year_payments(seed):
    rng = random.Random(seed)
    kept = hand_kept((2012, 2016))
    rows = []
    for e in (2012, 2016):
        for i in range(3):
            code = town("MG", i)
            for y in (e - 1, e + 1):
                rows.append(tm(code, y, rng.randint(1, 6), rng.randint(0, 9)))
    base = town_month_frame(rows)
    noisy = town_month_frame(
        rows
        + [
            tm(town("MG", i), e, rng.randint(1, 12), rng.randint(1, 500))
            for e in (2012, 2016)
            for i in range(3)
        ]
    )
    assert sg.power(kept, base, sg.MUNICIPAL_E) == sg.power(kept, noisy, sg.MUNICIPAL_E)


def test_power_is_99_with_no_odd_year_payments():
    zero = town_month_frame([tm(town("MG", i), 2016, 3, 40) for i in range(3)])
    out = sg.power(hand_kept(), zero, sg.MUNICIPAL_E)
    assert out["baseline_janjun"] == 0
    assert out["mde_share"] == 99


def test_power_is_null_when_town_windows_do_not_exceed_elections():
    kept = windows_frame(win("MG", 2012, 1) + win("MG", 2016, 1)).select(
        "sigla_uf", "cd_ibge", "election", "arm"
    )
    out = sg.power(kept, hand_town_month(), sg.MUNICIPAL_E)
    assert out["n_town_windows"] == 2
    assert out["sd_delta"] is None and out["se_level"] is None and out["mde_level"] is None
    assert out["mde_share"] == 99


# --- 3. Measure


def pr_inputs(mides: int, tcepr: int, extra_unreported: bool = False):
    code, other = town("PR", 1), town("PR", 2)
    tmonth = [tm(code, 2016, m, 1, state="PR") for m in range(1, 13)]
    tmonth += [tm(other, 2016, m, 1, state="PR", reported=m != 5) for m in range(1, 13)]
    pays = [pay("PR", code, 201603) for _ in range(mides)]
    coms = [commit(code, 201603) for _ in range(tcepr)]
    if extra_unreported:
        pays += [pay("PR", other, 201603) for _ in range(7)]
        coms += [commit(other, 201603) for _ in range(9)]
    return town_month_frame(tmonth), payments_frame(pays), commitments_frame(coms)


@pytest.mark.parametrize(
    ("mides", "tcepr", "ratio", "outside"),
    [(79, 100, 0.79, 1), (80, 100, 0.80, 0), (5, 4, 1.25, 0), (126, 100, 1.26, 1)],
)
def test_measure_ratio_edges(mides, tcepr, ratio, outside):
    out = sg.measure(*pr_inputs(mides, tcepr))
    assert out["pr_ratio"] == pytest.approx(ratio)
    assert out["pr_outside"] == outside
    assert out["pr_town_years"] == 1


def test_measure_with_no_tcepr_payment_is_null_and_outside():
    out = sg.measure(*pr_inputs(5, 0))
    assert out["pr_ratio"] is None
    assert out["pr_outside"] == 1
    assert out["pr_ratio_by_year"]["2016"] is None


def test_measure_leaves_out_a_town_year_with_an_unreported_month():
    base = sg.measure(*pr_inputs(10, 10))
    more = sg.measure(*pr_inputs(10, 10, extra_unreported=True))
    assert more["pr_town_years"] == 1
    assert (more["pr_mides"], more["pr_tcepr"]) == (base["pr_mides"], base["pr_tcepr"]) == (10, 10)


def test_measure_does_not_count_reversed_or_nonpositive_commitments_or_non_payments():
    tmonth, _, _ = pr_inputs(0, 0)
    code = town("PR", 1)
    pays = payments_frame(
        [pay("PR", code, 201603), pay("PR", code, 201604, payment=False), pay("MG", code, 201605)]
    )
    coms = commitments_frame(
        [commit(code, 201603), commit(code, 201603, reversed_=True), commit(code, 201603, vl=0.0)]
    )
    out = sg.measure(tmonth, pays, coms)
    assert (out["pr_mides"], out["pr_tcepr"]) == (1, 1)
    assert out["by_state"]["PR"]["rows"] == 2 and out["by_state"]["PR"]["payments"] == 1
    assert out["by_state"]["MG"]["from_code"] == 1


# --- 4. Dating


def dating_rows():
    mg = town("MG", 1)
    return [
        pay("MG", mg, 201502, 10.0, date(2015, 2, 20)),  # d = 0
        pay("MG", mg, 201704, 20.0, date(2017, 5, 10)),  # d = 1
        pay("MG", mg, 201709, 30.0, date(2017, 6, 1)),  # d = -3
        pay("MG", mg, 202301, 40.0),  # no show date
        pay("MG", mg, 201602, 999.0, date(2016, 2, 1)),  # even year: not read
        pay("MG", mg, 201503, 999.0, date(2015, 3, 1), payment=False),  # not a payment
        pay("PR", town("PR", 1), 201503, 999.0, date(2015, 3, 1)),  # not a fresh state
    ]


def test_dating_by_hand():
    out = sg.dating(payments_frame(dating_rows()))
    assert out["rows_dated"] == 3
    assert out["dated_share"] == pytest.approx(60 / 100)
    assert out["share_within_1m"] == pytest.approx(30 / 60)
    assert out["share_same_month"] == pytest.approx(10 / 60)
    assert out["share_show_earlier"] == pytest.approx(30 / 60)
    assert out["share_show_later"] == 0


def test_dating_shares_are_null_when_nothing_is_dated():
    out = sg.dating(payments_frame([pay("MG", town("MG", 1), 201503, 5.0)]))
    assert out["rows_dated"] == 0
    assert out["share_within_1m"] is None and out["dated_share"] == 0


# --- 5. Results


def full_inputs(seed: int, with_tcepr: bool = True):
    rng = random.Random(seed)
    windows = windows_frame(
        win("MG", 2016, 30) + win("MG", 2012, 30) + win("MG", 2018, 30) + win("MG", 2014, 30)
    )
    tmonth, pays_rows = [], []
    for i in range(30):
        code = town("MG", i)
        for e in (2012, 2016, 2014, 2018):
            for y in (e - 1, e + 1):
                tmonth.append(tm(code, y, rng.randint(1, 6), rng.randint(0, 9)))
    pr = town("PR", 1)
    tmonth += [tm(pr, 2016, m, 1, state="PR") for m in range(1, 13)]
    pays_rows += [pay("PR", pr, 201603) for _ in range(8)]
    pays_rows += [pay("MG", town("MG", 1), 201502, 10.0, date(2015, 2, 20))]
    coms = [commit(pr, 201603) for _ in range(8)] if with_tcepr else []
    return windows, town_month_frame(tmonth), payments_frame(pays_rows), commitments_frame(coms)


TOP_KEYS = {
    "thresholds",
    "coverage",
    "power",
    "power_general",
    "power_difference",
    "measure",
    "dating",
    "estimates",
    "counts",
}


@pytest.mark.parametrize("seed", range(5))
def test_results_have_every_key_and_are_finite(seed, tmp_path):
    results = sg.build_results(*full_inputs(seed))
    assert set(results) == TOP_KEYS
    assert results["coverage"]["town_windows_municipal"] == 60
    for field in ("mde_share",):
        assert field in results["power"]
    assert results["measure"]["pr_outside"] == 0
    assert results["dating"]["share_within_1m"] == 1.0
    assert results["estimates"]["finite"] is True
    assert results["thresholds"]["k1_min"] == 1500
    sg.write_results(tmp_path, sg.summarize(results), results)
    text = (tmp_path / "results.json").read_text(encoding="utf-8")
    assert set(json.loads(text)) == TOP_KEYS
    assert town("MG", 1) not in text
    summary = (tmp_path / "summary.md").read_text(encoding="utf-8")
    assert "Nothing on the exploration half is a finding" in summary
    assert "optimistic" in summary


def test_finite_is_false_when_pr_ratio_is_null():
    results = sg.build_results(*full_inputs(0, with_tcepr=False))
    assert results["measure"]["pr_ratio"] is None
    assert results["measure"]["pr_outside"] == 1
    assert results["estimates"]["finite"] is False
    assert not math.isnan(results["power"]["mde_share"])


def test_power_difference_keeps_a_valid_zero_share():
    # every delta is 0 and the baseline is 2, so the municipal share is 0, not "no information"
    windows = windows_frame(win("MG", 2016, 30) + win("MG", 2012, 30))
    tmonth = town_month_frame(
        [tm(town("MG", i), y, 3, 2) for i in range(30) for y in (2011, 2013, 2015, 2017)]
    )
    results = sg.build_results(windows, tmonth, payments_frame([]), commitments_frame([]))
    assert results["power"]["sd_delta"] == 0
    assert results["power"]["mde_share"] == 0
    assert results["power_general"]["mde_share"] == 99
    assert results["power_difference"]["mde_share"] == pytest.approx(99.0)


# --- 6. Restriction


def test_load_drops_rows_outside_the_exploration_half():
    half = exploration_municipalities(store_with_both_lists(), national=True)
    mg = town("MG", 0)
    frames = {
        "windows": windows_frame(
            win("MG", 2016, 1) + [{**win("MG", 2016, 1)[0], "cd_ibge": OUTSIDER}]
        ),
        "town_month": town_month_frame([tm(mg, 2015, 1, 1), tm(OUTSIDER, 2015, 1, 1)]),
        "payments": payments_frame([pay("MG", mg, 201502), pay("MG", OUTSIDER, 201502)]),
        "commitments": commitments_frame([commit(mg, 201502), commit(OUTSIDER, 201502)]),
    }
    got = sg.load(lambda name, columns: frames[name], half)
    for frame in got:
        assert frame["cd_ibge"].to_list() == [mg]


def test_script_reads_both_lists_and_restricts():
    text = (REPO / "explore" / "0034_showban_gate.py").read_text(encoding="utf-8")
    assert "exploration_municipalities(store, national=True)" in text
    assert text.count("restrict(") >= 4
