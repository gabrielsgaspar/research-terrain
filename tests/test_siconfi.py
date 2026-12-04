"""Siconfi DCA acquire (idea 0025) on a fake API.

Municipality codes, names and values are made up here.
"""

import gzip
import json
from datetime import date
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from terrain import siconfi
from terrain.catalog import dataset
from terrain.http import HTTPStatusError
from terrain.manifest import validate_manifest
from terrain.storage import MemoryStore

REPO = Path(__file__).resolve().parents[1]
BASE = "https://api.example.test/tt"
ENTRY = {
    "name": "tesouro_siconfi_dca",
    "gcs": "data/raw/tesouro/siconfi_dca/",
    "siconfi": {
        "base": BASE,
        "anexo": "DCA-Anexo I-E",
        "workers": 3,
        "tries": 3,
        "tries_429": 5,
        "passes": 2,
        "groups": {"2013_2014": [2013, 2014]},
    },
}


def no_sleep(_seconds: float) -> None:
    return None


def row(code: int, year: int, conta: str, valor: float) -> dict:
    return {
        "exercicio": year,
        "cod_ibge": code,
        "anexo": "DCA-Anexo I-E",
        "coluna": "Despesas Empenhadas",
        "conta": conta,
        "valor": valor,
    }


class FakeAPI:
    """Answers `entes` and `dca`; `fail` maps (year, code) to failures left."""

    def __init__(self, n: int = 10, *, empty=(), fail=None, limit=None, paged=(), foreign=()):
        self.codes = [1100000 + 10 * i + 5 for i in range(n)]
        self.empty = set(empty)
        self.fail = dict(fail or {})  # (year, code) -> HTTP 503 answers left
        self.limit = dict(limit or {})  # (year, code) -> HTTP 429 answers left
        self.paged = set(paged)
        self.foreign = set(foreign)
        self.calls: list[str] = []

    def json(self, url: str):
        self.calls.append(url)
        parts = urlsplit(url)
        if parts.path.endswith("/entes"):
            items = [{"cod_ibge": c, "esfera": "M", "ente": f"Town {c}"} for c in self.codes]
            items.append({"cod_ibge": 11, "esfera": "E", "ente": "State"})
            return {"items": items, "hasMore": False}
        q = {k: v[0] for k, v in parse_qs(parts.query).items()}
        assert q["no_anexo"] == "DCA-Anexo I-E"
        year, code = int(q["an_exercicio"]), int(q["id_ente"])
        offset = int(q.get("offset", 0))
        key = (year, code)
        if self.fail.get(key, 0) > 0:
            self.fail[key] -= 1
            raise HTTPStatusError("GET", url, 503, "Service Unavailable")
        if self.limit.get(key, 0) > 0:
            self.limit[key] -= 1
            raise HTTPStatusError("GET", url, 429, "Too Many Requests", retry_after="7")
        if key in self.empty:
            return {"items": [], "hasMore": False}
        rows = [row(code, year, "Despesas Exceto Intraorçamentárias", 100.0)]
        rows += [row(code, year, "13 - Cultura", 3.0), row(code, year, "13.392 - Difusão", 2.0)]
        if code in self.foreign:
            rows[0]["cod_ibge"] = code + 1
        if key in self.paged:
            page = rows[offset : offset + 2]
            return {"items": page, "hasMore": offset + 2 < len(rows)}
        return {"items": rows, "hasMore": False}


@pytest.fixture(autouse=True)
def small_floor(monkeypatch):
    monkeypatch.setattr(siconfi, "MIN_MUNICIPALITIES", 5)


def run(api, store=None, tmp_path=None):
    store = store or MemoryStore()
    m = siconfi.acquire_group(
        store, api, ENTRY, "2013_2014", date(2026, 12, 4), tmp_path, "abc", sleep=no_sleep
    )
    return store, m


def read_year(store, m, year):
    path = next(f["path"] for f in m["files"] if f["path"].endswith(f"dca_{year}.jsonl.gz"))
    return [json.loads(line) for line in gzip.decompress(store.read_bytes(path)).splitlines()]


def test_group_writes_one_file_per_year_and_a_valid_manifest(tmp_path):
    api = FakeAPI(n=10, empty={(2014, 1100005)})
    store, m = run(api, tmp_path=tmp_path)
    assert m["status"] == "created"
    assert validate_manifest(m, stage="acquire", dataset="tesouro_siconfi_dca_2013_2014") == []
    assert m["gcs_prefix"] == "data/raw/tesouro/siconfi_dca/2013_2014/2026-12-04/"
    names = sorted(f["path"].rsplit("/", 1)[-1] for f in m["files"])
    assert names == ["dca_2013.jsonl.gz", "dca_2014.jsonl.gz", "entes.json"]
    assert len(read_year(store, m, 2013)) == 30
    assert len(read_year(store, m, 2014)) == 27
    assert "2014: 27 rows; 9 of 10 municipalities" in m["notes"]
    entes = json.loads(store.read_bytes(m["gcs_prefix"] + "entes.json"))
    assert [e["cod_ibge"] for e in entes] == api.codes  # the state is dropped


def test_year_file_is_sorted_and_byte_stable(tmp_path):
    _, m1 = run(FakeAPI(n=6), tmp_path=tmp_path / "a")
    _, m2 = run(FakeAPI(n=6), tmp_path=tmp_path / "b")
    sha = {f["path"].rsplit("/", 1)[-1]: f["sha256"] for f in m1["files"]}
    assert sha == {f["path"].rsplit("/", 1)[-1]: f["sha256"] for f in m2["files"]}


def test_pages_are_followed(tmp_path):
    api = FakeAPI(n=6, paged={(2013, 1100015)})
    store, m = run(api, tmp_path=tmp_path)
    rows = [r for r in read_year(store, m, 2013) if r["cod_ibge"] == 1100015]
    assert len(rows) == 3
    assert any("offset=2" in u for u in api.calls)


def test_a_failure_is_retried_then_stops_the_acquire(tmp_path):
    store, m = run(FakeAPI(n=6, fail={(2013, 1100015): 2}), tmp_path=tmp_path / "ok")
    assert m["status"] == "created"
    store = MemoryStore()
    # 3 tries a pass, 2 passes: 6 failures in a row stop the acquire
    with pytest.raises(siconfi.SiconfiError, match=r"1 municipalities still failing after 2"):
        run(FakeAPI(n=6, fail={(2013, 1100015): 6}), store, tmp_path / "bad")
    assert store.list("data/") == []  # nothing uploaded


def test_a_later_pass_fetches_only_what_is_missing(tmp_path, capsys):
    """Resume: a call given up in pass 1 is retried in pass 2; the others are not fetched again."""
    api = FakeAPI(n=6, fail={(2013, 1100015): 3})
    store, m = run(api, tmp_path=tmp_path)
    assert m["status"] == "created"
    assert len(read_year(store, m, 2013)) == 18
    dca_2013 = [u for u in api.calls if "an_exercicio=2013" in u]
    assert len(dca_2013) == 6 + 3  # each town once, plus the 3 failures of the one given up
    assert "2013: pass 1 of 2 left 1 municipalities" in capsys.readouterr().out


def test_http_429_gets_more_tries_and_honours_retry_after(tmp_path):
    """4 answers of 429 exceed `tries` (3) but not `tries_429` (5); each holds for Retry-After."""
    slept = []
    store = MemoryStore()
    m = siconfi.acquire_group(
        store, FakeAPI(n=6, limit={(2013, 1100015): 4}), ENTRY, "2013_2014", date(2026, 12, 4),
        tmp_path, "abc", sleep=slept.append,
    )  # fmt: skip
    assert m["status"] == "created"
    assert "4 answers asked to slow down (HTTP 429)" in m["notes"]
    # holds of max(2 s doubling, 7 s): 7, 7, 8, 16 (other threads may wait part of one)
    assert max(slept) <= 16.0 and sum(s >= 6.9 for s in slept) >= 4


def test_too_few_reporting_stops(tmp_path):
    empty = {(2013, c) for c in FakeAPI(n=10).codes[:3]}
    store = MemoryStore()
    with pytest.raises(siconfi.SiconfiError, match="7 of 10 municipalities"):
        run(FakeAPI(n=10, empty=empty), store, tmp_path)
    assert store.list("data/") == []


def test_rows_of_another_municipality_stop(tmp_path):
    with pytest.raises(siconfi.SiconfiError, match="another municipality"):
        run(FakeAPI(n=6, foreign={1100015}), tmp_path=tmp_path)


def test_too_few_municipalities_stop(tmp_path, monkeypatch):
    monkeypatch.setattr(siconfi, "MIN_MUNICIPALITIES", 50)
    with pytest.raises(siconfi.SiconfiError, match="municipalities, expected"):
        run(FakeAPI(n=6), tmp_path=tmp_path)


def test_an_existing_manifest_makes_the_group_unchanged(tmp_path):
    store, m = run(FakeAPI(n=6), tmp_path=tmp_path / "a")
    store.create(m["gcs_prefix"] + "_MANIFEST.json", json.dumps(m).encode())
    api = FakeAPI(n=6)
    _, again = run(api, store, tmp_path / "b")
    assert again["status"] == "unchanged"
    assert again["gcs_prefix"] == m["gcs_prefix"]
    assert api.calls == []


def test_unknown_group_stops():
    with pytest.raises(siconfi.SiconfiError, match="not a group"):
        siconfi.group_years(ENTRY, "1999_2000")


def test_annex_name_by_year(tmp_path):
    entry = {**ENTRY, "siconfi": {**ENTRY["siconfi"], "anexo_by_year": {2013: "Anexo X"}}}
    assert siconfi.annex_name(entry["siconfi"], 2013) == "Anexo X"
    assert siconfi.annex_name(entry["siconfi"], 2014) == "DCA-Anexo I-E"
    real = dataset("tesouro_siconfi_dca")["siconfi"]
    assert siconfi.annex_name(real, 2013) == "Anexo I-E"  # checked on the API, 2026-12-04
    assert siconfi.annex_name(real, 2020) == "DCA-Anexo I-E"


def test_catalog_groups_cover_2013_to_2024_once():
    entry = dataset("tesouro_siconfi_dca")
    years = [y for ys in entry["siconfi"]["groups"].values() for y in ys]
    assert sorted(years) == list(range(2013, 2025))
    for group in entry["siconfi"]["groups"]:
        script = REPO / "pipeline" / "acquire" / f"tesouro_siconfi_dca_{group}.py"
        assert f'run("{group}")' in script.read_text(encoding="utf-8")


# --- The hold, the pause and Retry-After (runs 47255818245-47256638249 met HTTP 429)


class FakeClock:
    """A clock that only moves when the code sleeps."""

    def __init__(self) -> None:
        self.now = 100.0
        self.slept: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds


def answering(*answers):
    it = iter(answers)

    def call():
        a = next(it)
        if isinstance(a, Exception):
            raise a
        return a

    return call


def too_many(retry_after=""):
    return HTTPStatusError("GET", "u", 429, "Too Many Requests", retry_after=retry_after)


def test_http_429_holds_every_thread():
    clock = FakeClock()
    pacer = siconfi.Pacer(clock.sleep, clock)
    assert siconfi.with_retries(answering(too_many(), {"ok": 1}), "x", 3, 5, pacer) == {"ok": 1}
    assert pacer.slowdowns == 1
    assert clock.slept == [2.0]  # waited out by the next wait(), not by a private sleep
    pacer.wait()  # another thread right after: the hold is over
    assert clock.slept == [2.0]
    pacer.back_off(30.0)
    pacer.wait()  # any thread now waits the hold
    assert clock.slept[-1] == pytest.approx(30.0)


def test_other_errors_pause_only_the_caller():
    clock = FakeClock()
    pacer = siconfi.Pacer(clock.sleep, clock)
    call = answering(OSError("reset"), HTTPStatusError("GET", "u", 503, "Unavailable"), {"ok": 1})
    assert siconfi.with_retries(call, "x", 3, 5, pacer) == {"ok": 1}
    assert pacer.slowdowns == 0
    assert clock.slept == [2.0, 4.0]


def test_http_429_counts_against_its_own_tries():
    clock = FakeClock()
    pacer = siconfi.Pacer(clock.sleep, clock)
    call = answering(too_many(), too_many(), too_many(), OSError("x"), {"ok": 1})
    assert siconfi.with_retries(call, "x", 2, 5, pacer) == {"ok": 1}  # 3 x 429 > tries (2)
    with pytest.raises(siconfi.GaveUp, match=r"failed 5 times \(HTTP 429\)"):
        siconfi.with_retries(answering(*[too_many()] * 5), "x", 2, 5, pacer)
    with pytest.raises(siconfi.GaveUp, match=r"failed 2 times \(OSError\)"):
        siconfi.with_retries(answering(OSError("a"), OSError("b")), "x", 2, 5, pacer)


def test_pause_doubles_up_to_the_cap():
    clock = FakeClock()
    pacer = siconfi.Pacer(clock.sleep, clock)
    with pytest.raises(siconfi.GaveUp, match=r"failed 12 times \(HTTP 429\)"):
        siconfi.with_retries(answering(*[too_many()] * 12), "x", 6, 12, pacer)
    assert clock.slept[:4] == [2.0, 4.0, 8.0, 16.0]
    assert max(clock.slept) == siconfi.MAX_PAUSE
    assert pacer.slowdowns == 11


@pytest.mark.parametrize(
    ("header", "pause"),
    [
        ("", 2.0),  # none: the doubling pause
        ("30", 30.0),  # seconds, longer than the doubling pause
        ("1", 2.0),  # shorter than the doubling pause: the doubling pause
        ("900", 300.0),  # capped
        ("Fri, 04 Dec 2026 03:01:00 GMT", 60.0),  # an HTTP date, 60 s ahead
        ("soon", 2.0),  # unreadable: ignored
    ],
)
def test_retry_after_is_honoured(header, pause, monkeypatch):
    real = siconfi.retry_after
    now = siconfi.datetime(2026, 12, 4, 3, 0, 0, tzinfo=siconfi.UTC)
    monkeypatch.setattr(siconfi, "retry_after", lambda err: real(err, now))
    assert siconfi.pause_for(too_many(header), 0) == pytest.approx(pause)


def test_urllib_fetcher_keeps_the_retry_after_header(monkeypatch):
    import email.message
    import io
    import urllib.error

    from terrain import http

    headers = email.message.Message()
    headers["Retry-After"] = "12"

    def refuse(request, timeout):
        raise urllib.error.HTTPError(request.full_url, 429, "Too Many", headers, io.BytesIO())

    monkeypatch.setattr(http.urllib.request, "urlopen", refuse)
    with pytest.raises(HTTPStatusError) as err:
        http.UrllibFetcher().json("https://api.example.test/x")
    assert err.value.status == 429 and err.value.retry_after == "12"


def test_catalog_settings_fit_the_workflow():
    """2 calls at a time; one year a target, about 5,570 calls, fits the job's 180 minutes."""
    cfg = dataset("tesouro_siconfi_dca")["siconfi"]
    assert int(cfg["workers"]) == 2
    assert int(cfg["tries_429"]) > int(cfg["tries"])
    assert int(cfg["passes"]) >= 2
    assert all(len(years) == 1 for years in cfg["groups"].values())
    # 1.6 s a call seen from runners (8 threads, about 5 calls a second): minutes per target
    assert 5570 * 1.6 / int(cfg["workers"]) / 60 < 120
