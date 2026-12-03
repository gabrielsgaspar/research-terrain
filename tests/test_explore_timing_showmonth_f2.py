import datetime as dt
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
    "timing_showmonth_f2", REPO / "explore" / "0019_timing_showmonth_f2.py"
)
tf = importlib.util.module_from_spec(SPEC)
sys.modules["timing_showmonth_f2"] = tf
SPEC.loader.exec_module(tf)

COMMITMENT_SCHEMA = {
    "cd_ibge": pl.Utf8,
    "ym": pl.Int64,
    "vl_net": pl.Float64,
    "fully_reversed": pl.Boolean,
    "verdict": pl.Utf8,
    "show_date": pl.Date,
}
TOWN_SCHEMA = {"cd_ibge": pl.Utf8, "year": pl.Int64, "eligible": pl.Boolean}
OUTSIDER = "4199999"

ALL_YEARS = list(range(2015, 2026))


def store_with_lists(amazon: list[str], rest: list[str]) -> MemoryStore:
    store = MemoryStore()
    for path, codes in ((EXPLORE_LIST, amazon), (EXPLORE_LIST_NON_AMAZON, rest)):
        text = "code_ibge\n" + "".join(f"{c}\n" for c in codes)
        store.create(path, text.encode("utf-8"))
    return store


def add_months(year: int, month: int, k: int) -> tuple[int, int]:
    index = year * 12 + (month - 1) + k
    return index // 12, index % 12 + 1


def simulate(seed: int, n_towns: int = 70) -> tuple[pl.DataFrame, pl.DataFrame, list[str]]:
    """Poisson counts per show month; each commitment is made 1 or 2 months before its show."""
    rng = np.random.default_rng(seed)
    codes = [f"41{i:05d}" for i in range(n_towns)]
    town_eff = rng.normal(0.0, 0.4, n_towns)
    month_eff = 0.2 * np.sin(np.arange(12))
    effects = {2016: (0.8, -0.8), 2024: (0.8, -0.8), 2020: (0.8, -0.8)}
    bunch_months = {2016: (5, 6), 2024: (5, 6), 2020: (6, 7)}
    disp_months = {2016: (7, 9), 2024: (7, 9), 2020: (8, 10)}
    rows: dict[str, list] = {"cd_ibge": [], "ym": [], "show_date": []}
    towns = []
    for i, code in enumerate(codes):
        elig = bool(rng.integers(0, 2))
        for year in ALL_YEARS:
            towns.append({"cd_ibge": code, "year": year, "eligible": elig})
            e = min((2016, 2020, 2024), key=lambda x: abs(x - year))
            for month in range(1, 13):
                log_mu = 0.3 + town_eff[i] + month_eff[month - 1] + 0.05 * (year - e)
                if year == e:
                    lo, hi = bunch_months[e]
                    if lo <= month <= hi:
                        log_mu += effects[e][0]
                    lo, hi = disp_months[e]
                    if lo <= month <= hi:
                        log_mu += effects[e][1]
                n = int(rng.poisson(math.exp(log_mu)))
                for _ in range(n):
                    cy, cm = add_months(year, month, -int(rng.integers(1, 3)))
                    rows["cd_ibge"].append(code)
                    rows["ym"].append(cy * 100 + cm)
                    rows["show_date"].append(dt.date(year, month, 15))
    n_rows = len(rows["ym"])
    commitments = pl.DataFrame(
        {
            **rows,
            "vl_net": rng.uniform(100.0, 5000.0, n_rows),
            "fully_reversed": [False] * n_rows,
            "verdict": rng.choice(["one_show", "other"], n_rows).tolist(),
        },
        schema=COMMITMENT_SCHEMA,
    )
    return commitments, pl.DataFrame(towns, schema=TOWN_SCHEMA), codes


def cell(c, ym, show, vl=100.0, rev=False, verdict="other"):
    return {
        "cd_ibge": c,
        "ym": ym,
        "vl_net": vl,
        "fully_reversed": rev,
        "verdict": verdict,
        "show_date": show,
    }


def key_paths() -> list[str]:
    paths = []
    for m, terms in tf.MODELS.items():
        for t in terms:
            for field in ("b", "se", "p", "path", "n_obs"):
                paths.append(f"estimates.count.{m}.{t}.{field}")
            for field in ("b", "se", "p"):
                paths.append(f"estimates.reais.{m}.{t}.{field}")
                paths.append(f"checks.one_show.count.{m}.{t}.{field}")
                paths.append(f"checks.y2020.count.{m}.{t}.{field}")
                paths.append(f"checks.y2020.reais.{m}.{t}.{field}")
    for m in ("total", "four"):
        for t in tf.MODELS[m]:
            paths += [f"levels.{m}.{t}.b", f"levels.{m}.{t}.se"]
    for m in tf.CONTRAST_MODELS:
        for t in tf.MODELS[m]:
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
            "payments_undated",
            "share_reais_dated",
        )
    ]
    return paths


def get(results: dict, path: str):
    node = results
    for part in path.split("."):
        assert isinstance(node, dict) and part in node, path
        node = node[part]
    return node


@pytest.mark.parametrize("seed", [0, 1, 2, 3, 4])
def test_simulation_recovers_signs_and_writes_every_key(seed, tmp_path):
    commitments, towns, codes = simulate(seed)
    results = tf.build_results(commitments, towns)
    for path in key_paths():
        get(results, path)
    assert get(results, "estimates.count.four.bunch.b") > 0
    assert get(results, "estimates.count.four.disp.b") < 0
    se_pre = get(results, "estimates.count.cutoff.pre.se")
    assert get(results, "power.mde_share") == pytest.approx(math.exp(2.8 * se_pre) - 1)
    assert get(results, "estimates.finite") is True
    assert get(results, "sample.payments_undated") == 0
    assert get(results, "sample.share_reais_dated") == pytest.approx(1.0)
    summary = tf.summarize(results)
    assert "not a finding" in summary and "show month" in summary and "COVID" in summary
    tf.write_results(tmp_path, summary, results)
    loaded = json.loads((tmp_path / "results.json").read_text(encoding="utf-8"))
    assert loaded["sample"]["towns"] == len(codes)


def test_payments_count_in_show_month_and_undated_are_not_counted():
    town_a, town_b = "4100001", "4100002"
    towns = pl.DataFrame(
        [{"cd_ibge": c, "year": y, "eligible": True} for c in (town_a, town_b) for y in ALL_YEARS],
        schema=TOWN_SCHEMA,
    )
    commitments = pl.DataFrame(
        [
            cell(town_a, 201603, dt.date(2016, 5, 10), 50.0),  # committed March, shown May
            cell(town_a, 201604, dt.date(2016, 6, 2), 70.0),  # committed April, shown June
            cell(town_a, 201605, None, 30.0),  # no show date: not counted
            cell(town_a, 201606, dt.date(2016, 7, 1), 999.0, rev=True),  # reversed
            cell(town_a, 201512, dt.date(2016, 2, 1), 10.0),  # crosses the year: counts in 2016
            cell(town_b, 201611, dt.date(2017, 1, 5), 20.0),  # shown in the next year
        ],
        schema=COMMITMENT_SCHEMA,
    )
    by_show = tf.show_month(commitments)
    assert by_show.height == 5  # the undated row is gone
    assert sorted(by_show["ym"].to_list()) == [201602, 201605, 201606, 201607, 201701]
    pay = tf.payments(by_show)
    main = tf.panel(pay, towns, tf.MAIN)
    a = main.filter((pl.col("cd_ibge") == town_a) & (pl.col("cal_year") == 2016))
    assert a.filter(pl.col("month") == 5)["count"].to_list() == [1]
    assert a.filter(pl.col("month") == 6)["count"].to_list() == [1]
    assert a.filter(pl.col("month") == 3)["count"].to_list() == [0]  # not its commitment month
    assert a.filter(pl.col("month") == 2)["count"].to_list() == [1]
    assert main["count"].sum() == 4 + 0  # 2016: three; 2017: one; the reversed one is dropped
    b = main.filter((pl.col("cd_ibge") == town_b) & (pl.col("cal_year") == 2017))
    assert b.filter(pl.col("month") == 1)["count"].to_list() == [1]
    results = tf.build_results(commitments, towns)
    assert results["sample"]["payments"] == 4
    assert results["sample"]["payments_undated"] == 1
    # reais of positive, not reversed payments by commitment year 2015-2017: 50+70+30+10+20
    assert results["sample"]["share_reais_dated"] == pytest.approx(1 - 30.0 / 180.0)
    assert results["sample"]["dropped_reversed"] == 1


def test_show_month_outside_every_window_is_not_counted():
    towns = pl.DataFrame(
        [{"cd_ibge": "4100001", "year": y, "eligible": True} for y in ALL_YEARS],
        schema=TOWN_SCHEMA,
    )
    commitments = pl.DataFrame(
        [
            cell("4100001", 201605, dt.date(2018, 5, 1)),  # show in 2018: no window
            cell("4100001", 201605, dt.date(2016, 5, 1)),
        ],
        schema=COMMITMENT_SCHEMA,
    )
    results = tf.build_results(commitments, towns)
    assert results["sample"]["payments"] == 1


def test_no_dated_payments_gives_none_share_not_an_error():
    towns = pl.DataFrame(
        [{"cd_ibge": "4100001", "year": y, "eligible": True} for y in ALL_YEARS],
        schema=TOWN_SCHEMA,
    )
    commitments = pl.DataFrame([cell("4100001", 201605, None)], schema=COMMITMENT_SCHEMA)
    results = tf.build_results(commitments, towns)
    assert results["sample"]["payments"] == 0 and results["sample"]["payments_undated"] == 1
    assert results["sample"]["share_reais_dated"] == pytest.approx(0.0)
    empty = pl.DataFrame(schema=COMMITMENT_SCHEMA)
    assert tf.build_results(empty, towns)["sample"]["share_reais_dated"] is None
    json.dumps(results)  # nulls only, no NaN


def test_text_show_date_gives_same_month_as_date_value():
    as_date = pl.DataFrame(
        [cell("4100001", 201603, dt.date(2016, 5, 10)), cell("4100001", 201603, None)],
        schema=COMMITMENT_SCHEMA,
    )
    as_text = as_date.with_columns(pl.col("show_date").dt.strftime("%Y-%m-%d").alias("show_date"))
    assert as_text.schema["show_date"] == pl.Utf8
    from_date = tf.show_month(as_date)
    from_text = tf.show_month(as_text)
    assert from_text["ym"].to_list() == from_date["ym"].to_list() == [201605]
    bad = as_text.with_columns(pl.lit("not a date").alias("show_date"))
    assert tf.show_month(bad).height == 0  # unparseable text is undated, not an error


def test_restrict_drops_non_exploration_municipalities():
    inside, outside = "4100001", OUTSIDER
    store = store_with_lists(["1500107"], [inside])
    half = exploration_municipalities(store, national=True)
    commitments = pl.DataFrame(
        [
            cell(inside, 201605, dt.date(2016, 5, 1)),
            cell(outside, 201605, dt.date(2016, 5, 1)),
        ],
        schema=COMMITMENT_SCHEMA,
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

    got_c, got_t = tf.load(read, half)
    assert got_c["cd_ibge"].to_list() == [inside]
    assert got_t["cd_ibge"].to_list() == [inside]
    assert restrict(towns, half)["cd_ibge"].to_list() == [inside]
