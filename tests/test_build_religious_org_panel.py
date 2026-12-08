"""The religious-organization panel (idea 0022) on a small synthetic world.

Towns A and B are in the exploration half (one list each), P too; C and E go to sealed.
C and P match their Receita codes through NAME_VARIANTS; E matches no Receita code. Every
establishment, date, population and census count is made up here.
"""

import csv
import gzip
import io
import json

import polars as pl
import pytest

from terrain import cnes
from terrain.builds import religious_org_panel as rp
from terrain.builds.religious_org_panel import BuildError, build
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
MUNICIPIOS = [
    ("0001", "ALTA FLORESTA D OESTE"),
    ("7107", "SAO PAULO"),
    ("8845", "SANTANA DO LIVRAMENTO"),
    ("5875", "PARATI"),
    ("9707", "EXTERIOR"),
]
DERIVED = "data/derived/religious_org_panel/"
SEALED = "sealed/outcomes/religious_org_panel/"
RAW = "data/raw/receita/cnpj_religious/2026-11/2026-12-03/"


def est(mun, uf, inicio, *, matriz="1", natureza="3220", cnae="9491000", sec="0",
        situacao="02", data_sit="20200101"):  # fmt: skip
    return {
        "cnpj_sha256": "a" * 64,
        "basico_sha256": "b" * 64,
        "matriz_filial": matriz,
        "situacao": situacao,
        "data_situacao": data_sit,
        "motivo_situacao": "00",
        "data_inicio": inicio,
        "cnae_principal": cnae,
        "cnae_9491_secundaria": sec,
        "uf": uf,
        "municipio_rf": mun,
        "natureza": natureza,
        "nome_fantasia": "",
    }


def rows():
    return [
        est("0001", "RO", "19900101"),  # before the first year: in the stock only
        est("0001", "RO", "20090315", matriz="2", natureza="3999"),
        est("0001", "RO", "20100101", situacao="08", data_sit="20120505"),
        est("7107", "SP", "20090601", natureza="2135", cnae="4711302", sec="1"),
        est("7107", "SP", "20240101"),
        est("8845", "RS", "20110101"),
        est("9707", "EX", "20150101"),  # abroad
    ]


def csv_gz(records):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(records[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(records)
    return gzip.compress(buf.getvalue().encode("utf-8"), mtime=0)


def census_json(towns=(A, B, C, P, E)):
    items = [{"D1C": "Município (Código)", "D4C": "Religião (Código)", "V": "Valor"}]
    for code in towns:
        for cat, v in [("95278", "1000"), ("95263", "600"), ("95277", "300"), ("2826", "50"),
                       ("2827", "-")]:  # fmt: skip
            items.append({"D1C": code, "D4C": cat, "V": v})
    return json.dumps(items).encode("utf-8")


def parquet(frame):
    buf = io.BytesIO()
    frame.write_parquet(buf)
    return buf.getvalue()


def put(store, prefix, name, data, dataset, tmp_path, sources=None):
    path = tmp_path / f"{dataset}_{name}"
    path.write_bytes(data)
    store.create(prefix + name, data)
    stage = "build" if prefix.startswith("data/derived") else "acquire"
    m = {
        "dataset": dataset,
        "stage": stage,
        "status": "created",
        "gcs_prefix": prefix,
        "created_at": "2026-12-03T00:00:00+00:00",
        "code_commit": "x",
        "sources": sources or [],
        "files": [{"path": prefix + name, "sha256": sha256_file(path), "bytes": len(data)}],
        "notes": "",
    }
    return m


def world(tmp_path, records=None, municipios=MUNICIPIOS, census=None):
    store = MemoryStore()
    store.create(EXPLORE_LIST, f"code_ibge\n{A}\n{P}\n".encode())
    store.create(EXPLORE_LIST_NON_AMAZON, f"code_ibge\n{B}\n".encode())
    cnpj_m = put(store, RAW, "religious_establishments.csv.gz", csv_gz(records or rows()),
                 "receita_cnpj_religious", tmp_path, [{"month": "2026-11"}])  # fmt: skip
    mun_text = "municipio_rf,nome\n" + "".join(f"{c},{n}\n" for c, n in municipios)
    store.create(RAW + "municipios.csv", mun_text.encode("utf-8"))
    (tmp_path / "mun.csv").write_text(mun_text, encoding="utf-8")
    cnpj_m["files"].append(
        {
            "path": RAW + "municipios.csv",
            "sha256": sha256_file(tmp_path / "mun.csv"),
            "bytes": len(mun_text.encode("utf-8")),
        }  # fmt: skip
    )
    munis = pl.DataFrame(TOWNS, schema=["cd_ibge", "uf", "name_ibge"], orient="row")
    muni_m = put(store, "data/derived/municipalities/m1/", "municipalities.parquet",
                 parquet(munis), "municipalities", tmp_path)  # fmt: skip
    pop = pl.DataFrame(
        [(y, int(c), 10_000) for c, _, _ in TOWNS for y in range(2005, 2026)],
        schema={"ano": pl.Int64, "id_municipio": pl.Int64, "populacao": pl.Int64},
        orient="row",
    )
    pop_m = put(store, "data/raw/ibge/population_annual/2026-11-13/",
                "ibge_population_annual.parquet", parquet(pop), "ibge_population_annual",
                tmp_path)  # fmt: skip
    census_m = put(store, "data/raw/ibge/census_religion_2022/2026-12-03/",
                   "census_religion_2022.json", census or census_json(),
                   "ibge_census_religion_2022", tmp_path)  # fmt: skip
    return store, (cnpj_m, muni_m, pop_m, census_m)


def run(tmp_path, store, manifests, **kw):
    m = build(store, *manifests, derived_root=DERIVED, sealed_root=SEALED,
              tmp_dir=tmp_path / "work", min_census_towns=1, code_commit="abc",
              created_at="2026-12-03T01:00:00+00:00", **kw)  # fmt: skip
    if m["status"] == "created":
        write_manifest(m, store, tmp_path / "out.json")
    return m


def read(store, path):
    return pl.read_parquet(io.BytesIO(store.read_bytes(path)))


def test_counts_stock_and_split(tmp_path):
    store, manifests = world(tmp_path)
    m = run(tmp_path, store, manifests)
    assert m["status"] == "created"
    ty = read(store, m["gcs_prefix"] + "town_year.parquet")
    assert set(ty["cd_ibge"]) == {A, B, P}
    assert ty["year"].min() == 1995 and ty["year"].max() == 2025
    assert ty.columns == list(rp.TOWN_YEAR_SCHEMA)
    a = {r["year"]: r for r in ty.filter(pl.col("cd_ibge") == A).iter_rows(named=True)}
    assert a[1995]["stock_all"] == 1 and a[1995]["opened_all"] == 0
    assert a[2009]["opened_all"] == 1 and a[2009]["opened_matriz"] == 0
    assert a[2009]["opened_natureza_3220"] == 0 and a[2009]["opened_cnae_9491"] == 1
    assert a[2010]["opened_all"] == 1 and a[2010]["stock_all"] == 3
    assert a[2012]["closed_all"] == 1 and a[2012]["stock_all"] == 2
    assert a[2025]["stock_all"] == 2 and a[2025]["population"] == 10_000
    b = {r["year"]: r for r in ty.filter(pl.col("cd_ibge") == B).iter_rows(named=True)}
    assert b[2009]["opened_cnae_9491"] == 1 and b[2009]["opened_natureza_3220"] == 0
    assert b[2024]["opened_all"] == 1 and b[2025]["stock_all"] == 2
    p = ty.filter(pl.col("cd_ibge") == P)
    assert p["covered"].all() and p["stock_all"].sum() == 0  # matched by variant, no rows
    sealed = [x for x in store.list(SEALED) if x.endswith("town_year.parquet")]
    st = read(store, sealed[0])
    assert set(st["cd_ibge"]) == {C, E}
    e = st.filter(pl.col("cd_ibge") == E)
    assert not e["covered"].any() and e["opened_all"].null_count() == e.height
    c = {r["year"]: r for r in st.filter(pl.col("cd_ibge") == C).iter_rows(named=True)}
    assert c[2011]["opened_all"] == 1
    assert "codes_by_variant=2" in m["notes"] and "abroad=1" in m["notes"]


def test_town_table(tmp_path):
    store, manifests = world(tmp_path)
    m = run(tmp_path, store, manifests)
    town = read(store, m["gcs_prefix"] + "town.parquet")
    assert town.columns == list(rp.TOWN_SCHEMA)
    a = town.filter(pl.col("cd_ibge") == A).row(0, named=True)
    assert a["stock_2022"] == 2 and a["population_2022"] == 10_000
    assert a["evangelical_share_2022"] == pytest.approx(0.3)
    assert a["catholic_share_2022"] == pytest.approx(0.6)
    assert a["umbanda_candomble_2022"] == 0


def test_rerun_is_unchanged(tmp_path):
    store, manifests = world(tmp_path)
    first = run(tmp_path, store, manifests)
    second = run(tmp_path, store, manifests)
    assert second["status"] == "unchanged" and second["gcs_prefix"] == first["gcs_prefix"]


def test_no_establishment_text_reaches_the_output(tmp_path):
    store, manifests = world(tmp_path)
    run(tmp_path, store, manifests)
    for path in store.list("data/derived/religious_org_panel/") + store.list(SEALED):
        data = store.read_bytes(path)
        assert b"a" * 64 not in data and b"b" * 64 not in data


def test_unmatched_codes_above_one_percent_stop(tmp_path):
    records = [*rows(), est("4242", "SP", "20100101")]
    store, manifests = world(tmp_path, records, [*MUNICIPIOS, ("4242", "CIDADE INVENTADA")])
    with pytest.raises(BuildError, match="match no municipality"):
        run(tmp_path, store, manifests)
    assert store.list(DERIVED) == [] and store.list(SEALED) == []


def test_bad_opening_dates_above_one_percent_stop(tmp_path):
    store, manifests = world(tmp_path, [*rows(), est("7107", "SP", "20101399")])
    with pytest.raises(BuildError, match="receita_opening_date"):
        run(tmp_path, store, manifests)
    assert store.list(DERIVED) == []


def test_bad_closing_dates_stop(tmp_path):
    records = [*rows(), est("7107", "SP", "20100101", situacao="08", data_sit="")]
    store, manifests = world(tmp_path, records)
    with pytest.raises(BuildError, match="receita_closing_date"):
        run(tmp_path, store, manifests)


def test_state_disagreement_above_one_percent_stops(tmp_path):
    records = [*rows(), *[est("7107", "SP", "20100101") for _ in range(5)],
               *[est("7107", "RJ", "20100101") for _ in range(2)]]  # fmt: skip
    store, manifests = world(tmp_path, records)
    with pytest.raises(BuildError, match="state other than"):
        run(tmp_path, store, manifests)


def towns_frame():
    return pl.DataFrame(TOWNS, schema=["cd_ibge", "uf", "name_ibge"], orient="row")


def test_crosswalk_rules():
    munis = pl.DataFrame(
        [*TOWNS, ("3100001", "MG", "Santa Luzia"), ("2900001", "BA", "Santa Luzia")],
        schema=["cd_ibge", "uf", "name_ibge"],
        orient="row",
    )
    municipios = [*MUNICIPIOS, ("1111", "SANTA LUZIA"), ("2222", "SANTA LUZIA")]
    walk, counts = rp.crosswalk(municipios, {"0001": "RO", "1111": "MG"}, munis)
    assert walk["0001"] == A and walk["7107"] == B  # B by name: unique in the country
    assert walk["8845"] == C and walk["5875"] == P  # variants
    assert walk["1111"] == "3100001" and "2222" not in walk  # no rows, name in two states
    assert counts["ambiguous_without_rows"] == 1 and "9707" not in walk


def test_two_codes_for_one_town_stop():
    with pytest.raises(BuildError, match="two Receita codes"):
        rp.crosswalk([("0001", "SAO PAULO"), ("0002", "SAO PAULO")], {}, towns_frame())


def test_read_census_reads_dash_as_zero_and_other_marks_as_null():
    data = json.loads(census_json((A,)))
    data[2]["V"] = "X"
    frame, nulls = rp.read_census(json.dumps(data).encode("utf-8"), min_towns=1)
    row = frame.row(0, named=True)
    assert row["umbanda_candomble_2022"] == 0 and row["catholic_2022"] is None and nulls == 1


def test_name_variants_are_one_to_one_and_in_their_state():
    codes = list(rp.NAME_VARIANTS.values())
    assert len(codes) == len(set(codes)) == 17
    for (uf, name), code in rp.NAME_VARIANTS.items():
        assert code[:2] == cnes.STATE_CODE[uf] and name == rp.norm(name)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("Sant'Ana do Livramento", "SANT ANA DO LIVRAMENTO"), ("ALTA FLORESTA D OESTE",
      "ALTA FLORESTA D OESTE"), ("Alta Floresta D'Oeste", "ALTA FLORESTA D OESTE"),
     ("Guajará-Mirim", "GUAJARA MIRIM")],
)  # fmt: skip
def test_norm(raw, expected):
    assert rp.norm(raw) == expected


def test_opened_all_counts_every_opening_in_a_town_year():
    """A town that opens 3 establishments in a year has opened_all == 3 (the old pl.lit(True)
    gave 1: a literal is one value per group). The other opened_* columns are as before."""
    est = pl.DataFrame(
        {
            "cd_ibge": [A, A, A, A, B],
            "open_year": [2010, 2010, 2010, 2011, 2010],
            "close_year": [None, None, 2012, None, None],
            "matriz_filial": ["1", "2", "1", "1", "2"],
            "natureza": [rp.RELIGIOUS_NATUREZA, "3999", rp.RELIGIOUS_NATUREZA, "3999", "3999"],
            "cnae_principal": [rp.RELIGIOUS_CNAE, "0000000", "0000000", "0000000", "0000000"],
            "cnae_9491_secundaria": ["0", "1", "0", "0", "0"],
        },
        schema_overrides={"open_year": pl.Int32, "close_year": pl.Int32},
    )
    munis = pl.DataFrame({"cd_ibge": [A, B], "uf": ["RO", "SP"]})
    years = [2010, 2011, 2012]
    population = pl.DataFrame(
        {"cd_ibge": [A] * 3 + [B] * 3, "year": years * 2, "population": [100] * 6},
        schema={"cd_ibge": pl.Utf8, "year": pl.Int64, "population": pl.Int64},
    )
    new = rp.town_year(est, munis, {A, B}, population, years)
    old_kinds = {
        "matriz": pl.col("matriz_filial") == "1",
        "natureza_3220": pl.col("natureza") == rp.RELIGIOUS_NATUREZA,
        "cnae_9491": (pl.col("cnae_principal") == rp.RELIGIOUS_CNAE)
        | (pl.col("cnae_9491_secundaria") == "1"),
    }
    old = (
        est.filter(pl.col("open_year").is_in(years))
        .group_by("cd_ibge", pl.col("open_year").cast(pl.Int64).alias("year"))
        .agg(
            pl.lit(True).sum().cast(pl.Int64).alias("old_all"),
            *[e.sum().cast(pl.Int64).alias(f"opened_{k}") for k, e in old_kinds.items()],
        )
    )
    a = {r["year"]: r for r in new.filter(pl.col("cd_ibge") == A).iter_rows(named=True)}
    assert a[2010]["opened_all"] == 3 and a[2011]["opened_all"] == 1
    assert a[2012]["opened_all"] == 0 and a[2012]["closed_all"] == 1
    assert old.filter((pl.col("cd_ibge") == A) & (pl.col("year") == 2010))["old_all"][0] == 1
    joined = new.join(old, on=["cd_ibge", "year"], how="inner", suffix="_old")
    assert joined.height == 3
    for k in old_kinds:
        assert joined[f"opened_{k}"].to_list() == joined[f"opened_{k}_old"].to_list()
    assert a[2010]["opened_matriz"] == 2 and a[2010]["opened_natureza_3220"] == 2
    assert a[2010]["opened_cnae_9491"] == 2
