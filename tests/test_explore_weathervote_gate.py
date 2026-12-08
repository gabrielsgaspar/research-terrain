"""Tests for explore/0045_weathervote_gate.py, on synthetic frames built here (idea 0045, s1)."""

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
SPEC = importlib.util.spec_from_file_location(
    "weathervote_gate", REPO / "explore" / "0045_weathervote_gate.py"
)
gate = importlib.util.module_from_spec(SPEC)
sys.modules["weathervote_gate"] = gate
SPEC.loader.exec_module(gate)

SEEDS = [1, 2, 3, 4, 5]
AMAZON = [f"15{i:05d}" for i in range(40)]
REST = [f"35{i:05d}" for i in range(40)]
OUT = "9900001"  # not in either list
UF = {t: ("PA" if i % 2 else "MT") for i, t in enumerate(AMAZON)}
UF.update({t: ("SP" if i % 2 else "MG") for i, t in enumerate(REST)})
UF[OUT] = "XX"
FIRST, LAST = 1981, 2024


# --- Builders


def rain_frame(towns, seed=0, nan_towns=(), pattern=False, spikes=None):
    """Monthly rain 1981-2024 for each town. `spikes` {(town, year, month): mm}."""
    rng = np.random.default_rng(seed)
    rows = []
    for t in towns:
        for year in range(FIRST, LAST + 1):
            for month in range(1, 13):
                if pattern:
                    mm = 100.0 + 2.0 * ((year * 12 + month) % 5)
                else:
                    mm = float(rng.gamma(2.0, 50.0))
                mm = (spikes or {}).get((t, year, month), mm)
                rows.append((t, year, month, mm, 1.0))
    frame = pl.DataFrame(
        rows,
        schema={
            "cd_ibge": pl.Utf8,
            "year": pl.Int32,
            "month": pl.Int32,
            "precip_mm": pl.Float64,
            "data_share": pl.Float64,
        },
        orient="row",
    )
    if nan_towns:
        frame = frame.with_columns(
            pl.when((pl.col("cd_ibge").is_in(list(nan_towns))) & (pl.col("year") == 2000))
            .then(None)
            .otherwise(pl.col("precip_mm"))
            .alias("precip_mm")
        )
    return frame


def panel_frames(seed, towns):
    """One frame per cohort: a winner row and a loser row per town, with the extra columns."""
    rng = np.random.default_rng(seed)
    out = {}
    for c in gate.COHORTS:
        rows = []
        for t in towns:
            lag = None if rng.random() < 0.05 else bool(rng.random() < 0.5)
            nxt = None if rng.random() < 0.05 else bool(rng.random() < 0.5)
            for win in (True, False):
                rows.append((c, t, UF[t], win, lag, nxt, 0.1, "13", 40, 1.5))
        out[c] = pl.DataFrame(
            rows,
            schema={
                "election": pl.Int64,
                "cd_ibge": pl.Utf8,
                "uf": pl.Utf8,
                "win": pl.Boolean,
                "party_held_mayor_lag": pl.Boolean,
                "party_wins_next": pl.Boolean,
                "margin": pl.Float64,
                "party_next": pl.Utf8,
                "finalist_age": pl.Int64,
                "amend_after_total": pl.Float64,
            },
            orient="row",
        )
    return out


def write_inputs(tmp_path, rain, panels):
    store = MemoryStore()
    store.create(EXPLORE_LIST, ("code_ibge\n" + "\n".join(AMAZON) + "\n").encode())
    store.create(EXPLORE_LIST_NON_AMAZON, ("code_ibge\n" + "\n".join(REST) + "\n").encode())
    paths = {}
    items = [("rain", rain)] + [(f"panel_{c}", frame) for c, frame in panels.items()]
    for name, frame in items:
        local = tmp_path / f"{name}_src.parquet"
        frame.write_parquet(local)
        remote = f"data/derived/x/h/{name}.parquet"
        store.create(remote, local)
        paths[name] = remote
    return store, paths


def run_gate(tmp_path, rain, panels):
    store, paths = write_inputs(tmp_path, rain, panels)
    return gate.run(store, paths)


def ordinary(seed):
    towns = AMAZON + REST + [OUT]
    rain = rain_frame(towns, seed, nan_towns=(REST[0], OUT))
    return rain, panel_frames(seed, towns)


# --- 1. Reading and restricting


@pytest.mark.parametrize("seed", SEEDS)
def test_run_drops_towns_outside_the_exploration_lists(tmp_path, seed):
    rain, panels = ordinary(seed)
    _, results = run_gate(tmp_path, rain, panels)
    cov = results["coverage"]
    assert cov["winner_rows"] == len(AMAZON + REST) * 5  # the OUT town's rows are gone
    assert cov["towns_no_rain"] == 1  # REST[0]; OUT has a missing month too but is dropped
    assert cov["towns"] <= len(AMAZON + REST)
    half = frozenset(AMAZON + REST)
    prepared = gate.prepare_panel(panels[2016], half)
    assert OUT not in prepared["cd_ibge"].to_list()
    assert "party_wins_next" not in prepared.columns
    assert "next_known" in prepared.columns


def test_the_script_reads_only_the_listed_columns():
    assert gate.RAIN_COLUMNS == ["cd_ibge", "year", "month", "precip_mm"]
    assert gate.PANEL_COLUMNS == [
        "election",
        "cd_ibge",
        "uf",
        "win",
        "party_held_mayor_lag",
        "party_wins_next",
    ]
    source = (REPO / "explore" / "0045_weathervote_gate.py").read_text(encoding="utf-8")
    assert "national=True" in source and "restrict(" in source
    assert gate.DROUGHT_Z == -2.0
    from terrain.builds import rain_exposure

    assert gate.P99 is rain_exposure.P99
    assert gate.spi_like is rain_exposure.spi_like


# --- 2. The window rule


def test_window_rule_by_hand():
    first, e = 2000, 2020
    months = 25 * 12
    precip = np.zeros((10, months))
    zmat = np.zeros((10, months))
    p99 = np.full(10, 10.0)
    a = gate.month_index(2019, 10, first)
    assert gate.month_index(2020, 9, first) == a + 11
    precip[0, a] = 11.0  # October of e - 1: in
    precip[1, a + 11] = 11.0  # September of e: in
    precip[2, a - 1] = 11.0  # September of e - 1: out
    precip[3, a + 12] = 11.0  # October of e: out
    precip[4, a + 3] = 10.0  # equal to p99: not above
    zmat[5, a + 3] = -2.0  # exactly the cut: drought
    zmat[6, a + 3] = -1.99  # above the cut: no drought
    precip[7, [a, a + 3, a + 11]] = 11.0  # three months
    precip[8, 0] = np.nan  # a missing month anywhere: no `has`
    zmat[9, a + 8] = np.nan  # a NaN zmat value in the window
    out = gate.window_shocks(precip, zmat, p99, first, e)
    assert out["n_ext"].to_list() == [1, 1, 0, 0, 0, 0, 0, 3, None, None]
    assert out["ext"].to_list() == [True, True, False, False, False, False, False, True, None, None]
    assert out["dr"].to_list() == [False] * 5 + [True, False, False, None, None]
    assert out["anyshock"].to_list() == [1, 1, 0, 0, 0, 1, 0, 1, None, None]
    assert out["spi_min"][5] == -2.0 and out["spi_min"][6] == -1.99
    assert out["spi_min"][8] is None and out["spi_min"][9] is None
    for bad in (2000, 2026):
        with pytest.raises(ValueError, match="outside"):
            gate.window_shocks(precip, zmat, p99, first, bad)


# --- 3. p99 and the months


@pytest.mark.parametrize("seed", SEEDS)
def test_p99_is_the_percentile_of_the_normal_months(seed):
    rng = np.random.default_rng(seed)
    precip = rng.gamma(2.0, 50.0, size=(3, (LAST - FIRST + 1) * 12))
    precip[2, 5] = np.nan
    p99 = gate.p99_of(precip, FIRST)
    for i in range(2):
        want = np.percentile(precip[i, : 30 * 12], 99, method="linear")  # 1981-2010
        assert p99[i] == want
    assert math.isnan(p99[2])


@pytest.mark.parametrize("seed", SEEDS)
def test_rain_rows_with_a_gap_raise(seed):
    rain = rain_frame(AMAZON[:3], seed)
    codes, precip, first = gate.rain_matrix(rain.sort("month", descending=True))
    assert codes == AMAZON[:3] and first == FIRST and precip.shape == (3, 528)
    gap = rain.filter(
        ~((pl.col("cd_ibge") == AMAZON[1]) & (pl.col("year") == 2005) & (pl.col("month") == 3))
    )
    with pytest.raises(ValueError, match="1 towns"):
        gate.rain_matrix(gap)
    with pytest.raises(ValueError):
        gate.rain_matrix(rain.clear())


# --- 4. Rows F by hand


def small_panel(rows):
    return pl.DataFrame(
        rows,
        schema={
            "election": pl.Int64,
            "cd_ibge": pl.Utf8,
            "uf": pl.Utf8,
            "win": pl.Boolean,
            "party_held_mayor_lag": pl.Boolean,
            "party_wins_next": pl.Boolean,
        },
        orient="row",
    )


def test_cohort_2016_takes_the_window_october_2019_to_september_2020():
    towns = ["1500001", "1500002", "1500003", "1500004"]
    spikes = {
        (towns[0], 2019, 10): 500.0,  # first month of the 2020 window
        (towns[1], 2019, 9): 500.0,  # the month before it
        (towns[2], 2020, 9): 500.0,  # last month of the window
        (towns[3], 2020, 10): 500.0,  # the month after it
    }
    rain = rain_frame(towns, pattern=True, spikes=spikes)
    shocks, no_rain = gate.town_shocks(rain)
    assert no_rain == 0
    got = {
        (r["cd_ibge"], r["e"]): (r["n_ext"], r["ext"], r["dr"], r["anyshock"])
        for r in shocks.iter_rows(named=True)
    }
    assert got[(towns[0], 2020)] == (1, True, False, 1)
    assert got[(towns[1], 2020)] == (0, False, False, 0)
    assert got[(towns[2], 2020)] == (1, True, False, 1)
    assert got[(towns[3], 2020)] == (0, False, False, 0)
    assert all(got[(t, e)][3] == 0 for t in towns for e in (2008, 2012, 2016, 2024))
    winners = gate.winner_rows(
        [
            gate.prepare_panel(
                small_panel([(2016, towns[0], "PA", True, True, True)]), frozenset(towns)
            )
        ]
    )
    assert winners["e"].to_list() == [2020]


def test_rows_f_by_hand_and_counters():
    towns = [f"150000{i}" for i in range(1, 7)]
    t1, t2, t3, t4, t5, t6 = towns
    panel = small_panel(
        [
            (2016, t1, "PA", True, True, True),  # kept, shock
            (2016, t1, "PA", False, False, True),  # not a winner row
            (2016, t2, "PA", True, True, True),  # no shock row
            (2016, t3, "PA", True, True, None),  # party_wins_next null
            (2016, t4, "PA", True, None, True),  # placebo null
            (2016, t5, "PA", True, False, True),  # kept, no shock
            (2016, t6, "MT", True, True, True),  # kept, shock
            (2016, OUT, "XX", True, True, True),  # outside the half
        ]
    )
    half = frozenset(towns)
    winners = gate.winner_rows([gate.prepare_panel(panel, half)])
    assert winners.height == 6

    def srow(town, any_, n_ext=0, ext=False, dr=False):
        return (town, 2020, n_ext, 0.0, ext, dr, any_)

    shocks = pl.DataFrame(
        [
            srow(t1, 1, 2, True),
            srow(t2, None, None, None, None),
            srow(t3, 0),
            srow(t4, 0),
            srow(t5, 0),
            srow(t6, 1, 0, False, True),
        ],
        schema={
            "cd_ibge": pl.Utf8,
            "e": pl.Int64,
            "n_ext": pl.Int64,
            "spi_min": pl.Float64,
            "ext": pl.Boolean,
            "dr": pl.Boolean,
            "anyshock": pl.Int64,
        },
        orient="row",
    )
    f, counters = gate.build_f(winners, shocks)
    assert sorted(f["cd_ibge"].to_list()) == [t1, t5, t6]
    assert counters == {"rows_no_shock": 1, "rows_next_null": 1, "rows_placebo_null": 1}
    assert set(f["uf_e"].to_list()) == {"PA_2020", "MT_2020"}
    assert sorted(f["plac"].to_list()) == [0.0, 1.0, 1.0]
    cov = gate.coverage(winners, f, counters, 0)
    assert (cov["rows"], cov["shock_rows"], cov["winner_rows"]) == (3, 2, 6)
    assert (cov["rows_no_shock"], cov["rows_next_null"], cov["rows_placebo_null"]) == (1, 1, 1)
    assert (cov["ext_rows"], cov["dr_rows"], cov["towns"]) == (1, 1, 3)
    assert cov["cells"] == 2 and cov["cells_no_variation"] == 1 and cov["min_cell_rows"] == 1
    assert cov["single_row_towns"] == 3
    assert cov["n_ext_counts"] == {"0": 2, "1": 0, "2": 1, "3": 0}
    assert cov["by_election"]["2020"] == {"rows": 3, "shock_rows": 2, "ext_rows": 1, "dr_rows": 1}
    assert cov["by_election"]["2008"]["rows"] == 0


def test_two_winner_rows_in_one_panel_raise():
    panel = small_panel(
        [
            (2016, "1500001", "PA", True, True, True),
            (2016, "1500001", "PA", True, False, True),
            (2016, "1500002", "PA", True, False, True),
        ]
    )
    prepared = gate.prepare_panel(panel, frozenset(["1500001", "1500002"]))
    with pytest.raises(ValueError, match="1 towns"):
        gate.winner_rows([prepared])


# --- 5. A simulated F with a known placebo effect


def simulated(seed, effect, towns=1200):
    rng = np.random.default_rng(seed)
    states = ["PA", "MT", "SP", "MG", "BA", "GO"]
    codes = [f"{i:07d}" for i in range(towns)]
    town_fx = rng.normal(0.0, 0.2, towns)
    rows, shock_rows, plac = [], [], []
    for i, code in enumerate(codes):
        uf = states[i % len(states)]
        for k, e in enumerate(gate.ELECTIONS):
            shock = int(rng.random() < 0.4)
            rows.append((code, uf, e, True, True))
            shock_rows.append((code, e, shock, 0.0, bool(shock), False, shock))
            plac.append(town_fx[i] + 0.05 * k + effect * shock + rng.normal(0.0, 0.1))
    winners = pl.DataFrame(
        rows,
        schema={
            "cd_ibge": pl.Utf8,
            "uf": pl.Utf8,
            "e": pl.Int64,
            "party_held_mayor_lag": pl.Boolean,
            "next_known": pl.Boolean,
        },
        orient="row",
    )
    shocks = pl.DataFrame(
        shock_rows,
        schema={
            "cd_ibge": pl.Utf8,
            "e": pl.Int64,
            "n_ext": pl.Int64,
            "spi_min": pl.Float64,
            "ext": pl.Boolean,
            "dr": pl.Boolean,
            "anyshock": pl.Int64,
        },
        orient="row",
    )
    return winners, shocks, np.array(plac)


@pytest.mark.parametrize("seed", SEEDS)
def test_placebo_fit_flags_a_planted_effect_and_not_its_absence(seed):
    for effect, fail in ((0.2, 1), (0.0, 0)):
        winners, shocks, plac = simulated(seed, effect)
        f, counters = gate.build_f(winners, shocks)
        assert f.height == winners.height == 6000
        assert f["anyshock"].sum() == shocks["anyshock"].sum()
        cov = gate.coverage(winners, f, counters, 0)
        assert cov["rows"] == 6000 and cov["shock_rows"] == int(shocks["anyshock"].sum())
        f = f.with_columns(pl.Series("plac", plac))  # a continuous placebo for the fit
        placebo, power, validity = gate.placebo_blocks(f)
        assert placebo["error"] is None
        assert validity["fail"] == fail
        if fail:
            assert placebo["b"] == pytest.approx(effect, abs=0.02)
        assert power["mde"] == pytest.approx(gate.Z * placebo["se_town"])
        assert power["se"] == placebo["se_town"]
        assert power["margin"] == pytest.approx(power["mde"] / 0.05)
        assert power["mde_state"] == pytest.approx(gate.Z * placebo["se_state"])
        assert placebo["n_fit"] == 6000
        assert placebo["base"] == pytest.approx(float(np.mean(plac)))


def test_no_variation_or_no_rows_makes_no_fit():
    winners, shocks, plac = simulated(1, 0.0, towns=30)
    f, _ = gate.build_f(winners, shocks.with_columns(pl.lit(0).alias("anyshock")))
    placebo, power, validity = gate.placebo_blocks(f)
    assert placebo["error"] == "anyshock does not vary on F"
    assert placebo["b"] is None and power["mde"] is None and validity["fail"] is None
    placebo, power, validity = gate.placebo_blocks(f.clear())
    assert placebo["error"] == "F is empty" and power["mde"] is None


# --- 6. party_wins_next and the other columns never enter a number


@pytest.mark.parametrize("seed", SEEDS)
def test_nothing_reads_a_value_of_party_wins_next_or_unlisted_columns(tmp_path, seed):
    rain, panels = ordinary(seed)
    _, base = run_gate(tmp_path, rain, panels)
    changed = {}
    for c, frame in panels.items():
        changed[c] = frame.with_columns(
            pl.col("party_wins_next").not_(),  # null stays null
            pl.col("margin") * -3.0 + 7.0,
            pl.lit("99").alias("party_next"),
            (pl.col("finalist_age") * 2).alias("finalist_age"),
            (pl.col("amend_after_total") + 1e6).alias("amend_after_total"),
        )
    sub = tmp_path / "again"
    sub.mkdir()
    _, other = run_gate(sub, rain, changed)
    assert other == base


# --- 7. results.json


@pytest.mark.parametrize("seed", SEEDS)
def test_results_keys_and_finite(tmp_path, seed):
    rain, panels = ordinary(seed)
    summary, results = run_gate(tmp_path, rain, panels)
    assert set(results) == {"thresholds", "coverage", "placebo", "power", "validity", "estimates"}
    assert results["thresholds"]["rows_min"] == 12000
    for key in ("rows", "shock_rows"):
        assert isinstance(results["coverage"][key], int)
    assert results["coverage"]["rows"] > 100
    assert results["coverage"]["shock_rows"] > 0
    for key in ("b", "se_town", "p", "n_fit", "base", "se_state", "error"):
        assert key in results["placebo"]
    for key in ("mde", "se", "margin", "mde_state"):
        assert key in results["power"]
    assert results["validity"]["fail"] in (0, 1)
    assert results["power"]["mde"] == pytest.approx(gate.Z * results["placebo"]["se_town"])
    assert results["estimates"]["finite"] is True
    for needed in (
        "cohort's own election, before the shock",
        "read only for whether it is null",
        "Nothing here is a finding",
    ):
        assert needed in summary
    out = tmp_path / "out"
    write_results(out, summary, results)
    assert json.loads((out / "results.json").read_text(encoding="utf-8")) == results


def test_finite_is_false_when_f_is_empty(tmp_path):
    rain, panels = ordinary(1)
    empty = {
        c: frame.with_columns(pl.lit(None, dtype=pl.Boolean).alias("party_wins_next"))
        for c, frame in panels.items()
    }
    summary, results = run_gate(tmp_path, rain, empty)
    assert results["coverage"]["rows"] == 0 and results["coverage"]["shock_rows"] == 0
    assert results["placebo"]["error"] == "F is empty"
    assert results["estimates"]["finite"] is False
    assert results["validity"]["fail"] is None
    assert "n/a" in summary
