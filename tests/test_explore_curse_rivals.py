import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "curse_rivals_0017", REPO / "explore" / "0012_curse_rivals.py"
)
cr = importlib.util.module_from_spec(SPEC)
sys.modules["curse_rivals_0017"] = cr
SPEC.loader.exec_module(cr)

gate = cr.gate
main = cr.main
SEEDS = [1, 2, 3, 4, 5]


def reject_nan(token: str):
    raise ValueError(f"not standard JSON: {token}")


def planted(election: int, sitting: bool) -> float:
    """R2: 2016 is 0.10 above 2008-2012. R1: 2020 rises 0.20 more for sitting-mayor races."""
    base = {2004: -0.15, 2008: -0.15, 2012: -0.15, 2016: -0.05, 2020: 0.05}[election]
    return base + (0.20 if sitting and election == 2020 else 0.0)


def make_panel(
    tau=planted,
    races: int = 500,
    seed: int = 1,
    noise: float = 0.01,
    null_every: int = 0,
    lag_poison: bool = False,
) -> pl.DataFrame:
    """Two rows per race, five elections; `party_wins_next` = 0.5 + 0.3 margin + tau x win.

    A fraction 0.4 of races are sitting-mayor races (one row `finalist_eligible` false). Every
    `null_every`-th race has a null `finalist_eligible` on its first row. `n_mayor_cands` is 2 or
    3, and 1 for every tenth race. Ineligible finalists get the poison 50 in `finalist_wins_next`;
    with `lag_poison`, 2004 and 2008 rows whose `party_held_mayor_lag` is false get 50 in
    `party_wins_next`.
    """
    rng = np.random.default_rng(seed)
    parts = []
    for e in gate.ELECTIONS:
        m = np.repeat(rng.uniform(0.0005, 0.2, races), 2)
        sign = np.tile([1, -1], races)
        margin = sign * m
        win = margin > 0
        sitting = np.repeat(rng.random(races) < 0.4, 2)
        eligible: list = [True] * (2 * races)
        # exactly one false row per sitting race, picked at random
        for i in range(races):
            a, b = 2 * i, 2 * i + 1
            if sitting[a]:
                pick = int(rng.integers(0, 2))
                eligible[a], eligible[b] = pick != 0, pick == 0
            else:
                eligible[a], eligible[b] = True, True
        if null_every:
            for i in range(0, races, null_every):
                eligible[2 * i] = None
        eligible_series = pl.Series("finalist_eligible", eligible, dtype=pl.Boolean)
        jump = np.array([tau(e, bool(s)) for s in sitting])
        cands = np.repeat(rng.integers(2, 4, races), 2)
        cands[np.repeat(np.arange(races) % 10 == 0, 2)] = 1
        lag = rng.random(2 * races) < 0.5
        y = 0.5 + 0.3 * margin + jump * win + rng.normal(0, noise, 2 * races)
        if lag_poison and e in (2004, 2008):
            y = np.where(lag, y, 50.0)
        ok = np.array([x is not False for x in eligible])
        index = np.repeat(np.arange(races), 2)
        parts.append(
            pl.DataFrame(
                {
                    "election": np.full(2 * races, e),
                    "cd_ibge": [f"15{i:05d}" for i in index],
                    "uf": ["PA" if i % 2 else "MA" for i in index],
                    "party": [f"P{s}" for s in sign],
                    "margin": margin,
                    "win": win,
                    "fin_female": rng.random(2 * races) < 0.3,
                    "fin_age": np.round(rng.normal(50, 8, 2 * races)),
                    "fin_higher_ed": rng.random(2 * races) < 0.5,
                    "party_held_mayor_lag": lag,
                    "ln_pop": np.repeat(rng.normal(9, 1, races), 2),
                    "n_mayor_cands": cands,
                    "bench_fed": np.zeros(2 * races, dtype=int),
                    "finalist_eligible": eligible_series,
                    "party_wins_next": y,
                    "finalist_wins_next": np.where(
                        ok, 0.3 + 0.1 * margin + rng.normal(0, noise, 2 * races), 50.0
                    ),
                }
            )
        )
    return pl.concat(parts)


def small_draws(panel: pl.DataFrame, n: int = 4) -> np.ndarray:
    return gate.sign_draws(gate.n_races(panel), draws=n)


def write_record(path: Path, b: float) -> Path:
    path.write_text(json.dumps({"h1": {"diff": {"b": b}}}), encoding="utf-8")
    return path


def build(panel: pl.DataFrame, tmp_path: Path, record_b: float = 0.0):
    record = write_record(tmp_path / "record.json", record_b)
    return cr.build_results(panel, small_draws(panel), record)


# --- Done when 1: planted effects are recovered


@pytest.mark.parametrize("seed", SEEDS)
def test_planted_r1_difference_and_r2_cohort_are_recovered(seed, tmp_path):
    panel = make_panel(seed=seed)
    _, results = build(panel, tmp_path)
    assert results["r1"]["diff"]["b"] == pytest.approx(0.20, rel=0.10)
    assert results["r2"]["party"]["d2016_minus_pre"]["b"] == pytest.approx(0.10, rel=0.10)
    assert results["declared"]["r1_type_difference"]["b"] == results["r1"]["diff"]["b"]
    assert results["estimates"]["finite"] is True


# --- Done when 2: race types


def test_race_types_one_false_is_sitting_both_true_open_any_null_left_out():
    rows = pl.DataFrame(
        {
            "race": [0, 0, 1, 1, 2, 2, 3, 3, 4, 4],
            "election": [2008] * 10,
            "finalist_eligible": [True, True, False, True, False, False, None, True, None, False],
        }
    )
    typed = cr.add_cell(rows, cr.race_type_expr())
    assert typed["type"].to_list() == [
        "open", "open", "sitting", "sitting", "sitting", "sitting", None, None, None, None,
    ]  # fmt: skip
    assert typed["cell"].to_list()[:2] == ["2008_open", "2008_open"]
    assert typed["cell"].to_list()[-1] is None


def test_null_races_are_counted_and_left_out_of_r1(tmp_path):
    panel = make_panel(races=100, null_every=10)
    table = gate.prepare(panel)
    r1 = cr.r1_estimates(table, small_draws(panel), 0.2)
    assert r1["null_races"] == 10 * len(gate.ELECTIONS)
    assert all(r1["counts"][f"e{e}"]["null"] == 10 for e in gate.ELECTIONS)
    typed = r1["counts"]["e2008"]
    assert typed["open"] + typed["sitting"] + typed["null"] == 100


# --- Done when 3: the mix


def test_mix_shift_and_share_of_swing_match_the_formula():
    pre = {"open": 0.6, "sitting": 0.4}
    post = {"open": 0.5, "sitting": 0.5}
    b_pre = {"open": -0.1, "sitting": -0.3}
    shift = cr.mix_shift(pre, post, b_pre)
    assert shift == pytest.approx((-0.1) * (-0.1) + (0.1) * (-0.3))
    assert cr.share_of_swing(shift, 0.2) == pytest.approx(-0.1)
    assert np.isnan(cr.share_of_swing(shift, 0.0))


def test_shares_count_typed_races_inside_h_only():
    races = pl.DataFrame(
        {
            "race": range(7),
            "election": [2008, 2008, 2012, 2016, 2020, 2020, 2020],
            "type": ["open", "sitting", "open", None, "sitting", "sitting", "open"],
            "abs_margin": [0.05, 0.05, 0.05, 0.05, 0.05, 0.05, 0.30],
        }
    )
    pre = cr.shares(races, cr.R1_TYPES, cr.PRE)
    post = cr.shares(races, cr.R1_TYPES, cr.POST)
    assert pre == {"open": pytest.approx(2 / 3), "sitting": pytest.approx(1 / 3)}
    assert post == {"open": 0.0, "sitting": 1.0}


@pytest.mark.parametrize("seed", SEEDS)
def test_r1_mix_uses_the_pre_effects_of_the_fit(seed):
    panel = make_panel(races=300, seed=seed)
    table = gate.prepare(panel)
    r1 = cr.r1_estimates(table, small_draws(panel), 0.25)
    mix = r1["mix"]
    expected = sum(
        (mix["share_post"][t] - mix["share_pre"][t]) * r1["b"][f"pre_{t}"] for t in cr.R1_TYPES
    )
    assert mix["shift"] == pytest.approx(expected)
    assert mix["share_of_swing"] == pytest.approx(expected / 0.25)
    assert sum(mix["share_pre"].values()) == pytest.approx(1.0)


# --- Done when 4: R0


def test_r0_reproduced_only_within_1e_6(tmp_path):
    panel = make_panel(races=200)
    _, first = build(panel, tmp_path)
    b = first["checks"]["h1_b"]
    _, same = build(panel, tmp_path, record_b=b)
    assert same["checks"]["h1_reproduced"] is True
    assert same["checks"]["h1_abs_diff"] == pytest.approx(0.0, abs=1e-12)
    _, off = build(panel, tmp_path, record_b=b + 1e-3)
    assert off["checks"]["h1_reproduced"] is False
    assert off["checks"]["h1_abs_diff"] == pytest.approx(1e-3)
    assert off["checks"]["h1_b_record"] == pytest.approx(b + 1e-3)


# --- Done when 5: Holm


def test_holm_adjusts_the_two_declared_p_values():
    assert cr.holm([0.01, 0.04]) == pytest.approx([0.02, 0.04])
    assert cr.holm([0.03, 0.02]) == pytest.approx([0.04, 0.04])
    assert cr.holm([0.6, 0.9]) == pytest.approx([1.0, 1.0])
    assert all(np.isnan(cr.holm([0.01, float("nan")])))


# --- Done when 6: R3


def test_r3_uses_only_2004_and_2008_and_incumbent_party_rows():
    panel = make_panel(races=300, lag_poison=True)
    table = gate.prepare(panel)
    rows = cr.incumbent_party_rows(table)
    assert set(rows["election"].unique().to_list()) == {2004, 2008}
    assert rows["party_held_mayor_lag"].all()
    assert set(cr.r3_rows(table)["election"].unique().to_list()) == {2004, 2008}
    r3 = cr.r3_estimates(table, small_draws(panel))
    # a row without the lag, if it were used, would pull b towards the poison value 50
    assert abs(r3["incumbent_party"]["triangular"]["b"]) < 1.0
    assert abs(r3["incumbent_party"]["uniform_10pct"]["b"]) < 1.0
    assert abs(r3["all_rows"]["triangular"]["b"]) > 1.0
    assert r3["incumbent_party"]["races_two_rows"] + r3["incumbent_party"]["races_no_row"] < 600
    assert r3["incumbent_party"]["races_two_rows"] > 0 and r3["incumbent_party"]["races_no_row"] > 0


def test_r3_recovers_the_planted_effect_of_2004_and_2008():
    panel = make_panel(races=500, seed=2)
    table = gate.prepare(panel)
    r3 = cr.r3_estimates(table, small_draws(panel))
    assert r3["all_rows"]["triangular"]["b"] == pytest.approx(-0.15, rel=0.10)
    assert r3["incumbent_party"]["triangular"]["b"] == pytest.approx(-0.15, rel=0.15)


# --- R4


def test_r4_counts_other_crowding_as_null_and_is_weak():
    panel = make_panel(races=200)
    table = gate.prepare(panel)
    r4 = cr.r4_estimates(table, small_draws(panel))
    assert r4["weak"] is True
    assert r4["null_races"] == 20 * len(gate.ELECTIONS)
    assert set(r4["b"]) == {"pre_two", "post_two", "pre_three_plus", "post_three_plus"}


# --- Done when 7: the half


def test_rows_outside_the_half_are_dropped_before_estimation():
    panel = make_panel(races=60)
    inside = frozenset(f"15{i:05d}" for i in range(0, 60, 2))

    def read(name: str, columns: list[str]) -> pl.DataFrame:
        election = int(name.split("_")[1])
        return panel.filter(pl.col("election") == election).select(columns)

    loaded = cr.load(read, inside)
    assert set(loaded["cd_ibge"].unique().to_list()) == set(inside)
    assert loaded.height == len(inside) * 2 * len(gate.ELECTIONS)
    assert {"party_wins_next", "finalist_wins_next"} <= set(loaded.columns)
    assert set(cr.READ) == set(gate.READ_COLUMNS) | {"party_wins_next", "finalist_wins_next"}


# --- Done when 8 and 9: figures and results.json


def test_three_figures_and_the_results_keys(tmp_path):
    panel = make_panel(races=150)
    record = write_record(tmp_path / "record.json", 0.0)
    out = tmp_path / "out"
    summary, results = cr.run(panel, small_draws(panel), out, record)
    pngs = sorted((out / "figures").glob("*.png"))
    assert [p.name for p in pngs] == sorted(cr.FIGURES)
    assert all(0 < p.stat().st_size < 400_000 for p in pngs)
    assert results["figures"]["count"] == 3

    from terrain.explore import write_results

    write_results(out, summary, results)
    loaded = json.loads(
        (out / "results.json").read_text(encoding="utf-8"), parse_constant=reject_nan
    )
    assert loaded["checks"]["h1_reproduced"] is False
    assert loaded["estimates"]["finite"] is True
    assert loaded["design"] == {"h": 0.135, "kernel": "triangular", "seed": 20261122, "draws": 4}
    for key in ("r1", "r2", "r3", "r4", "by_election", "declared"):
        assert key in loaded
    assert set(loaded["declared"]) == {"r1_type_difference", "r2_2016_minus_pre"}
    assert {"b", "ri_p", "holm_p"} == set(loaded["declared"]["r1_type_difference"])
    assert "nothing on the exploration half is a finding" in summary.lower()
    assert "declared after campaign 0014's main run" in summary


def test_a_non_finite_number_is_null_and_stops_k2(tmp_path):
    panel = make_panel(races=60).with_columns(
        pl.lit(None, dtype=pl.Boolean).alias("finalist_eligible")
    )
    _, results = build(panel, tmp_path)
    assert results["estimates"]["finite"] is False
    assert results["r1"]["diff"]["b"] is None
