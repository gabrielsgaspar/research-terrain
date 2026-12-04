import importlib.util
import json
import random
import sys
from pathlib import Path

import polars as pl
import pytest

from terrain.explore import (
    EXPLORE_LIST,
    EXPLORE_LIST_NON_AMAZON,
    exploration_municipalities,
    restrict,
    write_results,
)
from terrain.storage import MemoryStore

REPO = Path(__file__).resolve().parents[1]


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, REPO / "explore" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


fk = _load("early_general_f1_under_test", "0027_early_general_f1.py")

COMMITMENT_SCHEMA = {
    "cd_ibge": pl.Utf8,
    "ym": pl.Int64,
    "vl_net": pl.Float64,
    "fully_reversed": pl.Boolean,
    "verdict": pl.Utf8,
}
TOWN_SCHEMA = {"cd_ibge": pl.Utf8, "year": pl.Int64, "eligible": pl.Boolean}

AMAZON = ["1500107", "1500131"]
N_TOWNS = 60
NON_AMAZON = [f"41{i:05d}" for i in range(N_TOWNS)]
OUTSIDER = "4199999"
SEEDS = range(5)
YEARS = tuple(range(2015, 2026))
WINDOW_YEARS = {2017, 2018, 2019, 2021, 2022, 2023}
# Null case: with no excess planted the estimate is noise of about 0.1 (se) around 0.
NULL_TOLERANCE = 0.6


def store_with_both_lists() -> MemoryStore:
    store = MemoryStore()
    for path, codes in ((EXPLORE_LIST, AMAZON), (EXPLORE_LIST_NON_AMAZON, NON_AMAZON)):
        text = "code_ibge\n" + "".join(f"{c}\n" for c in codes)
        store.create(path, text.encode("utf-8"))
    return store


def pay(town, ym, vl=10.0):
    return {"cd_ibge": town, "ym": ym, "vl_net": vl, "fully_reversed": False, "verdict": "x"}


def town_rows(extra=()):
    rows = []
    for i, town in enumerate([*NON_AMAZON, *extra]):
        eligible = i % 2 == 0
        rows += [{"cd_ibge": town, "year": y, "eligible": eligible} for y in YEARS]
    return rows


def reader(commitment_rows, town_rows_):
    frames = {
        "commitments": pl.DataFrame(commitment_rows, schema=COMMITMENT_SCHEMA),
        "towns": pl.DataFrame(town_rows_, schema=TOWN_SCHEMA),
    }

    def read(name, columns):
        return frames[name].select(columns)

    return read


def run(commitment_rows, town_rows_) -> dict:
    half = exploration_municipalities(store_with_both_lists(), national=True)
    commitments, towns = fk.load_half(reader(commitment_rows, town_rows_), half)
    return fk.build_results(commitments, towns)


def poisson(rng: random.Random, lam: float) -> int:
    limit, k, p = pow(2.718281828459045, -lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= limit:
            return k
        k += 1


def synthetic(seed: int, excess: float) -> list[dict]:
    """Every town pays about 1 a month; every town gets `excess` times that in Jan-Apr of E."""
    rng = random.Random(seed)
    rows = []
    for town in NON_AMAZON:
        for year in YEARS:
            for month in range(1, 13):
                lam = 1.0
                if year in (2018, 2022) and month <= 4:
                    lam *= excess
                rows += [pay(town, year * 100 + month) for _ in range(poisson(rng, lam))]
    rng.shuffle(rows)
    return rows


@pytest.mark.parametrize("seed", SEEDS)
def test_planted_january_april_excess_is_found(seed):
    results = run(synthetic(seed, 3.0), town_rows())
    assert results["estimates"]["four"]["early"]["b"] > 0
    assert results["estimates"]["contrast"]["town_windows_eligible"] == N_TOWNS
    assert results["estimates"]["contrast"]["town_windows_term_limited"] == N_TOWNS


@pytest.mark.parametrize("seed", SEEDS)
def test_no_planted_excess_gives_estimate_near_zero(seed):
    results = run(synthetic(seed, 1.0), town_rows())
    assert abs(results["estimates"]["four"]["early"]["b"]) < NULL_TOLERANCE
    assert results["estimates"]["finite"] is True


@pytest.mark.parametrize("seed", SEEDS)
def test_panel_years_and_zero_terms(seed):
    rng = random.Random(seed)
    towns = rng.sample(NON_AMAZON, 3)
    rows = [pay(t, y * 100 + m) for t in towns for y in YEARS for m in range(1, 13)]
    rng.shuffle(rows)
    tw = pl.DataFrame(
        [{"cd_ibge": t, "year": y, "eligible": True} for t in towns for y in YEARS],
        schema=TOWN_SCHEMA,
    )
    frame = fk.add_terms(
        fk.panel(fk.payments(pl.DataFrame(rows, schema=COMMITMENT_SCHEMA)), tw, fk.WINDOWS)
    )
    assert set(frame["cal_year"].unique().to_list()) == WINDOW_YEARS
    terms = ["carn", *fk.base.MONTH_TERMS]
    for e in (2018, 2022):
        window = frame.filter(pl.col("E") == e)
        outside = window.filter(pl.col("cal_year") != e)
        assert outside.height > 0
        assert all(outside[t].sum() == 0 for t in terms)
        inside = window.filter(pl.col("cal_year") == e)
        assert inside.height == 3 * 12
        assert inside["carn"].sum() == 3 * 2
    assert set(frame["E"].unique().to_list()) == {2018, 2022}
    assert {"tr_2018", "tr_2022"} <= set(frame.columns)
    assert "tr_2016" not in frame.columns


def no_dotted_keys(node):
    if isinstance(node, dict):
        return all("." not in k and no_dotted_keys(v) for k, v in node.items())
    return True


def test_results_json_has_every_key_of_draft_s3(tmp_path):
    results = run(synthetic(1, 2.0), town_rows())
    write_results(tmp_path, fk.summarize(results), results)
    data = json.loads((tmp_path / "results.json").read_text(encoding="utf-8"))
    summary = (tmp_path / "summary.md").read_text(encoding="utf-8")

    def get(path):
        node = data
        for part in path.split("."):
            node = node[part]
        return node

    fit_keys = {"b", "se", "p", "path", "n_obs"}
    for model, terms in (
        ("four", ["early", "bunch", "disp", "after"]),
        ("carnival", ["early", "carn", "bunch", "disp", "after"]),
        ("monthly", [f"m{k}" for k in range(1, 13)]),
    ):
        for term in terms:
            assert set(get(f"estimates.{model}.{term}")) == fit_keys
    for path in (
        "estimates.contrast.four.early",
        "estimates.contrast.four.early_elig",
        "estimates.contrast.carnival.carn",
        "estimates.contrast.carnival.carn_elig",
        "estimates.contrast.carnival.early_elig",
    ):
        assert set(get(path)) == {"b", "se", "p"}
    for path in (
        "estimates.contrast.town_windows_eligible",
        "estimates.contrast.town_windows_term_limited",
        "estimates.finite",
        "power.se_early",
        "power.mde_share",
        "sample.towns",
        "sample.town_months",
        "sample.payments",
        "sample.zero_town_windows",
    ):
        get(path)
    assert data["power"]["se_early"] == data["estimates"]["four"]["early"]["se"]
    assert data["sample"]["towns"] == N_TOWNS
    assert data["sample"]["town_months"] == N_TOWNS * 2 * 36
    assert data["sample"]["payments"] == sum(
        1 for r in synthetic(1, 2.0) if r["ym"] // 100 in WINDOW_YEARS
    )
    assert no_dotted_keys(data)
    assert "placebo windows" in summary
    assert "COVID in 2021" in summary
    assert "Carnivals cancelled in 2022" in summary
    assert "Forking paths" in summary
    assert "| March |" in summary


@pytest.mark.parametrize("seed", SEEDS)
def test_restrict_drops_rows_outside_the_exploration_lists(seed):
    half = exploration_municipalities(store_with_both_lists(), national=True)
    rows = [pay(NON_AMAZON[0], 201801), pay(OUTSIDER, 201801, 99999.0)]
    random.Random(seed).shuffle(rows)
    df = pl.DataFrame(rows, schema=COMMITMENT_SCHEMA)
    assert restrict(df, half)["cd_ibge"].to_list() == [NON_AMAZON[0]]
    commitments, towns = fk.load_half(reader(rows, town_rows([OUTSIDER])), half)
    assert commitments["cd_ibge"].to_list() == [NON_AMAZON[0]]
    assert OUTSIDER not in towns["cd_ibge"].to_list()


def test_the_parent_scripts_are_not_changed_by_the_fork():
    parent = _load("early_general_f1_fresh_parent", "0027_early_main.py")
    assert parent.WINDOWS == [2016, 2024]
    assert parent.TRENDS == ["tr_2016", "tr_2024"]
    assert 2018 not in parent.parent.PERIODS
    assert 2022 not in parent.parent.PERIODS
    assert fk.base is not parent
    assert fk.base.parent is not parent.parent
    assert fk.base.parent.PERIODS[2018] == fk.base.parent.PERIODS[2016]


def test_the_script_restricts_to_the_half():
    source = (REPO / "explore" / "0027_early_general_f1.py").read_text(encoding="utf-8")
    assert "national=True" in source
    assert "exploration_municipalities(" in source
    assert "restrict(" in source
    assert "pyfixest" not in source
