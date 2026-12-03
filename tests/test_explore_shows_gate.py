import importlib.util
import json
import math
import random
import sys
from datetime import date
from pathlib import Path

import polars as pl
import pytest

from terrain.explore import (
    EXPLORE_LIST,
    EXPLORE_LIST_NON_AMAZON,
    exploration_municipalities,
    restrict,
)
from terrain.storage import MemoryStore

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("shows_gate", REPO / "explore" / "0015_shows_gate.py")
sg = importlib.util.module_from_spec(SPEC)
sys.modules["shows_gate"] = sg
SPEC.loader.exec_module(sg)

SCHEMA = {
    "cd_ibge": pl.Utf8,
    "verdict": pl.Utf8,
    "vl_empenho": pl.Float64,
    "dt_empenho": pl.Date,
    "artist_key": pl.Utf8,
    "ym": pl.Int64,
    "fully_reversed": pl.Boolean,
    "covid": pl.Boolean,
    "pre_election": pl.Boolean,
    "eligible": pl.Boolean,
}
# Made-up towns: T1 and T3 have an eligible mayor, T2 and T4 a term-limited one.
T1, T2, T3, T4 = "4100103", "4100202", "4100301", "4100400"
ELIGIBLE = {T1: True, T2: False, T3: True, T4: False}
OUTSIDER = "4199999"  # in neither exploration list
AMAZON = ["1500107", "1500131"]
NON_AMAZON = [T1, T2, T3, T4]


def store_with_both_lists() -> MemoryStore:
    store = MemoryStore()
    for path, codes in ((EXPLORE_LIST, AMAZON), (EXPLORE_LIST_NON_AMAZON, NON_AMAZON)):
        text = "code_ibge\n" + "".join(f"{c}\n" for c in codes)
        store.create(path, text.encode("utf-8"))
    return store


def row(
    town,
    ym,
    artist,
    vl=1000.0,
    verdict="one_show",
    eligible="by_town",
    reversed_=False,
    covid=False,
    dated=True,
):
    pre = ym is not None and ym in {201601, 201602, 201603, 202004}
    return {
        "cd_ibge": town,
        "verdict": verdict,
        "vl_empenho": vl,
        "dt_empenho": date(2020, 1, 1) if dated else None,
        "artist_key": artist,
        "ym": ym,
        "fully_reversed": reversed_,
        "covid": covid,
        "pre_election": pre,
        "eligible": ELIGIBLE.get(town) if eligible == "by_town" else eligible,
    }


def frame(rows) -> pl.DataFrame:
    return pl.DataFrame(rows, schema=SCHEMA)


def hand_rows() -> list[dict]:
    rows = []
    # ZE: 11 usable one-show rows in 5 months (5 within 12 months), plus two rows that the power
    # cells leave out (one COVID, one fully reversed). Pre-election cells: 201601-201603.
    for ym, towns in [
        (201601, [T1, T2]),  # n_E 1, n_T 1: 0.5
        (201602, [T1, T2, T4]),  # n_E 1, n_T 2: 2/3
        (201603, [T1, T3]),  # n_E 2, n_T 0: 0
        (201701, [T2, T3]),  # n_E 1, n_T 1: 0.5
        (201702, [T1, T4]),  # n_E 1, n_T 1: 0.5
    ]:
        rows += [row(t, ym, "ZE") for t in towns]
    rows.append(row(T1, 202004, "ZE", covid=True))
    rows.append(row(T3, 201601, "ZE", reversed_=True))
    # ANA: 5 rows spread over 13 calendar months (201801 to 201901): does not count for k2.
    rows += [
        row(T1, ym, "ANA", vl=500.0, eligible=None)
        for ym in (201801, 201803, 201807, 201811, 201901)
    ]
    # BIA: 5 rows over exactly 12 calendar months (201901 to 201912): counts.
    rows += [
        row(T3, ym, "BIA", vl=200.0, eligible=None)
        for ym in (201901, 201903, 201905, 201909, 201912)
    ]
    # CAI: artist and fee but no date.
    rows.append(row(T1, None, "CAI", vl=250.0, dated=False))
    # Other verdicts, all in 2022.
    rows.append(row(T2, 202201, None, vl=2000.0, verdict="bundle"))
    rows.append(row(T2, 202201, None, vl=3000.0, verdict="multi_show"))
    rows.append(row(T2, 202201, None, vl=400.0, verdict="multi_artist"))
    rows.append(row(T2, 202201, None, vl=600.0, verdict="no_artist"))
    rows.append(row(T2, 202201, None, vl=100.0, verdict="no_show_item"))
    return rows


COVERAGE = pl.DataFrame(
    {"year": [2013, 2014], "reais_unmatched": [1000.0, 500.0]},
    schema={"year": pl.Int64, "reais_unmatched": pl.Float64},
)


# Town-year rows: four exploration towns, two years each, plus one outside both lists.
TOWNS = pl.DataFrame(
    {
        "cd_ibge": [t for t in (T1, T2, T3, T4, OUTSIDER) for _ in range(2)],
        "year": [2016, 2017] * 5,
    },
    schema={"cd_ibge": pl.Utf8, "year": pl.Int64},
)


def reader(commitments: pl.DataFrame, towns: pl.DataFrame = TOWNS):
    frames = {"commitments": commitments, "towns": towns, "coverage": COVERAGE}

    def read(name, columns):
        return frames[name].select(columns)

    return read


def hand_results() -> dict:
    half = exploration_municipalities(store_with_both_lists(), national=True)
    commitments, towns, coverage = sg.load(reader(frame(hand_rows())), half)
    return sg.build_results(commitments, towns, coverage)


def test_every_key_is_there_and_nested():
    results = hand_results()
    expected = {
        "k1": {"share_single", "share_literal", "share_strict", "bundle_share"},
        "k2": {"artists_5_in_12", "keys", "one_show_rows"},
        "k3": {"matched_share"},
        "power": {
            "s_pre",
            "s_out",
            "cells_pre_both",
            "cells_out_both",
            "buyers_per_cell_mean",
            "mde_sigma_1283",
            "mde_sigma_0_3",
            "mde_sigma_0_5",
            "mde_sigma_0_7",
        },
        "counts": {"rows", "one_show", "towns", "town_rows", "years"},
    }
    assert set(results) == set(expected)
    for block, keys in expected.items():
        assert set(results[block]) == keys
    assert all("." not in key for block in results.values() for key in block)
    json.dumps(results)  # serialisable


def test_k1_shares_by_hand():
    k1 = hand_results()["k1"]
    # one_show reais: ZE 13 x 1000, ANA 5 x 500, BIA 5 x 200, CAI 250 = 16750
    # single attempts: 16750 + multi_artist 400 + no_artist 600 + no_show_item 100 = 17850
    # all reais: 16750 + bundle 2000 + multi_show 3000 + 400 + 600 + 100 = 22850
    assert k1["share_single"] == pytest.approx(16750 / 17850)
    # artist, date and fee present: everything one_show except CAI = 16500
    assert k1["share_literal"] == pytest.approx(16500 / 22850)
    assert k1["share_strict"] == pytest.approx(16750 / 22850)
    assert k1["bundle_share"] == pytest.approx(2000 / 22850)


def test_k2_counts_the_dense_artists_only():
    k2 = hand_results()["k2"]
    # ZE (5 in 12 months) and BIA (exactly 12 months, both ends in) count; ANA (13 months) not
    assert k2["artists_5_in_12"] == 2
    assert k2["keys"] == 4  # ZE, ANA, BIA, CAI
    assert k2["one_show_rows"] == 24


@pytest.mark.parametrize(
    ("months", "expected"),
    [
        ([201801, 201803, 201807, 201811, 201901], False),
        ([201901, 201903, 201905, 201909, 201912], True),
        ([201812, 201901, 201902, 201903, 201904], True),  # across a year end
        ([201801, 201801, 201801, 201801, 201801], True),  # same month, several rows
        ([201801, 201802, 201803, 201804], False),  # only 4
        ([], False),
    ],
)
def test_dense_window(months, expected):
    assert sg.has_dense_window([sg._month_index(m) for m in months]) is expected


def test_k3_with_unmatched_reais():
    # M = 22850 (every verdict, exploration half), U = 1000 + 500
    assert hand_results()["k3"]["matched_share"] == pytest.approx(22850 / (22850 + 1500))


def test_power_by_hand():
    p = hand_results()["power"]
    s_pre = 0.5 + 2 / 3 + 0.0
    s_out = 0.5 + 0.5
    assert p["s_pre"] == pytest.approx(s_pre)
    assert p["s_out"] == pytest.approx(s_out)
    assert p["cells_pre_both"] == 2
    assert p["cells_out_both"] == 2
    # 5 cells with 2, 3, 2, 2, 2 buyers; COVID, reversed and null-eligible rows are left out
    assert p["buyers_per_cell_mean"] == pytest.approx(11 / 5)
    for key, sigma in [
        ("mde_sigma_1283", 1.283),
        ("mde_sigma_0_3", 0.3),
        ("mde_sigma_0_5", 0.5),
        ("mde_sigma_0_7", 0.7),
    ]:
        assert p[key] == pytest.approx(3.53 * sigma * math.sqrt(1 / s_pre + 1 / s_out))


def test_counts_by_hand():
    c = hand_results()["counts"]
    assert c["rows"] == 29
    assert c["one_show"] == 24
    assert c["towns"] == 4
    assert c["town_rows"] == 8  # the outsider's two rows are dropped
    # the undated CAI row has no year
    assert c["years"] == {"2016": 8, "2017": 4, "2018": 4, "2019": 6, "2020": 1, "2022": 5}


def test_mde_is_99_without_a_mixed_pre_election_cell():
    rows = [
        row(T1, 201601, "ZE"),
        row(T3, 201601, "ZE"),  # pre-election cell with eligible buyers only
        row(T1, 201701, "ZE"),
        row(T2, 201701, "ZE"),  # outside cell with both kinds
    ]
    p = sg.power(frame(rows))
    assert p["s_pre"] == 0
    assert p["s_out"] == pytest.approx(0.5)
    assert p["cells_pre_both"] == 0
    for key in ("mde_sigma_1283", "mde_sigma_0_3", "mde_sigma_0_5", "mde_sigma_0_7"):
        assert p[key] == 99.0
    # and the other way round
    p = sg.power(frame([r for r in rows if r["ym"] != 201701]))
    assert p["s_out"] == 0
    assert p["mde_sigma_1283"] == 99.0


def test_no_rows_gives_no_share_and_mde_99():
    empty = frame([])
    results = sg.build_results(empty, TOWNS.clear(), COVERAGE)
    assert results["k1"]["share_single"] is None
    assert results["k2"]["artists_5_in_12"] == 0
    assert results["power"]["mde_sigma_1283"] == 99.0
    assert results["power"]["buyers_per_cell_mean"] is None


def test_restrict_drops_a_municipality_outside_both_lists():
    half = exploration_municipalities(store_with_both_lists(), national=True)
    df = frame([row(T1, 201601, "ZE"), row(OUTSIDER, 201601, "ZE", vl=99999.0)])
    kept = restrict(df, half)
    assert kept["cd_ibge"].to_list() == [T1]
    # and `load` restricts before anything is counted
    commitments, towns, coverage = sg.load(reader(df), half)
    assert commitments["cd_ibge"].to_list() == [T1]
    assert OUTSIDER not in towns["cd_ibge"].to_list()
    assert towns.height == 8
    assert sg.build_results(commitments, towns, coverage)["counts"]["rows"] == 1
    assert sg.measurement(commitments)["share_strict"] == 1.0


def random_rows(seed: int) -> list[dict]:
    rng = random.Random(seed)
    towns = [T1, T2, T3, T4]
    rows = []
    for _ in range(rng.randint(40, 120)):
        ym = rng.choice([201601, 201602, 201603, 201606, 201701, 201703, 201712, 201801])
        rows.append(
            row(
                rng.choice(towns),
                ym,
                rng.choice(["ZE", "ANA", "BIA"]),
                vl=float(rng.randint(5000, 50000)),
                verdict=rng.choice(["one_show", "one_show", "bundle", "no_artist"]),
                eligible=rng.choice([True, False, None]),
                reversed_=rng.random() < 0.1,
                covid=rng.random() < 0.1,
            )
        )
    return rows


def brute_power(rows: list[dict]) -> tuple[float, float, int]:
    cells: dict[tuple, dict] = {}
    for r in rows:
        if r["verdict"] != "one_show" or r["eligible"] is None or r["fully_reversed"] or r["covid"]:
            continue
        cell = cells.setdefault((r["artist_key"], r["ym"]), {"E": set(), "T": set(), "pre": False})
        cell["E" if r["eligible"] else "T"].add(r["cd_ibge"])
        cell["pre"] = r["pre_election"]
    s_pre = sum(
        len(c["E"]) * len(c["T"]) / (len(c["E"]) + len(c["T"])) for c in cells.values() if c["pre"]
    )
    s_out = sum(
        len(c["E"]) * len(c["T"]) / (len(c["E"]) + len(c["T"]))
        for c in cells.values()
        if not c["pre"]
    )
    return s_pre, s_out, len(cells)


def brute_dense(rows: list[dict]) -> int:
    months: dict[str, list[int]] = {}
    for r in rows:
        if r["verdict"] == "one_show":
            months.setdefault(r["artist_key"], []).append(sg._month_index(r["ym"]))
    count = 0
    for ms in months.values():
        if any(
            sum(start <= m <= start + 11 for m in ms) >= 5 for start in range(min(ms), max(ms) + 1)
        ):
            count += 1
    return count


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_random_inputs_match_a_brute_force_count(seed):
    rows = random_rows(seed)
    df = frame(rows)
    s_pre, s_out, n_cells = brute_power(rows)
    p = sg.power(df)
    assert p["s_pre"] == pytest.approx(s_pre)
    assert p["s_out"] == pytest.approx(s_out)
    expected = 99.0 if s_pre == 0 or s_out == 0 else 3.53 * 1.283 * math.sqrt(1 / s_pre + 1 / s_out)
    assert p["mde_sigma_1283"] == pytest.approx(expected)
    assert sg.scale(df)["artists_5_in_12"] == brute_dense(rows)
    k1 = sg.measurement(df)
    assert 0 <= k1["share_strict"] <= k1["share_single"] <= 1 or k1["share_single"] is None


def test_the_script_compares_no_fee_and_fits_no_model():
    source = (REPO / "explore" / "0015_shows_gate.py").read_text(encoding="utf-8")
    for word in (
        "pyfixest",
        "feols",
        "fepois",
        "statsmodels",
        "np.log",
        'pl.col("vl_empenho").log',
    ):
        assert word not in source
    assert "national=True" in source
    assert "restrict(" in source
