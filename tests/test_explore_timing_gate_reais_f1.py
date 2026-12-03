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


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, REPO / "explore" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


parent = _load("timing_gate_for_f1_test", "0019_timing_gate.py")
f1 = _load("timing_gate_reais_f1", "0019_timing_gate_reais_f1.py")

COMMITMENT_SCHEMA = {
    "cd_ibge": pl.Utf8,
    "ym": pl.Int64,
    "vl_net": pl.Float64,
    "fully_reversed": pl.Boolean,
    "show_date": pl.Date,
}
TOWN_SCHEMA = {"cd_ibge": pl.Utf8, "year": pl.Int64, "eligible": pl.Boolean}

T1, T2, T3, T4 = "4100103", "4100202", "4100301", "4100400"
OUTSIDER = "4199999"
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


def hand_commitments() -> list[dict]:
    return [
        pay(T1, 201603, 100.0, date(2016, 3, 5)),
        pay(T1, 202405, 200.0, date(2024, 5, 1)),
        pay(T1, 202406, 999.0, date(2024, 6, 1), reversed_=True),
        pay(T1, 201502, 10.0, date(2015, 2, 20)),
        pay(T1, 201704, 20.0, date(2017, 5, 10)),
        pay(T1, 201709, 30.0, date(2017, 6, 1)),
        pay(T1, 202301, 40.0),
        pay(T1, 202508, 50.0),  # not January-June
        pay(T2, 201607, 60.0, date(2016, 7, 1)),
        pay(T2, 201301, 70.0),
        pay(T3, 202007, 90.0),
        pay(T3, 202409, 80.0),
        pay(T4, 201503, 0.0, date(2015, 3, 1)),
        pay(T2, 202502, 900.0, reversed_=True),  # fully reversed: ignored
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


def reader(commitment_rows, town_rows):
    frames = {
        "commitments": pl.DataFrame(commitment_rows, schema=COMMITMENT_SCHEMA),
        "towns": pl.DataFrame(town_rows, schema=TOWN_SCHEMA),
    }

    def read(name, columns):
        return frames[name].select(columns)

    return read


def run(commitment_rows, town_rows, module=f1) -> dict:
    half = exploration_municipalities(store_with_both_lists(), national=True)
    commitments, towns = module.load(reader(commitment_rows, town_rows), half)
    return module.build_results(commitments, towns)


def hand_results() -> dict:
    return run(hand_commitments(), hand_towns())


def test_every_key_of_the_parent_draft_is_there_plus_the_reais_baseline():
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
            "baseline_reais_janjun",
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
    json.dumps(results)
    text = f1.summarize(results)
    assert "ln(1 + reais)" in text
    assert "a little optimistic" in text
    assert "Nothing on the exploration half is a finding." in text


def test_power_by_hand():
    p = hand_results()["power"]
    # January-June reais: T1 has 10 (2015), 20 (2017), 40 (2023), none in 2025 (August).
    # T2's only 2025 payment is fully reversed; T4's 2015 payment is 0. Others: nothing.
    # Window 2016: T1 a = ln 11, c = ln 21. Window 2024: T1 a = ln 41, c = ln 1 = 0.
    assert p["n_town_windows"] == 8
    l11, l21, l41 = math.log(11), math.log(21), math.log(41)
    assert p["baseline_janjun"] == pytest.approx(((l11 + l21) / 2 + l41 / 2) / 8)
    assert p["baseline_reais_janjun"] == pytest.approx(((10 + 20) / 2 + (40 + 0) / 2) / 8)
    # window 2016 deltas: l21 - l11, 0, 0, 0; window 2024: -l41, 0, 0, 0
    ss = 0.0
    for first in (l21 - l11, -l41):
        ds = [first, 0.0, 0.0, 0.0]
        m = sum(ds) / 4
        ss += sum((d - m) ** 2 for d in ds)
    s2 = ss / 6
    assert p["sd_delta"] == pytest.approx(math.sqrt(s2))
    se = math.sqrt(0.75 * s2 / 8)
    assert p["se_level"] == pytest.approx(se)
    assert p["mde_level"] == pytest.approx(2.8 * se)
    assert p["mde_share"] == pytest.approx(math.exp(2.8 * se) - 1)


def test_mde_share_is_99_when_every_non_election_janjun_reais_is_0():
    rows = [
        pay(T1, 201603, 100.0),
        pay(T1, 202405, 200.0),
        pay(T2, 201607, 60.0),
        pay(T1, 201710, 5.0),  # July-December: not read
        pay(T3, 202311, 5.0),
    ]
    p = run(rows, hand_towns())["power"]
    assert p["baseline_janjun"] == 0
    assert p["baseline_reais_janjun"] == 0
    assert p["mde_share"] == 99.0


def test_n_at_most_2_gives_null_spread_and_share_99():
    pay_frame = parent.payments(pl.DataFrame([pay(T1, 201502, 1.0)], schema=COMMITMENT_SCHEMA))
    towns = pl.DataFrame([{"cd_ibge": T1, "year": 2016, "eligible": True}], schema=TOWN_SCHEMA)
    p = f1.power_reais(pay_frame, towns)
    assert p["n_town_windows"] == 2
    assert p["sd_delta"] is None and p["se_level"] is None and p["mde_level"] is None
    assert p["mde_share"] == 99.0


def test_election_year_payments_do_not_change_power_or_k3():
    base = hand_results()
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


def test_restrict_drops_a_municipality_outside_both_lists():
    half = exploration_municipalities(store_with_both_lists(), national=True)
    rows = [pay(T1, 201603, 1.0), pay(OUTSIDER, 201603, 99999.0)]
    df = pl.DataFrame(rows, schema=COMMITMENT_SCHEMA)
    assert restrict(df, half)["cd_ibge"].to_list() == [T1]
    commitments, towns = f1.load(reader(rows, hand_towns()), half)
    assert commitments["cd_ibge"].to_list() == [T1]
    assert OUTSIDER not in towns["cd_ibge"].to_list()
    results = f1.build_results(commitments, towns)
    assert results["counts"]["rows"] == 1
    assert results["design"]["towns"] == 4
    assert results["power"]["n_town_windows"] == 8


def random_commitments(seed: int) -> list[dict]:
    rng = random.Random(seed)
    rows = []
    for _ in range(rng.randint(60, 200)):
        year = rng.choice([2013, 2015, 2016, 2017, 2020, 2023, 2024, 2025])
        month = rng.randint(1, 12)
        show = None
        if rng.random() < 0.7:
            idx = year * 12 + month - 1 + rng.randint(-5, 5)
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
def test_non_power_blocks_equal_the_parent(seed):
    rows = random_commitments(seed)
    mine = run(rows, hand_towns(), f1)
    theirs = run(rows, hand_towns(), parent)
    for block in ("k1", "k3", "design", "counts"):
        assert mine[block] == theirs[block]
    assert mine["power"]["n_town_windows"] == theirs["power"]["n_town_windows"]


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_random_power_matches_a_brute_force(seed):
    rows = random_commitments(seed)
    p = run(rows, hand_towns())["power"]
    ok = [r for r in rows if not r["fully_reversed"] and r["vl_net"] > 0]

    def reais(town, y):
        return sum(
            r["vl_net"]
            for r in ok
            if r["cd_ibge"] == town and r["ym"] // 100 == y and r["ym"] % 100 <= 6
        )

    logs, groups, any_positive = [], [], False
    for w in (2016, 2024):
        ds = []
        for t in NON_AMAZON:
            ra, rc = reais(t, w - 1), reais(t, w + 1)
            any_positive = any_positive or ra > 0 or rc > 0
            a, c = math.log(1 + ra), math.log(1 + rc)
            logs.append((a + c) / 2)
            ds.append(c - a)
        groups.append(ds)
    ss = sum(sum((d - sum(g) / len(g)) ** 2 for d in g) for g in groups)
    s2 = ss / (len(logs) - 2)
    se = math.sqrt(0.75 * s2 / len(logs))
    assert p["baseline_janjun"] == pytest.approx(sum(logs) / len(logs))
    assert p["sd_delta"] == pytest.approx(math.sqrt(s2))
    assert p["se_level"] == pytest.approx(se)
    expected = math.exp(2.8 * se) - 1 if any_positive else 99.0
    assert p["mde_share"] == pytest.approx(expected)


def test_the_script_fits_no_model_and_restricts_to_the_half():
    source = (REPO / "explore" / "0019_timing_gate_reais_f1.py").read_text(encoding="utf-8")
    for word in ("pyfixest", "feols", "fepois", "statsmodels", "sklearn"):
        assert word not in source
    assert "exploration_municipalities(store, national=True)" in source
    assert "restrict(" in source
