"""Transferegov Pix acquire (decision 0022) on a fake API.

Every id, CNPJ, code, text and value is made up here.
"""

import gzip
import json
from datetime import date
from urllib.parse import parse_qs, urlsplit

import pytest

from terrain import transferegov as tg
from terrain.catalog import dataset
from terrain.http import HTTPStatusError
from terrain.manifest import validate_manifest
from terrain.pixtext import text_key as pix_key
from terrain.storage import MemoryStore

BASE = "https://api.example.test/especiais"
ENTES = "https://siconfi.example.test/tt/entes"
ENTRY = {
    "name": "transferegov_pix_plans",
    "gcs": "data/raw/transferegov/especiais/",
    "transferegov": {
        "base": BASE,
        "entes": ENTES,
        "workers": 3,
        "gap": 0.5,
        "tries": 3,
        "tries_429": 5,
        "passes": 2,
    },
}
SIZE = 3  # the fake page size (the real one is 200)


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


def plan(i: int, **extra) -> dict:
    row = {
        "id_plano_acao": i,
        "codigo_plano_acao": f"0903-{i:06d}",
        "ano_plano_acao": 2021,
        "modalidade_plano_acao": "Especial",
        "situacao_plano_acao": "CIENTE",
        "data_aceite_plano_acao": "2021-05-19",
        "ano_emenda_parlamentar_plano_acao": 2021,
        "codigo_parlamentar_emenda_plano_acao": 1234,
        "sequencial_emenda_parlamentar_plano_acao": i,
        "numero_emenda_parlamentar_plano_acao": 202112340000 + i,
        "categoria_despesa_plano_acao": "INVESTIMENTO",
        "codigo_descricao_areas_politicas_publicas_plano_acao": "15-Urbanismo / 451-Infra",
        "valor_custeio_plano_acao": 0.0,
        "valor_investimento_plano_acao": 1000.0 * i,
        "id_beneficiario": 1,
        "id_objeto": None,
        "nome_objeto": None,
        "id_programa": 3,
        "detalhamento_objeto": None,
        "descricao_programacao_orcamentaria_plano_acao": None,
        "motivo_impedimento_plano_acao": None,
        # fields the acquire must drop
        "numero_conta_plano_acao": "99999",
        "nome_parlamentar_emenda_plano_acao": "Made Up Name",
        "email_camara": None,
    }
    row.update(extra)
    return row


def tables(n_plans: int = 7) -> dict[str, list[dict]]:
    plans = [plan(i) for i in range(1, n_plans + 1)]
    plans[1]["detalhamento_objeto"] = "  pavimentação   da rua  "
    work = [
        {
            "id_plano_trabalho": 100 + i,
            "id_plano_acao": i,
            "situacao_plano_trabalho": "Legado ADPF 854 STF / NT - TCU" if i % 2 else "Aprovado",
            "dt_hora_situacao_plano_trabalho": "2025-01-01T10:00:00",
            "dt_hora_pt_aprovado": None,
            "ind_orcamento_proprio_plano_trabalho": "Sim",
            "data_inicio_execucao_plano_trabalho": "2025-01-01",
            "data_fim_execucao_plano_trabalho": "2026-01-01",
            "prazo_execucao_meses_plano_trabalho": 12,
            "classificacao_orcamentaria_pt": "PODER: 02",
            "ind_justificativa_prorrogacao_atraso_pt": "NÃO",
            "ind_justificativa_prorrogacao_paralizacao_pt": "NÃO",
            "justificativa_prorrogacao_paralizacao_pt": "a reason in free text",
            "ind_orgao_analises_pendentes": "Não",
        }
        for i in range(1, n_plans + 1)
    ]
    executors = [
        {
            "id_executor": 500 + i,
            "id_plano_acao": i,
            "cnpj_executor": "00000000000191",
            "nome_executor": "MUNICIPIO DE TESTE",
            "objeto_executor": f"OBRA NUMERO {i}",
            "vl_custeio_executor": 0.0,
            "vl_investimento_executor": 1000.0 * i,
            "ind_recursos_gerenciados_conta_especifica_executor": "Não",
            "numero_conta_executor": "12345",
        }
        for i in range(1, n_plans + 1)
    ]
    purposes = [
        {
            "id_executor": 500 + i,
            "cd_area_politica_publica_tipo_pt": 15,
            "area_politica_publica_tipo_pt": "Urbanismo",
            "cd_area_politica_publica_pt": 451,
            "area_politica_publica_pt": "Infra",
        }
        for i in range(1, n_plans + 1)
    ]
    beneficiaries = [
        {
            "id_beneficiario": 1,
            "uf_beneficiario": "RO",
            "nome_beneficiario": "MUNICIPIO DE X",
            "cnpj_beneficiario": "11111111000111",
            "id_ente": 9,
        },  # fmt: skip
        {
            "id_beneficiario": 2,
            "uf_beneficiario": "RO",
            "nome_beneficiario": "ESTADO DE Y",
            "cnpj_beneficiario": "22222222000122",
            "id_ente": 8,
        },  # fmt: skip
    ]
    return {
        "beneficiarios-especiais": beneficiaries,
        "planos-acao-especiais": plans,
        "planos-trabalho-especiais": work,
        "executores-especiais": executors,
        "finalidade-especiais": purposes,
    }


class FakeAPI:
    """Pages of SIZE rows; `fail` maps (endpoint, page) to HTTP 503 answers left."""

    def __init__(self, data=None, *, fail=None, limit=None, shift=None, dates=None):
        self.data = data or tables()
        self.fail = dict(fail or {})
        self.limit = dict(limit or {})  # (endpoint, page) -> HTTP 429 answers left
        self.shift = shift  # (endpoint, page): answers with total_items + 1
        self.dates = list(dates or ["2026-12-05T00:00:00"])
        self.calls: list[str] = []

    def json(self, url: str):
        self.calls.append(url)
        parts = urlsplit(url)
        if url == ENTES:
            items = [
                {"cod_ibge": 1100015, "cnpj": "11111111000111", "esfera": "M", "ente": "X"},
                {"cod_ibge": 1100023, "cnpj": "33333333000133", "esfera": "M", "ente": "Z"},
                {"cod_ibge": 11, "cnpj": "22222222000122", "esfera": "E", "ente": "Y"},
            ]
            return {"items": items, "hasMore": False}
        endpoint = parts.path.rsplit("/", 1)[-1]
        if endpoint == "data-atualizacao":
            value = self.dates.pop(0) if len(self.dates) > 1 else self.dates[0]
            return {"data_ultima_atualizacao": value}
        q = {k: v[0] for k, v in parse_qs(parts.query).items()}
        page, size = int(q["pagina"]), int(q["tamanho_da_pagina"])
        key = (endpoint, page)
        if self.fail.get(key, 0) > 0:
            self.fail[key] -= 1
            raise HTTPStatusError("GET", url, 503, "Service Unavailable")
        if self.limit.get(key, 0) > 0:
            self.limit[key] -= 1
            raise HTTPStatusError("GET", url, 429, "Too Many Requests", retry_after="7")
        rows = self.data[endpoint]
        total = len(rows) + (1 if self.shift == key else 0)
        return {
            "data": rows[(page - 1) * size : page * size],
            "total_pages": -(-len(rows) // size),
            "total_items": total,
            "page_number": page,
            "page_size": size,
        }


@pytest.fixture(autouse=True)
def small_world(monkeypatch):
    monkeypatch.setattr(tg, "PAGE_SIZE", SIZE)
    monkeypatch.setattr(tg, "MIN_ENTES_MUNICIPALITIES", 2)
    monkeypatch.setattr(tg, "TABLES", tuple(tg.Table(**{**t.__dict__, "min_rows": 1})
                                           for t in tg.TABLES))  # fmt: skip


def run(api, tmp_path, store=None, clock=None):
    store = store or MemoryStore()
    clock = clock or Clock()
    m = tg.acquire(
        store, api, ENTRY, date(2026, 12, 5), tmp_path, "abc", sleep=clock.sleep, clock=clock
    )
    return store, m


def read(store, m, name):
    path = next(f["path"] for f in m["files"] if f["path"].endswith(f"/{name}.jsonl.gz"))
    return [json.loads(line) for line in gzip.decompress(store.read_bytes(path)).splitlines()]


def test_writes_every_table_and_a_valid_manifest(tmp_path):
    store, m = run(FakeAPI(), tmp_path)
    assert m["status"] == "created"
    assert validate_manifest(m, stage="acquire", dataset="transferegov_pix_plans") == []
    assert m["gcs_prefix"] == "data/raw/transferegov/especiais/2026-12-05/"
    names = sorted(f["path"].rsplit("/", 1)[-1] for f in m["files"])
    assert names == sorted(["entes.json", *(tg.table_file(t) for t in tg.TABLES)])
    assert len(read(store, m, "planos_acao")) == 7
    assert "API data date 2026-12-05T00:00:00." in m["notes"]
    assert "planos_acao: total_items 7, 7 rows stored" in m["notes"]


def test_only_named_fields_are_stored_and_texts_become_keys(tmp_path):
    store, m = run(FakeAPI(), tmp_path)
    plans = read(store, m, "planos_acao")
    assert "numero_conta_plano_acao" not in plans[0]
    assert "nome_parlamentar_emenda_plano_acao" not in plans[0]
    assert "detalhamento_objeto" not in plans[0]
    # the same key as the label file: pixtext's normalisation, then SHA-256
    assert plans[1]["detalhamento_objeto_key"] == pix_key("PAVIMENTAÇÃO DA RUA")
    assert plans[0]["detalhamento_objeto_key"] is None  # no text, no key
    execs = read(store, m, "executores")
    assert set(execs[0]) == {*tg.TABLES[3].keep, "objeto_executor_key"}
    assert execs[2]["objeto_executor_key"] == pix_key("obra numero 3")
    work = read(store, m, "planos_trabalho")
    assert "justificativa_prorrogacao_paralizacao_pt" not in work[0]
    assert "fields not stored: email_camara, nome_parlamentar_emenda_plano_acao, " in m["notes"]
    for f in m["files"]:
        if f["path"].endswith(".jsonl.gz"):
            raw = gzip.decompress(store.read_bytes(f["path"])).decode("utf-8")
            for word in ("OBRA NUMERO", "pavimenta", "free text", "Made Up Name", "12345"):
                assert word not in raw


def test_files_are_sorted_and_byte_stable(tmp_path):
    data = tables()
    data["planos-acao-especiais"] = list(reversed(data["planos-acao-especiais"]))
    store1, m1 = run(FakeAPI(data), tmp_path / "a")
    store2, m2 = run(FakeAPI(), tmp_path / "b")
    ids = [r["id_plano_acao"] for r in read(store1, m1, "planos_acao")]
    assert ids == sorted(ids)
    assert [f["sha256"] for f in m1["files"]] == [f["sha256"] for f in m2["files"]]


def test_identical_repeats_are_stored_once(tmp_path):
    data = tables()
    data["executores-especiais"].insert(2, dict(data["executores-especiais"][1]))
    store, m = run(FakeAPI(data), tmp_path)
    assert len(read(store, m, "executores")) == 7
    assert "executores: total_items 8, 7 rows stored, 1 identical repeats" in m["notes"]


def test_rows_sharing_a_key_with_other_content_stop_above_the_share(tmp_path):
    data = tables()
    other = dict(data["executores-especiais"][1], vl_investimento_executor=1.0)
    data["executores-especiais"].append(other)
    with pytest.raises(tg.TransferegovError, match="executores: 1 of 8 rows share a key"):
        run(FakeAPI(data), tmp_path)


def test_a_missing_field_stops(tmp_path):
    data = tables()
    del data["finalidade-especiais"][4]["cd_area_politica_publica_pt"]
    with pytest.raises(tg.TransferegovError, match="finalidades: a row has no field"):
        run(FakeAPI(data), tmp_path)


def test_a_failing_page_is_retried_then_a_later_pass_gets_it(tmp_path, capsys):
    api = FakeAPI(fail={("executores-especiais", 2): 4})  # 3 tries a pass
    store, m = run(api, tmp_path)
    assert m["status"] == "created"
    assert "executores: pass 1 of 2 left 1 pages" in capsys.readouterr().out
    page3 = [u for u in api.calls if "executores-especiais?pagina=3" in u]
    assert len(page3) == 1  # pages already in are not fetched again


def test_a_page_failing_every_pass_stops_and_uploads_nothing(tmp_path):
    store = MemoryStore()
    api = FakeAPI(fail={("planos-acao-especiais", 3): 99})
    with pytest.raises(tg.TransferegovError, match="planos_acao: 1 pages still failing"):
        run(api, tmp_path, store=store)
    assert store.list("data/raw/") == []


def test_http_429_holds_and_gets_its_own_tries(tmp_path):
    clock = Clock()
    api = FakeAPI(limit={("finalidade-especiais", 2): 4})
    store, m = run(api, tmp_path, clock=clock)
    assert m["status"] == "created"
    assert "4 answers asked to slow down (HTTP 429)." in m["notes"]
    assert 7.0 in clock.sleeps  # Retry-After honoured, every thread held


def test_a_table_that_changes_part_way_stops(tmp_path):
    with pytest.raises(tg.TransferegovError, match="the table changed"):
        run(FakeAPI(shift=("planos-acao-especiais", 2)), tmp_path)


def test_a_new_update_date_during_the_run_stops(tmp_path):
    api = FakeAPI(dates=["2026-12-05T00:00:00", "2026-12-06T00:00:00"])
    with pytest.raises(tg.TransferegovError, match="data-atualizacao changed"):
        run(api, tmp_path)


def test_pages_that_do_not_add_up_stop(tmp_path, monkeypatch):
    api = FakeAPI()
    original = api.json

    def short(url):
        body = original(url)
        if "planos-trabalho-especiais?pagina=3&" in url:
            body["data"] = []  # the last page, its one row missing
        return body

    monkeypatch.setattr(api, "json", short)
    with pytest.raises(tg.TransferegovError, match="planos_trabalho: 6 rows in 3 pages"):
        run(api, tmp_path)


def test_too_few_rows_stop(tmp_path, monkeypatch):
    monkeypatch.setattr(tg, "TABLES", tuple(tg.Table(**{**t.__dict__, "min_rows": 8})
                                           for t in tg.TABLES))  # fmt: skip
    with pytest.raises(tg.TransferegovError, match="beneficiarios: 2 rows, expected at least 8"):
        run(FakeAPI(), tmp_path)


def test_entes_are_checked(tmp_path, monkeypatch):
    monkeypatch.setattr(tg, "MIN_ENTES_MUNICIPALITIES", 3)
    with pytest.raises(tg.TransferegovError, match="entes: 2 municipalities"):
        run(FakeAPI(), tmp_path)


def test_an_existing_manifest_makes_the_acquire_unchanged(tmp_path):
    store, first = run(FakeAPI(), tmp_path / "a")
    store.create(first["gcs_prefix"] + "_MANIFEST.json", json.dumps(first).encode("utf-8"))
    api = FakeAPI()
    _, second = run(api, tmp_path / "b", store=store)
    assert second["status"] == "unchanged" and second["gcs_prefix"] == first["gcs_prefix"]
    assert api.calls == []


def test_spacer_starts_calls_gap_apart():
    clock = Clock()
    spacer = tg.Spacer(0.5, clock.sleep, clock)
    for _ in range(3):
        spacer.wait()
    assert clock.sleeps == [0.5, 0.5]


@pytest.mark.parametrize(
    ("text", "key"),
    [(None, None), ("   ", None), ("a  b", pix_key("A B"))],
)
def test_text_key_matches_pixtext(text, key):
    assert tg.text_key(text) == key


def test_catalog_settings_fit_the_workflow():
    """About 1,380 pages at 2 calls at a time and 0.5 s apart fit the job's 180 minutes."""
    cfg = dataset("transferegov_pix_plans")["transferegov"]
    assert int(cfg["workers"]) <= 2 and float(cfg["gap"]) >= 0.5
    assert int(cfg["tries_429"]) > int(cfg["tries"]) and int(cfg["passes"]) >= 2
    # 3 s a page seen from a sandbox: minutes for the whole acquire
    assert 1400 * max(3.0 / int(cfg["workers"]), float(cfg["gap"])) / 60 < 120
