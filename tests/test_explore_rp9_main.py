"""Tests for explore/0033_rp9_main.py, on synthetic frames built here (idea 0033, s3)."""

import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("rp9_main", REPO / "explore" / "0033_rp9_main.py")
main = importlib.util.module_from_spec(SPEC)
sys.modules["rp9_main"] = main
SPEC.loader.exec_module(main)

SEEDS = [1, 2, 3, 4, 5]
HEAD = "# 0033_rp9_gate, run "
PANEL_SCHEMA = {
    "election": pl.Int64,
    "cd_ibge": pl.Utf8,
    "uf": pl.Utf8,
    "party": pl.Utf8,
    "margin": pl.Float64,
    "win": pl.Boolean,
    "party_wins_next": pl.Float64,
    "ln_pop": pl.Float64,
}
RP9_SCHEMA = {
    "cd_ibge": pl.Utf8,
    "year": pl.Int64,
    "population": pl.Float64,
    **{c: pl.Float64 for c in main.READ_COLUMNS_RP9[3:]},
}


# --- 1. The gate's record


def write_record(directory, run_id, power, head=HEAD):
    (directory / f"{run_id}.md").write_text(f"{head}{run_id}\n\nbody\n", encoding="utf-8")
    (directory / f"{run_id}.json").write_text(json.dumps({"power": power}), encoding="utf-8")


def power_block(**changes):
    power = {
        "primary": "close",
        "close_powered": 1,
        "national_powered": 0,
        "cv_close": 5.5,
        "cv_nat": 1.6,
    }
    power.update(changes)
    return power


def test_record_is_read_from_the_largest_run_id(tmp_path):
    write_record(tmp_path, 100, power_block(primary="national", cv_close=1.0))
    write_record(tmp_path, 300, power_block())
    write_record(tmp_path, 200, power_block(cv_close=9.0))
    write_record(tmp_path, 900, power_block(cv_close=7.0), head="# 0033_other, run ")
    (tmp_path / "950.md").write_text(HEAD + "950\n", encoding="utf-8")  # no json beside it
    record = main.gate_record(tmp_path)
    assert record == {
        "run_id": 300,
        "primary": "close",
        "close_powered": 1,
        "national_powered": 0,
        "cv_close": 5.5,
        "cv_nat": 1.6,
    }


def test_record_raises_without_a_record(tmp_path):
    with pytest.raises(main.GateError, match="no 0033_rp9_gate run record"):
        main.gate_record(tmp_path)
    write_record(tmp_path, 5, power_block(), head="# something else, run ")
    with pytest.raises(main.GateError):
        main.gate_record(tmp_path)


@pytest.mark.parametrize(
    "key", ["primary", "close_powered", "national_powered", "cv_close", "cv_nat"]
)
def test_record_raises_on_a_missing_value(tmp_path, key):
    power = power_block()
    del power[key]
    write_record(tmp_path, 1, power)
    with pytest.raises(main.GateError, match=key):
        main.gate_record(tmp_path)


@pytest.mark.parametrize("key", ["close_powered", "national_powered", "cv_close", "cv_nat"])
@pytest.mark.parametrize("bad", [None, float("nan"), float("inf"), "x"])
def test_record_raises_on_a_value_that_is_not_finite(tmp_path, key, bad):
    write_record(tmp_path, 1, power_block(**{key: bad}))
    with pytest.raises(main.GateError, match=key):
        main.gate_record(tmp_path)


def test_record_raises_when_primary_is_none(tmp_path):
    write_record(tmp_path, 1, power_block(primary="none"))
    with pytest.raises(main.GateError, match="none"):
        main.gate_record(tmp_path)


# --- Synthetic panels


def race(election, town, uf, margin, parties=("a", "b"), y=(0.0, 0.0), ln_pop=7.0):
    base = {"election": election, "cd_ibge": town, "uf": uf, "ln_pop": ln_pop}
    return [
        {**base, "party": parties[0], "margin": margin, "win": margin > 0, "party_wins_next": y[0]},
        {
            **base,
            "party": parties[1],
            "margin": -margin,
            "win": margin < 0,
            "party_wins_next": y[1],
        },
    ]


def close_rows(seed, n=800, null_y=0):
    """2020 close races where winning raises `party_wins_next` by exactly 0.1 x z_pre_z."""
    rng = np.random.default_rng(seed)
    margin = rng.uniform(-0.12, 0.12, size=n)
    margin[margin == 0] = 0.01
    z_pre = rng.exponential(1.0, size=n)
    zz = main.gate.standardise(np.repeat(z_pre, 2))[::2]
    rows = []
    for i in range(n):
        base = 0.5 + 0.05 * zz[i]
        win = 0.1 * zz[i]
        noise = rng.normal(0, 0.1, size=2)  # one per row: a shared one would cancel in the pair
        y = (base + win + noise[0], base + noise[1])
        if margin[i] < 0:
            y = (base + noise[0], base + win + noise[1])  # the winner's row carries the effect
        rows += race(2020, f"{1000 + i}", "U", float(margin[i]), y=y)
    frame = pl.DataFrame(rows, schema=PANEL_SCHEMA)
    z = np.repeat(z_pre, 2)
    frame = frame.with_columns(pl.Series("z_pre", z), pl.Series("z_term", z))
    if null_y:
        frame = frame.with_columns(
            pl.when(pl.int_range(pl.len()) < null_y)
            .then(None)
            .otherwise(pl.col("party_wins_next"))
            .alias("party_wins_next")
        )
    return frame


def national_rows(seed, n=500, effect=0.1):
    """Winner rows of 2008-2020; re-election rises by `effect` x z_nat_z in 2020 only."""
    rng = np.random.default_rng(seed)
    z_nat = rng.exponential(1.0, size=n)
    zz = main.gate.standardise(np.tile(z_nat, 4))[:n]
    town_effect = rng.normal(0, 0.1, size=n)
    rows = []
    for e in main.NATIONAL_ELECTIONS:
        for i in range(n):
            y = 0.5 + town_effect[i] + rng.normal(0, 0.05)
            if e == 2020:
                y += effect * zz[i]
            party = str(rng.integers(0, 3))
            rows.append(
                {
                    "election": e,
                    "cd_ibge": f"{1000 + i}",
                    "uf": f"U{i % 4}",
                    "party": party,
                    "margin": 0.3,
                    "win": True,
                    "party_wins_next": y,
                    "ln_pop": 7.0,
                    "z_nat": float(z_nat[i]),
                }
            )
    return pl.DataFrame(rows, schema={**PANEL_SCHEMA, "z_nat": pl.Float64})


# --- 3. R2 recovery


@pytest.mark.parametrize("seed", SEEDS)
def test_r2_recovers_the_interaction(seed):
    rows = close_rows(seed)
    fit = main.r2_fit(rows, "z_pre", draws=20)
    assert fit["b"] == pytest.approx(0.1, abs=0.03)
    assert fit["se"] > 0
    assert 0 <= fit["p_cluster"] < 0.05
    assert 0 < fit["ri_p"] <= 1
    assert fit["n_rows"] == rows.height and fit["n_towns"] == rows.height // 2
    assert fit["n_null_y"] == 0
    robust = main.r2_fit(rows, "z_pre", with_ri=False, with_pop=False)
    assert "ri_p" not in robust


def test_r2_counts_null_y_rows_and_robust_drops_null_ln_pop():
    rows = close_rows(1, n=300, null_y=6)
    fit = main.r2_fit(rows, "z_pre", draws=5)
    assert fit["n_null_y"] == 6
    assert fit["n_rows"] == rows.height - 6
    rows = rows.with_columns(
        pl.when(pl.int_range(pl.len()) >= rows.height - 10)
        .then(None)
        .otherwise(pl.col("ln_pop") + pl.int_range(pl.len()) * 0.001)
        .alias("ln_pop")
    )
    robust = main.r2_fit(rows, "z_pre", with_ri=False, with_pop=True)
    assert robust["n_rows"] == fit["n_rows"] - 10
    assert math.isfinite(robust["b"])


def test_r2_ri_uses_the_documented_draws():
    assert main.DRAWS == main.ig.DRAWS == 2000
    assert main.SEED == main.ig.SEED == 20261122
    assert main.DRAWS != main.gate.DRAWS and main.SEED != main.gate.SEED


# --- 4. R1 recovery


@pytest.mark.parametrize("seed", SEEDS)
def test_r1_recovers_the_2020_term_and_a_zero_lead(seed):
    rows = national_rows(seed)
    fit = main.r1_fit(rows, "z_nat")
    block = main.r1_block(fit)
    assert block["b"] == pytest.approx(0.1, abs=0.02)
    assert abs(fit["terms"]["2008"]["b"]) < 0.02
    assert abs(fit["terms"]["2016"]["b"]) < 0.02
    assert block["n_rows"] == rows.height and block["n_towns"] == 500
    assert block["p_cluster"] < 0.05


# --- 5. lead_fail


@pytest.mark.parametrize(
    ("b", "p", "primary", "fail_any", "fail"),
    [
        (0.20, 0.01, "national", 1, 1),  # large and significant, national primary
        (0.20, 0.01, "close", 1, 0),  # large and significant, close primary
        (0.20, 0.30, "national", 0, 0),  # large but not significant
        (0.01, 0.01, "national", 0, 0),  # small
        (-0.20, 0.01, "national", 1, 1),  # the sign does not matter
    ],
)
def test_lead_fail_by_hand(b, p, primary, fail_any, fail):
    assert main.lead_fail(b, p, 0.06, primary) == (fail_any, fail)


def test_lead_fail_with_a_missing_number_is_zero():
    assert main.lead_fail(float("nan"), 0.01, 0.06, "national") == (0, 0)


def test_placebo_bound_is_0036_times_cv():
    es = {"2008": {"b": 0.1, "se": 0.02, "p": 0.001}}
    out = main.placebo_block(es, 2.0, "national")
    assert out["bound"] == pytest.approx(0.072)
    assert (out["lead_fail_any"], out["lead_fail"]) == (1, 1)
    assert main.placebo_block(es, 2.0, "close")["lead_fail"] == 0


# --- 6. Holm and the reading


def test_holm_on_and_off():
    on = main.holm_block(0.02, 0.04, 1, 1)
    assert on["applied"] is True
    assert on["r2"] == pytest.approx(0.04)
    assert on["r1"] == pytest.approx(0.04)
    on2 = main.holm_block(0.04, 0.01, 1, 1)
    assert on2["r2"] == pytest.approx(0.04) and on2["r1"] == pytest.approx(0.02)
    for close, national in ((1, 0), (0, 1), (0, 0)):
        off = main.holm_block(0.02, 0.04, close, national)
        assert off == {"applied": False, "r2": 0.02, "r1": 0.04}


def design(b, p, ci_high, effect, powered=1):
    return {"b": b, "p": p, "ci_high": ci_high, "effect": effect, "powered": powered}


def test_effects_worth_knowing():
    out = main.effects(5.0, 1.5)
    assert out["effect_close"] == pytest.approx(0.36)
    assert out["effect_national"] == pytest.approx(0.108)


def test_readings_each_verdict():
    close_yes = design(0.3, 0.01, 0.5, 0.4)
    nat = design(0.05, 0.5, 0.2, 0.1)
    out = main.readings("close", close_yes, nat, 0)
    assert (out["supports"], out["against"], out["verdict"]) == (1, 0, "supports")
    assert out["secondary"] == {"supports": 0, "against": 0}
    against = design(0.01, 0.6, 0.05, 0.4)
    out = main.readings("close", against, nat, 0)
    assert (out["supports"], out["against"], out["verdict"]) == (0, 1, "against")
    undecided = design(0.01, 0.6, 0.9, 0.4)
    out = main.readings("close", undecided, nat, 0)
    assert (out["supports"], out["against"], out["verdict"]) == (0, 0, "undecided")
    assert out["primary"] == "close"
    # supports and against at once: undecided
    both = design(0.3, 0.01, 0.35, 0.4)
    assert main.readings("close", both, nat, 0)["verdict"] == "undecided"
    # a negative b is not support even with a small p
    assert main.readings("close", design(-0.3, 0.01, 0.5, 0.4), nat, 0)["supports"] == 0


def test_reading_of_r1_needs_no_lead_failure():
    close = design(0.0, 0.9, 0.9, 0.4)
    nat = design(0.2, 0.01, 0.3, 0.1)
    assert main.readings("national", close, nat, 0)["supports"] == 1
    out = main.readings("national", close, nat, 1)
    assert (out["supports"], out["verdict"]) == (0, "undecided")


def test_secondary_is_null_when_the_other_design_is_not_powered():
    close = design(0.3, 0.01, 0.5, 0.4)
    nat = design(0.2, 0.01, 0.3, 0.1, powered=0)
    assert main.readings("close", close, nat, 0)["secondary"] is None
    nat_on = design(0.2, 0.01, 0.3, 0.1, powered=1)
    assert main.readings("close", close, nat_on, 0)["secondary"] == {
        "supports": 1,
        "against": 0,
    }
    nat_primary = main.readings("national", design(0, 1, 1, 1, powered=0), nat_on, 0)
    assert nat_primary["secondary"] is None


def test_share_of_swing():
    est = {"b": 0.108, "ci_low": 0.0, "ci_high": 0.216}
    out = main.share_of_swing(est, 2.0)
    assert out["b"] == pytest.approx(0.108 / (0.216 * 2.0))
    assert out["ci_high"] == pytest.approx(0.5)
    assert math.isnan(main.share_of_swing(est, float("nan"))["b"])


# --- 7. Keys, restrict and the CV check


def synth(seed, n_towns=300):
    rng = np.random.default_rng(seed)
    towns = [f"{1100000 + i}" for i in range(n_towns)]
    panel_rows, rp9_rows = [], []
    for e in main.NATIONAL_ELECTIONS:
        for i, town in enumerate(towns):
            parties = tuple(str(p) for p in rng.integers(0, 3, size=2))
            margin = float(rng.uniform(-0.3, 0.3))
            y = tuple(float(v) for v in rng.integers(0, 2, size=2))
            panel_rows += race(e, town, f"U{i % 4}", margin, parties, y, float(rng.normal(8, 1)))
    for town in towns:
        for year in range(2020, 2025):
            row = {"cd_ibge": town, "year": year, "population": float(rng.integers(500, 20000))}
            for column in main.READ_COLUMNS_RP9[3:]:
                row[column] = float(rng.exponential(1000.0)) if rng.random() < 0.6 else 0.0
            rp9_rows.append(row)
    panel = pl.DataFrame(panel_rows, schema=PANEL_SCHEMA)
    return panel, pl.DataFrame(rp9_rows, schema=RP9_SCHEMA), frozenset(towns)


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


def record_for(panel, rp9, **changes):
    towns, _ = main.gate.exposures(rp9)
    spread = main.gate.cvs(main.gate.race_rows(panel, towns))
    record = {
        "run_id": 7,
        "primary": "close",
        "close_powered": 1,
        "national_powered": 1,
        "cv_close": spread["cv_close"],
        "cv_nat": spread["cv_nat"],
    }
    record.update(changes)
    return record


TOP_KEYS = {
    "gate",
    "r2",
    "r1",
    "r2_robust",
    "r2b",
    "r2c",
    "event_study",
    "holm",
    "placebo",
    "reported_exposures",
    "share_of_swing",
    "reading",
    "estimates",
}


@pytest.mark.parametrize("seed", SEEDS)
@pytest.mark.parametrize("primary", ["close", "national"])
def test_results_have_every_key(seed, primary):
    panel, rp9, half = synth(seed)
    panel, rp9 = main.load_inputs(*make_readers(panel, rp9), half)
    record = record_for(panel, rp9, primary=primary)
    results = main.build_results(panel, rp9, record, draws=5)
    assert set(results) == TOP_KEYS
    assert set(results["gate"]) == {
        "run_id",
        "primary",
        "cv_close",
        "cv_nat",
        "close_powered",
        "national_powered",
        "effect_close",
        "effect_national",
    }
    base = {"b", "se", "ci_low", "ci_high", "p_cluster", "n_rows", "n_towns", "n_null_y"}
    assert set(results["r2"]) == base | {"ri_p"}
    assert set(results["r1"]) == base
    assert set(results["r2_robust"]) == {"b", "se", "p_cluster"}
    for key in ("r2b", "r2c"):
        assert set(results[key]) == {"b", "se", "p_cluster", "ri_p"}
    assert set(results["event_study"]) == {"2008", "2016", "2020"}
    for term in results["event_study"].values():
        assert set(term) == {"b", "se", "p"}
    assert set(results["holm"]) == {"applied", "r2", "r1"}
    assert results["holm"]["applied"] is True
    assert set(results["placebo"]) == {
        "lead_b",
        "lead_se",
        "lead_p",
        "bound",
        "lead_fail_any",
        "lead_fail",
    }
    assert set(results["reported_exposures"]) == {"all_paid", "agreed"}
    for term in results["reported_exposures"].values():
        assert set(term) == {"b", "se", "p_cluster"}
    assert set(results["share_of_swing"]) == {"b", "ci_low", "ci_high"}
    assert set(results["reading"]) == {"primary", "supports", "against", "verdict", "secondary"}
    assert results["reading"]["primary"] == primary
    assert results["estimates"]["finite"] is True
    if primary == "close":
        assert results["placebo"]["lead_fail"] == 0
    assert all("." not in key for key in results)
    json.dumps(results)  # serialisable, no NaN left


def test_dotted_paths_the_kill_rules_read_exist():
    panel, rp9, half = synth(1)
    panel, rp9 = main.load_inputs(*make_readers(panel, rp9), half)
    results = main.build_results(panel, rp9, record_for(panel, rp9), draws=3)
    assert results["placebo"]["lead_fail"] in (0, 1)
    assert isinstance(results["estimates"]["finite"], bool)


def test_restrict_drops_rows_outside_the_exploration_half_and_columns_are_listed():
    panel, rp9, half = synth(2, n_towns=40)
    keep = frozenset(sorted(half)[:30])
    log = []
    got_panel, got_rp9 = main.load_inputs(*make_readers(panel, rp9, log), keep)
    assert set(got_panel["cd_ibge"]) <= keep and got_panel.height < panel.height
    assert set(got_rp9["cd_ibge"]) <= keep and got_rp9.height < rp9.height
    assert got_panel.columns == main.READ_COLUMNS_MAYOR
    assert "party_wins_next" in got_panel.columns and "ln_pop" in got_panel.columns
    for columns in log:
        assert not any(c.endswith("_next") and c != "party_wins_next" for c in columns)


@pytest.mark.parametrize("key", ["cv_close", "cv_nat"])
def test_a_cv_that_differs_from_the_record_raises(key):
    panel, rp9, half = synth(3)
    panel, rp9 = main.load_inputs(*make_readers(panel, rp9), half)
    record = record_for(panel, rp9)
    record[key] = record[key] + 0.5
    with pytest.raises(main.GateError, match=key):
        main.build_results(panel, rp9, record, draws=3)


def test_a_cv_inside_the_tolerance_passes():
    panel, rp9, half = synth(3)
    panel, rp9 = main.load_inputs(*make_readers(panel, rp9), half)
    record = record_for(panel, rp9)
    record["cv_close"] += 1e-12
    main.build_results(panel, rp9, record, draws=3)


def test_changing_an_outcome_does_not_change_the_cvs():
    panel, rp9, half = synth(4)
    panel, rp9 = main.load_inputs(*make_readers(panel, rp9), half)
    record = record_for(panel, rp9)
    flipped = panel.with_columns((1.0 - pl.col("party_wins_next")).alias("party_wins_next"))
    main.build_results(flipped, rp9, record, draws=3)  # the same record still holds


# --- Summary and figure


def test_summary_states_what_the_issue_requires(tmp_path):
    panel, rp9, half = synth(1)
    panel, rp9 = main.load_inputs(*make_readers(panel, rp9), half)
    results = main.build_results(panel, rp9, record_for(panel, rp9), draws=3)
    text = main.summarize(results)
    for phrase in (
        "Z_pre is not random (RP9 went to allies and to small towns)",
        "not that RP9 caused it",
        "alignment with the president's coalition",
        "exploratory",
        "about 78% of RP9 paid",
        "Nothing here is a finding",
        "R2b is not a moderator test",
        "Share of the swing",
        "verdict",
    ):
        assert phrase in text
    path = main.write_figure(results, tmp_path / "figures" / "event_study.png")
    assert path.exists()
