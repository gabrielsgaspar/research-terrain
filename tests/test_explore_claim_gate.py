"""Tests for explore/0039_claim_gate.py, on synthetic frames built here (idea 0039, s1)."""

import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from terrain.explore import EXPLORE_LIST, EXPLORE_LIST_NON_AMAZON
from terrain.storage import MemoryStore

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("claim_gate", REPO / "explore" / "0039_claim_gate.py")
gate = importlib.util.module_from_spec(SPEC)
sys.modules["claim_gate"] = gate
SPEC.loader.exec_module(gate)

SEEDS = [1, 2, 3, 4, 5]
IN_A, IN_B, OUT = "1500107", "3550308", "9900001"  # two exploration towns, one outside
PY_SCHEMA = {
    "t0": pl.Int64,
    "deputy_id": pl.Int64,
    "cd_ibge": pl.Utf8,
    "year": pl.Int64,
    "spoke": pl.Boolean,
    "shock": pl.Boolean,
    "author_linked": pl.Boolean,
    "paid_now": pl.Float64,
    "paid_now_any": pl.Boolean,
    "paid_next_any": pl.Boolean,
}
PAIRS_SCHEMA = {
    "t0": pl.Int64,
    "deputy_id": pl.Int64,
    "cd_ibge": pl.Utf8,
    "author_linked": pl.Boolean,
}
LINK_SCHEMA = {
    "t0": pl.Int64,
    "money_share": pl.Float64,
    "authors": pl.Int64,
    "authors_linked": pl.Int64,
}


def prow(t0, dep, town, year, paid, nxt=False, spoke=True, shock=True, linked=True):
    return {
        "t0": t0,
        "deputy_id": dep,
        "cd_ibge": town,
        "year": year,
        "spoke": spoke,
        "shock": shock,
        "author_linked": linked,
        "paid_now": 100.0 if paid else 0.0,
        "paid_now_any": paid,
        "paid_next_any": nxt,
    }


def py_frame(rows):
    return pl.DataFrame(rows, schema=PY_SCHEMA)


def pairs_frame(rows):
    return pl.DataFrame(rows, schema=PAIRS_SCHEMA)


def link_frame(rows=None):
    rows = rows or [
        {"t0": 2014, "money_share": 0.90, "authors": 10, "authors_linked": 9},
        {"t0": 2018, "money_share": 0.95, "authors": 20, "authors_linked": 19},
        {"t0": 2022, "money_share": 0.85, "authors": 30, "authors_linked": 25},
    ]
    return pl.DataFrame(rows, schema=LINK_SCHEMA)


def default_pairs():
    rows = []
    for t0, flags in (
        (2014, [True, False]),
        (2018, [True, True]),
        (2022, [True, True, True, False]),
    ):
        for i, flag in enumerate(flags):
            rows.append({"t0": t0, "deputy_id": i + 1, "cd_ibge": IN_A, "author_linked": flag})
    # a second pair of deputy 2 (2014) is linked: the deputy share counts deputies, not pairs
    rows.append({"t0": 2014, "deputy_id": 2, "cd_ibge": IN_B, "author_linked": False})
    return pairs_frame(rows)


def write_inputs(tmp_path, py, pairs, link, extra_py=None):
    store = MemoryStore()
    store.create(EXPLORE_LIST, f"code_ibge\n{IN_A}\n".encode())
    store.create(EXPLORE_LIST_NON_AMAZON, f"code_ibge\n{IN_B}\n".encode())
    paths = {}
    for name, frame in (("pair_years", py), ("pairs", pairs), ("link", link)):
        if name == "pair_years" and extra_py:
            frame = frame.with_columns(**extra_py)
        local = tmp_path / f"{name}_src.parquet"
        frame.write_parquet(local)
        remote = f"data/derived/deputy_base_panel/h/{name}.parquet"
        store.create(remote, local)
        paths[name] = remote
    return store, paths


def run_gate(tmp_path, py, pairs=None, link=None, extra_py=None):
    pairs = default_pairs() if pairs is None else pairs
    link = link_frame() if link is None else link
    store, paths = write_inputs(tmp_path, py, pairs, link, extra_py)
    return gate.run(store, paths)


def two_by_two(values):
    """Pair A and B of one deputy (t0 2014) in 2015, 2016, 2017; `values` pays 2016 and 2017."""
    rows = []
    for town in (IN_A, IN_B):
        rows.append(prow(2014, 1, town, 2015, False))
        for year in (2016, 2017):
            rows.append(prow(2014, 1, town, year, values[(town, year)]))
    return rows


INTERACTION = {(IN_A, 2016): True, (IN_A, 2017): False, (IN_B, 2016): False, (IN_B, 2017): False}


# --- Done when 1: restrict


def test_rows_of_a_town_outside_the_lists_are_dropped(tmp_path):
    rows = two_by_two(INTERACTION) + [
        prow(2014, 1, OUT, 2015, False),
        prow(2014, 1, OUT, 2016, True),
        prow(2014, 1, OUT, 2017, True),
    ]
    pairs = pl.concat(
        [
            default_pairs(),
            pairs_frame([{"t0": 2014, "deputy_id": 9, "cd_ibge": OUT, "author_linked": False}]),
        ]
    )
    _, res = run_gate(tmp_path, py_frame(rows), pairs)
    assert res["coverage"]["pair_years"] == 6
    assert res["power"]["n"] == 4
    assert res["link"]["deputy_share"]["2014"] == 0.5  # deputy 9 (outside) is not counted


# --- Done when 2: r2_fe by hand


def _fe_frame(values):
    rows = [
        prow(2014, 1, town, year, bool(values[(town, year)]))
        for town in (IN_A, IN_B)
        for year in (2016, 2017)
    ]
    return py_frame(rows)


def _r2(values):
    df = _fe_frame(values)
    x = np.array([float(values[(t, y)]) for t, y in zip(df["cd_ibge"], df["year"], strict=True)])
    groups = [gate.group_codes(df, gate.PAIR), gate.group_codes(df, gate.DYEAR)]
    return gate.r2_fe(x, groups)


def test_r2_fe_is_one_when_payment_varies_only_by_pair():
    values = {(IN_A, 2016): 1, (IN_A, 2017): 1, (IN_B, 2016): 0, (IN_B, 2017): 0}
    assert _r2(values) == pytest.approx(1.0)


def test_r2_fe_of_an_interaction_matches_the_hand_value():
    # residuals .25, -.25, -.25, .25: var .0625 over var(x) .1875 -> R2 = 1 - 1/3
    assert _r2(INTERACTION) == pytest.approx(2 / 3)


# --- Done when 3: lag


def test_lag_is_null_for_a_first_year_and_taken_from_the_row_before():
    rows = [
        prow(2014, 1, IN_A, 2015, True),
        prow(2014, 1, IN_A, 2016, False),
        prow(2018, 2, IN_A, 2019, True),
        prow(2018, 2, IN_A, 2020, True),
    ]
    out = gate.add_lag(py_frame(rows)).sort("t0", "year")
    assert out["paid_prev_any"].to_list() == [None, True, None, True]
    primary = gate.primary_rows(gate.add_lag(py_frame(rows)))
    assert sorted(zip(primary["t0"], primary["year"], strict=True)) == [(2014, 2016), (2018, 2020)]


# --- Done when 4: k1 by hand, exclusions, 99


def test_k1_by_hand_and_exclusions(tmp_path):
    rows = two_by_two(INTERACTION)
    # one extra deputy per exclusion, each with an earlier row that is itself excluded
    extras = [
        (11, 2016, {"spoke": False}),
        (12, 2016, {"linked": False}),
        (13, 2016, {"shock": None}),
        (14, 2015, {}),
        (15, 2025, {}),
    ]
    for dep, year, kw in extras:
        rows.append(prow(2014, dep, IN_A, year - 1, True, spoke=False))
        rows.append(prow(2014, dep, IN_A, year, True, **kw))
    rows.append(prow(2018, 16, IN_A, 2019, True))  # no row before: null lag
    _, res = run_gate(tmp_path, py_frame(rows))
    pw = res["power"]
    assert pw["n"] == 4
    assert pw["pay_share"] == pytest.approx(0.25)
    assert pw["r2"] == pytest.approx(2 / 3)
    assert pw["f"] == pytest.approx(math.sqrt(3))
    mde = gate.Z * gate.SD * math.sqrt(3) * math.sqrt(gate.DEFF) / math.sqrt(4 * 0.25 * 0.75)
    assert pw["mde"] == pytest.approx(mde)
    assert pw["mde_share"] == pytest.approx(mde / 0.0452)
    assert pw["idea_mde_share"] == 0.170
    assert gate.Z == pytest.approx(2.8016, abs=1e-3)


def test_mde_share_is_99_when_every_row_is_paid(tmp_path):
    values = {k: True for k in INTERACTION}
    _, res = run_gate(tmp_path, py_frame(two_by_two(values)))
    assert res["power"]["n"] == 4
    assert res["power"]["mde_share"] == 99
    assert res["estimates"]["finite"] is True


# --- Done when 5: link by hand, strict F


def test_link_minimums_by_hand(tmp_path):
    _, res = run_gate(tmp_path, py_frame(two_by_two(INTERACTION)))
    lk = res["link"]
    assert lk["deputy_share"] == {"2014": 0.5, "2018": 1.0, "2022": 0.75}
    assert lk["deputy_share_min"] == 0.5
    assert lk["money_share"] == {"2014": 0.90, "2018": 0.95, "2022": 0.85}
    assert lk["money_share_min"] == 0.85
    assert lk["authors"] == {"2014": 10, "2018": 20, "2022": 30}
    assert lk["authors_linked"] == {"2014": 9, "2018": 19, "2022": 25}


def random_panel(seed, n_pairs=40):
    rng = np.random.default_rng(seed)
    rows = []
    for p in range(n_pairs):
        dep = p // 2 + 1
        town = IN_A if p % 2 else IN_B
        pay = [bool(rng.random() < 0.4)]
        for _ in range(5):  # persistent payment: the lead is correlated with it
            pay.append(pay[-1] if rng.random() < 0.7 else bool(rng.random() < 0.4))
        for i, year in enumerate(range(2015, 2021)):
            nxt = pay[i + 1] if i + 1 < len(pay) else bool(rng.random() < 0.4)
            rows.append(prow(2014, dep, town, year, pay[i], nxt, shock=bool(rng.random() < 0.5)))
    return py_frame(rows)


@pytest.mark.parametrize("seed", SEEDS)
def test_strict_f_is_at_least_f(tmp_path, seed):
    _, res = run_gate(tmp_path, random_panel(seed))
    assert res["power"]["n"] > 0
    assert res["power_strict"]["f"] >= res["power"]["f"] - 1e-9
    assert res["power_strict"]["r2"] > res["power"]["r2"]
    assert res["power_all"]["n"] >= res["power"]["n"]


# --- Done when 6: no mention is read


@pytest.mark.parametrize("seed", SEEDS)
def test_mention_columns_change_nothing(tmp_path, seed):
    rng = np.random.default_rng(seed)
    py = random_panel(seed)
    n = py.height
    extra = {
        "mention": pl.Series(rng.random(n) < 0.5),
        "mentions": pl.Series(rng.integers(0, 50, n)),
    }
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    s1, r1 = run_gate(tmp_path / "a", py)
    s2, r2 = run_gate(tmp_path / "b", py, extra_py=extra)
    assert r1 == r2
    assert s1 == s2


def test_no_forbidden_column_is_listed():
    listed = {c for cols in gate.COLUMNS.values() for c in cols}
    for name in ("mention", "mentions", "speeches_deputy", "pix_next", "paid_next"):
        assert name not in listed


# --- Done when 7: keys and finite


def test_results_keys_and_finite(tmp_path):
    summary, res = run_gate(tmp_path, py_frame(two_by_two(INTERACTION)))
    assert set(res) == {
        "thresholds",
        "power",
        "power_strict",
        "power_all",
        "link",
        "coverage",
        "estimates",
    }
    assert res["thresholds"] == {"mde_max": 0.25, "deputy_link_min": 0.80, "money_link_min": 0.85}
    for key in ("mde_share",):
        assert key in res["power"]
    assert "deputy_share_min" in res["link"] and "money_share_min" in res["link"]
    assert res["estimates"]["finite"] is True
    assert "not a finding" in summary or "Nothing here is a finding" in summary
    assert "2003-2010" in summary


def test_a_null_money_share_makes_finite_false(tmp_path):
    link = link_frame(
        [
            {"t0": 2014, "money_share": None, "authors": 10, "authors_linked": 9},
            {"t0": 2018, "money_share": 0.95, "authors": 20, "authors_linked": 19},
            {"t0": 2022, "money_share": 0.85, "authors": 30, "authors_linked": 25},
        ]
    )
    _, res = run_gate(tmp_path, py_frame(two_by_two(INTERACTION)), link=link)
    assert res["link"]["money_share_min"] is None
    assert res["estimates"]["finite"] is False


def test_coverage_by_hand(tmp_path):
    _, res = run_gate(tmp_path, py_frame(two_by_two(INTERACTION)))
    cov = res["coverage"]
    assert cov["pair_years"] == 6
    assert cov["linked_pair_years"] == 6
    assert cov["primary_rows"]["2016"] == 2 and cov["primary_rows"]["2017"] == 2
    assert cov["primary_rows"]["2018"] == 0
    assert cov["pay_share_by_year"]["2016"] == 0.5
    assert cov["pay_share_by_year"]["2018"] is None
    assert cov["paid_reais_by_year"]["2016"] == 100.0
    assert cov["shock_known_share"] == 1.0
