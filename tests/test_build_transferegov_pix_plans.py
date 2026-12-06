"""The Pix plans table (decision 0022) on a small synthetic world.

Town A is in the exploration half, town B in the other half; S is a state and U a
beneficiary whose CNPJ is in no list. Every id, CNPJ, code, key and value is made up here.
"""

import gzip
import io
import json

import polars as pl
import pytest

from terrain import transferegov as acquire_module
from terrain.builds import transferegov_pix_plans as tp
from terrain.builds.transferegov_pix_plans import BuildError, build, parse_areas
from terrain.explore import EXPLORE_LIST, EXPLORE_LIST_NON_AMAZON
from terrain.manifest import sha256_file, write_manifest
from terrain.storage import MemoryStore

A, B = "1100015", "3550308"
DERIVED = "data/derived/transferegov_pix_plans/"
SEALED = "sealed/outcomes/transferegov_pix_plans/"
RAW = "data/raw/transferegov/especiais/2026-12-05/"
KEY1, KEY2 = "a" * 64, "b" * 64
URB = "15-Urbanismo / 451-Infraestrutura Urbana"
CULT = "13-Cultura / 391-Patrimônio Histórico, Artístico e Arqueológico"
ENTES = [
    {"cod_ibge": int(A), "cnpj": "11111111000111", "esfera": "M"},
    {"cod_ibge": int(B), "cnpj": "22222222000122", "esfera": "M"},
    {"cod_ibge": 11, "cnpj": "33333333000133", "esfera": "E"},
]
BENEFICIARIES = [
    {"id_beneficiario": 1, "uf_beneficiario": "RO", "cnpj_beneficiario": "11111111000111"},
    {"id_beneficiario": 2, "uf_beneficiario": "SP", "cnpj_beneficiario": "22222222000122"},
    {"id_beneficiario": 3, "uf_beneficiario": "RO", "cnpj_beneficiario": "33333333000133"},
    {"id_beneficiario": 4, "uf_beneficiario": "RO", "cnpj_beneficiario": "44444444000144"},
]


def plan(i, ben=1, areas=URB, year=2021, current=0.0, capital=100.0, **extra):
    row = {
        "id_plano_acao": i,
        "codigo_plano_acao": f"0903-{i:06d}",
        "ano_plano_acao": year,
        "situacao_plano_acao": "CIENTE",
        "data_aceite_plano_acao": "2021-05-19",
        "codigo_parlamentar_emenda_plano_acao": 1234,
        "numero_emenda_parlamentar_plano_acao": 202112340000 + i,
        "categoria_despesa_plano_acao": "INVESTIMENTO",
        "codigo_descricao_areas_politicas_publicas_plano_acao": areas,
        "valor_custeio_plano_acao": current,
        "valor_investimento_plano_acao": capital,
        "id_beneficiario": ben,
        "id_objeto": None,
        "nome_objeto": None,
        "detalhamento_objeto_key": None,
    }
    row.update(extra)
    return row


def world_tables(plans=None):
    plans = plans or [
        plan(1, ben=1, areas=f"{URB} , {CULT}", current=50.0, capital=150.0),
        plan(2, ben=1, areas="", detalhamento_objeto_key=KEY2),
        plan(3, ben=2),
        plan(4, ben=3, capital=10.0),
        plan(5, ben=4, capital=0.5),
    ]
    plans += [plan(10 + i, ben=2) for i in range(5)]  # enough plans for the shares
    work = [
        {"id_plano_trabalho": 101, "id_plano_acao": 1, "situacao_plano_trabalho": "Aprovado",
         "dt_hora_situacao_plano_trabalho": "2024-01-01T00:00:00", "dt_hora_pt_aprovado": None},
        {"id_plano_trabalho": 102, "id_plano_acao": 1,
         "situacao_plano_trabalho": "Legado ADPF 854 STF / NT - TCU",
         "dt_hora_situacao_plano_trabalho": "2025-01-01T00:00:00", "dt_hora_pt_aprovado": None},
        {"id_plano_trabalho": 103, "id_plano_acao": 3, "situacao_plano_trabalho": "Aprovado",
         "dt_hora_situacao_plano_trabalho": "2025-01-01T00:00:00",
         "dt_hora_pt_aprovado": "2025-02-01T00:00:00"},
    ]  # fmt: skip
    executors = [
        {"id_executor": 501, "id_plano_acao": 1, "vl_custeio_executor": 50.0,
         "vl_investimento_executor": 100.0, "objeto_executor_key": KEY1},
        {"id_executor": 502, "id_plano_acao": 1, "vl_custeio_executor": 0.0,
         "vl_investimento_executor": 50.0, "objeto_executor_key": KEY1},
        {"id_executor": 503, "id_plano_acao": 3, "vl_custeio_executor": 0.0,
         "vl_investimento_executor": 100.0, "objeto_executor_key": None},
    ]  # fmt: skip
    purposes = [
        {"id_executor": 501, "cd_area_politica_publica_tipo_pt": 15,
         "cd_area_politica_publica_pt": 451},
        {"id_executor": 502, "cd_area_politica_publica_tipo_pt": 8,
         "cd_area_politica_publica_pt": 244},
    ]  # fmt: skip
    return {
        "beneficiarios": BENEFICIARIES,
        "planos_acao": plans,
        "planos_trabalho": work,
        "executores": executors,
        "finalidades": purposes,
    }


def jsonl_gz(rows):
    text = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows)
    return gzip.compress(text.encode("utf-8"), mtime=0)


def world(tmp_path, tables=None):
    store = MemoryStore()
    store.create(EXPLORE_LIST, f"code_ibge\n{A}\n".encode())
    store.create(EXPLORE_LIST_NON_AMAZON, b"code_ibge\n5300108\n")
    tables = tables or world_tables()
    files = {acquire_module.table_file(t): jsonl_gz(tables[t.name]) for t in acquire_module.TABLES}
    files["entes.json"] = json.dumps(ENTES).encode("utf-8")
    entries = []
    for name, data in files.items():
        path = tmp_path / name
        path.write_bytes(data)
        store.create(RAW + name, data)
        entries.append({"path": RAW + name, "sha256": sha256_file(path), "bytes": len(data)})
    manifest = {"dataset": "transferegov_pix_plans", "stage": "acquire", "status": "created",
                "gcs_prefix": RAW, "created_at": "2026-12-05T00:00:00+00:00",
                "code_commit": "x", "sources": [], "files": entries, "notes": ""}  # fmt: skip
    return store, manifest


def run(tmp_path, store, manifest):
    m = build(store, manifest, derived_root=DERIVED, sealed_root=SEALED,
              tmp_dir=tmp_path / "work", code_commit="abc",
              created_at="2026-12-05T01:00:00+00:00")  # fmt: skip
    if m["status"] == "created":
        write_manifest(m, store, tmp_path / "out.json")
    return m


def read(store, path):
    return pl.read_parquet(io.BytesIO(store.read_bytes(path)))


def rows_by_id(frame):
    return {r["id_plano_acao"]: r for r in frame.iter_rows(named=True)}


def sealed_frame(store):
    return read(store, next(p for p in store.list(SEALED) if p.endswith("plans.parquet")))


def test_columns_and_split(tmp_path):
    store, manifest = world(tmp_path)
    m = run(tmp_path, store, manifest)
    assert m["status"] == "created"
    derived = read(store, m["gcs_prefix"] + "plans.parquet")
    assert derived.columns == list(tp.PLAN_SCHEMA)
    assert set(derived["cd_ibge"]) == {A} and sorted(derived["id_plano_acao"]) == [1, 2]
    sealed = rows_by_id(sealed_frame(store))
    assert sealed[3]["recipient"] == "municipality" and sealed[3]["cd_ibge"] == B
    assert sealed[4]["recipient"] == "state" and sealed[4]["cd_ibge"] is None
    assert sealed[5]["recipient"] == "unmatched" and sealed[5]["cnpj"] == "44444444000144"
    assert "plans=10; beneficiaries=4 (municipality=2, state=1, unmatched=1)" in m["notes"]
    assert "exploration_half: plans=2, towns=1" in m["notes"]


def test_functions_values_executors_and_work_plan(tmp_path):
    store, manifest = world(tmp_path)
    m = run(tmp_path, store, manifest)
    one, two = (rows_by_id(read(store, m["gcs_prefix"] + "plans.parquet"))[i] for i in (1, 2))
    # a subfunction name with a comma is one pair, not two
    assert one["functions"] == ["13", "15"] and one["subfunctions"] == ["391", "451"]
    assert one["function_pairs"] == ["13.391", "15.451"] and one["n_functions"] == 2
    assert one["value_current"] == 50.0 and one["value_capital"] == 150.0 and one["value"] == 200.0
    assert one["n_executors"] == 2 and one["exec_value_capital"] == 150.0
    assert one["exec_functions"] == ["08", "15"] and one["exec_function_pairs"] == [
        "08.244",
        "15.451",
    ]
    assert one["object_keys"] == [KEY1]
    # two work plans: the highest id wins
    assert one["adpf_legacy"] is True and one["work_plan_status_at"] == "2025-01-01T00:00:00"
    assert one["amendment"] == "202112340001" and one["amendment_year"] == 2021
    assert one["plan_code"] == "0903-000001"
    assert two["functions"] == [] and two["n_functions"] == 0 and two["detail_key"] == KEY2
    assert two["adpf_legacy"] is None and two["n_executors"] == 0
    assert "plans_with_several_work_plans=1" in m["notes"]


def test_rerun_is_unchanged(tmp_path):
    store, manifest = world(tmp_path)
    first = run(tmp_path, store, manifest)
    second = run(tmp_path, store, manifest)
    assert second["status"] == "unchanged" and second["gcs_prefix"] == first["gcs_prefix"]


@pytest.mark.parametrize(
    ("text", "pairs"),
    [
        (None, []),
        ("  ", []),
        ("8-Assistência Social / 244-Assistência Comunitária", [("08", "244")]),
        (f"{URB} , {CULT}", [("13", "391"), ("15", "451")]),
        (f"{URB},{URB}", [("15", "451")]),
        ("Urbanismo", None),
        ("15-Urbanismo", None),
        ("99-Nada / 451-Infra", None),
    ],
)
def test_parse_areas(text, pairs):
    assert parse_areas(text) == pairs


def test_a_repeated_plan_id_stops(tmp_path):
    tables = world_tables()
    tables["planos_acao"].append(plan(3, ben=2))
    store, manifest = world(tmp_path, tables)
    with pytest.raises(BuildError, match="plans: 1 repeated ids"):
        run(tmp_path, store, manifest)
    assert store.list(DERIVED) == [] and store.list(SEALED) == []


def test_a_bad_amendment_or_value_stops(tmp_path):
    tables = world_tables()
    tables["planos_acao"][2]["numero_emenda_parlamentar_plano_acao"] = 123
    tables["planos_acao"][3]["valor_custeio_plano_acao"] = None
    store, manifest = world(tmp_path, tables)
    with pytest.raises(BuildError, match="1 amendment numbers .* 1 values that are not"):
        run(tmp_path, store, manifest)


def test_unreadable_function_fields_stop_above_the_share(tmp_path, monkeypatch):
    seen = {}
    monkeypatch.setattr(tp, "write_profile", lambda check, counts: seen.update({check: counts}))
    tables = world_tables()
    tables["planos_acao"][2]["codigo_descricao_areas_politicas_publicas_plano_acao"] = "Saúde"
    store, manifest = world(tmp_path, tables)
    with pytest.raises(BuildError, match="1 of 9 function fields cannot be read"):
        run(tmp_path, store, manifest)
    assert ("all", "unparseable", 1) in seen["transferegov_plan_functions"]


def test_value_to_unknown_beneficiaries_stops_above_the_share(tmp_path):
    tables = world_tables()
    tables["planos_acao"][4]["valor_investimento_plano_acao"] = 100.0
    store, manifest = world(tmp_path, tables)
    with pytest.raises(BuildError, match="go to a beneficiary not in the entes list"):
        run(tmp_path, store, manifest)


def test_a_year_with_few_function_codes_stops(tmp_path, monkeypatch):
    monkeypatch.setattr(tp, "MAX_UNREAD_AREAS", 1.0)
    tables = world_tables()
    for p in tables["planos_acao"][5:8]:
        p["codigo_descricao_areas_politicas_publicas_plano_acao"] = None
    store, manifest = world(tmp_path, tables)
    with pytest.raises(BuildError, match="plans 2021: only 6 of 10 have a function code"):
        run(tmp_path, store, manifest)


def test_no_text_or_name_column_in_the_output():
    text_like = {c for c, t in tp.PLAN_SCHEMA.items() if t == pl.Utf8}
    # codes, dates, keys, fixed vocabularies and the official object list's name only
    assert text_like == {
        "plan_code", "amendment", "author_code", "plan_status", "accepted_on", "recipient",
        "cnpj", "cd_ibge", "uf", "category", "object_name", "detail_key", "work_plan_status",
        "work_plan_status_at", "work_plan_approved_at",
    }  # fmt: skip
