"""The town_individual_amendments build (idea 0052) on a small synthetic world.

The CGU member has the full real header (Latin-1, `;`, quoted, CRLF) with made-up values,
including the recipient and author columns the build must never read. Towns, codes and values
are all made up here. T1 and T2 (Ceará), T3 (Minas Gerais) and T5 (Rondônia) are exploration
towns (T1, T3 and T5 on one list, T2 on the other); T4 (São Paulo, in no list) is the
confirmation half.
"""

import csv
import io
import json
import random
import zipfile
from pathlib import Path

import polars as pl
import pytest

from terrain.builds import pix_landing_panel as landing
from terrain.builds import town_individual_amendments as tia
from terrain.builds.town_individual_amendments import BuildError, build
from terrain.catalog import REPO
from terrain.explore import EXPLORE_LIST, EXPLORE_LIST_NON_AMAZON
from terrain.manifest import sha256_file, write_manifest
from terrain.storage import MemoryStore

T1, T2, T3, T4, T5 = "2300101", "2300202", "3100101", "3500101", "1100101"
TOWNS = [
    (T1, "CE", "Alfa"),
    (T2, "CE", "Beta"),
    (T3, "MG", "Gama"),
    (T4, "SP", "Epsilon"),
    (T5, "RO", "Zeta"),
]
HALF = [T1, T2, T3, T5]
DERIVED = "data/derived/town_individual_amendments/"
SECRETS = ("FAVCODE-SECRET", "FAVNAME-SECRET", "AUTHCODE-SECRET", "AUTHNAME-SECRET")

PAYMENT_HEADER = [
    "Código da Emenda", "Código do Autor da Emenda", "Nome do Autor da Emenda",
    "Número da emenda", "Tipo de Emenda", "Ano/Mês", "Código do Favorecido", "Favorecido",
    "Natureza Jurídica", "Tipo Favorecido", "UF Favorecido", "Município Favorecido",
    "Valor Recebido",
]  # fmt: skip
PIX = "Emenda Individual - Transferências Especiais"
TIED = "Emenda Individual - Transferências com Finalidade Definida"
BENCH_PIX = "Emenda de Bancada - Transferências Especiais"
RELATOR = "Emenda de Relator"
MUNI = "Município"
FUND = "Fundo Público da Administração Direta Municipal"
ASSOC = "Associação Privada"
STATE = "Estado ou Distrito Federal"


def payment(kind, ym, natureza, uf, muni, value):
    return ["2020000001", "AUTHCODE-SECRET", "AUTHNAME-SECRET", "1", kind, ym, "FAVCODE-SECRET",
            "FAVNAME-SECRET", natureza, "Pessoa Jurídica", uf, muni, value]  # fmt: skip


def payments():
    return [
        payment(TIED, "2014/12", MUNI, "CE", "ALFA", "9,00"),  # before the payment months
        payment(TIED, "2015/01", MUNI, "CE", "ALFA", "100,00"),
        payment(PIX, "03/2016", MUNI, "CE", "ALFA", "1.000,50"),  # MM/YYYY; Pix before 2020
        payment(TIED, "2020/11", FUND, "CE", "ALFA", "500,00"),
        payment(TIED, "2020/12", MUNI, "CE", "ALFA", "-700,00"),  # refund: the year is below 0
        payment(PIX, "2021/05", MUNI, "CE", "ALFA", "2.000,00"),
        payment(PIX, "2021/06", ASSOC, "CE", "ALFA", "9.999,00"),  # located there, not the town
        payment(PIX, "2021/07", STATE, "CE", "ALFA", "1,00"),  # located there, not the town
        payment(TIED, "202107", ASSOC, "CE", "ALFA", "40,00"),  # YYYYMM
        payment(RELATOR, "2021/05", MUNI, "CE", "ALFA", "5.000,00"),  # not individual
        payment(BENCH_PIX, "2021/05", MUNI, "CE", "ALFA", "6.000,00"),  # a bench Pix
        payment(TIED, "202611", MUNI, "CE", "ALFA", "1,00"),  # after the payment months
        payment(TIED, "2025/12", MUNI, "CE", "BETA", "50,00"),
        payment(PIX, "2026/06", MUNI, "CE", "BETA", "300,00"),
        payment(PIX, "2026/07", MUNI, "CE", "BETA", "400,00"),  # after the payment months
        payment(PIX, "2020/03", MUNI, "MG", "GAMA", "10,00"),
        payment(PIX, "2021/05", MUNI, "SP", "EPSILON", "777,00"),  # the confirmation half
        payment(TIED, "2022/05", ASSOC, "SP", "EPSILON", "888,00"),  # the confirmation half
        payment(TIED, "2021/05", MUNI, "RO", "ZETA", "55,00"),  # every state is in
    ]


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


def put(store, prefix, name, data, dataset, tmp_path):
    path = tmp_path / f"{dataset}_{name}"
    path.write_bytes(data)
    store.create(prefix + name, data)
    return {
        "dataset": dataset,
        "stage": "build" if prefix.startswith("data/derived") else "acquire",
        "status": "created",
        "gcs_prefix": prefix,
        "created_at": "2026-12-19T00:00:00+00:00",
        "code_commit": "x",
        "sources": [],
        "files": [{"path": prefix + name, "sha256": sha256_file(path), "bytes": len(data)}],
        "notes": "",
    }


def world(tmp_path, *, zip_bytes=None, towns=None):
    tmp_path.mkdir(parents=True, exist_ok=True)
    store = MemoryStore()
    store.create(EXPLORE_LIST, f"code_ibge\n{T1}\n{T3}\n{T5}\n".encode())
    store.create(EXPLORE_LIST_NON_AMAZON, f"code_ibge\n{T2}\n".encode())
    cgu = put(store, "data/raw/cgu/amendments/2026-11-16/", "EmendasParlamentares.zip",
              zip_bytes or cgu_zip(), "cgu_amendments", tmp_path)  # fmt: skip
    munis = pl.DataFrame(towns or TOWNS, schema=["cd_ibge", "uf", "name_ibge"], orient="row")
    muni = put(store, "data/derived/municipalities/m1/", "municipalities.parquet",
               parquet(munis), "municipalities", tmp_path)  # fmt: skip
    return store, (cgu, muni)


def run(tmp_path, store, manifests, **kw):
    m = build(store, *manifests, derived_root=DERIVED, tmp_dir=tmp_path / "work",
              code_commit="abc", created_at="2026-12-19T01:00:00+00:00", **kw)  # fmt: skip
    if m["status"] == "created":
        write_manifest(m, store, tmp_path / "out.json")
    return m


def table_of(store, m):
    return pl.read_parquet(io.BytesIO(store.read_bytes(m["gcs_prefix"] + tia.OUTPUT)))


@pytest.fixture
def built(tmp_path):
    store, manifests = world(tmp_path)
    m = run(tmp_path, store, manifests)
    assert m["status"] == "created"
    return store, m, manifests


def row(frame, town, year):
    found = frame.filter((pl.col("cd_ibge") == town) & (pl.col("year") == year))
    assert found.height == 1
    return found.row(0, named=True)


# --- The towns and the halves


def test_only_exploration_towns_of_every_state(built):
    store, m, _ = built
    table = table_of(store, m)
    assert [f["path"].rsplit("/", 1)[-1] for f in m["files"]] == [tia.OUTPUT]
    assert set(table["cd_ibge"]) == set(HALF)
    assert table.columns == list(tia.SCHEMA) and table.schema == pl.Schema(tia.SCHEMA)
    assert table.height == len(HALF) * 12 and tia.YEARS == tuple(range(2015, 2027))
    assert table.rows() == table.sort("cd_ibge", "year").rows()
    assert [p for p in store.list("") if "sealed" in p] == []
    assert [p for p in store.list(DERIVED) if not p.startswith(m["gcs_prefix"])] == []
    assert m["dataset"] == "town_individual_amendments" and m["stage"] == "build"


def test_the_confirmation_half_changes_no_byte_and_no_note(tmp_path, built):
    """T4's rows, their values and T4 itself leave the output file and the notes unchanged."""
    store, m, _ = built
    base = store.read_bytes(m["gcs_prefix"] + tia.OUTPUT)
    without = [r for r in payments() if r[11] != "EPSILON"]
    changed = [*without, payment(PIX, "2022/03", MUNI, "SP", "EPSILON", "5.000.000.000,00")]
    for i, pay in enumerate((without, changed)):
        other_store, manifests = world(tmp_path / f"v{i}", zip_bytes=cgu_zip(pay))
        other = run(tmp_path / f"v{i}", other_store, manifests)
        assert other_store.read_bytes(other["gcs_prefix"] + tia.OUTPUT) == base
        year_notes = [n for n in other["notes"].split("; ") if n.startswith("paid_")]
        assert year_notes == [n for n in m["notes"].split("; ") if n.startswith("paid_")]
    assert T4 not in m["notes"] and "EPSILON" not in m["notes"].upper()
    assert "777" not in m["notes"] and "888" not in m["notes"]
    assert T4.encode("utf-8") not in base


def test_rerun_is_unchanged(tmp_path, built):
    store, m, manifests = built
    again = run(tmp_path, store, manifests)
    assert again["status"] == "unchanged" and again["gcs_prefix"] == m["gcs_prefix"]


# --- The sums


def test_sums_by_hand(built):
    store, m, _ = built
    table = table_of(store, m)
    zero = dict.fromkeys(tia.KINDS, 0.0) | {f"n_{k}": 0 for k in tia.KINDS}

    def got(town, year):
        r = row(table, town, year)
        return {k: r[k] for k in zero}

    assert got(T1, 2015) == zero | {"gov_other": 100.0, "all_other": 100.0, "n_gov_other": 1,
                                    "n_all_other": 1}  # fmt: skip
    assert got(T1, 2016) == zero | {"gov_pix": 1000.5, "all_pix": 1000.5, "n_gov_pix": 1,
                                    "n_all_pix": 1}  # fmt: skip
    # 2020: the fund and the town hall are both the town government; the refund is not floored
    assert got(T1, 2020) == zero | {"gov_other": -200.0, "all_other": -200.0, "n_gov_other": 2,
                                    "n_all_other": 2}  # fmt: skip
    # 2021: the charity and the state government are located in the town, not its government;
    # the rapporteur's and the bench's rows are not individual amendments
    assert got(T1, 2021) == zero | {
        "gov_pix": 2000.0, "all_pix": 2000.0 + 9999.0 + 1.0, "all_other": 40.0,
        "n_gov_pix": 1, "n_all_pix": 3, "n_all_other": 1,
    }  # fmt: skip
    assert got(T1, 2026) == zero and got(T1, 2014 + 5) == zero
    assert got(T2, 2025) == zero | {"gov_other": 50.0, "all_other": 50.0, "n_gov_other": 1,
                                    "n_all_other": 1}  # fmt: skip
    assert got(T2, 2026) == zero | {"gov_pix": 300.0, "all_pix": 300.0, "n_gov_pix": 1,
                                    "n_all_pix": 1}  # fmt: skip
    assert got(T3, 2020)["gov_pix"] == 10.0
    assert got(T5, 2021)["gov_other"] == 55.0
    assert table.filter(pl.col("year") < 2015).height == 0


def test_periods_flag_the_years(built):
    store, m, _ = built
    table = table_of(store, m)
    by_year = dict(table.select("year", "period").unique().iter_rows())
    assert {y for y, p in by_year.items() if p == "before_pix"} == set(range(2015, 2020))
    assert {y for y, p in by_year.items() if p == "window"} == set(range(2020, 2025))
    assert {y for y, p in by_year.items() if p == "after_window"} == {2025, 2026}
    assert [tia.period_of(y) for y in (2019, 2020, 2024, 2025)] == [
        "before_pix", "window", "window", "after_window",
    ]  # fmt: skip


def test_the_rows_are_those_of_the_landing_panel_rule(built):
    """The identification is `pix_landing_panel.payment_rows`, not a copy of it."""
    store, m, _ = built
    table = table_of(store, m)
    raw = pl.DataFrame(
        [[r[4], r[5], r[8], r[10], r[11], r[12]] for r in payments()],
        schema=["type", "ym", "natureza", "uf", "muni", "value"],
        orient="row",
    )
    munis = pl.DataFrame(TOWNS, schema=["cd_ibge", "uf", "name_ibge"], orient="row")
    located, _ = landing.payment_rows(raw, munis, HALF, max_unmatched=0.02)
    assert set(located["cd_ibge"]) <= set(HALF)
    gov = located.filter(pl.col("gov"))
    assert table["gov_pix"].sum() == pytest.approx(gov.filter(pl.col("pix"))["value"].sum())
    assert table["gov_other"].sum() == pytest.approx(gov.filter(~pl.col("pix"))["value"].sum())
    assert table["all_pix"].sum() == pytest.approx(located.filter(pl.col("pix"))["value"].sum())
    assert table.select(pl.sum_horizontal("n_all_pix", "n_all_other").sum()).item() == (
        located.height
    )
    assert tia.PAYMENT_COLUMNS is landing.PAYMENT_COLUMNS


@pytest.mark.parametrize("seed", range(5))
def test_random_rows_match_a_hand_sum(seed):
    rng = random.Random(seed)
    towns = pl.DataFrame({"cd_ibge": [T1, T2, T3], "uf": ["CE", "CE", "MG"]})
    rows = [
        (rng.choice([T1, T2]), rng.choice(landing.PAY_MONTHS), rng.random() < 0.4,
         rng.random() < 0.7, round(rng.uniform(-50, 200), 2))
        for _ in range(120)
    ]  # fmt: skip
    located = pl.DataFrame(
        rows, schema=["cd_ibge", "ym", "pix", "gov", "value"], orient="row"
    ).with_columns(pl.col("ym").cast(pl.Int64))
    table = tia.town_year_table(located, towns)
    assert table.height == 3 * 12
    tia.check_output(table, [T1, T2, T3])
    expect: dict[tuple[str, int], dict[str, float]] = {}
    for c, ym, p, g, v in rows:
        cell = expect.setdefault((c, ym // 100), dict.fromkeys(tia.KINDS, 0.0) | {"n": 0, "ng": 0})
        part = "pix" if p else "other"
        cell[f"all_{part}"] += v
        cell["n"] += 1
        if g:
            cell[f"gov_{part}"] += v
            cell["ng"] += 1
    for (c, year), cell in expect.items():
        got = row(table, c, year)
        for kind in tia.KINDS:
            assert got[kind] == pytest.approx(cell[kind])
        assert got["n_all_pix"] + got["n_all_other"] == cell["n"]
        assert got["n_gov_pix"] + got["n_gov_other"] == cell["ng"]
    third = table.filter(pl.col("cd_ibge") == T3)
    assert third.select(pl.sum_horizontal(tia.KINDS).abs().sum()).item() == 0.0
    assert len(expect) == table.filter(pl.col("n_all_pix") + pl.col("n_all_other") > 0).height


# --- The notes


def test_notes_count_exploration_towns_only(built):
    _, m, _ = built
    notes = m["notes"].split("; ")
    assert notes[0].startswith("states=all, years=2015-2026 (2026 to month 06), window=2020-2024")
    assert "towns=4, rows=48" in notes[0]
    assert "towns_per_state=CE:2,MG:1,RO:1" in notes
    year_2021 = next(n for n in notes if n.startswith("paid_2021 "))
    assert "(window)" in year_2021
    # T1's 2,000 and T5's 55; T4's 777 is not in any sum
    assert "gov_pix_brl=2000.00" in year_2021 and "gov_other_brl=55.00" in year_2021
    assert "all_pix_brl=12000.00" in year_2021 and "all_other_brl=95.00" in year_2021
    assert "n_gov_pix=1" in year_2021 and "n_all_pix=3" in year_2021
    assert next(n for n in notes if n.startswith("paid_2015 ")).startswith("paid_2015 (before_pix)")
    assert sum(n.startswith("paid_") for n in notes) == 12
    assert "unmatched_row_share=0.000000" in notes
    assert any(n.startswith("file_individual_rows_in_months=") for n in notes)
    assert "confirmation" not in m["notes"] and "other_half" not in m["notes"]


def test_the_unmatched_share_is_counted(tmp_path):
    pay = [*payments(), *[payment(TIED, "2020/01", MUNI, "CE", "NOWHERE", "1,00")] * 2]
    store, manifests = world(tmp_path, zip_bytes=cgu_zip(pay))
    m = run(tmp_path, store, manifests, max_unmatched=1.0)
    rows = int(m["notes"].split("file_individual_rows_in_months=")[1].split(",")[0])
    assert f"unmatched_row_share={2 / rows:.6f}" in m["notes"]
    assert "dropped_unmatched=2020:2" in m["notes"] and "NOWHERE" not in m["notes"]


# --- Identifiers, the catalog entry, the hash


def test_no_author_or_recipient_in_outputs_or_notes(built):
    store, m, _ = built
    blobs = [store.read_bytes(f["path"]) for f in m["files"]]
    blobs.append(m["notes"].encode("utf-8"))
    for blob in blobs:
        for secret in (*SECRETS, "Alfa", "ALFA"):
            assert secret.encode("utf-8") not in blob
    for column in tia.SCHEMA:
        assert not any(
            w in column.lower() for w in ("favorecido", "autor", "author", "cnpj", "cpf")
        )
    assert set(tia.PAYMENT_COLUMNS.values()) == {
        "Tipo de Emenda", "Ano/Mês", "Natureza Jurídica", "UF Favorecido",
        "Município Favorecido", "Valor Recebido",
    }  # fmt: skip


def test_catalog_entry_has_a_derived_path_and_no_sealed_line():
    text = (REPO / "data" / "catalog.yaml").read_text(encoding="utf-8")
    start = text.index("  - name: town_individual_amendments\n")
    rest = text[start + 1 :]
    end = rest.find("\n  - name: ")
    block = rest if end < 0 else rest[:end]
    assert "derived: data/derived/town_individual_amendments/" in block
    assert "sealed" not in block.replace("no sealed line", "")
    assert "status: planned" in block
    assert "contract: data/contracts/town_individual_amendments.md" in block
    contract = (REPO / "data" / "contracts" / "town_individual_amendments.md").read_text(
        encoding="utf-8"
    )
    assert "Exploration half only" in contract and "exactly as `pix_landing_panel`" in contract
    for column in tia.SCHEMA:
        assert f"`{column}`" in contract


def test_hash_changes_with_code_and_inputs():
    files = [{"sha256": "a"}, {"sha256": "b"}]
    base = tia.input_hash(files, ["s1", "s2"], code=["x"])
    assert tia.input_hash(list(reversed(files)), ["s1", "s2"], code=["x"]) == base
    assert tia.input_hash(files, ["s1", "s2"], code=["y"]) != base
    assert tia.input_hash([{"sha256": "a"}, {"sha256": "c"}], ["s1", "s2"], code=["x"]) != base
    assert tia.input_hash(files, ["s1", "s3"], code=["x"]) != base


def test_the_hash_covers_the_modules_it_reads():
    names = [p.name for p in tia.CODE_MODULES]
    assert len(names) == len(set(names))
    assert {
        "town_individual_amendments.py", "pix_landing_panel.py", "amendments_panel.py",
        "showtext.py", "parties.py", "explore.py", "place_outcomes.py", "cell_outcomes.py",
        "polling_place_tenure.py",
    } <= set(names)  # fmt: skip
    assert {p.name for p in landing.CODE_MODULES} <= set(names)


def test_the_hash_changes_when_an_input_changes(tmp_path):
    store, manifests = world(tmp_path / "a")
    first = run(tmp_path / "a", store, manifests)["gcs_prefix"]
    pay = [*payments(), payment(TIED, "2018/05", MUNI, "CE", "BETA", "1,00")]
    store2, manifests2 = world(tmp_path / "b", zip_bytes=cgu_zip(pay))
    assert run(tmp_path / "b", store2, manifests2)["gcs_prefix"] != first


# --- Every failing check uploads nothing


def _fails(tmp_path, match, **kw):
    store, manifests = world(tmp_path, **kw)
    with pytest.raises(BuildError, match=match):
        run(tmp_path, store, manifests)
    assert store.list(DERIVED) == []


def test_no_pix_in_the_window_uploads_nothing(tmp_path, monkeypatch):
    target = tmp_path / "profile.json"
    monkeypatch.setenv("TERRAIN_PROFILE_OUT", str(target))
    # Pix rows from 2020 exist (so the file check passes), but none to a town government in
    # 2020-2024: one to a charity, one to a town hall in 2026.
    pay = [r for r in payments() if r[4] != PIX] + [
        payment(PIX, "2021/05", ASSOC, "CE", "ALFA", "9,00"),
        payment(PIX, "2026/05", MUNI, "CE", "ALFA", "9,00"),
    ]
    _fails(tmp_path, "Pix money above 0", zip_bytes=cgu_zip(pay))
    profile = json.loads(target.read_text(encoding="utf-8"))
    assert profile["check"] == "town_amendments_pix"
    assert profile["counts"] == [[str(y), "empty", 4] for y in range(2020, 2025)]


def test_a_pix_row_is_needed_from_2020_on(tmp_path):
    pay = [r for r in payments() if r[4] != PIX] + [
        payment(PIX, "2016/05", MUNI, "CE", "ALFA", "1,00")
    ]
    _fails(tmp_path, "no individual Pix payment from 202001", zip_bytes=cgu_zip(pay))


def test_payments_ending_early_upload_nothing(tmp_path):
    pay = [r for r in payments() if r[5] not in ("202611", "2026/07", "2026/06")]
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


def test_no_exploration_town_uploads_nothing(tmp_path):
    _fails(tmp_path, "no exploration town", towns=[(T4, "SP", "Epsilon")])


def test_a_missing_input_file_uploads_nothing(tmp_path):
    store, manifests = world(tmp_path)
    broken = {**manifests[0], "files": []}
    with pytest.raises(BuildError, match="expected one file"):
        build(store, broken, manifests[1], derived_root=DERIVED, tmp_dir=tmp_path / "work")
    assert store.list(DERIVED) == []


def test_a_changed_file_stops_the_build(tmp_path):
    store, manifests = world(tmp_path)
    bad = json.loads(json.dumps(manifests[0]))
    bad["files"][0]["sha256"] = "0" * 64
    with pytest.raises(BuildError, match="sha256"):
        build(store, bad, manifests[1], derived_root=DERIVED, tmp_dir=tmp_path / "work")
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


def _good_table() -> pl.DataFrame:
    located = pl.DataFrame(
        {"cd_ibge": [T1], "ym": [202101], "pix": [True], "value": [5.0], "gov": [True]}
    )
    return tia.town_year_table(located, pl.DataFrame({"cd_ibge": [T1], "uf": ["CE"]}))


def test_output_checks_accept_a_good_table_and_refuse_each_fault():
    good = _good_table()
    tia.check_output(good, [T1])
    tia.check_pix(good)
    faults = {
        "columns differ": good.rename({"gov_pix": "pix"}),
        "appears twice": pl.concat([good, good.head(1)]),
        "rows, not": good.head(11),
        "outside the exploration towns": good.with_columns(pl.lit(T4).alias("cd_ibge")),
        "period outside": good.with_columns(pl.lit("later").alias("period")),
        "more town-government rows": good.with_columns(pl.lit(9).cast(pl.Int64).alias("n_gov_pix")),
        "below 0": good.with_columns(
            pl.lit(-1).cast(pl.Int64).alias("n_gov_other"),
            pl.lit(-1).cast(pl.Int64).alias("n_all_other"),
        ),
    }
    for match, frame in faults.items():
        with pytest.raises(BuildError, match=match):
            tia.check_output(frame, [T1])
    with pytest.raises(BuildError, match="Pix money above 0"):
        tia.check_pix(good.with_columns(pl.lit(0.0).alias("gov_pix")))


def test_the_repo_has_the_pipeline_script_and_no_forbidden_columns():
    script = (REPO / "pipeline" / "build" / "town_individual_amendments.py").read_text(
        encoding="utf-8"
    )
    assert "SystemExit" in script and "sealed" not in script
    assert 'dataset("town_individual_amendments")' in script
    assert '_load("acquire", "cgu_amendments")' in script
    assert '_load("build", "municipalities")' in script
    source = Path(tia.__file__).read_text(encoding="utf-8")
    for column in ("Código do Favorecido", "Código do Autor da Emenda"):
        assert f'"{column}"' not in source
    assert '"Favorecido"' not in source and '"Nome do Autor da Emenda"' not in source
