"""Tests for explore/0022_churches_gate_b100_f1.py, on synthetic frames built here (fork f1)."""

import copy
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

REPO = Path(__file__).resolve().parents[1]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


# The parent's test file holds the synthetic helpers (council, candidates, reader, ...).
pt = _load("churches_gate_parent_tests_f1", REPO / "tests" / "test_explore_churches_gate.py")
fx = _load("churches_gate_b100_f1", REPO / "explore" / "0022_churches_gate_b100_f1.py")
parent = fx.parent

SEEDS = [1, 2, 3, 4, 5]
FORK_TOWNS = [
    {"sg_ue": "1", "cd_ibge": "1500001", "d": 300, "elected": "PASTOR A", "other": "B"},
    {"sg_ue": "2", "cd_ibge": "1500002", "d": 800, "elected": "PASTOR C", "other": "D"},
    {"sg_ue": "3", "cd_ibge": "1500003", "d": 1200, "elected": "PASTOR E", "other": "F"},
    {"sg_ue": "4", "cd_ibge": "1500004", "d": -300, "elected": "PASTOR G", "other": "H"},
]


def test_the_window_is_one_percent():
    assert fx.WINDOW == 0.010


def test_the_window_keeps_0_3_and_0_8_and_drops_1_2_and_inverted_pairs():
    cv, turnout = pt.council(2012, FORK_TOWNS)
    pairs, crosswalk = fx.close_pairs_year_window(cv, turnout, 2012)
    assert sorted(pairs["sg_ue"].to_list()) == ["1", "2"]
    assert crosswalk.height == len(FORK_TOWNS)
    # the parent's 0.50% window keeps only the first
    assert parent.close_pairs_year(cv, turnout, 2012)[0]["sg_ue"].to_list() == ["1"]
    # the edge is kept: exactly 1.00%
    cv, turnout = pt.council(2012, [{**FORK_TOWNS[0], "d": 1000}])
    assert fx.close_pairs_year_window(cv, turnout, 2012)[0].height == 1
    # the columns are the parent's
    cv, turnout = pt.council(2012, FORK_TOWNS)
    assert (
        fx.close_pairs_year_window(cv, turnout, 2012)[0].columns
        == parent.close_pairs_year(cv, turnout, 2012)[0].columns
    )


def synthetic_files(seed, inside=120, outside=30):
    """The parent's synthetic inputs, with council gaps up to 1.2% so the window matters."""
    files, half = pt.synthetic_files(seed, inside, outside)
    rng = np.random.default_rng(seed + 500)
    towns = [(f"15{i:05d}", f"{i + 1}") for i in range(inside)] + [
        (f"35{i:05d}", f"9{i}") for i in range(outside)
    ]
    results, cands = {}, []
    for e in parent.ELECTIONS:
        rows = [
            {
                "sg_ue": sg,
                "cd_ibge": code,
                "d": int(rng.integers(1, 1200)),
                "elected": f"PASTOR NOMEUNICO{sg}" if i % 2 else f"NOMEUNICO{sg}",
                "other": f"OUTRO NOMEUNICO{sg}",
            }
            for i, (code, sg) in enumerate(towns)
        ]
        cv, turnout = pt.council(e, rows)
        results[f"candidate_votes_{e}.parquet"] = cv
        results[f"turnout_{e}.parquet"] = turnout
        cands.append(pt.candidates(e, rows))
    files["tse_results"] = results
    files["tse_candidates"] = {"candidates.parquet": pl.concat(cands)}
    return files, half


@pytest.mark.parametrize("seed", SEEDS)
def test_design_a_and_the_measure_check_equal_the_parents(seed):
    files, half = synthetic_files(seed)
    got = fx.build(pt.reader(files), half, n_draws=40)
    want = parent.build(pt.reader(files), half, n_draws=40)
    assert json.dumps(got["a"], sort_keys=True) == json.dumps(want["a"], sort_keys=True)
    assert got["k2a"] == want["k2a"]
    assert got["coverage"] == want["coverage"]
    # the wider window finds more pairs, and nothing else about design B's counts is renamed
    assert got["b"]["counts"]["pairs"] > want["b"]["counts"]["pairs"]
    assert set(got) == set(want)
    assert set(got["b"]) == set(want["b"])
    assert set(got["b"]["counts"]) == {*want["b"]["counts"], "window"}
    assert got["b"]["counts"]["window"] == 0.010


@pytest.mark.parametrize("pairs", [1000, 999])
@pytest.mark.parametrize("seed", SEEDS)
def test_combined_fields_follow_the_parents_functions(seed, pairs, monkeypatch):
    files, half = synthetic_files(seed, inside=40, outside=5)
    a_block = pt.design(300 + seed, "races_h", omnibus=0.4, fail=0, share=0.2)
    b_block = pt.design(pairs, "pairs", omnibus=0.3, fail=0, share=0.1)
    monkeypatch.setattr(parent, "run_design_a", lambda panel, pre, n: copy.deepcopy(a_block))
    monkeypatch.setattr(parent, "run_design_b", lambda table, n: copy.deepcopy(b_block))
    got = fx.build(pt.reader(files), half, n_draws=10)
    k2a = got["k2a"]
    coverage = got["coverage"]
    want = parent.combine(copy.deepcopy(a_block), copy.deepcopy(b_block), k2a, coverage)
    for key in ("k1", "power", "validity", "placebo", "design", "estimates"):
        assert got[key] == want[key]
    assert got["design"]["usable_b"] is (pairs >= 1000)
    assert got["k1"]["both_below"] == 0


@pytest.mark.parametrize("seed", SEEDS)
def test_rows_outside_the_exploration_half_never_reach_a_result(seed):
    files, half = synthetic_files(seed)
    full = fx.build(pt.reader(files), half, n_draws=40)
    clean = fx.build(pt.reader(pt.drop_outsiders(files, half)), half, n_draws=40)
    assert json.dumps(full, sort_keys=True) == json.dumps(clean, sort_keys=True)
    assert full["coverage"]["towns"] == len(half)
    assert full["b"]["counts"]["pairs"] > 0


@pytest.mark.parametrize("seed", SEEDS)
def test_town_year_rows_of_2020_or_later_are_never_used(seed):
    files, half = synthetic_files(seed)
    base = fx.build(pt.reader(files), half, n_draws=40)
    town_year = files["religious_org_panel"]["town_year.parquet"]
    late = pl.col("year") >= 2020
    changed = town_year.with_columns(
        pl.when(late).then(pl.col("opened_all") + 10**6).otherwise(pl.col("opened_all")),
        pl.when(late).then(pl.col("population") * 1000).otherwise(pl.col("population")),
    )
    files["religious_org_panel"]["town_year.parquet"] = changed
    again = fx.build(pt.reader(files), half, n_draws=40)
    assert json.dumps(base, sort_keys=True) == json.dumps(again, sort_keys=True)
    assert fx.parent.load_town_year(pt.reader(files), half)["year"].max() == 2019


@pytest.mark.parametrize("seed", SEEDS)
def test_no_ballot_name_is_written_and_the_window_is_recorded(seed, tmp_path):
    files, half = synthetic_files(seed)
    results = fx.build(pt.reader(files), half, n_draws=40)
    from terrain.explore import write_results

    write_results(tmp_path, fx.summarize(results), results)
    text = (tmp_path / "results.json").read_text(encoding="utf-8")
    summary = (tmp_path / "summary.md").read_text(encoding="utf-8")
    assert "NOMEUNICO" not in text + summary and "PASTOR" not in text + summary
    assert json.loads(text)["b"]["counts"]["window"] == 0.010


def test_the_summary_states_the_window_and_the_incumbent_caveat():
    files, half = synthetic_files(1)
    results = fx.build(pt.reader(files), half, n_draws=20)
    summary = fx.summarize(results)
    first = summary.split("\n")[0]
    assert "1.00%" in first and "fork of step s2" in first
    assert "0.50%" not in summary
    assert "(1.00% of valid votes)" in summary
    assert "incumbents" in summary


def test_the_script_restricts_and_reads_the_national_half():
    source = (REPO / "explore" / "0022_churches_gate_b100_f1.py").read_text(encoding="utf-8")
    assert "exploration_municipalities(store, national=True)" in source
    assert "restrict(" in source
