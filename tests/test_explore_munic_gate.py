"""Tests for explore/0036_munic_gate.py, on synthetic frames built here (idea 0036, s1)."""

import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("munic_gate", REPO / "explore" / "0036_munic_gate.py")
gate = importlib.util.module_from_spec(SPEC)
sys.modules["munic_gate"] = gate
SPEC.loader.exec_module(gate)

SEEDS = [1, 2, 3, 4, 5]
KEYS = list(gate.PAIRS)
OUTCOME_COLUMNS = ["any_new", "n_new", "n_lost", "held_prev", "held_now"]
SCHEMA = {
    "cd_ibge": pl.Utf8,
    "edition": pl.Int32,
    "prev_edition": pl.Int32,
    "items_valid": pl.Int32,
    "window_start": pl.Utf8,
    "window_end": pl.Utf8,
    "window_months": pl.Int32,
    "months_above_p99": pl.Int32,
    "max_ratio": pl.Float64,
    "exposed": pl.Boolean,
}


def row(town, key, exposed, items=10, months=0, ratio=1.0):
    spec = gate.PAIRS[key]
    return {
        "cd_ibge": town,
        "edition": spec["edition"],
        "prev_edition": spec["prev_edition"],
        "items_valid": items,
        "window_start": spec["window_start"],
        "window_end": spec["window_end"],
        "window_months": spec["window_months"],
        "months_above_p99": None if exposed is None else months,
        "max_ratio": None if exposed is None else ratio,
        "exposed": exposed,
    }


def frame(rows, extra=None):
    out = pl.DataFrame(rows, schema=SCHEMA)
    if extra:
        out = out.with_columns(**extra)
    return out


def full(exposed_by_town, items=None):
    """All three pairs for each town; `exposed_by_town[town]` is a list of three values."""
    rows = []
    for town, flags in exposed_by_town.items():
        for key, flag in zip(KEYS, flags, strict=True):
            rows.append(row(town, key, flag, **({"items": items[town]} if items else {})))
    return rows


def codes(n, prefix="15"):
    return [f"{prefix}{i:05d}" for i in range(n)]


# --- Done when 1: counts per pair, restrict


def test_counts_per_pair_by_hand():
    half = frozenset(codes(6))
    rows = []
    # towns 0-3 known in 2013_2017: exposed, exposed, not, not
    for town, flag in zip(codes(4), [True, True, False, False], strict=True):
        rows.append(row(town, "2013_2017", flag, months=5, ratio=2.0))
    rows.append(row(codes(5)[4], "2013_2017", True, items=0))  # no items: unknown
    rows.append(row(codes(6)[5], "2013_2017", None))  # no rain data
    rows.append(row("9900000", "2013_2017", True))  # outside the list: dropped
    for key in KEYS[1:]:
        rows += [row(t, key, False) for t in codes(6)]
    results = gate.build_results(frame(rows), half)
    e = results["exposure"]["2013_2017"]
    assert e["n_towns"] == 6
    assert e["n_known"] == 4
    assert e["n_exposed"] == 2
    assert e["share_exposed"] == 0.5
    assert e["n_no_items"] == 1
    assert e["n_no_rain"] == 1
    assert e["mean_months_above_p99_exposed"] == 5.0
    assert e["median_max_ratio"] == 2.0
    assert e["window_months"] == 36
    other = results["exposure"]["2017_2020"]
    assert (other["n_towns"], other["n_known"], other["n_exposed"]) == (6, 6, 0)


def test_known_rows_ignores_nulls_and_zero_items():
    f = frame(
        [
            row("1500001", "2013_2017", True),
            row("1500002", "2013_2017", True, items=0),
            row("1500003", "2013_2017", None),
            row("1500004", "2013_2017", False, items=None),
        ]
    )
    assert gate.known_rows(f)["cd_ibge"].to_list() == ["1500001"]


def test_load_changes_restricts_and_asks_for_gate_columns():
    asked = []

    def read(name, columns):
        asked.append((name, columns))
        return frame([row("1500001", "2013_2017", True), row("9900000", "2013_2017", True)])

    out = gate.load_changes(read, frozenset({"1500001"}))
    assert out["cd_ibge"].to_list() == ["1500001"]
    assert asked == [("munic_risk_changes", gate.GATE_COLUMNS)]


# --- Done when 2: coverage


def test_coverage_counts_a_missing_town_as_not_known():
    half = frozenset(codes(4))
    flags = {t: [True, False, True] for t in codes(4)}
    rows = [r for r in full(flags) if not (r["cd_ibge"] == codes(4)[3] and r["edition"] == 2020)]
    results = gate.build_results(frame(rows), half)
    cov = results["coverage"]
    assert cov["n_half"] == 4
    assert cov["share_known"] == {"2013_2017": 1.0, "2017_2020": 0.75, "2020_2025": 1.0}
    assert cov["min_share"] == 0.75
    assert results["exposure"]["2017_2020"]["n_towns"] == 3


# --- Done when 3: persistence


def test_persistence_by_hand():
    half = frozenset(codes(4))
    # exposed patterns over the three pairs: a=[1,1,0,0] b=[1,0,1,0] c=[1,1,0,0]
    cols = {
        "2013_2017": [True, True, False, False],
        "2017_2020": [True, False, True, False],
        "2020_2025": [True, True, False, False],
    }
    rows = [row(t, k, cols[k][i]) for k in KEYS for i, t in enumerate(codes(4))]
    p = gate.build_results(frame(rows), half)["persistence"]
    assert p["r_pairs"]["2013_2017_vs_2017_2020"] == pytest.approx(0.0)
    assert p["r_pairs"]["2013_2017_vs_2020_2025"] == pytest.approx(1.0)
    assert p["r_pairs"]["2017_2020_vs_2020_2025"] == pytest.approx(0.0)
    assert p["r"] == pytest.approx(1 / 3)
    assert p["r_used"] == pytest.approx(1 / 3)
    assert p["n_towns_pairs"]["2013_2017_vs_2017_2020"] == 4


def test_negative_r_is_floored_at_zero():
    half = frozenset(codes(4))
    cols = {
        "2013_2017": [True, True, False, False],
        "2017_2020": [False, False, True, True],
        "2020_2025": [True, True, False, False],
    }
    rows = [row(t, k, cols[k][i]) for k in KEYS for i, t in enumerate(codes(4))]
    p = gate.build_results(frame(rows), half)["persistence"]
    assert p["r_pairs"]["2013_2017_vs_2017_2020"] == pytest.approx(-1.0)
    assert p["r_pairs"]["2013_2017_vs_2020_2025"] == pytest.approx(1.0)
    assert p["r"] == pytest.approx(-1 / 3)
    assert p["r_used"] == 0.0


# --- Done when 4: MDE


def test_mde_matches_k1_by_hand():
    half = frozenset(codes(8))
    # every pair: 8 known, 4 exposed -> n p (1-p) = 2 per pair, S = 6
    # exposure alternates so each pair of pairs correlates the same way
    pattern = {
        "2013_2017": [True, True, True, True, False, False, False, False],
        "2017_2020": [True, True, False, False, True, True, False, False],
        "2020_2025": [True, False, True, False, True, False, True, False],
    }
    rows = [row(t, k, pattern[k][i]) for k in KEYS for i, t in enumerate(codes(8))]
    results = gate.build_results(frame(rows), half)
    assert results["persistence"]["r"] == pytest.approx(0.0)
    s = 3 * 8 * 0.5 * 0.5
    assert results["power"]["s_sum"] == pytest.approx(s)
    assert results["power"]["mde_pp"] == pytest.approx(
        100 * 2.8 * 0.5 * math.sqrt(1) / math.sqrt(s)
    )
    assert results["power"]["se_pair"]["2013_2017"] == pytest.approx(0.5 / math.sqrt(8 * 0.5 * 0.5))
    assert results["power"]["bar_pp"] == 5
    assert results["estimates"]["finite"] is True


def test_mde_uses_r_and_within_cells_with_one_cell_all_exposed():
    # state 15: 4 towns, 2 exposed; state 21: 2 towns, both exposed. Same in every pair.
    towns = codes(4, "15") + codes(2, "21")
    flags = [True, True, False, False, True, True]
    half = frozenset(towns)
    rows = [row(t, k, flags[i]) for k in KEYS for i, t in enumerate(towns)]
    results = gate.build_results(frame(rows), half)
    p = results["power"]
    assert results["persistence"]["r"] == pytest.approx(1.0)
    pooled_p = 4 / 6
    s = 3 * 6 * pooled_p * (1 - pooled_p)
    assert p["s_sum"] == pytest.approx(s)
    assert p["mde_pp"] == pytest.approx(100 * 2.8 * 0.5 * math.sqrt(3) / math.sqrt(s))
    s_within = 3 * 4 * 0.5 * 0.5  # the all-exposed cell adds 0
    assert p["s_within"] == pytest.approx(s_within)
    assert p["mde_pp_within"] == pytest.approx(100 * 2.8 * 0.5 * math.sqrt(3) / math.sqrt(s_within))
    assert p["cells_no_variation"] == 3
    assert p["rows_in_cells_no_variation"] == 6


# --- Done when 5: pairs


@pytest.mark.parametrize("drop", KEYS)
def test_missing_pair_raises(drop):
    half = frozenset(codes(3))
    rows = [r for r in full({t: [True, False, True] for t in codes(3)})]
    rows = [r for r in rows if r["edition"] != gate.PAIRS[drop]["edition"]]
    with pytest.raises(ValueError, match="not in the file"):
        gate.build_results(frame(rows), half)


@pytest.mark.parametrize(
    ("column", "value"),
    [
        ("prev_edition", 2012),
        ("window_start", "2014-02"),
        ("window_end", "2016-11"),
        ("window_months", 35),
    ],
)
def test_changed_window_raises(column, value):
    half = frozenset(codes(3))
    rows = full({t: [True, False, True] for t in codes(3)})
    rows[0][column] = value
    with pytest.raises(ValueError, match=column):
        gate.build_results(frame(rows), half)


# --- Done when 6: columns


def test_columns_read_are_exactly_gate_columns():
    assert gate.GATE_COLUMNS == list(SCHEMA)
    assert not set(OUTCOME_COLUMNS) & set(gate.GATE_COLUMNS)


@pytest.mark.parametrize("seed", SEEDS)
def test_outcome_columns_change_nothing(seed):
    rng = np.random.default_rng(seed)
    towns = codes(30)
    half = frozenset(towns)
    flags = {t: [bool(x) for x in rng.integers(0, 2, 3)] for t in towns}
    base = frame(full(flags))
    n = base.height
    extra = {
        "any_new": pl.Series(rng.integers(0, 2, n).astype(bool)),
        "n_new": pl.Series(rng.integers(0, 9, n)),
        "n_lost": pl.Series(rng.integers(0, 9, n)),
        "held_prev": pl.Series(rng.integers(0, 2, n).astype(bool)),
        "held_now": pl.Series(rng.integers(0, 2, n).astype(bool)),
    }
    other = {
        "any_new": pl.Series(rng.integers(0, 2, n).astype(bool)),
        "n_new": pl.Series(rng.integers(0, 9, n)),
        "n_lost": pl.Series(rng.integers(0, 9, n)),
        "held_prev": pl.Series(rng.integers(0, 2, n).astype(bool)),
        "held_now": pl.Series(rng.integers(0, 2, n).astype(bool)),
    }
    a = gate.build_results(base.with_columns(**extra), half)
    b = gate.build_results(base.with_columns(**other), half)
    assert a == b == gate.build_results(base, half)


# --- Done when 7: results keys, finite


@pytest.mark.parametrize("seed", SEEDS)
def test_results_keys_and_json(seed):
    half = frozenset(codes(8))
    rng = np.random.default_rng(seed)
    flags = {t: [bool(x) for x in rng.integers(0, 2, 3)] for t in codes(8)}
    flags[codes(8)[0]] = [True, False, True]
    flags[codes(8)[1]] = [False, True, False]
    results = gate.build_results(frame(full(flags)), half)
    assert list(results) == ["coverage", "exposure", "persistence", "power", "estimates"]
    assert {"min_share", "n_half", "share_known"} == set(results["coverage"])
    for key in KEYS:
        assert set(results["exposure"][key]) == {
            "n_towns",
            "n_known",
            "n_exposed",
            "share_exposed",
            "n_no_items",
            "n_no_rain",
            "mean_months_above_p99_exposed",
            "median_max_ratio",
            "window_start",
            "window_end",
            "window_months",
        }
    assert {"r_pairs", "r", "r_used", "n_towns_pairs"} == set(results["persistence"])
    assert {
        "bar_pp",
        "mde_pp",
        "mde_pp_within",
        "se_pair",
        "s_sum",
        "s_within",
        "cells_no_variation",
        "rows_in_cells_no_variation",
        "rule",
    } == set(results["power"])
    assert results["power"]["rule"] == gate.RULE
    assert isinstance(results["estimates"]["finite"], bool)
    text = json.dumps(results, allow_nan=False)
    assert "mde_pp" in text


def test_no_exposed_town_makes_finite_false():
    half = frozenset(codes(4))
    flags = {t: [False, i % 2 == 0, i < 2] for i, t in enumerate(codes(4))}
    results = gate.build_results(frame(full(flags)), half)
    assert results["exposure"]["2013_2017"]["n_exposed"] == 0
    assert results["persistence"]["r"] is None
    assert results["power"]["se_pair"]["2013_2017"] is None
    assert results["estimates"]["finite"] is False
    json.dumps(results, allow_nan=False)


def test_summary_states_the_caveats():
    half = frozenset(codes(8))
    flags = {t: [i < 4, i % 2 == 0, i in (0, 1, 4, 5)] for i, t in enumerate(codes(8))}
    text = gate.summarize(gate.build_results(frame(full(flags)), half))
    assert "reads no outcome column" in text
    assert "set after seeing" in text
    assert "Nothing here is a finding" in text


# --- Done when 8: random data, 5 seeds


@pytest.mark.parametrize("seed", SEEDS)
def test_random_data_matches_a_direct_computation(seed):
    rng = np.random.default_rng(seed)
    towns = codes(60) + codes(40, "21")
    half = frozenset(towns)
    exposed = {k: rng.random(len(towns)) < 0.3 for k in KEYS}
    items = {k: rng.integers(0, 5, len(towns)) for k in KEYS}
    rows = [
        row(t, k, bool(exposed[k][i]), items=int(items[k][i]))
        for k in KEYS
        for i, t in enumerate(towns)
    ]
    results = gate.build_results(frame(rows), half)
    s = 0.0
    for k in KEYS:
        known = items[k] > 0
        n, e = int(known.sum()), int((exposed[k] & known).sum())
        assert results["exposure"][k]["n_known"] == n
        assert results["exposure"][k]["n_exposed"] == e
        assert results["coverage"]["share_known"][k] == pytest.approx(n / len(towns))
        s += n * (e / n) * (1 - e / n)
    assert results["power"]["s_sum"] == pytest.approx(s)
    r_used = results["persistence"]["r_used"]
    assert results["power"]["mde_pp"] == pytest.approx(
        100 * 2.8 * 0.5 * math.sqrt(1 + 2 * r_used) / math.sqrt(s)
    )
    assert results["estimates"]["finite"] is True
