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
SPEC = importlib.util.spec_from_file_location(
    "timing_gate", REPO / "explore" / "0019_timing_gate.py"
)
tg = importlib.util.module_from_spec(SPEC)
sys.modules["timing_gate"] = tg
SPEC.loader.exec_module(tg)

COMMITMENT_SCHEMA = {
    "cd_ibge": pl.Utf8,
    "ym": pl.Int64,
    "vl_net": pl.Float64,
    "fully_reversed": pl.Boolean,
    "show_date": pl.Date,
}
TOWN_SCHEMA = {"cd_ibge": pl.Utf8, "year": pl.Int64, "eligible": pl.Boolean}

T1, T2, T3, T4 = "4100103", "4100202", "4100301", "4100400"
OUTSIDER = "4199999"  # in neither exploration list
AMAZON = ["1500107", "1500131"]
NON_AMAZON = [T1, T2, T3, T4]


def store_with_both_lists() -> MemoryStore:
    store = MemoryStore()
    for path, codes in ((EXPLORE_LIST, AMAZON), (EXPLORE_LIST_NON_AMAZON, NON_AMAZON)):
        text = "code_ibge\n" + "".join(f"{c}\n" for c in codes)
        store.create(path, text.encode("utf-8"))
    return store


def pay(town, ym, vl, show=None, reversed_=False):
    return {
        "cd_ibge": town,
        "ym": ym,
        "vl_net": vl,
        "fully_reversed": reversed_,
        "show_date": show,
    }


def commitments_frame(rows) -> pl.DataFrame:
    return pl.DataFrame(rows, schema=COMMITMENT_SCHEMA)


def towns_frame(rows) -> pl.DataFrame:
    return pl.DataFrame(rows, schema=TOWN_SCHEMA)


def hand_commitments() -> list[dict]:
    return [
        # T1: both election years, plus non-election payments with d = 0, 1, -3 and no date
        pay(T1, 201603, 100.0, date(2016, 3, 5)),
        pay(T1, 202405, 200.0, date(2024, 5, 1)),
        pay(T1, 202406, 999.0, date(2024, 6, 1), reversed_=True),  # fully reversed: not counted
        pay(T1, 201502, 10.0, date(2015, 2, 20)),  # d = 0
        pay(T1, 201704, 20.0, date(2017, 5, 10)),  # d = 1
        pay(T1, 201709, 30.0, date(2017, 6, 1)),  # d = -3
        pay(T1, 202301, 40.0),  # no show date
        pay(T1, 202508, 50.0),  # no show date, not January-June
        # T2: 2016 only, plus a 2013 payment
        pay(T2, 201607, 60.0, date(2016, 7, 1)),
        pay(T2, 201301, 70.0),
        # T3: 2020 and 2024
        pay(T3, 202007, 90.0),
        pay(T3, 202409, 80.0),
        # T4: nothing that counts (zero value)
        pay(T4, 201503, 0.0, date(2015, 3, 1)),
        # outside both lists: dropped by `restrict`
        pay(OUTSIDER, 201601, 5000.0),
        pay(OUTSIDER, 202401, 5000.0),
    ]


def hand_towns() -> list[dict]:
    rows = []
    for town, e16, e24 in [
        (T1, True, False),
        (T2, False, True),
        (T3, True, True),
        (T4, None, False),
        (OUTSIDER, True, True),
    ]:
        rows += [
            {"cd_ibge": town, "year": 2016, "eligible": e16},
            {"cd_ibge": town, "year": 2020, "eligible": True},
            {"cd_ibge": town, "year": 2024, "eligible": e24},
        ]
    return rows


def reader(commitments: pl.DataFrame, towns: pl.DataFrame):
    frames = {"commitments": commitments, "towns": towns}

    def read(name, columns):
        return frames[name].select(columns)

    return read


def run(commitment_rows, town_rows) -> dict:
    half = exploration_municipalities(store_with_both_lists(), national=True)
    commitments, towns = tg.load(
        reader(commitments_frame(commitment_rows), towns_frame(town_rows)), half
    )
    return tg.build_results(commitments, towns)


def hand_results() -> dict:
    return run(hand_commitments(), hand_towns())


def test_every_key_is_there_and_nested():
    results = hand_results()
    expected = {
        "k1": {"towns_2016", "towns_2020", "towns_2024", "towns_2016_2024"},
        "power": {
            "n_town_windows",
            "baseline_janjun",
            "sd_delta",
            "se_level",
            "mde_level",
            "mde_share",
        },
        "k3": {
            "rows_dated",
            "dated_share",
            "share_within_1m",
            "share_same_month",
            "share_show_earlier",
            "share_show_later",
        },
        "design": {
            "towns",
            "eligible_2016",
            "term_limited_2016",
            "eligible_unknown_2016",
            "eligible_2024",
            "term_limited_2024",
            "eligible_unknown_2024",
        },
        "counts": {"rows", "towns", "years"},
    }
    assert set(results) == set(expected)
    for block, keys in expected.items():
        assert set(results[block]) == keys
    assert all("." not in key for block in results.values() for key in block)
    json.dumps(results)


def test_k1_by_hand():
    k1 = hand_results()["k1"]
    assert k1 == {"towns_2016": 2, "towns_2020": 1, "towns_2024": 2, "towns_2016_2024": 1}


def test_power_by_hand():
    p = hand_results()["power"]
    # 4 exploration towns (T4 has no payment: counts 0) x 2 windows = 8 town-windows.
    # January-June counts: T1 has 1 in 2015, 1 in 2017, 1 in 2023, none in 2025 (August).
    # Window 2016: T1 a = 1, c = 1; the others 0. Window 2024: T1 a = 1, c = 0; the others 0.
    assert p["n_town_windows"] == 8
    assert p["baseline_janjun"] == pytest.approx((1 + 0.5) / 8)
    # deltas 2016: 0, 0, 0, 0 (mean 0); 2024: -1, 0, 0, 0 (mean -0.25): 0.5625 + 3 x 0.0625
    s2 = 0.75 / 6
    assert p["sd_delta"] == pytest.approx(math.sqrt(s2))
    se = math.sqrt(0.75 * s2 / 8)
    assert p["se_level"] == pytest.approx(se)
    assert p["mde_level"] == pytest.approx(2.8 * se)
    assert p["mde_share"] == pytest.approx(2.8 * se / 0.1875)


def test_k3_by_hand():
    k3 = hand_results()["k3"]
    # non-election payments: 10 + 20 + 30 + 40 + 50 + 70 = 220 reais; dated: 10, 20, 30
    assert k3["rows_dated"] == 3
    assert k3["dated_share"] == pytest.approx(60 / 220)
    assert k3["share_within_1m"] == pytest.approx(30 / 60)  # d = 0 and d = 1
    assert k3["share_same_month"] == pytest.approx(10 / 60)
    assert k3["share_show_earlier"] == pytest.approx(30 / 60)  # d = -3
    assert k3["share_show_later"] == 0.0


def test_design_by_hand():
    assert hand_results()["design"] == {
        "towns": 4,
        "eligible_2016": 2,
        "term_limited_2016": 1,
        "eligible_unknown_2016": 1,
        "eligible_2024": 2,
        "term_limited_2024": 2,
        "eligible_unknown_2024": 0,
    }


def test_counts_by_hand():
    c = hand_results()["counts"]
    # the reversed payment and the zero-value payment are not payments
    assert c["rows"] == 11
    assert c["towns"] == 3
    assert c["years"] == {
        "2013": 1,
        "2015": 1,
        "2016": 2,
        "2017": 2,
        "2020": 1,
        "2023": 1,
        "2024": 2,
        "2025": 1,
    }


def test_show_date_may_arrive_as_text():
    rows = hand_commitments()
    text_rows = [
        {**r, "show_date": r["show_date"].isoformat() if r["show_date"] else ""} for r in rows
    ]
    schema = {**COMMITMENT_SCHEMA, "show_date": pl.Utf8}
    df = pl.DataFrame(text_rows, schema=schema)
    half = exploration_municipalities(store_with_both_lists(), national=True)
    commitments, towns = tg.load(reader(df, towns_frame(hand_towns())), half)
    assert tg.build_results(commitments, towns) == hand_results()


def test_mde_share_is_99_when_every_non_election_janjun_count_is_0():
    rows = [
        pay(T1, 201603, 100.0),
        pay(T1, 202405, 200.0),
        pay(T2, 201607, 60.0),
        pay(T1, 201710, 5.0),  # July-December: not read
        pay(T3, 202311, 5.0),
    ]
    p = run(rows, hand_towns())["power"]
    assert p["baseline_janjun"] == 0
    assert p["mde_share"] == 99.0


def test_election_year_payments_do_not_change_power_or_k3():
    base = run(hand_commitments(), hand_towns())
    changed_rows = [
        {**r, "ym": 201612, "vl_net": 12345.0, "show_date": date(2016, 1, 1)}
        if r["ym"] == 201603
        else {**r, "vl_net": 777.0, "ym": 202402}
        if r["ym"] == 202405
        else r
        for r in hand_commitments()
    ]
    changed_rows.append(pay(T4, 202401, 31.0, date(2024, 1, 31)))
    changed = run(changed_rows, hand_towns())
    assert changed["power"] == base["power"]
    assert changed["k3"] == base["k3"]
    assert changed["counts"] != base["counts"]


def test_n_at_most_2_gives_null_spread_and_share_99():
    p = tg.power(
        tg.payments(commitments_frame([pay(T1, 201502, 1.0)])),
        towns_frame([{"cd_ibge": T1, "year": 2016, "eligible": True}]),
    )
    assert p["n_town_windows"] == 2
    assert p["sd_delta"] is None and p["se_level"] is None and p["mde_level"] is None
    assert p["mde_share"] == 99.0


def test_restrict_drops_a_municipality_outside_both_lists():
    half = exploration_municipalities(store_with_both_lists(), national=True)
    df = commitments_frame([pay(T1, 201603, 1.0), pay(OUTSIDER, 201603, 99999.0)])
    assert restrict(df, half)["cd_ibge"].to_list() == [T1]
    commitments, towns = tg.load(reader(df, towns_frame(hand_towns())), half)
    assert commitments["cd_ibge"].to_list() == [T1]
    assert OUTSIDER not in towns["cd_ibge"].to_list()
    assert tg.build_results(commitments, towns)["counts"]["rows"] == 1
    assert tg.build_results(commitments, towns)["design"]["towns"] == 4


def random_commitments(seed: int) -> list[dict]:
    rng = random.Random(seed)
    rows = []
    for _ in range(rng.randint(60, 200)):
        year = rng.choice([2013, 2015, 2016, 2017, 2020, 2023, 2024, 2025])
        month = rng.randint(1, 12)
        show = None
        if rng.random() < 0.7:
            shift = rng.randint(-5, 5)
            idx = year * 12 + month - 1 + shift
            show = date(idx // 12, idx % 12 + 1, 1)
        rows.append(
            pay(
                rng.choice([T1, T2, T3, T4]),
                year * 100 + month,
                float(rng.randint(-5, 500)),
                show,
                reversed_=rng.random() < 0.1,
            )
        )
    return rows


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_random_inputs_match_a_brute_force_count(seed):
    rows = random_commitments(seed)
    results = run(rows, hand_towns())
    ok = [r for r in rows if not r["fully_reversed"] and r["vl_net"] > 0]
    year = lambda r: r["ym"] // 100  # noqa: E731
    month = lambda r: r["ym"] % 100  # noqa: E731

    for y in (2016, 2020, 2024):
        assert results["k1"][f"towns_{y}"] == len({r["cd_ibge"] for r in ok if year(r) == y})
    both = {r["cd_ibge"] for r in ok if year(r) == 2016} & {
        r["cd_ibge"] for r in ok if year(r) == 2024
    }
    assert results["k1"]["towns_2016_2024"] == len(both)

    # power: per town-window counts
    def count(town, y):
        return sum(1 for r in ok if r["cd_ibge"] == town and year(r) == y and month(r) <= 6)

    levels, groups = [], []
    for w in (2016, 2024):
        ds = []
        for t in NON_AMAZON:
            a, c = count(t, w - 1), count(t, w + 1)
            levels.append((a + c) / 2)
            ds.append(c - a)
        groups.append(ds)
    ss = sum(sum((d - sum(g) / len(g)) ** 2 for d in g) for g in groups)
    s2 = ss / (len(levels) - 2)
    baseline = sum(levels) / len(levels)
    p = results["power"]
    assert p["n_town_windows"] == 8
    assert p["baseline_janjun"] == pytest.approx(baseline)
    assert p["sd_delta"] == pytest.approx(math.sqrt(s2))
    se = math.sqrt(0.75 * s2 / 8)
    assert p["se_level"] == pytest.approx(se)
    expected = 99.0 if baseline == 0 else 2.8 * se / baseline
    assert p["mde_share"] == pytest.approx(expected)

    # k3
    non = [r for r in ok if year(r) not in (2016, 2020, 2024)]
    dated = [r for r in non if r["show_date"] is not None]

    def dist(r):
        s = r["show_date"]
        return s.year * 12 + s.month - (year(r) * 12 + month(r))

    total = sum(r["vl_net"] for r in dated)
    k3 = results["k3"]
    assert k3["rows_dated"] == len(dated)
    assert k3["dated_share"] == pytest.approx(total / sum(r["vl_net"] for r in non))
    for key, test in [
        ("share_within_1m", lambda d: abs(d) <= 1),
        ("share_same_month", lambda d: d == 0),
        ("share_show_earlier", lambda d: d < -1),
        ("share_show_later", lambda d: d > 1),
    ]:
        want = sum(r["vl_net"] for r in dated if test(dist(r))) / total
        assert k3[key] == pytest.approx(want)
    assert results["counts"]["rows"] == len(ok)


def test_the_script_fits_no_model_and_restricts_to_the_half():
    source = (REPO / "explore" / "0019_timing_gate.py").read_text(encoding="utf-8")
    for word in ("pyfixest", "feols", "fepois", "statsmodels", "sklearn"):
        assert word not in source
    assert "national=True" in source
    assert "restrict(" in source
