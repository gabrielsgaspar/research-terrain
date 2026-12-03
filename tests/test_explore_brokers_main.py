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
    "brokers_main", REPO / "explore" / "0021_brokers_main.py"
)
bm = importlib.util.module_from_spec(SPEC)
sys.modules["brokers_main"] = bm
SPEC.loader.exec_module(bm)

SEEDS = [1, 2, 3, 4, 5]
CYCLES = [2004, 2008, 2012, 2016, 2020, 2024]
EFFECT = -0.2  # two of ten candidacies stop claiming health after G
TOLERANCE = 0.08  # the noise is +-1 claim in ten

CAND_SCHEMA = {  # key types as in data/contracts/tse_candidates.md: `int` is Int32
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


# Town number -> first year with a unit (None: never). Cohort 2016: first 2012-2015, and so on.
FIRSTS: dict[int, int | None] = {}
COHORT: dict[int, int | None] = {}
_n = 0
for _first in (2012, 2012, 2013, 2014, 2015, 2013, 2014, 2015):  # cohort 2016, two first in 2012
    _n += 1
    FIRSTS[_n], COHORT[_n] = _first, 2016
for _first in (2016, 2017, 2018, 2019, 2016, 2019):
    _n += 1
    FIRSTS[_n], COHORT[_n] = _first, 2020
for _first in (2020, 2021, 2022, 2023, 2020, 2023):
    _n += 1
    FIRSTS[_n], COHORT[_n] = _first, 2024
for _first in (None,) * 8 + (2024, 2024):  # never treated within the data
    _n += 1
    FIRSTS[_n], COHORT[_n] = _first, None
EARLY_TOWN = _n + 1
FIRSTS[EARLY_TOWN], COHORT[EARLY_TOWN] = 2006, None
TOWNS = list(FIRSTS)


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


def cand(year, cargo, town_tse, sq, name):
    return {
        "ano_eleicao": year,
        "cd_eleicao": 1,
        "cd_cargo": str(cargo),
        "sg_ue": town_tse,
        "sq_candidato": sq,
        "nm_urna_candidato": name,
    }


def world(seed: int, effect_cohorts=COHORT):
    """Ten councillor candidacies per town and cycle; health claims fall by 2 after cohort G."""
    rng = random.Random(seed)
    base = {n: rng.choice([3, 4, 5]) for n in TOWNS}
    shock = {c: rng.choice([-1, 0, 1]) for c in CYCLES}
    rows, votes = [], []
    for n in TOWNS:
        for c in CYCLES:
            g = effect_cohorts[n]
            fall = 2 if g is not None and c >= g else 0
            noise = rng.choice([-1, 0, 0, 1])
            n_health = max(0, min(6, base[n] - fall + noise + shock[c]))
            names = [HEALTH_NAME] * n_health + [OTHER_NAME] + [PLAIN_NAME] * (9 - n_health)
            for i, name in enumerate(names):
                rows.append(cand(c, 13, tse(n), str(i), name))
                for zone in ("1", "2"):  # votes over two zones are summed
                    votes.append((c, tse(n), ibge(n), str(i), 5, zone))
            rows.append(cand(c, 11, tse(n), "mayor", MAYOR_NAME))  # mayors are not councillors
    # a town outside the exploration half, with a very different pattern
    for c in CYCLES:
        for i in range(10):
            rows.append(cand(c, 13, OUTSIDER_TSE, str(i), HEALTH_NAME))
            votes.append((c, OUTSIDER_TSE, OUTSIDER, str(i), 5, "1"))
    return rows, votes


def votes_reader(votes):
    def read_votes(year, columns):
        rows = [v for v in votes if v[0] == year]
        frame = pl.DataFrame(
            {
                "ano_eleicao": [r[0] for r in rows],
                "cd_eleicao": [1] * len(rows),
                "sg_ue": [r[1] for r in rows],
                "cd_ibge": [r[2] for r in rows],
                "sq_candidato": [r[3] for r in rows],
                "cd_cargo": ["13"] * len(rows),
                "nr_turno": [1] * len(rows),
                "qt_votos_nominais": [r[4] for r in rows],
            },
            schema={
                "ano_eleicao": pl.Int32,
                "cd_eleicao": pl.Int32,
                "sg_ue": pl.Utf8,
                "cd_ibge": pl.Utf8,
                "sq_candidato": pl.Utf8,
                "cd_cargo": pl.Utf8,
                "nr_turno": pl.Int32,
                "qt_votos_nominais": pl.Int64,
            },
        )
        return frame.select(columns)

    return read_votes


def panel(town: str, first: int | None):
    rows = []
    for year in range(2005, 2025):
        n = 1 if first is not None and year >= first else 0
        rows.append({"cd_ibge": town, "year": year, "n_mobile_urgency": n, "in_cnes": True})
    return rows


def samu_rows(extra=()):
    rows = []
    for n, first in FIRSTS.items():
        rows += panel(ibge(n), first)
    rows += panel(OUTSIDER, 2012)
    return rows + list(extra)


def run(seed: int, effect_cohorts=COHORT):
    rows, votes = world(seed, effect_cohorts)
    frames = {
        "candidates": pl.DataFrame(rows, schema=CAND_SCHEMA),
        "municipalities": MUNICIPALITIES,
        "samu_panel": pl.DataFrame(samu_rows(), schema=SAMU_SCHEMA),
    }
    cands, samu = bm.gate.load(lambda name, cols: frames[name].select(cols), half())
    loaded = bm.load_votes(votes_reader(votes), half())
    return bm.build_results(cands, loaded, samu), rows


def no_dotted_key(value) -> bool:
    if not isinstance(value, dict):
        return True
    return all("." not in str(k) and no_dotted_key(v) for k, v in value.items())


def dig(results, path: str):
    node = results
    for part in path.split("."):
        node = node[part]
    return node


FIT_KEYS = {"coef", "se", "p", "n_obs", "n_towns"}


@pytest.mark.parametrize("seed", SEEDS)
def test_every_key_is_there_and_the_built_in_effect_is_recovered(seed):
    results, _ = run(seed)
    assert no_dotted_key(results)
    json.dumps(results)
    assert set(results) == {"estimates", "power", "sample", "cells", "means"}
    for y in bm.OUTCOMES:
        assert set(results["estimates"]["att"][y]) == FIT_KEYS
    assert set(results["estimates"]["att"]) == set(bm.OUTCOMES)
    assert set(results["estimates"]["event"]) == {"diff", "share_health"}
    for y in ("diff", "share_health"):
        event = results["estimates"]["event"][y]
        assert set(event) == {"e_m12", "e_m8", "e_0", "e_4"}
        assert all(set(v) == {"coef", "se", "p"} for v in event.values())
    assert set(results["estimates"]["att_no2012"]) == FIT_KEYS
    assert results["estimates"]["finite"] is True
    assert set(results["power"]) == {
        "baseline_share_health",
        "se_diff",
        "mde_level",
        "mde_share",
    }
    assert set(results["sample"]) == {
        "cohort_2016",
        "cohort_2020",
        "cohort_2024",
        "controls_never",
        "early_left_out",
        "n_clusters",
    }
    assert set(results["means"]["pre"]) == {"share_health", "share_other"}
    for g in ("2016", "2020", "2024"):
        assert set(results["cells"][g]) == {"e_m12", "e_m8", "e_m4", "e_0", "e_4"}
        assert all(set(v) == {"treated", "control"} for v in results["cells"][g].values())
    # the kill rules' dotted paths resolve
    assert dig(results, "power.mde_share") > 0
    assert dig(results, "estimates.finite") is True

    # shares: health falls by 0.2 after G; the other claim is constant (one in ten)
    att = results["estimates"]["att"]
    assert att["share_health"]["coef"] == pytest.approx(EFFECT, abs=TOLERANCE)
    assert att["diff"]["coef"] == pytest.approx(EFFECT, abs=TOLERANCE)
    assert att["share_other"]["coef"] == pytest.approx(0, abs=1e-6)
    assert att["vote_health"]["coef"] == pytest.approx(EFFECT, abs=TOLERANCE)
    assert results["estimates"]["att_no2012"]["coef"] == pytest.approx(EFFECT, abs=TOLERANCE)
    assert results["estimates"]["att_no2012"]["n_towns"] == att["diff"]["n_towns"] - 2
    # the pre-period coefficients sit near 0
    assert abs(results["estimates"]["event"]["share_health"]["e_m12"]["coef"]) < TOLERANCE * 2
    assert results["estimates"]["event"]["share_health"]["e_0"]["coef"] < 0


@pytest.mark.parametrize("seed", SEEDS)
def test_sample_and_cells_by_hand(seed):
    results, _ = run(seed)
    s = results["sample"]
    assert s["cohort_2016"] == 8  # two of them first treated in 2012
    assert s["cohort_2020"] == 6
    assert s["cohort_2024"] == 6
    assert s["controls_never"] == 10  # eight with no unit and two first in 2024
    assert s["early_left_out"] == 1
    assert s["n_clusters"] == 8 + 6 + 6 + 10
    cells = results["cells"]
    assert cells["2016"]["e_m12"] == {"treated": 8, "control": 16}  # controls: never + cohort 2024
    assert cells["2016"]["e_4"] == {"treated": 8, "control": 16}
    assert cells["2020"]["e_m12"] == {"treated": 6, "control": 10}
    assert cells["2020"]["e_4"] == {"treated": 6, "control": 10}
    assert cells["2024"]["e_m12"] == {"treated": 6, "control": 10}
    assert cells["2024"]["e_0"] == {"treated": 6, "control": 10}
    assert cells["2024"]["e_4"] == {"treated": 0, "control": 0}  # past the last cycle
    assert cells["2024"]["e_m4"] == {"treated": 6, "control": 10}


@pytest.mark.parametrize("seed", SEEDS)
def test_baseline_and_mde_follow_the_pre_period(seed):
    results, _ = run(seed)
    pre = results["means"]["pre"]
    # each stack's treated towns at e = -4; the other claim is one in ten
    assert pre["share_other"] == pytest.approx(0.1)
    assert 0.2 <= pre["share_health"] <= 0.7
    p = results["power"]
    assert p["baseline_share_health"] == pytest.approx(pre["share_health"])
    assert p["mde_level"] == pytest.approx(2.8 * p["se_diff"])
    assert p["mde_share"] == pytest.approx(p["mde_level"] / p["baseline_share_health"])
    assert p["se_diff"] == results["estimates"]["att"]["diff"]["se"]


def tiny_panel() -> pl.DataFrame:
    rows = [
        {"cd_ibge": t, "cycle": c, "share_health": 0.0}
        for t in ("T16", "T20", "T24", "NEV", "EAR")
        for c in CYCLES
    ]
    return pl.DataFrame(rows).with_columns(pl.col("cycle").cast(pl.Int64))


def tiny_treatment() -> pl.DataFrame:
    rows = []
    for town, first in (
        ("T16", 2013),
        ("T20", 2017),
        ("T24", 2021),
        ("NEV", None),
        ("EAR", 2006),
    ):
        rows += panel(town, first)
    return bm.treatment(pl.DataFrame(rows, schema=SAMU_SCHEMA))


def test_treatment_by_hand():
    t = {r["cd_ibge"]: r for r in tiny_treatment().iter_rows(named=True)}
    assert t["T16"]["cohort"] == 2016 and t["T16"]["first"] == 2013
    assert t["T20"]["cohort"] == 2020
    assert t["T24"]["cohort"] == 2024
    assert t["NEV"]["cohort"] is None and t["NEV"]["first"] is None
    assert t["EAR"]["early"] is True and t["EAR"]["cohort"] is None
    # a unit in 2011 is early, one in 2012 is not
    edge = {
        r["cd_ibge"]: r
        for r in bm.treatment(
            pl.DataFrame(panel("A", 2011) + panel("B", 2012) + panel("C", 2024), schema=SAMU_SCHEMA)
        ).iter_rows(named=True)
    }
    assert edge["A"]["early"] is True
    assert edge["B"]["early"] is False and edge["B"]["cohort"] == 2016
    assert edge["C"]["first"] == 2024 and edge["C"]["cohort"] is None


@pytest.mark.parametrize("seed", SEEDS)
def test_stack_membership_treat_post_and_e_by_hand(seed):
    rng = random.Random(seed)
    order = list(tiny_panel().iter_rows(named=True))
    rng.shuffle(order)  # row order never matters
    stacked = bm.stacks(
        pl.DataFrame(order).with_columns(pl.col("cycle").cast(pl.Int64)), tiny_treatment()
    )

    def members(g):
        sub = stacked.filter(pl.col("stack") == g)
        return {
            t: set(sub.filter(pl.col("cd_ibge") == t)["cycle"]) for t in sub["cd_ibge"].unique()
        }

    s16, s20, s24 = members(2016), members(2020), members(2024)
    assert set(s16) == {"T16", "T24", "NEV"}  # a cohort-2024 town is a clean control in 2016
    assert set(s20) == {"T20", "NEV"}  # and not a control in 2020
    assert set(s24) == {"T24", "NEV"}
    assert "EAR" not in s16 | s20 | s24
    assert s16["T16"] == {2004, 2008, 2012, 2016, 2020}  # G-12 to G+4
    assert s20["T20"] == {2008, 2012, 2016, 2020, 2024}
    assert s24["T24"] == {2012, 2016, 2020, 2024}  # G+4 is past 2024

    def row(g, town, cycle):
        r = stacked.filter(
            (pl.col("stack") == g) & (pl.col("cd_ibge") == town) & (pl.col("cycle") == cycle)
        )
        assert r.height == 1
        return r.row(0, named=True)

    assert (row(2016, "T16", 2012)["e"], row(2016, "T16", 2012)["treat_post"]) == (-4, 0)
    assert (row(2016, "T16", 2016)["e"], row(2016, "T16", 2016)["treat_post"]) == (0, 1)
    assert (row(2016, "T16", 2020)["e"], row(2016, "T16", 2020)["treat_post"]) == (4, 1)
    assert (row(2016, "T16", 2004)["e"], row(2016, "T16", 2004)["ev_m12"]) == (-12, 1)
    assert row(2016, "T24", 2020)["treat_post"] == 0  # a control is never treated
    assert row(2016, "T24", 2020)["treated"] == 0
    assert row(2024, "T24", 2024)["treat_post"] == 1
    assert row(2020, "NEV", 2024)["treat_post"] == 0
    assert row(2020, "T20", 2020)["ev_0"] == 1 and row(2020, "T20", 2024)["ev_4"] == 1
    assert row(2020, "T20", 2012)["ev_m8"] == 1 and row(2020, "T20", 2016)["ev_0"] == 0


@pytest.mark.parametrize("seed", SEEDS)
def test_baseline_zero_gives_mde_99_and_a_non_finite_fit_gives_finite_false(seed, monkeypatch):
    rng = random.Random(seed)
    se = rng.uniform(0.01, 0.5)
    assert bm.power(0.0, se)["mde_share"] == 99
    assert bm.power(0.0, se)["mde_level"] == pytest.approx(2.8 * se)
    assert bm.power(0.25, se)["mde_share"] == pytest.approx(2.8 * se / 0.25)
    assert bm.power(0.25, None)["mde_share"] == 99  # no standard error: no information
    assert bm.power(0.25, float("nan"))["mde_share"] == 99

    good = {"att": {"diff": {"coef": 0.1, "se": 0.1, "p": 0.3, "n_obs": 3, "n_towns": 2}}}
    assert bm.finite_all({**good, "event": {"diff": {}}}) is True  # an empty event mapping is fine
    for bad in (float("nan"), float("inf"), None):
        broken = {"att": {"diff": {**good["att"]["diff"], "se": bad}}}
        assert bm.finite_all(broken) is False
        assert bm.finite_all({"event": {"diff": {"e_0": {"coef": bad, "se": 1, "p": 1}}}}) is False

    real_fit = bm.fit

    def nan_fit(frame, outcome, regs):
        out = real_fit(frame, outcome, regs)
        for term in out.values():
            term["se"] = float("nan")
        return out

    rows, votes = world(seed)
    frames = {
        "candidates": pl.DataFrame(rows, schema=CAND_SCHEMA),
        "municipalities": MUNICIPALITIES,
        "samu_panel": pl.DataFrame(samu_rows(), schema=SAMU_SCHEMA),
    }
    cands, samu = bm.gate.load(lambda name, cols: frames[name].select(cols), half())
    loaded = bm.load_votes(votes_reader(votes), half())
    monkeypatch.setattr(bm, "fit", nan_fit)
    results = bm.build_results(cands, loaded, samu)
    assert results["estimates"]["finite"] is False
    assert results["power"]["mde_share"] == 99


@pytest.mark.parametrize("seed", SEEDS)
def test_no_health_claims_in_treated_baseline_gives_mde_99(seed):
    # nobody claims health: the baseline is 0, and `mde_share` is 99 whatever the standard error
    rows, votes = world(seed)
    rows = [{**r, "nm_urna_candidato": PLAIN_NAME} for r in rows]
    frames = {
        "candidates": pl.DataFrame(rows, schema=CAND_SCHEMA),
        "municipalities": MUNICIPALITIES,
        "samu_panel": pl.DataFrame(samu_rows(), schema=SAMU_SCHEMA),
    }
    cands, samu = bm.gate.load(lambda name, cols: frames[name].select(cols), half())
    results = bm.build_results(cands, bm.load_votes(votes_reader(votes), half()), samu)
    assert results["power"]["baseline_share_health"] == 0
    assert results["power"]["mde_share"] == 99


@pytest.mark.parametrize("seed", SEEDS)
def test_restrict_drops_rows_outside_and_no_name_is_written(seed, tmp_path):
    df = pl.DataFrame(
        {"cd_ibge": [ibge(1), OUTSIDER], "x": [1, 2]}, schema={"cd_ibge": pl.Utf8, "x": pl.Int64}
    )
    assert restrict(df, half())["cd_ibge"].to_list() == [ibge(1)]

    results, rows = run(seed)
    # the outsider's ten health candidacies per cycle change nothing (it is dropped on load)
    assert results["sample"]["early_left_out"] == 1
    assert results["sample"]["n_clusters"] == 30
    summary = bm.summarize(results)
    bm.write_results(tmp_path, summary, results)
    text = (
        (tmp_path / "results.json").read_text(encoding="utf-8")
        + (tmp_path / "summary.md").read_text(encoding="utf-8")
    ).upper()
    names = {r["nm_urna_candidato"] for r in rows}
    assert names == set(NAMES)
    assert not any(name.upper() in text for name in names)
    assert "Nothing on the exploration half is a finding." in summary
    assert "neighbour's base" in summary
    assert "public claim" in summary
    assert "2012" in summary


def test_votes_are_summed_over_zones_and_other_rows_are_dropped():
    key = {"ano_eleicao": 2012, "cd_eleicao": 1, "sg_ue": tse(1), "sq_candidato": "7"}

    def read_votes(year, columns):
        if year != 2012:
            typed = {"nr_turno": pl.Int32, "qt_votos_nominais": pl.Int64}
            return pl.DataFrame(schema={c: typed.get(c, pl.Utf8) for c in columns})
        rows = [
            {**key, "cd_cargo": "13", "nr_turno": 1, "qt_votos_nominais": 10},
            {**key, "cd_cargo": "13", "nr_turno": 1, "qt_votos_nominais": 5},  # second zone
            {**key, "cd_cargo": "13", "nr_turno": 2, "qt_votos_nominais": 1000},  # round 2
            {**key, "cd_cargo": "11", "nr_turno": 1, "qt_votos_nominais": 1000},  # mayor
            {
                **key,
                "sg_ue": OUTSIDER_TSE,
                "cd_cargo": "13",
                "nr_turno": 1,
                "qt_votos_nominais": 99,
            },
        ]
        frame = pl.DataFrame(
            [{**r, "cd_ibge": ibge(1) if r["sg_ue"] == tse(1) else OUTSIDER} for r in rows]
        )
        return frame.select(columns)

    votes = bm.load_votes(read_votes, half())
    assert votes.height == 1
    assert votes["votes"].to_list() == [15]


@pytest.mark.parametrize("seed", SEEDS)
def test_event_keys_are_all_there_and_empty_without_a_treated_row(seed):
    rng = random.Random(seed)
    rows = [
        {
            "cd_ibge": t,
            "cycle": c,
            "stack": 2016,
            "treated": int(t == "T"),
            "e": c - 2016,
            "share_health": rng.random(),
            "ev_m12": 0,
            "ev_m8": 0,
            "ev_0": int(t == "T" and c == 2016),
            "ev_4": 0,
        }
        for t in ("T", "C1", "C2", "C3")
        for c in (2012, 2016)
    ]
    frame = pl.DataFrame(rows)
    out = bm.event(frame, "share_health")
    assert set(out) == {"e_m12", "e_m8", "e_0", "e_4"}
    assert out["e_m12"] == {} and out["e_m8"] == {} and out["e_4"] == {}
    assert set(out["e_0"]) == {"coef", "se", "p"}
    assert bm.finite_all({"event": {"share_health": out}}) is True  # empty mappings are fine


def test_outcomes_by_hand():
    rows = pl.DataFrame(
        {
            "cd_ibge": ["A"] * 4 + ["B"] * 2,
            "cycle": [2008] * 4 + [2008] * 2,
            "health": [True, True, False, False, False, False],
            "other": [False, False, True, False, False, False],
            "votes": [30.0, 10.0, 40.0, 20.0, 0.0, 0.0],
        }
    )
    out = {r["cd_ibge"]: r for r in bm.outcomes(rows).iter_rows(named=True)}
    a = out["A"]
    assert a["share_health"] == 0.5 and a["share_other"] == 0.25 and a["diff"] == 0.25
    assert a["vote_health"] == pytest.approx(0.4) and a["vote_other"] == pytest.approx(0.4)
    assert a["vote_diff"] == pytest.approx(0)
    b = out["B"]  # no votes: the vote shares are 0
    assert b["vote_health"] == 0 and b["vote_other"] == 0 and b["vote_diff"] == 0
    assert math.isfinite(b["share_health"])


def test_the_script_follows_the_explore_rules():
    source = (REPO / "explore" / "0021_brokers_main.py").read_text(encoding="utf-8")
    assert "national=True" in source
    assert "restrict(" in source
    assert "pf.feols" in source
    assert "CRV1" in source
    for word in ("HEALTH_WORDS = (", "OTHER_WORDS = (", "fepois"):
        assert word not in source
