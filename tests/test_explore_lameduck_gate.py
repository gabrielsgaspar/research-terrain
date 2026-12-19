"""Tests for explore/0047_lameduck_gate.py, on synthetic frames built here (idea 0047, s1)."""

import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from terrain.explore import EXPLORE_LIST, EXPLORE_LIST_NON_AMAZON, write_results
from terrain.power import z_multiplier
from terrain.storage import MemoryStore

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "explore" / "0047_lameduck_gate.py"
SPEC = importlib.util.spec_from_file_location("lameduck_gate", SCRIPT)
gate = importlib.util.module_from_spec(SPEC)
sys.modules["lameduck_gate"] = gate
SPEC.loader.exec_module(gate)

SEEDS = [0, 1, 2, 3, 4]
AMAZON = [f"15{i:05d}" for i in range(40)]
REST = [f"35{i:05d}" for i in range(20)]
HALF = frozenset(AMAZON + REST)
OUT = "9900001"  # in neither list

PAIRS_SCHEMA = {
    "t0": pl.Int64,
    "deputy_id": pl.Int64,
    "cd_ibge": pl.Utf8,
    "elected_t0": pl.Boolean,
    "ran_t1": pl.Boolean,
    "author_linked": pl.Boolean,
    "share_t1": pl.Float64,
}
PY_SCHEMA = {
    "t0": pl.Int64,
    "deputy_id": pl.Int64,
    "cd_ibge": pl.Utf8,
    "year": pl.Int64,
    "author_linked": pl.Boolean,
    "paid_now_any": pl.Boolean,
}


def pairs_frame(rows):
    return pl.DataFrame(rows, schema=PAIRS_SCHEMA, orient="row")


def py_frame(rows):
    return pl.DataFrame(rows, schema=PY_SCHEMA, orient="row")


# --- A synthetic panel with pair and town-year effects and a planted placebo effect


def synthetic(seed, effect=0.0, effect_k=4, n_dep=250, with_out=False):
    """(pairs, pair_years) for t0 2014 and 2018 (and a few 2022 rows).

    Deputy i of a term: i % 5 == 0 lost, 1 did not run, otherwise won. Each has 4 towns. The
    pair-years run from t0 + 1 to t0 + 4, with extra columns the gate must never read.
    """
    rng = np.random.default_rng(seed)
    towns = AMAZON + REST
    town_year = {(t, y): rng.normal(0.0, 0.05) for t in towns + [OUT] for y in range(2015, 2023)}
    pairs, py = [], []
    for t0 in gate.TERMS:
        for i in range(n_dep):
            did = t0 * 1000 + i
            group = "lost" if i % 5 == 0 else "not_ran" if i % 5 == 1 else "won"
            mine = list(rng.choice(towns, 4, replace=False))
            if with_out and i < 5:
                mine.append(OUT)
            for town in mine:
                share = None if group == "not_ran" else 0.1
                pairs.append((t0, did, town, True, group != "not_ran", True, share))
                pfx = rng.normal(0.0, 0.05)
                for year in range(t0 + 1, t0 + 5):
                    k = year - t0
                    shift = effect if (group == "lost" and k == effect_k) else 0.0
                    p = float(np.clip(0.35 + pfx + town_year[(town, year)] + shift, 0.01, 0.99))
                    py.append((t0, did, town, year, True, bool(rng.random() < p)))
            if group == "won":
                pairs.append((t0 + 4, did, mine[0], True, False, False, None))
            if group == "lost" and i % 10 == 0:
                pairs.append((t0 + 4, did, mine[0], False, False, False, None))
    return pairs_frame(pairs), py_frame(py)


def with_extras(py, seed=0):
    """Add the columns a real file holds that the gate must never read."""
    rng = np.random.default_rng(seed)
    n = py.height
    return py.with_columns(
        pl.Series("paid_now", rng.random(n) * 100.0),
        pl.Series("paid_next", rng.random(n) * 100.0),
        pl.Series("paid_next_any", rng.random(n) < 0.5),
        pl.Series("pix_next", rng.random(n) * 10.0),
        pl.lit("PA").alias("uf"),
    )


def write_inputs(tmp_path, pairs, py):
    store = MemoryStore()
    store.create(EXPLORE_LIST, ("code_ibge\n" + "\n".join(AMAZON) + "\n").encode())
    store.create(EXPLORE_LIST_NON_AMAZON, ("code_ibge\n" + "\n".join(REST) + "\n").encode())
    paths = {}
    for name, frame in (("pairs", pairs), ("pair_years", py)):
        local = tmp_path / f"{name}_src.parquet"
        frame.write_parquet(local)
        remote = f"data/derived/deputy_base_panel/h/{name}.parquet"
        store.create(remote, local)
        paths[name] = remote
    return store, paths


def run_gate(tmp_path, pairs, py):
    store, paths = write_inputs(tmp_path, pairs, py)
    return gate.run(store, paths)


def fit_parts(pairs, py):
    terms = gate.classify(pairs)
    rows = gate.gate_rows(py, terms)
    return terms, rows


# --- Module surface


def test_module_names_and_constants():
    for name in ("_paths", "_feols", "_normal_p", "classify", "GateError", "PAIRS_COLUMNS"):
        assert hasattr(gate, name)
    assert gate.TERMS == (2014, 2018)
    assert gate.SMALLEST == 0.0424 and gate.GATE_LIMIT == 0.0339
    assert gate.SIZE_LIMIT == 0.0212 and gate.P_LIMIT == 0.05
    assert gate.DEPUTY_TERMS_MIN == 600 and gate.LOST_TERMS_MIN == 150
    assert gate.PLACEBO_K == (3, 4) and gate.FIT_K == (2, 4)
    assert gate.PAIRS_COLUMNS == [
        "t0",
        "deputy_id",
        "cd_ibge",
        "elected_t0",
        "ran_t1",
        "author_linked",
        "share_t1",
    ]
    assert issubclass(gate.GateError, Exception)


def test_the_script_loads_only_the_listed_columns_and_imports_no_other_explore_script():
    assert gate.PAIR_YEARS_COLUMNS == [
        "t0",
        "deputy_id",
        "cd_ibge",
        "year",
        "author_linked",
        "paid_now_any",
    ]
    forbidden = {"paid_now", "paid_next", "paid_next_any", "pix_next", "mention", "mentions"}
    assert not forbidden & (set(gate.PAIR_YEARS_COLUMNS) | set(gate.PAIRS_COLUMNS))
    source = SCRIPT.read_text(encoding="utf-8")
    assert "national=True" in source and "restrict(" in source and "pl.scan_parquet(" in source
    assert "importlib" not in source and "from explore" not in source
    assert "import explore" not in source


# --- 1. Reading and restricting


def test_readers_restrict_filter_years_and_drop_columns(tmp_path):
    rows, pyrows = [], []
    for t0 in (2014, 2018, 2022):
        for town in (AMAZON[0], REST[0], OUT):
            rows.append((t0, 1, town, True, True, True, 0.1))
            for year in range(t0 + 1, t0 + 6):  # t0 + 1 .. t0 + 5
                pyrows.append((t0, 1, town, year, True, True))
    pairs = pairs_frame(rows).with_columns(pl.lit("PA").alias("uf"))
    py = with_extras(py_frame(pyrows))
    pairs.write_parquet(tmp_path / "pairs.parquet")
    py.write_parquet(tmp_path / "py.parquet")

    got_pairs = gate.read_pairs(tmp_path / "pairs.parquet", HALF)
    assert got_pairs.columns == gate.PAIRS_COLUMNS
    assert OUT not in got_pairs["cd_ibge"].to_list()
    assert got_pairs.height == 3 * 2  # three terms (2022 kept for the seat count), two towns

    got = gate.read_pair_years(tmp_path / "py.parquet", HALF)
    assert got.columns == gate.PAIR_YEARS_COLUMNS
    for column in ("paid_next", "paid_next_any", "pix_next"):
        assert column not in got.columns
    assert OUT not in got["cd_ibge"].to_list()
    k = (got["year"] - got["t0"]).to_list()
    assert set(k) == {2, 3, 4}
    assert set(got["t0"].to_list()) == {2014, 2018}
    assert got.height == 2 * 2 * 3  # two terms, two towns, three years


def test_a_repeated_key_or_a_row_outside_the_years_raises(tmp_path):
    base = [(2014, 1, AMAZON[0], y, True, True) for y in (2016, 2017, 2018)]
    py_frame(base + [base[0]]).write_parquet(tmp_path / "dup.parquet")
    with pytest.raises(gate.GateError, match="more than once"):
        gate.read_pair_years(tmp_path / "dup.parquet", HALF)
    py_frame(base).write_parquet(tmp_path / "ok.parquet")
    assert gate.read_pair_years(tmp_path / "ok.parquet", HALF).height == 3
    for bad in ((2014, 1, AMAZON[0], 2015, True, True), (2022, 1, AMAZON[0], 2024, True, True)):
        with pytest.raises(gate.GateError, match="outside"):
            gate.check_pair_years(py_frame([bad]))


# --- 2. classify by hand


def test_classify_by_hand():
    a, b = AMAZON[0], AMAZON[1]
    pairs = pairs_frame(
        [
            # 1: ran, elected at t0 + 4 -> won; largest share exactly 0.05 -> t1_base
            (2014, 1, a, True, True, True, 0.04),
            (2014, 1, b, True, True, True, 0.05),
            (2018, 1, a, True, False, False, None),
            # 2: ran, absent at t0 + 4 -> lost, not in_next; shares 0.049 and null -> no base
            (2014, 2, a, True, True, True, 0.049),
            (2014, 2, b, True, True, True, None),
            # 3: ran, present but not elected -> lost, in_next; all shares null
            (2014, 3, a, False, True, True, None),
            (2018, 3, a, False, False, False, None),
            # 4: did not run -> not_ran, even with a seat at t0 + 4
            (2014, 4, a, True, False, True, None),
            (2018, 4, a, True, False, False, None),
            # a t0 outside TERMS gives no deputy-term
            (2022, 9, a, True, True, True, 0.5),
        ]
    )
    got = gate.classify(pairs)
    rows = {(r["t0"], r["deputy_id"]): r for r in got.iter_rows(named=True)}
    assert (2014, 1) in rows and (2014, 4) in rows
    assert all(t0 in gate.TERMS for t0, _ in rows)
    assert (2022, 9) not in rows
    one = rows[(2014, 1)]
    assert (one["group"], one["won_t1"], one["in_next"], one["t1_base"]) == (
        "won",
        True,
        True,
        True,
    )
    two = rows[(2014, 2)]
    assert (two["group"], two["won_t1"], two["in_next"], two["t1_base"]) == (
        "lost",
        False,
        False,
        False,
    )
    three = rows[(2014, 3)]
    assert (three["group"], three["won_t1"], three["in_next"], three["t1_base"]) == (
        "lost",
        False,
        True,
        False,
    )
    four = rows[(2014, 4)]
    assert four["group"] == "not_ran" and four["ran_t1"] is False and four["won_t1"] is True
    assert one["author_linked"] is True
    # 2018 deputy-terms: 1, 3 and 4 appear with ran_t1 false (not_ran), no t0 + 4 row
    assert rows[(2018, 1)]["group"] == "not_ran" and rows[(2018, 1)]["author_linked"] is False


def test_classify_raises_on_two_values_or_nulls():
    a, b = AMAZON[0], AMAZON[1]
    two_ran = pairs_frame(
        [(2014, 1, a, True, True, True, 0.1), (2014, 1, b, True, False, True, 0.1)]
    )
    with pytest.raises(gate.GateError, match="ran_t1"):
        gate.classify(two_ran)
    two_linked = pairs_frame(
        [(2014, 1, a, True, True, True, 0.1), (2014, 1, b, True, True, False, 0.1)]
    )
    with pytest.raises(gate.GateError, match="author_linked"):
        gate.classify(two_linked)
    null_ran = pairs_frame([(2014, 1, a, True, None, True, 0.1)])
    with pytest.raises(gate.GateError, match="ran_t1"):
        gate.classify(null_ran)
    null_linked = pairs_frame([(2014, 1, a, True, True, None, 0.1)])
    with pytest.raises(gate.GateError, match="author_linked"):
        gate.classify(null_linked)


def test_gate_rows_raise_when_a_row_finds_no_deputy_term():
    terms = gate.classify(pairs_frame([(2014, 1, AMAZON[0], True, True, True, 0.1)]))
    orphan = py_frame([(2014, 2, AMAZON[0], 2016, True, True)])
    with pytest.raises(gate.GateError, match="no deputy-term"):
        gate.gate_rows(orphan, terms)


# --- 3. Counts by hand


def hand_panel():
    t1, t2, t3 = AMAZON[0], AMAZON[1], AMAZON[2]
    pairs = pairs_frame(
        [
            # 2014: A=1 won, B=2 lost (in next, no t1 base), C=3 lost (t1 base), D=4 did not
            # run (linked), E=5 won but not linked
            (2014, 1, t1, True, True, True, 0.10),
            (2014, 1, t2, True, True, True, 0.02),
            (2014, 2, t1, True, True, True, 0.01),
            (2014, 2, t2, True, True, True, 0.03),
            (2014, 3, t1, False, True, True, 0.20),
            (2014, 4, t3, False, False, True, None),
            (2014, 5, t3, True, True, False, 0.20),
            # 2018: A re-elected again (not linked as a 2018 term), B present but not elected,
            # E seat, F=6 lost (t1 base), G=7 won
            (2018, 1, t1, True, False, False, None),
            (2018, 2, t2, False, False, False, None),
            (2018, 5, t3, True, False, False, None),
            (2018, 6, t1, False, True, True, 0.06),
            (2018, 7, t2, True, True, True, 0.50),
            # 2022: G seat
            (2022, 7, t2, True, False, False, None),
        ]
    )
    pyrows = []

    def add(t0, did, town, ys, drop_k=None, linked=True):
        for k, y in zip((2, 3, 4), ys, strict=True):
            value = None if k == drop_k else bool(y)
            pyrows.append((t0, did, town, t0 + k, linked, value))

    add(2014, 1, t1, (1, 1, 1))  # A, T1: won rows with y = 1
    add(2014, 1, t2, (0, 0, 0))
    add(2014, 2, t1, (1, 1, 1))  # B, T1: lost rows with y = 1
    add(2014, 2, t2, (0, 0, 0))
    add(2014, 3, t1, (0, 0, 0), drop_k=3)  # C: its k = 3 payment is null, so the row is dropped
    add(2014, 4, t3, (1, 1, 1))  # D: did not run, no fit row
    add(2014, 5, t3, (1, 1, 1), linked=False)  # E: not linked, no fit row
    add(2018, 6, t1, (0, 0, 0))  # F: lost
    add(2018, 7, t2, (0, 0, 0))  # G: won
    return pairs, py_frame(pyrows)


def test_counts_by_hand():
    pairs, py = hand_panel()
    terms, rows = fit_parts(pairs, py)
    cov = gate.coverage(rows, terms, pairs)
    assert (cov["deputy_terms"], cov["lost_terms"]) == (5, 3)  # A, B, C, F, G; B, C, F
    assert (cov["rows"], cov["pairs"], cov["towns"]) == (20, 7, 2)
    assert cov["by_t0"]["2014"] == {"deputy_terms": 3, "lost_terms": 2, "won_terms": 1, "rows": 14}
    assert cov["by_t0"]["2018"] == {"deputy_terms": 2, "lost_terms": 1, "won_terms": 1, "rows": 6}
    assert cov["linked_terms"] == 6 and cov["not_ran_terms"] == 1  # D
    assert cov["elected_ids"] == {"2014": 3, "2018": 3, "2022": 1}
    assert cov["lost_no_t1_base"] == 1  # B
    assert cov["won_no_t1_base"] == 0
    assert cov["lost_in_next"] == 1  # B sat in 2018 pairs, not elected
    assert cov["cells"]["2"] == {"town_years": 4, "town_years_both": 2, "rows_in_both": 5}
    assert cov["cells"]["3"] == {"town_years": 4, "town_years_both": 2, "rows_in_both": 4}
    assert cov["cells"]["4"] == {"town_years": 4, "town_years_both": 2, "rows_in_both": 5}
    assert set(rows["group"].to_list()) == {"won", "lost"}
    out = gate.outcome(rows)
    assert out["base_won"] == pytest.approx(3 / 9)  # A at T1 only; won rows: A (6) and G (3)
    assert out["base_all"] == pytest.approx(6 / 20)  # A at T1 (3) and B at T1 (3)
    assert set(out) == {"base_won", "base_all"}


def test_rows_columns():
    pairs, py = hand_panel()
    _, rows = fit_parts(pairs, py)
    first = rows.filter((pl.col("deputy_id") == 2) & (pl.col("year") == 2018)).row(0, named=True)
    assert first["k"] == 4 and first["lost"] == 1.0 and first["y"] == 1.0
    assert first["pair"] == f"2014|2|{AMAZON[0]}"
    assert first["town_year"] == f"{AMAZON[0]}|2018"
    assert first["dterm"] == "2014|2"
    won = rows.filter(pl.col("group") == "won")
    assert set(won["lost"].to_list()) == {0.0}


# --- 4. The placebo fits on a planted effect


@pytest.mark.parametrize("seed", SEEDS)
def test_planted_effect_is_found_and_mde_follows_the_larger_se(seed):
    pairs, py = synthetic(seed, effect=0.2, effect_k=4)
    results = gate.build_results(pairs, py)
    k4, k3 = results["placebo"]["k4"], results["placebo"]["k3"]
    assert abs(k4["b"] - 0.2) <= 4 * k4["se"]
    assert k4["se"] == max(k4["se_deputy"], k4["se_town"])
    assert k4["mde"] == pytest.approx(2.8016 * k4["se"], abs=1e-3)
    assert k3["mde"] == pytest.approx(2.8016 * k3["se"], abs=1e-3)
    assert results["power"]["mde"] == max(results["power"]["mde_k3"], results["power"]["mde_k4"])
    assert results["power"]["mde_k4"] == k4["mde"] and results["power"]["mde_k3"] == k3["mde"]
    assert results["power"]["margin"] == pytest.approx(results["power"]["mde"] / 0.0424)
    assert results["power"]["powered"] == int(results["power"]["mde"] <= 0.0339)
    assert k4["fail"] == 1  # a planted 0.2 is far above 0.0212 and p is tiny
    assert results["placebo"]["validity_fail"] == 1
    for block in (k3, k4):
        assert block["n_rows"] == results["coverage"]["rows"]
        assert 0 < block["n_fit"] <= block["n_rows"]
        assert 0 < block["n_treated"] < block["n_rows"]
        assert block["n_clusters_deputy"] == results["coverage"]["deputy_terms"]
        assert block["p_deputy"] == pytest.approx(gate._normal_p(block["b"], block["se_deputy"]))
        assert block["p_town"] == pytest.approx(gate._normal_p(block["b"], block["se_town"]))
    assert z_multiplier() == pytest.approx(2.8016, abs=1e-4)


@pytest.mark.parametrize("seed", SEEDS)
def test_no_effect_gives_a_small_b(seed):
    pairs, py = synthetic(seed, effect=0.0)
    results = gate.build_results(pairs, py)
    for key in ("k3", "k4"):
        block = results["placebo"][key]
        assert abs(block["b"]) <= 4 * block["se"]
    assert results["power"]["mde"] > 0


def test_a_fit_without_variation_in_p_raises():
    pairs, py = synthetic(0, n_dep=10)
    _, rows = fit_parts(pairs, py)
    with pytest.raises(gate.GateError, match="no variation"):
        gate.placebo_fit(rows.filter(pl.col("lost") == 0.0), 4)
    with pytest.raises(gate.GateError, match="no variation"):
        gate.placebo_fit(rows.clear(), 4)


# --- 5. The validity rule


@pytest.mark.parametrize(
    ("b", "p", "fail"),
    [
        (0.03, 0.01, 1),  # big and significant
        (-0.03, 0.01, 1),  # the sign does not matter
        (0.03, 0.20, 0),  # big, not significant
        (0.01, 0.01, 0),  # significant, small
        (0.01, 0.20, 0),  # neither
        (0.0212, 0.049, 1),  # at the size limit counts
        (0.03, 0.05, 0),  # p must be below 0.05
        (float("nan"), 0.01, 0),
        (0.03, float("nan"), 0),
    ],
)
def test_validity_rule_by_hand(b, p, fail):
    assert gate.validity_rule(b, p) == fail


def test_validity_fail_is_one_when_only_one_fit_fails(monkeypatch):
    def fake(fails):
        def fit(rows, k):
            return {"fail": fails[k], "mde": 0.01, "se": 0.004}

        return fit

    for fails, expected in (({3: 1, 4: 0}, 1), ({3: 0, 4: 1}, 1), ({3: 0, 4: 0}, 0)):
        monkeypatch.setattr(gate, "placebo_fit", fake(fails))
        assert gate.placebo_block(pl.DataFrame())["validity_fail"] == expected


@pytest.mark.parametrize("seed", SEEDS)
def test_validity_fail_with_a_real_effect_at_t0_plus_3_only(seed):
    pairs, py = synthetic(seed, effect=0.25, effect_k=3)
    placebo = gate.build_results(pairs, py)["placebo"]
    assert placebo["k3"]["fail"] == 1
    assert placebo["validity_fail"] == 1


# --- 6. Nothing of t0 + 1, t0 + 5 or the `*_next` columns enters a number


@pytest.mark.parametrize("seed", SEEDS)
def test_results_do_not_change_with_unread_columns_or_other_years(tmp_path, seed):
    pairs, py = synthetic(seed, with_out=True)
    full = with_extras(py, seed)
    # Rows the file holds and the gate must not read: t0 + 1 and a t0 = 2022 term.
    extra = (
        py.filter(pl.col("t0") == 2014)
        .head(40)
        .with_columns(pl.lit(2022, dtype=pl.Int64).alias("t0"), (pl.col("year") + 8).alias("year"))
    )
    full = pl.concat([full, with_extras(extra, seed + 1)])
    _, base = run_gate(tmp_path, pairs, full)
    k1 = (pl.col("year") - pl.col("t0")) == 1
    rng = np.random.default_rng(seed + 100)
    changed = full.with_columns(
        pl.Series("paid_next", rng.random(full.height) * 1e6),
        pl.Series("paid_next_any", rng.random(full.height) < 0.9),
        pl.Series("pix_next", rng.random(full.height) * 1e6),
        pl.Series("paid_now", rng.random(full.height) * 1e6),
        pl.when(k1)
        .then(~pl.col("paid_now_any"))
        .otherwise(pl.col("paid_now_any"))
        .alias("paid_now_any"),
    )
    sub = tmp_path / "again"
    sub.mkdir()
    _, other = run_gate(sub, pairs, changed)
    assert other == base
    assert base["coverage"]["towns"] <= len(HALF)  # the OUT town is gone


# --- 7. results.json


def test_results_keys_and_finite(tmp_path):
    pairs, py = synthetic(1, with_out=True)
    summary, results = run_gate(tmp_path, pairs, py)
    assert set(results) == {"design", "coverage", "outcome", "placebo", "power", "estimates"}
    assert set(results["design"]) == {"terms", "fit_years", "placebo_years", "thresholds"}
    assert results["design"]["terms"] == [2014, 2018]
    assert results["design"]["fit_years"] == "t0 + 2 to t0 + 4"
    assert results["design"]["placebo_years"] == "t0 + 3 and t0 + 4, separate fits"
    cov = results["coverage"]
    for key in (
        "deputy_terms",
        "lost_terms",
        "rows",
        "pairs",
        "towns",
        "by_t0",
        "not_ran_terms",
        "linked_terms",
        "elected_ids",
        "lost_no_t1_base",
        "won_no_t1_base",
        "lost_in_next",
        "cells",
    ):
        assert key in cov
    assert set(cov["elected_ids"]) == {"2014", "2018", "2022"}
    assert set(cov["by_t0"]) == {"2014", "2018"} and set(cov["cells"]) == {"2", "3", "4"}
    assert set(results["outcome"]) == {"base_won", "base_all"}
    for key in ("k3", "k4"):
        block = results["placebo"][key]
        for field in (
            "b",
            "se_deputy",
            "p_deputy",
            "se_town",
            "p_town",
            "se",
            "mde",
            "n_rows",
            "n_fit",
            "n_treated",
            "n_clusters_deputy",
            "n_clusters_town",
            "fail",
        ):
            assert field in block
    assert results["placebo"]["validity_fail"] in (0, 1)
    for key in ("mde_k3", "mde_k4", "mde", "limit", "smallest_effect", "margin", "powered"):
        assert key in results["power"]
    assert results["power"]["limit"] == 0.0339 and results["power"]["smallest_effect"] == 0.0424
    assert results["estimates"]["finite"] is True
    for key in results:
        assert "." not in key
    out = tmp_path / "out"
    write_results(out, summary, results)
    assert json.loads((out / "results.json").read_text(encoding="utf-8")) == results


def test_finite_is_false_when_a_placebo_se_is_not_finite():
    pairs, py = synthetic(2, n_dep=60)
    terms, rows = fit_parts(pairs, py)
    cov = gate.coverage(rows, terms, pairs)
    out = gate.outcome(rows)
    placebo = gate.placebo_block(rows)
    assert gate.assemble(cov, out, placebo)["estimates"]["finite"] is True
    for field in ("se", "se_deputy", "mde", "b"):
        broken = json.loads(json.dumps(placebo))
        broken["k4"][field] = float("nan")
        results = gate.assemble(cov, out, broken)
        assert results["estimates"]["finite"] is False
    broken = json.loads(json.dumps(placebo))
    broken["k3"]["se"] = float("nan")
    broken["k3"]["mde"] = float("nan")
    results = gate.assemble(cov, out, broken)
    assert results["estimates"]["finite"] is False
    assert results["power"]["mde"] is None and results["power"]["powered"] == 0
    assert results["placebo"]["k3"]["se"] is None
    # a null count is not finite either
    assert gate.assemble({**cov, "lost_terms": None}, out, placebo)["estimates"]["finite"] is False


def test_zero_or_non_finite_se_gives_nan_not_an_error():
    assert math.isnan(gate._se(0.0)) and math.isnan(gate._se(float("inf")))
    assert gate._se(0.5) == 0.5
    assert math.isnan(gate._normal_p(0.1, 0.0))


# --- Summary


def test_summary_lines(tmp_path):
    pairs, py = synthetic(3)
    summary, results = run_gate(tmp_path, pairs, py)
    assert summary.startswith("# 0047_lameduck_gate, run ")
    assert gate.summarize(results, "42").splitlines()[0] == "# 0047_lameduck_gate, run 42"
    for needed in (
        "reads no payment of t0 + 5",
        "`paid_next`, `paid_next_any` and `pix_next` are never loaded",
        "Nothing on the exploration half is a finding",
        "against 513 seats",
        "coverage.lost_no_t1_base",
        "coverage.lost_in_next",
        "is read as lost, which pulls b toward zero",
        "placebo.validity_fail",
        "power.mde",
        "t0 + 3",
        "t0 + 4",
        "0.0339",
        "0.0424",
        "estimates.finite",
    ):
        assert needed in summary
