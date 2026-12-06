"""The MiDES show acquire (`terrain.mides`), with a fake BigQuery session and store.

No test touches the network, GCS or BigQuery. Every value is synthetic, built here in
the shape of the REST response for `basedosdados.world_wb_mides.empenho` (Base dos Dados
metadata, 2026-12-05): legacy type names, every value a string or null, and the budget
labels in the forms the states use (a dotted code with a name, bare digits, a name
only, null). Identifiers in descriptions are made up and never reach the output.
"""

import copy
import io
import json
from datetime import date

import polars as pl
import pytest

from terrain import mides
from terrain.acquire import AcquireError
from terrain.catalog import dataset
from terrain.manifest import write_manifest
from terrain.mides import ENTRY, acquire, budget_element, subfunction_code
from terrain.storage import MemoryStore

TODAY = date(2026, 12, 6)
TYPES = {
    "sigla_uf": "STRING",
    "id_municipio": "STRING",
    "ano": "INTEGER",
    "mes": "INTEGER",
    "data": "DATE",
    "id_empenho_bd": "STRING",
    "orgao": "STRING",
    "id_unidade_gestora": "STRING",
    "elemento_despesa": "STRING",
    "funcao": "STRING",
    "subfuncao": "STRING",
    "modalidade": "STRING",
    "modalidade_licitacao": "STRING",
    "valor_inicial": "FLOAT",
    "valor_final": "FLOAT",
    "valor_anulacao": "FLOAT",
    "descricao": "STRING",
}
FAKE_CPF = "123.456.789-01"
FAKE_DOC = "98765432100"


def mrow(state, town, year, month, emp, element, subfunction, procurement, initial, final, text):
    return {
        "sigla_uf": state,
        "id_municipio": town,
        "ano": year,
        "mes": month,
        "data": f"{year}-{month:02d}-15",
        "id_empenho_bd": emp,
        "orgao": "1",
        "id_unidade_gestora": "2",
        "elemento_despesa": element,
        "funcao": "13 - Cultura",
        "subfuncao": subfunction,
        "modalidade": "Ordinário",
        "modalidade_licitacao": procurement,
        "valor_inicial": initial,
        "valor_final": final,
        "valor_anulacao": None,
        "descricao": text,
    }


ROWS = [
    # MG: element and subfunction as names only; one show by one singer, no bid.
    mrow(
        "MG",
        "3100104",
        2016,
        6,
        "a1",
        "Outros Serviços de Terceiros - Pessoa Jurídica",
        "Difusão Cultural",
        "Inexigibilidade",
        20000.0,
        20000.0,
        f"Contratação do cantor Fulano Silva para show no dia 10/06/2016, CPF {FAKE_CPF}",
    ),
    # RS: a dotted code with a name; the text names no show, so the rule drops it.
    mrow(
        "RS",
        "4300034",
        2016,
        3,
        "b1",
        "3.3.90.39.23 - Festividades e Homenagens",
        "392 - Difusão Cultural",
        None,
        9000.0,
        9000.0,
        "Aquisição de material de limpeza",
    ),
    # SP: the gross value is under the floor (the final value is not): dropped.
    mrow(
        "SP",
        "3500105",
        2016,
        7,
        "c1",
        "33903923",
        "392",
        "Inexigibilidade",
        3000.0,
        6000.0,
        "Show musical com a dupla Beltrano e Ciclano",
    ),
    # PB: gross value null, final value used; stage and sound: a bundle, written.
    mrow(
        "PB",
        "2500106",
        2015,
        12,
        "d1",
        "339039",
        None,
        "Pregão",
        None,
        8000.0,
        "Locação de palco e sonorização para show de aniversário da cidade",
    ),
    # CE: no element label at all; a procedure label with an ID-shaped number.
    mrow(
        "CE",
        "2300101",
        2016,
        2,
        "e1",
        None,
        "Difusao Cultural",
        f"Inexigibilidade {FAKE_DOC}",
        15000.0,
        15000.0,
        "Cachê da banda Forró Bom para apresentação musical no carnaval",
    ),
]
STATES = ["CE", "MG", "PB", "RS", "SP"]


class FakeResponse:
    def __init__(self, payload, status=200):
        self.payload = payload
        self.status_code = status

    def json(self):
        return self.payload


def cells(rows, columns):
    return [{"f": [{"v": None if r[c] is None else str(r[c])} for c in columns]} for r in rows]


class Session:
    """Answers the query in two pages: the first in the POST, the second on GET."""

    def __init__(self, columns, rows, split=2):
        self.columns = columns
        self.rows = rows
        self.split = split
        self.posts = []
        self.gets = []

    def post(self, url, json=None, timeout=None):
        self.posts.append(json)
        fields = [{"name": c, "type": TYPES[c]} for c in self.columns]
        return FakeResponse(
            {
                "jobComplete": True,
                "jobReference": {"projectId": "p", "jobId": "job1", "location": "US"},
                "schema": {"fields": fields},
                "totalRows": str(len(self.rows)),
                "totalBytesProcessed": "123456",
                "rows": cells(self.rows[: self.split], self.columns),
                "pageToken": "next" if len(self.rows) > self.split else None,
            }
        )

    def get(self, url, params=None, timeout=None):
        self.gets.append(params)
        return FakeResponse(
            {"jobComplete": True, "rows": cells(self.rows[self.split :], self.columns)}
        )


def entry(states=STATES, min_rows=1):
    e = copy.deepcopy(dataset(ENTRY))
    e["bigquery"]["states"] = list(states)
    e["bigquery"]["min_rows"] = min_rows
    return e


def run(store, session, tmp_path, e=None):
    return acquire(store, lambda: session, "proj", TODAY, tmp_path / "work", "abc123", e or entry())


def read_parquet(store, manifest):
    path = manifest["files"][0]["path"]
    return pl.read_parquet(io.BytesIO(store.read_bytes(path)))


@pytest.fixture
def few_rows(monkeypatch):
    """Five rows with one ID-shaped label are 20%: allow it, to test the blanking."""
    monkeypatch.setattr(mides, "MAX_ID_SHAPED_SHARE", 0.5)


def test_created_writes_deidentified_rows_and_counts(tmp_path, few_rows):
    store = MemoryStore()
    columns = dataset(ENTRY)["bigquery"]["columns"]
    session = Session(columns, ROWS)
    manifest = run(store, session, tmp_path)

    assert manifest["status"] == "created"
    assert manifest["gcs_prefix"] == "data/raw/mides/shows/2026-12-06/"
    assert session.gets and session.gets[0]["pageToken"] == "next"
    frame = read_parquet(store, manifest)
    assert "descricao" not in frame.columns
    assert frame["id_empenho_bd"].to_list() == ["e1", "a1", "d1"]  # sorted by state
    by_id = {r["id_empenho_bd"]: r for r in frame.iter_rows(named=True)}

    mg = by_id["a1"]
    assert mg["verdict"] == "one_show"
    assert mg["artist"] == "FULANO SILVA"
    assert mg["element"] == "39" and mg["element_from"] == "name"
    assert mg["subfunction"] == "392"
    assert mg["no_bid"] is True
    assert mg["show_date"] == date(2016, 6, 10)
    assert mg["data"] == date(2016, 6, 15)

    pb = by_id["d1"]
    assert pb["verdict"] == "bundle"
    assert pb["value"] == 8000.0 and pb["valor_inicial"] is None
    assert pb["element"] == "39" and pb["element_from"] == "code"

    ce = by_id["e1"]
    assert ce["modalidade_licitacao"] == ""  # ID-shaped label blanked
    assert ce["element_from"] == "none"

    blob = frame.write_csv() + json.dumps(manifest)
    for secret in (FAKE_CPF, FAKE_DOC, "Fulano Silva", "limpeza"):
        assert secret not in blob

    source = manifest["sources"][0]
    assert source["rows_received"] == 5
    assert source["rows"] == 3
    assert source["total_bytes_processed"] == 123456
    notes = manifest["notes"]
    assert "rows received: 5" in notes and "rows written: 3" in notes
    assert "RS: received=1, verdict_not_show=1" in notes
    assert "SP: below_floor=1, received=1" in notes
    assert "CE: element_none=1, id_shaped_blanked=1" in notes


def test_a_second_identical_run_is_unchanged(tmp_path, few_rows):
    store = MemoryStore()
    columns = dataset(ENTRY)["bigquery"]["columns"]
    first = run(store, Session(columns, ROWS), tmp_path)
    write_manifest(first, store, tmp_path / "manifest.json")  # as run() does after acquire()
    second = run(store, Session(columns, ROWS), tmp_path)
    assert second["status"] == "unchanged"
    assert second["gcs_prefix"] == first["gcs_prefix"]
    more = [*ROWS, dict(ROWS[0], id_empenho_bd="a2", mes=7)]  # a row more upstream
    third = run(store, Session(columns, more), tmp_path)
    assert third["status"] == "created"
    assert third["gcs_prefix"] == "data/raw/mides/shows/2026-12-06-2/"


def test_a_listed_state_without_rows_stops_before_upload(tmp_path, few_rows):
    store = MemoryStore()
    columns = dataset(ENTRY)["bigquery"]["columns"]
    with pytest.raises(AcquireError, match="no rows for the listed states PE"):
        run(store, Session(columns, ROWS), tmp_path, entry([*STATES, "PE"]))
    assert store.list("data/raw/") == []


def test_too_few_rows_stop_before_upload(tmp_path, few_rows):
    store = MemoryStore()
    columns = dataset(ENTRY)["bigquery"]["columns"]
    with pytest.raises(AcquireError, match="fewer than 6"):
        run(store, Session(columns, ROWS), tmp_path, entry(min_rows=6))
    assert store.list("data/raw/") == []


def test_many_id_shaped_labels_stop(tmp_path):
    rows = [dict(r, funcao=f"Cultura {FAKE_DOC}") for r in ROWS]
    store = MemoryStore()
    columns = dataset(ENTRY)["bigquery"]["columns"]
    with pytest.raises(AcquireError, match="11 or more digits") as err:
        run(store, Session(columns, rows), tmp_path)
    assert FAKE_DOC not in str(err.value)
    assert store.list("data/raw/") == []


def test_a_catalog_list_without_the_description_is_refused(tmp_path, few_rows):
    e = entry()
    e["bigquery"]["columns"] = [c for c in e["bigquery"]["columns"] if c != "descricao"]
    with pytest.raises(AcquireError, match="lacks columns descricao"):
        run(MemoryStore(), Session(e["bigquery"]["columns"], ROWS), tmp_path, e)


@pytest.mark.parametrize(
    "label, expected",
    [
        ("3.3.90.39.23 - Festividades e Homenagens", ("39", "23", "code")),
        ("33903605", ("36", "05", "code")),
        ("339039", ("39", "", "code")),
        ("3.3.90.30 - Material de Consumo", ("30", "", "code")),
        ("Outros Serviços de Terceiros - Pessoa Física", ("36", "", "name")),
        ("OUTROS SERVICOS DE TERCEIROS PESSOA JURIDICA", ("39", "", "name")),
        ("4.4.90.51 - Obras e Instalações", ("", "", "none")),
        ("Material de Consumo", ("", "", "none")),
        ("", ("", "", "none")),
        (None, ("", "", "none")),
    ],
)
def test_budget_element_reads_each_state_form(label, expected):
    assert budget_element(label) == expected


@pytest.mark.parametrize(
    "label, expected",
    [
        ("392 - Difusão Cultural", "392"),
        ("392", "392"),
        ("Difusão Cultural", "392"),
        ("695 - Turismo", "695"),
        ("Turismo", ""),
        (None, ""),
    ],
)
def test_subfunction_code(label, expected):
    assert subfunction_code(label) == expected


def test_the_catalog_where_clause_fetches_every_text_the_rule_could_keep():
    """The `matches` pattern is a superset of the rule's show words, after folding."""
    import re

    from terrain import showtext

    pattern = re.compile(
        next(f["matches"] for f in dataset(ENTRY)["bigquery"]["filters"] if "matches" in f)
    )
    texts = [
        "Show com a dupla X",
        "SHOWS diversos",
        "Apresentação artística do grupo Y",
        "apresentacoes musicais",
        "Cachê do artista Z",
        "Contratação artística",
        "Espetáculo musical",
        "Contratação  da\ncantora W",
        "CONTRATACAO DOS TRIO V",
        "contratação de conjunto U",
    ]
    for text in texts:
        folded = showtext.normalise(text)
        assert showtext.SHOW_WORDS.search(folded), text
        # BigQuery folds with NFKD, drops marks and upper-cases, but keeps the spacing.
        import unicodedata

        bq = "".join(
            c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)
        ).upper()
        assert pattern.search(bq), text
