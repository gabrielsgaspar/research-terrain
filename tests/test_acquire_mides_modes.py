"""The mides_mode_monthly acquire, with a fake store and session.

No test touches the network, GCS or BigQuery. Labels and towns are synthetic.
"""

import copy
import io
import json
from datetime import date

import polars as pl
import pytest

from terrain import mides_modes
from terrain.acquire import AcquireError
from terrain.bigquery import build_query, build_summary_query
from terrain.catalog import dataset
from terrain.mides_modes import MAX_ROWS, execute
from terrain.storage import MemoryStore

TODAY = date(2026, 12, 19)
STATES = ["CE", "MG", "PB", "PE", "PR", "RJ", "RS", "SC", "SP"]
COLUMNS = [
    "ano",
    "mes",
    "sigla_uf",
    "id_municipio",
    "modalidade_licitacao",
    "n_empenhos",
    "sum_valor_final",
]
KINDS = ["INTEGER", "INTEGER", "STRING", "STRING", "STRING", "INTEGER", "FLOAT"]
COUNT_PREFIX = "SELECT COUNT(*) AS n FROM"

MAIN_QUERY = (
    "SELECT ano, mes, sigla_uf, id_municipio, modalidade_licitacao, COUNT(*) AS n_empenhos, "
    "SUM(CAST(valor_final AS FLOAT64)) AS sum_valor_final FROM "
    "`basedosdados.world_wb_mides.empenho` WHERE sigla_uf IN ('CE', 'MG', 'PB', 'PE', 'PR', "
    "'RJ', 'RS', 'SC', 'SP') AND ano BETWEEN 2015 AND 2025 GROUP BY ano, mes, sigla_uf, "
    "id_municipio, modalidade_licitacao ORDER BY ano, mes, sigla_uf, id_municipio, "
    "modalidade_licitacao"
)


class RecordingStore(MemoryStore):
    def __init__(self):
        super().__init__()
        self.created: list[str] = []

    def create(self, path, data):
        super().create(path, data)
        self.created.append(path)


class FakeResponse:
    def __init__(self, payload, status=200):
        self.payload = payload
        self.status_code = status

    def json(self):
        return self.payload


class Session:
    """Answers dry runs with bytes, the count query with a number, the main query with rows."""

    def __init__(self, rows, count=None, main_bytes=10, count_bytes=10):
        self.rows = rows
        self.count = count
        self.bytes = {"main": main_bytes, "count": count_bytes}
        self.bodies: list[dict] = []

    def post(self, url, json=None, timeout=None):
        self.bodies.append(json)
        query = json["query"]
        is_count = query.startswith(COUNT_PREFIX)
        if json.get("dryRun"):
            kind = "count" if is_count else "main"
            return FakeResponse({"jobComplete": True, "totalBytesProcessed": str(self.bytes[kind])})
        job = {"projectId": "proj", "jobId": "job1", "location": "US"}
        if is_count:
            n = len(self.rows) if self.count is None else self.count
            fields = [{"name": "n", "type": "INTEGER"}]
            cells = [{"f": [{"v": str(n)}]}]
        else:
            fields = [{"name": c, "type": k} for c, k in zip(COLUMNS, KINDS, strict=True)]
            cells = [{"f": [{"v": None if v is None else str(v)} for v in r]} for r in self.rows]
        return FakeResponse(
            {
                "jobComplete": True,
                "jobReference": job,
                "schema": {"fields": fields},
                "totalRows": str(len(cells)),
                "totalBytesProcessed": "99",
                "rows": cells,
            }
        )

    def get(self, url, params=None, timeout=None):
        raise AssertionError("no paging expected")

    @property
    def real_bodies(self):
        return [b for b in self.bodies if not b.get("dryRun")]


def entry(min_rows=3):
    e = copy.deepcopy(dataset("mides_mode_monthly"))
    e["bigquery"]["min_rows"] = min_rows
    return e


def base_rows(n=300):
    """n synthetic rows, spread over the nine states, one town each."""
    return [
        [2020 + i % 3, 1 + i % 12, STATES[i % 9], f"{1000000 + i}", "Pregão", 2 + i % 5, 100.0 + i]
        for i in range(n)
    ]


def run(store, session, tmp_path, e=None, name="manifest.json"):
    return execute(
        "mides_mode_monthly",
        store,
        lambda: session,
        "proj",
        TODAY,
        tmp_path / "work",
        "abc123",
        tmp_path / name,
        e or entry(),
    )


def read(store, manifest):
    path = manifest["files"][0]["path"]
    return pl.read_parquet(io.BytesIO(store.read_bytes(path)))


def test_the_catalog_entry_and_the_two_queries():
    e = dataset("mides_mode_monthly")
    assert e["source"].startswith("World Bank, MiDES municipal commitments, via Base dos Dados")
    assert e["source"].endswith("per municipality, month and procurement-mode label in BigQuery")
    assert e["licence"] == (
        "Base dos Dados lists no licence for the table; MiDES is published by the World Bank. "
        "Only counts and sums are stored."
    )
    assert e["gcs"] == "data/raw/mides/mode_monthly/"
    assert e["contract"] == "data/contracts/mides_mode_monthly.md"
    assert e["status"] == "planned"
    assert "idea 0049" in e["notes"].lower() and "campaign 0047" in e["notes"]
    assert (
        "src/terrain/mides_modes.py" in e["notes"] and "dry-runs both queries first" in e["notes"]
    )
    bq = e["bigquery"]
    ref = dataset("mides_commitment_counts")["bigquery"]
    for key in ("endpoint", "scope", "page", "table", "location"):
        assert bq[key] == ref[key]
    assert bq["maximum_bytes_billed"] == 60_000_000_000
    assert bq["states"] == STATES
    assert bq["years"] == [2015, 2025]
    assert bq["min_rows"] == 300_000
    assert bq["aggregate"] == {
        "group_by": ["ano", "mes", "sigla_uf", "id_municipio", "modalidade_licitacao"],
        "count": "n_empenhos",
        "sums": ["valor_final"],
    }
    for absent in ("columns", "order_by", "filters", "summary"):
        assert absent not in bq
    assert build_query(bq) == MAIN_QUERY
    inner = MAIN_QUERY.split(" ORDER BY ")[0]
    assert build_summary_query(bq) == f"{COUNT_PREFIX} ({inner})"


def test_created_run_dry_runs_first_and_writes_the_columns(tmp_path):
    store = RecordingStore()
    session = Session(base_rows(), main_bytes=7_000_000_000, count_bytes=5_000_000_000)
    manifest = run(store, session, tmp_path)

    assert manifest["status"] == "created"
    assert [b.get("dryRun") for b in session.bodies[:2]] == [True, True]
    assert session.bodies[0]["query"] == MAIN_QUERY
    assert session.bodies[1]["query"].startswith(COUNT_PREFIX)
    assert all(not b.get("dryRun") for b in session.bodies[2:])
    prefix = "data/raw/mides/mode_monthly/2026-12-19/"
    assert store.created == [prefix + "mides_mode_monthly.parquet", prefix + "_MANIFEST.json"]
    frame = read(store, manifest)
    assert frame.columns == COLUMNS
    assert frame.schema["ano"] == pl.Int64 and frame.schema["n_empenhos"] == pl.Int64
    assert frame.schema["sum_valor_final"] == pl.Float64
    source = manifest["sources"][0]
    assert source["rows"] == 300
    assert source["rows_per_year"] == {"2020": 100, "2021": 100, "2022": 100}
    assert source["dry_run_bytes"] == {"main": 7_000_000_000, "count": 5_000_000_000}
    assert "dry run main: 7.00 GB, count: 5.00 GB" in manifest["notes"]
    written = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert written["status"] == "created"


@pytest.mark.parametrize("kind", ["main", "count"])
def test_a_dry_run_over_the_limit_stops_everything(tmp_path, kind):
    store = RecordingStore()
    session = Session(base_rows())
    session.bytes[kind] = 60_000_000_001
    with pytest.raises(AcquireError, match=kind):
        run(store, session, tmp_path)
    assert session.bodies and all(b["dryRun"] is True for b in session.bodies)
    assert store.created == []


def test_a_count_above_the_cap_or_below_min_rows_stops_before_the_main_query(tmp_path):
    for count, e in ((MAX_ROWS + 1, entry()), (5, entry(min_rows=10))):
        store = RecordingStore()
        session = Session(base_rows(), count=count)
        with pytest.raises(AcquireError, match=str(count)):
            run(store, session, tmp_path, e)
        sent = [b["query"] for b in session.real_bodies]
        assert len(sent) == 1 and sent[0].startswith(COUNT_PREFIX)
        assert store.created == []


def test_rows_different_from_the_count_raise(tmp_path):
    store = RecordingStore()
    session = Session(base_rows(), count=299)
    with pytest.raises(AcquireError, match="count says 299"):
        run(store, session, tmp_path)
    assert store.created == []


def test_the_cleaning(tmp_path):
    rows = base_rows()
    rows[0][4] = None  # null label
    rows[1][4] = "x" + "1" * 11  # 11 digits in a row
    rows[2][4] = "y" * 81  # 81 characters
    rows[3][4] = "z" * 80  # at the limit: kept
    rows[4][6] = None  # null sum
    # rows 0, 1 and 2 are made to share a key once their label is ""
    for r in (rows[1], rows[2]):
        r[:4] = rows[0][:4]
    rows[0][5], rows[1][5], rows[2][5] = 2, 3, 4
    rows[0][6], rows[1][6], rows[2][6] = 1.5, 2.5, 3.0
    store = RecordingStore()
    manifest = run(store, session := Session(rows), tmp_path)
    assert manifest["status"] == "created" and session.bodies

    frame = read(store, manifest)
    key = {"ano": rows[0][0], "mes": rows[0][1], "sigla_uf": "CE", "id_municipio": rows[0][3]}
    merged = frame.filter(
        (pl.col("id_municipio") == key["id_municipio"]) & (pl.col("modalidade_licitacao") == "")
    )
    assert merged.rows(named=True) == [
        {**key, "modalidade_licitacao": "", "n_empenhos": 9, "sum_valor_final": 7.0}
    ]
    assert frame.filter(pl.col("modalidade_licitacao") == "z" * 80).height == 1
    assert frame.height == 298
    null_sum = frame.filter(pl.col("id_municipio") == rows[4][3])
    assert null_sum["sum_valor_final"].to_list() == [0.0]
    assert frame["sum_valor_final"].null_count() == 0
    keys = frame.select(mides_modes.KEYS)
    assert keys.is_unique().all()
    assert keys.equals(keys.sort(mides_modes.KEYS))

    notes = manifest["notes"]
    assert "CE: rows=" in notes and "null_label=1" in notes and "blanked=2" in notes
    assert "null_value=1" in notes and "bad_key=0" in notes
    assert "x" + "1" * 11 not in notes and "y" * 81 not in notes and "Pregão" not in notes


def test_blanked_rows_above_one_percent_stop_the_run(tmp_path):
    rows = base_rows()
    for r in rows[:4]:  # 4 of 300 is above 1%
        r[4] = "1" * 11
    store = RecordingStore()
    with pytest.raises(AcquireError, match="more than 1%"):
        run(store, Session(rows), tmp_path)
    assert store.created == []


def test_null_keys_above_one_percent_stop_the_run(tmp_path):
    rows = base_rows()
    for r in rows[:4]:
        r[3] = None
    store = RecordingStore()
    with pytest.raises(AcquireError, match="null year, month, state or municipality"):
        run(store, Session(rows), tmp_path)
    assert store.created == []


def test_a_null_key_at_one_percent_is_dropped_and_counted(tmp_path):
    rows = base_rows(300)
    rows[0][3] = None
    rows[1][3] = None
    rows[2][3] = None  # 3 of 300 = 1%, not above
    store = RecordingStore()
    manifest = run(store, Session(rows), tmp_path)
    assert manifest["status"] == "created"
    assert read(store, manifest).height == 297
    notes = manifest["notes"].splitlines()
    for state in ("CE", "MG", "PB"):  # rows 0, 1 and 2 are in these states
        assert next(n for n in notes if n.startswith(f"{state}:")).endswith("bad_key=1")
    assert next(n for n in notes if n.startswith("PE:")).endswith("bad_key=0")


def test_a_listed_state_with_no_row_stops_the_run(tmp_path):
    rows = [r for r in base_rows() if r[2] != "SP"]
    store = RecordingStore()
    with pytest.raises(AcquireError, match="no rows for the listed states SP"):
        run(store, Session(rows), tmp_path)
    assert store.created == []


def test_a_repeat_is_unchanged_and_uploads_nothing(tmp_path):
    store = RecordingStore()
    run(store, Session(base_rows()), tmp_path)
    before = list(store.created)
    manifest = run(store, Session(base_rows()), tmp_path, name="second.json")
    assert manifest["status"] == "unchanged"
    assert store.created == before
    second = json.loads((tmp_path / "second.json").read_text(encoding="utf-8"))
    assert second["status"] == "unchanged"


def test_a_billing_project_is_needed(tmp_path):
    with pytest.raises(AcquireError):
        execute(
            "mides_mode_monthly",
            RecordingStore(),
            lambda: Session([]),
            None,
            TODAY,
            tmp_path / "work",
            "abc",
            tmp_path / "m.json",
            entry(),
        )
