import dataclasses
import importlib.util
import json
import math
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
)
from terrain.storage import MemoryStore

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "brokers_nbr_count_f2", REPO / "explore" / "0026_brokers_nbr_count_f2.py"
)
mod = importlib.util.module_from_spec(SPEC)
sys.modules["brokers_nbr_count_f2"] = mod
SPEC.loader.exec_module(mod)

SEEDS = [1, 2, 3, 4, 5]
CYCLES = [2004, 2008, 2012, 2016, 2020, 2024]
N_CAND = 20
BASE = 4  # the planted effect adds BASE health claims to a base of about 4: log count +0.69
COUNT_EFFECT = math.log(2.0)

CAND_SCHEMA = {
    "ano_eleicao": pl.Int32,
    "cd_eleicao": pl.Int32,
    "cd_cargo": pl.Utf8,
    "sg_ue": pl.Utf8,
    "sq_candidato": pl.Utf8,
    "nm_urna_candidato": pl.Utf8,
}
SAMU_SCHEMA = {
    "cd_ibge": pl.Utf8,
    "year": pl.Int64,
    "n_mobile_urgency": pl.Int64,
    "in_cnes": pl.Boolean,
}
HEALTH_NAME, OTHER_NAME, PLAIN_NAME, MAYOR_NAME = (
    "ZE DA AMBULANCIA",
    "LUIZ DA VAN",
    "ANA SILVA",
    "PREFEITO DA AMBULANCIA",
)
NAMES = [HEALTH_NAME, OTHER_NAME, PLAIN_NAME, MAYOR_NAME]
OUTSIDER = "4199999"
OUTSIDER_TSE = "99999"

FIRSTS: dict[str, int | None] = {}
COHORT: dict[str, int | None] = {}
TOWN: dict[str, int] = {}


def add(name: str, first: int | None, cohort: int | None) -> None:
    TOWN[name] = len(TOWN) + 1
    FIRSTS[name], COHORT[name] = first, cohort


for _i, _first in enumerate((2012, 2013, 2014, 2015, 2012, 2015)):
    add(f"B{_i}", _first, 2016)
add("P1", 2013, 2016)
add("P2", 2014, 2016)  # its neighbour P1 had a unit a year earlier: dropped
for _i, _first in enumerate((2016, 2017, 2018, 2019, 2016, 2019)):
    add(f"D{_i}", _first, 2020)
add("W", 2022, 2024)
for _i, _first in enumerate((2020, 2021, 2022, 2023, 2020)):
    add(f"E{_i}", _first, 2024)
for _i in range(8):
    add(f"N{_i}", None, None)
add("C_drop", None, None)
TOWNS = list(TOWN.values())
NEIGHBOUR_PAIRS = [("P1", "P2"), ("W", "C_drop")]


def ibge(n: int) -> str:
    return f"41{n:05d}"


def tse(n: int) -> str:
    return f"{n:05d}"


def code(name: str) -> str:
    return ibge(TOWN[name])


def store_with_both_lists() -> MemoryStore:
    store = MemoryStore()
    for path, codes in (
        (EXPLORE_LIST, ["1500107"]),
        (EXPLORE_LIST_NON_AMAZON, [ibge(n) for n in TOWNS]),
    ):
        text = "code_ibge\n" + "".join(f"{c}\n" for c in codes)
        store.create(path, text.encode("utf-8"))
    return store


def half():
    return exploration_municipalities(store_with_both_lists(), national=True)


MUNICIPALITIES = pl.DataFrame(
    {
        "cd_ibge": [*(ibge(n) for n in TOWNS), OUTSIDER],
        "cd_tse": [*(tse(n) for n in TOWNS), OUTSIDER_TSE],
    },
    schema={"cd_ibge": pl.Utf8, "cd_tse": pl.Utf8},
)


def neighbours() -> pl.DataFrame:
    rows = []
    for a, b in NEIGHBOUR_PAIRS:
        rows += [(code(a), code(b)), (code(b), code(a))]
    return pl.DataFrame(
        {"cd_ibge": [r[0] for r in rows], "cd_ibge_neighbour": [r[1] for r in rows]},
        schema={"cd_ibge": pl.Utf8, "cd_ibge_neighbour": pl.Utf8},
    )


def cand(year, cargo, town_tse, sq, name):
    return {
        "ano_eleicao": year,
        "cd_eleicao": 1,
        "cd_cargo": str(cargo),
        "sg_ue": town_tse,
        "sq_candidato": sq,
        "nm_urna_candidato": name,
    }


def world(seed: int):
    """Twenty councillor candidacies per town and cycle; cohort G adds BASE claims from G on."""
    rng = random.Random(seed)
    base = {n: rng.choice([3, 4, 5]) for n in TOWNS}
    shock = {c: rng.choice([-1, 0, 1]) for c in CYCLES}
    rows = []
    for name, n in TOWN.items():
        for c in CYCLES:
            g = COHORT[name]
            n_health = max(0, base[n] + shock[c] + rng.choice([-1, 0, 0, 1]))
            if g is not None and c >= g:
                n_health += BASE
            if name == "P2" and c >= 2016:
                n_health += 10
            names = [HEALTH_NAME] * n_health + [OTHER_NAME] * 2
            names += [PLAIN_NAME] * (N_CAND - len(names))
            rows += [cand(c, 13, tse(n), str(i), nm) for i, nm in enumerate(names)]
            rows.append(cand(c, 11, tse(n), "mayor", MAYOR_NAME))
    for c in CYCLES:
        rows += [cand(c, 13, OUTSIDER_TSE, str(i), HEALTH_NAME) for i in range(10)]
    return rows


def panel(town: str, first: int | None):
    return [
        {
            "cd_ibge": town,
            "year": year,
            "n_mobile_urgency": 1 if first is not None and year >= first else 0,
            "in_cnes": True,
        }
        for year in range(2005, 2025)
    ]


def samu_rows():
    rows = []
    for name, first in FIRSTS.items():
        rows += panel(ibge(TOWN[name]), first)
    return rows + panel(OUTSIDER, 2013)


def loaded(seed: int):
    rows = world(seed)
    frames = {
        "candidates": pl.DataFrame(rows, schema=CAND_SCHEMA),
        "municipalities": MUNICIPALITIES,
        "samu_panel": pl.DataFrame(samu_rows(), schema=SAMU_SCHEMA),
    }
    cands, samu = mod.nbr.load_all(lambda name, cols: frames[name].select(cols), half())
    return cands, samu, rows


def results_for(seed: int):
    cands, samu, _ = loaded(seed)
    return mod.build_results(cands, samu, neighbours(), half())


def dotted_paths(node, prefix=""):
    if not isinstance(node, dict) or not node:
        return {prefix}
    out = set()
    for k, v in node.items():
        out |= dotted_paths(v, f"{prefix}.{k}" if prefix else str(k))
    return out


@pytest.mark.parametrize("seed", SEEDS)
def test_the_health_count_recovers_the_planted_fall_and_feeds_power(seed):
    results = results_for(seed)
    count = results["estimates"]["count"]["health"]
    assert results["estimates"]["finite"] is True
    assert count["coef"] == pytest.approx(COUNT_EFFECT, abs=0.3)
    pw = results["power"]
    assert pw["se_count_health"] == count["se"]
    assert pw["mde_log"] == pytest.approx(2.8 * count["se"])
    assert pw["mde_level"] == pytest.approx(math.exp(2.8 * count["se"]) - 1)
    assert pw["mde_share"] == pw["mde_level"]


@pytest.mark.parametrize("se", [0.05, 0.078, 0.3, 1.0])
def test_power_on_a_stub_fit(se):
    pw = mod.count_power(se, 0.015, 3.0, 0.0014)
    assert pw["mde_log"] == pytest.approx(2.8 * se)
    assert pw["mde_level"] == pytest.approx(math.exp(2.8 * se) - 1)
    assert pw["mde_share"] == pw["mde_level"]
    assert (pw["baseline_share_health"], pw["baseline_n_health"], pw["se_diff"]) == (
        0.015,
        3.0,
        0.0014,
    )


@pytest.mark.parametrize("se", [None, float("nan"), float("inf"), 1e6])
def test_power_is_99_when_the_se_is_not_usable(se):
    pw = mod.count_power(se, 0.015, 3.0, 0.0014)
    assert pw["mde_share"] == 99.0
    assert pw["mde_level"] is None
    assert pw["mde_log"] is None


@pytest.mark.parametrize("seed", SEEDS)
def test_keys_are_the_parents_plus_two_and_a_bad_fit_is_not_finite(seed, monkeypatch):
    cands, samu, _ = loaded(seed)
    parent_results = mod.parent.build_results(cands, samu, neighbours(), half())
    results = mod.build_results(cands, samu, neighbours(), half())
    json.dumps(results)
    assert dotted_paths(results) == dotted_paths(parent_results) | {
        "power.se_count_health",
        "power.mde_log",
    }
    for key in ("estimates", "count_fit", "sample", "cells", "means"):
        assert results[key] == parent_results[key]
    assert results["power"]["se_diff"] == parent_results["power"]["se_diff"]
    assert (
        results["power"]["baseline_share_health"]
        == parent_results["power"]["baseline_share_health"]
    )

    real = mod.parent.count_fits

    def bad(stacked):
        fits = real(stacked)
        fits["health"] = dataclasses.replace(fits["health"], b=float("nan"), se=float("nan"))
        return fits

    monkeypatch.setattr(mod.parent, "count_fits", bad)
    broken = mod.build_results(cands, samu, neighbours(), half())
    assert broken["estimates"]["finite"] is False
    assert broken["power"]["mde_share"] == 99.0
    assert broken["power"]["se_count_health"] is None


@pytest.mark.parametrize("seed", SEEDS)
def test_restrict_drops_rows_outside_and_no_name_is_written(seed, tmp_path):
    df = pl.DataFrame(
        {"cd_ibge": [ibge(1), OUTSIDER], "x": [1, 2]}, schema={"cd_ibge": pl.Utf8, "x": pl.Int64}
    )
    assert restrict(df, half())["cd_ibge"].to_list() == [ibge(1)]

    cands, samu, rows = loaded(seed)
    assert OUTSIDER not in cands["cd_ibge"].to_list()
    results = mod.build_results(cands, samu, neighbours(), half())
    summary = mod.summarize(results)
    mod.write_results(tmp_path, summary, results)
    text = (
        (tmp_path / "results.json").read_text(encoding="utf-8")
        + (tmp_path / "summary.md").read_text(encoding="utf-8")
    ).upper()
    assert {r["nm_urna_candidato"] for r in rows} == set(NAMES)
    assert not any(name.upper() in text for name in NAMES)
    assert "Nothing here is a finding." in summary
    assert "measure fork" in summary
    for limit in ("first ring", "not all towns", "three pre-period", "public claim"):
        assert limit in summary


def test_the_script_follows_the_explore_rules():
    source = (REPO / "explore" / "0026_brokers_nbr_count_f2.py").read_text(encoding="utf-8")
    assert "national=True" in source
    assert "restrict(" in source
    assert "exploration_municipalities(" in source
    assert "0026_brokers_nbr_main.py" in source
    assert "pyfixest.fepois" not in source
    for word in ("def count_panel", "def main_stacks", "def long_frame", "def count_fits"):
        assert word not in source
