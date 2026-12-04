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
        "rate": 0,
        "tries": 3,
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

    def __init__(self, n: int = 10, *, empty=(), fail=None, paged=(), foreign=()):
        self.codes = [1100000 + 10 * i + 5 for i in range(n)]
        self.empty = set(empty)
        self.fail = dict(fail or {})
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
    with pytest.raises(siconfi.SiconfiError, match="failed 3 times"):
        run(FakeAPI(n=6, fail={(2013, 1100015): 3}), store, tmp_path / "bad")
    assert store.list("data/") == []  # nothing uploaded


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


# --- Pacing (run 47255818245 met HTTP 429 with 8 unpaced threads)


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


def test_pacer_spaces_calls_at_the_rate():
    clock = FakeClock()
    pacer = siconfi.Pacer(4.0, clock.sleep, clock)
    for _ in range(5):
        pacer.wait()
    assert clock.slept == [0.25] * 4
    assert clock.now == pytest.approx(101.0)


def test_rate_zero_does_not_pace():
    clock = FakeClock()
    pacer = siconfi.Pacer(0, clock.sleep, clock)
    for _ in range(5):
        pacer.wait()
    assert clock.slept == []


def test_slow_down_answer_holds_every_thread():
    """A 429 pushes the next call of any thread back; another error only pauses the caller."""
    clock = FakeClock()
    pacer = siconfi.Pacer(0, clock.sleep, clock)
    answers = iter([HTTPStatusError("GET", "u", 429, "Too Many Requests"), {"ok": 1}])

    def call():
        a = next(answers)
        if isinstance(a, Exception):
            raise a
        return a

    assert siconfi.with_retries(call, "x", 3, pacer) == {"ok": 1}
    assert pacer.slowdowns == 1
    assert clock.slept == [2.0]  # waited out by the next wait(), not by a private sleep
    pacer.wait()  # another thread right after: no extra hold
    assert clock.slept == [2.0]

    pacer.back_off(30.0)
    pacer.wait()  # any thread now waits the hold
    assert clock.slept[-1] == pytest.approx(30.0)


def test_other_errors_pause_only_the_caller():
    clock = FakeClock()
    pacer = siconfi.Pacer(0, clock.sleep, clock)
    answers = iter([OSError("reset"), HTTPStatusError("GET", "u", 500, "Error"), {"ok": 1}])

    def call():
        a = next(answers)
        if isinstance(a, Exception):
            raise a
        return a

    assert siconfi.with_retries(call, "x", 3, pacer) == {"ok": 1}
    assert pacer.slowdowns == 0
    assert clock.slept == [2.0, 4.0]


def test_pause_is_capped():
    clock = FakeClock()
    pacer = siconfi.Pacer(0, clock.sleep, clock)

    def call():
        raise HTTPStatusError("GET", "u", 429, "Too Many Requests")

    with pytest.raises(siconfi.SiconfiError, match=r"failed 10 times \(HTTP 429\)"):
        siconfi.with_retries(call, "x", 10, pacer)
    assert max(clock.slept) == siconfi.MAX_PAUSE
    assert pacer.slowdowns == 9


def test_catalog_paces_the_siconfi_acquire():
    cfg = dataset("tesouro_siconfi_dca")["siconfi"]
    assert 0 < float(cfg["rate"]) <= 5
    assert int(cfg["tries"]) >= 8
