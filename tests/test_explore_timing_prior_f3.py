import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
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
    "timing_prior_f3", REPO / "explore" / "0019_timing_prior_f3.py"
)
tm = importlib.util.module_from_spec(SPEC)
sys.modules["timing_prior_f3"] = tm
SPEC.loader.exec_module(tm)

COMMITMENT_SCHEMA = {
    "cd_ibge": pl.Utf8,
    "ym": pl.Int64,
    "vl_net": pl.Float64,
    "fully_reversed": pl.Boolean,
    "verdict": pl.Utf8,
}
TOWN_SCHEMA = {"cd_ibge": pl.Utf8, "year": pl.Int64, "eligible": pl.Boolean}
OUTSIDER = "4199999"

ALL_YEARS = list(range(2014, 2026))
MAIN_YEARS = {2014, 2015, 2016, 2022, 2023, 2024}
# Each simulated year belongs to one window: 2017 and 2025 and 2021 follow their election year.
WINDOW_OF = {2014: 2016, 2015: 2016, 2016: 2016, 2018: 2020, 2019: 2020, 2020: 2020}
WINDOW_OF |= {2022: 2024, 2023: 2024, 2024: 2024}


def store_with_lists(amazon: list[str], rest: list[str]) -> MemoryStore:
    store = MemoryStore()
    for path, codes in ((EXPLORE_LIST, amazon), (EXPLORE_LIST_NON_AMAZON, rest)):
        text = "code_ibge\n" + "".join(f"{c}\n" for c in codes)
        store.create(path, text.encode("utf-8"))
    return store


def simulate(seed: int, n_towns: int = 70) -> tuple[pl.DataFrame, pl.DataFrame, list[str]]:
    """Poisson counts from town and month effects, a trend and election-year effects."""
    rng = np.random.default_rng(seed)
    codes = [f"41{i:05d}" for i in range(n_towns)]
    town_eff = rng.normal(0.0, 0.4, n_towns)
    month_eff = 0.2 * np.sin(np.arange(12))
    effects = {2016: (0.8, -0.8), 2024: (0.8, -0.8), 2020: (0.8, -0.8)}
    bunch_months = {2016: (5, 6), 2024: (5, 6), 2020: (6, 7)}
    disp_months = {2016: (7, 9), 2024: (7, 9), 2020: (8, 10)}
    rows = {"cd_ibge": [], "ym": []}
    towns = []
    for i, code in enumerate(codes):
        elig = bool(rng.integers(0, 2))
        for year in ALL_YEARS:
            towns.append({"cd_ibge": code, "year": year, "eligible": elig})
            e = WINDOW_OF.get(year)
            for month in range(1, 13):
                log_mu = 0.3 + town_eff[i] + month_eff[month - 1]
                if e is not None:
                    log_mu += 0.05 * (year - e)
                if year == e:
                    lo, hi = bunch_months[e]
                    if lo <= month <= hi:
                        log_mu += effects[e][0]
                    lo, hi = disp_months[e]
                    if lo <= month <= hi:
                        log_mu += effects[e][1]
                n = int(rng.poisson(math.exp(log_mu)))
                rows["cd_ibge"] += [code] * n
                rows["ym"] += [year * 100 + month] * n
    n_rows = len(rows["ym"])
    commitments = pl.DataFrame(
        {
            "cd_ibge": rows["cd_ibge"],
            "ym": rows["ym"],
            "vl_net": rng.uniform(100.0, 5000.0, n_rows),
            "fully_reversed": [False] * n_rows,
            "verdict": rng.choice(["one_show", "other"], n_rows).tolist(),
        },
        schema=COMMITMENT_SCHEMA,
    )
    return commitments, pl.DataFrame(towns, schema=TOWN_SCHEMA), codes


def cell(c, ym, vl=100.0, rev=False, verdict="other"):
    return {"cd_ibge": c, "ym": ym, "vl_net": vl, "fully_reversed": rev, "verdict": verdict}


def key_paths(results: dict) -> list[str]:
    paths = []
    for m, terms in tm.MODELS.items():
        for t in terms:
            for field in ("b", "se", "p", "path", "n_obs"):
                paths.append(f"estimates.count.{m}.{t}.{field}")
            for field in ("b", "se", "p"):
                paths.append(f"estimates.reais.{m}.{t}.{field}")
                paths.append(f"checks.one_show.count.{m}.{t}.{field}")
                paths.append(f"checks.y2020.count.{m}.{t}.{field}")
                paths.append(f"checks.y2020.reais.{m}.{t}.{field}")
    for m in ("total", "four"):
        for t in tm.MODELS[m]:
            paths += [f"levels.{m}.{t}.b", f"levels.{m}.{t}.se"]
    for m in tm.CONTRAST_MODELS:
        for t in tm.MODELS[m]:
            for field in ("b", "se", "p"):
                paths += [f"contrast.count.{m}.{t}.{field}", f"contrast.reais.{m}.{t}.{field}"]
    paths += [
        "estimates.finite",
        "power.se_pre",
        "power.mde_share",
        "contrast.town_windows_eligible",
        "contrast.town_windows_term_limited",
    ]
    paths += [
        f"sample.{k}"
        for k in (
            "towns",
            "town_months",
            "payments",
            "payments_one_show",
            "dropped_reversed",
            "zero_town_windows",
        )
    ]
    return paths


def get(results: dict, path: str):
    node = results
    for part in path.split("."):
        assert isinstance(node, dict) and part in node, path
        node = node[part]
    return node


def test_window_years_are_the_two_preceding_years_and_e():
    assert tm.window_years(2016) == [2014, 2015, 2016]
    assert tm.window_years(2024) == [2022, 2023, 2024]
    assert tm.window_years(2020) == [2018, 2019, 2020]


@pytest.mark.parametrize("seed", [0, 1, 2, 3, 4])
def test_simulation_recovers_signs_and_writes_every_key(seed, tmp_path):
    commitments, towns, codes = simulate(seed)
    results = tm.build_results(commitments, towns)
    for path in key_paths(results):
        get(results, path)
    assert get(results, "estimates.count.four.bunch.b") > 0
    assert get(results, "estimates.count.four.disp.b") < 0
    se_pre = get(results, "estimates.count.cutoff.pre.se")
    assert get(results, "power.mde_share") == pytest.approx(math.exp(2.8 * se_pre) - 1)
    assert get(results, "estimates.finite") is True
    assert get(results, "contrast.town_windows_eligible") > 0
    assert get(results, "contrast.town_windows_term_limited") > 0
    summary = tm.summarize(results)
    assert "not a finding" in summary and "COVID" in summary
    assert "precede the election year" in summary
    assert "2014, 2018 and 2022" in summary and "art. 75" in summary
    tm.write_results(tmp_path, summary, results)
    loaded = json.loads((tmp_path / "results.json").read_text(encoding="utf-8"))
    assert loaded["sample"]["towns"] == len(codes)
    for path in key_paths(loaded):
        get(loaded, path)


def test_main_fits_use_only_preceding_years_and_ignore_later_payments():
    town_a, town_b = "4100001", "4100002"
    towns = pl.DataFrame(
        [{"cd_ibge": c, "year": y, "eligible": True} for c in (town_a, town_b) for y in ALL_YEARS],
        schema=TOWN_SCHEMA,
    )
    base = [
        cell(town_a, 201605, 50.0),
        cell(town_a, 201605, 70.0),
        cell(town_a, 201606, 999.0, rev=True),  # fully reversed: not counted
        cell(town_a, 202006, 10.0),  # 2020 payment
    ]
    later = [cell(town_a, 201705, 40.0), cell(town_a, 202505, 40.0)]  # 2017, 2025: never used
    commitments = pl.DataFrame(base, schema=COMMITMENT_SCHEMA)
    with_later = pl.DataFrame(base + later, schema=COMMITMENT_SCHEMA)
    pay = tm.payments(commitments)
    main = tm.panel(pay, towns, tm.MAIN)
    assert set(main["cal_year"].to_list()) == MAIN_YEARS
    quiet = main.filter(pl.col("cd_ibge") == town_b)
    assert quiet.height == 12 * 6
    assert quiet["count"].sum() == 0 and quiet["reais"].sum() == 0.0
    a = main.filter((pl.col("cd_ibge") == town_a) & (pl.col("cal_year") == 2016))
    assert a.filter(pl.col("month") == 5)["count"].to_list() == [2]
    assert a.filter(pl.col("month") == 5)["reais"].to_list() == [120.0]
    assert a.filter(pl.col("month") == 6)["count"].to_list() == [0]
    months = lambda col, frame: frame.filter(pl.col(col) == 1)["month"].sort().to_list()  # noqa: E731
    assert months("early", a) == [1, 2, 3, 4]
    assert months("bunch", a) == [5, 6]
    assert months("disp", a) == [7, 8, 9]
    assert months("after", a) == [10, 11, 12]
    assert months("pre", a) == [1, 2, 3, 4, 5, 6]
    assert months("year", a) == list(range(1, 13))
    other = main.filter(pl.col("cal_year") != pl.col("E"))
    for col in tm.ALL_PERIODS:
        assert other[col].sum() == 0
    assert main["count"].sum() == 2  # the 2020 payment is not in a main window
    # 2017 and 2025 payments change neither the panel nor the sample counts
    main_later = tm.panel(tm.payments(with_later), towns, tm.MAIN)
    assert main_later["count"].sum() == main["count"].sum()
    assert set(main_later["cal_year"].to_list()) == MAIN_YEARS
    results = tm.build_results(commitments, towns)
    results_later = tm.build_results(with_later, towns)
    assert results["sample"] == results_later["sample"]
    assert results["sample"]["payments"] == 2
    assert results["sample"]["dropped_reversed"] == 1
    assert results["sample"]["zero_town_windows"] == 3  # town_b twice, town_a in 2024
    assert results["sample"]["town_months"] == 2 * 12 * 6


def test_2020_check_uses_years_2018_2020_and_2020_months():
    town_a = "4100001"
    towns = pl.DataFrame(
        [{"cd_ibge": town_a, "year": y, "eligible": True} for y in ALL_YEARS],
        schema=TOWN_SCHEMA,
    )
    commitments = pl.DataFrame(
        [
            cell(town_a, 202006, 10.0),
            cell(town_a, 201807, 10.0),
            cell(town_a, 202106, 10.0),  # 2021: not in the window
            cell(town_a, 201606, 10.0),  # 2016: main window only
        ],
        schema=COMMITMENT_SCHEMA,
    )
    pay = tm.payments(commitments)
    y20 = tm.panel(pay, towns, [2020])
    assert set(y20["cal_year"].to_list()) == {2018, 2019, 2020}
    assert y20["count"].sum() == 2
    months = lambda col, frame: frame.filter(pl.col(col) == 1)["month"].sort().to_list()  # noqa: E731
    b = y20.filter(pl.col("cal_year") == 2020)
    assert months("early", b) == [1, 2, 3, 4, 5]
    assert months("bunch", b) == [6, 7]
    assert months("disp", b) == [8, 9, 10]
    assert months("after", b) == [11, 12]
    assert months("pre", b) == list(range(1, 8))
    assert b.filter(pl.col("month") == 6)["count"].to_list() == [1]


def test_trend_columns_follow_windows():
    towns = pl.DataFrame(
        [{"cd_ibge": "4100001", "year": y, "eligible": None} for y in ALL_YEARS],
        schema=TOWN_SCHEMA,
    )
    main = tm.panel(
        pl.DataFrame(
            schema={"cd_ibge": pl.Utf8, "year": pl.Int64, "month": pl.Int64, "vl_net": pl.Float64}
        ),
        towns,
        tm.MAIN,
    )
    for e in tm.MAIN:
        other = next(x for x in tm.MAIN if x != e)
        for offset in (-2, -1, 0):
            row = main.filter((pl.col("E") == e) & (pl.col("cal_year") == e + offset)).row(
                0, named=True
            )
            assert row[f"tr_{e}"] == offset and row[f"tr_{other}"] == 0


def test_no_election_year_rows_gives_nulls_not_an_error():
    codes = [f"41{i:05d}" for i in range(30)]
    years = (2017, 2021, 2025)  # none of them is in a window
    towns = pl.DataFrame(
        [{"cd_ibge": c, "year": y, "eligible": True} for c in codes for y in years],
        schema=TOWN_SCHEMA,
    )
    commitments = pl.DataFrame(
        [cell(c, y * 100 + m) for c in codes for y in years for m in (1, 2, 3)],
        schema=COMMITMENT_SCHEMA,
    )
    results = tm.build_results(commitments, towns)
    assert results["estimates"]["finite"] is False
    assert results["power"]["mde_share"] == 99
    assert results["power"]["se_pre"] is None
    assert results["estimates"]["count"]["cutoff"]["pre"]["b"] is None
    assert results["estimates"]["reais"]["four"]["bunch"]["b"] is None
    json.dumps(results)  # nulls only, no NaN


def test_restrict_drops_non_exploration_municipalities():
    inside, outside = "4100001", OUTSIDER
    store = store_with_lists(["1500107"], [inside])
    half = exploration_municipalities(store, national=True)
    commitments = pl.DataFrame(
        [cell(inside, 201605), cell(outside, 201605)], schema=COMMITMENT_SCHEMA
    )
    towns = pl.DataFrame(
        [
            {"cd_ibge": inside, "year": 2016, "eligible": True},
            {"cd_ibge": outside, "year": 2016, "eligible": True},
        ],
        schema=TOWN_SCHEMA,
    )

    def read(name, columns):
        return {"commitments": commitments, "towns": towns}[name].select(columns)

    got_c, got_t = tm.load(read, half)
    assert got_c["cd_ibge"].to_list() == [inside]
    assert got_t["cd_ibge"].to_list() == [inside]
    assert restrict(towns, half)["cd_ibge"].to_list() == [inside]
