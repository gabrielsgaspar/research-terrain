"""The CGU audits acquire (idea "audit memory") on synthetic CSV bytes. No network, no GCS.

Every id, title, unit, town and value is made up here.
"""

import csv
import gzip
import io
import json
import random
from collections import Counter
from contextlib import contextmanager
from datetime import date
from pathlib import Path

import pytest

from terrain import cgu_audits as ca
from terrain.acquire import AcquireError
from terrain.catalog import dataset
from terrain.http import Headers, HTTPStatusError
from terrain.manifest import validate_manifest
from terrain.siconfi import GaveUp
from terrain.storage import MemoryStore

REPO = Path(__file__).resolve().parents[1]
URL = "https://cgu.example.test/Auditorias/Auditorias.csv"
ROOT = "data/raw/cgu/audits/"
SEEDS = [0, 1, 2, 3, 4, 5]
TODAY = date(2026, 12, 19)

HEADERS = [
    "Id da Tarefa",
    "Título do Relatório",
    "Data de Publicação",
    "Id da Auditoria",
    "Sigla da Unidade Auditada",
    "Nome da Unidade Auditada",
    "Sigla do Órgão Superior",
    "Nome do Órgão Superior",
    "UF",
    "Município",
    "Tipo de Serviço",
    "Linha de Ação",
    "Grupo de Atividade",
    "Edição Programa Sorteio / FEF",
]
STORED = {
    "Id da Tarefa": "id_tarefa",
    "Id da Auditoria": "id_auditoria",
    "Data de Publicação": "data_publicacao",
    "UF": "uf",
    "Município": "municipio",
    "Tipo de Serviço": "tipo_servico",
    "Linha de Ação": "linha_acao",
    "Grupo de Atividade": "grupo_atividade",
    "Edição Programa Sorteio / FEF": "edicao_sorteio_fef",
}
# Words that sit only in the columns that must never be stored, logged or noted.
SECRET_WORDS = ("FULANO", "RELATORIO SECRETO", "PREFEITURA DE TESTE", "PMT", "MINISTERIO X", "MX")
TOWNS = [("RO", "São João do Teste"), ("SP", "Açaí Paulista"), ("CE", "Vila Fictícia")]
EDITIONS = ["", "", "38º Sorteio", "40º Sorteio", "FEF 3º Ciclo"]
TIPOS = ["Auditoria", "Avaliação", "Apuração"]
LINHAS = ["Fiscalização", "Gestão", ""]


def make_rows(rng: random.Random, n: int = 40) -> list[dict[str, str]]:
    rows = []
    for i in range(n):
        uf, town = rng.choice(TOWNS)
        if rng.random() < 0.2:
            town = ""  # an audit of a federal body: no town
        year = rng.choice([2009, 2014, 2015, 2021])
        rows.append(
            {
                "Id da Tarefa": str(1000 + i),
                "Título do Relatório": f"RELATORIO SECRETO do FULANO; nº {i}, com vírgula",
                "Data de Publicação": f"{rng.randint(1, 28):02d}/{rng.randint(1, 12):02d}/{year}",
                "Id da Auditoria": str(5000 + i // 2),
                "Sigla da Unidade Auditada": "PMT",
                "Nome da Unidade Auditada": "PREFEITURA DE TESTE",
                "Sigla do Órgão Superior": "MX",
                "Nome do Órgão Superior": "MINISTERIO X",
                "UF": uf,
                "Município": town,
                "Tipo de Serviço": rng.choice(TIPOS),
                "Linha de Ação": rng.choice(LINHAS),
                "Grupo de Atividade": "Grupo A",
                "Edição Programa Sorteio / FEF": rng.choice(EDITIONS),
            }
        )
    return rows


def make_csv(
    rows: list[dict[str, str]],
    *,
    encoding: str = "utf-8-sig",
    sep: str = ";",
    headers: list[str] | None = None,
    rename: dict[str, str] | None = None,
    header_line: bool = True,
) -> bytes:
    headers = list(headers or HEADERS)
    out = io.StringIO()
    writer = csv.writer(out, delimiter=sep, lineterminator="\r\n")
    if header_line:
        writer.writerow([(rename or {}).get(h, h) for h in headers])
    for row in rows:
        writer.writerow([row[h] for h in headers])
    return out.getvalue().encode(encoding)


class FakeHost:
    """Serves `body` through `get` only: the acquire must not use another call."""

    def __init__(self, body: bytes, *, length: bool = True, fail: int = 0, short: int = 0):
        self.body, self.length, self.fail, self.short = body, length, fail, short
        self.calls = 0

    @contextmanager
    def get(self, url: str):
        assert url == URL
        self.calls += 1
        if self.fail:
            self.fail -= 1
            raise HTTPStatusError("GET", url, 503, "Service Unavailable")
        body = self.body
        if self.short:
            self.short -= 1
            body = body[: len(body) // 2]
        headers = Headers("Sat, 05 Dec 2026 10:00:00 GMT", '"abc"', len(self.body))
        if not self.length:
            headers = Headers("", "", None)
        yield headers, io.BytesIO(body)


def entry(**cfg) -> dict:
    block = {"url": URL, "max_mb": 200, "tries": 3, "tries_429": 4}
    block.update(cfg)
    return {"name": "cgu_audits", "gcs": ROOT, "cgu_audits": block}


def run(host, tmp_path, store=None, **cfg):
    store = store if store is not None else MemoryStore()
    sleeps: list[float] = []
    manifest = ca.acquire(
        store,
        host,
        entry(**cfg),
        TODAY,
        tmp_path / "work",
        "abc1234",
        sleep=sleeps.append,
        clock=lambda: 0.0,
    )
    return manifest, store, sleeps


def stored_rows(store: MemoryStore, manifest: dict) -> list[dict]:
    data = store.read_bytes(manifest["files"][0]["path"])
    return [json.loads(line) for line in gzip.decompress(data).decode("utf-8").splitlines()]


def expected(rows: list[dict[str, str]]) -> list[dict]:
    return [{out: row[src] for src, out in STORED.items()} for row in rows]


def everything_written(store: MemoryStore, manifest: dict) -> str:
    """Every byte that leaves the acquire: the stored rows and the manifest."""
    return json.dumps(stored_rows(store, manifest), ensure_ascii=False) + json.dumps(
        manifest, ensure_ascii=False
    )


@pytest.mark.parametrize("seed", SEEDS)
@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-8", "cp1252"])
@pytest.mark.parametrize("sep", [";", ",", "\t"])
def test_reads_each_encoding_and_separator(tmp_path, seed, encoding, sep):
    rows = make_rows(random.Random(seed))
    host = FakeHost(make_csv(rows, encoding=encoding, sep=sep))
    manifest, store, _ = run(host, tmp_path)

    assert manifest["status"] == "created"
    assert validate_manifest(manifest, stage="acquire", dataset="cgu_audits") == []
    assert manifest["gcs_prefix"] == ROOT + "2026-12-19/"
    got = stored_rows(store, manifest)
    assert got == expected(rows)  # accents survive, order kept
    assert all(tuple(sorted(r)) == tuple(sorted(ca.COLUMNS)) for r in got)

    notes = manifest["notes"]
    found = "utf-8-sig" if encoding.startswith("utf-8") else "cp1252"
    assert f"Encoding found: {found}." in notes
    assert f"Separator found: {sep!r}." in notes
    assert f"Rows received: {len(rows)}. Rows written: {len(rows)}." in notes
    assert manifest["sources"][0]["url"] == URL
    assert manifest["sources"][0]["bytes"] == len(host.body)
    assert manifest["sources"][0]["rows"] == len(rows)
    assert not (tmp_path / "work" / "source.csv").exists()  # the source copy is deleted


@pytest.mark.parametrize("seed", SEEDS)
def test_notes_counts(tmp_path, seed):
    rows = make_rows(random.Random(seed), n=60)
    manifest, _, _ = run(FakeHost(make_csv(rows)), tmp_path)
    notes = manifest["notes"]

    with_edition = [r for r in rows if r["Edição Programa Sorteio / FEF"]]
    assert f"Rows with a non-empty edition: {len(with_edition)}." in notes
    editions = Counter(r["Edição Programa Sorteio / FEF"] for r in with_edition)
    for value, n in editions.items():
        assert f"'{value}'={n}" in notes
    assert f"Distinct edition values ({len(editions)};" in notes
    years = Counter(r["Data de Publicação"][-4:] for r in rows)
    per_year = ", ".join(f"{y}={n}" for y, n in sorted(years.items()))
    assert f"Rows per publication year: {per_year}." in notes
    empty = sum(1 for r in rows if not r["Município"])
    assert f"Rows with empty municipality: {empty}." in notes
    pairs = {(r["UF"], r["Município"]) for r in with_edition if r["Município"]}
    assert f"with a non-empty edition: {len(pairs)}." in notes
    for value, n in Counter(r["Tipo de Serviço"] for r in rows).items():
        assert f"'{value}'={n}" in notes
    assert f"'<empty>'={sum(1 for r in rows if not r['Linha de Ação'])}" in notes
    assert f"Distinct id_tarefa: {len(rows)}. Distinct id_auditoria: {len(rows) // 2}." in notes
    assert "Raw header names (14): 'Id da Tarefa', 'Título do Relatório'," in notes
    assert "digits only: none" in notes
    assert "no outcome data" in notes and "not split by sample half" in notes


@pytest.mark.parametrize("seed", SEEDS)
def test_headers_renamed_shuffled_and_without_accents(tmp_path, seed):
    rng = random.Random(seed)
    rows = make_rows(rng)
    headers = list(HEADERS)
    rng.shuffle(headers)
    rename = {
        "Id da Tarefa": "ID_TAREFA",
        "Id da Auditoria": " id  auditoria ",
        "Data de Publicação": "DATA DE PUBLICACAO",
        "UF": "uf",
        "Município": "MUNICIPIO",
        "Tipo de Serviço": "Tipo de Servico",
        "Linha de Ação": "LINHA DE AÇÃO",
        "Grupo de Atividade": "Grupo de Atividade.",
        "Edição Programa Sorteio / FEF": "Edicao Programa Sorteio/FEF",
    }
    body = make_csv(rows, headers=headers, rename=rename, encoding="cp1252")
    manifest, store, _ = run(FakeHost(body), tmp_path)
    assert stored_rows(store, manifest) == expected(rows)
    assert "municipio<-'MUNICIPIO'" in manifest["notes"]


def test_edition_matched_by_either_word(tmp_path):
    for name in ("Edição FEF", "Sorteio"):
        rows = make_rows(random.Random(1))
        body = make_csv(rows, rename={"Edição Programa Sorteio / FEF": name})
        manifest, store, _ = run(FakeHost(body), tmp_path / name[:3])
        assert stored_rows(store, manifest) == expected(rows)


def test_exact_header_wins_over_a_longer_one(tmp_path):
    rows = make_rows(random.Random(2))
    for row in rows:
        row["UF do Órgão"] = "DF"
    body = make_csv(rows, headers=[*HEADERS, "UF do Órgão"])
    manifest, store, _ = run(FakeHost(body), tmp_path)
    assert stored_rows(store, manifest) == expected(rows)

    two = make_csv(rows, headers=[*HEADERS, "UF do Órgão"], rename={"UF": "UF da Unidade"})
    with pytest.raises(AcquireError, match="more than one header matches uf") as err:
        run(FakeHost(two), tmp_path / "two")
    assert not any(word in str(err.value) for word in SECRET_WORDS)


@pytest.mark.parametrize("seed", SEEDS)
@pytest.mark.parametrize(
    ("gone", "named"),
    [
        (["UF"], "uf"),
        (["Município"], "municipio"),
        (["Edição Programa Sorteio / FEF"], "edicao_sorteio_fef"),
        (["Data de Publicação"], "data_publicacao"),
        (["Tipo de Serviço", "Linha de Ação"], "tipo_servico or linha_acao"),
    ],
)
def test_missing_needed_column_names_only_headers(tmp_path, seed, gone, named):
    rows = make_rows(random.Random(seed))
    headers = [h for h in HEADERS if h not in gone]
    host = FakeHost(make_csv(rows, headers=headers, encoding="cp1252"))
    store = MemoryStore()
    with pytest.raises(AcquireError) as err:
        run(host, tmp_path, store)
    text = str(err.value)
    assert f"needed columns not found: {named}." in text
    assert "encoding cp1252, separator ';'" in text
    for h in headers:
        assert f"'{h}'" in text
    # header names only: no value of any row
    assert not any(word in text for word in SECRET_WORDS)
    assert not any(town in text for _, town in TOWNS)
    assert "Sorteio" not in text or "Edição Programa Sorteio / FEF" in headers
    assert store.list("") == []
    assert not (tmp_path / "work" / "source.csv").exists()


def test_optional_columns_may_be_absent(tmp_path):
    rows = make_rows(random.Random(3))
    gone = {"Id da Tarefa", "Id da Auditoria", "Grupo de Atividade", "Linha de Ação"}
    body = make_csv(rows, headers=[h for h in HEADERS if h not in gone])
    manifest, store, _ = run(FakeHost(body), tmp_path)
    want = expected(rows)
    for row in want:
        for src in gone:
            row[STORED[src]] = None
    assert stored_rows(store, manifest) == want
    assert (
        "(null in every row): id_tarefa, id_auditoria, linha_acao, grupo_atividade."
        in manifest["notes"]
    )


def test_no_header_line_shows_nothing_of_the_first_line(tmp_path):
    rows = make_rows(random.Random(4))
    store = MemoryStore()
    with pytest.raises(AcquireError, match="no expected column name") as err:
        run(FakeHost(make_csv(rows, header_line=False)), tmp_path, store)
    assert not any(word in str(err.value) for word in SECRET_WORDS)
    assert "1000" not in str(err.value)
    assert store.list("") == []


def test_one_header_for_two_columns_stops(tmp_path):
    rows = make_rows(random.Random(4))
    headers = [h for h in HEADERS if h != "Id da Auditoria"]
    body = make_csv(rows, headers=headers, rename={"Id da Tarefa": "Id da Tarefa / Auditoria"})
    with pytest.raises(AcquireError, match="one header matches more than one stored column"):
        run(FakeHost(body), tmp_path)


def test_empty_file(tmp_path):
    with pytest.raises(AcquireError, match="the file is empty"):
        run(FakeHost(b"\r\n\r\n"), tmp_path)
    header_only = make_csv([])
    with pytest.raises(AcquireError, match="no row could be written"):
        run(FakeHost(header_only), tmp_path / "b")


@pytest.mark.parametrize("length", [True, False])
def test_size_cap(tmp_path, length):
    rows = make_rows(random.Random(5), n=20000)
    body = make_csv(rows)
    assert len(body) > 1024 * 1024
    host = FakeHost(body, length=length)
    store = MemoryStore()
    with pytest.raises(AcquireError, match="larger than the cap of 1048576 bytes") as err:
        run(host, tmp_path, store, max_mb=1)
    assert "nothing stored" in str(err.value)
    assert host.calls == 1  # not retried
    assert store.list("") == []


def test_settings_bounds():
    assert ca.settings(entry()).max_bytes == 200 * 1024 * 1024
    for bad in ({"max_mb": 201}, {"max_mb": 0}, {"tries": 0}, {"tries_429": True}):
        with pytest.raises(AcquireError):
            ca.settings(entry(**bad))
    with pytest.raises(AcquireError, match="https"):
        ca.settings(entry(url="http://cgu.example.test/a.csv"))


def test_short_body_and_http_errors_are_retried(tmp_path):
    rows = make_rows(random.Random(6))
    host = FakeHost(make_csv(rows), fail=1, short=1)
    manifest, store, sleeps = run(host, tmp_path)
    assert host.calls == 3
    assert sleeps == [2.0, 4.0]
    assert stored_rows(store, manifest) == expected(rows)

    dead = FakeHost(make_csv(rows), fail=9)
    with pytest.raises(GaveUp, match="HTTP 503"):
        run(dead, tmp_path / "dead")
    assert dead.calls == 3


@pytest.mark.parametrize("seed", SEEDS)
def test_second_run_fetches_nothing(tmp_path, seed):
    rows = make_rows(random.Random(seed))
    host = FakeHost(make_csv(rows))
    first, store, _ = run(host, tmp_path)
    from terrain.manifest import write_manifest

    write_manifest(first, store, tmp_path / "m.json")
    before = {p: store.read_bytes(p) for p in store.list("")}

    other = FakeHost(make_csv(make_rows(random.Random(seed + 100))))
    second, _, _ = run(other, tmp_path, store)
    assert other.calls == 0
    assert second["status"] == "unchanged"
    assert second["files"] == first["files"]
    assert second["notes"] == first["notes"]
    assert {p: store.read_bytes(p) for p in store.list("")} == before


@pytest.mark.parametrize("seed", SEEDS)
def test_same_bytes_give_the_same_file(tmp_path, seed):
    body = make_csv(make_rows(random.Random(seed)))
    a, _, _ = run(FakeHost(body), tmp_path / "a")
    b, _, _ = run(FakeHost(body), tmp_path / "b")
    assert a["files"][0]["sha256"] == b["files"][0]["sha256"]
    assert a["notes"] == b["notes"]


@pytest.mark.parametrize("seed", SEEDS)
@pytest.mark.parametrize("encoding", ["utf-8-sig", "cp1252"])
@pytest.mark.parametrize("sep", [";", ","])
def test_title_and_unit_names_never_leave(tmp_path, seed, encoding, sep):
    rng = random.Random(seed)
    headers = list(HEADERS)
    rng.shuffle(headers)
    rows = make_rows(rng)
    manifest, store, _ = run(
        FakeHost(make_csv(rows, encoding=encoding, sep=sep, headers=headers)), tmp_path
    )
    out = everything_written(store, manifest)
    assert not any(word in out for word in SECRET_WORDS)
    assert [p.rsplit("/", 1)[1] for p in store.list("")] == [ca.FILE]
    assert set().union(*stored_rows(store, manifest)) == set(ca.COLUMNS)
    forbidden = {"titulo", "relatorio", "nome", "sigla", "unidade", "orgao"}
    for column in ca.COLUMNS:
        assert not forbidden & set(column.split("_"))


def test_rows_with_another_number_of_fields_are_not_written(tmp_path):
    rows = make_rows(random.Random(7), n=10)
    good = make_csv(rows).decode("utf-8-sig")
    # an unquoted separator in a title shifts every later field of that row
    broken = ";".join(["9", "RELATORIO SECRETO; do FULANO", *["x"] * 12])
    body = (good + broken + "\r\n" + "\r\n").encode("utf-8-sig")
    manifest, store, _ = run(FakeHost(body), tmp_path)
    assert stored_rows(store, manifest) == expected(rows)
    assert "Rows received: 12. Rows written: 10. Not written: 1 blank, 1 with" in manifest["notes"]
    assert not any(word in everything_written(store, manifest) for word in SECRET_WORDS)


def test_stray_quote_stops_with_a_line_number_only(tmp_path):
    rows = make_rows(random.Random(8), n=5)
    good = make_csv(rows).decode("utf-8-sig")
    body = (good + '7;"RELATORIO SECRETO sem fim;' + "x;" * 2000).encode("utf-8-sig")
    old = csv.field_size_limit(1000)
    try:
        with pytest.raises(AcquireError, match="CSV reader stopped at line") as err:
            run(FakeHost(body), tmp_path)
    finally:
        csv.field_size_limit(old)
    assert not any(word in str(err.value) for word in SECRET_WORDS)


def test_municipality_codes_and_identifier_shapes_in_notes(tmp_path):
    rows = make_rows(random.Random(9), n=12)
    for i, row in enumerate(rows):
        row["Município"] = "1100015" if i % 2 else "110001"
        row["Edição Programa Sorteio / FEF"] = "12345678901" if i == 0 else "E" * 80
        row["Data de Publicação"] = "2015-03-02 00:00:00" if i % 3 else "sem data"
    manifest, _, _ = run(FakeHost(make_csv(rows)), tmp_path)
    notes = manifest["notes"]
    assert "digits only: 6 with 6 digits, 6 with 7 digits" in notes
    assert "12345678901" not in notes and "'<digits>'=1" in notes
    assert f"'{'E' * 60}'=11" in notes and "E" * 61 not in notes
    assert "Rows per publication year: 2015=8, unreadable=4." in notes


def test_edition_list_is_capped(tmp_path):
    rows = make_rows(random.Random(10), n=150)
    for i, row in enumerate(rows):
        row["Edição Programa Sorteio / FEF"] = f"Sorteio {i:03d}"
    manifest, _, _ = run(FakeHost(make_csv(rows)), tmp_path)
    notes = manifest["notes"]
    assert "Distinct edition values (150;" in notes
    assert "'Sorteio 119'=1; and 30 more values with 30 rows" in notes
    assert "Sorteio 120" not in notes


def test_normalise_and_year():
    assert ca.normalise(" Edição  Programa Sorteio / FEF ") == "edicao programa sorteio fef"
    assert ca.normalise("MUNICÍPIO") == "municipio"
    assert ca.year_of("31/12/2015") == "2015"
    assert ca.year_of("2003-04-01T10:00:00") == "2003"
    assert ca.year_of("") == "empty"
    assert ca.year_of("12/2015") == "unreadable"
    assert ca.year_of("01/01/0001") == "unreadable"


def test_catalog_entry_contract_and_script():
    e = dataset("cgu_audits")
    assert e["gcs"] == ROOT
    cfg = ca.settings(e)
    assert cfg.url == "https://dadosabertos-download.cgu.gov.br/Auditorias/Auditorias.csv"
    assert cfg.max_bytes == 200 * 1024 * 1024
    text = (REPO / e["contract"]).read_text(encoding="utf-8")
    for column in ca.COLUMNS:
        assert f"`{column}`" in text
    for header in HEADERS:
        assert header in text
    assert "not split by sample half" in text
    assert "unverified" in text.lower()
    assert "No exploration filter applies" in text
    script = (REPO / "pipeline/acquire/cgu_audits.py").read_text(encoding="utf-8")
    assert "from terrain.cgu_audits import run" in script
    assert all(
        ca.normalise(h) and ca.match_headers(HEADERS)[0][c] == HEADERS.index(h)
        for h, c in STORED.items()
    )


def test_the_real_headers_of_the_first_run_are_matched():
    from terrain import cgu_audits

    real = [
        "IdTarefa", "Titulo", "DataPublicacao", "IdAuditoria", "SiglasUnidadesAuditadas",
        "UnidadesAuditadas", "SiglasOrgaos", "Orgaos", "UFs", "Municipios", "TipoServico",
        "LinhaAcao", "GrupoAtividade", "FEF",
    ]  # fmt: skip
    where, twice = cgu_audits.match_headers(real)
    assert twice == {}
    assert where == {
        "id_tarefa": 0,
        "data_publicacao": 2,
        "id_auditoria": 3,
        "uf": 8,
        "municipio": 9,
        "tipo_servico": 10,
        "linha_acao": 11,
        "grupo_atividade": 12,
        "edicao_sorteio_fef": 13,
    }
