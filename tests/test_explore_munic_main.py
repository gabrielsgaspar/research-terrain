"""Tests for explore/0036_munic_main.py, on synthetic frames built here (idea 0036, s3)."""

import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("munic_main", REPO / "explore" / "0036_munic_main.py")
main = importlib.util.module_from_spec(SPEC)
sys.modules["munic_main"] = main
SPEC.loader.exec_module(main)

SEEDS = [1, 2, 3, 4, 5]
KEYS = list(main.PAIRS)
HEAD = "# 0036_munic_gate, run "


def write_record(directory, run_id, n_known, head=HEAD, with_json=True):
    (directory / f"{run_id}.md").write_text(f"{head}{run_id}\n\nbody\n", encoding="utf-8")
    if with_json:
        exposure = {k: {"n_known": v} for k, v in n_known.items()}
        (directory / f"{run_id}.json").write_text(
            json.dumps({"exposure": exposure}), encoding="utf-8"
        )


# --- Done when 1: the gate's record


def test_gate_record_reads_the_largest_run_id(tmp_path):
    write_record(tmp_path, 9, dict.fromkeys(KEYS, 1))
    write_record(tmp_path, 100, {"2013_2017": 5, "2017_2020": 6, "2020_2025": 7})
    write_record(tmp_path, 200, dict.fromkeys(KEYS, 3), head="# other_script, run ")
    write_record(tmp_path, 300, dict.fromkeys(KEYS, 4), with_json=False)
    record = main.gate_record(tmp_path)
    assert record["run_id"] == 100
    assert record["n_known"] == {"2013_2017": 5, "2017_2020": 6, "2020_2025": 7}


def test_gate_record_raises_without_a_record_or_with_a_missing_value(tmp_path):
    with pytest.raises(main.MainError, match="no 0036_munic_gate run record"):
        main.gate_record(tmp_path)
    write_record(tmp_path, 5, {"2013_2017": 5, "2017_2020": 6})
    with pytest.raises(main.MainError, match="2020_2025"):
        main.gate_record(tmp_path)


def test_known_rows_that_differ_from_the_record_raise():
    changes, _ = synthetic(1, towns=30)
    n = {k: main.known_rows(changes.filter(pl.col("edition") == v["edition"])).height
         for k, v in main.PAIRS.items()}  # fmt: skip
    record = {"run_id": 1, "n_known": n}
    assert main.prepare(changes, record).height == sum(n.values())
    record["n_known"]["2017_2020"] += 1
    with pytest.raises(main.MainError, match="2017_2020"):
        main.prepare(changes, record)


# --- Synthetic panels


def codes(n, prefix="15"):
    return [f"{prefix}{i:05d}" for i in range(n)]


def synthetic(seed, towns=400, effect=0.10, states=("15", "21", "31", "41")):
    """Three pairs; exposure raises P(any_new) by exactly `effect`; one null-free panel."""
    rng = np.random.default_rng(seed)
    rows = []
    for spec in main.PAIRS.values():
        for i in range(towns):
            state = states[i % len(states)]
            exposed = bool(rng.random() < 0.4)
            held = bool(rng.random() < 0.5)
            p_new = 0.30 + effect * exposed - 0.10 * held
            rows.append(
                {
                    "cd_ibge": f"{state}{i:05d}",
                    "edition": spec["edition"],
                    "prev_edition": spec["prev_edition"],
                    "items_valid": 10,
                    "window_start": spec["window_start"],
                    "window_end": spec["window_end"],
                    "window_months": spec["window_months"],
                    "months_above_p99": int(exposed) * int(rng.integers(1, 4)),
                    "max_ratio": float(rng.random() + exposed),
                    "exposed": exposed,
                    "held_prev": held,
                    "n_new": int(rng.poisson(0.5 + 3 * p_new)),
                    "any_new": bool(rng.random() < p_new),
                }
            )
    schema = {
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
        "held_prev": pl.Boolean,
        "n_new": pl.Int32,
        "any_new": pl.Boolean,
    }
    changes = pl.DataFrame(rows, schema=schema)
    return changes, mayor_panels(changes)


def mayor_panels(changes):
    """A winner row (win true, eligible alternating) and a loser row per town and election."""
    towns = sorted(changes["cd_ibge"].unique().to_list())
    panels = {}
    for election in main.MAYOR_ELECTIONS:
        rows = []
        for i, town in enumerate(towns):
            rows.append((election, town, True, i % 2 == 0))
            rows.append((election, town, False, True))
        panels[election] = pl.DataFrame(
            rows,
            schema={
                "election": pl.Int32,
                "cd_ibge": pl.Utf8,
                "win": pl.Boolean,
                "finalist_eligible": pl.Boolean,
            },
            orient="row",
        )
    return panels


def record_of(changes):
    n = {
        k: main.known_rows(changes.filter(pl.col("edition") == v["edition"])).height
        for k, v in main.PAIRS.items()
    }
    return {"run_id": 7, "n_known": n}


# --- Done when 2: recovering a known effect


@pytest.mark.parametrize("seed", SEEDS)
def test_main_recovers_the_effect_and_the_interval(seed):
    changes, panels = synthetic(seed, towns=1200)
    results = main.build_results(changes, panels, record_of(changes))
    m = results["main"]
    assert abs(m["b_pp"] - 10) < 3
    assert m["ci_high_pp"] == pytest.approx(m["b_pp"] + 1.959964 * m["se_pp"])
    assert m["ci_low_pp"] == pytest.approx(m["b_pp"] - 1.959964 * m["se_pp"])
    assert m["mde_pp_realised"] == pytest.approx(2.8 * m["se_pp"])
    assert m["n_rows"] == sum(m["n_rows_by_pair"].values())
    assert results["estimates"]["finite"] is True


# --- Done when 3: the reading


@pytest.mark.parametrize(
    ("b_pp", "p", "ci_high", "verdict", "supports", "against"),
    [
        (8.0, 0.01, 12.0, "supports", 1, 0),
        (8.0, 0.20, 12.0, "undecided", 0, 0),
        (-8.0, 0.01, 12.0, "undecided", 0, 0),
        (0.5, 0.60, 3.0, "against", 0, 1),
        (6.0, 0.001, 4.0, "undecided", 1, 1),  # impossible in practice: both
        (math.nan, math.nan, math.nan, "undecided", 0, 0),
    ],
)
def test_reading_verdicts(b_pp, p, ci_high, verdict, supports, against):
    r = main.reading(b_pp, p, ci_high)
    assert r == {
        "supports": supports,
        "against": against,
        "verdict": verdict,
        "not_a_test": True,
    }


# --- Done when 4: the mayor split


def test_mayor_match_by_hand():
    def panel(election, rows):
        return pl.DataFrame(
            [(election, *r) for r in rows],
            schema={
                "election": pl.Int32,
                "cd_ibge": pl.Utf8,
                "win": pl.Boolean,
                "finalist_eligible": pl.Boolean,
            },
            orient="row",
        )

    # town A: clean winner each year; the loser's row says the opposite of the winner's
    # town B: a tie in 2012 (no winner row); town C: winner with a null finalist_eligible in 2016
    panels = {
        2012: panel(
            2012,
            [
                ("A", True, True),
                ("A", False, False),
                ("B", False, True),
                ("B", False, False),
                ("C", True, False),
                ("C", False, True),
            ],
        ),  # fmt: skip
        2016: panel(
            2016,
            [
                ("A", True, False),
                ("A", False, True),
                ("B", True, True),
                ("C", True, None),
                ("C", False, True),
            ],
        ),  # fmt: skip
        2020: panel(
            2020,
            [("A", True, True), ("A", False, False), ("B", True, False), ("C", True, True)],
        ),  # fmt: skip
    }
    rows = pl.DataFrame(
        {
            "cd_ibge": [t for _ in main.PAIRS for t in "ABC"],
            "pair": [k for k in main.PAIRS for _ in "ABC"],
            "exposed": [1.0] * 9,
        }
    )
    matched, left_out = main.mayor_match(rows, panels)
    got = {(r["cd_ibge"], r["pair"]): r["can_run"] for r in matched.iter_rows(named=True)}
    assert got == {
        ("A", "2013_2017"): 1.0,  # 2012 winner; the loser's False is never used
        ("C", "2013_2017"): 0.0,
        ("A", "2017_2020"): 0.0,  # 2016 winner
        ("B", "2017_2020"): 1.0,
        ("A", "2020_2025"): 1.0,  # 2020 winner
        ("B", "2020_2025"): 0.0,
        ("C", "2020_2025"): 1.0,
    }
    assert left_out == 2  # B in 2013_2017 (tie), C in 2017_2020 (null)


def test_mayor_match_raises_on_two_winners():
    changes, panels = synthetic(1, towns=8)
    extra = panels[2012].head(1).with_columns(pl.lit(True).alias("win"))
    panels[2012] = pl.concat([panels[2012], extra])
    rows = main.prepare(changes, record_of(changes))
    with pytest.raises(main.MainError, match="more than one winner"):
        main.mayor_match(rows, panels)


# --- Done when 5: the columns read


def test_columns_read_leave_out_forbidden_ones():
    assert not [c for c in main.MAYOR_COLUMNS if c.endswith("_next")]
    assert set(main.MAYOR_COLUMNS) == {"election", "cd_ibge", "win", "finalist_eligible"}
    assert "n_lost" not in main.CHANGES_COLUMNS
    assert "held_now" not in main.CHANGES_COLUMNS
    assert len(main.CHANGES_COLUMNS) == 13


# --- Done when 6: keys and restrict


def test_load_restricts_and_asks_for_the_listed_columns():
    changes, panels = synthetic(2, towns=12)
    keep = frozenset(codes(12, "15")) | frozenset(codes(12, "21"))
    asked = []

    def read(name, columns):
        asked.append((name, columns))
        if name == "munic_risk_changes":
            return pl.concat(
                [changes, changes.head(1).with_columns(pl.lit("9900000").alias("cd_ibge"))]
            )
        return panels[int(name.split("_")[1])]

    got_changes, got_panels = main.load(read, keep)
    assert set(got_changes["cd_ibge"].to_list()) <= keep
    assert "9900000" not in got_changes["cd_ibge"].to_list()
    assert all(set(p["cd_ibge"].to_list()) <= keep for p in got_panels.values())
    assert asked[0] == ("munic_risk_changes", main.CHANGES_COLUMNS)
    assert [n for n, _ in asked[1:]] == ["panel_2012", "panel_2016", "panel_2020"]
    assert all(c == main.MAYOR_COLUMNS for _, c in asked[1:])


def test_results_have_every_key_and_the_summary_the_caveats(tmp_path):
    changes, panels = synthetic(3, towns=300)
    results = main.build_results(changes, panels, record_of(changes))
    assert list(results) == [
        "gate", "main", "reading", "secondary", "split_election", "split_mayor", "estimates",
    ]  # fmt: skip
    assert set(results["gate"]) == {"run_id", "n_known"}
    assert set(results["gate"]["n_known"]) == set(KEYS)
    assert set(results["main"]) == {
        "b_pp", "se_pp", "ci_low_pp", "ci_high_pp", "p", "mde_pp_realised", "n_rows", "n_towns",
        "n_rows_by_pair", "n_exposed_by_pair",
    }  # fmt: skip
    assert set(results["main"]["n_rows_by_pair"]) == set(KEYS)
    assert set(results["main"]["n_exposed_by_pair"]) == set(KEYS)
    assert results["reading"]["not_a_test"] is True
    sec = results["secondary"]
    assert set(sec) == {"n_new", "max_ratio", "months_above_p99", "town_fe"}
    assert set(sec["n_new"]) == {"b", "se", "p"}
    for k in ("max_ratio", "months_above_p99", "town_fe"):
        assert set(sec[k]) == {"b_pp", "se_pp", "p", "n_rows"}
    est = {"b_pp", "se_pp", "p"}
    assert set(results["split_election"]) == {"exposed", "exposed_x_election", "n_rows"}
    assert set(results["split_election"]["exposed"]) == est
    assert set(results["split_mayor"]) == {
        "exposed", "can_run", "exposed_x_can_run", "n_rows", "n_rows_left_out",
    }  # fmt: skip
    assert results["split_mayor"]["n_rows_left_out"] == 0
    assert results["estimates"] == {"finite": True}

    text = main.summarize(results)
    for needle in (
        "exposure is not random".capitalize(),
        "survey format",
        "not a test",
        "nothing here is a finding",
        "never be registered for confirmation".replace("never be", "may never be"),
    ):
        assert needle in text, needle
    main.write_results(tmp_path, text, results)
    assert json.loads((tmp_path / "results.json").read_text(encoding="utf-8"))["main"][
        "ci_high_pp"
    ] == pytest.approx(results["main"]["ci_high_pp"])


def test_nulls_in_outcome_or_control_stop_the_run():
    changes, _ = synthetic(4, towns=20)
    record = record_of(changes)
    for column in ("any_new", "held_prev"):
        bad = changes.with_columns(
            pl.when(pl.int_range(pl.len()) == 0).then(None).otherwise(pl.col(column)).alias(column)
        )
        with pytest.raises(main.MainError, match=column):
            main.prepare(bad, record)
