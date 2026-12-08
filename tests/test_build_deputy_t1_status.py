"""deputy_t1_status (idea 0047, campaign 0046) on synthetic inputs.

Every town code, name, CPF and vote is made up inside the test; the zip, CSV and parquet
helpers are `test_build_deputy_base_panel`'s (fixed zip timestamps).

The world: towns A and B in Rondônia (RO) and E in Acre (AC).

Legislature 55 (t0 = 2014, t1 = 2018):
- 1 re-elected (2018 status 2, elected by party quotient);
- 2 defeated (2018 status 4, not elected);
- 3 did not run in 2018;
- 4 ran in 2018 in another state (AC): not linked, as the panel;
- 5 sat as a substitute (2014 status 5) and was a suplente again in 2018 (status 5): ran,
  not won;
- 6 ran for governor in 2018 (another office), not for deputy;
- 7 has no CPF at t0: t1 status unknown;
- 8 has no 2014 candidacy: no t0 link;
- 9 registered for 2018 with no vote: did not run.
Legislature 56 (t0 = 2018): 1 (re-elected in 2022) and 11 (a suplente in 2022).
Legislature 57 (t0 = 2022): 12 (re-elected in 2026).
"""

from __future__ import annotations

import io
import json
import random
from pathlib import Path
from typing import Any

import polars as pl
import pytest
import test_build_deputy_base_panel as panel

from terrain.builds import deputy_t1_status as dts
from terrain.builds.deputy_t1_status import BuildError
from terrain.catalog import dataset
from terrain.manifest import MANIFEST_NAME, validate_manifest
from terrain.storage import MemoryStore

DERIVED = "data/derived/deputy_t1_status/"
SEEDS = [0, 1, 2, 3, 4]
cpf, entry, parquet = panel.cpf, panel.entry, panel.parquet

A, B, E = "1100015", "1100023", "1200013"
MUNIS = pl.DataFrame(
    {
        "cd_ibge": [A, B, E],
        "cd_tse": ["00015", "00023", "01120"],
        "uf": ["RO", "RO", "AC"],
        "name_ibge": ["Alfa", "Beta", "Epsilon"],
    }
)
TSE_CODE = dict(zip(MUNIS["cd_ibge"], MUNIS["cd_tse"], strict=True))
UF = dict(zip(MUNIS["cd_ibge"], MUNIS["uf"], strict=True))


def v(town: str, sq: str, votes: int, cargo: str = "6") -> tuple:
    return (UF[town], TSE_CODE[town], cargo, "1", sq, str(votes))


def c(sq: str, full: str, status: str, n: int | None, cargo: str = "6", uf: str = "RO"):
    """(sq, cargo, uf, full name, urn name, party, status, cpf)."""
    return (sq, cargo, uf, full, full.split()[0], "10", status, "" if n is None else cpf(n))


CANDIDATES = {
    2010: [c("S10", "Velho Senador Antigo", "1", 500, cargo="5")],
    2014: [
        c("D1", "Alberto Reeleito Souza", "1", 1),
        c("D2", "Bruno Derrotado Lima", "1", 2),
        c("D3", "Celso Aposentado Reis", "3", 3),
        c("D4", "Diogo Mudou Estado", "1", 4),
        c("D5", "Elias Suplente Moura", "5", 5),
        c("D6", "Fabio Governador Paz", "1", 6),
        c("D7", "Gilda Sem Documento", "1", None),
        c("D9", "Ivo Zero Votos", "1", 9),
        c("X1", "Xavier Outro Nome", "4", 70),
    ],
    2018: [
        c("N1", "Alberto Reeleito Souza", "2", 1),
        c("N2", "Bruno Derrotado Lima", "4", 2),
        c("N4", "Diogo Mudou Estado", "1", 4, uf="AC"),
        c("N5", "Elias Suplente Moura", "5", 5),
        c("G6", "Fabio Governador Paz", "4", 6, cargo="3"),
        c("N9", "Ivo Zero Votos", "-1", 9),
        c("Q11", "Lia Nova Deputada", "1", 11),
    ],
    2022: [
        c("R1", "Alberto Reeleito Souza", "1", 1),
        c("R11", "Lia Nova Deputada", "5", 11),
        c("T12", "Mario Terceiro Mandato", "3", 12),
    ],
    2026: [c("U12", "Mario Terceiro Mandato", "1", 12)],
}
VOTES = {
    2014: [v(A, "D1", 10)],  # never read: no t1 of this build is 2014
    2018: [
        v(A, "N1", 300),
        v(B, "N1", 20),
        v(A, "N2", 100),
        v(E, "N4", 900),
        v(B, "N5", 50),
        v(A, "Q11", 500),
        v(A, "G6", 9999, cargo="3"),  # not a deputy vote
    ],
    2022: [v(A, "R1", 400), v(B, "R11", 70)],
    2026: [v(A, "U12", 800)],
}
CHAMBER_ROWS = [  # uri, nome, nomeCivil
    ("1", "Alberto", "Alberto Reeleito Souza"),
    ("2", "Bruno", "Bruno Derrotado Lima"),
    ("3", "Celso", "Celso Aposentado Reis"),
    ("4", "Diogo", "Diogo Mudou Estado"),
    ("5", "Elias", "Elias Suplente Moura"),
    ("6", "Fabio", "Fabio Governador Paz"),
    ("7", "Gilda", "Gilda Sem Documento"),
    ("8", "Helio", "Helio Nunca Concorreu"),
    ("9", "Ivo", "Ivo Zero Votos"),
    ("11", "Lia", "Lia Nova Deputada"),
    ("12", "Mario", "Mario Terceiro Mandato"),
]
DEPUTIES = {  # legislature -> (deputy id, speeches)
    55: [(1, 4), (2, 3), (3, 1), (4, 2), (5, 1), (6, 2), (7, 1), (8, 1), (9, 1)],
    56: [(1, 5), (11, 2)],
    57: [(12, 3)],
}
FORBIDDEN = [full for *_, full in CHAMBER_ROWS] + [
    cpf(n) for n in (1, 2, 3, 4, 5, 6, 9, 11, 12, 70, 500)
]
EXPECTED = {  # (t0, deputy): (uf, linked_t0, elected_t0, t1_unlinked, ran, won, other)
    (2014, 1): ("RO", True, True, False, True, True, False),
    (2014, 2): ("RO", True, True, False, True, False, False),
    (2014, 3): ("RO", True, True, False, False, False, False),
    (2014, 4): ("RO", True, True, False, False, False, False),
    (2014, 5): ("RO", True, False, False, True, False, False),
    (2014, 6): ("RO", True, True, False, False, False, True),
    (2014, 7): ("RO", True, True, True, None, None, None),
    (2014, 8): (None, False, None, True, None, None, None),
    (2014, 9): ("RO", True, True, False, False, False, False),
    (2018, 1): ("RO", True, True, False, True, True, False),
    (2018, 11): ("RO", True, True, False, True, False, False),
    (2022, 12): ("RO", True, True, False, True, True, False),
}
COLUMNS = ("uf", "linked_t0", "elected_t0", "t1_unlinked", "ran_t1", "won_t1")


class World:
    """Everything staged in a fake store, and the manifests that point to it."""

    def __init__(self, seed: int = 0, **options: Any) -> None:
        self.store = MemoryStore()
        self.rng = random.Random(seed)
        self.options = options
        self.manifests = self.stage()

    def shuffled(self, rows: list) -> list:
        rows = list(rows)
        self.rng.shuffle(rows)
        return rows

    def put(self, dataset_name: str, prefix: str, files: dict[str, bytes]) -> dict[str, Any]:
        entries = []
        for name, blob in files.items():
            self.store.create(prefix + name, blob)
            entries.append(entry(prefix + name, blob))
        return {"dataset": dataset_name, "gcs_prefix": prefix, "files": entries}

    def stage(self) -> dict[str, Any]:
        opts = self.options
        candidates = {y: list(rows) for y, rows in CANDIDATES.items()}
        if opts.get("repeat_candidacy"):
            candidates[2018].append(candidates[2018][0])
        general_files: dict[str, bytes] = {}
        for year, rows in candidates.items():
            general_files[f"consulta_cand_{year}.zip"] = panel.cand_zip(year, self.shuffled(rows))
        for year, rows in VOTES.items():
            general_files[f"votacao_candidato_munzona_{year}.zip"] = panel.votes_zip(
                year, self.shuffled(rows), valid=year >= 2018
            )
        chamber = panel.csv_bytes(
            ["uri", "nome", "nomeCivil"],
            [(f"https://x/api/v2/deputados/{i}", n, f) for i, n, f in self.shuffled(CHAMBER_ROWS)],
            "utf-8",
        )
        speech = [
            self.put(
                f"camara_speeches_{leg}",
                f"data/raw/camara/speeches/leg{leg}/2026-12-07/",
                {
                    "deputies.parquet": parquet(
                        pl.DataFrame(
                            [(i, leg, n) for i, n in self.shuffled(rows)],
                            schema={
                                "deputy_id": pl.Int64,
                                "legislature": pl.Int64,
                                "speeches": pl.Int64,
                            },
                            orient="row",
                        )
                    ),
                    "speeches.parquet": b"never read",
                },
            )
            for leg, rows in DEPUTIES.items()
        ]
        munis = MUNIS
        if opts.get("muni_clash"):
            munis = MUNIS.with_columns(
                pl.when(pl.col("cd_ibge") == B)
                .then(pl.lit(TSE_CODE[A]))
                .otherwise(pl.col("cd_tse"))
                .alias("cd_tse")
            )
        return {
            "general": self.put("tse_general", "data/raw/tse/general/2026-11-16/", general_files),
            "chamber": self.put(
                "camara_deputies",
                "data/raw/camara/deputies/2026-11-19/",
                {"deputados.csv": chamber},
            ),
            "speech": self.shuffled(speech),
            "munis": self.put(
                "municipalities",
                "data/derived/municipalities/abc/",
                {"municipalities.parquet": parquet(munis)},
            ),
        }

    def run(self, tmp_dir: Path) -> dict[str, Any]:
        m = self.manifests
        return dts.build(
            self.store,
            m["general"],
            m["chamber"],
            m["speech"],
            m["munis"],
            derived_root=DERIVED,
            tmp_dir=tmp_dir,
            created_at="2026-12-08",
        )


@pytest.fixture
def work(tmp_path: Path) -> Path:
    path = tmp_path / "work"
    path.mkdir()
    return path


def output(world: World, manifest: dict[str, Any]) -> pl.DataFrame:
    (path,) = [f["path"] for f in manifest["files"]]
    assert path.endswith("/deputy_t1_status.parquet")
    return pl.read_parquet(io.BytesIO(world.store.read_bytes(path)))


def built(work: Path, seed: int = 0, **options: Any):
    world = World(seed, **options)
    return world, world.run(work)


def uploaded(world: World) -> list[str]:
    return [p for p in world.store.list("") if p.startswith(DERIVED)]


def read_profile(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


# --- 1. The status of each case


@pytest.mark.parametrize("seed", SEEDS)
def test_each_case_gets_its_status(work, seed):
    world, m = built(work, seed)
    assert validate_manifest(m, stage="build", dataset="deputy_t1_status") == []
    frame = output(world, m)
    assert frame.columns == list(dts.SCHEMA)
    assert dict(frame.schema) == dts.SCHEMA
    got = {
        (r["t0"], r["deputy_id"]): tuple(r[k] for k in (*COLUMNS, "ran_t1_other_office"))
        for r in frame.iter_rows(named=True)
    }
    assert got == EXPECTED


@pytest.mark.parametrize("seed", SEEDS)
def test_every_deputy_of_the_legislature_once_per_term(work, seed):
    world, m = built(work, seed)
    frame = output(world, m)
    for t0, leg in dts.LEGISLATURE.items():
        part = frame.filter(pl.col("t0") == t0)
        assert sorted(part["deputy_id"]) == sorted(i for i, _ in DEPUTIES[leg])
        assert set(part["legislature"]) == {leg}
    assert frame["t0"].to_list() == sorted(frame["t0"].to_list())


def test_a_re_elected_deputy_has_won():
    row = EXPECTED[(2014, 1)]
    assert row[4:6] == (True, True)  # status 2: elected by party quotient


def frames(t1_rows: list[tuple], votes: list[tuple], other: list[tuple] = ()):
    """`term_status` inputs for one deputy (id 1, t0 candidacy `a` in RO, CPF 1)."""
    deputies = pl.DataFrame({"deputy_id": [1], "speeches": [1]})
    names = pl.DataFrame({"deputy_id": [1], "nome": ["Zé"], "civil": ["Jose Teste Silva"]})
    cand0 = pl.DataFrame(
        {
            "cargo": [6],
            "sq": ["a"],
            "uf": ["RO"],
            "elected": [True],
            "name_urn": ["Zé"],
            "name_full": ["Jose Teste Silva"],
            "cpf": [cpf(1)],
        }
    )
    cand1 = pl.DataFrame(
        t1_rows,
        schema={"cargo": pl.Int64, "sq": pl.Utf8, "uf": pl.Utf8, "elected": pl.Boolean,
                "cpf": pl.Utf8},
        orient="row",
    )  # fmt: skip
    offices1 = pl.DataFrame(
        [(r[0], r[4]) for r in t1_rows] + list(other),
        schema={"cargo": pl.Int64, "cpf": pl.Utf8},
        orient="row",
    )
    votes1 = pl.DataFrame(
        votes,
        schema={"uf": pl.Utf8, "sq": pl.Utf8, "cd_ibge": pl.Utf8, "votes": pl.Int64},
        orient="row",
    )
    return deputies, names, cand0, cand1, offices1, votes1


def status(*args) -> dict[str, Any]:
    out, _ = dts.term_status(2014, *frames(*args))
    assert out.height == 1
    return out.row(0, named=True)


def test_by_hand_re_elected_defeated_and_suplente():
    for elected, won in ((True, True), (False, False)):
        row = status([(6, "z", "RO", elected, cpf(1))], [("RO", "z", A, 5)])
        assert (row["ran_t1"], row["won_t1"], row["t1_unlinked"]) == (True, won, False)


def test_a_suplente_at_t1_has_not_won(tmp_path):
    """`read_candidacies` reads CD_SIT_TOT_TURNO 5 (suplente) as not elected."""
    rows = [
        c("P1", "Um Eleito", "1", 1),
        c("P2", "Dois Quociente", "2", 2),
        c("P3", "Tres Media", "3", 3),
        c("P4", "Quatro Nao", "4", 4),
        c("P5", "Cinco Suplente", "5", 5),
        c("P6", "Seis Segundo", "6", 6),
        c("P7", "Sete Nulo", "-1", 7),
    ]
    path = tmp_path / "consulta_cand_2018.zip"
    path.write_bytes(panel.cand_zip(2018, rows))
    cand = dts.ap.read_candidacies(path, tmp_path, with_cpf=True).sort("sq")
    assert cand["elected"].to_list() == [True, True, True, False, False, False, False]


def test_by_hand_another_state_is_not_linked():
    row = status([(6, "z", "AC", True, cpf(1))], [("AC", "z", E, 500)])
    assert (row["ran_t1"], row["won_t1"], row["t1_unlinked"]) == (False, False, False)
    assert row["ran_t1_other_office"] is False


def test_by_hand_no_votes_is_not_running_and_did_not_run():
    row = status([(6, "z", "RO", False, cpf(1))], [])
    assert (row["ran_t1"], row["won_t1"]) == (False, False)
    row = status([], [])
    assert (row["ran_t1"], row["won_t1"], row["ran_t1_other_office"]) == (False, False, False)


def test_by_hand_other_office_in_any_state():
    row = status([], [], [(1, " " + cpf(1) + " ")])  # president, padded CPF
    assert (row["ran_t1"], row["ran_t1_other_office"]) == (False, True)
    row = status([], [], [(3, cpf(2))])  # someone else
    assert row["ran_t1_other_office"] is False


def test_term_counts():
    _, counts = dts.term_status(
        2014, *frames([(6, "z", "RO", False, cpf(1))], [("RO", "z", A, 5)], [(3, cpf(1))])
    )
    assert counts["deputies"] == 1 and counts["linked_t0"] == 1
    assert (counts["ran_t1"], counts["won_t1"], counts["lost_t1"]) == (1, 0, 1)
    assert counts["ran_t1_other_office"] == 1 and counts["other_office_not_ran_t1"] == 0
    assert counts["t1_unlinked"] == 0 and counts["t1_unlinked_cpf"] == 0


# --- 2. Notes, identifiers, catalog, pipeline, hash


def test_manifest_notes_hold_counts(work):
    _, m = built(work)
    notes = m["notes"]
    assert notes.startswith("2014: deputies=9, linked_t0=8")
    assert "ran_t1=3, won_t1=1, lost_t1=2" in notes
    assert "t1_unlinked=2, t1_unlinked_cpf=1" in notes
    assert "2018: deputies=2" in notes and "2022: deputies=1" in notes


@pytest.mark.parametrize("seed", SEEDS)
def test_no_name_or_cpf_in_the_output_or_notes(work, seed):
    world, m = built(work, seed)
    frame = output(world, m)
    texts = [m["notes"].upper(), *[c.upper() for c in frame.columns]]
    for column in frame.columns:
        if frame.schema[column] == pl.Utf8:
            texts += [str(x).upper() for x in frame[column].drop_nulls().unique()]
    blob = "\n".join(texts)
    for token in FORBIDDEN:
        assert token.upper() not in blob, token
    for name in MUNIS["name_ibge"]:
        assert name.upper() not in blob


def test_catalog_entry_is_derived_and_not_sealed():
    found = dataset("deputy_t1_status")
    assert found["derived"] == "data/derived/deputy_t1_status/"
    assert "sealed" not in found
    assert found["contract"] == "data/contracts/deputy_t1_status.md"
    assert Path(dts.__file__).parents[3].joinpath(found["contract"]).exists()


def test_pipeline_script_reads_the_manifests():
    script = Path(dts.__file__).parents[3] / "pipeline" / "build" / "deputy_t1_status.py"
    text = script.read_text(encoding="utf-8")
    for needed in ('"tse_general"', '"camara_deputies"', "SPEECH_DATASETS", '"municipalities"'):
        assert needed in text
    assert dts.SPEECH_DATASETS == ("camara_speeches_55", "camara_speeches_56", "camara_speeches_57")


def test_the_hash_changes_with_the_code_and_with_an_input():
    files = [{"sha256": "aa"}, {"sha256": "bb"}]
    base = dts.input_hash(files, code=["x", "y"])
    assert dts.input_hash(list(reversed(files)), code=["x", "y"]) == base
    assert dts.input_hash(files, code=["x", "y2"]) != base
    assert dts.input_hash([{"sha256": "aa"}, {"sha256": "cc"}], code=["x", "y"]) != base
    assert len(dts.code_sources()) == len(dts.CODE_MODULES)


def test_code_modules_include_the_modules_the_build_takes_code_from():
    assert {p.name for p in dts.CODE_MODULES} == {
        "deputy_t1_status.py",
        "deputy_base_panel.py",
        "amendments_panel.py",
        "municipalities.py",
        "polling_place_tenure.py",
        "cell_outcomes.py",
    }


def test_the_panel_link_is_imported_not_copied():
    source = Path(dts.__file__).read_text(encoding="utf-8")
    assert "dbp.link_deputies(" in source and "ap.link_to_t1(" in source
    assert "def link_deputies" not in source and "def link_to_t1" not in source


def test_same_inputs_same_path_and_unchanged(work):
    world, first = built(work)
    world.store.create(first["gcs_prefix"] + MANIFEST_NAME, json.dumps(first).encode())
    again = world.run(work)
    assert again["status"] == "unchanged" and again["gcs_prefix"] == first["gcs_prefix"]


def test_wrong_speech_acquires_stop(work):
    world = World()
    world.manifests["speech"] = world.manifests["speech"][:2]
    with pytest.raises(BuildError, match="expected the acquires"):
        world.run(work)


# --- 3. A failing check uploads nothing


def test_a_wrong_sha_stops_the_build(work):
    world = World()
    world.manifests["chamber"]["files"][0]["sha256"] = "0" * 64
    with pytest.raises(BuildError, match="does not match the sha256"):
        world.run(work)
    assert uploaded(world) == []


def test_a_repeated_cd_tse_writes_its_profile_before_it_stops(tmp_path, work, monkeypatch):
    target = tmp_path / "profile.json"
    monkeypatch.setenv("TERRAIN_PROFILE_OUT", str(target))
    world = World(muni_clash=True)
    with pytest.raises(BuildError, match="share a cd_tse"):
        world.run(work)
    assert uploaded(world) == []
    got = read_profile(target)
    assert got["check"] == "deputy_t1_muni"
    assert ["all", "duplicate", 2] in got["counts"]


def test_a_repeated_t0_candidacy_writes_its_profile_before_it_stops(tmp_path, work, monkeypatch):
    target = tmp_path / "profile.json"
    monkeypatch.setenv("TERRAIN_PROFILE_OUT", str(target))
    world = World(repeat_candidacy=True)  # N1 twice in 2018: t0 of legislature 56
    with pytest.raises(BuildError, match="2018: 2 rows of the t0 candidates repeat"):
        world.run(work)
    assert uploaded(world) == []
    got = read_profile(target)
    assert got["check"] == "deputy_t1_cand"
    assert ["2018", "duplicate", 2] in got["counts"]


def good_frame() -> pl.DataFrame:
    rows = [(1, 2014, 55, "RO", True, True, False, True, False, False)]
    return pl.DataFrame(rows, schema=dts.SCHEMA, orient="row")


@pytest.mark.parametrize(
    "change",
    [
        {"t1_unlinked": True},  # status set on an unlinked row
        {"ran_t1": None},  # status missing on a readable row
        {"ran_t1": False, "won_t1": True},  # won without running
        {"linked_t0": False},  # uf and elected_t0 without a t0 link
    ],
)
def test_inconsistent_rows_stop_with_a_profile(tmp_path, monkeypatch, change):
    target = tmp_path / "profile.json"
    monkeypatch.setenv("TERRAIN_PROFILE_OUT", str(target))
    dts.check_output(good_frame())
    frame = good_frame().with_columns(
        [pl.lit(v, dtype=dts.SCHEMA[k]).alias(k) for k, v in change.items()]
    )
    with pytest.raises(BuildError, match="2014 inconsistent=1"):
        dts.check_output(frame)
    assert ["2014", "inconsistent", 1] in read_profile(target)["counts"]


def test_a_deputy_twice_stops(tmp_path, monkeypatch):
    monkeypatch.setenv("TERRAIN_PROFILE_OUT", str(tmp_path / "profile.json"))
    with pytest.raises(BuildError, match="2014 duplicate=2"):
        dts.check_output(pl.concat([good_frame(), good_frame()]))
    with pytest.raises(BuildError, match="columns differ"):
        dts.check_output(good_frame().drop("legislature"))


def test_manifest_file_is_named_and_nothing_sealed(work):
    world, m = built(work)
    assert m["gcs_prefix"].startswith(DERIVED)
    assert not [p for p in world.store.list("") if p.startswith("sealed/")]
    assert not world.store.exists(m["gcs_prefix"] + MANIFEST_NAME)  # the caller writes it
