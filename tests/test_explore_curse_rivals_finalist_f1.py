import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

REPO = Path(__file__).resolve().parents[1]


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, REPO / "explore" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


f1 = _load("curse_rivals_finalist_f1_test", "0012_curse_rivals_finalist_f1.py")
rivals = f1.rivals
gate = f1.gate
main = f1.main
SEEDS = [1, 2, 3, 4, 5]
PLANTED = 0.20


def reject_nan(token: str):
    raise ValueError(f"not standard JSON: {token}")


def planted(election: int, sitting: bool) -> float:
    """Finalist jump: -0.15 before 2020's cohort, 0.05 in 2020, plus 0.20 for sitting in 2020."""
    base = {2004: -0.15, 2008: -0.15, 2012: -0.15, 2016: -0.15, 2020: 0.05}[election]
    return base + (PLANTED if sitting and election == 2020 else 0.0)


def make_panel(races: int = 500, seed: int = 1, noise: float = 0.01, null_every: int = 0):
    """Two rows per race, five elections. 40% of races are sitting-mayor races (one row with
    `finalist_eligible` false, which gets the poison 50 in `finalist_wins_next`)."""
    rng = np.random.default_rng(seed)
    parts = []
    for e in gate.ELECTIONS:
        m = np.repeat(rng.uniform(0.0005, 0.2, races), 2)
        margin = np.tile([1, -1], races) * m
        win = margin > 0
        sitting_race = rng.random(races) < 0.4
        sitting = np.repeat(sitting_race, 2)
        eligible: list = [True] * (2 * races)
        for i in range(races):
            if sitting_race[i]:
                pick = int(rng.integers(0, 2))
                eligible[2 * i], eligible[2 * i + 1] = pick != 0, pick == 0
        if null_every:
            for i in range(0, races, null_every):
                eligible[2 * i] = None
        ok = np.array([x is not False for x in eligible])
        jump = np.array([planted(e, bool(s)) for s in sitting])
        index = np.repeat(np.arange(races), 2)
        y_fin = 0.3 + 0.1 * margin + jump * win + rng.normal(0, noise, 2 * races)
        y_party = 0.5 + 0.3 * margin + 0.1 * win + rng.normal(0, noise, 2 * races)
        parts.append(
            pl.DataFrame(
                {
                    "election": np.full(2 * races, e),
                    "cd_ibge": [f"15{i:05d}" for i in index],
                    "margin": margin,
                    "win": win,
                    "finalist_eligible": pl.Series(eligible, dtype=pl.Boolean),
                    "party_wins_next": y_party,
                    "finalist_wins_next": np.where(ok, y_fin, 50.0),
                }
            )
        )
    return pl.concat(parts)


def small_draws(panel: pl.DataFrame, n: int = 4) -> np.ndarray:
    return gate.sign_draws(gate.n_races(panel), draws=n)


def write_record(path: Path, b: float = 0.0) -> Path:
    path.write_text(json.dumps({"h1": {"diff": {"b": b}}}), encoding="utf-8")
    return path


# --- Done when 1: the planted difference


@pytest.mark.parametrize("seed", SEEDS)
def test_planted_sitting_minus_open_difference_is_recovered(seed, tmp_path):
    panel = make_panel(seed=seed)
    _, results = f1.build_results(panel, small_draws(panel), write_record(tmp_path / "r.json"))
    r = results["r1f"]
    assert r["diff"]["b"] == pytest.approx(PLANTED, rel=0.10)
    assert r["open"]["b"] == pytest.approx(0.20, rel=0.10)
    assert r["sitting"]["b"] == pytest.approx(0.40, rel=0.10)
    assert results["estimates"]["finite"] is True
    assert r["null_races"] == 0


# --- Done when 2: the type is set before the eligible filter


def test_a_sitting_race_keeps_its_type_when_only_its_eligible_row_remains():
    rows = pl.DataFrame(
        {
            "race": [0, 0, 1, 1],
            "election": [2008] * 4,
            "finalist_eligible": [True, True, False, True],
        }
    )
    typed, eligible = f1.typed_rows(rows)
    assert eligible["race"].to_list() == [0, 0, 1]
    assert eligible["type"].to_list() == ["open", "open", "sitting"]
    assert eligible["cell"].to_list()[-1] == "2008_sitting"
    # typing after the filter would call the same race open
    wrong = rivals.add_cell(main.eligible_rows(rows), rivals.race_type_expr())
    assert wrong["type"].to_list()[-1] == "open"


# --- Done when 3: eligible rows only, null types counted and left out


def test_only_eligible_rows_enter_and_null_type_races_are_counted_and_left_out():
    panel = make_panel(races=100, null_every=10)
    table = gate.prepare(panel)
    draws = small_draws(panel)
    r = f1.r1f_estimates(table, draws)
    assert r["null_races"] == 10 * len(gate.ELECTIONS)
    # the poison 50 sits on ineligible rows: it would show if one entered the fit
    assert all(abs(v) < 1.0 for v in r["b"].values())
    typed, rows = f1.typed_rows(table)
    assert rows["finalist_eligible"].fill_null(False).all()
    # a fit on the typed rows with the null-type races removed gives the same numbers
    clean = rows.filter(pl.col("type").is_not_null())
    again = f1.fit_types(clean, draws)
    assert again["diff"]["b"] == pytest.approx(r["diff"]["b"])
    assert again["diff"]["se"] == pytest.approx(r["diff"]["se"])
    # counts: every eligible row is counted once
    total = sum(sum(v.values()) for v in r["counts"]["rows"].values())
    assert total == rows.height
    assert sum(v["null"] for v in r["counts"]["rows"].values()) > 0


# --- The mix


@pytest.mark.parametrize("seed", SEEDS)
def test_mix_uses_this_fits_pre_effects_and_the_finalist_swing(seed):
    panel = make_panel(races=300, seed=seed)
    table = gate.prepare(panel)
    r = f1.r1f_estimates(table, small_draws(panel))
    mix = r["mix"]
    expected = sum(
        (mix["share_post"][t] - mix["share_pre"][t]) * r["b"][f"pre_{t}"] for t in f1.R1_TYPES
    )
    assert mix["shift"] == pytest.approx(expected)
    _, rows = f1.typed_rows(table)
    swing = main.h1_difference(rows, "finalist_wins_next", small_draws(panel))["b"]
    assert mix["swing_b"] == pytest.approx(swing)
    assert mix["share_of_swing"] == pytest.approx(expected / swing)


# --- Done when 4: R0 equals the parent's


def test_r0_block_equals_the_parents_output(tmp_path):
    panel = make_panel(races=200)
    record = write_record(tmp_path / "r.json", 0.01)
    draws = small_draws(panel)
    _, fork = f1.build_results(panel, draws, record)
    # the parent reads party_wins_next and finalist_eligible only; give it the columns it needs
    full = panel.with_columns(
        pl.lit(0).alias("n_mayor_cands"),
        pl.lit(True).alias("party_held_mayor_lag"),
        pl.lit(0.0).alias("fin_age"),
    )
    _, parent = rivals.build_results(full, draws, record)
    assert fork["checks"] == parent["checks"]
    assert fork["design"] == parent["design"]


# --- Done when 5: the half


def test_rows_outside_the_half_are_dropped_before_estimation():
    panel = make_panel(races=60)
    inside = frozenset(f"15{i:05d}" for i in range(0, 60, 2))

    def read(name: str, columns: list[str]) -> pl.DataFrame:
        election = int(name.split("_")[1])
        extra = [c for c in columns if c not in panel.columns]
        frame = panel.filter(pl.col("election") == election)
        return frame.with_columns([pl.lit(None).alias(c) for c in extra]).select(columns)

    loaded = f1.load(read, inside)
    assert set(loaded["cd_ibge"].unique().to_list()) == set(inside)
    assert loaded.height == len(inside) * 2 * len(gate.ELECTIONS)


# --- Done when 6 and 7: the figure and results.json


def test_one_figure_and_the_results_keys(tmp_path):
    panel = make_panel(races=150)
    out = tmp_path / "out"
    summary, results = f1.run(panel, small_draws(panel), out, write_record(tmp_path / "r.json"))
    pngs = sorted((out / "figures").glob("*.png"))
    assert [p.name for p in pngs] == [f1.FIGURE]
    assert 0 < pngs[0].stat().st_size < 400_000
    assert results["figures"]["count"] == 1

    from terrain.explore import write_results

    write_results(out, summary, results)
    loaded = json.loads(
        (out / "results.json").read_text(encoding="utf-8"), parse_constant=reject_nan
    )
    assert loaded["design"] == {"h": 0.135, "kernel": "triangular", "seed": 20261122, "draws": 4}
    assert set(loaded["checks"]) == {"h1_reproduced", "h1_b", "h1_b_record", "h1_abs_diff"}
    assert loaded["estimates"]["finite"] is True
    r = loaded["r1f"]
    assert {"diff", "open", "sitting", "b", "null_races", "counts", "counts_h", "mix"} <= set(r)
    assert "by_election" in r
    for name in ("diff", "open", "sitting"):
        assert set(r[name]) == set(main.DIFF_FIELDS)
    assert set(r["b"]) == {"pre_open", "post_open", "pre_sitting", "post_sitting"}
    assert set(r["mix"]) == {"share_pre", "share_post", "shift", "swing_b", "share_of_swing"}
    assert set(r["counts"]) == set(r["counts_h"]) == {"races", "rows"}
    assert set(r["by_election"]) == {f"e{e}" for e in gate.ELECTIONS}
    lowered = summary.lower()
    assert "not a finding" in lowered
    assert "further analysis of data already seen" in lowered
    assert "one row per race" in lowered
    assert "exploration half" in lowered


# --- The parent's numbers shown for comparison


def test_the_parents_r1_constants_match_its_record():
    record = REPO / "research" / "explore-runs" / "0012" / f"{f1.PARENT_RUN}.json"
    r1 = json.loads(record.read_text(encoding="utf-8"))["r1"]
    for name in ("diff", "open", "sitting"):
        for key in ("b", "se", "ri_p"):
            assert f1.PARENT_R1[name][key] == pytest.approx(r1[name][key], rel=1e-12)
    assert f1.PARENT_R1["share_of_swing"] == pytest.approx(r1["mix"]["share_of_swing"], rel=1e-12)
