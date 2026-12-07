"""The Câmara speech-metadata acquire (idea 0035) against a fake API. Every record is made up."""

from __future__ import annotations

import io
import itertools
import json
import threading
from datetime import date
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import polars as pl
import pytest

from terrain import camara_speeches as cs
from terrain.catalog import dataset
from terrain.manifest import validate_manifest
from terrain.storage import MemoryStore

API = "https://api.test/v2/"
ENTRY = {
    "gcs": "data/raw/camara/speeches/",
    "camara_speeches": {
        "api": API,
        "min_deputies": 3,
        "legislatures": {54: ["2011-02-01", "2015-01-31"], 57: ["2023-02-01", "2024-12-31"]},
    },
}
TODAY = date(2026, 12, 7)


def speech(day: str, n: int = 0, **extra) -> dict:
    item = {
        "dataHoraInicio": f"{day}T14:{n % 60:02d}",
        "dataHoraFim": None,
        "uriEvento": f"https://api.test/v2/eventos/{1000 + n}",
        "faseEvento": {"titulo": "Pequeno Expediente", "dataHoraInicio": None},
        "tipoDiscurso": "BREVES COMUNICAÇÕES",
        "urlTexto": "https://example.test/texto",
        "keywords": f"TEMA {n}, MUNICÍPIO, CIDADE TESTE, MG.",
        "sumario": f"Resumo sintético {n}.",
        "transcricao": "TRANSCRIPT-MUST-NOT-BE-STORED",
    }
    item.update(extra)
    return item


class FakeApi:
    """Serves deputies (with a repeated id) and pages of each deputy's speeches."""

    def __init__(self, speeches: dict[int, list[dict]], listed: list[int] | None = None):
        self.speeches = speeches
        self.listed = listed if listed is not None else [*sorted(speeches), min(speeches)]
        self.total_offset: dict[int, int] = {}  # deputy -> wrong X-Total-Count offset
        self.calls: list[str] = []
        self._lock = threading.Lock()

    def page(self, url: str) -> cs.Page:
        with self._lock:
            self.calls.append(url)
        parts = urlsplit(url)
        q = {k: v[0] for k, v in parse_qs(parts.query).items()}
        page, size = int(q["pagina"]), int(q["itens"])
        if parts.path.endswith("/deputados"):
            items = [{"id": d, "idLegislatura": int(q["idLegislatura"])} for d in self.listed]
            total = None
        else:
            dep = int(parts.path.split("/")[-2])
            first, last = q["dataInicio"], q["dataFim"]
            items = [s for s in self.speeches.get(dep, []) if first <= s["dataHoraInicio"][:10]]
            items = [s for s in items if s["dataHoraInicio"][:10] <= last]
            total = len(items) + self.total_offset.get(dep, 0)
        chunk = items[(page - 1) * size : page * size]
        links = [{"rel": "self", "href": url}]
        if page * size < len(items):
            links.append({"rel": "next", "href": url})
        return cs.Page({"dados": chunk, "links": links}, total)


def many(n: int, year: int = 2012) -> list[dict]:
    return [speech(f"{year}-03-{1 + i % 28:02d}", n=i) for i in range(n)]


def run(store, api, legislature=54, tmp_path=Path("."), **kw):
    return cs.acquire_legislature(
        store, api, ENTRY, legislature, TODAY, tmp_path / "work", "abc", **kw
    )


def read(store: MemoryStore, manifest: dict, name: str) -> pl.DataFrame:
    path = next(f["path"] for f in manifest["files"] if f["path"].endswith(name))
    return pl.read_parquet(io.BytesIO(store.read_bytes(path)))


def test_real_catalog_entry_has_the_four_legislatures():
    entry = dataset("camara_speeches")
    assert sorted(int(k) for k in entry["camara_speeches"]["legislatures"]) == [54, 55, 56, 57]
    for leg in (54, 55, 56, 57):
        first, last = cs.window(entry, leg)
        lo, hi = date.fromisoformat(first), date.fromisoformat(last)
        assert hi.year <= 2024 and lo.year >= 2011
        assert (hi - lo).days < 4 * 366  # the API's 4-year limit


def test_scripts_are_thin_and_name_their_legislature():
    root = Path(__file__).resolve().parents[1] / "pipeline" / "acquire"
    for leg in (54, 55, 56, 57):
        text = (root / f"camara_speeches_{leg}.py").read_text(encoding="utf-8")
        assert f"run({leg})" in text and len(text.splitlines()) <= 8


def test_pages_are_followed_deputies_deduped_and_zero_counted(tmp_path):
    api = FakeApi({101: many(250), 102: many(3), 103: []})
    store = MemoryStore()
    m = run(store, api, tmp_path=tmp_path)
    assert m["status"] == "created" and m["dataset"] == "camara_speeches_54"
    assert validate_manifest(m, stage="acquire", dataset="camara_speeches_54") == []
    assert m["gcs_prefix"] == "data/raw/camara/speeches/leg54/2026-12-07/"
    speeches = read(store, m, "speeches.parquet")
    deps = read(store, m, "deputies.parquet")
    assert speeches.height == 253
    assert dict(deps.select("deputy_id", "speeches").iter_rows()) == {101: 250, 102: 3, 103: 0}
    assert "deputies=3" in m["notes"] and "deputies_with_zero_speeches=1" in m["notes"]
    assert "deputy_rows_listed=4" in m["notes"] and "speeches_per_year=2012:253" in m["notes"]
    # 250 speeches are three pages of 100
    assert sum("/101/discursos" in c for c in api.calls) == 3


def test_only_metadata_is_kept_never_the_transcript(tmp_path):
    api = FakeApi({101: many(2), 102: many(1), 103: many(1)})
    store = MemoryStore()
    m = run(store, api, tmp_path=tmp_path)
    speeches = read(store, m, "speeches.parquet")
    assert speeches.columns == list(cs.SPEECH_SCHEMA)
    for path in store.list("data/raw/"):
        assert b"TRANSCRIPT-MUST-NOT-BE-STORED" not in store.read_bytes(path)
    row = speeches.row(0, named=True)
    assert row["phase"] == "Pequeno Expediente" and row["event_id"] == "1000"
    assert row["year"] == 2012 and row["date"] == date(2012, 3, 1)


def test_window_is_sent_and_respected(tmp_path):
    rows = [speech("2023-03-01"), speech("2025-02-03", n=1)]  # 2025 is outside leg 57's window
    api = FakeApi({101: rows, 102: many(1, 2024), 103: many(1, 2023)})
    store = MemoryStore()
    m = run(store, api, legislature=57, tmp_path=tmp_path)
    assert all("dataFim=2024-12-31" in c for c in api.calls if "discursos" in c)
    assert read(store, m, "speeches.parquet")["year"].to_list() == [2023, 2024, 2023]


def test_too_few_deputies_stops(tmp_path):
    api = FakeApi({101: many(1), 102: many(1)})
    with pytest.raises(cs.SpeechError, match="expected at least 3"):
        run(MemoryStore(), api, tmp_path=tmp_path)


def test_count_mismatch_is_retried_then_stops_above_one_percent(tmp_path):
    api = FakeApi({101: many(5), 102: many(1), 103: many(1)})
    api.total_offset[101] = 1
    store = MemoryStore()
    with pytest.raises(cs.SpeechError, match="differ from the count"):
        run(store, api, tmp_path=tmp_path)
    assert sum("/101/discursos" in c for c in api.calls) == 2  # fetched once more
    assert store.list("data/raw/") == []


def test_bad_dates_above_one_percent_stop():
    rows = [cs.speech_row(s, 101, 54) for s in many(10)]
    rows.append(cs.speech_row(speech("not-a-date", n=99), 101, 54))
    with pytest.raises(cs.SpeechError, match="have no date"):
        cs.speech_table(rows, 54, "2011-02-01", "2015-01-31")
    rows = [cs.speech_row(s, 101, 54) for s in many(200)]
    rows.append(cs.speech_row(speech("2016-01-01", n=99), 101, 54))  # 1 of 201: kept going
    frame, counts = cs.speech_table(rows, 54, "2011-02-01", "2015-01-31")
    assert frame.height == 200 and counts["outside_window"] == 1


def test_exact_duplicates_dropped_below_the_limit():
    rows = [cs.speech_row(speech("2012-03-01", n=i), 101, 54) for i in range(200)]
    rows.append(dict(rows[0]))
    frame, counts = cs.speech_table(rows, 54, "2011-02-01", "2015-01-31")
    assert frame.height == 200 and counts["exact_duplicates"] == 1


def test_an_existing_manifest_means_unchanged(tmp_path):
    api = FakeApi({101: many(1), 102: many(1), 103: many(1)})
    store = MemoryStore()
    first = run(store, api, tmp_path=tmp_path)
    store.create(first["gcs_prefix"] + "_MANIFEST.json", json.dumps(first).encode())
    calls = len(api.calls)
    again = run(store, api, tmp_path=tmp_path)
    assert again["status"] == "unchanged" and again["gcs_prefix"] == first["gcs_prefix"]
    assert len(api.calls) == calls


def test_time_budget_stops_before_the_job_limit(tmp_path):
    ticks = itertools.count(0, 10_000)  # thread-safe: 10,000 s per reading
    api = FakeApi({101: many(1), 102: many(1), 103: many(1)})
    with pytest.raises(cs.SpeechError, match="time budget"):
        run(MemoryStore(), api, tmp_path=tmp_path, clock=lambda: float(next(ticks)))


def test_retries_wait_and_give_up():
    waits: list[float] = []
    failures = iter([cs.Transient("HTTP 504"), cs.Transient("HTTP 429", "7")])

    def once(url: str) -> cs.Page:
        err = next(failures, None)
        if err is not None:
            raise err
        return cs.Page({"dados": []}, 0)

    assert cs.with_retries(once, "u", waits.append).body == {"dados": []}
    assert waits == [5.0, 7.0]

    def always(url: str) -> cs.Page:
        raise cs.Transient("HTTP 503")

    waits.clear()
    with pytest.raises(cs.SpeechError, match="failed 6 times; last: HTTP 503"):
        cs.with_retries(always, "u", waits.append)
    assert waits == [5.0, 10.0, 20.0, 40.0, 80.0]


def test_user_agent_names_no_person():
    assert "@" not in cs.USER_AGENT and "github.com" not in cs.USER_AGENT
