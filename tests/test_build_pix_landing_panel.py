"""The pix_landing_panel build (idea 0049, campaign 0047, step s3) on a small synthetic world.

The CGU member has the full real header (Latin-1, `;`, quoted, CRLF) with made-up values,
including the recipient and author columns the build must never read. Towns, codes, values and
populations are all made up here. T1 and T2 (Ceará) and T3 (Minas Gerais) are exploration
towns (T1 and T3 on one list, T2 on the other); T4 (São Paulo, in no list) is the
confirmation half; T5 is on a list but in Rondônia, outside the nine states.
"""

import csv
import io
import json
import random
import zipfile
from pathlib import Path

import polars as pl
import pytest

from terrain.builds import pix_landing_panel as pix
from terrain.builds.pix_landing_panel import BuildError, both_words, build, mode_class
from terrain.catalog import REPO
from terrain.explore import EXPLORE_LIST, EXPLORE_LIST_NON_AMAZON
from terrain.manifest import sha256_file, write_manifest
from terrain.storage import MemoryStore

T1, T2, T3, T4, T5 = "2300101", "2300202", "3100101", "3500101", "1100101"
OUTSIDE = "9999999"
TOWNS = [
    (T1, "CE", "Alfa"),
    (T2, "CE", "Beta"),
    (T3, "MG", "Gama"),
    (T4, "SP", "Epsilon"),
    (T5, "RO", "Zeta"),
]
DERIVED = "data/derived/pix_landing_panel/"
SECRETS = ("FAVCODE-SECRET", "FAVNAME-SECRET", "AUTHCODE-SECRET", "AUTHNAME-SECRET")

PAYMENT_HEADER = [
    "Código da Emenda", "Código do Autor da Emenda", "Nome do Autor da Emenda",
    "Número da emenda", "Tipo de Emenda", "Ano/Mês", "Código do Favorecido", "Favorecido",
    "Natureza Jurídica", "Tipo Favorecido", "UF Favorecido", "Município Favorecido",
    "Valor Recebido",
]  # fmt: skip
PIX = "Emenda Individual - Transferências Especiais"
TIED = "Emenda Individual - Transferências com Finalidade Definida"
RELATOR = "Emenda de Relator"
MUNI = "Município"
FUND = "Fundo Público da Administração Direta Municipal"
ASSOC = "Associação Privada"


def payment(kind, ym, natureza, uf, muni, value):
    return ["2020000001", "AUTHCODE-SECRET", "AUTHNAME-SECRET", "1", kind, ym, "FAVCODE-SECRET",
            "FAVNAME-SECRET", natureza, "Pessoa Jurídica", uf, muni, value]  # fmt: skip


def payments():
    return [
        payment(TIED, "2014/12", MUNI, "CE", "ALFA", "9,00"),  # before PAY_MONTHS
        payment(TIED, "2015/01", MUNI, "CE", "ALFA", "100,00"),
        payment(PIX, "03/2016", MUNI, "CE", "ALFA", "1.000,50"),  # MM/YYYY; Pix before 2020
        payment(TIED, "202207", MUNI, "CE", "ALFA", "7,00"),  # YYYYMM
        payment(TIED, "2020/11", FUND, "CE", "ALFA", "500,00"),
        payment(TIED, "2020/11", MUNI, "CE", "ALFA", "-700,00"),  # refund: the month is below 0
        payment(PIX, "2021/05", MUNI, "CE", "ALFA", "2.000,00"),
        payment(PIX, "2021/05", ASSOC, "CE", "ALFA", "9.999,00"),  # not a town government
        payment(RELATOR, "2021/05", MUNI, "CE", "ALFA", "5.000,00"),  # not individual
        payment(TIED, "202611", MUNI, "CE", "ALFA", "1,00"),  # after PAY_MONTHS
        payment(TIED, "2025/12", MUNI, "CE", "BETA", "50,00"),
        payment(PIX, "2026/06", MUNI, "CE", "BETA", "300,00"),
        payment(PIX, "2026/07", MUNI, "CE", "BETA", "400,00"),  # after PAY_MONTHS
        payment(PIX, "2020/03", MUNI, "MG", "GAMA", "10,00"),
        payment(PIX, "2021/05", MUNI, "SP", "EPSILON", "777,00"),  # not an exploration town
        payment(TIED, "2021/05", MUNI, "RO", "ZETA", "55,00"),  # outside the nine states
    ]


def modes():
    """(ano, mes, sigla_uf, id_municipio, label, n_empenhos, sum_valor_final)."""
    return [
        (2015, 1, "CE", T1, "Dispensa de Licitação", 2, 100.0),
        (2015, 1, "CE", T1, "Pregão Eletrônico", 3, 300.0),
        (2015, 1, "CE", T1, "Não se aplica", 1, 50.0),
        (2016, 2, "CE", T1, "INEXIGÍVEL", 1, 200.0),
        (2016, 2, "CE", T1, "Concorrência", 1, 100.0),
        (2017, 3, "CE", T1, "Dispensa ou Pregão", 1, 40.0),  # both kinds of word
        (2020, 1, "CE", T1, "Dispensa de Licitação", 1, 10000.0),  # 2020: not in the mix
        (2021, 1, "CE", T1, "Leilão zero", 0, 5.0),  # no commitment: the month does not report
        (2020, 6, "CE", T2, "Tomada de Preços", 2, 60.0),
        (2020, 6, "CE", T2, "RDC", 1, 40.0),
        (2020, 6, "CE", T2, "ACORDCO", 1, 5.0),
        (2020, 6, "CE", T2, "07", 1, 2.0),
        (2020, 6, "CE", T2, "", 1, 1.0),
        (2020, 1, "MG", T3, "Dispensa de Licitação", 1, 5.0),
        (2015, 1, "SP", T4, "Dispensa de Licitação", 1, 1.0),  # the other half
        (2015, 1, "RO", T5, "Dispensa de Licitação", 1, 1.0),  # another state
        (2015, 1, "CE", OUTSIDE, "Dispensa de Licitação", 1, 1.0),  # a code in no list
        (2026, 1, "CE", T1, "Dispensa de Licitação", 1, 1.0),  # after COMMIT_MONTHS
    ]


def mode_frame(rows) -> pl.DataFrame:
    return pl.DataFrame(
        rows,
        schema={
            "ano": pl.Int64,
            "mes": pl.Int64,
            "sigla_uf": pl.Utf8,
            "id_municipio": pl.Utf8,
            "modalidade_licitacao": pl.Utf8,
            "n_empenhos": pl.Int64,
            "sum_valor_final": pl.Float64,
        },
        orient="row",
    )


def csv_bytes(header, data):
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, delimiter=";", quoting=csv.QUOTE_ALL, lineterminator="\r\n")
    writer.writerow(header)
    writer.writerows(data)
    return buf.getvalue().encode("latin-1")


def cgu_zip(pay=None, header=None):
    members = {
        "EmendasParlamentares.csv": b"x\r\n",
        "EmendasParlamentares_PorFavorecido.csv": csv_bytes(
            header or PAYMENT_HEADER, payments() if pay is None else pay
        ),
        "EmendasParlamentares_Convenios.csv": b"x\r\n",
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


def population_of(code: str, year: int) -> int:
    if code == T1:
        return 2000 if year == 2021 else 1000
    if code == T2:
        return 250 if year == 2025 else 500
    return 4000


def population_frame(skip=None):
    rows = [
        (y, int(c), population_of(c, y))
        for c, _, _ in TOWNS
        for y in range(2015, 2026)
        if skip is None or (c, y) not in skip
    ]
    return pl.DataFrame(
        rows,
        schema={"ano": pl.Int64, "id_municipio": pl.Int64, "populacao": pl.Int64},
        orient="row",
    )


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


def world(tmp_path, *, mode_rows=None, zip_bytes=None, population=None, mode_data=None):
    store = MemoryStore()
    store.create(EXPLORE_LIST, f"code_ibge\n{T1}\n{T3}\n{T5}\n".encode())
    store.create(EXPLORE_LIST_NON_AMAZON, f"code_ibge\n{T2}\n".encode())
    mode = put(store, "data/raw/mides/mode_monthly/2026-12-10/", "mides_mode_monthly.parquet",
               mode_data or parquet(mode_frame(modes() if mode_rows is None else mode_rows)),
               "mides_mode_monthly", tmp_path)  # fmt: skip
    cgu = put(store, "data/raw/cgu/amendments/2026-11-16/", "EmendasParlamentares.zip",
              zip_bytes or cgu_zip(), "cgu_amendments", tmp_path)  # fmt: skip
    munis = pl.DataFrame(TOWNS, schema=["cd_ibge", "uf", "name_ibge"], orient="row")
    muni = put(store, "data/derived/municipalities/m1/", "municipalities.parquet",
               parquet(munis), "municipalities", tmp_path)  # fmt: skip
    pop = put(store, "data/raw/ibge/population_annual/2026-11-13/",
              "ibge_population_annual.parquet",
              parquet(population_frame() if population is None else population),
              "ibge_population_annual", tmp_path)  # fmt: skip
    return store, (mode, cgu, muni, pop)


def run(tmp_path, store, manifests, **kw):
    m = build(store, *manifests, derived_root=DERIVED, tmp_dir=tmp_path / "work",
              code_commit="abc", created_at="2026-12-05T01:00:00+00:00", **kw)  # fmt: skip
    if m["status"] == "created":
        write_manifest(m, store, tmp_path / "out.json")
    return m


def read(store, prefix, name):
    return pl.read_parquet(io.BytesIO(store.read_bytes(prefix + name)))


@pytest.fixture
def built(tmp_path):
    store, manifests = world(tmp_path)
    m = run(tmp_path, store, manifests)
    assert m["status"] == "created"
    return store, m, manifests


def row(frame, town, ym):
    found = frame.filter((pl.col("cd_ibge") == town) & (pl.col("ym") == ym))
    assert found.height == 1
    return found.row(0, named=True)


# --- Done when 1: the towns


def test_only_exploration_towns_of_the_nine_states(built):
    store, m, _ = built
    prefix = m["gcs_prefix"]
    assert sorted(f["path"].rsplit("/", 1)[-1] for f in m["files"]) == sorted(pix.OUTPUTS)
    for name in ("payments.parquet", "commitments.parquet", "towns.parquet"):
        frame = read(store, prefix, name)
        assert set(frame["cd_ibge"]) <= {T1, T2, T3}, name
        assert frame.columns == list(pix.OUTPUTS[name])
    assert set(read(store, prefix, "towns.parquet")["cd_ibge"]) == {T1, T2, T3}
    assert set(read(store, prefix, "labels.parquet")["uf"]) == {"CE", "MG"}
    assert set(read(store, prefix, "state_year.parquet")["uf"]) == {"CE", "MG"}
    assert [p for p in store.list("") if "sealed" in p] == []
    assert [p for p in store.list(DERIVED) if not p.startswith(prefix)] == []


def test_rerun_is_unchanged(tmp_path, built):
    store, m, manifests = built
    again = run(tmp_path, store, manifests)
    assert again["status"] == "unchanged" and again["gcs_prefix"] == m["gcs_prefix"]


# --- Done when 2: the mode class


@pytest.mark.parametrize(
    ("label", "expected"),
    [
        ("Dispensa de Licitação", "W"),
        ("INEXIGÍVEL", "W"),
        ("Pregão Eletrônico", "C"),
        ("Tomada de Preços", "C"),
        ("Concorrência", "C"),
        ("Convite", "C"),
        ("Concurso", "C"),
        ("Leilão", "C"),
        ("Regime Diferenciado de Contratações", "C"),
        ("RDC", "C"),
        ("Contratação via RDC eletrônico", "C"),
        ("ACORDCO", "O"),  # RDC is a whole word only
        ("Não se aplica", "O"),
        ("", "O"),
        ("07", "O"),
        (None, "O"),
    ],
)
def test_mode_class_by_hand(label, expected):
    assert mode_class(label) == expected
    assert not both_words(label)


@pytest.mark.parametrize(
    "label", ["Dispensa ou Pregão", "inexigibilidade / concorrência", "RDC e Dispensa"]
)
def test_both_kinds_of_word_is_waiver(label):
    assert mode_class(label) == "W"
    assert both_words(label)


# --- Done when 3 and 4: the payments


def test_payments_by_hand(built):
    store, m, _ = built
    pay = read(store, m["gcs_prefix"], "payments.parquet")
    assert pay.height == 3 * len(pix.PAY_MONTHS) == 3 * 138
    assert pay["ym"].min() == 201501 and pay["ym"].max() == 202606
    assert pay.select(pl.struct("cd_ibge", "ym").is_duplicated().any()).item() is False
    assert pay.equals(pay.sort("cd_ibge", "ym"))
    # YYYY/MM; the municipality's own row counts, a month before PAY_MONTHS does not.
    a = row(pay, T1, 201501)
    assert (a["pix"], a["tied"], a["n_pay_pix"], a["n_pay_tied"]) == (0.0, 100.0, 0, 1)
    assert a["population"] == 1000 and a["tied_pc"] == pytest.approx(0.1) and a["pix_pc"] == 0.0
    # MM/YYYY, a Pix row.
    p = row(pay, T1, 201603)
    assert p["pix"] == pytest.approx(1000.5) and p["n_pay_pix"] == 1 and p["tied"] == 0.0
    assert p["pix_pc"] == pytest.approx(1.0005)
    # YYYYMM.
    assert row(pay, T1, 202207)["tied"] == pytest.approx(7.0)
    # A refund: a fund's 500 and a -700 refund in one month sum to -200: set to 0, rows kept.
    r = row(pay, T1, 202011)
    assert r["tied"] == 0.0 and r["n_pay_tied"] == 2
    # A private association counts in neither; a non-individual amendment neither; the
    # population of 2021 is 2000.
    q = row(pay, T1, 202105)
    assert q["pix"] == pytest.approx(2000.0) and q["n_pay_pix"] == 1
    assert q["tied"] == 0.0 and q["n_pay_tied"] == 0
    assert q["population"] == 2000 and q["pix_pc"] == pytest.approx(1.0)
    # Zeros where there is no payment, and nothing in a month after PAY_MONTHS.
    z = row(pay, T3, 201501)
    assert (z["pix"], z["tied"], z["n_pay_pix"], z["n_pay_tied"]) == (0.0, 0.0, 0, 0)
    assert pay.filter(pl.col("ym") > 202606).height == 0
    assert row(pay, T3, 202003)["pix"] == pytest.approx(10.0)
    assert pay.filter(pl.col("pix") < 0).height == 0 and pay.filter(pl.col("tied") < 0).height == 0
    # The confirmation half (T4) and another state (T5) appear nowhere.
    assert pay.filter(pl.col("pix") == 777.0).height == 0
    assert pay["pix"].sum() == pytest.approx(1000.5 + 2000.0 + 300.0 + 10.0)
    assert pay["tied"].sum() == pytest.approx(100.0 + 7.0 + 50.0)


def test_2026_months_use_the_2025_population(built):
    store, m, _ = built
    pay = read(store, m["gcs_prefix"], "payments.parquet")
    dec = row(pay, T2, 202512)
    assert dec["population"] == 250 and dec["tied"] == pytest.approx(50.0)
    assert dec["tied_pc"] == pytest.approx(0.2)
    june = row(pay, T2, 202606)
    assert june["year"] == 2026 and june["month"] == 6
    assert june["population"] == 250 and june["pix"] == pytest.approx(300.0)
    assert june["pix_pc"] == pytest.approx(1.2)
    assert row(pay, T2, 202401)["population"] == 500


@pytest.mark.parametrize("missing", ["absent", "zero"])
def test_per_head_is_null_without_a_population(missing):
    towns = pl.DataFrame({"cd_ibge": [T3], "uf": ["MG"]})
    located = pl.DataFrame(
        {"cd_ibge": [T3], "ym": [202003], "pix": [True], "gov": [True], "value": [10.0]},
        schema={
            "cd_ibge": pl.Utf8,
            "ym": pl.Int64,
            "pix": pl.Boolean,
            "gov": pl.Boolean,
            "value": pl.Float64,
        },
    )
    rows = [(T3, y, 0 if (missing == "zero" and y == 2020) else 10) for y in range(2015, 2026)]
    rows = [r for r in rows if not (missing == "absent" and r[1] == 2020)]
    population = pl.DataFrame(
        rows,
        schema={"cd_ibge": pl.Utf8, "year": pl.Int64, "population": pl.Int64},
        orient="row",
    )
    table, _ = pix.payments_table(located, towns, population)
    march = row(table, T3, 202003)
    assert march["pix_pc"] is None and march["tied_pc"] is None
    assert march["pix"] == pytest.approx(10.0)
    assert row(table, T3, 202103)["pix_pc"] == 0.0


# --- Done when 5: the commitments


def test_commitments_by_hand(built):
    store, m, _ = built
    com = read(store, m["gcs_prefix"], "commitments.parquet")
    assert com.equals(com.sort("cd_ibge", "ym"))
    assert com.select(pl.struct("cd_ibge", "ym").is_duplicated().any()).item() is False
    assert com.height == 6  # T1 x 4, T2, T3
    a = row(com, T1, 201501)
    assert (a["n_all"], a["v_all"]) == (6, pytest.approx(450.0))
    assert (a["w"], a["c"], a["o"]) == (100.0, 300.0, 50.0)
    assert (a["n_w"], a["n_c"], a["n_o"]) == (2, 3, 1)
    assert a["population"] == 1000
    assert a["w_pc"] == pytest.approx(0.1) and a["c_pc"] == pytest.approx(0.3)
    assert a["o_pc"] == pytest.approx(0.05) and a["all_pc"] == pytest.approx(0.45)
    b = row(com, T1, 201602)
    assert (b["w"], b["c"], b["o"], b["n_o"]) == (200.0, 100.0, 0.0, 0)
    c = row(com, T1, 201703)
    assert (c["w"], c["c"], c["n_w"]) == (40.0, 0.0, 1)  # both kinds of word: W
    t2 = row(com, T2, 202006)
    assert (t2["n_all"], t2["w"], t2["c"], t2["o"]) == (6, 0.0, 100.0, 8.0)
    assert (t2["n_w"], t2["n_c"], t2["n_o"]) == (0, 3, 3)
    assert t2["population"] == 500 and t2["all_pc"] == pytest.approx(0.216)
    # Absent from the acquire, reporting nothing, the other half, another state, a code in no
    # list and a month after COMMIT_MONTHS: no row.
    assert com.filter((pl.col("cd_ibge") == T1) & (pl.col("ym") == 202101)).height == 0
    assert com.filter((pl.col("cd_ibge") == T1) & (pl.col("ym") == 202601)).height == 0
    assert com.filter(pl.col("ym") > 202512).height == 0
    assert set(com["cd_ibge"]) == {T1, T2, T3}


def test_notes_count_what_was_dropped(built):
    _, m, _ = built
    notes = m["notes"]
    assert "towns=3" in notes and "towns_per_state=CE:2,MG:1" in notes
    assert "payment_rows=12, outside_months=3, pix_rows_before_2020-01=1" in notes
    assert "floored_to_zero=pix:0,tied:1" in notes
    assert (
        "paid_2021: rows=2, gov_pix_brl=2000.00, gov_other_brl=0.00, any_pix_brl=11999.00, "
        "any_other_brl=0.00" in notes
    )
    ce = next(n for n in notes.split("; ") if n.startswith("CE: "))
    assert "acquire_rows=15" in ce and "bad_key=0" in ce and "outside_months=1" in ce
    assert "other_half=0" in ce and "unknown_town=1" in ce
    assert "W_rows=4" in ce and "both_words_rows=1" in ce
    assert "reporting_town_months=2015:1,2016:1,2017:1,2020:2" in ce
    assert "omega_CE: town=1, state=1, none=0" in notes
    assert "omega_MG: town=0, state=0, none=1" in notes
    assert "states_over_label_cap=none" in notes


def test_a_six_digit_code_is_a_bad_key():
    rows = [(2015, 1, "CE", T1, f"L{i}", 1, 1.0) for i in range(200)]
    rows.append((2015, 1, "CE", "230010", "L", 1, 1.0))  # one in 201 rows: below 1%
    good, per_state, bad = pix.check_keys(mode_frame(rows))
    assert bad == {"CE": 1} and per_state == {"CE": 201} and good.height == 200
    rows.append((2015, 1, "CE", "23001", "L2", 1, 1.0))
    rows.append((2015, 1, "CE", "2300", "L3", 1, 1.0))  # three in 203 rows: above 1%
    with pytest.raises(BuildError, match="bad key above 1%"):
        pix.check_keys(mode_frame(rows))


@pytest.mark.parametrize("bad", [(None, 1), (2015, None), (2015, 13), (2015, 0)])
def test_a_null_or_impossible_period_is_a_bad_key(bad):
    rows = [(2015, 1, "CE", T1, f"L{i}", 1, 1.0) for i in range(200)]
    rows.append((bad[0], bad[1], "CE", T1, "X", 1, 1.0))
    good, _, counted = pix.check_keys(mode_frame(rows))
    assert counted == {"CE": 1} and good.height == 200


def test_a_key_twice_stops_the_build():
    rows = [(2015, 1, "CE", T1, f"L{i}", 1, 1.0) for i in range(200)]
    rows.append((2015, 1, "CE", T1, "L7", 3, 3.0))
    with pytest.raises(BuildError, match="key twice: 2"):
        pix.check_keys(mode_frame(rows))


def test_the_other_half_and_unknown_codes_are_counted():
    towns = pl.DataFrame({"cd_ibge": [T1], "uf": ["CE"]})
    rows = mode_frame(
        [
            (2015, 1, "CE", T1, "A", 1, 1.0),
            (2015, 1, "SP", T4, "A", 1, 1.0),
            (2015, 1, "CE", T2, "A", 1, 1.0),
            (2015, 1, "CE", OUTSIDE, "A", 1, 1.0),
        ]
    )
    kept, counts = pix.commitment_rows(rows, towns, frozenset([T1, T2, T4]))
    assert kept["cd_ibge"].to_list() == [T1]
    assert counts["other_half"] == {"CE": 1, "SP": 1}
    assert counts["unknown_town"] == {"CE": 1}


# --- Done when 6: the town mix


def test_omega_by_hand_from_2015_2019_only(built):
    store, m, _ = built
    towns = read(store, m["gcs_prefix"], "towns.parquet")
    assert towns["cd_ibge"].to_list() == [T1, T2, T3]
    one = towns.filter(pl.col("cd_ibge") == T1).row(0, named=True)
    # W: 100 + 200 + 40 = 340 (the 10,000 of 2020 does not count); C: 300 + 100 = 400.
    assert one["w_1519"] == pytest.approx(340.0) and one["c_1519"] == pytest.approx(400.0)
    assert one["omega"] == pytest.approx(340 / 740) and one["omega_from"] == "town"
    # No 2015-2019 row: the state's value-weighted mean over its towns with a value of their own.
    two = towns.filter(pl.col("cd_ibge") == T2).row(0, named=True)
    assert (two["w_1519"], two["c_1519"]) == (0.0, 0.0)
    assert two["omega"] == pytest.approx(340 / 740) and two["omega_from"] == "state"
    # A state with none.
    three = towns.filter(pl.col("cd_ibge") == T3).row(0, named=True)
    assert three["omega"] is None and three["omega_from"] == "none"


def test_a_2020_value_changes_nothing_in_omega(tmp_path):
    store, manifests = world(tmp_path)
    base = read(store, run(tmp_path, store, manifests)["gcs_prefix"], "towns.parquet")
    changed = [r for r in modes() if not (r[3] == T1 and r[0] == 2020)]
    other = tmp_path / "other"
    other.mkdir()
    store2, manifests2 = world(other, mode_rows=changed)
    again = read(store2, run(other, store2, manifests2)["gcs_prefix"], "towns.parquet")
    assert base.equals(again)


def test_the_state_value_is_weighted_by_value():
    towns = pl.DataFrame({"cd_ibge": ["1", "2", "3"], "uf": ["CE", "CE", "CE"]})
    com = pl.DataFrame(
        {
            "cd_ibge": ["1", "2"],
            "year": [2015, 2016],
            "w": [10.0, 1.0],
            "c": [10.0, 9.0],
        }
    )
    out = pix.towns_table(com, towns)
    third = out.filter(pl.col("cd_ibge") == "3").row(0, named=True)
    # (10 + 1) / (20 + 10), not the mean of 0.5 and 0.1.
    assert third["omega"] == pytest.approx(11 / 30) and third["omega_from"] == "state"


def test_a_negative_sum_falls_back_to_the_state():
    towns = pl.DataFrame({"cd_ibge": ["1", "2"], "uf": ["CE", "CE"]})
    com = pl.DataFrame(
        {"cd_ibge": ["1", "2"], "year": [2015, 2015], "w": [-5.0, 3.0], "c": [10.0, 1.0]}
    )
    out = pix.towns_table(com, towns)
    first = out.filter(pl.col("cd_ibge") == "1").row(0, named=True)
    assert first["omega_from"] == "state" and first["omega"] == pytest.approx(0.75)


# --- Done when 7: labels and state x year


def test_labels_by_hand(built):
    store, m, _ = built
    labels = read(store, m["gcs_prefix"], "labels.parquet")
    ce = labels.filter(pl.col("uf") == "CE")
    assert [(r["label"], r["n_empenhos"]) for r in ce.iter_rows(named=True)] == [
        ("DISPENSA DE LICITACAO", 3),
        ("PREGAO ELETRONICO", 3),
        ("TOMADA DE PRECOS", 2),
        ("", 1),
        ("07", 1),
        ("ACORDCO", 1),
        ("CONCORRENCIA", 1),
        ("DISPENSA OU PREGAO", 1),
        ("INEXIGIVEL", 1),
        ("NAO SE APLICA", 1),
        ("RDC", 1),
    ]
    by = {r["label"]: r for r in ce.iter_rows(named=True)}
    waiver = by["DISPENSA DE LICITACAO"]
    assert (waiver["mode_class"], waiver["both_words"]) == ("W", False)
    assert (waiver["town_months"], waiver["first_year"], waiver["last_year"]) == (2, 2015, 2020)
    both = by["DISPENSA OU PREGAO"]
    assert (both["mode_class"], both["both_words"]) == ("W", True)
    assert by["RDC"]["mode_class"] == "C" and by["ACORDCO"]["mode_class"] == "O"
    assert "LEILAO ZERO" not in by  # only a month that reports
    assert labels.filter(pl.col("uf") == "MG").select("label", "n_empenhos").rows() == [
        ("DISPENSA DE LICITACAO", 1)
    ]
    assert labels.columns == list(pix.LABELS_SCHEMA)


def test_state_year_by_hand(built):
    store, m, _ = built
    sy = read(store, m["gcs_prefix"], "state_year.parquet")
    assert sy.select("uf", "year").rows() == [
        ("CE", 2015), ("CE", 2016), ("CE", 2017), ("CE", 2020), ("MG", 2020)
    ]  # fmt: skip
    ce15 = sy.filter((pl.col("uf") == "CE") & (pl.col("year") == 2015)).row(0, named=True)
    assert (ce15["towns"], ce15["town_months"]) == (1, 1)
    assert (ce15["v_w"], ce15["v_c"], ce15["v_o"]) == (100.0, 300.0, 50.0)
    assert (ce15["n_w"], ce15["n_c"], ce15["n_o"]) == (2, 3, 1)
    ce20 = sy.filter((pl.col("uf") == "CE") & (pl.col("year") == 2020)).row(0, named=True)
    assert (ce20["towns"], ce20["town_months"]) == (2, 2)
    assert (ce20["v_w"], ce20["v_c"], ce20["v_o"]) == (10000.0, 100.0, 8.0)
    assert (ce20["n_w"], ce20["n_c"], ce20["n_o"]) == (1, 3, 3)
    mg = sy.filter(pl.col("uf") == "MG").row(0, named=True)
    assert (mg["towns"], mg["v_w"], mg["n_w"]) == (1, 5.0, 1)


def _label_rows(n_labels: int) -> tuple[pl.DataFrame, pl.DataFrame]:
    kinds = ["Dispensa", "Pregão", "Outro"]
    rows = pl.DataFrame(
        [
            (
                "1",
                "CE",
                201501 + i % 12,
                f"{kinds[i % 3]} {i}",
                pix.mode_class(kinds[i % 3]),
                False,
                1,
                1.0,
            )
            for i in range(n_labels)
        ],  # fmt: skip
        schema={
            "cd_ibge": pl.Utf8,
            "uf": pl.Utf8,
            "ym": pl.Int64,
            "label": pl.Utf8,
            "mode_class": pl.Utf8,
            "both_words": pl.Boolean,
            "n_empenhos": pl.Int64,
            "sum_valor_final": pl.Float64,
        },
        orient="row",
    )
    return rows, rows.select("cd_ibge", "ym").unique()


def test_a_state_with_many_labels_gets_one_row_per_class():
    rows, reporting = _label_rows(pix.MAX_LABELS_PER_STATE + 1)
    table, many = pix.labels_table(rows, reporting)
    assert many == ["CE"]
    assert table["label"].to_list() == [pix.MANY_LABELS] * 3
    assert sorted(table["mode_class"].to_list()) == ["C", "O", "W"]
    assert table["both_words"].to_list() == [False] * 3
    assert table["n_empenhos"].sum() == pix.MAX_LABELS_PER_STATE + 1
    rows, reporting = _label_rows(pix.MAX_LABELS_PER_STATE)
    table, many = pix.labels_table(rows, reporting)
    assert many == [] and table.height == pix.MAX_LABELS_PER_STATE


# --- Done when 8: identifiers, the catalog entry, the hash


def test_no_author_or_recipient_in_outputs_or_notes(built):
    store, m, _ = built
    blobs = [store.read_bytes(f["path"]) for f in m["files"]]
    blobs.append(m["notes"].encode("utf-8"))
    for blob in blobs:
        for secret in SECRETS:
            assert secret.encode("utf-8") not in blob
    for schema in pix.OUTPUTS.values():
        for column in schema:
            assert not any(
                w in column.lower() for w in ("favorecido", "autor", "author", "cnpj", "cpf")
            )
    # Exactly the six named CGU columns are read; the four it must not read are not among them.
    assert set(pix.PAYMENT_COLUMNS.values()) == {
        "Tipo de Emenda", "Ano/Mês", "Natureza Jurídica", "UF Favorecido",
        "Município Favorecido", "Valor Recebido",
    }  # fmt: skip


def test_catalog_entry_has_a_derived_path_and_no_sealed_line():
    text = (REPO / "data" / "catalog.yaml").read_text(encoding="utf-8")
    start = text.index("  - name: pix_landing_panel\n")
    rest = text[start + 1 :]
    end = rest.find("\n  - name: ")
    block = rest if end < 0 else rest[:end]
    assert "derived: data/derived/pix_landing_panel/" in block
    assert "sealed" not in block.replace("no sealed line", "")
    assert "status: planned" in block
    assert "contract: data/contracts/pix_landing_panel.md" in block
    assert (REPO / "data" / "contracts" / "pix_landing_panel.md").exists()


def test_hash_changes_with_code_and_inputs():
    files = [{"sha256": "a"}, {"sha256": "b"}]
    base = pix.input_hash(files, ["s1", "s2"], code=["x"])
    assert pix.input_hash(list(reversed(files)), ["s1", "s2"], code=["x"]) == base
    assert pix.input_hash(files, ["s1", "s2"], code=["y"]) != base
    assert pix.input_hash([{"sha256": "a"}, {"sha256": "c"}], ["s1", "s2"], code=["x"]) != base
    assert pix.input_hash(files, ["s1", "s3"], code=["x"]) != base


def test_the_hash_covers_the_modules_it_reads():
    names = {p.name for p in pix.CODE_MODULES}
    assert {
        "pix_landing_panel.py", "amendments_panel.py", "showtext.py", "parties.py", "explore.py",
        "place_outcomes.py", "cell_outcomes.py", "polling_place_tenure.py",
    } <= names  # fmt: skip


def test_the_hash_changes_when_an_input_changes(tmp_path):
    store, manifests = world(tmp_path)
    first = run(tmp_path, store, manifests)["gcs_prefix"]
    other = tmp_path / "other"
    other.mkdir()
    store2, manifests2 = world(other, mode_rows=[*modes(), (2018, 5, "CE", T2, "X", 1, 1.0)])
    assert run(other, store2, manifests2)["gcs_prefix"] != first


# --- Done when 9: every failing check uploads nothing


def _fails(tmp_path, match, **kw):
    store, manifests = world(tmp_path, **kw)
    with pytest.raises(BuildError, match=match):
        run(tmp_path, store, manifests)
    assert store.list(DERIVED) == []


def test_bad_key_above_one_percent_uploads_nothing(tmp_path):
    rows = [*modes(), (2015, 1, "CE", T1, "Zed", 1, 1.0)]
    rows[-1] = (2015, 1, "CE", "230010", "Zed", 1, 1.0)
    _fails(tmp_path, "bad key above 1%", mode_rows=rows)


def test_a_key_twice_uploads_nothing(tmp_path):
    _fails(tmp_path, "key twice", mode_rows=[*modes(), modes()[0]])


def test_a_missing_population_uploads_nothing(tmp_path):
    skip = {(T1, 2018)}
    _fails(tmp_path, "without a population", population=population_frame(skip))


def test_no_pix_in_2020_2025_uploads_nothing(tmp_path):
    # Pix rows from 2020 exist (so the file check passes), but none to a town government.
    pay = [r for r in payments() if r[4] != PIX] + [
        payment(PIX, "2021/05", ASSOC, "CE", "ALFA", "9,00")
    ]
    _fails(tmp_path, "Pix money above 0", zip_bytes=cgu_zip(pay))


def test_a_pix_row_is_needed_from_2020_on(tmp_path):
    pay = [r for r in payments() if r[4] != PIX] + [
        payment(PIX, "2016/05", MUNI, "CE", "ALFA", "1,00")
    ]
    _fails(tmp_path, "no individual Pix payment from 202001", zip_bytes=cgu_zip(pay))


def test_payments_ending_early_upload_nothing(tmp_path):
    pay = [r for r in payments() if r[5] != "202611"]
    pay = [r for r in pay if r[5] != "2026/07" and r[5] != "2026/06"]
    _fails(tmp_path, "latest payment month", zip_bytes=cgu_zip(pay))


def test_a_month_in_no_format_uploads_nothing(tmp_path):
    pay = [*payments(), payment(TIED, "March 2020", MUNI, "CE", "ALFA", "1,00")]
    _fails(tmp_path, "no accepted format", zip_bytes=cgu_zip(pay))


def test_unmatched_recipients_above_two_percent_upload_nothing(tmp_path):
    pay = [*payments(), *[payment(TIED, "2020/01", MUNI, "CE", "NOWHERE", "1,00")] * 5]
    _fails(tmp_path, "match no municipality", zip_bytes=cgu_zip(pay))


def test_a_missing_cgu_column_uploads_nothing(tmp_path):
    header = [h if h != "Valor Recebido" else "Valor" for h in PAYMENT_HEADER]
    _fails(tmp_path, "no encoding", zip_bytes=cgu_zip(header=header))


def test_a_missing_acquire_column_uploads_nothing(tmp_path):
    frame = mode_frame(modes()).drop("sum_valor_final")
    _fails(tmp_path, "lacks 1 columns", mode_data=parquet(frame))


def test_a_cell_that_does_not_cast_uploads_nothing(tmp_path):
    frame = mode_frame(modes()).with_columns(pl.col("sigla_uf").alias("ano"))
    _fails(tmp_path, "cannot be read as its type", mode_data=parquet(frame))


def test_a_missing_input_file_uploads_nothing(tmp_path):
    store, manifests = world(tmp_path)
    broken = {**manifests[1], "files": []}
    with pytest.raises(BuildError, match="expected one file"):
        build(store, manifests[0], broken, manifests[2], manifests[3],
              derived_root=DERIVED, tmp_dir=tmp_path / "work")  # fmt: skip
    assert store.list(DERIVED) == []


def test_a_changed_file_stops_the_build(tmp_path):
    store, manifests = world(tmp_path)
    bad = json.loads(json.dumps(manifests[0]))
    bad["files"][0]["sha256"] = "0" * 64
    with pytest.raises(BuildError, match="sha256"):
        build(store, bad, manifests[1], manifests[2], manifests[3],
              derived_root=DERIVED, tmp_dir=tmp_path / "work")  # fmt: skip
    assert store.list(DERIVED) == []


def test_a_missing_exploration_list_stops_the_build(tmp_path):
    store, manifests = world(tmp_path)
    other = MemoryStore()
    for path in store.list(""):
        if path != EXPLORE_LIST_NON_AMAZON:
            other.create(path, store.read_bytes(path))
    with pytest.raises(BuildError, match="exploration list"):
        build(other, *manifests, derived_root=DERIVED, tmp_dir=tmp_path / "work")
    assert other.list(DERIVED) == []


def _good_frames() -> dict[str, pl.DataFrame]:
    months = pix.PAY_MONTHS
    pay = pl.DataFrame(
        {"cd_ibge": [T1] * len(months), "uf": ["CE"] * len(months), "ym": months,
         "year": [m // 100 for m in months], "month": [m % 100 for m in months],
         "population": [1] * len(months), "pix": [0.0] * len(months),
         "tied": [0.0] * len(months), "n_pay_pix": [0] * len(months),
         "n_pay_tied": [0] * len(months), "pix_pc": [0.0] * len(months),
         "tied_pc": [0.0] * len(months)},
        schema=pix.PAYMENTS_SCHEMA,
    )  # fmt: skip
    empty = {n: pl.DataFrame(schema=s) for n, s in pix.OUTPUTS.items()}
    return {**empty, "payments.parquet": pay}


def test_output_checks_accept_a_good_set_and_refuse_each_fault():
    frames = _good_frames()
    pix.check_outputs(frames, [T1], 1)
    cases: list[tuple[str, dict[str, pl.DataFrame], str]] = []
    pay = frames["payments.parquet"]
    cases.append(
        ("columns", {**frames, "payments.parquet": pay.rename({"pix": "px"})}, "columns differ")
    )
    cases.append(
        (
            "type",
            {**frames, "payments.parquet": pay.with_columns(pl.col("ym").cast(pl.Float64))},
            "columns differ",
        )
    )
    cases.append(("twice", {**frames, "payments.parquet": pl.concat([pay, pay.head(1)])}, "twice"))
    cases.append(("rows", {**frames, "payments.parquet": pay.head(137)}, "not 1 x 138"))
    cases.append(
        (
            "negative pix",
            {**frames, "payments.parquet": pay.with_columns(pl.lit(-1.0).alias("pix"))},
            "below 0",
        )
    )
    cases.append(
        (
            "negative tied",
            {**frames, "payments.parquet": pay.with_columns(pl.lit(-1.0).alias("tied"))},
            "below 0",
        )
    )
    cases.append(
        (
            "outside town",
            {**frames, "payments.parquet": pay.with_columns(pl.lit(T2).alias("cd_ibge"))},
            "outside",
        )
    )
    bad_label = pl.DataFrame(
        [("CE", "X", "Z", False, 1, 1, 2015, 2015)], schema=pix.LABELS_SCHEMA, orient="row"
    )
    cases.append(("class", {**frames, "labels.parquet": bad_label}, "other than W, C, O"))
    bad_towns = pl.DataFrame(
        [(T1, "CE", 1.0, 1.0, 1.5, "town")], schema=pix.TOWNS_SCHEMA, orient="row"
    )
    cases.append(("omega", {**frames, "towns.parquet": bad_towns}, "outside 0 to 1"))
    for name, bad, match in cases:
        with pytest.raises(BuildError, match=match):
            pix.check_outputs(bad, [T1], 1)
        assert name


def test_a_duplicate_commitment_month_is_refused():
    frames = _good_frames()
    com = pl.DataFrame(
        [(T1, "CE", 201501, 2015, 1, 1, 1, 1.0, 1.0, 0.0, 0.0, 1, 0, 0, 1.0, 0.0, 0.0, 1.0)] * 2,
        schema=pix.COMMITMENTS_SCHEMA,
        orient="row",
    )
    with pytest.raises(BuildError, match="commitments.parquet: a"):
        pix.check_outputs({**frames, "commitments.parquet": com}, [T1], 1)


def test_a_failed_check_writes_a_profile_with_counts_only(tmp_path, monkeypatch):
    target = tmp_path / "profile.json"
    monkeypatch.setenv("TERRAIN_PROFILE_OUT", str(target))
    rows = [(2015, 1, "CE", T1, f"L{i}", 1, 1.0) for i in range(10)]
    rows.append((2016, 1, "CE", "230010", "L", 1, 1.0))
    with pytest.raises(BuildError):
        pix.check_keys(mode_frame(rows))
    profile = json.loads(target.read_text(encoding="utf-8"))
    assert profile["check"] == "pix_landing_key"
    assert profile["counts"] == [["2015", "ok", 10], ["2016", "out_of_range", 1]]
    target.unlink()
    population = population_frame(skip={(T1, 2018), (T2, 2018)}).with_columns(
        pl.col("id_municipio").cast(pl.Utf8).alias("cd_ibge"),
        pl.col("ano").alias("year"),
        pl.col("populacao").alias("population"),
    )
    towns = pl.DataFrame({"cd_ibge": [T1, T2, T3], "uf": ["CE", "CE", "MG"]})
    with pytest.raises(BuildError, match="2018: 2 of 3"):
        pix.check_population(towns, population)
    counts = json.loads(target.read_text(encoding="utf-8"))["counts"]
    assert ["2018", "empty", 2] in counts and ["2018", "ok", 1] in counts
    assert all(T1 not in str(c) for c in counts)


# --- Done when 10: random inputs, five seeds


@pytest.mark.parametrize("seed", range(5))
def test_random_commitments_match_a_hand_count(seed):
    rng = random.Random(seed)
    labels = [
        "Dispensa",
        "Inexigível",
        "Pregão",
        "Concorrência",
        "RDC",
        "Outra",
        "",
        "12",
        "Dispensa e RDC",
    ]
    towns = pl.DataFrame({"cd_ibge": [T1, T2, T3], "uf": ["CE", "CE", "MG"]})
    population = pl.DataFrame(
        [(c, y, 100 + 10 * i) for i, c in enumerate([T1, T2, T3]) for y in range(2015, 2026)],
        schema={"cd_ibge": pl.Utf8, "year": pl.Int64, "population": pl.Int64},
        orient="row",
    )
    keys = {
        (rng.randint(2015, 2025), rng.randint(1, 12), rng.choice([T1, T2, T3]), rng.choice(labels))
        for _ in range(120)
    }
    rows = [
        (a, m, {T1: "CE", T2: "CE", T3: "MG"}[c], c, label, rng.randint(0, 5),
         round(rng.uniform(-10, 1000), 2))
        for a, m, c, label in sorted(keys)
    ]  # fmt: skip
    kept, counts = pix.commitment_rows(mode_frame(rows), towns, frozenset([T1, T2, T3]))
    table = pix.commitments_table(kept, population)
    expect: dict[tuple[str, int], dict[str, float]] = {}
    for a, m, _, c, label, n, v in rows:
        cell = expect.setdefault((c, a * 100 + m), {"n": 0, "v": 0.0, "W": 0.0, "C": 0.0, "O": 0.0})
        cell["n"] += n
        cell["v"] += v
        cell[mode_class(label)] += v
    reporting = {k: v for k, v in expect.items() if v["n"] > 0}
    assert table.height == len(reporting)
    for (c, ym), cell in reporting.items():
        got = row(table, c, ym)
        assert got["n_all"] == cell["n"]
        assert got["v_all"] == pytest.approx(cell["v"])
        for key, column in (("W", "w"), ("C", "c"), ("O", "o")):
            assert got[column] == pytest.approx(cell[key])
        assert got["w"] + got["c"] + got["o"] == pytest.approx(got["v_all"])
        assert got["all_pc"] == pytest.approx(cell["v"] / got["population"])
    assert counts["bad_key"] == {} and counts["other_half"] == {}
    mix = pix.towns_table(table, towns)
    assert mix.height == 3
    for omega in mix["omega"].drop_nulls():
        assert 0 <= omega <= 1
    assert set(mix["omega_from"]) <= {"town", "state", "none"}
    labels_out, _ = pix.labels_table(kept, table)
    assert labels_out["n_empenhos"].sum() == table["n_all"].sum()
    assert set(labels_out["mode_class"]) <= set(pix.CLASSES)


@pytest.mark.parametrize("seed", range(5))
def test_random_payments_match_a_hand_sum(seed):
    rng = random.Random(seed)
    towns = pl.DataFrame({"cd_ibge": [T1, T2], "uf": ["CE", "CE"]})
    population = pl.DataFrame(
        [(c, y, 50) for c in (T1, T2) for y in range(2015, 2026)],
        schema={"cd_ibge": pl.Utf8, "year": pl.Int64, "population": pl.Int64},
        orient="row",
    )
    rows = [
        (T1 if rng.random() < 0.5 else T2, rng.choice(pix.PAY_MONTHS), rng.random() < 0.4,
         rng.random() < 0.8, round(rng.uniform(-50, 200), 2))
        for _ in range(80)
    ]  # fmt: skip
    located = pl.DataFrame(
        rows, schema=["cd_ibge", "ym", "pix", "gov", "value"], orient="row"
    ).with_columns(pl.col("ym").cast(pl.Int64))
    table, floored = pix.payments_table(located, towns, population)
    assert table.height == 2 * 138
    for column, is_pix in (("pix", True), ("tied", False)):
        sums: dict[tuple[str, int], float] = {}
        for c, ym, p, g, v in rows:
            if g and p == is_pix:
                sums[(c, ym)] = sums.get((c, ym), 0.0) + v
        for (c, ym), s in sums.items():
            assert row(table, c, ym)[column] == pytest.approx(max(s, 0.0))
        assert floored[column] == sum(1 for s in sums.values() if s < 0)
        assert table[column].min() >= 0


def test_the_repo_has_the_pipeline_script_and_no_forbidden_columns():
    script = (REPO / "pipeline" / "build" / "pix_landing_panel.py").read_text(encoding="utf-8")
    assert "SystemExit" in script and "sealed" not in script
    source = Path(pix.__file__).read_text(encoding="utf-8")
    for column in ("Código do Favorecido", "Código do Autor da Emenda"):
        assert f'"{column}"' not in source
    assert '"Favorecido"' not in source and '"Nome do Autor da Emenda"' not in source
