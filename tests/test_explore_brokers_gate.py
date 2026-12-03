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
from terrain.servicenames import HEALTH_WORDS, OTHER_WORDS
from terrain.storage import MemoryStore

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "brokers_gate", REPO / "explore" / "0021_brokers_gate.py"
)
bg = importlib.util.module_from_spec(SPEC)
sys.modules["brokers_gate"] = bg
SPEC.loader.exec_module(bg)

CAND_SCHEMA = {
    "ano_eleicao": pl.Int64,
    "cd_eleicao": pl.Int64,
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

# Made-up towns and their TSE codes (leading zero kept).
A, B, C, D, E, F, G = (f"41001{n:02d}" for n in (3, 4, 5, 6, 7, 8, 9))
TSE = {A: "01001", B: "01002", C: "01003", D: "01004", E: "01005", F: "01006", G: "01007"}
OUTSIDER = "4199999"  # in neither exploration list
OUTSIDER_TSE = "09999"
AMAZON = ["1500107"]
NON_AMAZON = [A, B, C, D, E, F, G]


def store_with_both_lists() -> MemoryStore:
    store = MemoryStore()
    for path, codes in ((EXPLORE_LIST, AMAZON), (EXPLORE_LIST_NON_AMAZON, NON_AMAZON)):
        text = "code_ibge\n" + "".join(f"{c}\n" for c in codes)
        store.create(path, text.encode("utf-8"))
    return store


MUNICIPALITIES = pl.DataFrame(
    {
        "cd_ibge": [*NON_AMAZON, OUTSIDER, "1500107"],
        "cd_tse": [*(TSE[t] for t in NON_AMAZON), OUTSIDER_TSE, None],
    },
    schema={"cd_ibge": pl.Utf8, "cd_tse": pl.Utf8},
)


def cand(year, eleicao, cargo, town_tse, sq, name):
    return {
        "ano_eleicao": year,
        "cd_eleicao": eleicao,
        "cd_cargo": str(cargo),
        "sg_ue": town_tse,
        "sq_candidato": sq,
        "nm_urna_candidato": name,
    }


def cands(rows) -> pl.DataFrame:
    return pl.DataFrame(rows, schema=CAND_SCHEMA)


def hand_candidates() -> list[dict]:
    t = TSE
    rows = [
        # 2008, main election 100: 8 councillor rows (7 candidacies: sq 6 is on two rows)
        cand(2008, 100, 13, t[A], "1", "ZE DO POSTO"),  # health, not strict
        cand(2008, 100, 13, t[A], "2", "MARIA DA AMBULÂNCIA"),  # health, strict
        cand(2008, 100, 13, t[A], "3", "JOAO DO TRANSPORTE"),  # other
        cand(2008, 100, 13, t[A], "4", "ANA SILVA"),  # no claim
        cand(2008, 100, 13, t[A], "5", None),  # null name
        cand(2008, 100, 13, t[A], "6", "PEDRO DA SAUDE"),
        cand(2008, 100, 13, t[A], "6", "PEDRO DA SAUDE"),  # repeated row, counted once
        cand(2008, 100, 13, t[B], "7", "LUIZ DA VAN"),  # other
        cand(2008, 100, 11, t[A], "8", "CARLOS DO HOSPITAL"),  # mayor, health strict
        # 2008, supplementary election 101: fewer councillor rows, dropped (mayor row too)
        cand(2008, 101, 13, t[A], "20", "ZE DA AMBULANCIA"),
        cand(2008, 101, 13, t[A], "21", "ZE DA AMBULANCIA"),
        cand(2008, 101, 11, t[A], "22", "ZE DO SAMU"),
        # 2012, main election 200
        cand(2012, 200, 13, t[C], "30", "BIA DO POSTO"),  # health, not strict
        cand(2012, 200, 13, t[C], "31", "TIA DA FARMACIA"),  # health, strict
        cand(2012, 200, 13, t[B], "33", "NADA ESPECIAL"),
        cand(2012, 200, 11, t[C], "32", "MARIA DA AGUA"),  # mayor, other
        # dropped: outside the exploration half, no municipality, out of cycle, other office
        cand(2008, 100, 13, OUTSIDER_TSE, "40", "OUTSIDER DA AMBULANCIA"),
        cand(2008, 100, 13, "99998", "41", "SEM TOWN DA AMBULANCIA"),
        cand(2010, 300, 13, t[A], "42", "ANO FORA DA SAUDE"),
        cand(2008, 100, 7, t[A], "43", "OUTRO CARGO DA SAUDE"),
    ]
    return rows


def panel(town, start, early_from=None, cnes_false=()):
    """20 town-years 2005-2024; one unit from `start` (None: never)."""
    rows = []
    for year in range(2005, 2025):
        n = 1 if start is not None and year >= start else 0
        if early_from is not None and year >= early_from:
            n = 1
        rows.append(
            {
                "cd_ibge": town,
                "year": year,
                "n_mobile_urgency": n,
                "in_cnes": year not in cnes_false,
            }
        )
    return rows


def hand_panel() -> list[dict]:
    rows = panel(A, None, early_from=2006, cnes_false=(2005,))  # early; one year not in CNES
    rows += panel(B, 2012)
    rows += panel(C, 2014)
    rows += panel(D, 2018)
    rows += panel(E, 2024)
    rows += panel(F, None, cnes_false=range(2005, 2025))  # never; never in CNES
    rows += panel(G, 2021)
    rows += panel(OUTSIDER, 2012)
    return rows


def samu(rows) -> pl.DataFrame:
    return pl.DataFrame(rows, schema=SAMU_SCHEMA)


def reader(candidates: pl.DataFrame, samu_panel: pl.DataFrame):
    frames = {
        "candidates": candidates,
        "municipalities": MUNICIPALITIES,
        "samu_panel": samu_panel,
    }

    def read(name, columns):
        return frames[name].select(columns)

    return read


def half():
    return exploration_municipalities(store_with_both_lists(), national=True)


def hand_results() -> dict:
    c, s = bg.load(reader(cands(hand_candidates()), samu(hand_panel())), half())
    return bg.build_results(c, s)


def test_every_key_is_there_and_nested():
    results = hand_results()
    assert set(results) == {"k1", "counts", "k3", "k4"}
    assert set(results["k1"]) == {
        "health_by_cycle",
        "health_strict_by_cycle",
        "other_by_cycle",
        "service_by_cycle",
        "min_health_2008_2024",
        "min_service_2008_2024",
    }
    assert set(results["counts"]) == {"council", "mayor", "words", "towns", "towns_with_health"}
    assert set(results["k3"]) == {"town_years", "covered", "coverage_share"}
    assert set(results["k4"]) == {
        "towns_early",
        "towns_first_2012_2023",
        "towns_first_2013_2023",
        "towns_first_2024",
        "towns_never",
        "cohort_2016",
        "cohort_2020",
        "cohort_2024",
    }
    cycles = {str(c) for c in range(2000, 2028, 4)}
    assert set(results["k1"]["health_by_cycle"]) == cycles
    assert set(results["counts"]["council"]) == cycles
    assert set(results["counts"]["towns_with_health"]) == cycles
    assert set(results["counts"]["council"]["2008"]) == {
        "candidacies",
        "health",
        "health_strict",
        "other",
    }
    assert set(results["counts"]["words"]) == {
        w.replace(" ", "_") for w in HEALTH_WORDS + OTHER_WORDS
    }
    json.dumps(results)  # serialisable


def no_dotted_key(value) -> bool:
    if not isinstance(value, dict):
        return True
    return all("." not in str(k) and no_dotted_key(v) for k, v in value.items())


def test_k1_and_counts_by_hand():
    r = hand_results()
    k1 = r["k1"]
    # 2008: council health sq 1, 2, 6 (3) + mayor sq 8 (1); strict without sq 1; other sq 3, 7
    assert k1["health_by_cycle"]["2008"] == 4
    assert k1["health_strict_by_cycle"]["2008"] == 3
    assert k1["other_by_cycle"]["2008"] == 2
    assert k1["service_by_cycle"]["2008"] == 6
    # 2012: council health sq 30, 31; strict only sq 31; mayor other sq 32
    assert k1["health_by_cycle"]["2012"] == 2
    assert k1["health_strict_by_cycle"]["2012"] == 1
    assert k1["other_by_cycle"]["2012"] == 1
    assert k1["service_by_cycle"]["2012"] == 3
    for cycle in ("2000", "2004", "2016", "2020", "2024"):
        assert k1["health_by_cycle"][cycle] == 0
        assert k1["service_by_cycle"][cycle] == 0
    assert k1["min_health_2008_2024"] == 0  # 2016 is empty
    assert k1["min_service_2008_2024"] == 0

    council, mayor = r["counts"]["council"], r["counts"]["mayor"]
    # 2008 councillors: sq 1 to 7 once each (the repeated row counts once) = 7
    assert council["2008"] == {"candidacies": 7, "health": 3, "health_strict": 2, "other": 2}
    assert mayor["2008"] == {"candidacies": 1, "health": 1, "health_strict": 1, "other": 0}
    assert council["2012"] == {"candidacies": 3, "health": 2, "health_strict": 1, "other": 0}
    assert mayor["2012"] == {"candidacies": 1, "health": 0, "health_strict": 0, "other": 1}
    assert council["2000"] == {"candidacies": 0, "health": 0, "health_strict": 0, "other": 0}

    words = r["counts"]["words"]
    assert words["POSTO"] == 2
    assert words["AMBULANCIA"] == 1  # the supplementary election's rows are not counted
    assert words["SAUDE"] == 1  # the out-of-cycle and other-office rows are not counted
    assert words["HOSPITAL"] == 1
    assert words["FARMACIA"] == 1
    assert words["SAMU"] == 0
    assert words["TRANSPORTE"] == 1
    assert words["VAN"] == 1
    assert words["AGUA"] == 1
    assert words["CAMINHAO_PIPA"] == 0
    assert sum(words.values()) == 9

    assert r["counts"]["towns"] == 3  # A, B and C
    assert r["counts"]["towns_with_health"]["2008"] == 1  # A
    assert r["counts"]["towns_with_health"]["2012"] == 1  # C
    assert r["counts"]["towns_with_health"]["2016"] == 0


def test_min_is_over_2008_to_2024_and_zero_cycles_count():
    rows = [cand(y, y, 13, TSE[A], "1", "ZE DA SAUDE") for y in (2000, 2004)]
    rows += [cand(y, y, 13, TSE[A], str(i), "ZE DA SAUDE") for y in (2008, 2012) for i in (1, 2)]
    rows += [cand(y, y, 13, TSE[A], "1", "ZE DA SAUDE") for y in (2016, 2020, 2024)]
    c, s = bg.load(reader(cands(rows), samu(panel(A, None))), half())
    k1 = bg.build_results(c, s)["k1"]
    assert k1["health_by_cycle"]["2008"] == 2
    # 2000 and 2004 are outside the window of the minimum
    assert k1["min_health_2008_2024"] == 1
    assert k1["min_service_2008_2024"] == 1
    c, s = bg.load(reader(cands(rows[2:]), samu(panel(A, None))), half())
    assert bg.build_results(c, s)["k1"]["min_health_2008_2024"] == 1
    c, s = bg.load(reader(cands(rows[:-1]), samu(panel(A, None))), half())
    assert bg.build_results(c, s)["k1"]["min_health_2008_2024"] == 0  # 2024 is empty


def test_main_election_is_the_one_with_most_councillors_smallest_on_a_tie():
    t = TSE[A]
    tie = [cand(2008, 102, 13, t, "1", "X DA SAUDE"), cand(2008, 101, 13, t, "2", "Y DO POSTO")]
    kept = bg.candidacies(cands(tie).with_columns(cd_ibge=pl.lit(A)))
    assert kept["cd_eleicao"].to_list() == [101]
    # a mayor-only election never wins a year, and a year with no councillors has no main election
    mayors = [cand(2012, 5, 11, t, "1", "X DA SAUDE")]
    assert bg.candidacies(cands(mayors).with_columns(cd_ibge=pl.lit(A))).height == 0


def test_k3_coverage_by_hand():
    k3 = hand_results()["k3"]
    # 7 exploration towns x 20 years; F has no year in CNES and A misses 2005
    assert k3["town_years"] == 140
    assert k3["covered"] == 140 - 20 - 1
    assert k3["coverage_share"] == pytest.approx(119 / 140)


def test_k3_share_is_zero_without_towns():
    c, s = bg.load(reader(cands([]), samu([])), half())
    k3 = bg.build_results(c, s)["k3"]
    assert k3 == {"town_years": 0, "covered": 0, "coverage_share": 0}


def test_k4_cohorts_by_hand():
    k4 = hand_results()["k4"]
    assert k4["towns_early"] == 1  # A
    assert k4["towns_first_2012_2023"] == 4  # B 2012, C 2014, D 2018, G 2021
    assert k4["towns_first_2013_2023"] == 3
    assert k4["towns_first_2024"] == 1  # E
    assert k4["towns_never"] == 1  # F
    assert k4["cohort_2016"] == 2  # B and C
    assert k4["cohort_2020"] == 1  # D
    assert k4["cohort_2024"] == 1  # G


def test_an_early_town_is_not_counted_as_first_treated_in_2024():
    rows = panel(A, 2024, early_from=2011)
    c, s = bg.load(reader(cands([]), samu(rows)), half())
    k4 = bg.build_results(c, s)["k4"]
    assert k4["towns_early"] == 1
    assert k4["towns_first_2024"] == 0
    assert k4["towns_first_2012_2023"] == 0


def test_restrict_drops_a_municipality_outside_both_lists():
    outsider = cand(2008, 100, 13, OUTSIDER_TSE, "9", "ZE DA AMBULANCIA")
    inside = cand(2008, 100, 13, TSE[A], "1", "ZE DA AMBULANCIA")
    df = pl.DataFrame(
        {"cd_ibge": [A, OUTSIDER], "x": [1, 2]}, schema={"cd_ibge": pl.Utf8, "x": pl.Int64}
    )
    assert restrict(df, half())["cd_ibge"].to_list() == [A]

    panel_rows = panel(A, 2014) + panel(OUTSIDER, 2012)
    c, s = bg.load(reader(cands([inside, outsider]), samu(panel_rows)), half())
    assert c["cd_ibge"].unique().to_list() == [A]
    assert c.height == 1
    assert s["cd_ibge"].unique().to_list() == [A]
    assert s.height == 20
    results = bg.build_results(c, s)
    assert results["k1"]["health_by_cycle"]["2008"] == 1
    assert results["counts"]["towns"] == 1
    assert results["k3"]["town_years"] == 20
    assert results["k4"]["towns_first_2012_2023"] == 1


def test_no_ballot_name_and_no_dotted_key_in_the_outputs(tmp_path):
    results = hand_results()
    assert no_dotted_key(results)
    summary = bg.summarize(results)
    bg.write_results(tmp_path, summary, results)
    text = (
        (tmp_path / "results.json").read_text(encoding="utf-8")
        + (tmp_path / "summary.md").read_text(encoding="utf-8")
    ).upper()
    names = [r["nm_urna_candidato"] for r in hand_candidates() if r["nm_urna_candidato"]]
    assert names
    assert not any(name.upper() in text for name in names)
    assert "SEM TOWN" not in text
    assert "2012 on" in summary
    assert "CNES" in summary
    assert "coverage" in summary.lower()


POOL = {
    "ZE DO POSTO": ("health", False, False),
    "ANA DA SAUDE": ("health", True, False),
    "LUIZ DA VAN": ("other", False, True),
    "MARIA SILVA": (None, False, False),
    None: (None, False, False),
}


def random_candidates(seed: int) -> list[dict]:
    rng = random.Random(seed)
    rows = []
    for _ in range(rng.randint(40, 120)):
        rows.append(
            cand(
                rng.choice([2004, 2008, 2012, 2016, 2020, 2024]),
                1,
                rng.choice([11, 13]),
                TSE[rng.choice(NON_AMAZON)],
                str(rng.randint(1, 25)),
                rng.choice(list(POOL)),
            )
        )
    return rows


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_random_candidacies_match_a_brute_force_count(seed):
    rows = random_candidates(seed)
    c, _ = bg.load(reader(cands(rows), samu([])), half())
    k1 = bg.build_results(c, samu([]))["k1"]
    # the same key counts once; a repeated key keeps its first row
    first: dict[tuple, dict] = {}
    for r in rows:
        key = (r["ano_eleicao"], r["sg_ue"], r["sq_candidato"], r["cd_cargo"] == "13")
        first.setdefault(key[:3], r)
    # every row is in one election (1) and a year with no councillor row has no main election
    councillor_years = {r["ano_eleicao"] for r in rows if r["cd_cargo"] == "13"}
    for year in (2004, 2008, 2012, 2016, 2020, 2024):
        kept = [r for k, r in first.items() if k[0] == year and year in councillor_years]
        assert k1["health_by_cycle"][str(year)] == sum(
            POOL[r["nm_urna_candidato"]][0] == "health" for r in kept
        )
        assert k1["health_strict_by_cycle"][str(year)] == sum(
            POOL[r["nm_urna_candidato"]][1] for r in kept
        )
        assert k1["other_by_cycle"][str(year)] == sum(POOL[r["nm_urna_candidato"]][2] for r in kept)


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_random_panels_match_a_brute_force_cohort_count(seed):
    rng = random.Random(seed)
    starts = {t: rng.choice([None, 2006, 2011, 2012, 2015, 2019, 2023, 2024]) for t in NON_AMAZON}
    rows = [r for t, s in starts.items() for r in panel(t, s)]
    _, s = bg.load(reader(cands([]), samu(rows)), half())
    k4 = bg.cohorts(s)
    early = [t for t, y in starts.items() if y is not None and y <= 2011]
    rest = [y for t, y in starts.items() if t not in early]
    assert k4["towns_early"] == len(early)
    assert k4["towns_first_2012_2023"] == sum(y is not None and y <= 2023 for y in rest)
    assert k4["towns_first_2013_2023"] == sum(y is not None and 2013 <= y <= 2023 for y in rest)
    assert k4["towns_first_2024"] == sum(y == 2024 for y in rest)
    assert k4["towns_never"] == sum(y is None for y in rest)
    assert k4["cohort_2016"] + k4["cohort_2020"] + k4["cohort_2024"] == k4["towns_first_2012_2023"]


def test_the_script_fits_no_model_and_reads_no_votes():
    source = (REPO / "explore" / "0021_brokers_gate.py").read_text(encoding="utf-8")
    for word in ("pyfixest", "feols", "fepois", "statsmodels", "tse_results", "HEALTH_WORDS = ("):
        assert word not in source
    assert "national=True" in source
    assert source.count("restrict(") >= 2
