import importlib.util
import json
import math
import random
import statistics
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
SPEC = importlib.util.spec_from_file_location("smoke_gate", REPO / "explore" / "0023_smoke_gate.py")
sg = importlib.util.module_from_spec(SPEC)
sys.modules["smoke_gate"] = sg
SPEC.loader.exec_module(sg)

GREEN = "Combater o desmatamento e proteger o meio ambiente"
PLAIN = "Construir escolas novas no bairro"
GREEN_2 = "Ampliar a energia solar e a coleta seletiva"

# Made-up towns: S1..S6 are the analysis towns, in order of smoke.
S1, S2, S3, S4, S5, S6, FIRE, NOAOD, OUT = (f"41001{n:02d}" for n in (3, 4, 5, 6, 7, 8, 9, 10, 11))
AMAZON = ["1500107"]
NON_AMAZON = [S1, S2, S3, S4, S5, S6, FIRE, NOAOD]
AOD = {S1: 0.1, S2: 0.2, S3: 0.3, S4: 0.4, S5: 0.5, S6: 0.6}
BASE = {S1: 1.0, S2: 2.0, S3: 3.0, S4: 4.0, S5: 5.0, S6: None}


class RecordingStore(MemoryStore):
    """Remembers every path it is asked for."""

    def __init__(self) -> None:
        super().__init__()
        self.asked: list[str] = []

    def exists(self, path):
        self.asked.append(path)
        return super().exists(path)

    def read_bytes(self, path):
        self.asked.append(path)
        return super().read_bytes(path)

    def download(self, path, local_file):
        self.asked.append(path)
        super().download(path, local_file)


def lists_store(cls=MemoryStore):
    store = cls()
    for path, codes in ((EXPLORE_LIST, AMAZON), (EXPLORE_LIST_NON_AMAZON, NON_AMAZON)):
        store.create(path, ("code_ibge\n" + "".join(f"{c}\n" for c in codes)).encode("utf-8"))
    return store


def half():
    return exploration_municipalities(lists_store(), national=True)


# (year, town, candidacy, status, segments)
def candidacy_rows() -> list[tuple]:
    t = "text"
    return [
        # 2020: a green share of 1.0 is the 75th percentile (hand: 16 shares, 9 zeros)
        (2020, S1, "a1", t, [GREEN]),
        (2020, S1, "a2", t, [PLAIN, PLAIN]),
        (2020, S2, "b1", t, [GREEN_2]),
        (2020, S2, "b2", t, [PLAIN]),
        (2020, S3, "c1", t, [GREEN, PLAIN, PLAIN, PLAIN]),  # share 0.25
        (2020, S3, "c2", t, [PLAIN]),
        (2020, S4, "d1", t, [GREEN]),
        (2020, S4, "d2", t, [GREEN]),
        (2020, S4, "d3", "no_text", []),
        (2020, S5, "e1", t, [PLAIN]),
        (2020, S5, "e2", t, [PLAIN]),
        (2020, S5, "e3", "unreadable", []),
        (2020, S5, "e4", "no_pdf", []),
        (2020, S6, "f1", t, [PLAIN, GREEN]),  # share 0.5
        (2020, S6, "f2", t, [PLAIN]),
        (2020, FIRE, "l1", t, [GREEN]),
        (2020, FIRE, "l2", t, [PLAIN]),
        (2020, NOAOD, "m1", t, [PLAIN]),
        (2020, NOAOD, "m2", t, [PLAIN]),
        (2020, OUT, "o1", t, [GREEN]),
        # 2024
        (2024, S1, "A1", t, [GREEN]),
        (2024, S1, "A2", t, [PLAIN]),
        (2024, S2, "B1", t, [GREEN_2, PLAIN][:1]),
        (2024, S2, "B2", t, [PLAIN]),
        (2024, S3, "C1", t, [GREEN, PLAIN]),  # share 0.5: green by `any`, not by `share`
        (2024, S3, "C2", t, [PLAIN]),
        (2024, S4, "D1", t, [GREEN]),
        (2024, S4, "D2", t, [GREEN]),
        (2024, S4, "D3", "no_text", []),
        (2024, S5, "E1", t, [PLAIN]),  # the only candidacy of the town: no race
        (2024, S6, "F1", t, [GREEN]),
        (2024, S6, "F2", t, [PLAIN]),
        (2024, FIRE, "L1", t, [GREEN]),
        (2024, FIRE, "L2", t, [PLAIN]),
        (2024, NOAOD, "M1", t, [GREEN]),
        (2024, NOAOD, "M2", t, [PLAIN]),
        (2024, OUT, "O1", t, [GREEN]),
        (2024, OUT, "O2", t, [PLAIN]),
    ]


# (town, candidacy, votes, zone-level rows): the votes of a candidacy are split over zones
def vote_rows() -> list[dict]:
    def row(town, sq, votes, turno=1, tipo=2, cargo="11"):
        return {
            "cd_tipo_eleicao": tipo,
            "cd_cargo": cargo,
            "nr_turno": turno,
            "cd_ibge": town,
            "sq_candidato": sq,
            "qt_votos_nominais_validos": votes,
        }

    return [
        row(S1, "a1", 40),  # a1 has 60 votes over two zones
        row(S1, "a1", 20),
        row(S1, "a2", 40),
        row(S1, "a2", 500, turno=2),  # round 2: dropped
        row(S2, "b1", 30),
        row(S2, "b2", 70),
        row(S2, "b1", 900, tipo=3),  # supplementary election: dropped
        row(S2, "b2", 800, cargo="13"),  # council: dropped
        row(S3, "c1", 50),
        row(S3, "c2", 50),
        row(S4, "d1", 50),
        row(S4, "d2", 50),
        row(S4, "d3", 0),
        row(S5, "e1", 10),
        row(S5, "e2", 90),
        row(S6, "f1", 10),
        row(S6, "f2", 90),
        row(FIRE, "l1", 25),
        row(FIRE, "l2", 75),
        row(NOAOD, "m1", 0),
        row(NOAOD, "m2", 100),
        row(OUT, "o1", 99),
        row(OUT, "o2", 1),
    ]


VOTE_SCHEMA = {
    "cd_tipo_eleicao": pl.Int32,
    "cd_cargo": pl.Utf8,
    "nr_turno": pl.Int32,
    "cd_ibge": pl.Utf8,
    "sq_candidato": pl.Utf8,
    "qt_votos_nominais_validos": pl.Int64,
}


def smoke_rows() -> list[dict]:
    rows = [
        {"cd_ibge": t, "aod_diff": AOD[t], "aod_diff_base": BASE[t], "local_fire": False}
        for t in AOD
    ]
    rows.append({"cd_ibge": FIRE, "aod_diff": 0.9, "aod_diff_base": 9.0, "local_fire": True})
    rows.append({"cd_ibge": NOAOD, "aod_diff": None, "aod_diff_base": 7.0, "local_fire": False})
    rows.append({"cd_ibge": OUT, "aod_diff": 0.0, "aod_diff_base": 0.0, "local_fire": False})
    return rows


SMOKE_SCHEMA = {
    "cd_ibge": pl.Utf8,
    "aod_diff": pl.Float64,
    "aod_diff_base": pl.Float64,
    "local_fire": pl.Boolean,
}


def frames(cands=None, votes=None, smoke=None) -> dict[str, pl.DataFrame]:
    cands = candidacy_rows() if cands is None else cands
    out = {
        "candidacies": pl.DataFrame(
            [
                {"year": y, "cd_ibge": t, "sq_candidato": sq, "status": st}
                for y, t, sq, st, _ in cands
            ],
            schema={
                "year": pl.Int32,
                "cd_ibge": pl.Utf8,
                "sq_candidato": pl.Utf8,
                "status": pl.Utf8,
            },
        ),
        "smoke": pl.DataFrame(smoke or smoke_rows(), schema=SMOKE_SCHEMA),
        "votes_2020": pl.DataFrame(vote_rows() if votes is None else votes, schema=VOTE_SCHEMA),
    }
    for year in (2020, 2024):
        out[f"segments_{year}"] = pl.DataFrame(
            [
                {"cd_ibge": t, "sq_candidato": sq, "text": text}
                for y, t, sq, _, segs in cands
                if y == year
                for text in segs
            ],
            schema={"cd_ibge": pl.Utf8, "sq_candidato": pl.Utf8, "text": pl.Utf8},
        )
    return out


def restricted(tables: dict[str, pl.DataFrame]) -> dict[str, pl.DataFrame]:
    return {k: restrict(v, half()) for k, v in tables.items()}


def results(tables=None) -> dict:
    return sg.build_results(restricted(frames() if tables is None else tables))


def test_every_key_is_there_and_nested():
    r = results()
    assert set(r) == {"k1", "counts", "k2", "k3"}
    assert set(r["k1"]) == {"races", "races_one_green", "races_one_green_any", "races_by_green"}
    assert set(r["k1"]["races_by_green"]) == {"0", "1", "2plus"}
    assert set(r["counts"]) == {
        "candidacies",
        "green_share",
        "green_any",
        "cutoff",
        "towns_exploration",
        "towns_local_fire",
        "towns_no_aod",
        "towns_analysis",
    }
    assert set(r["counts"]["candidacies"]) == {"2020", "2024"}
    assert set(r["counts"]["candidacies"]["2020"]) == {"text", "no_text", "unreadable", "no_pdf"}
    assert set(r["counts"]["green_share"]) == {"2020", "2024"}
    assert set(r["counts"]["green_any"]) == {"2020", "2024"}
    assert set(r["k2"]) == {
        "q1",
        "q2",
        "mean_bottom",
        "mean_top",
        "tercile_gap",
        "towns_by_tercile",
        "tercile_gap_base",
    }
    assert set(r["k2"]["towns_by_tercile"]) == {"bottom", "middle", "top"}
    assert set(r["k3"]) == {"races_2020", "sd_d_2020", "n_top", "n_bottom", "mde_pp"}
    json.dumps(r)

    def no_dot(value):
        return not isinstance(value, dict) or all(
            "." not in k and no_dot(v) for k, v in value.items()
        )

    assert no_dot(r)


def test_counts_by_hand():
    c = results()["counts"]
    # 2020 candidacies in the exploration half: 16 with text, one of each other status
    assert c["candidacies"]["2020"] == {"text": 16, "no_text": 1, "unreadable": 1, "no_pdf": 1}
    assert c["candidacies"]["2024"] == {"text": 15, "no_text": 1, "unreadable": 0, "no_pdf": 0}
    # 16 shares: 9 zeros, 0.25, 0.5, and five of 1.0; the 75th percentile (position 11.25) is 1.0
    assert c["cutoff"] == pytest.approx(1.0)
    assert c["green_share"] == {"2020": 5, "2024": 7}  # 2024: A1 B1 D1 D2 F1 L1 M1
    assert c["green_any"] == {"2020": 7, "2024": 8}  # also c1 and f1; also C1
    assert c["towns_exploration"] == 8
    assert c["towns_local_fire"] == 1
    assert c["towns_no_aod"] == 1
    assert c["towns_analysis"] == 6


def test_k1_by_hand():
    k1 = results()["k1"]
    # races: S1 S2 S3 S4 S6 (S5 has one candidacy; FIRE and NOAOD are not analysis towns)
    assert k1["races"] == 5
    assert k1["races_by_green"] == {"0": 1, "1": 3, "2plus": 1}  # S3 | S1 S2 S6 | S4
    assert k1["races_one_green"] == 3
    assert k1["races_one_green_any"] == 4  # S3 has one by `any` and none by `share`


def test_k2_by_hand():
    k2 = results()["k2"]
    assert k2["q1"] == pytest.approx(0.2 + 0.1 * 2 / 3)
    assert k2["q2"] == pytest.approx(0.4 + 0.1 / 3)
    assert k2["towns_by_tercile"] == {"bottom": 2, "middle": 2, "top": 2}
    assert k2["mean_bottom"] == pytest.approx(0.15)
    assert k2["mean_top"] == pytest.approx(0.55)
    assert k2["tercile_gap"] == pytest.approx(0.40)
    # base: five towns with it (1..5): q1 = 2.333, q2 = 3.667; bottom 1 and 2, top 4 and 5
    assert k2["tercile_gap_base"] == pytest.approx(4.5 - 1.5)


def test_k3_by_hand():
    k3 = results()["k3"]
    # races with one green candidacy: S1 (60 vs 40), S2 (30 vs 70), FIRE (25 vs 75).
    # Round 2, supplementary and council rows are dropped; zones are summed.
    d = [60 - 40, 30 - 70, 25 - 75]
    assert k3["races_2020"] == 3
    assert k3["sd_d_2020"] == pytest.approx(statistics.stdev(d))
    # one-green 2024 races: S1, S2 (bottom), S6 (top)
    assert k3["n_bottom"] == 2
    assert k3["n_top"] == 1
    assert k3["mde_pp"] == 100.0


def test_mde_formula_with_enough_races():
    cands = candidacy_rows() + [
        (2024, S5, "E2", "text", [GREEN]),  # S5 becomes a one-green race in the top tercile
    ]
    k3 = results(frames(cands))["k3"]
    assert (k3["n_top"], k3["n_bottom"]) == (2, 2)
    expected = 2.8 * statistics.stdev([20, -40, -50]) * math.sqrt(1 / 2 + 1 / 2)
    assert k3["mde_pp"] == pytest.approx(expected)


def test_mde_is_100_when_no_race_is_in_the_top_tercile():
    cands = [c for c in candidacy_rows() if not (c[0] == 2024 and c[1] in (S5, S6))]
    k3 = results(frames(cands))["k3"]
    assert k3["n_top"] == 0
    assert k3["mde_pp"] == 100.0
    # the other two rules' inputs stay finite
    r = results(frames(cands))
    assert math.isfinite(r["k2"]["tercile_gap"])


def test_mde_is_100_with_fewer_than_two_2020_races():
    cands = candidacy_rows() + [(2024, S5, "E2", "text", [GREEN])]
    votes = [v for v in vote_rows() if v["cd_ibge"] in (S1,)]
    k3 = results(frames(cands, votes))["k3"]
    assert k3["races_2020"] == 1
    assert k3["sd_d_2020"] == 0.0
    assert k3["mde_pp"] == 100.0


def test_a_candidacy_missing_from_the_candidacy_table_is_not_green():
    green = {(S1, "a1")}
    votes = pl.DataFrame(
        [
            {
                "cd_tipo_eleicao": 2,
                "cd_cargo": "11",
                "nr_turno": 1,
                "cd_ibge": S1,
                "sq_candidato": sq,
                "qt_votos_nominais_validos": n,
            }
            for sq, n in (("a1", 50), ("zz", 30), ("yy", 20))
        ],
        schema=VOTE_SCHEMA,
    )
    assert sg._race_spread(votes, green) == [pytest.approx(50 - 25)]
    assert sg._race_spread(votes, set()) == []
    only_one = votes.filter(pl.col("sq_candidato") == "a1")
    assert sg._race_spread(only_one, green) == []


def test_restrict_drops_other_towns_from_every_table():
    tables = frames()
    for name, frame in tables.items():
        assert OUT in frame["cd_ibge"].to_list(), name
    kept = restricted(tables)
    for name, frame in kept.items():
        assert OUT not in frame["cd_ibge"].to_list(), name
        assert frame.height < tables[name].height, name
    r = sg.build_results(kept)
    assert r["counts"]["towns_exploration"] == 8
    assert r["counts"]["candidacies"]["2020"]["text"] == 16


def write_inputs(store: MemoryStore, manifests: Path, tables: dict[str, pl.DataFrame]) -> None:
    layout = {
        "platform_segments": {
            "candidacies": "data/derived/platform_segments/h/candidacies.parquet",
            "segments_2020": "data/derived/platform_segments/h/segments_2020.parquet",
            "segments_2024": "data/derived/platform_segments/h/segments_2024.parquet",
        },
        "smoke_exposure": {"smoke": "data/derived/smoke_exposure/h/smoke_exposure.parquet"},
        "tse_results": {"votes_2020": "data/derived/tse_results/h/candidate_votes_2020.parquet"},
    }
    extra = {
        "tse_results": [
            "data/derived/tse_results/h/candidate_votes_2024.parquet",
            "data/derived/tse_results/h/turnout_2020.parquet",
            "sealed/data/derived/tse_results/h/candidate_votes_2020.parquet",
        ],
        "platform_segments": ["data/derived/platform_segments/h/quality.json"],
    }
    for manifest, files in layout.items():
        paths = [*files.values(), *extra.get(manifest, [])]
        (manifests / f"{manifest}.json").write_text(
            json.dumps({"files": [{"path": p} for p in paths]}), encoding="utf-8"
        )
        for name, path in files.items():
            local = manifests / f"{name}.tmp.parquet"
            tables[name].write_parquet(local)
            store.create(path, local.read_bytes())
            local.unlink()


def run_from_store(tmp_path: Path, tables: dict[str, pl.DataFrame]):
    store = lists_store(RecordingStore)
    manifests = tmp_path / "manifests"
    manifests.mkdir()
    workdir = tmp_path / "work"
    workdir.mkdir()
    write_inputs(store, manifests, tables)
    store.asked.clear()
    loaded = sg.load(store, workdir, manifests)
    return store, loaded


def test_load_reads_from_the_store_restricts_and_never_asks_for_2024_votes(tmp_path):
    store, loaded = run_from_store(tmp_path, frames())
    for name, frame in loaded.items():
        assert OUT not in frame["cd_ibge"].to_list(), name
    assert sg.build_results(loaded) == results()
    votes_paths = sorted({p for p in store.asked if "tse_results" in p})
    assert votes_paths == ["data/derived/tse_results/h/candidate_votes_2020.parquet"]
    assert not any("2024" in p for p in votes_paths)
    assert not any(p.startswith("sealed/") for p in store.asked)


def test_no_segment_text_in_the_outputs(tmp_path):
    r = results()
    summary = sg.summarize(r)
    sg.write_results(tmp_path, summary, r)
    text = (tmp_path / "results.json").read_text(encoding="utf-8") + (
        tmp_path / "summary.md"
    ).read_text(encoding="utf-8")
    for segment in (GREEN, PLAIN, GREEN_2):
        assert segment not in text
    for sq in ("a1", "b2", "A1", "D3"):
        assert f'"{sq}"' not in text
    assert "registered 2024 candidacies" in summary
    for number in (r["k1"]["races_one_green"], r["k3"]["mde_pp"]):
        assert str(number) in summary or f"{number:.3f}" in summary


def test_the_script_is_national_and_fits_no_model():
    source = (REPO / "explore" / "0023_smoke_gate.py").read_text(encoding="utf-8")
    assert "national=True" in source
    assert source.count("restrict(") >= 1
    for word in ("pyfixest", "feols", "fepois", "statsmodels", "candidate_votes_2024"):
        assert word not in source


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_random_races_match_a_brute_force_spread(seed):
    rng = random.Random(seed)
    rows, green = [], set()
    expected = []
    for i in range(30):
        town = f"{4200000 + i}"
        n = rng.randint(1, 4)
        votes = [rng.randint(0, 50) for _ in range(n)]
        flags = [rng.random() < 0.3 for _ in range(n)]
        for j, (v, f) in enumerate(zip(votes, flags, strict=True)):
            sq = f"s{j}"
            # a candidacy's votes are split over two zones
            for part in (v // 2, v - v // 2):
                rows.append(
                    {
                        "cd_tipo_eleicao": 2,
                        "cd_cargo": "11",
                        "nr_turno": 1,
                        "cd_ibge": town,
                        "sq_candidato": sq,
                        "qt_votos_nominais_validos": part,
                    }
                )
            if f:
                green.add((town, sq))
        if n >= 2 and all(v > 0 for v in votes) and sum(flags) == 1:
            total = sum(votes)
            g = flags.index(True)
            others = [100 * v / total for k, v in enumerate(votes) if k != g]
            expected.append(100 * votes[g] / total - sum(others) / len(others))
    got = sg._race_spread(pl.DataFrame(rows, schema=VOTE_SCHEMA), green)
    assert sorted(got) == pytest.approx(sorted(expected))


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_random_terciles_match_a_brute_force_gap(seed):
    rng = random.Random(seed)
    values = [rng.random() for _ in range(rng.randint(6, 40))]
    gap = sg._gap(pl.DataFrame({"x": values}), "x")
    ordered = sorted(values)
    pos1, pos2 = (len(values) - 1) / 3, 2 * (len(values) - 1) / 3
    q1 = ordered[int(pos1)] + (pos1 % 1) * (ordered[int(pos1) + 1] - ordered[int(pos1)])
    q2 = ordered[int(pos2)] + (pos2 % 1) * (ordered[int(pos2) + 1] - ordered[int(pos2)])
    bottom = [v for v in values if v <= q1]
    top = [v for v in values if v > q2]
    assert gap["q1"] == pytest.approx(q1)
    assert gap["q2"] == pytest.approx(q2)
    assert gap["gap"] == pytest.approx(sum(top) / len(top) - sum(bottom) / len(bottom))
    assert gap["n_bottom"] + gap["n_middle"] + gap["n_top"] == len(values)
