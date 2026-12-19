"""Tests for explore/0047_lameduck_main.py, on synthetic frames built here (idea 0047, s3)."""

import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from terrain.explore import EXPLORE_LIST, EXPLORE_LIST_NON_AMAZON
from terrain.storage import MemoryStore

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "explore" / "0047_lameduck_main.py"
SPEC = importlib.util.spec_from_file_location("lameduck_main", SCRIPT)
main = importlib.util.module_from_spec(SPEC)
sys.modules["lameduck_main"] = main
SPEC.loader.exec_module(main)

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
    "paid_now": pl.Float64,
    "paid_next_any": pl.Boolean,
    "paid_next": pl.Float64,
    "pix_next": pl.Float64,
}


def pairs_frame(rows):
    return pl.DataFrame(rows, schema=PAIRS_SCHEMA, orient="row")


def py_frame(rows):
    return pl.DataFrame(rows, schema=PY_SCHEMA, orient="row")


def synthetic(seed, effect=0.0, n_dep=250, with_out=False):
    """(pairs, pair_years): deputy i of a term: i % 5 == 0 lost, 1 did not run, else won.

    Each has 4 towns and pair-years t0 + 1 to t0 + 4. The payment in year t0 + 5 sits in the
    `paid_next*` columns of the t0 + 4 row and is shifted by `effect` for lost deputies.
    """
    rng = np.random.default_rng(seed)
    towns = AMAZON + REST
    town_year = {(t, y): rng.normal(0.0, 0.05) for t in towns + [OUT] for y in range(2015, 2025)}
    pairs, py = [], []
    for t0 in main.TERMS:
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

                def draw(year, shift=0.0, town=town, pfx=pfx):
                    p = float(np.clip(0.35 + pfx + town_year[(town, year)] + shift, 0.01, 0.99))
                    return bool(rng.random() < p)

                for year in range(t0 + 1, t0 + 5):
                    nxt = year + 1
                    shift = effect if (group == "lost" and nxt == t0 + 5) else 0.0
                    next_any = draw(nxt, shift)
                    py.append(
                        (
                            t0,
                            did,
                            town,
                            year,
                            True,
                            draw(year),
                            float(rng.random() * 100.0),
                            next_any,
                            float(rng.random() * 100.0),
                            float(rng.random() < 0.3),
                        )
                    )
            if group == "won":
                pairs.append((t0 + 4, did, mine[0], True, False, False, None))
            if group == "lost" and i % 10 == 0:
                pairs.append((t0 + 4, did, mine[0], False, False, False, None))
    return pairs_frame(pairs), py_frame(py)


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


def run_main(tmp_path, pairs, py, records=None):
    store, paths = write_inputs(tmp_path, pairs, py)
    return main.run(store, paths, records or tmp_path / "no-records", run_id="t")


def hand_inputs():
    """Three 2014 deputy-terms (won A, lost B, not-ran C), one town each, and the same in 2018."""
    t1, t2, t3 = AMAZON[0], AMAZON[1], AMAZON[2]
    pairs, py = [], []
    for t0 in (2014, 2018):
        for (
            did,
            town,
            ran,
            won,
        ) in ((1, t1, True, True), (2, t2, True, False), (3, t3, False, False)):
            d = t0 * 10 + did
            pairs.append((t0, d, town, True, ran, True, 0.1 if ran else None))
            if won:
                pairs.append((t0 + 4, d, town, True, False, False, None))
            for k in (1, 2, 3, 4):
                py.append(
                    (
                        t0,
                        d,
                        town,
                        t0 + k,
                        True,
                        k % 2 == 0,
                        10.0 * k + did,
                        did == 2 and k == 4,
                        100.0 + did,
                        float(k * did),
                    )
                )
    return pairs_frame(pairs), py_frame(py)


def assert_same(a, b):
    """Equal structure and values; floats to 1e-9 (row order can move the last digit)."""
    if isinstance(a, dict):
        assert a.keys() == b.keys()
        for key in a:
            assert_same(a[key], b[key])
    elif isinstance(a, float):
        assert a == pytest.approx(b, rel=1e-9, abs=1e-12)
    else:
        assert a == b


# --- Module surface and reading


def test_gate_is_reused_not_copied():
    assert main.gate0047.__name__ == "gate0047"
    assert main.classify is main.gate0047.classify
    assert main._feols is main.gate0047._feols
    assert main._normal_p is main.gate0047._normal_p
    assert main.PAIRS_COLUMNS is main.gate0047.PAIRS_COLUMNS
    assert main.GateError is main.gate0047.GateError
    assert main.TERMS == (2014, 2018) and main.SMALLEST == 0.0424 and main.P_LIMIT == 0.05
    assert len(main.PAIR_YEARS_COLUMNS) == 10
    for banned in ("mention", "speech", "rain", "vote"):
        assert not any(banned in c for c in main.PAIR_YEARS_COLUMNS)


def test_restrict_drops_towns_outside_the_lists(tmp_path):
    pairs, py = synthetic(0, n_dep=20, with_out=True)
    assert OUT in py["cd_ibge"].to_list()
    store, paths = write_inputs(tmp_path, pairs, py)
    from terrain.explore import exploration_municipalities

    half = exploration_municipalities(store, national=True)
    for name, reader in (("pairs", main.read_pairs), ("pair_years", main.read_pair_years)):
        local = tmp_path / f"{name}.parquet"
        store.download(paths[name], local)
        frame = reader(local, half)
        assert OUT not in frame["cd_ibge"].to_list()
        assert set(frame["cd_ibge"].to_list()) <= HALF
    assert main.read_pair_years(tmp_path / "pair_years.parquet", half).columns == (
        main.PAIR_YEARS_COLUMNS
    )


# --- Rows


def test_four_payment_years_and_k5_from_the_k4_row():
    pairs, py = hand_inputs()
    terms = main.classify(pairs)
    rows, dropped = main.main_rows(py, terms)
    assert dropped == 0
    assert rows.height == 6 * 4
    sub = rows.filter((pl.col("t0") == 2014) & (pl.col("deputy_id") == 20142))
    assert sorted(sub["k"].to_list()) == [2, 3, 4, 5]
    k4 = py.filter((pl.col("deputy_id") == 20142) & (pl.col("year") == 2018)).row(0, named=True)
    k5 = sub.filter(pl.col("k") == 5).row(0, named=True)
    assert k5["pay_year"] == 2019
    assert k5["paid"] == k4["paid_next"] and bool(k5["y"]) == k4["paid_next_any"]
    k3 = sub.filter(pl.col("k") == 3).row(0, named=True)
    row3 = py.filter((pl.col("deputy_id") == 20142) & (pl.col("year") == 2017)).row(0, named=True)
    assert k3["paid"] == row3["paid_now"] and bool(k3["y"]) == row3["paid_now_any"]
    assert k5["town_year"] == f"{k5['cd_ibge']}|2019"
    assert math.isclose(k5["ln_reais"], math.log1p(k4["paid_next"]))


def test_D_and_N_flags():
    pairs, py = hand_inputs()
    rows, _ = main.main_rows(py, main.classify(pairs))
    d1 = rows.filter(pl.col("D") == 1.0)
    n1 = rows.filter(pl.col("N") == 1.0)
    assert set(d1["group"].to_list()) == {"lost"} and set(d1["k"].to_list()) == {5}
    assert set(n1["group"].to_list()) == {"not_ran"} and set(n1["k"].to_list()) == {5}
    assert d1.height == 2 and n1.height == 2
    assert rows.filter((pl.col("group") == "lost") & (pl.col("k") < 5))["D"].sum() == 0.0
    assert rows.filter(pl.col("group") == "won")["D"].sum() == 0.0


def test_null_flag_dropped_and_counted_and_missing_group_raises():
    pairs, py = hand_inputs()
    nulled = py.with_columns(
        pl.when((pl.col("deputy_id") == 20141) & (pl.col("year") == 2016))
        .then(None)
        .otherwise(pl.col("paid_now_any"))
        .alias("paid_now_any")
    )
    rows, dropped = main.main_rows(nulled, main.classify(pairs))
    assert dropped == 1 and rows.height == 6 * 4 - 1
    stray = py.with_columns(
        pl.when(pl.col("deputy_id") == 20141)
        .then(99)
        .otherwise(pl.col("deputy_id"))
        .alias("deputy_id")
    )
    with pytest.raises(main.GateError):
        main.main_rows(stray, main.classify(pairs))


@pytest.mark.parametrize("seed", SEEDS)
def test_k1_values_change_nothing(tmp_path, seed):
    pairs, py = synthetic(seed, n_dep=60)
    rng = np.random.default_rng(seed + 100)
    k1 = pl.col("year") - pl.col("t0") == 1
    n = py.height
    changed = py.with_columns(
        pl.when(k1)
        .then(pl.Series(rng.random(n) < 0.5))
        .otherwise(pl.col("paid_now_any"))
        .alias("paid_now_any"),
        pl.when(k1)
        .then(pl.Series(rng.random(n) * 9))
        .otherwise(pl.col("paid_now"))
        .alias("paid_now"),
        pl.when(k1)
        .then(pl.Series(rng.random(n) < 0.5))
        .otherwise(pl.col("paid_next_any"))
        .alias("paid_next_any"),
        pl.when(k1)
        .then(pl.Series(rng.random(n) * 9))
        .otherwise(pl.col("paid_next"))
        .alias("paid_next"),
    )
    _, a = run_main(tmp_path, pairs, py)
    _, b = run_main(tmp_path, pairs, changed)
    assert_same(a["reported"]["pix_2018"], b["reported"]["pix_2018"])
    assert_same(a, b)


# --- The fit and power


@pytest.mark.parametrize("seed", SEEDS)
def test_contrast_recovers_effect_and_power(tmp_path, seed):
    pairs, py = synthetic(seed, effect=-0.06, n_dep=400)
    _, res = run_main(tmp_path, pairs, py)
    c, pw = res["contrast"], res["power"]
    assert abs(c["b"] - (-0.06)) < 4 * c["se_deputy"]
    assert pw["se"] == max(c["se_deputy"], c["se_town"])
    assert pw["mde"] == pytest.approx(2.8016 * pw["se"], abs=1e-3)
    assert pw["smallest_effect"] == 0.0424 and res["smallest_effect"] == 0.0424
    assert c["ci_low"] == pytest.approx(c["b"] - 1.959964 * c["se_deputy"])
    assert c["ci_high"] == pytest.approx(c["b"] + 1.959964 * c["se_deputy"])
    assert c["p"] == pytest.approx(main._normal_p(c["b"], c["se_deputy"]))
    assert 0 < c["n_fit"] <= c["n_rows"]
    assert c["n_treated"] > 0 and c["n_lost_terms"] > 0


# --- inside_band and reading


def fake_fit(b, se_deputy, se_town=0.01):
    def fit(rows, dep, term, strict=False):
        return {
            "b": b,
            "se_deputy": se_deputy,
            "p_deputy": main._normal_p(b, se_deputy),
            "se_town": se_town,
            "p_town": main._normal_p(b, se_town),
            "se": max(se_deputy, se_town),
            "n_rows": 10,
            "n_fit": 9,
            "n_treated": 2,
            "n_deputy_terms": 5,
            "n_towns": 4,
        }

    return fit


def hand_rows():
    return pl.DataFrame(
        {
            "group": ["won", "won", "won", "lost"],
            "k": [2, 4, 5, 3],
            "y": [1.0, 0.0, 1.0, 1.0],
            "dterm": ["a", "a", "a", "b"],
        }
    )


@pytest.mark.parametrize(
    ("b", "se", "band", "expected"),
    [
        (-0.05, 0.01, 0, "consistent"),
        (0.05, 0.01, 0, "opposite"),
        (0.001, 0.005, 1, "against"),
        (-0.03, 0.03, 0, "undecided"),
        (-0.02, 0.01, 1, "consistent"),  # both hold: consistent wins, inside_band stays 1
    ],
)
def test_inside_band_and_reading(monkeypatch, b, se, band, expected):
    monkeypatch.setattr(main, "fit_block", fake_fit(b, se))
    c = main.contrast_block(hand_rows())
    assert c["inside_band"] == band
    assert c["base_won"] == pytest.approx(0.5)
    assert c["effect_share"] == pytest.approx(b / 0.5)
    assert main.reading(c["b"], c["p"], c["inside_band"]) == expected


# --- Pix


def test_pix_2018_hand_check():
    pairs, py = hand_inputs()
    terms = main.classify(pairs)
    # drop the 2019 row of the lost 2018 deputy's pair: its 2020 row must go
    py = py.filter(~((pl.col("deputy_id") == 20182) & (pl.col("year") == 2019)))
    rows, dropped = main.pix_rows(py, terms)
    assert dropped == {"dropped_missing": 1, "dropped_null": 0}
    assert set(rows["t0"].to_list()) == {2018}
    won = rows.filter(pl.col("deputy_id") == 20181).sort("pay_year")
    assert won["pay_year"].to_list() == [2020, 2021, 2022, 2023]
    src = py.filter(pl.col("deputy_id") == 20181).sort("year")["pix_next"].to_list()
    assert (won["pix_any"].to_list()) == [float(v > 0) for v in src]
    lost = rows.filter(pl.col("deputy_id") == 20182).sort("pay_year")
    assert lost["pay_year"].to_list() == [2021, 2022, 2023]
    assert lost["D"].to_list() == [0.0, 0.0, 1.0]
    assert won["D"].sum() == 0.0


def test_pix_pay_year_reads_the_previous_year_row():
    pairs, py = hand_inputs()
    py = py.with_columns(
        pl.when((pl.col("deputy_id") == 20181) & (pl.col("year") == 2020))
        .then(0.0)
        .when((pl.col("deputy_id") == 20181) & (pl.col("year") == 2022))
        .then(7.0)
        .otherwise(pl.col("pix_next"))
        .alias("pix_next")
    )
    rows, _ = main.pix_rows(py, main.classify(pairs))
    won = rows.filter(pl.col("deputy_id") == 20181)
    assert won.filter(pl.col("pay_year") == 2021)["pix_any"].item() == 0.0
    assert won.filter(pl.col("pay_year") == 2023)["pix_any"].item() == 1.0


def test_pix_null_dropped_and_counted():
    pairs, py = hand_inputs()
    py = py.with_columns(
        pl.when((pl.col("deputy_id") == 20181) & (pl.col("year") == 2021))
        .then(None)
        .otherwise(pl.col("pix_next"))
        .alias("pix_next")
    )
    rows, dropped = main.pix_rows(py, main.classify(pairs))
    assert dropped == {"dropped_missing": 0, "dropped_null": 1}
    assert 2022 not in rows.filter(pl.col("deputy_id") == 20181)["pay_year"].to_list()


@pytest.mark.parametrize("seed", SEEDS)
def test_reported_blocks_exist(tmp_path, seed):
    pairs, py = synthetic(seed, n_dep=200)
    _, res = run_main(tmp_path, pairs, py)
    rep = res["reported"]
    assert set(rep) == {"not_ran", "reais", "pix_2018", "t0_2014"}
    for name, block in rep.items():
        assert block["n_rows"] > 0, name
        assert block.get("error") is None, name
        assert math.isfinite(block["b"]), name
    assert rep["pix_2018"]["base_won"] is not None
    assert rep["pix_2018"]["dropped_missing"] == 0
    assert rep["t0_2014"]["n_rows"] < res["contrast"]["n_rows"]


# --- The gate's record


def test_gate_record_finder(tmp_path):
    d = tmp_path / "runs"
    d.mkdir()
    (d / "100.md").write_text("# 0047_lameduck_gate, run 100\n", encoding="utf-8")
    (d / "100.json").write_text(json.dumps({"coverage": {"rows": 10}}), encoding="utf-8")
    (d / "200.md").write_text("# 0047_lameduck_gate, run 200\n", encoding="utf-8")
    (d / "200.json").write_text(json.dumps({"coverage": {"rows": 20}}), encoding="utf-8")
    (d / "300.md").write_text("# 0042_mayor_gate, run 300\n", encoding="utf-8")
    (d / "300.json").write_text(json.dumps({"coverage": {"rows": 30}}), encoding="utf-8")
    (d / "400.md").write_text("# 0047_lameduck_gate, run 400\n", encoding="utf-8")
    assert main.find_gate_record(d) == {"coverage": {"rows": 20}}
    assert main.find_gate_record(tmp_path / "missing") is None
    rows = pl.DataFrame({"group": ["won"] * 5, "k": [2, 3, 4, 5, 5]})
    assert main.rows_gap(rows, {"coverage": {"rows": 20}}) == 17
    assert main.rows_gap(rows, None) is None
    assert main.rows_gap(rows, {}) is None


def test_gate_gap_in_results(tmp_path):
    pairs, py = synthetic(0, n_dep=60)
    _, res = run_main(tmp_path, pairs, py)
    assert res["checks"]["gate_rows_gap"] is None
    d = tmp_path / "runs"
    d.mkdir()
    (d / "1.md").write_text("# 0047_lameduck_gate, run 1\n", encoding="utf-8")
    (d / "1.json").write_text(json.dumps({"coverage": {"rows": 0}}), encoding="utf-8")
    _, res = run_main(tmp_path, pairs, py, records=d)
    rows, _ = main.main_rows(py, main.classify(pairs))
    expected = rows.filter(pl.col("group").is_in(["won", "lost"]) & (pl.col("k") <= 4)).height
    assert res["checks"]["gate_rows_gap"] == expected


# --- results.json


TOP_KEYS = {
    "design",
    "counts",
    "checks",
    "contrast",
    "power",
    "smallest_effect",
    "reading",
    "reported",
    "not_run",
    "estimates",
}


def no_dots(value):
    if isinstance(value, dict):
        return all("." not in k and no_dots(v) for k, v in value.items())
    return True


@pytest.mark.parametrize("seed", SEEDS)
def test_results_keys(tmp_path, seed):
    pairs, py = synthetic(seed, effect=-0.05, n_dep=200)
    summary, res = run_main(tmp_path, pairs, py)
    assert set(res) == TOP_KEYS
    assert res["power"]["mde"] > 0 and res["contrast"]["inside_band"] in (0, 1)
    assert res["estimates"]["finite"] is True
    assert res["design"] == {
        "terms": [2014, 2018],
        "years": "t0 + 2 to t0 + 5",
        "treatment": "lost x (year = t0 + 5)",
    }
    assert set(res["counts"]) == {"rows", "dropped_null", "by_group", "by_k"}
    assert set(res["not_run"]) == {"new_t1_bases"}
    assert res["reading"] in {"consistent", "opposite", "against", "undecided"}
    assert no_dots(res)
    json.dumps(res)
    assert summary.startswith("# 0047_lameduck_main, run t")
    for text in (
        "read as lost",
        "pulls b toward zero",
        "1 February",
        "closest read of the choice",
        "Only b is tested",
        "Nothing on the exploration half is a finding",
    ):
        assert text in summary


def test_finite_false_when_declared_se_not_finite(tmp_path, monkeypatch):
    pairs, py = synthetic(0, n_dep=80)
    real = main.fit_block

    def broken(rows, dep, term, strict=False):
        out = real(rows, dep, term, strict=strict)
        if strict:
            out["se_deputy"] = float("nan")
        return out

    monkeypatch.setattr(main, "fit_block", broken)
    _, res = run_main(tmp_path, pairs, py)
    assert res["estimates"]["finite"] is False
    assert res["power"]["mde"] is None and res["contrast"]["inside_band"] == 0


def test_finite_stays_true_when_only_a_reported_fit_fails(tmp_path, monkeypatch):
    pairs, py = synthetic(0, n_dep=80)
    real = main._feols

    def flaky(rows, formula, cluster):
        if formula.startswith("y ~ N "):
            raise RuntimeError("boom")
        return real(rows, formula, cluster)

    monkeypatch.setattr(main, "_feols", flaky)
    _, res = run_main(tmp_path, pairs, py)
    block = res["reported"]["not_ran"]
    assert block["error"] == "RuntimeError" and block["b"] is None and block["n_rows"] > 0
    assert res["estimates"]["finite"] is True
