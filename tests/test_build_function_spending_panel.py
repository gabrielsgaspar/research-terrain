"""The function-spending panel (idea 0028) on a small synthetic world.

Towns A, B and P are in the exploration half; C and E go to sealed. P (Paraty) and C
(Sant'Ana do Livramento) are the culture build's towns with older names; E never declares.
Every amount is made up here.
"""

import gzip
import io
import json

import polars as pl
import pytest

from terrain.builds import function_spending_panel as fp
from terrain.builds.function_spending_panel import BuildError, build
from terrain.explore import EXPLORE_LIST, EXPLORE_LIST_NON_AMAZON
from terrain.manifest import sha256_file, write_manifest
from terrain.storage import MemoryStore

A, B, C, P, E = "1100015", "3550308", "4317103", "3303807", "5300108"
TOWNS = [
    (A, "RO", "Alta Floresta D'Oeste"),
    (B, "SP", "São Paulo"),
    (C, "RS", "Sant'Ana do Livramento"),
    (P, "RJ", "Paraty"),
    (E, "DF", "Brasília"),
]
DERIVED = "data/derived/function_spending_panel/"
SEALED = "sealed/outcomes/function_spending_panel/"


def dca_line(code, year, conta, valor, coluna="Despesas Empenhadas"):
    return {"exercicio": year, "cod_ibge": int(code), "coluna": coluna, "conta": conta,
            "valor": valor}  # fmt: skip


def town_lines(code, year, health=300.0):
    total = "Despesas (Exceto Intraorçamentárias)" if year < 2018 else (
        "Despesas Exceto Intraorçamentárias")  # fmt: skip
    return [
        dca_line(code, year, total, 1_000.0),
        dca_line(code, year, total, 900.0, coluna="Despesas Liquidadas"),
        dca_line(code, year, "04 - Administração", 150.0),
        dca_line(code, year, "FU04 - Demais Subfunções", 20.0),
        dca_line(code, year, "04.122 - Administração Geral", 130.0),
        dca_line(code, year, "10 - Saúde", health),
        dca_line(code, year, "10 - Saúde", 280.0, coluna="Despesas Pagas"),
        dca_line(code, year, "10.301 - Atenção Básica", 200.0),
        dca_line(code, year, "12 - Educação", 250.0),
        dca_line(code, year, "26 - Transporte", 40.0),
        dca_line(code, year, "Despesas Intraorçamentárias", 50.0),
    ]


def dca_year(year, extra=(), skip=()):
    lines = []
    for code in (A, B, C, P):
        if code not in skip:
            lines += town_lines(code, year)
    return lines + list(extra)


def jsonl_gz(lines):
    text = "".join(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n" for x in lines)
    return gzip.compress(text.encode("utf-8"), mtime=0)


def parquet(frame):
    buf = io.BytesIO()
    frame.write_parquet(buf)
    return buf.getvalue()


def manifest(store, prefix, files, dataset, tmp_path):
    entries = []
    for name, data in files.items():
        path = tmp_path / f"{dataset}_{name}"
        path.write_bytes(data)
        store.create(prefix + name, data)
        entries.append({"path": prefix + name, "sha256": sha256_file(path), "bytes": len(data)})
    stage = "build" if prefix.startswith("data/derived") else "acquire"
    return {"dataset": dataset, "stage": stage, "status": "created", "gcs_prefix": prefix,
            "created_at": "2026-12-04T00:00:00+00:00", "code_commit": "x", "sources": [],
            "files": entries, "notes": ""}  # fmt: skip


def world(tmp_path, dca=None, entes=None, drop_year=None):
    store = MemoryStore()
    store.create(EXPLORE_LIST, f"code_ibge\n{A}\n{P}\n".encode())
    store.create(EXPLORE_LIST_NON_AMAZON, f"code_ibge\n{B}\n".encode())
    entes = entes or [{"cod_ibge": int(cd), "ente": name} for cd, _, name in TOWNS[:4]]
    sic = []
    for group in fp.SICONFI_TARGETS:
        files = {"entes.json": json.dumps(entes).encode("utf-8")}
        y = int(group)
        if y != drop_year:
            files[f"dca_{y}.jsonl.gz"] = jsonl_gz((dca or {}).get(y) or dca_year(y))
        sic.append(manifest(store, f"data/raw/tesouro/siconfi_dca/{group}/2026-12-04/", files,
                            f"tesouro_siconfi_dca_{group}", tmp_path))  # fmt: skip
    munis = pl.DataFrame(TOWNS, schema=["cd_ibge", "uf", "name_ibge"], orient="row")
    files = {"municipalities.parquet": parquet(munis)}
    muni_m = manifest(store, "data/derived/municipalities/m1/", files, "municipalities", tmp_path)
    pop = pl.DataFrame(
        [(y, int(c), 10_000 + y) for c, _, _ in TOWNS for y in range(2013, 2025)],
        schema={"ano": pl.Int64, "id_municipio": pl.Int64, "populacao": pl.Int64},
        orient="row",
    )
    pop_m = manifest(store, "data/raw/ibge/population_annual/2026-11-13/",
                     {"ibge_population_annual.parquet": parquet(pop)}, "ibge_population_annual",
                     tmp_path)  # fmt: skip
    return store, (sic, muni_m, pop_m)


def run(tmp_path, store, manifests):
    m = build(store, *manifests, derived_root=DERIVED, sealed_root=SEALED,
              tmp_dir=tmp_path / "work", code_commit="abc",
              created_at="2026-12-04T01:00:00+00:00")  # fmt: skip
    if m["status"] == "created":
        write_manifest(m, store, tmp_path / "out.json")
    return m


def read(store, path):
    return pl.read_parquet(io.BytesIO(store.read_bytes(path)))


def by_year(frame, cd):
    return {r["year"]: r for r in frame.filter(pl.col("cd_ibge") == cd).iter_rows(named=True)}


def test_amounts_and_split(tmp_path):
    store, manifests = world(tmp_path)
    m = run(tmp_path, store, manifests)
    assert m["status"] == "created"
    ty = read(store, m["gcs_prefix"] + "town_year.parquet")
    assert ty.columns == list(fp.TOWN_YEAR_SCHEMA)
    assert set(ty["cd_ibge"]) == {A, B, P}
    assert sorted(set(ty["year"])) == list(range(2013, 2025))
    a = by_year(ty, A)
    for y in (2013, 2024):  # both spellings of the total; committed, not liquidated or paid
        assert a[y]["reported"] and a[y]["total_spending"] == 1_000.0
        assert a[y]["fn_10"] == 300.0 and a[y]["fn_12"] == 250.0
    # the FU04 and 04.122 lines are not the function line
    assert a[2016]["fn_04"] == 150.0 and a[2016]["fn_26"] == 40.0
    # no line: nothing spent on that function
    assert a[2016]["fn_13"] == 0.0 and a[2016]["fn_28"] == 0.0
    assert a[2020]["population"] == 12_020 and a[2020]["bad_raw"] is None
    sealed = [x for x in store.list(SEALED) if x.endswith("town_year.parquet")]
    st = read(store, sealed[0])
    assert set(st["cd_ibge"]) == {C, E}
    e = st.filter(pl.col("cd_ibge") == E)
    assert not e["reported"].any() and e["fn_10"].null_count() == e.height
    assert "2013: declaring=4, matched=4, ok=4" in m["notes"]
    assert "with_fn_10=4, with_fn_12=4" in m["notes"]


def test_rerun_is_unchanged(tmp_path):
    store, manifests = world(tmp_path)
    first = run(tmp_path, store, manifests)
    second = run(tmp_path, store, manifests)
    assert second["status"] == "unchanged" and second["gcs_prefix"] == first["gcs_prefix"]


def test_a_town_that_did_not_declare_is_null(tmp_path):
    store, manifests = world(tmp_path, dca={2015: dca_year(2015, skip=(A,))})
    m = run(tmp_path, store, manifests)
    a = by_year(read(store, m["gcs_prefix"] + "town_year.parquet"), A)
    assert not a[2015]["reported"] and a[2015]["fn_10"] is None
    assert a[2015]["total_spending"] is None and a[2016]["reported"]


def test_a_line_given_twice_stops(tmp_path):
    extra = [dca_line(A, 2016, "10 - Saúde", 1.0)]
    store, manifests = world(tmp_path, dca={2016: dca_year(2016, extra)})
    with pytest.raises(BuildError, match="siconfi 2016: 1 of 4 towns give a line twice"):
        run(tmp_path, store, manifests)
    assert store.list(DERIVED) == [] and store.list(SEALED) == []


def test_a_value_that_is_not_a_number_stops(tmp_path):
    def health_of_b(x):
        return x["cod_ibge"] == int(B) and x["conta"] == "10 - Saúde"

    lines = [
        x for x in dca_year(2018) if not (health_of_b(x) and x["coluna"] == "Despesas Empenhadas")
    ]
    lines.append(dca_line(B, 2018, "10 - Saúde", "n/d"))
    store, manifests = world(tmp_path, dca={2018: lines})
    with pytest.raises(BuildError, match="siconfi 2018: 1 of 4 towns have a value"):
        run(tmp_path, store, manifests)


def test_too_few_health_lines_stop_with_a_profile(tmp_path, monkeypatch):
    seen = {}
    monkeypatch.setattr(fp, "write_profile", lambda check, counts: seen.update({check: counts}))
    lines = [
        x for x in dca_year(2021) if not (x["cod_ibge"] == int(C) and x["conta"] == "10 - Saúde")
    ]
    store, manifests = world(tmp_path, dca={2021: lines})
    with pytest.raises(BuildError, match="only 3 of 4 towns have a line for function 10"):
        run(tmp_path, store, manifests)
    assert seen == {"siconfi_function_line": [("2021", "ok", 3), ("2021", "empty", 1)]}


def test_a_siconfi_name_that_differs_stops(tmp_path):
    entes = [{"cod_ibge": int(cd), "ente": name} for cd, _, name in TOWNS[:4]]
    entes[0]["ente"] = "Outra Cidade"
    store, manifests = world(tmp_path, entes=entes)
    with pytest.raises(BuildError, match="siconfi 2013: 1 of 4 matched rows give another"):
        run(tmp_path, store, manifests)


def test_a_missing_siconfi_year_stops(tmp_path):
    store, manifests = world(tmp_path, drop_year=2019)
    with pytest.raises(BuildError, match="expected 2013-2024"):
        run(tmp_path, store, manifests)


def test_function_lines_only():
    rows, dup = fp.siconfi_rows(
        [
            dca_line(A, 2020, "10 - Saúde", 5.0),
            dca_line(A, 2020, "10.301 - Atenção Básica", 4.0),
            dca_line(A, 2020, "FU10 - Demais Subfunções", 1.0),
            dca_line(A, 2020, "99 - Reserva de Contingência", 7.0),
        ],
        {},
    )
    assert dup == 0 and rows[0]["fn_10"] == 5.0 and rows[0]["total_spending"] is None
    assert rows[0]["has_core"] == {"10": True, "12": False}
    assert set(fp.FUNCTIONS) == {f"{n:02d}" for n in range(1, 29)}


@pytest.mark.parametrize("seed", range(5))
def test_random_amounts_land_in_their_columns(seed):
    import random

    rng = random.Random(seed)
    values = {f: round(rng.uniform(0, 1e6), 2) for f in fp.FUNCTIONS if rng.random() < 0.6}
    lines = [dca_line(A, 2022, f"{f} - Função {f}", v) for f, v in values.items()]
    rows, _ = fp.siconfi_rows(lines, {})
    for f in fp.FUNCTIONS:
        assert rows[0][f"fn_{f}"] == values.get(f, 0.0)
