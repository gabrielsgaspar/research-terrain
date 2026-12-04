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
    "brokers_nbr_main", REPO / "explore" / "0026_brokers_nbr_main.py"
)
mod = importlib.util.module_from_spec(SPEC)
sys.modules["brokers_nbr_main"] = mod
SPEC.loader.exec_module(mod)

SEEDS = [1, 2, 3, 4, 5]
CYCLES = [2004, 2008, 2012, 2016, 2020, 2024]
N_CAND = 20  # councillor candidacies per town and cycle, fixed
BASE = 4  # health claims before; the planted effect adds BASE more (share +0.2, log count +0.69)
SHARE_EFFECT = BASE / N_CAND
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


def ibge(n: int) -> str:
    return f"41{n:05d}"


def tse(n: int) -> str:
    return f"{n:05d}"


FIRSTS: dict[str, int | None] = {}
COHORT: dict[str, int | None] = {}
TOWN: dict[str, int] = {}


def add(name: str, first: int | None, cohort: int | None) -> None:
    TOWN[name] = len(TOWN) + 1
    FIRSTS[name], COHORT[name] = first, cohort


for _i, _first in enumerate((2012, 2013, 2014, 2015, 2012, 2015)):
    add(f"B{_i}", _first, 2016)  # B0 and B4 are first treated in 2012
add("P1", 2013, 2016)  # kept
add("P2", 2014, 2016)  # its neighbour P1 had a unit a year earlier: dropped
for _i, _first in enumerate((2016, 2017, 2018, 2019, 2016, 2019)):
    add(f"D{_i}", _first, 2020)
add("W", 2022, 2024)  # neighbour C_drop never has a unit: kept
for _i, _first in enumerate((2020, 2021, 2022, 2023, 2020)):
    add(f"E{_i}", _first, 2024)
for _i in range(8):
    add(f"N{_i}", None, None)
add("C_drop", None, None)  # neighbour W gets a unit in 2022: dropped in stacks 2020 and 2024
add("EARLY", 2006, None)
TOWNS = list(TOWN.values())
NEIGHBOUR_PAIRS = [("P1", "P2"), ("W", "C_drop")]
DROPPED = {("P2", 2016), ("C_drop", 2020), ("C_drop", 2024)}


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


def world(seed: int, kind: str):
    """Twenty councillor candidacies per town and cycle: one other, health claims, rest plain.

    kind "effect": towns of cohort G claim BASE more health at cycles >= G. The dropped towns get
    a large outlier (P2 from 2016, C_drop in 2024), so a fit that kept them would show it.
    kind "zero": nobody claims health.
    """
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
            if name == "C_drop" and c == 2024:
                n_health += 12
            if kind == "zero":
                n_health = 0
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


def loaded(seed: int, kind: str):
    rows = world(seed, kind)
    frames = {
        "candidates": pl.DataFrame(rows, schema=CAND_SCHEMA),
        "municipalities": MUNICIPALITIES,
        "samu_panel": pl.DataFrame(samu_rows(), schema=SAMU_SCHEMA),
    }
    cands, samu = mod.nbr.load_all(lambda name, cols: frames[name].select(cols), half())
    return cands, samu, rows


def results_for(seed: int, kind: str):
    cands, samu, _ = loaded(seed, kind)
    return mod.build_results(cands, samu, neighbours(), half())


def stacked_for(seed: int, kind: str):
    cands, samu, _ = loaded(seed, kind)
    treat = restrict(mod.main_run.treatment(samu), half())
    members = mod.nbr.membership(
        treat, mod.nbr.neighbour_first(samu, restrict(neighbours(), half()))
    )
    return mod.main_stacks(mod.count_panel(cands), members)


def dotted_paths(node, prefix=""):
    if not isinstance(node, dict) or not node:
        return {prefix}
    out = set()
    for k, v in node.items():
        out |= dotted_paths(v, f"{prefix}.{k}" if prefix else str(k))
    return out


@pytest.mark.parametrize("seed", SEEDS)
def test_a_planted_fall_is_recovered_and_dropped_towns_are_in_no_fit(seed):
    results = results_for(seed, "effect")
    est = results["estimates"]
    assert est["finite"] is True
    assert est["att"]["share_health"]["coef"] == pytest.approx(SHARE_EFFECT, abs=0.07)
    assert est["att"]["share_other"]["coef"] == pytest.approx(-0.0, abs=0.07)
    assert est["att"]["diff"]["coef"] == pytest.approx(SHARE_EFFECT, abs=0.07)
    assert est["count"]["health"]["coef"] == pytest.approx(COUNT_EFFECT, abs=0.3)
    assert est["count"]["ddd"]["coef"] == pytest.approx(COUNT_EFFECT, abs=0.35)
    assert est["att_no2012"]["diff"]["coef"] == pytest.approx(SHARE_EFFECT, abs=0.08)
    # the 2012 towns are two of the 2016 cohort's kept towns; they leave the check only
    assert est["att_no2012"]["diff"]["n_towns"] == est["att"]["diff"]["n_towns"] - 2

    stacked = stacked_for(seed, "effect")
    present = {(r["cd_ibge"], r["stack"]) for r in stacked.iter_rows(named=True)}
    for name, stack in DROPPED:
        assert (code(name), stack) not in present
    assert (code("C_drop"), 2016) in present  # a control kept in one stack only
    assert code("EARLY") not in set(stacked["cd_ibge"].to_list())
    # P2 and C_drop carry outliers that would move a fit; they are in none
    assert max(stacked["n_health"].to_list()) < 15
    assert mod.long_frame(stacked).filter(pl.col("cd_ibge") == code("P2")).height == 0


@pytest.mark.parametrize("seed", SEEDS)
def test_stacks_follow_the_window_and_have_no_trend(seed):
    stacked = stacked_for(seed, "effect")
    assert "trend_treated" not in stacked.columns
    for g in (2016, 2020, 2024):
        sub = stacked.filter(pl.col("stack") == g)
        assert sub["e"].min() == -12
        assert sub["cycle"].max() == min(g + 4, 2024)
    post = stacked.filter(pl.col("treat_post") == 1)
    assert set(post["treated"].to_list()) == {1}
    assert post["e"].min() == 0
    assert stacked.filter((pl.col("treated") == 1) & (pl.col("e") >= 0))["treat_post"].min() == 1


def test_the_long_frame_by_hand():
    cycles = [2004, 2008, 2012, 2016, 2020]
    panel_ = pl.DataFrame(
        {
            "cd_ibge": [t for t in ("a", "b") for _ in cycles],
            "cycle": [c for _ in range(2) for c in cycles],
            "n_cand": [10] * 10,
            "n_health": [1, 1, 1, 3, 4, 2, 2, 2, 2, 2],
            "n_other": [1] * 10,
            "share_health": [0.1] * 10,
            "share_other": [0.1] * 10,
            "diff": [0.0] * 10,
        },
        schema_overrides={"cycle": pl.Int64, "n_health": pl.Int64, "n_other": pl.Int64},
    )
    members = pl.DataFrame(
        {"cd_ibge": ["a", "b"], "stack": [2016, 2016], "treated": [1, 0], "kept": [True, True]},
        schema={"cd_ibge": pl.Utf8, "stack": pl.Int64, "treated": pl.Int64, "kept": pl.Boolean},
    )
    stacked = mod.main_stacks(panel_, members)
    assert stacked.height == 10  # cycles 2004-2020, two towns
    long = mod.long_frame(stacked)
    assert long.height == 2 * stacked.height
    keys = long.group_by("cd_ibge", "cycle", "stack").len()
    assert set(keys["len"].to_list()) == {2}
    assert set(long["type"].to_list()) == {"health", "other"}
    assert (long["treat_post_h"] == long["treat_post"] * long["h"]).all()
    a_2016 = long.filter((pl.col("cd_ibge") == "a") & (pl.col("cycle") == 2016))
    got = {
        r["type"]: (r["y"], r["h"], r["treat_post"], r["treat_post_h"])
        for r in a_2016.iter_rows(named=True)
    }
    assert got == {"health": (3.0, 1, 1, 1), "other": (1.0, 0, 1, 0)}
    a_2012 = long.filter((pl.col("cd_ibge") == "a") & (pl.col("cycle") == 2012))
    assert set(a_2012["treat_post_h"].to_list()) == {0}
    assert long.filter(pl.col("cd_ibge") == "b")["treat_post"].sum() == 0
    assert "trend_treated_h" not in long.columns


def test_power_is_99_at_a_zero_baseline_and_a_bad_fit_is_not_finite():
    assert mod.main_run.power(0.0, 0.1)["mde_share"] == 99.0
    assert mod.main_run.power(0.2, float("nan"))["mde_share"] == 99.0
    assert mod.main_run.power(0.2, 0.01)["mde_share"] == pytest.approx(0.14)
    nan = float("nan")
    assert mod.main_run.finite_all({"count": {"x": {"coef": nan, "se": 1.0, "p": 0.1}}}) is False
    assert mod.main_run.finite_all({"count": {"x": {"coef": 0.1, "se": 1.0, "p": 0.1}}}) is True


@pytest.mark.parametrize("seed", SEEDS)
def test_baseline_zero_gives_99_not_finite_and_all_keys_are_written(seed):
    zero = results_for(seed, "zero")
    assert zero["power"]["baseline_share_health"] == 0
    assert zero["power"]["mde_share"] == 99.0
    assert zero["estimates"]["finite"] is False  # no health claim at all: the count fit is null

    results = results_for(seed, "effect")
    json.dumps(results)
    stacks = (2016, 2020, 2024)
    att_keys = ("coef", "se", "p", "n_obs", "n_towns")
    expected = {
        *(
            f"estimates.att.{y}.{k}"
            for y in ("diff", "share_health", "share_other")
            for k in att_keys
        ),
        *(
            f"estimates.count.{n}.{k}"
            for n in ("health", "other", "ddd")
            for k in ("coef", "se", "p", "n_obs")
        ),
        *(f"estimates.att_no2012.diff.{k}" for k in att_keys),
        "estimates.finite",
        *(f"count_fit.{n}" for n in ("health", "other", "ddd")),
        "power.baseline_share_health",
        "power.se_diff",
        "power.mde_level",
        "power.mde_share",
        "power.baseline_n_health",
        *(f"sample.cohort_{g}" for g in stacks),
        *(f"sample.controls.{g}" for g in stacks),
        "sample.n_clusters",
        *(
            f"cells.{g}.{e}.{k}"
            for g in stacks
            for e in ("e_m12", "e_m8", "e_m4", "e_0", "e_4")
            for k in ("treated", "control")
        ),
        *(f"means.pre.{k}" for k in ("share_health", "share_other", "n_health", "n_other")),
    }
    assert dotted_paths(results) == expected
    assert not any(p.startswith("estimates.trend") for p in dotted_paths(results))
    assert results["sample"]["cohort_2016"] == 7  # eight treated, P2 dropped
    assert results["sample"]["cohort_2020"] == 6
    assert results["sample"]["controls"] == {"2016": 15, "2020": 8, "2024": 8}
    assert set(results["count_fit"].values()) <= {
        "pyfixest",
        "pyfixest_retry",
        "closed_form_fe",
        "none",
    }

    def keys(node):
        if isinstance(node, dict):
            for k, v in node.items():
                yield str(k)
                yield from keys(v)

    assert not any("." in k for k in keys(results))


@pytest.mark.parametrize("seed", SEEDS)
def test_restrict_drops_rows_outside_and_no_name_is_written(seed, tmp_path):
    df = pl.DataFrame(
        {"cd_ibge": [ibge(1), OUTSIDER], "x": [1, 2]}, schema={"cd_ibge": pl.Utf8, "x": pl.Int64}
    )
    assert restrict(df, half())["cd_ibge"].to_list() == [ibge(1)]

    cands, samu, rows = loaded(seed, "effect")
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
    for limit in ("first ring", "not all towns", "three pre-period", "public claim"):
        assert limit in summary


def test_the_script_follows_the_explore_rules():
    source = (REPO / "explore" / "0026_brokers_nbr_main.py").read_text(encoding="utf-8")
    assert "national=True" in source
    assert "restrict(" in source
    assert "exploration_municipalities(" in source
    assert "0026_brokers_nbr_gate.py" in source
    assert "pyfixest.fepois" not in source
    assert "trend_treated" not in source
    for word in ("HEALTH_WORDS = (", "OTHER_WORDS = ("):
        assert word not in source
