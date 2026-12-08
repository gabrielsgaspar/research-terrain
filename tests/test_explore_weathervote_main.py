"""Tests for explore/0045_weathervote_main.py, on synthetic frames built here (idea 0045, s3)."""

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
    "weathervote_main", REPO / "explore" / "0045_weathervote_main.py"
)
M = importlib.util.module_from_spec(SPEC)
sys.modules["weathervote_main"] = M
SPEC.loader.exec_module(M)

SEEDS = [1, 2, 3, 4, 5]
AMAZON = [f"15{i:05d}" for i in range(40)]
REST = [f"35{i:05d}" for i in range(40)]
OUT = "9900001"  # not in either list
UF = {t: ("PA" if i % 2 else "MT") for i, t in enumerate(AMAZON)}
UF.update({t: ("BA" if i % 2 else "MG") for i, t in enumerate(REST)})
UF[OUT] = "XX"
FIRST, LAST = 1981, 2024
UNREAD = ["margin", "party_next", "party_runs_next", "finalist_runs_next", "finalist_wins_next"]


# --- Builders


def rain_frame(towns, seed=0, pattern=False, spikes=None):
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
                rows.append((t, year, month, mm))
    return pl.DataFrame(
        rows,
        schema={
            "cd_ibge": pl.Utf8,
            "year": pl.Int32,
            "month": pl.Int32,
            "precip_mm": pl.Float64,
        },
        orient="row",
    )


def panel_frames(seed, towns):
    """One frame per cohort: a winner row and a loser row per town, with the unread columns."""
    rng = np.random.default_rng(seed)
    out = {}
    for c in M.COHORTS:
        rows = []
        for t in towns:
            lag = None if rng.random() < 0.05 else bool(rng.random() < 0.5)
            nxt = None if rng.random() < 0.05 else bool(rng.random() < 0.5)
            elig = None if rng.random() < 0.1 else bool(rng.random() < 0.5)
            for win in (True, False):
                rows.append((c, t, UF[t], win, lag, nxt, elig, 0.1, "13", True, False, True, 1.5))
        out[c] = pl.DataFrame(
            rows,
            schema={
                "election": pl.Int64,
                "cd_ibge": pl.Utf8,
                "uf": pl.Utf8,
                "win": pl.Boolean,
                "party_held_mayor_lag": pl.Boolean,
                "party_wins_next": pl.Boolean,
                "finalist_eligible": pl.Boolean,
                "margin": pl.Float64,
                "party_next": pl.Utf8,
                "party_runs_next": pl.Boolean,
                "finalist_runs_next": pl.Boolean,
                "finalist_wins_next": pl.Boolean,
                "amend_after_total": pl.Float64,
            },
            orient="row",
        )
    return out


def politics_frames(seed, towns):
    rng = np.random.default_rng(seed)
    out = {}
    for e in M.ELECTIONS:
        rows = [
            (
                t,
                e,
                int(rng.integers(1, 6)),
                None if rng.random() < 0.1 else int(rng.integers(0, 2)),
                7,
            )
            for t in towns
        ]
        out[e] = pl.DataFrame(
            rows,
            schema={
                "cd_ibge": pl.Utf8,
                "election": pl.Int64,
                "n_mayor_cands": pl.Int64,
                "enc_mayor": pl.Int64,
                "other": pl.Int64,
            },
            orient="row",
        )
    return out


def write_inputs(tmp_path, rain, panels, politics):
    store = MemoryStore()
    store.create(EXPLORE_LIST, ("code_ibge\n" + "\n".join(AMAZON) + "\n").encode())
    store.create(EXPLORE_LIST_NON_AMAZON, ("code_ibge\n" + "\n".join(REST) + "\n").encode())
    paths = {}
    items = [("rain", rain)]
    items += [(f"panel_{c}", frame) for c, frame in panels.items()]
    items += [(f"politics_{e}", frame) for e, frame in politics.items()]
    for name, frame in items:
        local = tmp_path / f"{name}_src.parquet"
        frame.write_parquet(local)
        remote = f"data/derived/x/h/{name}.parquet"
        store.create(remote, local)
        paths[name] = remote
    return store, paths


def run_main(tmp_path, rain, panels, politics):
    store, paths = write_inputs(tmp_path, rain, panels, politics)
    return M.run(store, paths)


def ordinary(seed):
    towns = AMAZON + REST + [OUT]
    return rain_frame(towns, seed), panel_frames(seed, towns), politics_frames(seed, towns)


# --- 1. Reading and restricting


@pytest.mark.parametrize("seed", SEEDS)
def test_run_drops_towns_outside_the_exploration_lists(tmp_path, seed):
    rain, panels, politics = ordinary(seed)
    _, results = run_main(tmp_path, rain, panels, politics)
    assert results["coverage"]["towns"] <= len(AMAZON + REST)
    assert results["main"]["n"] == results["coverage"]["rows"]
    half = frozenset(AMAZON + REST)
    prepared = M.prepare_panel(panels[2016], half)
    assert OUT not in prepared["cd_ibge"].to_list()
    assert prepared.height == len(AMAZON + REST) * 2
    assert OUT not in M.restrict(rain, half, "cd_ibge")["cd_ibge"].to_list()
    assert OUT not in M.restrict(politics[2012], half, "cd_ibge")["cd_ibge"].to_list()


def test_the_script_reads_only_the_listed_columns():
    assert M.RAIN_COLUMNS == ["cd_ibge", "year", "month", "precip_mm"]
    assert M.PANEL_COLUMNS == [
        "election",
        "cd_ibge",
        "uf",
        "win",
        "party_held_mayor_lag",
        "party_wins_next",
        "finalist_eligible",
    ]
    assert M.POLITICS_COLUMNS == ["cd_ibge", "election", "n_mayor_cands", "enc_mayor"]
    source = (REPO / "explore" / "0045_weathervote_main.py").read_text(encoding="utf-8")
    assert "national=True" in source and "restrict(" in source
    assert "import weathervote_gate" not in source and "0045_weathervote_gate import" not in source
    columns = M.RAIN_COLUMNS + M.PANEL_COLUMNS + M.POLITICS_COLUMNS
    for bad in UNREAD:
        assert bad not in columns
    assert not any(c.startswith("amend_after") for c in columns)
    assert M.DROUGHT_Z == -2.0
    from terrain.builds import rain_exposure

    assert M.P99 is rain_exposure.P99
    assert M.spi_like is rain_exposure.spi_like
    assert M.Z == pytest.approx(2.8016, abs=1e-3)
    assert M.NORTHEAST == ("MA", "PI", "CE", "RN", "PB", "PE", "AL", "SE", "BA")


def test_paths_come_from_the_manifests_and_skip_sealed(tmp_path, monkeypatch):
    def manifest(name, paths, sealed=()):
        files = [{"path": p} for p in paths]
        data = {"files": files, "sealed_files": [{"path": p} for p in sealed]}
        (tmp_path / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")

    manifest("rain_exposure", ["sealed/r/rain_monthly.parquet", "data/d/r/rain_monthly.parquet"])
    manifest(
        "mayor_incumbency_panel",
        [f"data/{k}/p/panel_{c}.parquet" for c in M.COHORTS for k in ("a", "b")],
        sealed=[f"data/a/p/panel_{c}.parquet" for c in M.COHORTS],
    )
    manifest(
        "politics_panel",
        [f"data/{k}/q/politics_panel_{e}.parquet" for e in M.ELECTIONS for k in ("a", "b")],
        sealed=["data/a/q/politics_panel_2008.parquet"],
    )
    monkeypatch.setattr(M, "MANIFESTS", tmp_path)
    paths = M.resolve_paths()
    assert paths["rain"] == "data/d/r/rain_monthly.parquet"
    assert paths["panel_2004"] == "data/b/p/panel_2004.parquet"
    assert paths["politics_2008"] == "data/b/q/politics_panel_2008.parquet"
    assert paths["politics_2012"] == "data/a/q/politics_panel_2012.parquet"
    assert len(paths) == 1 + len(M.COHORTS) + len(M.ELECTIONS)


# --- 2. The window rule and rows F


def test_window_rule_by_hand():
    first, e = 2000, 2020
    precip = np.zeros((10, 25 * 12))
    zmat = np.zeros((10, 25 * 12))
    p99 = np.full(10, 10.0)
    a = M.month_index(2019, 10, first)
    assert M.month_index(2020, 9, first) == a + 11
    precip[0, a] = 11.0  # October of e - 1: in
    precip[1, a + 11] = 11.0  # September of e: in
    precip[2, a - 1] = 11.0  # September of e - 1: out
    precip[3, a + 12] = 11.0  # October of e: out
    precip[4, a + 3] = 10.0  # equal to p99: not above
    zmat[5, a + 3] = -2.0  # exactly the cut: drought
    zmat[6, a + 3] = -1.99  # above the cut: no drought
    precip[7, [a, a + 3, a + 11]] = 11.0  # three months
    precip[8, 0] = np.nan  # a missing month anywhere
    zmat[9, a + 8] = np.nan  # a NaN zmat value in the window
    out = M.window_shocks(precip, zmat, p99, first, e)
    assert out["n_ext"].to_list() == [1, 1, 0, 0, 0, 0, 0, 3, None, None]
    assert out["dr"].to_list() == [False] * 5 + [True, False, False, None, None]
    assert out["anyshock"].to_list() == [1, 1, 0, 0, 0, 1, 0, 1, None, None]
    for bad in (2000, 2026):
        with pytest.raises(ValueError, match="outside"):
            M.window_shocks(precip, zmat, p99, first, bad)


def test_cohort_2016_takes_the_window_october_2019_to_september_2020():
    towns = ["1500001", "1500002", "1500003", "1500004"]
    spikes = {
        (towns[0], 2019, 10): 500.0,
        (towns[1], 2019, 9): 500.0,
        (towns[2], 2020, 9): 500.0,
        (towns[3], 2020, 10): 500.0,
    }
    shocks, no_rain = M.town_shocks(rain_frame(towns, pattern=True, spikes=spikes))
    assert no_rain == 0
    got = {(r["cd_ibge"], r["e"]): r["anyshock"] for r in shocks.iter_rows(named=True)}
    assert [got[(t, 2020)] for t in towns] == [1, 0, 1, 0]
    assert all(got[(t, e)] == 0 for t in towns for e in (2008, 2012, 2016, 2024))


def test_rain_rows_with_a_gap_raise():
    rain = rain_frame(AMAZON[:3], 1)
    gap = rain.filter(
        ~((pl.col("cd_ibge") == AMAZON[1]) & (pl.col("year") == 2005) & (pl.col("month") == 3))
    )
    with pytest.raises(ValueError, match="1 towns"):
        M.rain_matrix(gap)
    with pytest.raises(ValueError):
        M.rain_matrix(rain.clear())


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
            "finalist_eligible": pl.Boolean,
        },
        orient="row",
    )


def test_rows_f_by_hand():
    towns = [f"150000{i}" for i in range(1, 7)]
    t1, t2, t3, t4, t5, t6 = towns
    panel = small_panel(
        [
            (2016, t1, "PA", True, True, True, True),  # kept, shock
            (2016, t1, "PA", False, False, True, True),  # not a winner row
            (2016, t2, "PA", True, True, True, None),  # no shock row
            (2016, t3, "PA", True, True, None, True),  # party_wins_next null
            (2016, t4, "PA", True, None, True, True),  # placebo null
            (2016, t5, "PA", True, False, False, False),  # kept, no shock, y = 0
            (2016, t6, "MT", True, True, True, None),  # kept, shock
            (2016, OUT, "XX", True, True, True, True),  # outside the half
        ]
    )
    winners = M.winner_rows([M.prepare_panel(panel, frozenset(towns))])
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
    f, counters = M.build_f(winners, shocks)
    assert sorted(f["cd_ibge"].to_list()) == [t1, t5, t6]
    assert counters == {"rows_no_shock": 1, "rows_next_null": 1, "rows_placebo_null": 1}
    assert set(f["uf_e"].to_list()) == {"PA_2020", "MT_2020"}
    by_town = {r["cd_ibge"]: r for r in f.iter_rows(named=True)}
    assert by_town[t1]["y"] == 1.0 and by_town[t5]["y"] == 0.0  # the value is kept, as 0/1
    assert by_town[t1]["finalist_eligible"] is True and by_town[t6]["finalist_eligible"] is None
    cov = M.coverage(f)
    assert (cov["rows"], cov["shock_rows"], cov["towns"]) == (3, 2, 3)
    assert cov["by_election"]["2020"] == {"rows": 3, "shock_rows": 2}
    assert cov["by_election"]["2008"] == {"rows": 0, "shock_rows": 0}


def test_two_winner_rows_in_one_panel_raise():
    panel = small_panel(
        [
            (2016, "1500001", "PA", True, True, True, True),
            (2016, "1500001", "PA", True, False, True, True),
            (2016, "1500002", "PA", True, False, True, True),
        ]
    )
    prepared = M.prepare_panel(panel, frozenset(["1500001", "1500002"]))
    with pytest.raises(ValueError, match="1 towns"):
        M.winner_rows([prepared])


# --- 3. A simulated F with a known effect


def simulated(seed, effect=0.10, towns=800, shock_p=0.4):
    rng = np.random.default_rng(seed)
    states = ["PA", "MT", "SP", "MG", "BA", "GO"]
    codes = [f"{i:07d}" for i in range(towns)]
    town_fx = rng.normal(0.0, 0.2, towns)
    state_fx = {(s, e): rng.normal(0.0, 0.1) for s in states for e in M.ELECTIONS}
    rows, shock_rows = [], []
    for i, code in enumerate(codes):
        uf = states[i % len(states)]
        for e in M.ELECTIONS:
            shock = int(rng.random() < shock_p)
            n_ext = int(rng.integers(1, 6)) if shock else 0
            elig = None if rng.random() < 0.1 else bool(rng.random() < 0.5)
            y = town_fx[i] + state_fx[(uf, e)] + effect * shock + rng.normal(0.0, 0.1)
            rows.append((code, uf, e, True, float(y), elig))
            shock_rows.append((code, e, n_ext, 0.0, n_ext > 0, False, shock))
    winners = pl.DataFrame(
        rows,
        schema={
            "cd_ibge": pl.Utf8,
            "uf": pl.Utf8,
            "e": pl.Int64,
            "party_held_mayor_lag": pl.Boolean,
            "y": pl.Float64,
            "finalist_eligible": pl.Boolean,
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
    f, _ = M.build_f(winners, shocks)
    return f


@pytest.mark.parametrize("seed", SEEDS)
def test_main_fit_recovers_a_planted_effect_and_follows_its_formulas(seed):
    f = simulated(seed)
    assert f.height == 4000
    main, power = M.main_blocks(f)
    assert main["error"] is None
    assert abs(main["b"] - 0.10) < 3 * main["se_town"]
    assert main["n"] == 4000 and main["n_fit"] == 4000
    assert main["base"] == pytest.approx(float(f["y"].mean()))
    assert main["ci_low"] == pytest.approx(main["b"] - 1.959964 * main["se_town"])
    assert main["ci_high"] == pytest.approx(main["b"] + 1.959964 * main["se_town"])
    assert main["ci_abs_max"] == pytest.approx(max(abs(main["ci_low"]), abs(main["ci_high"])))
    assert power["mde"] == pytest.approx(M.Z * main["se_town"])
    assert power["margin"] == pytest.approx(power["mde"] / 0.05)
    assert power["mde_state"] == pytest.approx(M.Z * main["se_state"])
    assert main["n_treated"]["anyshock"] == int(f["anyshock"].sum())
    assert main["n_cells"] == 30 and main["n_towns"] == 800 and main["n_clusters_town"] == 800
    assert main["reading"] == "effect"  # b near 0.10 with a tight interval above 0.05


@pytest.mark.parametrize("seed", SEEDS)
def test_a_null_effect_reads_against_with_a_tight_interval(seed):
    main, _ = M.main_blocks(simulated(seed, effect=0.0))
    assert main["ci_abs_max"] < 0.05
    assert main["reading"] == "against"


# --- 4. The reading


def test_reading_precedence():
    assert M.reading(0.04, 0.001) == "against"  # inside the band even with p < 0.05
    assert M.reading(0.04, 0.5) == "against"
    assert M.reading(0.05, 0.01) == "effect"  # the bound itself is not inside
    assert M.reading(0.20, 0.01) == "effect"
    assert M.reading(0.20, 0.05) == "undecided"  # p must be below 0.05
    assert M.reading(0.20, 0.40) == "undecided"
    assert M.reading(None, 0.01) is None and M.reading(0.1, None) is None


# --- 5. The reported terms


@pytest.mark.parametrize("seed", SEEDS)
def test_reported_blocks_split_the_treated_rows(seed):
    f = simulated(seed)
    shocked = int(f["anyshock"].sum())
    block = M.by_election(f)
    assert block["error"] is None and list(block["terms"]) == [f"shock_{e}" for e in M.ELECTIONS]
    assert sum(block["n_treated"].values()) == shocked
    for e in M.ELECTIONS:
        assert block["n_treated"][f"shock_{e}"] == int(f.filter(pl.col("e") == e)["anyshock"].sum())

    region = M.by_region(f)
    assert sum(region["n_treated"].values()) == shocked
    ne = int(f.filter(pl.col("uf") == "BA")["anyshock"].sum())
    assert region["n_treated"]["shock_ne"] == ne
    assert region["diff"]["b"] == pytest.approx(
        region["terms"]["shock_ne"]["b"] - region["terms"]["shock_rest"]["b"]
    )

    elig = M.by_eligible(f)
    known = f.filter(pl.col("finalist_eligible").is_not_null())
    assert elig["rows_left_out"] == f.height - known.height > 0
    assert sum(elig["n_treated"].values()) == int(known["anyshock"].sum())
    assert elig["n"] == known.height
    assert elig["diff"]["b"] == pytest.approx(
        elig["terms"]["shock_elig"]["b"] - elig["terms"]["shock_not"]["b"]
    )

    types = M.split_types(f)
    assert types["n_treated"]["ext"] == int(f["ext"].sum()) and types["n_treated"]["dr"] == 0


@pytest.mark.parametrize("seed", SEEDS)
def test_difference_se_matches_the_contrast_fit(seed):
    """The SE of a difference from the covariance matrix equals that of a reparametrised fit."""
    f = simulated(seed)
    ne = pl.col("uf") == "BA"
    data = f.with_columns(
        (pl.col("anyshock") * ne.cast(pl.Int64)).alias("shock_ne"),
        (pl.col("anyshock") * (~ne).cast(pl.Int64)).alias("shock_rest"),
        pl.col("anyshock").alias("all"),
    )
    block = M.by_region(f)
    # y ~ rest + (ne - rest) : shock_ne's own term in `all + shock_ne` is the difference.
    alt = M.fit(data, "y", ["all", "shock_ne"])
    assert block["diff"]["b"] == pytest.approx(alt["terms"]["shock_ne"]["b"], abs=1e-8)
    assert block["diff"]["se"] == pytest.approx(alt["terms"]["shock_ne"]["se"], rel=1e-6)


@pytest.mark.parametrize("seed", SEEDS)
def test_count_caps_n_ext_at_three(seed):
    f = simulated(seed)
    assert f["n_ext"].max() > 3
    block = M.count(f)
    assert list(block["terms"]) == ["n_ext3"]
    assert block["n_treated"]["n_ext3"] == int((f["n_ext"] > 0).sum())
    capped = M.fit(f.with_columns(pl.col("n_ext").clip(0, 3).alias("n_ext3")), "y", ["n_ext3"])
    assert block["terms"]["n_ext3"]["b"] == pytest.approx(capped["terms"]["n_ext3"]["b"])
    raw = M.fit(f.with_columns(pl.col("n_ext").alias("n_ext3")), "y", ["n_ext3"])
    assert block["terms"]["n_ext3"]["b"] != pytest.approx(raw["terms"]["n_ext3"]["b"])


@pytest.mark.parametrize("seed", SEEDS)
def test_competition_joins_politics_of_election_e_not_c(seed):
    f = simulated(seed, towns=300)
    rng = np.random.default_rng(seed)
    codes = sorted(f["cd_ibge"].unique().to_list())
    left = codes[:10]  # ten towns have no politics rows
    rows = [
        (code, e, float(e % 100 + int(code) % 3), float(rng.integers(0, 2)))
        for code in codes[10:]
        for e in (2004, *M.ELECTIONS)
    ]
    politics = pl.DataFrame(
        rows,
        schema={
            "cd_ibge": pl.Utf8,
            "election": pl.Int64,
            "n_mayor_cands": pl.Float64,
            "enc_mayor": pl.Float64,
        },
        orient="row",
    )
    block = M.competition(f, politics)
    missing = f.filter(pl.col("cd_ibge").is_in(left)).height
    assert block["rows_without_politics"] == missing == 50
    joined = f.filter(~pl.col("cd_ibge").is_in(left))
    want = np.mean(
        [e % 100 + int(c) % 3 for c, e in zip(joined["cd_ibge"], joined["e"], strict=True)]
    )
    assert block["n_mayor_cands"]["mean_y"] == pytest.approx(float(want))
    assert block["n_mayor_cands"]["n"] == joined.height
    assert block["enc_mayor"]["n_treated"]["anyshock"] == int(joined["anyshock"].sum())


def test_a_failed_reported_fit_writes_nulls_and_the_error_type():
    f = simulated(1, towns=60).with_columns(pl.lit(0).alias("anyshock"))
    block = M.by_election(f)
    assert block["error"] is not None
    assert all(v["b"] is None for v in block["terms"].values())
    assert block["n"] == f.height and block["n_treated"]["shock_2008"] == 0


# --- 6. Unread columns never enter a number


@pytest.mark.parametrize("seed", SEEDS)
def test_unread_columns_change_no_value(tmp_path, seed):
    rain, panels, politics = ordinary(seed)
    _, base = run_main(tmp_path, rain, panels, politics)
    changed = {}
    for c, frame in panels.items():
        changed[c] = frame.with_columns(
            pl.col("margin") * -3.0 + 7.0,
            pl.lit("99").alias("party_next"),
            pl.col("party_runs_next").not_(),
            pl.col("finalist_runs_next").not_(),
            pl.col("finalist_wins_next").not_(),
            (pl.col("amend_after_total") + 1e6).alias("amend_after_total"),
        )
    other_politics = {e: frame.with_columns(pl.col("other") * 9) for e, frame in politics.items()}
    sub = tmp_path / "again"
    sub.mkdir()
    _, other = run_main(sub, rain, changed, other_politics)
    assert other == base


# --- 7. results.json


@pytest.mark.parametrize("seed", SEEDS)
def test_results_keys_and_finite(tmp_path, seed):
    rain, panels, politics = ordinary(seed)
    summary, results = run_main(tmp_path, rain, panels, politics)
    assert (
        set(results)
        == set(M.RESULT_KEYS)
        == {
            "main",
            "power",
            "split_types",
            "by_region",
            "by_eligible",
            "by_election",
            "count",
            "competition",
            "coverage",
            "estimates",
        }
    )
    assert results["coverage"]["rows"] > 100 and results["coverage"]["shock_rows"] > 0
    assert results["main"]["error"] is None
    assert results["main"]["reading"] in ("against", "effect", "undecided")
    assert results["power"]["mde"] == pytest.approx(M.Z * results["main"]["se_town"])
    assert results["estimates"]["finite"] is True
    assert math.isfinite(results["main"]["ci_abs_max"])
    for block in ("split_types", "by_region", "by_eligible", "by_election", "count"):
        assert "terms" in results[block] and "n_treated" in results[block]
    assert "rows_without_politics" in results["competition"]
    for needed in (
        "Primary result",
        "percentage points",
        "5 points",
        "Exploration half only",
        "not a finding until the confirmation half".replace("not a finding", "Not a finding"),
        "CHIRPS is coarse",
        "diluted toward zero",
        "not a threat to the shock's randomness",
    ):
        assert needed in summary
    assert summary.index("Primary result") < summary.index("Reported only")
    out = tmp_path / "out"
    write_results(out, summary, results)
    assert json.loads((out / "results.json").read_text(encoding="utf-8")) == results


def test_finite_is_false_when_anyshock_does_not_vary(tmp_path):
    towns = AMAZON + REST
    rain = rain_frame(towns, pattern=True)  # no month above its p99, no drought
    panels, politics = panel_frames(1, towns), politics_frames(1, towns)
    summary, results = run_main(tmp_path, rain, panels, politics)
    assert results["coverage"]["shock_rows"] == 0 and results["coverage"]["rows"] > 100
    assert results["main"]["error"] == "anyshock does not vary on F"
    assert results["main"]["b"] is None and results["power"]["mde"] is None
    assert results["main"]["ci_abs_max"] is None
    assert results["estimates"]["finite"] is False
    assert set(results) == set(M.RESULT_KEYS)
    assert "n/a" in summary
