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
)
from terrain.storage import MemoryStore

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "brokers_nbr_gate", REPO / "explore" / "0026_brokers_nbr_gate.py"
)
mod = importlib.util.module_from_spec(SPEC)
sys.modules["brokers_nbr_gate"] = mod
SPEC.loader.exec_module(mod)

SEEDS = [1, 2, 3, 4, 5]
CYCLES = [2004, 2008, 2012, 2016, 2020, 2024]
JUMP = 4  # health claims in ten candidacies, planted at e = -4 in treated towns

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


# The world: name -> (first SAMU year or None, treated cohort or None). Towns are numbered in
# order. Cohort 2016 treated: 5 plain (B), the pair P1/P2, the pair S1/S2, O1 (neighbour OUT).
FIRSTS: dict[str, int | None] = {}
COHORT: dict[str, int | None] = {}
TOWN: dict[str, int] = {}


def add(name: str, first: int | None, cohort: int | None) -> None:
    TOWN[name] = len(TOWN) + 1
    FIRSTS[name], COHORT[name] = first, cohort


for _i, _first in enumerate((2012, 2013, 2014, 2015, 2012)):
    add(f"B{_i}", _first, 2016)
add("P1", 2013, 2016)  # unit 2013; its neighbour P2 got one in 2014: kept
add("P2", 2014, 2016)  # its neighbour P1 had a unit a year earlier: dropped
add("S1", 2014, 2016)  # same year as its neighbour S2: kept
add("S2", 2014, 2016)  # same year as its neighbour S1: kept
add("O1", 2014, 2016)  # neighbour OUT, outside the half, unit in 2013: dropped
for _i, _first in enumerate((2016, 2017, 2018, 2019, 2016, 2019)):
    add(f"D{_i}", _first, 2020)
add("W", 2022, 2024)  # neighbour C_drop never has a unit: kept
for _i, _first in enumerate((2020, 2021, 2022, 2023, 2020)):
    add(f"E{_i}", _first, 2024)
for _i in range(6):
    add(f"N{_i}", None, None)  # never treated, no neighbour: kept in every stack
add("C_drop", None, None)  # neighbour W gets a unit in 2022: kept in 2016, dropped in 2020, 2024
add("EARLY", 2006, None)
TOWNS = list(TOWN.values())

NEIGHBOUR_PAIRS = [
    ("P1", "P2"),
    ("S1", "S2"),
    ("O1", "OUT"),
    ("W", "C_drop"),
]


def code(name: str) -> str:
    return OUTSIDER if name == "OUT" else ibge(TOWN[name])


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
    """Ten councillor candidacies per town and cycle: one other, health claims, rest plain.

    kind "jump": treated towns of the town's cohort G claim JUMP more health at cycle G - 4.
    kind "none": no jump. kind "zero": nobody claims health.
    """
    rng = random.Random(seed)
    base = {n: rng.choice([2, 3]) for n in TOWNS}
    shock = {c: rng.choice([-1, 0, 1]) for c in CYCLES}
    rows = []
    for name, n in TOWN.items():
        for c in CYCLES:
            g = COHORT[name]
            n_health = max(0, base[n] + shock[c] + rng.choice([-1, 0, 0, 1]))
            if kind == "jump" and g is not None and c == g - 4:
                n_health += JUMP
            if kind == "zero":
                n_health = 0
            names = [HEALTH_NAME] * n_health + [OTHER_NAME]
            names += [PLAIN_NAME] * (10 - len(names))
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
    cands, samu = mod.load_all(lambda name, cols: frames[name].select(cols), half())
    return cands, samu, rows


def results_for(seed: int, kind: str):
    cands, samu, _ = loaded(seed, kind)
    return mod.build_results(cands, samu, neighbours(), half())


def dotted_paths(node, prefix=""):
    if not isinstance(node, dict) or not node:
        return {prefix}
    out = set()
    for k, v in node.items():
        out |= dotted_paths(v, f"{prefix}.{k}" if prefix else str(k))
    return out


def test_the_drop_rules_by_hand():
    cands, samu, _ = loaded(1, "none")
    treat = restrict(mod.main_run.treatment(samu), half())
    nbr = mod.neighbour_first(samu, restrict(neighbours(), half()))
    got = dict(zip(nbr["cd_ibge"].to_list(), nbr["nbr_first"].to_list(), strict=True))
    # a neighbour outside the half counts: O1 sees OUT's unit of 2013
    assert OUTSIDER in samu["cd_ibge"].to_list()
    assert got[code("O1")] == 2013
    assert got[code("P2")] == 2013
    assert got[code("P1")] == 2014
    assert got[code("S1")] == 2014
    assert got[code("C_drop")] == 2022
    assert got[code("W")] is None
    assert code("N0") not in got  # no neighbour: no row

    members = mod.membership(treat, nbr)
    kept = {
        (r["cd_ibge"], r["stack"]): r["kept"]
        for r in members.iter_rows(named=True)
        if r["treated"] == 1
    }
    assert kept[(code("P2"), 2016)] is False  # neighbour's unit a year earlier
    assert kept[(code("P1"), 2016)] is True
    assert kept[(code("S1"), 2016)] is True  # same year
    assert kept[(code("S2"), 2016)] is True
    assert kept[(code("O1"), 2016)] is False
    ctrl = {
        (r["cd_ibge"], r["stack"]): r["kept"]
        for r in members.iter_rows(named=True)
        if r["treated"] == 0
    }
    assert ctrl[(code("C_drop"), 2016)] is True  # 2022 >= 2020
    assert ctrl[(code("C_drop"), 2020)] is False  # 2022 < 2024
    assert ctrl[(code("C_drop"), 2024)] is False
    assert ctrl[(code("N0"), 2016)] is True
    assert (code("EARLY"), 2016) not in ctrl


@pytest.mark.parametrize("seed", SEEDS)
def test_counts_by_hand(seed):
    results = results_for(seed, "none")
    assert results["k1"]["towns_treated_clean"] == 20
    assert results["k1"]["towns_treated_all"] == 22
    assert results["k1"]["by_cohort"] == {
        "2016": {"all": 10, "kept": 8},
        "2020": {"all": 6, "kept": 6},
        "2024": {"all": 6, "kept": 6},
    }
    assert results["sample"]["controls"] == {
        "2016": {"all": 13, "kept": 13},
        "2020": {"all": 7, "kept": 6},
        "2024": {"all": 7, "kept": 6},
    }
    assert results["sample"]["no_neighbour"] == 23
    assert results["sample"]["n_obs"] == 135
    assert results["sample"]["n_clusters"] == 27
    assert results["cells"] == {
        "2016": {k: {"treated": 8, "control": 13} for k in ("e_m12", "e_m8", "e_m4")},
        "2020": {k: {"treated": 6, "control": 6} for k in ("e_m12", "e_m8", "e_m4")},
        "2024": {k: {"treated": 6, "control": 6} for k in ("e_m12", "e_m8", "e_m4")},
    }
    # the outsider's SAMU year is what drops O1: with the half's SAMU only, it is kept
    cands, samu, _ = loaded(seed, "none")
    inside = restrict(samu, half())
    alt = mod.build_results(cands, inside, neighbours(), half())
    assert alt["k1"]["by_cohort"]["2016"]["kept"] == 9


def test_pre_stacks_by_hand():
    cycles = list(range(2004, 2024, 4))
    towns = ["a", "b", "c"]
    panel_ = pl.DataFrame(
        {
            "cd_ibge": [t for t in towns for _ in cycles],
            "cycle": [c for _ in towns for c in cycles],
            "diff": [0.1] * (len(towns) * len(cycles)),
        },
        schema={"cd_ibge": pl.Utf8, "cycle": pl.Int64, "diff": pl.Float64},
    )
    members = pl.DataFrame(
        {
            "cd_ibge": ["a", "b", "c"],
            "stack": [2016, 2016, 2016],
            "treated": [1, 0, 1],
            "kept": [True, True, False],
        },
        schema={"cd_ibge": pl.Utf8, "stack": pl.Int64, "treated": pl.Int64, "kept": pl.Boolean},
    )
    out = mod.pre_stacks(panel_, members).sort("cd_ibge", "cycle")
    assert out["cd_ibge"].to_list() == ["a"] * 3 + ["b"] * 3  # c is dropped
    assert out["e"].to_list() == [-12, -8, -4] * 2
    assert out.filter(pl.col("e") >= 0).height == 0  # cycles 2016 and 2020 never enter
    assert out["placebo_post"].to_list() == [0, 0, 1, 0, 0, 0]
    assert out["trend_treated"].to_list() == [-3.0, -2.0, -1.0, 0.0, 0.0, 0.0]


@pytest.mark.parametrize("seed", SEEDS)
def test_no_row_at_or_after_g_enters_the_fit(seed):
    cands, samu, _ = loaded(seed, "none")
    treat = restrict(mod.main_run.treatment(samu), half())
    nbr = mod.neighbour_first(samu, restrict(neighbours(), half()))
    members = mod.membership(treat, nbr)
    stacked = mod.pre_stacks(mod.claims_panel(cands), members)
    assert stacked["e"].max() == -4
    assert set(stacked["e"].unique().to_list()) == {-12, -8, -4}
    assert stacked["cycle"].max() <= 2020
    assert stacked.height == 135
    # the claims panel itself stops at 2020
    assert mod.claims_panel(cands)["cycle"].max() == 2020


@pytest.mark.parametrize("seed", SEEDS)
def test_a_planted_jump_fails_the_placebo(seed):
    results = results_for(seed, "jump")
    assert results["estimates"]["finite"] is True
    assert results["placebo"]["fail"] == 1
    assert results["estimates"]["placebo"]["diff"]["coef"] > 0.1


def test_no_jump_fails_for_at_most_one_seed():
    fails = [results_for(seed, "none")["placebo"]["fail"] for seed in SEEDS]
    assert sum(1 for f in fails if f == 0) >= 4


def test_power_and_the_rule():
    assert mod.power(0.0, 0.1)["mde_share"] == 99.0
    assert mod.power(0.2, None)["mde_share"] == 99.0
    assert mod.power(0.2, float("nan"))["mde_share"] == 99.0
    pw = mod.power(0.2, 0.01)
    assert pw["mde_level"] == pytest.approx(0.028)
    assert pw["mde_share"] == pytest.approx(0.14)
    assert mod.placebo_rule({"coef": 0.1, "p": 0.01}, 0.05)["fail"] == 1
    assert mod.placebo_rule({"coef": -0.1, "p": 0.01}, 0.05)["fail"] == 1
    assert mod.placebo_rule({"coef": 0.1, "p": 0.2}, 0.05)["fail"] == 0
    assert mod.placebo_rule({"coef": 0.04, "p": 0.01}, 0.05)["fail"] == 0
    assert mod.placebo_rule({"coef": None, "p": None}, None)["fail"] == 0


@pytest.mark.parametrize("seed", SEEDS)
def test_baseline_zero_gives_99_and_all_keys_are_written(seed):
    zero = results_for(seed, "zero")
    assert zero["power"]["baseline_share_health"] == 0
    assert zero["power"]["mde_share"] == 99.0
    results = results_for(seed, "none")
    json.dumps(results)
    expected = {
        "k1.towns_treated_clean",
        "k1.towns_treated_all",
        *(f"k1.by_cohort.{g}.{k}" for g in (2016, 2020, 2024) for k in ("all", "kept")),
        *(f"sample.controls.{g}.{k}" for g in (2016, 2020, 2024) for k in ("all", "kept")),
        "sample.no_neighbour",
        "sample.n_clusters",
        "sample.n_obs",
        *(
            f"cells.{g}.{e}.{k}"
            for g in (2016, 2020, 2024)
            for e in ("e_m12", "e_m8", "e_m4")
            for k in ("treated", "control")
        ),
        *(f"estimates.placebo.diff.{k}" for k in ("coef", "se", "p", "n_obs", "n_towns")),
        *(f"estimates.trend.diff.{k}" for k in ("coef", "se", "p")),
        "estimates.finite",
        "power.baseline_share_health",
        "power.se_placebo",
        "power.mde_level",
        "power.mde_share",
        "placebo.fail",
        "placebo.abs_coef",
        "placebo.p",
    }
    assert dotted_paths(results) == expected

    def keys(node):
        if isinstance(node, dict):
            for k, v in node.items():
                yield str(k)
                yield from keys(v)

    assert not any("." in k for k in keys(results))
    assert mod.placebo_rule({"coef": None, "p": None}, 0.1)["fail"] == 0


@pytest.mark.parametrize("seed", SEEDS)
def test_restrict_drops_rows_outside_and_no_name_is_written(seed, tmp_path):
    df = pl.DataFrame(
        {"cd_ibge": [ibge(1), OUTSIDER], "x": [1, 2]}, schema={"cd_ibge": pl.Utf8, "x": pl.Int64}
    )
    assert restrict(df, half())["cd_ibge"].to_list() == [ibge(1)]

    cands, samu, rows = loaded(seed, "none")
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
    assert "only pre-period cycles" in summary
    assert "Nothing here is a finding." in summary


def test_the_script_follows_the_explore_rules():
    source = (REPO / "explore" / "0026_brokers_nbr_gate.py").read_text(encoding="utf-8")
    assert "national=True" in source
    assert "restrict(" in source
    assert "exploration_municipalities(" in source
    assert "0021_brokers_main.py" in source
    for word in ("HEALTH_WORDS = (", "OTHER_WORDS = (", "fepois"):
        assert word not in source
