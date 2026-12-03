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
    "brokers_main_strict_f1", REPO / "explore" / "0021_brokers_main_strict_f1.py"
)
fk = importlib.util.module_from_spec(SPEC)
sys.modules["brokers_main_strict_f1"] = fk
SPEC.loader.exec_module(fk)
parent = fk.parent

SEEDS = [1, 2, 3, 4, 5]
CYCLES = [2004, 2008, 2012, 2016, 2020, 2024]
EFFECT = -0.2  # two of ten candidacies stop claiming health (not POSTO) after G
TOLERANCE = 0.08  # the noise is +-1 claim in ten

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
HEALTH_NAME, POSTO_NAME, OTHER_NAME, PLAIN_NAME, MAYOR_NAME = (
    "ZE DA AMBULANCIA",
    "MARIA DO POSTO",
    "LUIZ DA VAN",
    "ANA SILVA",
    "PREFEITO DA AMBULANCIA",
)
NAMES = [HEALTH_NAME, POSTO_NAME, OTHER_NAME, PLAIN_NAME, MAYOR_NAME]

OUTSIDER = "4199999"
OUTSIDER_TSE = "99999"


def ibge(n: int) -> str:
    return f"41{n:05d}"


def tse(n: int) -> str:
    return f"{n:05d}"


FIRSTS: dict[int, int | None] = {}
COHORT: dict[int, int | None] = {}
_n = 0
for _first in (2012, 2012, 2013, 2014, 2015, 2013, 2014, 2015):
    _n += 1
    FIRSTS[_n], COHORT[_n] = _first, 2016
for _first in (2016, 2017, 2018, 2019, 2016, 2019):
    _n += 1
    FIRSTS[_n], COHORT[_n] = _first, 2020
for _first in (2020, 2021, 2022, 2023, 2020, 2023):
    _n += 1
    FIRSTS[_n], COHORT[_n] = _first, 2024
for _first in (None,) * 8 + (2024, 2024):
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


def world(seed: int):
    """Ten councillor candidacies per town and cycle: one POSTO, one other, rest health or plain.

    Non-POSTO health claims fall by 2 after cohort G; the POSTO name is always there.
    """
    rng = random.Random(seed)
    base = {n: rng.choice([3, 4, 5]) for n in TOWNS}
    shock = {c: rng.choice([-1, 0, 1]) for c in CYCLES}
    rows, votes = [], []
    for n in TOWNS:
        for c in CYCLES:
            g = COHORT[n]
            fall = 2 if g is not None and c >= g else 0
            noise = rng.choice([-1, 0, 0, 1])
            n_health = max(0, min(6, base[n] - fall + noise + shock[c]))
            names = [HEALTH_NAME] * n_health + [POSTO_NAME, OTHER_NAME]
            names += [PLAIN_NAME] * (10 - len(names))
            for i, name in enumerate(names):
                rows.append(cand(c, 13, tse(n), str(i), name))
                for zone in ("1", "2"):
                    votes.append((c, tse(n), ibge(n), str(i), 5, zone))
            rows.append(cand(c, 11, tse(n), "mayor", MAYOR_NAME))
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


def samu_rows():
    rows = []
    for n, first in FIRSTS.items():
        rows += panel(ibge(n), first)
    return rows + panel(OUTSIDER, 2012)


def loaded(seed: int):
    rows, votes = world(seed)
    frames = {
        "candidates": pl.DataFrame(rows, schema=CAND_SCHEMA),
        "municipalities": MUNICIPALITIES,
        "samu_panel": pl.DataFrame(samu_rows(), schema=SAMU_SCHEMA),
    }
    cands, samu = fk.gate.load(lambda name, cols: frames[name].select(cols), half())
    return cands, fk.load_votes(votes_reader(votes), half()), samu, rows


def dotted_paths(node, prefix=""):
    if not isinstance(node, dict) or not node:
        return {prefix}
    out = set()
    for k, v in node.items():
        out |= dotted_paths(v, f"{prefix}.{k}" if prefix else str(k))
    return out


@pytest.mark.parametrize("seed", SEEDS)
def test_posto_names_are_neither_health_nor_other_by_hand(seed):
    cands, votes, _, _ = loaded(seed)
    rows = fk.claimed_strict(cands, votes)
    assert rows["health"].null_count() == 0
    out = {(r["cd_ibge"], r["cycle"]): r for r in parent.outcomes(rows).iter_rows(named=True)}
    wide = {
        (r["cd_ibge"], r["cycle"]): r
        for r in parent.outcomes(parent.claimed(cands, votes)).iter_rows(named=True)
    }
    # every candidacy has 10 votes (two zones of 5), so vote shares equal candidacy shares
    for key, r in out.items():
        assert r["share_other"] == pytest.approx(0.1)
        assert r["vote_other"] == pytest.approx(0.1)
        assert r["vote_health"] == pytest.approx(r["share_health"])
        # the parent counts the POSTO name too: exactly one more in ten
        assert wide[key]["share_health"] == pytest.approx(r["share_health"] + 0.1)
        assert wide[key]["vote_health"] == pytest.approx(r["vote_health"] + 0.1)


def test_claimed_strict_flags_by_hand():
    names = [HEALTH_NAME, POSTO_NAME, OTHER_NAME, PLAIN_NAME]
    rows = [cand(2012, 13, tse(1), str(i), name) for i, name in enumerate(names)]
    frames = {
        "candidates": pl.DataFrame(rows, schema=CAND_SCHEMA),
        "municipalities": MUNICIPALITIES,
        "samu_panel": pl.DataFrame(samu_rows(), schema=SAMU_SCHEMA),
    }
    cands, _ = fk.gate.load(lambda name, cols: frames[name].select(cols), half())
    votes = pl.DataFrame(
        {
            "ano_eleicao": [2012] * 4,
            "cd_eleicao": [1] * 4,
            "sg_ue": [tse(1)] * 4,
            "sq_candidato": ["0", "1", "2", "3"],
            "votes": [10, 20, 30, 40],
        }
    )
    out = fk.claimed_strict(cands, votes).sort("votes")
    assert out["health"].to_list() == [True, False, False, False]
    assert out["other"].to_list() == [False, False, True, False]
    assert out["votes"].to_list() == [10.0, 20.0, 30.0, 40.0]


@pytest.mark.parametrize("seed", SEEDS)
def test_built_in_fall_is_recovered_and_every_parent_key_is_there(seed):
    cands, votes, samu, _ = loaded(seed)
    results = fk.build_results(cands, votes, samu)
    json.dumps(results)
    base = parent.build_results(cands, votes, samu)
    assert dotted_paths(base) <= dotted_paths(results)
    assert dotted_paths(results) - dotted_paths(base) == {"measure.health_words_excluded"}
    assert results["measure"]["health_words_excluded"] == ["POSTO"]
    assert results["estimates"]["finite"] is True
    att = results["estimates"]["att"]
    assert att["share_health"]["coef"] == pytest.approx(EFFECT, abs=TOLERANCE)
    assert att["diff"]["coef"] == pytest.approx(EFFECT, abs=TOLERANCE)
    assert att["share_other"]["coef"] == pytest.approx(0, abs=1e-6)
    # the baseline leaves the POSTO name out: it is the parent's baseline minus one in ten
    pre, base_pre = results["means"]["pre"], base["means"]["pre"]
    assert pre["share_health"] == pytest.approx(base_pre["share_health"] - 0.1)
    assert results["power"]["baseline_share_health"] == pytest.approx(pre["share_health"])
    # the sample and cells do not depend on the measure
    assert results["sample"] == base["sample"]
    assert results["cells"] == base["cells"]


@pytest.mark.parametrize("seed", SEEDS)
def test_restrict_drops_rows_outside_and_no_name_is_written(seed, tmp_path):
    df = pl.DataFrame(
        {"cd_ibge": [ibge(1), OUTSIDER], "x": [1, 2]}, schema={"cd_ibge": pl.Utf8, "x": pl.Int64}
    )
    assert restrict(df, half())["cd_ibge"].to_list() == [ibge(1)]

    cands, votes, samu, rows = loaded(seed)
    assert OUTSIDER not in cands["cd_ibge"].to_list()
    assert votes["sg_ue"].n_unique() == len(TOWNS)  # the outsider's votes are dropped
    results = fk.build_results(cands, votes, samu)
    assert results["sample"]["n_clusters"] == 30
    summary = fk.summarize(results)
    fk.write_results(tmp_path, summary, results)
    text = (
        (tmp_path / "results.json").read_text(encoding="utf-8")
        + (tmp_path / "summary.md").read_text(encoding="utf-8")
    ).upper()
    assert {r["nm_urna_candidato"] for r in rows} == set(NAMES)
    assert not any(name.upper() in text for name in NAMES)
    assert "names whose health word is POSTO are not counted as health claims" in summary
    assert "Nothing on the exploration half is a finding." in summary
    assert "neighbour's base" in summary


def test_the_script_follows_the_explore_rules():
    source = (REPO / "explore" / "0021_brokers_main_strict_f1.py").read_text(encoding="utf-8")
    assert "national=True" in source
    assert "restrict(" in source
    assert "exploration_municipalities(" in source
    assert "0021_brokers_main.py" in source
    for word in ("HEALTH_WORDS = (", "OTHER_WORDS = (", "fepois"):
        assert word not in source
