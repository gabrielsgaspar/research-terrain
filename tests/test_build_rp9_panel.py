"""The RP9 panel (idea 0033) on a small synthetic world with the real CGU file shape.

The three CGU members carry the full headers of the CGU zip of 2026-12-02 (Latin-1, `;`,
quoted, CRLF), and the formats seen there: `Ano/Mês` as YYYYMM, Brazilian decimals,
`Localidade do gasto` as `NAME - UF`, `Nacional` or `STATE (UF)`, dates DD/MM/YYYY, codes
`Sem informação`. Towns A and B are in the exploration half (one list each); C goes to sealed.
Every code, value and population is made up here; no favorecido or convenente is real.
"""

import csv
import io
import zipfile

import polars as pl
import pytest

from terrain.builds import rp9_panel as rp
from terrain.builds.rp9_panel import BuildError, build
from terrain.explore import EXPLORE_LIST, EXPLORE_LIST_NON_AMAZON
from terrain.manifest import sha256_file, write_manifest
from terrain.storage import MemoryStore

A, B, C, DF = "2900108", "3550308", "4317103", "5300108"
TOWNS = [(A, "BA", "Abaíra"), (B, "SP", "São Paulo"), (C, "RS", "Sant'Ana do Livramento"),
         (DF, "DF", "Brasília")]  # fmt: skip
DERIVED = "data/derived/rp9_panel/"
SEALED = "sealed/outcomes/rp9_panel/"

AMENDMENT_HEADER = [
    "Código da Emenda", "Ano da Emenda", "Tipo de Emenda", "Código do Autor da Emenda",
    "Nome do Autor da Emenda", "Número da emenda", "Possui Apoiador/Solicitante? ",
    "Localidade de aplicação do recurso", "Código Município IBGE", "Município",
    "Código UF IBGE", "UF", "Região", "Código Função", "Nome Função", "Código Subfunção",
    "Nome Subfunção", "Código Programa", "Nome Programa", "Código Ação", "Nome Ação",
    "Código Plano Orçamentário", "Nome Plano Orçamentário", "Valor Empenhado",
    "Valor Liquidado", "Valor Pago", "Valor Restos A Pagar Inscritos",
    "Valor Restos A Pagar Cancelados", "Valor Restos A Pagar Pagos",
]  # fmt: skip
PAYMENT_HEADER = [
    "Código da Emenda", "Código do Autor da Emenda", "Nome do Autor da Emenda",
    "Número da emenda", "Tipo de Emenda", "Ano/Mês", "Código do Favorecido", "Favorecido",
    "Natureza Jurídica", "Tipo Favorecido", "UF Favorecido", "Município Favorecido",
    "Valor Recebido",
]  # fmt: skip
AGREEMENT_HEADER = [
    "Código da Emenda", "Código Função", "Nome Função", "Código Subfunção", "Nome Subfunção",
    "Localidade do gasto", "Tipo de Emenda", "Data Publicação Convênio", "Convenente",
    "Objeto Convênio", "Número Convênio", "Valor Convênio",
]  # fmt: skip

RELATOR = "Emenda de Relator"
INDIVIDUAL = "Emenda Individual - Transferências com Finalidade Definida"
MUNI = "Município"
FUND = "Fundo Público da Administração Direta Municipal"
FIRM = "Sociedade Empresária Limitada"
BANK = "Sociedade de Economia Mista"
FAV_CODE, FAV_NAME, CONVENENTE = "FAVCODE-SECRET", "FAVNAME-SECRET", "CONVENENTE-SECRET"


def amendment(code, year, kind=RELATOR, author="8100"):
    row = [""] * len(AMENDMENT_HEADER)
    row[:5] = [code, year, kind, author, "RELATOR GERAL"]
    row[7] = "Nacional"
    return row


def amendments():
    return [
        amendment("202081000001", "2020"),
        amendment("202181000002", "2021"),
        amendment("202281000003", "2022"),
        amendment("201981000004", "2019"),  # a rapporteur amendment of 2019: not RP9
        amendment("202012340001", "2020", INDIVIDUAL, "1234"),
        amendment("Sem informação", "2020"),  # CGU writes this where it has no code
    ]


def payment(code, ym, natureza, uf, muni, value, kind=RELATOR):
    return [code, "8100", "RELATOR GERAL", "1", kind, ym, FAV_CODE, FAV_NAME, natureza,
            "Pessoa Jurídica", uf, muni, value]  # fmt: skip


def payments():
    return [
        payment("202081000001", "202003", MUNI, "BA", "ABAÍRA", "1.000,00"),  # A, gov, Jan-Sep
        payment("202081000001", "202011", FUND, "BA", "ABAÍRA", "500,50"),  # A, gov, Nov
        payment("202081000001", "202005", FIRM, "BA", "ABAÍRA", "200,00"),  # A, firm
        payment("202181000002", "202107", MUNI, "SP", "SÃO PAULO", "3.000,00"),  # B
        payment("202181000002", "202108", MUNI, "SP", "SÃO PAULO", "-3.500,00"),  # refund
        payment("202281000003", "202402", MUNI, "RS", "SANT'ANA DO LIVRAMENTO", "700,00"),  # C
        payment("202281000003", "202409", BANK, "DF", "BRASÍLIA", "9.000,00"),  # bank, DF
        payment("202281000003", "202501", MUNI, "BA", "ABAÍRA", "50,00"),  # after 2024
        payment("202281000003", "202202", "", "", "", "10,00"),  # no municipality
        payment("201981000004", "202003", MUNI, "BA", "ABAÍRA", "77,00"),  # 2019: not RP9
        payment("202012340001", "202003", MUNI, "BA", "ABAÍRA", "88,00", INDIVIDUAL),
        payment("Sem informação", "202003", MUNI, "BA", "ABAÍRA", "99,00"),
    ]


def agreement(code, place, date, number, value):
    return [code, "20", "Agricultura", "608", "Extensão", place, RELATOR, date, CONVENENTE,
            "Obra", number, value]  # fmt: skip


def agreements():
    return [
        agreement("202081000001", "ABAÍRA - BA", "06/01/2021", "900001", "477.500,00"),
        agreement("202181000002", "ABAÍRA - BA", "06/01/2021", "900001", "477.500,00"),  # again
        agreement("202181000002", "SÃO PAULO - SP", "15/10/2022", "900002", "1.000,00"),
        agreement("202181000002", "Nacional", "15/03/2021", "900003", "5.000,00"),
        agreement("202181000002", "BAHIA (UF)", "15/03/2021", "900004", "6.000,00"),
        agreement("202081000001", "ABAÍRA - BA", "18/01/2013", "800001", "9.999,00"),  # old
        agreement("201981000004", "ABAÍRA - BA", "18/01/2021", "900005", "1,00"),  # not RP9
    ]


def csv_bytes(header, data, encoding="latin-1"):
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, delimiter=";", quoting=csv.QUOTE_ALL, lineterminator="\r\n")
    writer.writerow(header)
    writer.writerows(data)
    return buf.getvalue().encode(encoding)


def cgu_zip(amend=None, pay=None, agree=None):
    members = {
        "EmendasParlamentares.csv": csv_bytes(AMENDMENT_HEADER, amend or amendments()),
        "EmendasParlamentares_PorFavorecido.csv": csv_bytes(PAYMENT_HEADER, pay or payments()),
        "EmendasParlamentares_Convenios.csv": csv_bytes(AGREEMENT_HEADER, agree or agreements()),
        "EmendasParlamentares_Parcerias.csv": b"x\r\n",
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in members.items():
            zf.writestr(zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0)), data)
    return buf.getvalue()


def parquet(frame):
    buf = io.BytesIO()
    frame.write_parquet(buf)
    return buf.getvalue()


def put(store, prefix, name, data, dataset, tmp_path):
    path = tmp_path / f"{dataset}_{name}"
    path.write_bytes(data)
    store.create(prefix + name, data)
    return {
        "dataset": dataset,
        "stage": "build" if prefix.startswith("data/derived") else "acquire",
        "status": "created",
        "gcs_prefix": prefix,
        "created_at": "2026-12-05T00:00:00+00:00",
        "code_commit": "x",
        "sources": [],
        "files": [{"path": prefix + name, "sha256": sha256_file(path), "bytes": len(data)}],
        "notes": "",
    }


def world(tmp_path, zip_bytes=None, population=None):
    store = MemoryStore()
    store.create(EXPLORE_LIST, f"code_ibge\n{A}\n".encode())
    store.create(EXPLORE_LIST_NON_AMAZON, f"code_ibge\n{B}\n".encode())
    cgu = put(store, "data/raw/cgu/amendments/2026-11-16/", "EmendasParlamentares.zip",
              zip_bytes or cgu_zip(), "cgu_amendments", tmp_path)  # fmt: skip
    munis = pl.DataFrame(TOWNS, schema=["cd_ibge", "uf", "name_ibge"], orient="row")
    muni = put(store, "data/derived/municipalities/m1/", "municipalities.parquet",
               parquet(munis), "municipalities", tmp_path)  # fmt: skip
    pop = population
    if pop is None:
        pop = pl.DataFrame(
            [(y, int(c), 1000) for c, _, _ in TOWNS for y in range(2019, 2026)],
            schema={"ano": pl.Int64, "id_municipio": pl.Int64, "populacao": pl.Int64},
            orient="row",
        )
    popm = put(store, "data/raw/ibge/population_annual/2026-11-13/",
               "ibge_population_annual.parquet", parquet(pop), "ibge_population_annual",
               tmp_path)  # fmt: skip
    return store, (cgu, muni, popm)


def run(tmp_path, store, manifests, **kw):
    m = build(store, *manifests, derived_root=DERIVED, sealed_root=SEALED,
              tmp_dir=tmp_path / "work", code_commit="abc",
              created_at="2026-12-05T01:00:00+00:00", **kw)  # fmt: skip
    if m["status"] == "created":
        write_manifest(m, store, tmp_path / "out.json")
    return m


def read(store, path):
    return pl.read_parquet(io.BytesIO(store.read_bytes(path)))


def by_year(frame, town):
    return {r["year"]: r for r in frame.filter(pl.col("cd_ibge") == town).iter_rows(named=True)}


def sealed_table(store):
    paths = [p for p in store.list(SEALED) if p.endswith(rp.OUTPUT)]
    assert len(paths) == 1
    return read(store, paths[0])


def test_sums_split_and_schema(tmp_path):
    store, manifests = world(tmp_path)
    m = run(tmp_path, store, manifests)
    assert m["status"] == "created"
    ty = read(store, m["gcs_prefix"] + rp.OUTPUT)
    assert ty.columns == list(rp.SCHEMA)
    assert set(ty["cd_ibge"]) == {A, B}
    assert ty.height == 2 * len(rp.YEARS)
    a = by_year(ty, A)
    # 2020: town government 1000 (March) + 500.50 (November); a firm 200 (May).
    assert a[2020]["rp9_gov_paid"] == pytest.approx(1500.5)
    assert a[2020]["rp9_gov_paid_jan_sep"] == pytest.approx(1000.0)
    assert a[2020]["rp9_all_paid"] == pytest.approx(1700.5)
    assert a[2020]["rp9_all_paid_jan_sep"] == pytest.approx(1200.0)
    assert a[2020]["n_pay_gov"] == 2 and a[2020]["n_pay_all"] == 3
    assert a[2020]["rp9_gov_paid_pc"] == pytest.approx(1.5005)
    # The 2019 rapporteur, the individual and the uncoded payments are not RP9; 2025 is out.
    assert sum(r["rp9_all_paid"] for r in a.values()) == pytest.approx(1700.5)
    # One agreement listed under two RP9 codes counts once, in its publication year.
    assert a[2021]["rp9_agreed"] == pytest.approx(477500.0)
    assert a[2021]["n_agreements"] == 1 and a[2021]["rp9_agreed_jan_sep"] == pytest.approx(477500.0)
    assert a[2021]["rp9_agreed_pc"] == pytest.approx(477.5)
    assert a[2023]["rp9_all_paid"] == 0.0 and a[2023]["n_pay_all"] == 0
    b = by_year(ty, B)
    assert b[2021]["rp9_gov_paid"] == 0.0  # 3000 - 3500 floored at 0
    assert b[2021]["n_pay_gov"] == 2
    assert b[2022]["rp9_agreed"] == pytest.approx(1000.0)
    assert b[2022]["rp9_agreed_jan_sep"] == 0.0  # October
    sealed = sealed_table(store)
    assert set(sealed["cd_ibge"]) == {C, DF}
    c = by_year(sealed, C)
    assert c[2024]["rp9_gov_paid"] == pytest.approx(700.0)
    df = by_year(sealed, DF)
    assert df[2024]["rp9_gov_paid"] == 0.0 and df[2024]["rp9_all_paid"] == pytest.approx(9000.0)
    assert df[2024]["rp9_all_paid_jan_sep"] == pytest.approx(9000.0)


def test_notes_count_codes_coverage_and_floors(tmp_path):
    store, manifests = world(tmp_path)
    notes = run(tmp_path, store, manifests)["notes"]
    assert "rp9_codes=2020:1,2021:1,2022:1, codes_author_8100=3, other_rapporteur_codes=1" in notes
    assert "rp9_payment_rows=9, type_mismatch=0" in notes
    assert "rp9_payments_outside_years=2025:1/50.00" in notes
    assert "rp9_agreement_rows=6, agreements=5, listed_twice=1" in notes
    assert "rp9_agreements_outside_years=2013:1/9999.00" in notes
    assert "paid_2022: rows=1, value_brl=10.00, matched_brl=0.00, matched_share=0.0000" in notes
    assert "df_brl=9000.00" in notes
    assert "agreed_dropped_no_municipality=2021:2" in notes
    assert "rp9_gov_paid:1" in notes  # B's 2021 refund
    assert "exploration_half: rows=10, towns=2" in notes


def test_rerun_is_unchanged(tmp_path):
    store, manifests = world(tmp_path)
    first = run(tmp_path, store, manifests)
    second = run(tmp_path, store, manifests)
    assert second["status"] == "unchanged" and second["gcs_prefix"] == first["gcs_prefix"]


def test_no_favorecido_or_convenente_reaches_the_output(tmp_path):
    store, manifests = world(tmp_path)
    m = run(tmp_path, store, manifests)
    for path in store.list(DERIVED) + store.list(SEALED):
        data = store.read_bytes(path)
        for secret in (FAV_CODE, FAV_NAME, CONVENENTE):
            assert secret.encode() not in data
    for secret in (FAV_CODE, FAV_NAME, CONVENENTE):
        assert secret not in m["notes"]


def test_utf8_members_are_read_too(tmp_path):
    members = {
        "EmendasParlamentares.csv": csv_bytes(AMENDMENT_HEADER, amendments(), "utf-8"),
        "EmendasParlamentares_PorFavorecido.csv": csv_bytes(PAYMENT_HEADER, payments(), "utf-8"),
        "EmendasParlamentares_Convenios.csv": csv_bytes(AGREEMENT_HEADER, agreements(), "utf-8"),
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in members.items():
            zf.writestr(zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0)), data)
    store, manifests = world(tmp_path, buf.getvalue())
    ty = read(store, run(tmp_path, store, manifests)["gcs_prefix"] + rp.OUTPUT)
    assert by_year(ty, A)[2020]["rp9_gov_paid"] == pytest.approx(1500.5)


def test_a_budget_year_without_rp9_code_stops(tmp_path):
    amend = [r for r in amendments() if r[1] != "2022"]
    pay = [r for r in payments() if r[0] != "202281000003"] + [
        payment("202181000002", "202409", MUNI, "BA", "ABAÍRA", "1,00")
    ]
    store, manifests = world(tmp_path, cgu_zip(amend=amend, pay=pay))
    with pytest.raises(BuildError, match="no RP9 amendment code for budget years \\[2022\\]"):
        run(tmp_path, store, manifests)


def test_payments_of_another_type_stop(tmp_path):
    pay = payments() + [payment("202081000001", "202003", MUNI, "BA", "ABAÍRA", "1,00", INDIVIDUAL)]
    store, manifests = world(tmp_path, cgu_zip(pay=pay))
    with pytest.raises(BuildError, match="RP9 payment rows have another type"):
        run(tmp_path, store, manifests)


def test_payments_ending_before_september_2024_stop(tmp_path):
    pay = [r for r in payments() if not r[5].startswith(("2024", "2025"))]
    store, manifests = world(tmp_path, cgu_zip(pay=pay))
    with pytest.raises(BuildError, match="end before 202409"):
        run(tmp_path, store, manifests)


def test_a_bad_month_stops(tmp_path):
    pay = payments() + [payment("202081000001", "2020-13", MUNI, "BA", "ABAÍRA", "1,00")]
    store, manifests = world(tmp_path, cgu_zip(pay=pay))
    with pytest.raises(BuildError, match="Ano/Mês in no accepted format"):
        run(tmp_path, store, manifests)


def test_a_bad_value_stops(tmp_path):
    pay = payments() + [payment("202081000001", "202003", MUNI, "BA", "ABAÍRA", "mil")]
    store, manifests = world(tmp_path, cgu_zip(pay=pay))
    with pytest.raises(BuildError, match="value that is not a number"):
        run(tmp_path, store, manifests)


def test_a_bad_publication_date_stops(tmp_path):
    agree = agreements() + [agreement("202081000001", "ABAÍRA - BA", "2021-01-06", "9", "1,00")]
    store, manifests = world(tmp_path, cgu_zip(agree=agree))
    with pytest.raises(BuildError, match="publication date in another format"):
        run(tmp_path, store, manifests)


def test_unmatched_towns_above_two_percent_stop(tmp_path):
    pay = payments() + [payment("202081000001", "202003", MUNI, "BA", "NOWHERE", "1,00")]
    store, manifests = world(tmp_path, cgu_zip(pay=pay))
    with pytest.raises(BuildError, match="match no municipality"):
        run(tmp_path, store, manifests)


def test_missing_population_stops(tmp_path):
    pop = pl.DataFrame(
        [(y, int(c), 1000) for c, _, _ in TOWNS if c != C for y in range(2019, 2026)],
        schema={"ano": pl.Int64, "id_municipio": pl.Int64, "populacao": pl.Int64},
        orient="row",
    )
    store, manifests = world(tmp_path, population=pop)
    with pytest.raises(BuildError, match="lack a population"):
        run(tmp_path, store, manifests)


def test_check_table_guards():
    table = pl.DataFrame(
        {
            "cd_ibge": [A] * len(rp.YEARS),
            "uf": ["BA"] * len(rp.YEARS),
            "year": list(rp.YEARS),
            "population": [1] * len(rp.YEARS),
        }  # fmt: skip
    ).with_columns(
        *[pl.lit(1.0).alias(c) for c in rp.SUMS],
        *[pl.lit(1.0).alias(c) for c in rp.PER_HEAD],
    )
    rp.check_table(table, 1)
    with pytest.raises(BuildError, match="rows, not"):
        rp.check_table(table, 2)
    bad = table.with_columns(pl.lit(2.0).alias("rp9_agreed_jan_sep"))
    with pytest.raises(BuildError, match="rp9_agreed_jan_sep exceeds rp9_agreed"):
        rp.check_table(bad, 1)
    with pytest.raises(BuildError, match="appears twice"):
        rp.check_table(pl.concat([table, table]), 2)


@pytest.mark.parametrize(
    ("natureza", "gov"),
    [
        ("Município", True),
        ("Fundo Público da Administração Direta Municipal", True),
        ("Autarquia Municipal", True),
        ("Órgão Público do Poder Executivo Municipal", True),
        ("Estado ou Distrito Federal", False),
        ("Fundo Público da Administração Direta Estadual ou do Distrito Federal", False),
        ("Sociedade de Economia Mista", False),
        ("Consórcio Público de Direito Público (Associação Pública)", False),
        ("Sem informação", False),
    ],
)
def test_town_government_recipients(natureza, gov):
    codes = pl.DataFrame({"amendment": ["202081000001"], "budget_year": [2020]})
    raw = pl.DataFrame(
        {
            "amendment": ["202081000001"],
            "type": [RELATOR],
            "ym": ["202409"],
            "natureza": [natureza],
            "uf": ["BA"],
            "muni": ["ABAÍRA"],
            "value": ["1,00"],
        }  # fmt: skip
    )
    rows, _ = rp.rp9_payments(raw, codes)
    assert rows["gov"].to_list() == [gov]
