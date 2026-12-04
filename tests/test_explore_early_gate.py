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
    "early_gate_under_test", REPO / "explore" / "0027_early_gate.py"
)
eg = importlib.util.module_from_spec(SPEC)
sys.modules["early_gate_under_test"] = eg
SPEC.loader.exec_module(eg)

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
SEEDS = range(5)


def store_with_both_lists() -> MemoryStore:
    store = MemoryStore()
    for path, codes in ((EXPLORE_LIST, AMAZON), (EXPLORE_LIST_NON_AMAZON, NON_AMAZON)):
        text = "code_ibge\n" + "".join(f"{c}\n" for c in codes)
        store.create(path, text.encode("utf-8"))
    return store


def pay(town, ym, vl=10.0, show=None, reversed_=False):
    return {
        "cd_ibge": town,
        "ym": ym,
        "vl_net": vl,
        "fully_reversed": reversed_,
        "show_date": show,
    }


def towns_rows(extra=()):
    rows = []
    for town in [*NON_AMAZON, *extra]:
        rows += [{"cd_ibge": town, "year": y, "eligible": True} for y in (2016, 2020, 2024)]
    return rows


def reader(commitment_rows, town_rows):
    frames = {
        "commitments": pl.DataFrame(commitment_rows, schema=COMMITMENT_SCHEMA),
        "towns": pl.DataFrame(town_rows, schema=TOWN_SCHEMA),
    }

    def read(name, columns):
        return frames[name].select(columns)

    return read


def run(commitment_rows, town_rows) -> dict:
    half = exploration_municipalities(store_with_both_lists(), national=True)
    commitments, towns = eg.load_half(reader(commitment_rows, town_rows), half)
    return eg.build_results(commitments, towns)


def hand_commitments() -> list[dict]:
    return [
        # T1: Jan-Apr counts 2015: 2 (Jan, Mar), 2017: 1, 2023: 1, 2025: 0 (June not read)
        pay(T1, 201501, 10.0, date(2015, 1, 5)),
        pay(T1, 201503, 20.0, date(2015, 6, 1)),
        pay(T1, 201702, 30.0, date(2017, 2, 1)),
        pay(T1, 202304, 40.0),
        pay(T1, 202506, 50.0),
        # T2: 2017: 3 payments in Jan-Apr; 2023: 1
        pay(T2, 201701, 5.0),
        pay(T2, 201703, 5.0),
        pay(T2, 201704, 5.0),
        pay(T2, 202301, 5.0),
        # T3: 2015: 1; 2025: 2
        pay(T3, 201502, 5.0),
        pay(T3, 202501, 5.0),
        pay(T3, 202503, 5.0),
        # T4: only a reversed payment
        pay(T4, 201501, 5.0, reversed_=True),
        # election years and an outsider
        pay(T1, 201601, 100.0),
        pay(T2, 202402, 100.0),
        pay(OUTSIDER, 201501, 9999.0),
    ]


@pytest.mark.parametrize("seed", SEEDS)
def test_january_april_power_by_hand_on_four_towns(seed):
    rows = hand_commitments()
    random.Random(seed).shuffle(rows)
    p = run(rows, towns_rows([OUTSIDER]))["power"]
    # window 2016: (a, c) = T1 (2, 1), T2 (0, 3), T3 (1, 0), T4 (0, 0)
    # window 2024: (a, c) = T1 (1, 0), T2 (1, 0), T3 (0, 2), T4 (0, 0)
    d16, d24 = [-1, 3, -1, 0], [-1, -1, 2, 0]
    levels = [1.5, 1.5, 0.5, 0.0, 0.5, 0.5, 1.0, 0.0]
    assert p["n_town_windows"] == 8
    assert p["baseline"] == pytest.approx(sum(levels) / 8)
    ss = sum((d - sum(g) / 4) ** 2 for g in (d16, d24) for d in g)
    s2 = ss / 6
    se = math.sqrt(0.75 * s2 / 8)
    assert p["sd_delta"] == pytest.approx(math.sqrt(s2))
    assert p["se_level"] == pytest.approx(se)
    assert p["mde_level"] == pytest.approx(2.8 * se)
    assert p["mde_share"] == pytest.approx(2.8 * se / (sum(levels) / 8))


@pytest.mark.parametrize("seed", SEEDS)
def test_other_month_sets_use_their_own_months(seed):
    rng = random.Random(seed)
    rows = hand_commitments()
    rng.shuffle(rows)
    results = run(rows, towns_rows())
    # February-March: T1 2015: 1 (Mar), 2017: 1 (Feb); T2 2017: 1 (Mar); T3 2015: 1 (Feb),
    # 2025: 1 (Mar). Levels 2016: 1, 0.5, 0.5, 0; 2024: 0, 0, 0.5, 0.
    carn = results["power_carn"]
    assert carn["baseline"] == pytest.approx(2.5 / 8)
    # January and April: T1 2023 (Apr): 1; T2 2017: Jan, Apr = 2
    other = results["power_jan_apr_other"]
    levels = [
        (1 + 0) / 2,  # T1 2016: a=2015 Jan=1 (Mar not read), c=2017 none
        (0 + 2) / 2,  # T2 2016
        (0 + 0) / 2,  # T3 2016
        0,  # T4 2016
        (0 + 1) / 2,  # T1 2024: a=2023 Apr=1, c=2025 none
        (1 + 0) / 2,  # T2 2024: a=2023 Jan=1
        (0 + 1) / 2,  # T3 2024: c=2025 Jan=1
        0,  # T4 2024
    ]
    assert other["baseline"] == pytest.approx(sum(levels) / 8)


@pytest.mark.parametrize("seed", SEEDS)
def test_election_year_payments_change_no_power_block_nor_k2(seed):
    rng = random.Random(seed)
    base = run(hand_commitments(), towns_rows())
    more = hand_commitments()
    for _ in range(rng.randint(20, 80)):
        year = rng.choice([2016, 2020, 2024])
        month = rng.randint(1, 12)
        more.append(
            pay(
                rng.choice(NON_AMAZON),
                year * 100 + month,
                float(rng.randint(1, 900)),
                date(year, rng.randint(1, 12), 1),
            )
        )
    changed = run(more, towns_rows())
    for key in ("power", "power_carn", "power_jan_apr_other", "k2", "k2_jan_apr"):
        assert changed[key] == base[key]
    assert changed["counts"] != base["counts"]


@pytest.mark.parametrize("seed", SEEDS)
def test_mde_share_is_99_at_zero_baseline(seed):
    rows = [pay(T1, 201601), pay(T2, 202402), pay(T3, 201709 if seed % 2 else 202311)]
    rows.append(pay(T4, 201710))  # July-December: not read
    results = run(rows, towns_rows())
    assert results["power"]["baseline"] == 0
    assert results["power"]["mde_share"] == 99.0
    assert results["power_carn"]["mde_share"] == 99.0


@pytest.mark.parametrize("seed", SEEDS)
def test_every_key_is_there(seed):
    rows = hand_commitments()
    random.Random(seed).shuffle(rows)
    results = run(rows, towns_rows())
    power_keys = {"n_town_windows", "baseline", "sd_delta", "se_level", "mde_level", "mde_share"}
    k_keys = {
        "rows_dated",
        "dated_share",
        "share_within_1m",
        "share_same_month",
        "share_show_earlier",
        "share_show_later",
    }
    assert set(results) == {
        "power",
        "power_carn",
        "power_jan_apr_other",
        "k2",
        "k2_jan_apr",
        "design",
        "counts",
        "carnival",
    }
    for block in ("power", "power_carn", "power_jan_apr_other"):
        assert set(results[block]) == power_keys
    for block in ("k2", "k2_jan_apr"):
        assert set(results[block]) == k_keys
    assert results["carnival"] == {
        "2015": 2,
        "2016": 2,
        "2017": 2,
        "2023": 2,
        "2024": 2,
        "2025": 3,
    }
    assert all("." not in key for block in results.values() for key in block)
    json.dumps(results)
    assert results["power"]["mde_share"] is not None
    assert "share_within_1m" in results["k2"]
    summary = eg.summarize(results)
    assert "Nothing on the exploration half is a finding." in summary


@pytest.mark.parametrize("seed", SEEDS)
def test_k2_jan_apr_uses_january_april_non_election_payments_only(seed):
    rows = [
        pay(T1, 201502, 10.0, date(2015, 2, 1)),  # d = 0
        pay(T1, 201703, 30.0, date(2017, 8, 1)),  # d = 5
        pay(T2, 201709, 100.0, date(2017, 9, 1)),  # not Jan-Apr
        pay(T3, 201601, 500.0, date(2016, 1, 1)),  # election year
    ]
    random.Random(seed).shuffle(rows)
    results = run(rows, towns_rows())
    ja = results["k2_jan_apr"]
    assert ja["rows_dated"] == 2
    assert ja["dated_share"] == pytest.approx(1.0)
    assert ja["share_within_1m"] == pytest.approx(10 / 40)
    assert results["k2"]["rows_dated"] == 3
    assert results["k2"]["share_within_1m"] == pytest.approx(110 / 140)


@pytest.mark.parametrize("seed", SEEDS)
def test_restrict_drops_rows_outside_the_exploration_lists(seed):
    half = exploration_municipalities(store_with_both_lists(), national=True)
    rows = [pay(T1, 201501), pay(OUTSIDER, 201501, 99999.0)]
    random.Random(seed).shuffle(rows)
    df = pl.DataFrame(rows, schema=COMMITMENT_SCHEMA)
    assert restrict(df, half)["cd_ibge"].to_list() == [T1]
    commitments, towns = eg.load_half(reader(rows, towns_rows([OUTSIDER])), half)
    assert commitments["cd_ibge"].to_list() == [T1]
    assert OUTSIDER not in towns["cd_ibge"].to_list()
    results = eg.build_results(commitments, towns)
    assert results["counts"]["rows"] == 1
    assert results["design"]["towns"] == 4


def test_the_script_fits_no_model_and_restricts_to_the_half():
    source = (REPO / "explore" / "0027_early_gate.py").read_text(encoding="utf-8")
    for word in ("pyfixest", "feols", "fepois", "statsmodels", "sklearn"):
        assert word not in source
    assert "national=True" in source
    assert "exploration_municipalities(" in source
    assert "restrict(" in source
