"""The culture-spending panel (idea 0025) on a small synthetic world.

Towns A, B and P are in the exploration half; C and E go to sealed. P (Paraty) and C
(Sant'Ana do Livramento) carry older FINBRA names matched through NAME_VARIANTS; E never
declares. Every amount is made up here. The FINBRA Access reader is replaced by a fake that
returns the tables a test asks for, since a test cannot hold an Access file.
"""

import gzip
import io
import json
import zipfile

import polars as pl
import pytest

from terrain.builds import culture_spending_panel as cp
from terrain.builds.culture_spending_panel import BuildError, build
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
# FINBRA keys: (state code, 4-digit number) and the name FINBRA gives.
FINBRA_TOWNS = {
    A: (11, 1, "Alta Floresta D'Oeste"),
    B: (35, 5030, "São Paulo"),
    C: (43, 1710, "Santana do Livramento"),
    P: (33, 380, "Parati"),
}
DERIVED = "data/derived/culture_spending_panel/"
SEALED = "sealed/outcomes/culture_spending_panel/"
STAMP = (2026, 1, 1, 0, 0, 0)


def finbra_table(year, overrides=None):
    """DSubFuncao and Cod IBGE Mun of one year, with `overrides` {cd: {column: cell}}."""
    table = {"UF": [], "Cod Mun": [], **{c: [] for c in cp.FINBRA_COLUMNS.values()}}
    names = {"CD_UF": [], "CD_MUN": [], "MUNICIPIO": []}
    for cd, (uf, mun, name) in FINBRA_TOWNS.items():
        cells = {"Despesas por Função": "1,000,000.00", "Cultura": "12,500.50",
                 "Difusão Cultural": "2,000.00"}  # fmt: skip
        cells.update((overrides or {}).get(cd, {}))
        if cells.get("skip"):
            continue
        table["UF"].append(cells.get("UF", uf))
        table["Cod Mun"].append(cells.get("Cod Mun", mun))
        for col in cp.FINBRA_COLUMNS.values():
            table[col].append(cells[col])
        names["CD_UF"].append(uf)
        names["CD_MUN"].append(mun)
        names["MUNICIPIO"].append(cells.get("name", name))
    return table, names


def dca_line(code, year, conta, valor, coluna="Despesas Empenhadas"):
    rotulo = None if year == 2013 else "Total Geral da Despesa por Função"
    return {"exercicio": year, "cod_ibge": int(code), "coluna": coluna, "conta": conta,
            "rotulo": rotulo, "valor": valor}  # fmt: skip


def dca_year(year, extra=()):
    total = "Despesas (Exceto Intra-Orçamentárias)" if year == 2013 else (
        "Despesas Exceto Intraorçamentárias")  # fmt: skip
    lines = []
    for code in (A, C, P):
        lines += [
            dca_line(code, year, total, 2_000_000.0),
            dca_line(code, year, total, 1_800_000.0, coluna="Despesas Liquidadas"),
            dca_line(code, year, "13 - Cultura", 40_000.0),
            dca_line(code, year, "13.392 - Difusão Cultural", 30_000.0),
            dca_line(code, year, "13.391 - Patrimônio Histórico", 10_000.0),
            dca_line(code, year, "Despesas Intraorçamentárias", 5_000.0),
        ]
    lines.append(dca_line(B, year, total, 9_000_000.0))  # B: no culture line
    lines += list(extra)
    return lines


def jsonl_gz(lines):
    text = "".join(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n" for x in lines)
    return gzip.compress(text.encode("utf-8"), mtime=0)


def zip_bytes(year):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(zipfile.ZipInfo(f"Finbra{year}.mdb", date_time=STAMP), f"fake {year}")
    return buf.getvalue()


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


@pytest.fixture
def fake_mdb(monkeypatch):
    """Map each year's fake .mdb to the FINBRA tables of `tables[year]` (default tables)."""
    tables: dict[int, tuple] = {}

    def read(path):
        year = int(path.read_text(encoding="utf-8").split()[1])
        return tables.get(year) or finbra_table(year)

    monkeypatch.setattr(cp, "read_mdb", read)
    return tables


def world(tmp_path, dca=None, entes=None, drop_year=None):
    store = MemoryStore()
    store.create(EXPLORE_LIST, f"code_ibge\n{A}\n{P}\n".encode())
    store.create(EXPLORE_LIST_NON_AMAZON, f"code_ibge\n{B}\n".encode())
    finbra_m = manifest(
        store, "data/raw/tesouro/finbra/2026-12-04/",
        {f"finbra_{y}.zip": zip_bytes(y) for y in cp.FINBRA_YEARS}, "tesouro_finbra", tmp_path,
    )  # fmt: skip
    entes = entes or [{"cod_ibge": int(cd), "ente": name} for cd, _, name in TOWNS[:4]]
    sic = []
    for group in cp.SICONFI_TARGETS:
        first, last = (int(x) for x in group.split("_"))
        files = {"entes.json": json.dumps(entes).encode("utf-8")}
        for y in range(first, last + 1):
            if y != drop_year:
                files[f"dca_{y}.jsonl.gz"] = jsonl_gz((dca or {}).get(y) or dca_year(y))
        sic.append(manifest(store, f"data/raw/tesouro/siconfi_dca/{group}/2026-12-04/", files,
                            f"tesouro_siconfi_dca_{group}", tmp_path))  # fmt: skip
    munis = pl.DataFrame(TOWNS, schema=["cd_ibge", "uf", "name_ibge"], orient="row")
    files = {"municipalities.parquet": parquet(munis)}
    muni_m = manifest(store, "data/derived/municipalities/m1/", files, "municipalities", tmp_path)
    pop = pl.DataFrame(
        [(y, int(c), 10_000 + y) for c, _, _ in TOWNS for y in range(2005, 2025)],
        schema={"ano": pl.Int64, "id_municipio": pl.Int64, "populacao": pl.Int64},
        orient="row",
    )
    pop_m = manifest(store, "data/raw/ibge/population_annual/2026-11-13/",
                     {"ibge_population_annual.parquet": parquet(pop)}, "ibge_population_annual",
                     tmp_path)  # fmt: skip
    return store, (finbra_m, sic, muni_m, pop_m)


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


def test_amounts_sources_and_split(tmp_path, fake_mdb):
    store, manifests = world(tmp_path)
    m = run(tmp_path, store, manifests)
    assert m["status"] == "created"
    ty = read(store, m["gcs_prefix"] + "town_year.parquet")
    assert ty.columns == list(cp.TOWN_YEAR_SCHEMA)
    assert set(ty["cd_ibge"]) == {A, B, P}
    assert sorted(set(ty["year"])) == list(range(2005, 2025))
    a = by_year(ty, A)
    assert a[2005]["source"] == "finbra" and a[2005]["reported"]
    assert a[2005]["total_spending"] == 1_000_000.0
    assert a[2005]["culture"] == pytest.approx(12_500.5)
    assert a[2005]["difusao_cultural"] == 2_000.0 and a[2005]["culture_raw"] is None
    assert a[2013]["source"] == "siconfi"
    # the committed total, not the liquidated one; the intra-budget line is not culture
    assert a[2013]["total_spending"] == 2_000_000.0 and a[2024]["total_spending"] == 2_000_000.0
    assert a[2013]["culture"] == 40_000.0 and a[2013]["difusao_cultural"] == 30_000.0
    assert a[2020]["population"] == 12_020
    b = by_year(ty, B)
    assert b[2013]["reported"] and b[2013]["culture"] == 0.0 and b[2013]["difusao_cultural"] == 0.0
    assert b[2013]["total_spending"] == 9_000_000.0
    sealed = [x for x in store.list(SEALED) if x.endswith("town_year.parquet")]
    st = read(store, sealed[0])
    assert set(st["cd_ibge"]) == {C, E}
    e = st.filter(pl.col("cd_ibge") == E)
    assert not e["reported"].any() and e["culture"].null_count() == e.height
    assert "2005 finbra: declaring=4, matched=4, ok=4" in m["notes"]


def test_rerun_is_unchanged(tmp_path, fake_mdb):
    store, manifests = world(tmp_path)
    first = run(tmp_path, store, manifests)
    second = run(tmp_path, store, manifests)
    assert second["status"] == "unchanged" and second["gcs_prefix"] == first["gcs_prefix"]


def test_a_code_that_matches_no_town_stops(tmp_path, fake_mdb):
    fake_mdb[2007] = finbra_table(2007, {A: {"Cod Mun": 9999}})
    store, manifests = world(tmp_path)
    with pytest.raises(BuildError, match="finbra 2007: 1 of 4 rows match no municipality"):
        run(tmp_path, store, manifests)
    assert store.list(DERIVED) == [] and store.list(SEALED) == []


def test_another_name_stops(tmp_path, fake_mdb):
    fake_mdb[2010] = finbra_table(2010, {B: {"name": "Santo André"}})
    store, manifests = world(tmp_path)
    with pytest.raises(BuildError, match="finbra 2010: 1 of 4 matched rows give another name"):
        run(tmp_path, store, manifests)


def test_a_bad_money_cell_stops(tmp_path, fake_mdb):
    fake_mdb[2008] = finbra_table(2008, {A: {"Cultura": "n/d"}})
    store, manifests = world(tmp_path)
    with pytest.raises(BuildError, match="finbra 2008: 1 of 4 rows have a money cell"):
        run(tmp_path, store, manifests)


def test_a_town_that_did_not_declare_is_null(tmp_path, fake_mdb):
    fake_mdb[2009] = finbra_table(2009, {A: {"skip": True}})
    store, manifests = world(tmp_path)
    m = run(tmp_path, store, manifests)
    a = by_year(read(store, m["gcs_prefix"] + "town_year.parquet"), A)
    assert not a[2009]["reported"] and a[2009]["culture"] is None
    assert a[2009]["total_spending"] is None and a[2010]["reported"]


def test_a_siconfi_line_given_twice_stops(tmp_path, fake_mdb):
    extra = [dca_line(A, 2016, "13 - Cultura", 1.0)]
    store, manifests = world(tmp_path, dca={2016: dca_year(2016, extra)})
    with pytest.raises(BuildError, match="siconfi 2016: 1 of 4 towns give a line twice"):
        run(tmp_path, store, manifests)


def test_a_siconfi_name_that_differs_stops(tmp_path, fake_mdb):
    entes = [{"cod_ibge": int(cd), "ente": name} for cd, _, name in TOWNS[:4]]
    entes[0]["ente"] = "Outra Cidade"
    store, manifests = world(tmp_path, entes=entes)
    with pytest.raises(BuildError, match="siconfi 2013: 1 of 4 matched rows give another"):
        run(tmp_path, store, manifests)


def test_a_missing_siconfi_year_stops(tmp_path, fake_mdb):
    store, manifests = world(tmp_path, drop_year=2019)
    with pytest.raises(BuildError, match="expected 2013-2024"):
        run(tmp_path, store, manifests)


def test_siconfi_rows_read_the_committed_lines_only():
    lines = dca_year(2013) + [dca_line(P, 2013, "13 - Cultura", 7.0, coluna="Despesas Pagas")]
    rows, dup = cp.siconfi_rows(lines, {int(A): "x"}, 2013)
    assert dup == 0 and len(rows) == 4
    p = next(r for r in rows if r["code7"] == P)
    assert p["culture"] == 40_000.0 and p["total_spending"] == 2_000_000.0
    assert next(r for r in rows if r["code7"] == A)["source_name"] == "x"


def test_a_missing_total_is_null_and_missing_culture_is_zero():
    rows, _ = cp.siconfi_rows([dca_line(A, 2020, "13 - Cultura", 5.0)], {}, 2020)
    assert rows[0]["total_spending"] is None and rows[0]["culture"] == 5.0
    assert rows[0]["difusao_cultural"] == 0.0


@pytest.mark.parametrize(
    ("cell", "want"),
    [
        ("34,802,916.32", (34_802_916.32, None)),
        ("0.00", (0.0, None)),
        ("-1,000.5", (-1000.5, None)),
        ("1234", (1234.0, None)),
        (12.5, (12.5, None)),
        (7, (7.0, None)),
        (None, (None, None)),
        ("n/d", (None, "n/d")),
        ("1.234,50", (None, "1.234,50")),
        (True, (None, "True")),
    ],
)
def test_money(cell, want):
    assert cp.money(cell) == want


def test_name_variants_are_codes_and_normalised_names():
    for cd, name in cp.NAME_VARIANTS:
        assert len(cd) == 7 and cd.isdigit()
        assert name == cp.norm(name)
    assert len(cp.NAME_VARIANTS) == 63


def test_total_label_matches_both_spellings_and_not_the_intra_line():
    assert cp.letters("Despesas (Exceto Intra-Orçamentárias)") == cp.TOTAL_LABEL
    assert cp.letters("Despesas Exceto Intraorçamentárias") == cp.TOTAL_LABEL
    assert cp.letters("Despesas Intraorçamentárias") != cp.TOTAL_LABEL
