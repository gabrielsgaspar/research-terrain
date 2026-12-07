"""deputy_base_panel (idea 0035, campaign 0036) on synthetic inputs.

Every town code, name, CPF, author code, speech count, vote and payment is made up inside the
test. Zips use a fixed timestamp.

The world (all in Rondônia, `RO`):

- towns A, B (first exploration list), C, D (second list) and OUT (in neither list);
- 2014: deputy candidacies D1 (a base in A with share 0.05 and in B, and in OUT), D2 (0.049 in
  A, so not a base there; a base in B), D3a (a base in C and D), D3b, D4a and D4b (two
  candidacies each for one civil name), D6 (an author only) and X1;
- the Câmara's legislature-55 deputies 1 (civil-name link to D1), 2 (D2), 3 (civil name matches
  D3a and D3b, ballot name matches D3a), 4 (civil and ballot names both match two candidacies),
  5 (no candidacy);
- 2018 and 2022 hold one more term each (deputies 6 and 7).
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import random
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl
import pytest

from terrain import ods
from terrain.builds import deputy_base_panel as dbp
from terrain.builds.deputy_base_panel import BuildError
from terrain.catalog import dataset
from terrain.explore import EXPLORE_LIST, EXPLORE_LIST_NON_AMAZON
from terrain.manifest import MANIFEST_NAME, validate_manifest
from terrain.storage import MemoryStore

DERIVED = "data/derived/deputy_base_panel/"
SEEDS = [0, 1, 2, 3, 4]

A, B, C, D, OUT = "1100015", "1100023", "1100031", "1100056", "1100049"
MUNIS = pl.DataFrame(
    {
        "cd_ibge": [A, B, C, D, OUT],
        "cd_tse": ["00015", "00023", "00031", "00056", "00049"],
        "uf": ["RO"] * 5,
        "name_ibge": ["Alfa", "Beta", "Gama", "Delta", "Fora"],
    }
)
TSE_CODE = dict(zip(MUNIS["cd_ibge"], MUNIS["cd_tse"], strict=True))


def cpf(n: int) -> str:
    return f"{900_000_000 + n:011d}"


# --- Files of the world


def csv_bytes(header, data, encoding="latin-1"):
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, delimiter=";", quoting=csv.QUOTE_ALL, lineterminator="\r\n")
    writer.writerow(header)
    writer.writerows(data)
    return buf.getvalue().encode(encoding)


def make_zip(members: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in members.items():
            zf.writestr(zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0)), data)
    return buf.getvalue()


def parquet(frame: pl.DataFrame) -> bytes:
    buf = io.BytesIO()
    frame.write_parquet(buf)
    return buf.getvalue()


CAND_HEADER = [
    "ANO_ELEICAO",
    "SQ_CANDIDATO",
    "CD_CARGO",
    "SG_UF",
    "NM_CANDIDATO",
    "NM_URNA_CANDIDATO",
    "NR_PARTIDO",
    "CD_SIT_TOT_TURNO",
    "NR_CPF_CANDIDATO",
    "NR_TITULO_ELEITORAL_CANDIDATO",
    "NR_CANDIDATO",
]


def cand_zip(year: int, data: list[tuple]) -> bytes:
    """`data`: (sq, cargo, uf, full name, urn name, party, status, cpf)."""
    rows = [(year, *r[:8], "000000000001", "9" + r[0]) for r in data]
    return make_zip(
        {
            f"consulta_cand_{year}_BRASIL.csv": csv_bytes(CAND_HEADER, rows),
            f"consulta_cand_{year}_BR.csv": b"not,a;csv\n\x00",  # never read
        }
    )


def votes_zip(year: int, data: list[tuple], valid: bool = False) -> bytes:
    header = ["SG_UF", "CD_MUNICIPIO", "CD_CARGO", "NR_TURNO", "SQ_CANDIDATO", "QT_VOTOS_NOMINAIS"]
    if valid:  # the 2018-and-later shape: the valid votes are a column of their own
        header.append("QT_VOTOS_NOMINAIS_VALIDOS")
        data = [(*r, r[5]) for r in data]
    return make_zip(
        {
            f"votacao_candidato_munzona_{year}_BRASIL.csv": csv_bytes(header, data),
            f"votacao_candidato_munzona_{year}_BR.csv": b"garbage",
        }
    )


def v(town: str, sq: str, votes: int, cargo: str = "6", turn: str = "1") -> tuple:
    return ("RO", TSE_CODE[town], cargo, turn, sq, str(votes))


CANDIDATES = {
    2010: [("S10", "5", "RO", "Silva Senador Antigo", "Senador Silva", "10", "1", cpf(500))],
    2014: [
        ("D1", "6", "RO", "Lucas Rocha Neto", "Lucas Rocha", "10", "1", cpf(1)),
        ("D2", "6", "RO", "João da Mata Santos", "Joao da Mata", "20", "4", cpf(2)),
        ("D3a", "6", "RO", "Maria Silva", "Maria do Posto", "30", "4", ""),  # no CPF
        ("D3b", "6", "RO", "Maria Silva", "Mariazinha", "31", "4", cpf(31)),
        ("D4a", "6", "RO", "Pedro Lima", "Pedro Urn", "40", "4", cpf(41)),
        ("D4b", "6", "RO", "Pedro Lima", "Pedro Urn", "41", "4", cpf(42)),
        ("D6", "6", "RO", "Zeca Tatu da Silva", "Zeca Tatu", "60", "4", cpf(6)),
        ("X1", "6", "RO", "Xavier Outro", "Xavier", "70", "1", cpf(70)),
        ("S14", "5", "RO", "Outro Senador Novo", "Outro Senador", "50", "4", cpf(501)),
    ],
    2018: [
        ("N1", "6", "RO", "Lucas Rocha Neto", "Lucas Rocha", "10", "1", cpf(1)),
        ("Q6", "6", "RO", "Ana Beatriz Souza", "Ana Souza", "10", "1", cpf(8)),
    ],
    2022: [
        ("R6", "6", "RO", "Ana Beatriz Souza", "Ana Souza", "10", "1", cpf(8)),
        ("T7", "6", "RO", "Carlos Dias Filho", "Carlos Dias", "10", "1", cpf(9)),
    ],
    2026: [("U7", "6", "RO", "Carlos Dias Filho", "Carlos Dias", "10", "1", cpf(9))],
}
VOTES = {
    2014: [
        v(A, "D1", 30),
        v(A, "D1", 20),  # two zones: 50 votes in A
        v(A, "D2", 49),
        v(A, "X1", 901),
        v(A, "S14", 5000, cargo="5"),  # not a federal deputy
        v(A, "X1", 9999, turn="2"),  # not round 1
        v(B, "D1", 500),
        v(B, "D2", 500),
        v(OUT, "D1", 400),
        v(OUT, "X1", 600),
        v(C, "D3a", 100),
        v(C, "X1", 900),
        v(D, "D3a", 100),
        v(D, "X1", 900),
    ],
    2018: [v(A, "N1", 80), v(A, "Z18", 720), v(B, "Q6", 300), v(B, "Z18", 700)],
    2022: [v(A, "T7", 300), v(A, "Z22", 700), v(B, "R6", 200), v(B, "Z22", 800)],
    2026: [v(A, "U7", 400), v(A, "Z26", 600)],
}
CHAMBER_ROWS = [  # uri, nome, nomeCivil
    ("1", "Lucas Rocha", "Lucas Rocha Neto"),
    ("2", "Joao da Mata", "João da Mata Santos"),
    ("3", "Maria do Posto", "Maria Silva"),
    ("4", "Pedro Urn", "Pedro Lima"),
    ("5", "Ninguem", "Ninguem Aqui"),
    ("6", "Ana Souza", "Ana Beatriz Souza"),
    ("7", "Carlos Dias", "Carlos Dias Filho"),
    ("20", "Fulano", "Fulano Inexistente"),
]
# legislature -> (deputy id, speeches)
DEPUTIES = {
    54: [(1, 10), (20, 2)],
    55: [(1, 10), (2, 5), (3, 3), (4, 2), (5, 1)],
    56: [(6, 7)],
    57: [(7, 4)],
}
TOWNS = [(1, A, 2012, 1), (1, A, 2016, 3), (3, C, 2016, 1), (7, A, 2023, 2)]
DEPUTY_YEARS = [
    (1, 2012, 2),
    (1, 2013, 1),
    (1, 2014, 3),
    (1, 2015, 4),
    (1, 2016, 6),
    (2, 2016, 1),
    (3, 2016, 2),
    (6, 2020, 5),
    (7, 2023, 2),
]

CGU_HEADER = [
    "Código da Emenda",
    "Tipo de Emenda",
    "Código do Autor da Emenda",
    "Nome do Autor da Emenda",
    "Ano/Mês",
    "UF Favorecido",
    "Município Favorecido",
    "Valor Recebido",
]
IND = "Emenda Individual - Transferências com Finalidade Definida"
PIX = "Emenda Individual - Transferências Especiais"
BANCADA = "Emenda de Bancada"
LUCAS = "LUCAS ROCHA"
PAYMENTS = [  # code, type, author code, author, month, uf, town name, value
    ("201600000001", IND, "A001", LUCAS, "2016/05", "RO", "Alfa", "1.000,00"),
    ("201700000001", IND, "A001", LUCAS, "2017/03", "RO", "Alfa", "500,00"),
    ("201700000001", IND, "A001", LUCAS, "2017/06", "RO", "Alfa", "-200,00"),  # a refund
    ("201700000002", PIX, "A001", LUCAS, "2017/09", "RO", "Alfa", "100,00"),
    ("201700000001", IND, "A001", LUCAS, "2017/04", "RO", "Beta", "100,00"),
    ("201700000001", IND, "A001", LUCAS, "2017/05", "RO", "Beta", "-250,00"),  # sum -150
    ("201600000009", BANCADA, "A001", LUCAS, "2016/05", "RO", "Alfa", "5.000,00"),
    ("201700000003", IND, "Z001", "ZECA TATU", "2017/01", "RO", "Alfa", "300,00"),
    ("201700000004", IND, "F001", "FULANO DE TAL", "2017/02", "RO", "Alfa", "150,00"),
    ("201700000005", IND, "S001", "SENADOR SILVA", "2017/02", "RO", "Alfa", "700,00"),
    ("201500000001", IND, "O001", "OUTRO AUTOR", "2015/01", "RO", "Alfa", "1,00"),
    ("201500000001", IND, "O001", "OUTRO AUTOR", "2026/09", "RO", "Alfa", "1,00"),
    ("201500000001", PIX, "O001", "OUTRO AUTOR", "2020/01", "RO", "Alfa", "1,00"),
]
FORBIDDEN = [
    "LUCAS", "ROCHA", "MATA", "MARIA", "ZECA", "TATU", "SENADOR", "FULANO", "A001", "Z001",
    "F001", "S001", "O001", "ANA BEATRIZ", "CARLOS",
]  # fmt: skip
FORBIDDEN += [cpf(n) for n in (1, 2, 6, 8, 9, 31, 41, 42, 70, 500, 501)]
P99 = {A: 30.0, B: 20.0, C: 40.0, D: 20.0, OUT: 20.0}
RAIN_SPECIAL: dict[tuple[str, int, int], float | None] = {
    (A, 2016, 3): 30.0,  # exactly p99: not a shock
    (A, 2017, 5): 31.5,  # above it
    (A, 2024, 3): 99.0,  # 2024 is read for t0 = 2022
    (B, 2018, 9): 25.0,  # September of t0 + 4: in the term
    (C, 2018, 10): 100.0,  # October of t0 + 4: not in the term
    (D, 2015, 6): None,  # a missing month
}


def rain_monthly(towns: list[str]) -> pl.DataFrame:
    rows = [
        (
            town,
            year,
            month,
            RAIN_SPECIAL.get((town, year, month), 10.0 + (year % 3)),
        )
        for town in towns
        for year in range(1981, 2025)
        for month in range(1, 13)
    ]
    return pl.DataFrame(
        rows,
        schema={
            "cd_ibge": pl.Utf8,
            "year": pl.Int64,
            "month": pl.Int64,
            "precip_mm": pl.Float64,
        },
        orient="row",
    )


def dtb_zip(tmp_path: Path, skip: str | None = None) -> bytes:
    rows = [["Relatório de Divisão Territorial Brasileira 2024"]]
    rows.append(["UF", "Região Geográfica Intermediária", "Código Município Completo", "Nome"])
    for code, name in zip(MUNIS["cd_ibge"], MUNIS["name_ibge"], strict=True):
        if code != skip:
            rows.append(["11", "Porto Velho", code, name])
    path = ods.write_ods(tmp_path / "dtb.ods", {"Municipios": rows})
    return make_zip({"RELATORIO_DTB_BRASIL_2024_MUNICIPIOS.ods": path.read_bytes()})


def entry(path: str, blob: bytes) -> dict[str, Any]:
    return {"path": path, "sha256": hashlib.sha256(blob).hexdigest(), "bytes": len(blob)}


class World:
    """Everything staged in a fake store, and the manifests that point to it."""

    def __init__(self, tmp_path: Path, seed: int = 0, **options: Any) -> None:
        self.store = MemoryStore()
        self.rng = random.Random(seed)
        self.options = options
        self.tmp_path = tmp_path
        self.store.create(EXPLORE_LIST, f"code_ibge\n{A}\n{B}\n".encode())
        self.store.create(EXPLORE_LIST_NON_AMAZON, f"code_ibge\n{C}\n{D}\n".encode())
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
        shuffled = self.shuffled
        general_files: dict[str, bytes] = {}
        for year, rows in CANDIDATES.items():
            general_files[f"consulta_cand_{year}.zip"] = cand_zip(year, shuffled(rows))
        for year, rows in VOTES.items():
            general_files[f"votacao_candidato_munzona_{year}.zip"] = votes_zip(
                year, shuffled(rows), valid=year == 2022
            )
        chamber = csv_bytes(
            ["uri", "nome", "nomeCivil"],
            [(f"https://x/api/v2/deputados/{i}", n, c) for i, n, c in shuffled(CHAMBER_ROWS)],
            "utf-8",
        )
        speech = [
            self.put(
                f"camara_speeches_{leg}",
                f"data/raw/camara/speeches/leg{leg}/2026-12-07/",
                {
                    "deputies.parquet": parquet(
                        pl.DataFrame(
                            [(i, leg, n) for i, n in shuffled(rows)],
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
        towns_frame = pl.DataFrame(
            shuffled(TOWNS),
            schema={
                "deputy_id": pl.Int64,
                "cd_ibge": pl.Utf8,
                "year": pl.Int64,
                "speeches": pl.Int64,
            },
            orient="row",
        )
        dy_frame = pl.DataFrame(
            shuffled(DEPUTY_YEARS),
            schema={"deputy_id": pl.Int64, "year": pl.Int64, "speeches": pl.Int64},
            orient="row",
        )
        p99 = pl.DataFrame(
            [(town, e, p) for town, p in P99.items() for e in (2016, 2020, 2024)],
            schema={"cd_ibge": pl.Utf8, "election": pl.Int64, "p99_mm": pl.Float64},
            orient="row",
        )
        if opts.get("p99_clash"):
            p99 = p99.with_columns(
                pl.when((pl.col("cd_ibge") == A) & (pl.col("election") == 2024))
                .then(31.0)
                .otherwise(pl.col("p99_mm"))
                .alias("p99_mm")
            )
        cgu = make_zip(
            {
                "EmendasParlamentares.csv": csv_bytes(
                    ["Código da Emenda", "Ano da Emenda"],
                    [(c, c[:4]) for c in sorted({p[0] for p in PAYMENTS})],
                    "utf-8",
                ),
                "EmendasParlamentares_PorFavorecido.csv": csv_bytes(
                    CGU_HEADER, shuffled(PAYMENTS), "utf-8"
                ),
            }
        )
        return {
            "general": self.put("tse_general", "data/raw/tse/general/2026-11-16/", general_files),
            "chamber": self.put(
                "camara_deputies",
                "data/raw/camara/deputies/2026-11-19/",
                {"deputados.csv": chamber},
            ),
            "speech": speech,
            "towns": self.put(
                "camara_speech_towns",
                "data/derived/camara_speech_towns/abc/",
                {
                    "towns.parquet": parquet(towns_frame),
                    "deputy_years.parquet": parquet(dy_frame),
                },
            ),
            "cgu": self.put(
                "cgu_amendments",
                "data/raw/cgu/amendments/2026-11-16/",
                {"EmendasParlamentares.zip": cgu},
            ),
            "rain": self.put(
                "rain_exposure",
                "data/derived/rain_exposure/abc/",
                {
                    "rain_monthly.parquet": parquet(rain_monthly(list(P99))),
                    "rain_exposure.parquet": parquet(p99),
                },
            ),
            "munis": self.put(
                "municipalities",
                "data/derived/municipalities/abc/",
                {
                    "municipalities.parquet": parquet(
                        MUNIS.with_columns(
                            pl.when(pl.col("cd_ibge") == OUT)
                            .then(pl.lit(TSE_CODE[A]))
                            .otherwise(pl.col("cd_tse"))
                            .alias("cd_tse")
                        )
                        if opts.get("muni_clash")
                        else MUNIS
                    )
                },
            ),
            "dtb": self.put(
                "ibge_municipalities",
                "data/raw/ibge/municipalities/2026-11-02/",
                {"DTB_2024.zip": dtb_zip(self.tmp_path, opts.get("dtb_skip"))},
            ),
        }

    def run(self, tmp_dir: Path) -> dict[str, Any]:
        m = self.manifests
        return dbp.build(
            self.store,
            m["general"],
            m["chamber"],
            m["speech"],
            m["towns"],
            m["cgu"],
            m["rain"],
            m["munis"],
            m["dtb"],
            derived_root=DERIVED,
            tmp_dir=tmp_dir,
            created_at="2026-12-08",
        )


@pytest.fixture
def work(tmp_path: Path) -> Path:
    path = tmp_path / "work"
    path.mkdir()
    return path


def output(world: World, manifest: dict[str, Any], name: str) -> pl.DataFrame:
    path = next(f["path"] for f in manifest["files"] if f["path"].endswith(name))
    return pl.read_parquet(io.BytesIO(world.store.read_bytes(path)))


def built(tmp_path: Path, work: Path, seed: int = 0, **options: Any):
    world = World(tmp_path, seed, **options)
    return world, world.run(work)


def pair(frame: pl.DataFrame, deputy: int, town: str, **where: Any) -> dict[str, Any]:
    rows = frame.filter((pl.col("deputy_id") == deputy) & (pl.col("cd_ibge") == town))
    for column, value in where.items():
        rows = rows.filter(pl.col(column) == value)
    assert rows.height == 1, (deputy, town, where, rows.height)
    return rows.row(0, named=True)


# --- 1. The build, the exploration half and the 5% rule


@pytest.mark.parametrize("seed", SEEDS)
def test_build_keeps_exploration_towns_and_the_five_percent_rule(tmp_path, work, seed):
    world, m = built(tmp_path, work, seed)
    assert validate_manifest(m, stage="build", dataset="deputy_base_panel") == []
    pairs = output(world, m, "pairs.parquet")
    assert pairs.columns == list(dbp.PAIRS_SCHEMA)
    assert dict(pairs.schema) == dbp.PAIRS_SCHEMA
    got = pairs.select("t0", "deputy_id", "cd_ibge").rows()
    assert got == [
        (2014, 1, A),  # 50 of 1000 votes: 0.05 is a base
        (2014, 1, B),
        (2014, 2, B),  # 49 of 1000 in A: 0.049 is not a base
        (2014, 3, C),
        (2014, 3, D),
        (2018, 6, B),
        (2022, 7, A),
    ]
    assert OUT not in pairs["cd_ibge"].to_list()  # outside both lists: never written
    for name in ("pair_years.parquet", "pre_pair_years.parquet"):
        assert OUT not in output(world, m, name)["cd_ibge"].to_list()
    assert not [p for p in world.store.list("") if p.startswith("sealed/")]
    assert pairs["share_t0"].min() >= 0.05
    one = pair(pairs, 1, A)
    assert (one["votes_t0"], one["valid_t0"], one["share_t0"]) == (50, 1000, 0.05)
    assert (one["uf"], one["rgint"]) == ("RO", "Porto Velho")
    assert one["elected_t0"] is True
    assert one["top_t0"] is False and pair(pairs, 1, B)["top_t0"] is True
    assert pair(pairs, 2, B)["top_t0"] is True  # a tie: both are top
    assert pair(pairs, 3, C)["elected_t0"] is False


def test_base_votes_at_the_edge_of_the_rule():
    votes = pl.DataFrame(
        {
            "sq": ["a", "b", "c"],
            "cd_ibge": [A, A, A],
            "votes": [49, 50, 901],
        },
        schema={"sq": pl.Utf8, "cd_ibge": pl.Utf8, "votes": pl.Int64},
    )
    link = pl.DataFrame({"deputy_id": [1, 2], "sq": ["a", "b"]})
    cands = pl.DataFrame({"sq": ["a", "b"], "elected": [False, True]})
    got = dbp.base_votes(votes, link, cands)
    assert got["deputy_id"].to_list() == [2]  # 49/1000 no, 50/1000 yes
    assert got["share_t0"].to_list() == [0.05]


# --- 2. The deputy link


@pytest.mark.parametrize("seed", SEEDS)
def test_deputy_link_counts_and_speech_share(tmp_path, work, seed):
    world, m = built(tmp_path, work, seed)
    link = output(world, m, "link.parquet")
    assert link.columns == list(dbp.LINK_SCHEMA)
    row = link.filter(pl.col("t0") == 2014).row(0, named=True)
    assert row["deputies"] == 5
    assert row["linked_civil"] == 2  # deputies 1 and 2
    assert row["linked_ballot"] == 1  # deputy 3: its civil name matches two candidacies
    assert row["unlinked"] == 2  # deputy 4 (two ballot matches), deputy 5 (none)
    assert row["double_links"] == 0
    assert row["speeches_all"] == 21 and row["speeches_linked"] == 18
    assert row["speech_share"] == pytest.approx(18 / 21)
    assert link["t0"].to_list() == [2014, 2018, 2022]
    assert link["deputies"].to_list() == [5, 1, 1]
    # the authors of 2014: A001, Z001 (a candidacy without a deputy id), F001, S001 (a senator)
    assert (row["authors"], row["authors_linked"], row["authors_no_deputy"]) == (4, 1, 1)
    assert (row["senators"], row["ambiguous"], row["unmatched"]) == (1, 0, 1)
    assert row["money_share"] == pytest.approx(1250 / 1700)
    assert row["t1_unlinked_cpfs"] == 1  # D3a has no CPF


def names_frame(rows):
    schema = {"deputy_id": pl.Int64, "nome": pl.Utf8, "civil": pl.Utf8}
    return pl.DataFrame(rows, schema=schema, orient="row")


def cands_frame(rows):
    schema = {"sq": pl.Utf8, "name_urn": pl.Utf8, "name_full": pl.Utf8}
    return pl.DataFrame(rows, schema=schema, orient="row")


def test_link_rules_by_hand():
    cands = cands_frame(
        [
            ("c1", "Zé do Posto", "Jose Antonio Souza"),
            ("c2", "Tonho", "Jose Antonio Souza"),  # a second candidacy with the civil name
            ("c3", "Dona Lia", "Lia Pereira"),
            ("c4", "Rei", "Rei Um"),
            ("c5", "Rei", "Rei Dois"),
        ]
    )
    names = names_frame(
        [
            (1, "Ze do Posto", "José Antônio Souza"),  # civil name ties; ballot name picks c1
            (2, "Lia", "LIA  PEREIRA"),  # civil name (case, spaces, accents ignored): c3
            (3, "Rei", "Rei Tres"),  # ballot name matches c4 and c5: no link
            (4, "Ninguem", "Sem Nome"),
        ]
    )
    deputies = pl.DataFrame(
        {"deputy_id": [1, 2, 3, 4], "speeches": [4, 3, 2, 1]},
        schema={"deputy_id": pl.Int64, "speeches": pl.Int64},
    )
    got = dbp.link_deputies(deputies, names, cands)
    assert got.link.sort("deputy_id").rows() == [(1, "c1", "ballot"), (2, "c3", "civil")]
    assert got.counts["unlinked"] == 2 and got.counts["speeches_unlinked"] == 3
    assert got.counts["speeches_ballot"] == 4 and got.counts["speeches_civil"] == 3


def test_a_candidacy_linked_to_two_deputies_unlinks_both():
    cands = cands_frame([("c1", "Unico", "Fulano Um"), ("c2", "Outro", "Beltrano Dois")])
    names = names_frame(
        [(1, "x", "Fulano Um"), (2, "Unico", "Qualquer"), (3, "y", "Beltrano Dois")]
    )
    deputies = pl.DataFrame(
        {"deputy_id": [1, 2, 3], "speeches": [1, 1, 1]},
        schema={"deputy_id": pl.Int64, "speeches": pl.Int64},
    )
    got = dbp.link_deputies(deputies, names, cands)
    assert got.link["deputy_id"].to_list() == [3]
    assert got.counts["double_links"] == 1 and got.counts["unlinked"] == 2


# --- 3. The speech columns


@pytest.mark.parametrize("seed", SEEDS)
def test_speech_columns_and_the_pre_period(tmp_path, work, seed):
    world, m = built(tmp_path, work, seed)
    years = output(world, m, "pair_years.parquet")
    assert years.columns == list(dbp.PAIR_YEARS_SCHEMA)
    a2016 = pair(years, 1, A, year=2016)
    assert (a2016["spoke"], a2016["speeches_deputy"]) == (True, 6)
    assert (a2016["mentions"], a2016["mention"]) == (3, True)
    b2016 = pair(years, 1, B, year=2016)  # the deputy spoke, never named B
    assert (b2016["spoke"], b2016["mentions"], b2016["mention"]) == (True, 0, False)
    a2017 = pair(years, 1, A, year=2017)  # no row in deputy_years that year
    assert (a2017["spoke"], a2017["speeches_deputy"], a2017["mentions"]) == (False, 0, 0)
    assert a2017["mention"] is False
    assert sorted(years.filter(pl.col("t0") == 2014)["year"].unique().to_list()) == [
        2015,
        2016,
        2017,
        2018,
    ]
    assert sorted(years.filter(pl.col("t0") == 2022)["year"].unique().to_list()) == [2023, 2024]
    c7 = pair(years, 7, A, year=2023)
    assert (c7["mentions"], c7["speeches_deputy"]) == (2, 2)

    pre = output(world, m, "pre_pair_years.parquet")
    assert pre.columns == list(dbp.PRE_SCHEMA)
    assert sorted(set(pre["deputy_id"].to_list())) == [1]  # deputy 20 did not run in 2014
    assert sorted(set(pre["cd_ibge"].to_list())) == [A, B]
    assert sorted(pre["year"].unique().to_list()) == [2011, 2012, 2013, 2014]
    assert pre.height == 8
    a2012 = pair(pre, 1, A, year=2012)
    assert (a2012["spoke"], a2012["speeches_deputy"], a2012["mentions"]) == (True, 2, 1)
    assert a2012["mention"] is True
    assert pair(pre, 1, A, year=2011)["spoke"] is False
    assert (
        "pre-period 2011-2014: legislature-54 deputies=2, linked to a 2014 candidacy=1"
        in (m["notes"])
    )


def test_speech_cols_zero_where_no_row():
    keys = pl.DataFrame(
        {"deputy_id": [1, 1], "cd_ibge": [A, A], "year": [2015, 2016]},
        schema={"deputy_id": pl.Int64, "cd_ibge": pl.Utf8, "year": pl.Int64},
    )
    towns = pl.DataFrame(
        {"deputy_id": [1], "cd_ibge": [A], "year": [2016], "speeches": [2]},
        schema={"deputy_id": pl.Int64, "cd_ibge": pl.Utf8, "year": pl.Int64, "speeches": pl.Int64},
    )
    dy = pl.DataFrame(
        {"deputy_id": [1], "year": [2016], "speeches": [5]},
        schema={"deputy_id": pl.Int64, "year": pl.Int64, "speeches": pl.Int64},
    )
    got = dbp.speech_cols(keys, towns, dy).sort("year")
    assert got["spoke"].to_list() == [False, True]
    assert got["speeches_deputy"].to_list() == [0, 5]
    assert got["mentions"].to_list() == [0, 2]
    assert got["mention"].to_list() == [False, True]


# --- 4. Rain


@pytest.mark.parametrize("seed", SEEDS)
def test_rain_columns_by_hand(tmp_path, work, seed):
    world, m = built(tmp_path, work, seed)
    years = output(world, m, "pair_years.parquet")
    pairs = output(world, m, "pairs.parquet")
    y2016 = pair(years, 1, A, year=2016)  # a month exactly at p99 (30.0) is not a shock
    assert (y2016["shock"], y2016["months_above_p99"]) == (False, 0)
    assert y2016["max_ratio"] == pytest.approx(1.0)
    y2017 = pair(years, 1, A, year=2017)
    assert (y2017["shock"], y2017["months_above_p99"]) == (True, 1)
    assert y2017["max_ratio"] == pytest.approx(31.5 / 30.0)
    assert pair(years, 1, A, year=2015)["drought"] is False
    # a null month: shock, months_above_p99, max_ratio and drought are null that year
    null_year = pair(years, 3, D, year=2015)
    assert null_year["shock"] is None and null_year["months_above_p99"] is None
    assert null_year["max_ratio"] is None and null_year["drought"] is None
    assert pair(years, 3, D, year=2016)["shock"] is False
    # the term: January 2015 to September 2018 for t0 = 2014
    assert pair(pairs, 1, A)["shock_term"] is True  # May 2017
    assert pair(pairs, 1, A)["term_months"] == 45
    assert pair(pairs, 1, B)["shock_term"] is True  # September 2018 is in the term
    assert pair(pairs, 3, C)["shock_term"] is False  # October 2018 is not
    c2018 = pair(years, 3, C, year=2018)
    assert c2018["shock"] is True and c2018["max_ratio"] == pytest.approx(2.5)
    d = pair(pairs, 3, D)  # a missing month in the term: null, with the months read
    assert d["shock_term"] is None and d["drought_term"] is None and d["term_months"] == 44
    assert pair(pairs, 6, B)["shock_term"] is False  # t0 = 2018: 2019 to September 2022
    assert pair(pairs, 6, B)["term_months"] == 45
    # t0 = 2022 reads 2023 and 2024, where the rain ends
    a2022 = pair(pairs, 7, A)
    assert a2022["shock_term"] is True and a2022["term_months"] == 24
    assert pair(years, 7, A, year=2024)["shock"] is True
    assert pair(years, 7, A, year=2023)["shock"] is False


def test_term_window():
    assert dbp.term_window(2014) == ((2015 - 1981) * 12, (2018 - 1981) * 12 + 8)
    assert dbp.term_window(2018) == ((2019 - 1981) * 12, (2022 - 1981) * 12 + 8)
    assert dbp.term_window(2022) == ((2023 - 1981) * 12, dbp.RAIN_MONTHS - 1)


def test_drought_needs_six_months_below_the_anomaly():
    rows = []
    for town in ("dry", "wet"):
        for year in range(1981, 2025):
            for month in range(1, 13):
                dry = town == "dry" and year in (2015, 2016)
                rows.append((town, year, month, 0.0 if dry else 10.0 + year % 3))
    monthly = pl.DataFrame(
        rows,
        schema={"cd_ibge": pl.Utf8, "year": pl.Int64, "month": pl.Int64, "precip_mm": pl.Float64},
        orient="row",
    )
    p99 = pl.DataFrame({"cd_ibge": ["dry", "wet"], "p99_mm": [1000.0, 1000.0]})
    rain = dbp.rain_arrays(monthly, p99, ["dry", "wet"])
    got = dbp.rain_year(rain, [2013, 2016]).sort("cd_ibge", "year")
    assert got.select("cd_ibge", "year", "drought").rows() == [
        ("dry", 2013, False),
        ("dry", 2016, True),
        ("wet", 2013, False),
        ("wet", 2016, False),
    ]
    assert got["shock"].to_list() == [False] * 4


def test_a_missing_month_in_the_normal_leaves_no_anomaly():
    rows = [("t", y, m, 10.0 + y % 3) for y in range(1981, 2025) for m in range(1, 13)]
    rows[5] = ("t", 1981, 6, None)
    monthly = pl.DataFrame(
        rows,
        schema={"cd_ibge": pl.Utf8, "year": pl.Int64, "month": pl.Int64, "precip_mm": pl.Float64},
        orient="row",
    )
    rain = dbp.rain_arrays(monthly, pl.DataFrame({"cd_ibge": ["t"], "p99_mm": [50.0]}), ["t"])
    assert np.isnan(rain.z).all()
    assert dbp.rain_year(rain, [1981])["shock"].to_list() == [None]


# --- 5. Money


@pytest.mark.parametrize("seed", SEEDS)
def test_money_columns(tmp_path, work, seed):
    world, m = built(tmp_path, work, seed)
    years = output(world, m, "pair_years.parquet")
    pairs = output(world, m, "pairs.parquet")
    assert pair(pairs, 1, A)["author_linked"] is True
    assert pair(pairs, 2, B)["author_linked"] is False
    y = {n: pair(years, 1, A, year=n) for n in (2015, 2016, 2017, 2018)}
    assert [y[n]["paid_now"] for n in y] == [0.0, 1000.0, 400.0, 0.0]  # 2017: 500 - 200 + 100
    # paid_next of year t is the sum of year t + 1
    assert [y[n]["paid_next"] for n in y] == [1000.0, 400.0, 0.0, 0.0]
    assert [y[n]["pix_next"] for n in y] == [0.0, 100.0, 0.0, 0.0]
    assert [y[n]["paid_now_any"] for n in y] == [False, True, True, False]
    assert [y[n]["paid_next_any"] for n in y] == [True, True, False, False]
    # B: +100 and -250 in 2017 make -150, floored at 0; the bancada payment never counts
    assert pair(years, 1, B, year=2017)["paid_now"] == 0.0
    assert pair(years, 1, B, year=2016)["paid_next"] == 0.0
    assert pair(years, 1, B, year=2016)["paid_next_any"] is False
    # null where the deputy has no linked author
    for deputy, town in ((2, B), (3, C), (3, D)):
        row = pair(years, deputy, town, year=2016)
        assert row["author_linked"] is False
        assert row["paid_now"] is None and row["paid_next"] is None and row["pix_next"] is None
        assert row["paid_now_any"] is None and row["paid_next_any"] is None
    for column in dbp.PAYMENT_COLUMNS:
        assert years[column].drop_nulls().min() >= 0


def test_pay_columns_shift_by_one_year_and_null_without_a_linked_author():
    keys = pl.DataFrame(
        {"deputy_id": [1, 1, 2], "cd_ibge": [A, A, A], "year": [2015, 2016, 2015]},
        schema={"deputy_id": pl.Int64, "cd_ibge": pl.Utf8, "year": pl.Int64},
    )
    pay = pl.DataFrame(
        {
            "deputy_id": [1, 1, 2],
            "cd_ibge": [A, A, A],
            "year": [2016, 2017, 2016],
            "value": [7.0, 3.0, 9.0],
            "pix_value": [2.0, 0.0, 9.0],
        },
        schema={
            "deputy_id": pl.Int64,
            "cd_ibge": pl.Utf8,
            "year": pl.Int64,
            "value": pl.Float64,
            "pix_value": pl.Float64,
        },
    )
    got = dbp.pay_columns(keys, pay, [1]).sort("deputy_id", "year")
    assert got["paid_next"].to_list() == [7.0, 3.0, None]
    assert got["paid_now"].to_list() == [0.0, 7.0, None]
    assert got["pix_next"].to_list() == [2.0, 0.0, None]
    assert got["author_linked"].to_list() == [True, True, False]


# --- 6. Votes at t1


@pytest.mark.parametrize("seed", SEEDS)
def test_vote_columns_through_the_cpf_link(tmp_path, work, seed):
    world, m = built(tmp_path, work, seed)
    pairs = output(world, m, "pairs.parquet")
    a = pair(pairs, 1, A)  # N1 in 2018: 80 of 800 valid votes in A
    assert a["ran_t1"] is True
    assert (a["votes_t1"], a["valid_t1"]) == (80, 800)
    assert a["share_t1"] == pytest.approx(0.1)
    assert a["d_share"] == pytest.approx(0.1 - 0.05)
    b = pair(pairs, 1, B)  # ran, but won no vote in B
    assert (b["ran_t1"], b["votes_t1"], b["valid_t1"]) == (True, 0, 1000)
    assert b["share_t1"] == 0.0 and b["d_share"] == pytest.approx(-0.5)
    gone = pair(pairs, 2, B)  # CPF not on the 2018 ballot
    assert gone["ran_t1"] is False and gone["votes_t1"] is None
    assert gone["share_t1"] is None and gone["d_share"] is None
    nocpf = pair(pairs, 3, C)  # empty CPF
    assert nocpf["ran_t1"] is False and nocpf["share_t1"] is None and nocpf["d_share"] is None
    six = pair(pairs, 6, B)  # t0 = 2018, t1 = 2022: 200 of 1000, from 300 of 1000
    assert six["ran_t1"] is True and six["d_share"] == pytest.approx(-0.1)
    seven = pair(pairs, 7, A)  # t0 = 2022, t1 = 2026: 400 of 1000, from 300 of 1000
    assert seven["share_t0"] == pytest.approx(0.3)
    assert seven["share_t1"] == pytest.approx(0.4) and seven["d_share"] == pytest.approx(0.1)


def test_next_election_without_votes_in_a_town():
    base = pl.DataFrame(
        {
            "deputy_id": [1],
            "sq": ["a"],
            "cd_ibge": [A],
            "share_t0": [0.2],
        }
    )
    linked = pl.DataFrame({"sq": ["a"], "uf": ["RO"], "cpf": [cpf(1)]})
    cand1 = pl.DataFrame({"sq": ["z"], "uf": ["RO"], "cpf": [cpf(1)]})
    votes1 = pl.DataFrame(
        {"uf": ["RO"], "sq": ["z"], "cd_ibge": [B], "votes": [10]},
        schema={"uf": pl.Utf8, "sq": pl.Utf8, "cd_ibge": pl.Utf8, "votes": pl.Int64},
    )
    got, unlinked = dbp.next_election(base, linked, cand1, votes1)
    assert unlinked == 0
    row = got.row(0, named=True)
    assert row["ran_t1"] is True and row["votes_t1"] == 0
    assert row["valid_t1"] is None and row["share_t1"] is None and row["d_share"] is None


# --- 7. Identifiers, the catalog entry and the hash


@pytest.mark.parametrize("seed", SEEDS)
def test_no_name_cpf_or_author_code_in_any_output_or_note(tmp_path, work, seed):
    world, m = built(tmp_path, work, seed)
    texts = [m["notes"].upper()]
    for f in m["files"]:
        frame = pl.read_parquet(io.BytesIO(world.store.read_bytes(f["path"])))
        texts += [name.upper() for name in frame.columns]
        for column in frame.columns:
            if frame.schema[column] == pl.Utf8:
                texts += [str(x).upper() for x in frame[column].drop_nulls().unique()]
    blob = "\n".join(texts)
    for token in FORBIDDEN:
        assert token.upper() not in blob, token
    # counts only: the notes carry no town name either
    for name in MUNIS["name_ibge"]:
        assert name.upper() not in m["notes"].upper()


def test_catalog_entry_is_derived_and_not_sealed():
    entry_ = dataset("deputy_base_panel")
    assert entry_["derived"] == "data/derived/deputy_base_panel/"
    assert "sealed" not in entry_
    assert entry_["contract"] == "data/contracts/deputy_base_panel.md"
    assert Path(dbp.__file__).parents[3].joinpath(entry_["contract"]).exists()


def test_the_hash_changes_with_the_code_and_with_an_input():
    files = [{"sha256": "aa"}, {"sha256": "bb"}]
    base = dbp.input_hash(files, ["s1", "s2"], code=["x", "y"])
    assert dbp.input_hash(list(reversed(files)), ["s1", "s2"], code=["x", "y"]) == base
    assert dbp.input_hash(files, ["s1", "s2"], code=["x", "y2"]) != base
    assert (
        dbp.input_hash([{"sha256": "aa"}, {"sha256": "cc"}], ["s1", "s2"], code=["x", "y"]) != base
    )
    assert dbp.input_hash(files, ["s1", "s3"], code=["x", "y"]) != base
    assert len(dbp.code_sources()) == len(dbp.CODE_MODULES)


def test_code_modules_include_the_modules_the_build_takes_code_from():
    names = {p.name for p in dbp.CODE_MODULES}
    assert names >= {
        "deputy_base_panel.py",
        "amendments_panel.py",
        "rain_exposure.py",
        "municipalities.py",
        "ods.py",
        "place_outcomes.py",
        "polling_place_tenure.py",
        "cell_outcomes.py",
    }


def test_same_inputs_same_path_and_unchanged(tmp_path, work):
    world, first = built(tmp_path, work)
    world.store.create(first["gcs_prefix"] + MANIFEST_NAME, b'{"status": "created"}')
    assert world.run(work)["status"] == "unchanged"


# --- 8. A failing check uploads nothing


def uploaded(world: World) -> list[str]:
    return [p for p in world.store.list("") if p.startswith(DERIVED)]


def test_two_p99_values_for_a_town_stop_the_build_and_upload_nothing(tmp_path, work):
    world = World(tmp_path, p99_clash=True)
    with pytest.raises(BuildError, match="more than one p99_mm"):
        world.run(work)
    assert uploaded(world) == []


def test_a_town_missing_from_the_dtb_stops_the_build_and_uploads_nothing(tmp_path, work):
    world = World(tmp_path, dtb_skip=B)
    with pytest.raises(BuildError, match="no intermediate region"):
        world.run(work)
    assert uploaded(world) == []


def read_profile(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def test_a_repeated_cd_tse_writes_its_profile_before_it_stops(tmp_path, work, monkeypatch):
    target = tmp_path / "profile.json"
    monkeypatch.setenv("TERRAIN_PROFILE_OUT", str(target))
    world = World(tmp_path, muni_clash=True)
    with pytest.raises(BuildError, match="share a cd_tse"):
        world.run(work)
    assert uploaded(world) == []
    got = read_profile(target)
    assert got["check"] == "deputy_base_muni"
    assert ["all", "duplicate", 2] in got["counts"]


def test_a_repeated_candidacy_writes_its_profile_before_it_stops(tmp_path, monkeypatch):
    target = tmp_path / "profile.json"
    monkeypatch.setenv("TERRAIN_PROFILE_OUT", str(target))
    store = MemoryStore()
    twice = pl.DataFrame({"sq": ["a", "a", "b"], "cargo": [6, 6, 6]})
    monkeypatch.setattr(dbp, "_candidacies", lambda *a, **k: twice)
    general = {("consulta_cand", y): {} for y in (2010, 2014, 2018)}
    with pytest.raises(BuildError, match="repeat a candidacy"):
        dbp._term(
            2014,
            store,
            general,
            pl.DataFrame(),
            pl.DataFrame(),
            pl.DataFrame(),
            pl.DataFrame(),
            pl.DataFrame(),
            tmp_path,
        )
    got = read_profile(target)
    assert got["check"] == "deputy_base_cand"
    assert ["2014", "duplicate", 2] in got["counts"]
    assert ["2014", "ok", 1] in got["counts"]


def test_a_bad_dtb_code_writes_its_profile_before_it_stops(tmp_path, monkeypatch):
    target = tmp_path / "profile.json"
    monkeypatch.setenv("TERRAIN_PROFILE_OUT", str(target))
    head = ["UF", "Código Município Completo", "Região Geográfica Intermediária"]
    bad = ods.write_ods(tmp_path / "x.ods", {"S": [head, ["11", A, "R"], ["11", "12", "R"]]})
    with pytest.raises(BuildError, match="7-digit"):
        dbp.read_rgint(bad.read_bytes())
    got = read_profile(target)
    assert got["check"] == "deputy_base_dtb"
    assert ["all", "unparseable", 1] in got["counts"]
    assert ["all", "ok", 1] in got["counts"]
    twice = ods.write_ods(tmp_path / "y.ods", {"S": [head, ["11", A, "R"], ["11", A, "S"]]})
    with pytest.raises(BuildError, match="appear twice"):
        dbp.read_rgint(twice.read_bytes())
    assert ["all", "duplicate", 1] in read_profile(target)["counts"]


def test_a_missing_input_file_stops_the_build(tmp_path, work):
    world = World(tmp_path)
    world.manifests["towns"]["files"] = world.manifests["towns"]["files"][:1]
    with pytest.raises(BuildError, match="expected one file ending"):
        world.run(work)
    assert uploaded(world) == []


def test_a_missing_column_stops_the_build(tmp_path, work):
    world = World(tmp_path)
    blob = parquet(pl.DataFrame({"cd_ibge": [A], "year": [2016]}))
    path = world.manifests["towns"]["files"][0]["path"]
    world.store._objects[path] = blob  # replace the staged file and its SHA-256
    world.manifests["towns"]["files"][0] = entry(path, blob)
    with pytest.raises(BuildError, match="lacks"):
        world.run(work)
    assert uploaded(world) == []


def test_the_wrong_set_of_speech_acquires_stops(tmp_path, work):
    world = World(tmp_path)
    world.manifests["speech"] = world.manifests["speech"][:3]
    with pytest.raises(BuildError, match="expected the acquires"):
        world.run(work)


def test_the_payment_check_stops_a_cgu_file_without_the_late_months(tmp_path, work):
    world = World(tmp_path)
    late = [p for p in PAYMENTS if p[4] != "2026/09"]
    cgu = make_zip(
        {
            "EmendasParlamentares.csv": csv_bytes(
                ["Código da Emenda", "Ano da Emenda"],
                [(c, c[:4]) for c in sorted({p[0] for p in late})],
                "utf-8",
            ),
            "EmendasParlamentares_PorFavorecido.csv": csv_bytes(CGU_HEADER, late, "utf-8"),
        }
    )
    path = world.manifests["cgu"]["files"][0]["path"]
    world.store._objects[path] = cgu
    world.manifests["cgu"]["files"][0] = entry(path, cgu)
    with pytest.raises(BuildError, match="latest payment month"):
        world.run(work)
    assert uploaded(world) == []


def good_tables(world: World, m: dict[str, Any]) -> dict[str, pl.DataFrame]:
    return {name: output(world, m, name) for name in dbp.OUTPUTS}


def test_output_checks_refuse_what_the_contract_forbids(tmp_path, work):
    world, m = built(tmp_path, work)
    explore = frozenset({A, B, C, D})
    tables = good_tables(world, m)
    dbp.check_outputs(tables, explore)  # the real output passes

    def broken(name: str, frame: pl.DataFrame) -> dict[str, pl.DataFrame]:
        return {**tables, name: frame}

    pairs, years, pre = (
        tables[n] for n in ("pairs.parquet", "pair_years.parquet", "pre_pair_years.parquet")
    )
    cases = {
        "columns differ": broken("pairs.parquet", pairs.drop("rgint")),
        "twice pair": broken("pairs.parquet", pl.concat([pairs, pairs.head(1)])),
        "twice pair-year": broken("pair_years.parquet", pl.concat([years, years.head(1)])),
        "twice pre": broken("pre_pair_years.parquet", pl.concat([pre, pre.head(1)])),
        "outside list": broken("pairs.parquet", pairs.with_columns(pl.lit(OUT).alias("cd_ibge"))),
        "share below": broken("pairs.parquet", pairs.with_columns(pl.lit(0.049).alias("share_t0"))),
        "share above": broken("pairs.parquet", pairs.with_columns(pl.lit(1.5).alias("share_t0"))),
        "negative payment": broken(
            "pair_years.parquet", years.with_columns(pl.lit(-1.0).alias("paid_now"))
        ),
    }
    for frames in cases.values():
        with pytest.raises(BuildError):
            dbp.check_outputs(frames, explore)


def test_an_output_check_failure_writes_only_counts_to_the_profile(tmp_path, work, monkeypatch):
    world, m = built(tmp_path, work)
    tables = good_tables(world, m)
    target = tmp_path / "profile.json"
    monkeypatch.setenv("TERRAIN_PROFILE_OUT", str(target))
    bad = {**tables, "pairs.parquet": pl.concat([tables["pairs.parquet"]] * 2)}
    with pytest.raises(BuildError):
        dbp.check_outputs(bad, frozenset({A, B, C, D}))
    text = target.read_text(encoding="utf-8")
    assert "duplicate" in text and A not in text and "RO" not in text


# --- 9. Random inputs


@pytest.mark.parametrize("seed", SEEDS)
def test_random_votes_give_the_exact_five_percent_rule(seed):
    rng = random.Random(seed)
    others = rng.randint(100, 5000)
    mine = rng.randint(1, 400)
    votes = pl.DataFrame(
        {"sq": ["me", "other"], "cd_ibge": [A, A], "votes": [mine, others]},
        schema={"sq": pl.Utf8, "cd_ibge": pl.Utf8, "votes": pl.Int64},
    )
    link = pl.DataFrame({"deputy_id": [1], "sq": ["me"]})
    cands = pl.DataFrame({"sq": ["me"], "elected": [False]})
    got = dbp.base_votes(votes, link, cands)
    assert (got.height == 1) == (mine * 20 >= mine + others)
    if got.height:
        assert got["share_t0"][0] == pytest.approx(mine / (mine + others))
        assert got["share_t0"][0] >= 0.05 - 1e-12


@pytest.mark.parametrize("seed", SEEDS)
def test_random_rain_agrees_with_a_direct_count(seed):
    rng = np.random.default_rng(seed)
    n = 4
    codes = [f"t{i}" for i in range(n)]
    precip = rng.gamma(2.0, 5.0, size=(n, dbp.RAIN_MONTHS))
    p99 = np.quantile(precip[:, :360], 0.99, axis=1)
    monthly = pl.DataFrame(
        {
            "cd_ibge": np.repeat(codes, dbp.RAIN_MONTHS),
            "year": np.tile(np.repeat(np.arange(1981, 2025), 12), n),
            "month": np.tile(np.tile(np.arange(1, 13), 44), n),
            "precip_mm": precip.ravel(),
        }
    ).cast({"year": pl.Int64, "month": pl.Int64})
    rain = dbp.rain_arrays(monthly, pl.DataFrame({"cd_ibge": codes, "p99_mm": p99}), codes)
    got = dbp.rain_year(rain, [2016]).sort("cd_ibge")
    cols = slice((2016 - 1981) * 12, (2016 - 1981) * 12 + 12)
    expected = (precip[:, cols] > p99[:, None]).sum(axis=1)
    assert got["months_above_p99"].to_list() == expected.tolist()
    assert got["shock"].to_list() == (expected > 0).tolist()
    ratio = (precip[:, cols] / p99[:, None]).max(axis=1)
    assert got["max_ratio"].to_list() == pytest.approx(ratio.tolist())
    term = dbp.rain_term(rain, 2014).sort("cd_ibge")
    first, last = dbp.term_window(2014)
    window = precip[:, first : last + 1]
    assert term["shock_term"].to_list() == (window > p99[:, None]).any(axis=1).tolist()
    assert term["term_months"].to_list() == [45] * n


def test_read_rgint_finds_the_header_row_and_stops_on_a_bad_code(tmp_path):
    rows = [
        ["note"],
        ["UF", "Código Município Completo", "Região Geográfica Intermediária"],
        ["11", A, "Porto Velho"],
        ["11", B, "Ji-Paraná"],
    ]
    path = ods.write_ods(tmp_path / "x.ods", {"S": rows})
    got = dbp.read_rgint(path.read_bytes())
    assert got.sort("cd_ibge").rows() == [(A, "Porto Velho"), (B, "Ji-Paraná")]
    bad = ods.write_ods(tmp_path / "y.ods", {"S": [*rows, ["11", "12", "x"]]})
    with pytest.raises(BuildError, match="7-digit"):
        dbp.read_rgint(bad.read_bytes())
    nohead = ods.write_ods(tmp_path / "z.ods", {"S": [["a", "b"]]})
    with pytest.raises(BuildError, match="no header row"):
        dbp.read_rgint(nohead.read_bytes())


def test_pipeline_script_builds_its_manifest_list():
    source = (
        Path(dbp.__file__).parents[3] / "pipeline" / "build" / "deputy_base_panel.py"
    ).read_text(encoding="utf-8")
    for name in (
        "tse_general",
        "camara_deputies",
        "camara_speech_towns",
        "cgu_amendments",
        "rain_exposure",
        "municipalities",
        "ibge_municipalities",
    ):
        assert f'"{name}"' in source
