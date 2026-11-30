"""The mayoral finance panel on the incumbency panel's synthetic world (2016 and 2020).

The world is `test_build_mayor_incumbency_panel`'s: R1 and C1 are in the exploration half, the
rest go to sealed. Its incumbency panel is built first, here, and read as this build's input.
Receipts are made up here, with sentinel donor and candidate identifiers in the columns the
build must never read.
"""

import io
import re
import zipfile

import polars as pl
import pytest
import test_build_mayor_incumbency_panel as world

from terrain.builds import mayor_finance_panel as fp
from terrain.builds import mayor_incumbency_panel as mpi
from terrain.builds.mayor_finance_panel import BuildError, build
from terrain.manifest import write_manifest
from terrain.storage import MemoryStore

R1, R2, R3, C1, C2, C3 = world.R1, world.R2, world.R3, world.C1, world.C2, world.C3
TSE = world.TSE
DERIVED = "data/derived/mayor_finance_panel/"
SEALED = "sealed/outcomes/mayor_finance_panel/"
FINANCE_PREFIX = "data/raw/tse/campaign_finance/2026-11-30/"

# The receipts header of 2020 and 2024 (60 columns, checked on 2026-11-30).
HEADER = [
    "DT_GERACAO", "HH_GERACAO", "AA_ELEICAO", "CD_TIPO_ELEICAO", "NM_TIPO_ELEICAO",
    "CD_ELEICAO", "DS_ELEICAO", "DT_ELEICAO", "ST_TURNO", "TP_PRESTACAO_CONTAS",
    "DT_PRESTACAO_CONTAS", "SQ_PRESTADOR_CONTAS", "SG_UF", "SG_UE", "NM_UE",
    "NR_CNPJ_PRESTADOR_CONTA", "CD_CARGO", "DS_CARGO", "SQ_CANDIDATO", "NR_CANDIDATO",
    "NM_CANDIDATO", "NR_CPF_CANDIDATO", "NR_CPF_VICE_CANDIDATO", "NR_PARTIDO", "SG_PARTIDO",
    "NM_PARTIDO", "CD_FONTE_RECEITA", "DS_FONTE_RECEITA", "CD_ORIGEM_RECEITA",
    "DS_ORIGEM_RECEITA", "CD_NATUREZA_RECEITA", "DS_NATUREZA_RECEITA", "CD_ESPECIE_RECEITA",
    "DS_ESPECIE_RECEITA", "CD_CNAE_DOADOR", "DS_CNAE_DOADOR", "NR_CPF_CNPJ_DOADOR", "NM_DOADOR",
    "NM_DOADOR_RFB", "CD_ESFERA_PARTIDARIA_DOADOR", "DS_ESFERA_PARTIDARIA_DOADOR",
    "SG_UF_DOADOR", "CD_MUNICIPIO_DOADOR", "NM_MUNICIPIO_DOADOR", "SQ_CANDIDATO_DOADOR",
    "NR_CANDIDATO_DOADOR", "CD_CARGO_CANDIDATO_DOADOR", "DS_CARGO_CANDIDATO_DOADOR",
    "NR_PARTIDO_DOADOR", "SG_PARTIDO_DOADOR", "NM_PARTIDO_DOADOR", "NR_RECIBO_DOACAO",
    "NR_DOCUMENTO_DOACAO", "SQ_RECEITA", "DT_RECEITA", "DS_RECEITA", "VR_RECEITA",
    "DS_NATUREZA_RECURSO_ESTIMAVEL", "DS_GENERO", "DS_COR_RACA",
]  # fmt: skip
# Made-up identifiers in the columns the build never reads; none may reach an output.
DONOR = "98765432000155"  # 14 digits, like a CNPJ
SENTINELS = {
    "NR_CPF_CNPJ_DOADOR": DONOR,
    "NM_DOADOR": "SENTINEL DONOR NAME",
    "NM_DOADOR_RFB": "SENTINEL DONOR RFB",
    "NM_CANDIDATO": "SENTINEL CANDIDATE",
    "NR_CPF_CANDIDATO": "11122233344",
    "NR_CPF_VICE_CANDIDATO": "55566677788",
    "NR_CNPJ_PRESTADOR_CONTA": "12345678000199",
    "NR_RECIBO_DOACAO": "SENTINEL-RECEIPT",
    "NR_DOCUMENTO_DOACAO": "SENTINEL-DOCUMENT",
}
SOURCE = {
    "fefc": ("2", "FUNDO ESPECIAL"),
    "fund": ("0", "FUNDO PARTIDARIO"),
    "other": ("1", "OUTROS RECURSOS"),
    "none": ("-1", "#NULO"),
}


def receipt(year, muni, sq, source, value, *, cargo="11", turn="1", kind="FINAL", **extra):
    code, label = SOURCE[source]
    row = {name: "x" for name in HEADER}
    row.update(SENTINELS)
    row.update(
        {
            "AA_ELEICAO": str(year),
            "ST_TURNO": turn,
            "TP_PRESTACAO_CONTAS": kind,
            "SG_UE": TSE[muni],
            "CD_CARGO": cargo,
            "SQ_CANDIDATO": sq,
            "CD_FONTE_RECEITA": code,
            "DS_FONTE_RECEITA": label,
            "VR_RECEITA": value,
            "SQ_RECEITA": "-1" if source == "none" else "123",
        }
    )
    row.update(extra)
    return row


# Outcome 2020 (cohort 2016) and outcome 2024 (cohort 2020). sq as in the world's files.
RECEIPTS = {
    2020: [
        receipt(2020, R1, "n1", "fefc", "1000,00"),
        receipt(2020, R1, "n1", "other", "500,00", turn="2"),  # every round counts
        receipt(2020, R1, "n1", "other", "77,00", cargo="13"),  # council: not read
        receipt(2020, R1, "n2", "none", "0,00"),  # accounts without a receipt
        receipt(2020, R2, "n3", "fund", "200,00", kind="PARCIAL"),
        # n4 has no accounts at all
        receipt(2020, R3, "o1", "other", "300,00"),
        receipt(2020, R3, "o2", "fefc", "1.234,50"),
        receipt(2020, C1, "p1", "fefc", "50,00"),
        receipt(2020, C1, "p2", "other", "10,00"),
        receipt(2020, C3, "q1", "other", "5,00"),
        receipt(2020, C1, "zz9", "other", "8,00"),  # a supplementary election's candidacy
    ],
    2024: [
        receipt(2024, R1, "s1", "fefc", "700,00"),
        receipt(2024, R1, "s2", "other", "20,00"),
        receipt(2024, R2, "t1", "fefc", "30,00"),
        receipt(2024, R2, "t1", "fund", "10,00"),
        # t2 has no accounts
        receipt(2024, R3, "u1", "other", "40,00"),
        receipt(2024, R3, "u2", "none", "0,00"),
        receipt(2024, C1, "r1", "fefc", "99,00"),
        receipt(2024, C1, "r2", "other", "1,00"),
    ],
}


def receipts_zip(year, data, header=HEADER):
    body = world.csv_bytes(header, [[r.get(h, "") for h in header] for r in data])
    return world.make_zip(
        {
            f"receitas_candidatos_{year}_BRASIL.csv": body,
            f"receitas_candidatos_{year}_AC.csv": b"garbage",
            f"despesas_pagas_candidatos_{year}_BRASIL.csv": b"garbage",
        }
    )


def stage_finance(store, receipts=None, header=HEADER):
    files = []
    for year, data in (receipts or RECEIPTS).items():
        blob = receipts_zip(year, data, header)
        path = f"{FINANCE_PREFIX}prestacao_de_contas_eleitorais_candidatos_{year}.zip"
        store.create(path, blob)
        files.append(world.entry(path, blob))
    return {"dataset": "tse_campaign_finance", "gcs_prefix": FINANCE_PREFIX, "files": files}


def stage(tmp_path, receipts=None, header=HEADER):
    """The world's inputs, its incumbency panel (built here) and the receipts zips."""
    store = MemoryStore()
    manifests = world.stage(store)
    panel = world.run(store, manifests, tmp_path / "panel")
    results, candidates, parties = manifests[0], manifests[1], manifests[2]
    finance = stage_finance(store, receipts, header)
    return store, [results, candidates, parties, panel, finance]


def run(store, inputs, tmp_path, **kwargs):
    tmp = tmp_path / "work"
    tmp.mkdir(parents=True, exist_ok=True)
    options = {"min_coverage": 0.5}
    options.update(kwargs)
    return build(
        store,
        *inputs,
        derived_root=DERIVED,
        sealed_root=SEALED,
        tmp_dir=tmp,
        code_commit="abc",
        created_at="2026-11-30T00:00:00+00:00",
        **options,
    )


@pytest.fixture
def built(tmp_path):
    store, inputs = stage(tmp_path)
    manifest = run(store, inputs, tmp_path)
    return store, manifest, inputs


def whole(store, manifest, election):
    name = fp.output_name(election)
    paths = [f["path"] for f in manifest["files"] + manifest["sealed_files"]]
    return pl.concat([world.read(store, p) for p in paths if p.endswith("/" + name)])


def row(table, cd_ibge, party):
    found = table.filter((pl.col("cd_ibge") == cd_ibge) & (pl.col("party") == party))
    assert found.height == 1
    return found.to_dicts()[0]


# --- The rows


def test_exactly_the_incumbency_panels_rows_and_the_contract_schema(built):
    store, manifest, inputs = built
    panel_manifest = inputs[3]
    for e in (2016, 2020):
        table = whole(store, manifest, e)
        assert table.schema == pl.Schema(fp.SCHEMA)
        panel = world.whole(store, panel_manifest, e)
        assert (
            table.select("cd_ibge", "party")
            .sort(["cd_ibge", "party"])
            .equals(panel.select("cd_ibge", "party").sort(["cd_ibge", "party"]))
        )
        assert table["election"].unique().to_list() == [e]


def test_exploration_half_in_derived_and_the_rest_only_in_sealed(built):
    store, manifest, _ = built
    derived = [f["path"] for f in manifest["files"]]
    sealed = [f["path"] for f in manifest["sealed_files"]]
    assert all(p.startswith(DERIVED) for p in derived)
    assert all(p.startswith(SEALED) for p in sealed)
    assert any(p.endswith("/coverage.parquet") for p in derived)
    assert not any(p.endswith("/coverage.parquet") for p in sealed)
    for e in (2016, 2020):
        name = "/" + fp.output_name(e)
        half = world.read(store, next(p for p in derived if p.endswith(name)))
        rest = world.read(store, next(p for p in sealed if p.endswith(name)))
        assert set(half["cd_ibge"]) <= {R1, C1}
        assert not set(rest["cd_ibge"]) & {R1, C1}


# --- The money


def test_the_partys_and_the_finalists_money_at_e_plus_4(built):
    store, manifest, _ = built
    t16 = whole(store, manifest, 2016)
    r = row(t16, R1, "10")  # the party ran in 2020 (n1); the finalist (A) did not
    assert r["party_total_next"] == pytest.approx(1500.0)  # both rounds; council left out
    assert r["party_fefc_next"] == pytest.approx(1000.0)
    assert r["party_fund_next"] == 0.0
    assert r["party_other_next"] == pytest.approx(500.0)
    assert r["party_has_accounts_next"] is True
    assert r["fin_total_next"] is None and r["fin_has_accounts_next"] is None
    r = row(t16, R1, "20")  # n2 is the same person (B): accounts with no receipt
    assert r["party_total_next"] == 0.0 and r["party_has_accounts_next"] is True
    assert r["fin_total_next"] == 0.0 and r["fin_has_accounts_next"] is True
    r = row(t16, R2, "20")  # a partial account counts like a final one
    assert r["party_fund_next"] == pytest.approx(200.0)
    r = row(t16, R3, "30")  # a thousands separator
    assert r["party_fefc_next"] == pytest.approx(1234.5)


def test_mergers_and_federations_carry_the_party_forward(built):
    store, manifest, _ = built
    t16, t20 = whole(store, manifest, 2016), whole(store, manifest, 2020)
    assert row(t16, R3, "31")["party_other_next"] == pytest.approx(300.0)  # PHS -> Podemos
    r = row(t20, C1, "25")  # DEM -> União Brasil (44) in 2024; the finalist (E) is r1 too
    assert r["party_fefc_next"] == pytest.approx(99.0)
    assert r["fin_fefc_next"] == pytest.approx(99.0)
    r = row(t20, C1, "13")  # 13 is in a federation with 65 in 2024
    assert r["party_other_next"] == pytest.approx(1.0)
    r = row(t20, R1, "10")  # the finalist (C) ran again in 2024 for the party
    assert r["party_fefc_next"] == r["fin_fefc_next"] == pytest.approx(700.0)


def test_null_where_no_candidacy_and_zero_where_no_accounts(built):
    store, manifest, _ = built
    t16, t20 = whole(store, manifest, 2016), whole(store, manifest, 2020)
    r = row(t16, C2, "20")  # no election in C2 in 2020
    assert all(r[c] is None for c in fp.SCHEMA if c.endswith("_next"))
    r = row(t16, C1, "30")  # the party did not run in C1 in 2020
    assert r["party_total_next"] is None and r["party_has_accounts_next"] is None
    r = row(t20, R2, "10")  # t2 ran in 2024 with no accounts
    assert r["party_total_next"] == 0.0 and r["party_has_accounts_next"] is False
    for t in (t16, t20):
        for c in ("party", "fin"):
            parts = sum(t[f"{c}_{k}_next"].fill_null(0.0) for k in ("fefc", "fund", "other"))
            assert ((parts - t[f"{c}_total_next"].fill_null(0.0)).abs() < 1e-9).all()


def test_coverage_and_notes(built):
    store, manifest, _ = built
    path = next(f["path"] for f in manifest["files"] if f["path"].endswith("/coverage.parquet"))
    cov = world.read(store, path)
    assert cov.schema == pl.Schema(fp.COVERAGE_SCHEMA)
    by_year = {r["year"]: r for r in cov.to_dicts()}
    # 2020: ten candidacies with votes (q2 has no party), eight with accounts
    assert (by_year[2020]["candidacies"], by_year[2020]["with_accounts"]) == (10, 8)
    assert (by_year[2024]["candidacies"], by_year[2024]["with_accounts"]) == (8, 7)
    notes = manifest["notes"]
    assert "Y2020: mayoral_receipt_rows=10, round2_rows=1, no_receipt_rows=1" in notes
    assert "accounts_without_a_candidacy_with_votes=1" in notes  # the supplementary one
    assert "candidacies_by_accounts_type=FINAL:8,PARCIAL:1" in notes
    assert "E2016: rows=4, rows_both_halves=10" in notes


def test_a_second_run_is_unchanged(built, tmp_path):
    store, manifest, inputs = built
    write_manifest(manifest, store, tmp_path / "manifest.json")
    again = run(store, inputs, tmp_path / "again")
    assert again["status"] == "unchanged"
    assert again["gcs_prefix"] == manifest["gcs_prefix"]


def test_code_modules_are_this_file_and_the_incumbency_panels():
    assert fp.CODE_MODULES[0].name == "mayor_finance_panel.py"
    assert set(mpi.CODE_MODULES) <= set(fp.CODE_MODULES)


def test_a_code_change_in_any_module_changes_the_path():
    files = [{"sha256": "a"}]
    base = fp.input_hash(files, ["s"], code=fp.code_sources())
    for i in range(len(fp.CODE_MODULES)):
        code = fp.code_sources()
        code[i] += "\n# changed"
        assert fp.input_hash(files, ["s"], code=code) != base


# --- Personal identifiers


def test_the_column_table_reads_no_identifier_column():
    read = [name for names in fp.COLUMNS.values() for name in names]
    for name in read:
        assert not re.search(r"CPF|CNPJ|TITULO|NM_|RECIBO|DOCUMENTO", name, re.IGNORECASE)
    for name in SENTINELS:
        assert name not in read


def test_a_table_that_maps_an_identifier_column_stops():
    columns = {**fp.COLUMNS, "value": ("NR_CPF_CNPJ_DOADOR",)}
    with pytest.raises(BuildError, match="identifier column"):
        fp.map_columns(HEADER, columns)


def test_no_identifier_in_any_output_or_note(built):
    store, manifest, _ = built
    blobs = [store.read_bytes(f["path"]) for f in manifest["files"] + manifest["sealed_files"]]
    text = manifest["notes"] + "".join(pl.read_parquet(io.BytesIO(b)).write_csv() for b in blobs)
    for value in (*SENTINELS.values(), *world.CPFS):
        assert value not in text


# --- Stops


def stops(tmp_path, receipts=None, header=HEADER, **kwargs):
    store, inputs = stage(tmp_path, receipts, header)
    before = set(store.list(""))
    with pytest.raises(BuildError) as err:
        run(store, inputs, tmp_path, **kwargs)
    assert set(store.list("")) == before  # nothing uploaded
    message = str(err.value)
    for value in (*SENTINELS.values(), *world.CPFS):
        assert value not in message
    return message


def with_2020(*extra):
    return {2020: [*RECEIPTS[2020], *extra], 2024: RECEIPTS[2024]}


def test_stop_on_a_missing_column_lists_the_columns_found(tmp_path):
    header = [h for h in HEADER if h != "CD_FONTE_RECEITA"] + ["CD_FONTE"]
    message = stops(tmp_path, header=header)
    assert "source_code" in message and "CD_FONTE" in message and "VR_RECEITA" in message


def test_stop_on_an_unreadable_value(tmp_path):
    message = stops(tmp_path, with_2020(receipt(2020, R1, "n1", "other", "abc")))
    assert "cannot be read" in message


def test_stop_on_an_unknown_source(tmp_path):
    odd = receipt(2020, R1, "n1", "other", "1,00", CD_FONTE_RECEITA="7")
    assert "7/OUTROS RECURSOS: 1 rows" in stops(tmp_path, with_2020(odd))


def test_stop_on_a_negative_total(tmp_path):
    message = stops(tmp_path, with_2020(receipt(2020, R1, "n1", "fefc", "-5000,00")))
    assert "below 0" in message


def test_stop_when_sources_do_not_add_up(tmp_path):
    message = stops(tmp_path, with_2020(receipt(2020, R1, "n2", "none", "3,00")))
    assert "do not add" in message


def test_stop_on_low_coverage(tmp_path):
    assert "below 90%" in stops(tmp_path, min_coverage=0.9)


def test_stop_when_the_rows_are_not_the_panels(tmp_path):
    store, inputs = stage(tmp_path)
    panel = dict(inputs[3])
    panel["notes"] = re.sub(r"(E2016: [^;]*races_both_halves=)\d+", r"\g<1>99", panel["notes"])
    with pytest.raises(BuildError, match="not the incumbency panel's"):
        run(store, [*inputs[:3], panel, inputs[4]], tmp_path)


def test_stop_when_a_zip_lacks_its_receipts_member(tmp_path):
    store, inputs = stage(tmp_path)
    blob = world.make_zip({"leiame.pdf": b"x"})
    other = f"{FINANCE_PREFIX}other/prestacao_de_contas_eleitorais_candidatos_2024.zip"
    store.create(other, blob)
    finance = dict(inputs[4])
    finance["files"] = [inputs[4]["files"][0], world.entry(other, blob)]
    with pytest.raises(BuildError, match="no member"):
        run(store, [*inputs[:4], finance], tmp_path)


@pytest.mark.parametrize("number", ["11122233344", "711122233344", DONOR])
def test_stop_on_an_11_12_or_14_digit_text(built, number):
    store, manifest, _ = built
    table = whole(store, manifest, 2016).with_columns(pl.lit(number).alias("party"))
    with pytest.raises(BuildError, match="digit number"):
        fp.check_table(2016, table)


def test_parse_reads_a_decimal_comma_with_or_without_thousands():
    raw = pl.DataFrame(
        {
            "year": ["2020"] * 3,
            "round": ["1"] * 3,
            "accounts_type": ["FINAL"] * 3,
            "unit": ["00019"] * 3,
            "office": ["11"] * 3,
            "candidacy": ["n1"] * 3,
            "source_code": ["1"] * 3,
            "source_label": ["OUTROS RECURSOS"] * 3,
            "value": ["1.234,56", "7,5", "10"],
        }
    )
    rows, _ = fp.parse_receipts(raw, 2020)
    assert rows["reais"].to_list() == pytest.approx([1234.56, 7.5, 10.0])


def test_the_member_is_read_as_latin_1(tmp_path):
    row_ = receipt(2020, R1, "n1", "other", "1,00", TP_PRESTACAO_CONTAS="RELATÓRIO FINANCEIRO")
    blob = receipts_zip(2020, [row_])
    path = tmp_path / "z.zip"
    path.write_bytes(blob)
    with zipfile.ZipFile(path) as zf:
        assert "RELAT\xd3RIO".encode("latin-1") in zf.read("receitas_candidatos_2020_BRASIL.csv")
    frame = fp.read_receipts(path, tmp_path, 2020)
    assert frame.columns == list(fp.COLUMNS)
    assert frame["accounts_type"].to_list() == ["RELATÓRIO FINANCEIRO"]
