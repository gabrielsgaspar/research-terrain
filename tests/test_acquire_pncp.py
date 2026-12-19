"""The PNCP probe (idea 0049) on a fake API. No network, no GCS.

Every body, code, CNPJ, name, text and value is made up here.
"""

import copy
import gzip
import json
import math
import random
from collections import defaultdict
from datetime import date
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from terrain import pncp
from terrain.acquire import AcquireError
from terrain.catalog import dataset
from terrain.http import HTTPStatusError
from terrain.manifest import validate_manifest
from terrain.storage import MemoryStore

REPO = Path(__file__).resolve().parents[1]
BASE = "https://pncp.example.test/api/consulta"
ROOT = "data/raw/pncp/probe/"
SEEDS = [0, 1, 2, 3, 4, 5]
WINDOWS = ["2023-03-01", "2024-03-01", "2023-06-01"]
CODES = [6, 8, 9]
SECRET_WORDS = ("PREFEITURA", "FULANO", "OBJETO", "98765432", "ctrl-", "Lei 14.133")


def entry(**pncp_settings) -> dict:
    cfg = {
        "base": BASE,
        "endpoint": "v1/contratacoes/publicacao",
        "windows": list(WINDOWS),
        "window_days": 7,
        "modalities": list(CODES),
        "page_size": 10,
        "workers": 2,
        "gap": 0.5,
        "tries": 3,
        "tries_429": 4,
        "max_calls": 12000,
        "max_minutes": 150,
    }
    cfg.update(pncp_settings)
    return {"name": "pncp_probe", "gcs": ROOT, "pncp": cfg}


class Clock:
    """A fake clock that only `sleep` moves; it records every sleep."""

    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds

    def __call__(self) -> float:
        return self.now


NAMES = {6: "Pregão - Eletrônico", 8: "Dispensa", 9: "Inexigibilidade", 14: "Outra"}
PLACES = [("1100015", "RO"), ("3550308", "SP"), ("2304400", "CE"), ("4314902", "RS")]


def item(rng: random.Random, start: str, code: int, i: int) -> dict:
    ibge, uf = rng.choice(PLACES)
    esfera = rng.choice(["M", "M", "M", "E", "F"])
    return {
        "numeroControlePNCP": f"ctrl-{start}-{code}-{i}",
        "anoCompra": int(start[:4]),
        "objetoCompra": "OBJETO DE TESTE EM TEXTO LIVRE",
        "amparoLegal": {"codigo": 1, "nome": "Lei 14.133/2021, Art. 75, II"},
        "orgaoEntidade": {
            "cnpj": f"98765432{i:06d}",
            "razaoSocial": "PREFEITURA DE TESTE",
            "poderId": "E",
            "esferaId": esfera,
        },
        "unidadeOrgao": {
            "ufSigla": uf,
            "municipioNome": "MUNICIPIO DO FULANO",
            "codigoIbge": ibge,
            "codigoUnidade": "1",
            "nomeUnidade": "SECRETARIA DO FULANO",
        },
        "modalidadeId": code,
        "modalidadeNome": NAMES[code],
        "modoDisputaId": 1,
        "srp": rng.random() < 0.3,
        "valorTotalEstimado": round(rng.uniform(100, 90000), 2),
        "valorTotalHomologado": None if rng.random() < 0.4 else round(rng.uniform(100, 9e4), 2),
        "dataPublicacaoPncp": f"{start}T10:00:00",
        "situacaoCompraId": 1,
    }


def world(seed: int, sizes=(0, 37)) -> dict[tuple[str, int], list[dict]]:
    """Items per (window start as YYYYMMDD, modality code)."""
    rng = random.Random(seed)
    out = {}
    for start in WINDOWS:
        for code in CODES:
            n = rng.randint(*sizes)
            out[(start.replace("-", ""), code)] = [item(rng, start, code, i) for i in range(n)]
    return out


class FakeAPI:
    """Serves `data` in pages. Only `read` exists: the probe must not use another call.

    `fail` and `limit` map (start, code, page) to the HTTP 503 or 429 answers left;
    `refuse` maps a modality code to the HTTP status it always gets; `no_content` answers
    an empty cell with an empty body (HTTP 204) rather than an empty page.
    """

    def __init__(self, data, *, fail=None, limit=None, refuse=None, bodies=None, no_content=True):
        self.data = data
        self.fail = dict(fail or {})
        self.limit = dict(limit or {})
        self.refuse = dict(refuse or {})
        self.bodies = dict(bodies or {})  # (start, code, page) -> bytes to answer
        self.no_content = no_content
        self.calls: list[tuple[str, int, int]] = []

    def read(self, url: str, limit: int) -> bytes:
        parts = urlsplit(url)
        assert url.startswith(BASE + "/v1/contratacoes/publicacao?")
        q = {k: v[0] for k, v in parse_qs(parts.query).items()}
        assert set(q) == set(pncp.PARAMS.values())
        start, end = q["dataInicial"], q["dataFinal"]
        assert int(end) - int(start) == 6
        code, page, size = (
            int(q["codigoModalidadeContratacao"]),
            int(q["pagina"]),
            int(q["tamanhoPagina"]),
        )
        key = (start, code, page)
        self.calls.append(key)
        if code in self.refuse:
            raise HTTPStatusError("GET", url, self.refuse[code], "Bad Request")
        if self.fail.get(key, 0) > 0:
            self.fail[key] -= 1
            raise HTTPStatusError("GET", url, 503, "Service Unavailable")
        if self.limit.get(key, 0) > 0:
            self.limit[key] -= 1
            raise HTTPStatusError("GET", url, 429, "Too Many Requests", retry_after="7")
        if key in self.bodies:
            return self.bodies[key]
        rows = self.data.get((start, code), [])
        if not rows and self.no_content:
            return b""
        pages = -(-len(rows) // size)
        body = {
            "data": rows[(page - 1) * size : page * size],
            "totalRegistros": len(rows),
            "totalPaginas": pages,
            "numeroPagina": page,
            "paginasRestantes": max(pages - page, 0),
            "empty": not rows,
        }
        return json.dumps(body, ensure_ascii=False).encode("utf-8")


def run(api, tmp_path, *, store=None, clock=None, e=None, today=date(2026, 12, 19)):
    store = store if store is not None else MemoryStore()
    clock = clock or Clock()
    m = pncp.acquire(store, api, e or entry(), today, tmp_path, "abc", clock.sleep, clock)
    return store, m


def read(store, m) -> list[dict]:
    (f,) = m["files"]
    return [json.loads(line) for line in gzip.decompress(store.read_bytes(f["path"])).splitlines()]


def expected(data) -> dict[tuple, list]:
    """The same sums, added up another way."""
    out: dict[tuple, list] = defaultdict(lambda: [0, 0.0, 0.0, 0])
    for (start, _), rows in data.items():
        d = date(int(start[:4]), int(start[4:6]), int(start[6:]))
        window = f"{d.isoformat()}/{d.replace(day=7).isoformat()}"
        for r in rows:
            key = (
                window,
                r["orgaoEntidade"]["esferaId"],
                r["unidadeOrgao"]["codigoIbge"],
                r["unidadeOrgao"]["ufSigla"],
                r["modalidadeId"],
                r["modalidadeNome"],
                r["srp"],
            )
            g = out[key]
            g[0] += 1
            g[1] += r["valorTotalEstimado"]
            if r["valorTotalHomologado"] is None:
                g[3] += 1
            else:
                g[2] += r["valorTotalHomologado"]
    return out


# --- paging and adding up -------------------------------------------------------------------


@pytest.mark.parametrize("seed", SEEDS)
def test_every_page_is_read_and_added_up(tmp_path, seed):
    data = world(seed)
    api = FakeAPI(data)
    store, m = run(api, tmp_path)
    assert m["status"] == "created"
    assert validate_manifest(m, stage="acquire", dataset="pncp_probe") == []
    assert m["gcs_prefix"] == ROOT + "2026-12-19/"
    assert [f["path"] for f in m["files"]] == [ROOT + "2026-12-19/pncp_probe.jsonl.gz"]
    rows = read(store, m)
    want = expected(data)
    assert len(rows) == len(want)
    for row in rows:
        n, est, hom, null = want[tuple(row[k] for k in pncp.KEYS)]
        assert (row["n"], row["n_homologado_null"]) == (n, null)
        assert math.isclose(row["sum_valor_estimado"], est, rel_tol=1e-9, abs_tol=1e-6)
        assert math.isclose(row["sum_valor_homologado"], hom, rel_tol=1e-9, abs_tol=1e-6)
    assert sum(r["n"] for r in rows) == sum(len(v) for v in data.values())
    # every page of every cell exactly once
    for (start, code), items in data.items():
        pages = max(-(-len(items) // 10), 1)
        got = sorted(p for s, c, p in api.calls if (s, c) == (start, code))
        assert got == list(range(1, pages + 1))
    assert "No cap was hit." in m["notes"]
    assert f"Cells (window x modality): {len(data)} complete, 0 partial" in m["notes"]
    assert f"{len(api.calls)} calls made" in m["notes"]


@pytest.mark.parametrize("seed", SEEDS)
def test_only_the_allowed_columns_and_nothing_that_names_a_body(tmp_path, seed):
    store, m = run(FakeAPI(world(seed, sizes=(5, 30))), tmp_path)
    rows = read(store, m)
    assert rows
    assert all(tuple(sorted(r)) == tuple(sorted(pncp.COLUMNS)) for r in rows)
    assert pncp.COLUMNS == (
        "window",
        "esfera",
        "codigo_ibge",
        "uf",
        "modalidade_id",
        "modalidade_nome",
        "srp",
        "n",
        "sum_valor_estimado",
        "sum_valor_homologado",
        "n_homologado_null",
    )
    raw = gzip.decompress(store.read_bytes(m["files"][0]["path"])).decode("utf-8")
    for word in SECRET_WORDS:
        assert word not in raw
        assert word not in json.dumps(m, ensure_ascii=False)
    assert store.list(ROOT) == [m["files"][0]["path"]]  # the caller writes the manifest


@pytest.mark.parametrize("seed", SEEDS)
def test_the_file_is_the_same_whatever_order_the_items_come_in(tmp_path, seed):
    data = world(seed, sizes=(5, 40))
    shuffled = copy.deepcopy(data)
    rng = random.Random(seed + 100)
    for rows in shuffled.values():
        rng.shuffle(rows)
    _, m1 = run(FakeAPI(data), tmp_path / "a")
    _, m2 = run(FakeAPI(shuffled), tmp_path / "b", e=entry(workers=1))
    _, m3 = run(FakeAPI(data), tmp_path / "c")
    assert m1["files"][0]["sha256"] == m2["files"][0]["sha256"] == m3["files"][0]["sha256"]
    assert m1["notes"] == m3["notes"]


def test_notes_give_national_counts_per_cell_and_per_year(tmp_path):
    data = world(3, sizes=(12, 25))
    store, m = run(FakeAPI(data), tmp_path)
    notes = m["notes"]
    n = len(data[("20230301", 6)])
    assert f"2023-03-01 m6 {n}/{n}/{-(-n // 10)} of {-(-n // 10)}" in notes
    for year in (2023, 2024):
        items = [r for (s, _), rows in data.items() if s.startswith(str(year)) for r in rows]
        mun = [r for r in items if r["orgaoEntidade"]["esferaId"] == "M"]
        codes = {r["unidadeOrgao"]["codigoIbge"] for r in mun}
        share = sum(1 for r in mun if r["modalidadeId"] == 8) / len(mun)
        assert (
            f"{year}: {len(items)} items, {len(mun)} municipal (esfera M), {len(codes)} "
            "distinct IBGE codes of municipal units"
        ) in notes
        assert f"m8={share:.3f}" in notes
    assert "Top-level keys seen: data, empty, numeroPagina, paginasRestantes, " in notes
    assert "Item keys seen: amparoLegal, anoCompra, dataPublicacaoPncp, " in notes
    assert "Keys seen in orgaoEntidade: cnpj, esferaId, poderId, razaoSocial." in notes
    assert "Keys seen in unidadeOrgao: codigoIbge, codigoUnidade, municipioNome, " in notes
    assert "Refused codes: none." in notes
    assert "0 answers asked to slow down (HTTP 429)" in notes
    # no place is named: none of the IBGE codes of the fake world is in the notes
    for code, _ in PLACES:
        assert code not in notes


# --- no rows, refused codes ------------------------------------------------------------------


@pytest.mark.parametrize("no_content", [True, False])
def test_a_cell_without_rows_is_complete_with_nothing(tmp_path, no_content):
    data = world(1, sizes=(3, 12))
    data[("20240301", 8)] = []
    store, m = run(FakeAPI(data, no_content=no_content), tmp_path)
    assert f"Cells (window x modality): {len(data)} complete" in m["notes"]
    reported = "?" if no_content else "0"  # an empty body carries no totalRegistros
    assert f"2024-03-01 m8 {reported}/0/1 of 1" in m["notes"]
    rows = read(store, m)
    assert not [r for r in rows if r["window"].startswith("2024-03") and r["modalidade_id"] == 8]


@pytest.mark.parametrize("status", [400, 422])
def test_a_refused_code_is_recorded_and_skipped(tmp_path, status):
    data = world(2, sizes=(3, 12))
    api = FakeAPI(data, refuse={14: status})
    store, m = run(api, tmp_path, e=entry(modalities=[6, 14, 8, 9]))
    assert m["status"] == "created"
    assert f"Refused codes: 14 (HTTP {status})." in m["notes"]
    assert "9 complete, 0 partial, 0 failed, 1 refused, 2 skipped, 0 not_started" in m["notes"]
    assert [c for c in api.calls if c[1] == 14] == [("20230301", 14, 1)]  # asked once, no retry
    assert sum(r["n"] for r in read(store, m)) == sum(len(v) for v in data.values())


# --- fields that are not there ---------------------------------------------------------------


def test_missing_and_odd_fields_are_null_and_counted(tmp_path):
    data = {k: [] for k in world(0)}
    rng = random.Random(7)
    rows = [item(rng, "2023-03-01", 6, i) for i in range(6)]
    del rows[0]["unidadeOrgao"]  # no unit at all
    del rows[1]["valorTotalHomologado"]
    rows[2]["orgaoEntidade"] = None
    rows[3]["srp"] = "sim"  # not a flag
    rows[4]["unidadeOrgao"]["codigoIbge"] = "98765432000191"  # 14 digits: not an IBGE code
    rows[5]["modalidadeNome"] = "Dispensa do CNPJ 98765432000191"
    del rows[5]["valorTotalEstimado"]
    data[("20230301", 6)] = rows
    store, m = run(FakeAPI(data), tmp_path)
    out = read(store, m)
    assert sum(r["n"] for r in out) == 6
    assert sum(1 for r in out if r["codigo_ibge"] is None) == 2
    assert sum(1 for r in out if r["uf"] is None) == 1
    assert sum(1 for r in out if r["esfera"] is None) == 1
    assert sum(1 for r in out if r["srp"] is None) == 1
    assert sum(1 for r in out if r["modalidade_nome"] is None) == 1
    raw = gzip.decompress(store.read_bytes(m["files"][0]["path"])).decode("utf-8")
    assert "98765432000191" not in raw and "98765432000191" not in m["notes"]
    assert sum(r["n_homologado_null"] for r in out) == sum(
        1 for r in rows if r.get("valorTotalHomologado") is None
    )
    notes = m["notes"]
    assert "Of 6 items, fields absent or null / of another kind (read as null): " in notes
    assert "orgaoEntidade.esferaId 1/0" in notes
    assert "unidadeOrgao.codigoIbge 1/1" in notes
    assert "unidadeOrgao.ufSigla 1/0" in notes
    assert "modalidadeNome 0/1" in notes
    assert "srp 0/1" in notes
    assert "valorTotalEstimado 1/0" in notes


def test_an_api_with_other_field_names_still_tells_its_schema(tmp_path):
    """Every item lacks every mapped field: all null, one row per window, keys in the notes."""
    data = {k: [] for k in world(0)}
    data[("20230301", 8)] = [{"orgao": {"esfera": "M"}, "modalidade": 8, "valor": 1.0}] * 3
    store, m = run(FakeAPI(data), tmp_path)
    (row,) = read(store, m)
    assert row == {
        "window": "2023-03-01/2023-03-07",
        "esfera": None,
        "codigo_ibge": None,
        "uf": None,
        "modalidade_id": None,
        "modalidade_nome": None,
        "srp": None,
        "n": 3,
        "sum_valor_estimado": 0.0,
        "sum_valor_homologado": 0.0,
        "n_homologado_null": 3,
    }
    assert "Item keys seen: modalidade, orgao, valor." in m["notes"]
    assert "modalidadeId 3/0" in m["notes"]


def test_a_first_answer_of_another_shape_stops_and_names_only_keys(tmp_path):
    data = world(1, sizes=(3, 12))
    body = json.dumps({"content": [{"x": "PREFEITURA DE TESTE"}], "totalElements": 5, "é": 1})
    store = MemoryStore()
    api = FakeAPI(data, bodies={("20230301", 6, 1): body.encode("utf-8")})
    with pytest.raises(AcquireError) as err:
        run(api, tmp_path, store=store)
    text = str(err.value)
    assert "window 2023-03-01 modality 6 page 1: the answer has not the expected shape" in text
    assert "Top-level keys seen: <other>, content, totalElements." in text
    assert "PREFEITURA" not in text
    assert store.list("data/") == []
    assert len(api.calls) == 1  # not retried: the same answer would come again


@pytest.mark.parametrize("body", [b"[1, 2]", b'{"data": [1], "totalPaginas": 1}', b'{"data": []}'])
def test_other_odd_shapes_stop_too(tmp_path, body):
    api = FakeAPI(world(1), bodies={("20230301", 6, 1): body})
    with pytest.raises(AcquireError, match="has not the expected shape"):
        run(api, tmp_path)


def test_a_later_odd_answer_only_marks_its_cell(tmp_path):
    data = world(4, sizes=(25, 30))
    api = FakeAPI(
        data,
        bodies={("20230301", 8, 2): b'{"message": "x"}', ("20240301", 6, 1): b'{"message": "x"}'},
    )
    store, m = run(api, tmp_path)
    assert "7 complete, 1 partial, 1 failed" in m["notes"]
    assert "Cells partial: 2023-03-01 m8." in m["notes"]
    assert "[partial: 1 pages odd]" in m["notes"]
    assert "Cells failed: 2024-03-01 m6." in m["notes"]
    assert "message" in m["notes"].split("Top-level keys seen: ")[1].split(".")[0]


def test_a_cut_body_is_fetched_again(tmp_path):
    data = world(4, sizes=(5, 9))

    class Cut(FakeAPI):
        cut = 1

        def read(self, url, limit):
            body = super().read(url, limit)
            if self.cut and body:
                self.cut -= 1
                return body[: len(body) // 2]
            return body

    api = Cut(data)
    store, m = run(api, tmp_path)
    assert f"{len(data)} complete, 0 partial" in m["notes"]
    assert len(api.calls) == len(data) + 1


def test_an_item_sent_twice_in_a_cell_counts_once(tmp_path):
    data = world(5, sizes=(15, 20))
    rows = data[("20230301", 6)]
    rows.append(dict(rows[0]))
    store, m = run(FakeAPI(data), tmp_path)
    assert "1 items came twice within a cell and were counted once." in m["notes"]
    assert sum(r["n"] for r in read(store, m)) == sum(len(v) for v in data.values()) - 1


# --- caps ------------------------------------------------------------------------------------


@pytest.mark.parametrize("seed", SEEDS)
def test_the_call_cap_gives_a_partial_probe_with_correct_notes(tmp_path, seed):
    data = world(seed, sizes=(21, 45))  # 3 to 5 pages a cell
    full = FakeAPI(data)
    run(full, tmp_path / "full", e=entry(workers=1))
    cap = len(full.calls) // 2
    api = FakeAPI(data)
    store, m = run(api, tmp_path / "cap", e=entry(workers=1, max_calls=cap))
    assert m["status"] == "created"
    assert validate_manifest(m, stage="acquire", dataset="pncp_probe") == []
    assert len(api.calls) == cap
    assert api.calls == full.calls[:cap]
    notes = m["notes"]
    assert f"CAP HIT: {cap} calls; the probe is partial." in notes
    assert f"{cap} calls made" in notes

    # what each cell should be, from the pages the fake API served
    cells = [(w.replace("-", ""), c) for w in WINDOWS for c in CODES]
    served = defaultdict(set)
    for s, c, p in api.calls:
        served[(s, c)].add(p)
    complete, partial, not_started, n_items = [], [], [], 0
    for key in cells:
        pages = -(-len(data[key]) // 10)
        name = f"{key[0][:4]}-{key[0][4:6]}-{key[0][6:]} m{key[1]}"
        n_items += sum(len(data[key][(p - 1) * 10 : p * 10]) for p in served[key])
        if len(served[key]) == pages:
            complete.append(name)
        elif served[key]:
            partial.append(name)
        else:
            not_started.append(name)
    assert not_started and len(partial) <= 1
    assert (
        f"{len(complete)} complete, {len(partial)} partial, 0 failed, 0 refused, 0 skipped, "
        f"{len(not_started)} not_started"
    ) in notes
    assert f"Cells partial: {', '.join(partial) or 'none'}." in notes
    assert f"Cells not_started: {', '.join(not_started)}." in notes
    if partial:
        assert "pages cap]" in notes
    rows = read(store, m)
    assert sum(r["n"] for r in rows) == n_items
    assert all(tuple(sorted(r)) == tuple(sorted(pncp.COLUMNS)) for r in rows)


def test_the_time_cap_stops_cleanly_too(tmp_path):
    data = world(2, sizes=(21, 45))
    clock = Clock()
    api = FakeAPI(data)
    # the fake clock moves only when the spacer sleeps: 0.5 s a call, 6 s allowed
    store, m = run(api, tmp_path, clock=clock, e=entry(workers=1, max_minutes=0.1))
    assert m["status"] == "created"
    assert "CAP HIT: 0.1 minutes; the probe is partial." in m["notes"]
    assert 0 < len(api.calls) < sum(-(-len(v) // 10) for v in data.values())
    assert "Cells not_started: 20" in m["notes"]
    assert read(store, m)


def test_two_workers_under_a_cap_still_write_a_valid_partial_probe(tmp_path):
    data = world(3, sizes=(60, 90))
    api = FakeAPI(data)
    store, m = run(api, tmp_path, e=entry(max_calls=20))
    assert len(api.calls) == 20
    assert "CAP HIT: 20 calls" in m["notes"]
    assert sum(r["n"] for r in read(store, m)) > 0


# --- pacing and retries ----------------------------------------------------------------------


def test_calls_start_at_least_the_gap_apart(tmp_path):
    clock = Clock()
    api = FakeAPI(world(1, sizes=(3, 12)))
    run(api, tmp_path, clock=clock, e=entry(workers=1))
    assert clock.sleeps.count(0.5) == len(api.calls) - 1


def test_http_429_holds_and_honours_retry_after(tmp_path):
    clock = Clock()
    data = world(1, sizes=(12, 25))
    api = FakeAPI(data, limit={("20230301", 8, 2): 2})
    store, m = run(api, tmp_path, clock=clock)
    assert "2 answers asked to slow down (HTTP 429)." in m["notes"]
    assert 7.0 in clock.sleeps
    assert f"{len(data)} complete, 0 partial" in m["notes"]


def test_a_page_that_keeps_failing_leaves_its_cell_partial(tmp_path):
    data = world(1, sizes=(22, 30))
    api = FakeAPI(data, fail={("20230301", 8, 2): 99})
    store, m = run(api, tmp_path)
    assert m["status"] == "created"
    assert "Cells partial: 2023-03-01 m8." in m["notes"]
    assert "[partial: 1 pages gave_up]" in m["notes"]
    assert api.calls.count(("20230301", 8, 2)) == 3  # `tries`
    n = len(data[("20230301", 8)])
    assert f"2023-03-01 m8 {n}/{n - 10}/2 of 3" in m["notes"]


def test_an_api_that_never_answers_stops_early_and_uploads_nothing(tmp_path):
    data = world(1)
    fail = {(w.replace("-", ""), c, 1): 99 for w in WINDOWS for c in CODES}
    store = MemoryStore()
    api = FakeAPI(data, fail=fail)
    with pytest.raises(AcquireError, match="no usable answer from the API: 3 cells failed") as err:
        run(api, tmp_path, store=store)
    assert "still failing after its retries: HTTP 503)" in str(err.value)  # says the last error
    assert len(api.calls) == 9  # 3 cells x 3 tries, not the whole grid
    assert store.list("data/") == []


def test_a_probe_that_reads_no_item_stops(tmp_path):
    store = MemoryStore()
    api = FakeAPI({}, refuse={6: 400, 8: 400})
    with pytest.raises(AcquireError, match="no item was read .*2 cells refused"):
        run(api, tmp_path, store=store)
    assert store.list("data/") == []


# --- write-once, settings, catalog -----------------------------------------------------------


def test_a_second_run_fetches_nothing(tmp_path):
    from terrain.manifest import write_manifest

    data = world(1, sizes=(3, 12))
    store, m = run(FakeAPI(data), tmp_path / "a")
    write_manifest(m, store, tmp_path / "m.json")
    api = FakeAPI(data)
    _, again = run(api, tmp_path / "b", store=store, today=date(2026, 12, 25))
    assert again["status"] == "unchanged"
    assert api.calls == []
    assert again["gcs_prefix"] == m["gcs_prefix"] and again["files"] == m["files"]
    assert len(store.list(ROOT)) == 2


@pytest.mark.parametrize(
    "bad",
    [
        {"workers": 3},
        {"gap": 0.1},
        {"page_size": 500},
        {"max_calls": 12001},
        {"max_minutes": 151},
        {"max_minutes": 0},
        {"windows": []},
        {"windows": ["2023-03-01", "2023-03-01"]},
        {"windows": ["March 2023"]},
        {"modalities": [6, 6]},
        {"modalities": ["6"]},
        {"tries_429": 50},
    ],
)
def test_settings_outside_their_bounds_stop_before_any_call(tmp_path, bad):
    api = FakeAPI(world(1))
    with pytest.raises(AcquireError, match="pncp_probe: "):
        run(api, tmp_path, e=entry(**bad))
    assert api.calls == []


def test_the_catalog_entry_and_the_contract():
    e = dataset("pncp_probe")
    assert e["gcs"] == ROOT
    assert e["contract"] == "data/contracts/pncp_probe.md"
    assert e["status"] == "planned"
    assert "sealed" not in e and "derived" not in e
    assert "idea 0049" in e["notes"].lower() and "campaign 0047" in e["notes"]
    assert "delegation of 2026-12-03" in " ".join(e["notes"].split())
    cfg = pncp.settings(e)
    assert cfg.base.startswith("https://www.pncp.gov.br/")
    assert len(cfg.windows) == 16
    assert {w[0].year for w in cfg.windows} == {2023, 2024, 2025, 2026}
    assert {w[0].month for w in cfg.windows} == {3, 6, 9, 11}
    assert all((w[0].day, w[1].day) == (1, 7) for w in cfg.windows)
    assert [w[0].year for w in cfg.windows[:4]] == [2023, 2024, 2025, 2026]  # a year each first
    assert cfg.modalities == tuple(range(1, 15))
    assert (cfg.page_size, cfg.workers, cfg.gap) == (50, 2, 0.5)
    assert (cfg.max_calls, cfg.max_minutes) == (12000, 150.0)
    url = pncp.page_url(cfg, cfg.windows[0], 8, 3)
    assert url == (
        "https://www.pncp.gov.br/api/consulta/v1/contratacoes/publicacao?dataInicial=20230301"
        "&dataFinal=20230307&codigoModalidadeContratacao=8&pagina=3&tamanhoPagina=50"
    )
    text = (REPO / e["contract"]).read_text(encoding="utf-8")
    for column in pncp.COLUMNS:
        assert f"`{column}`" in text
    for name in (*pncp.PARAMS.values(), *pncp.TOP.values()):
        assert name in text
    for path in pncp.FIELDS.values():
        assert path[-1] in text
    assert "not split by sample half" in text
    assert "unverified" in text.lower()
    script = (REPO / "pipeline/acquire/pncp_probe.py").read_text(encoding="utf-8")
    assert "from terrain.pncp import run" in script
