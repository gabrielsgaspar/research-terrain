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
SPEC = importlib.util.spec_from_file_location(
    "early_main_under_test", REPO / "explore" / "0027_early_main.py"
)
em = importlib.util.module_from_spec(SPEC)
sys.modules["early_main_under_test"] = em
SPEC.loader.exec_module(em)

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
YEARS = (2015, 2016, 2017, 2023, 2024, 2025)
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
    commitments, towns = em.load_half(reader(commitment_rows, town_rows_), half)
    return em.build_results(commitments, towns)


def poisson(rng: random.Random, lam: float) -> int:
    limit, k, p = pow(2.718281828459045, -lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= limit:
            return k
        k += 1


def synthetic(seed: int, excess: float) -> list[dict]:
    """Every town pays about 1 a month; eligible towns get `excess` times that in Feb-Mar of E."""
    rng = random.Random(seed)
    rows = []
    for i, town in enumerate(NON_AMAZON):
        eligible = i % 2 == 0
        for year in YEARS:
            for month in range(1, 13):
                lam = 1.0
                if eligible and year in (2016, 2024) and month in (2, 3):
                    lam *= excess
                rows += [pay(town, year * 100 + month) for _ in range(poisson(rng, lam))]
    rng.shuffle(rows)
    return rows


@pytest.mark.parametrize("seed", SEEDS)
def test_planted_carnival_excess_in_eligible_towns_is_found(seed):
    results = run(synthetic(seed, 4.0), town_rows())
    est = results["estimates"]
    assert est["carnival"]["carn"]["b"] > 0
    assert est["contrast"]["carnival"]["carn_elig"]["b"] > 0
    assert est["contrast"]["town_windows_eligible"] == N_TOWNS
    assert est["contrast"]["town_windows_term_limited"] == N_TOWNS


@pytest.mark.parametrize("seed", SEEDS)
def test_no_planted_excess_gives_estimates_near_zero(seed):
    results = run(synthetic(seed, 1.0), town_rows())
    est = results["estimates"]
    assert abs(est["carnival"]["carn"]["b"]) < NULL_TOLERANCE
    assert abs(est["contrast"]["carnival"]["carn_elig"]["b"]) < NULL_TOLERANCE
    assert est["finite"] is True


@pytest.mark.parametrize("seed", SEEDS)
def test_carn_and_month_terms_on_a_tiny_case(seed):
    rng = random.Random(seed)
    towns = rng.sample(NON_AMAZON, 3)
    rows = [pay(t, y * 100 + m) for t in towns for y in YEARS for m in range(1, 13)]
    rng.shuffle(rows)
    tw = pl.DataFrame(
        [{"cd_ibge": t, "year": y, "eligible": True} for t in towns for y in YEARS],
        schema=TOWN_SCHEMA,
    )
    frame = em.add_terms(
        em.panel(em.payments(pl.DataFrame(rows, schema=COMMITMENT_SCHEMA)), tw, em.WINDOWS)
    )
    terms = ["carn", *em.MONTH_TERMS]
    for e in em.WINDOWS:
        window = frame.filter(pl.col("E") == e)
        outside = window.filter(pl.col("cal_year") != e)
        assert outside.height > 0
        assert all(outside[t].sum() == 0 for t in terms)
        inside = window.filter(pl.col("cal_year") == e)
        assert inside.height == 3 * 12
        assert inside.select(pl.sum_horizontal(em.MONTH_TERMS)).to_series().to_list() == [1] * (
            3 * 12
        )
        for month, carn in zip(inside["month"].to_list(), inside["carn"].to_list(), strict=True):
            assert carn == (1 if month in (2, 3) else 0)
        for k in range(1, 13):
            assert inside.filter(pl.col(f"m{k}") == 1)["month"].unique().to_list() == [k]


def test_mde_share_is_99_when_the_se_is_not_finite():
    def est(se):
        return {"four": {"early": {"b": 0.1, "se": se, "p": 0.5}}}

    for se in (None, float("nan"), float("inf"), 1e6):
        assert em.power(est(se))["mde_share"] == 99.0
    assert em.power(est(0.1))["mde_share"] == pytest.approx(2.718281828459045**0.28 - 1)
    assert em.power(est(0.1))["se_early"] == 0.1


def test_finite_is_false_when_a_fit_fails(monkeypatch):
    def failing(frame, regs, coefs, fe):
        return {c: {"b": None, "se": None, "p": None, "path": "none", "n_obs": 0} for c in coefs}

    monkeypatch.setattr(em, "fit_count", failing)
    results = run(synthetic(0, 1.0), town_rows())
    assert results["estimates"]["finite"] is False
    assert results["power"]["mde_share"] == 99.0
    assert results["power"]["se_early"] is None


def no_dotted_keys(node):
    if isinstance(node, dict):
        return all("." not in k and no_dotted_keys(v) for k, v in node.items())
    return True


def test_results_json_has_every_listed_key(tmp_path):
    results = run(synthetic(1, 2.0), town_rows())
    write_results(tmp_path, em.summarize(results), results)
    data = json.loads((tmp_path / "results.json").read_text(encoding="utf-8"))
    summary = (tmp_path / "summary.md").read_text(encoding="utf-8")

    def get(path):
        node = data
        for part in path.split("."):
            node = node[part]
        return node

    limits = summary.split("## Limits")[1]
    assert limits.index("Forking paths") < limits.index("Carnival months move")
    assert limits.index("Carnival months move") < limits.index("Paraná only; counts only")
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
        1 for r in synthetic(1, 2.0) if r["ym"] // 100 in YEARS
    )
    assert no_dotted_keys(data)
    assert "nothing here is a test or a finding" in summary
    assert "| March |" in summary


@pytest.mark.parametrize("seed", SEEDS)
def test_restrict_drops_rows_outside_the_exploration_lists(seed):
    half = exploration_municipalities(store_with_both_lists(), national=True)
    rows = [pay(NON_AMAZON[0], 201501), pay(OUTSIDER, 201501, 99999.0)]
    random.Random(seed).shuffle(rows)
    df = pl.DataFrame(rows, schema=COMMITMENT_SCHEMA)
    assert restrict(df, half)["cd_ibge"].to_list() == [NON_AMAZON[0]]
    commitments, towns = em.load_half(reader(rows, town_rows([OUTSIDER])), half)
    assert commitments["cd_ibge"].to_list() == [NON_AMAZON[0]]
    assert OUTSIDER not in towns["cd_ibge"].to_list()


def test_the_script_restricts_to_the_half_and_reads_no_text_field():
    source = (REPO / "explore" / "0027_early_main.py").read_text(encoding="utf-8")
    assert "national=True" in source
    assert "exploration_municipalities(" in source
    assert "restrict(" in source
    assert "pyfixest" not in source
    assert "fepois(" not in source
    assert set(em.parent.COMMITMENT_COLUMNS) == {
        "cd_ibge",
        "ym",
        "vl_net",
        "fully_reversed",
        "verdict",
    }
