"""The candidate rural-assets build on a synthetic world (made-up candidacies and asset texts).

Two years (2008 and 2020), three municipalities. Every text, code and value is made up here; a
sentinel text that must never reach an output sits in every asset row.
"""

import io
import json

import polars as pl
import pytest
from test_build_mayor_incumbency_panel import csv_bytes, entry, make_zip, parquet

from terrain.builds import candidate_rural_assets as cra
from terrain.builds.candidate_rural_assets import BuildError, build
from terrain.manifest import write_manifest
from terrain.storage import MemoryStore

DERIVED = "data/derived/candidate_rural_assets/"
ASSETS = "data/raw/tse/assets/2026-12-03/"
CANDS = "data/derived/tse_candidates/c1/"
SENTINEL = "SENTINEL-TEXT-XYZ"

HEADER_2008 = [
    "DT_GERACAO", "HH_GERACAO", "ANO_ELEICAO", "CD_TIPO_ELEICAO", "NM_TIPO_ELEICAO",
    "CD_ELEICAO", "DS_ELEICAO", "DT_ELEICAO", "SG_UF", "SG_UE", "NM_UE", "SQ_CANDIDATO",
    "NR_ORDEM_CANDIDATO", "CD_TIPO_BEM_CANDIDATO", "DS_TIPO_BEM_CANDIDATO", "DS_BEM_CANDIDATO",
    "VR_BEM_CANDIDATO", "DT_ULTIMA_ATUALIZACAO", "HH_ULTIMA_ATUALIZACAO",
]  # fmt: skip
HEADER_2020 = [
    h.replace("NR_ORDEM_CANDIDATO", "NR_ORDEM_BEM_CANDIDATO")
    .replace("DT_ULTIMA_ATUALIZACAO", "DT_ULT_ATUAL_BEM_CANDIDATO")
    .replace("HH_ULTIMA_ATUALIZACAO", "HH_ULT_ATUAL_BEM_CANDIDATO")
    for h in HEADER_2008
]
HEADER = {2008: HEADER_2008, 2020: HEADER_2020}
EL = {2008: 30, 2020: 426}


def asset(year, ue, sq, code, text, value, el=None):
    row = dict.fromkeys(HEADER[year], "x")
    row.update(
        {
            "ANO_ELEICAO": str(year),
            "CD_ELEICAO": str(el or EL[year]),
            "SG_UE": ue,
            "SQ_CANDIDATO": sq,
            "CD_TIPO_BEM_CANDIDATO": str(code),
            "DS_BEM_CANDIDATO": f"{text} {SENTINEL}",
            "VR_BEM_CANDIDATO": value,
        }
    )
    return row


ASSET_ROWS = {
    2008: [
        asset(2008, "00019", "1", 99, "Fazenda Santa Rita", "800000,00"),
        asset(2008, "00019", "1", 99, "Casa na cidade", "90000,00"),
        asset(2008, "00019", "2", 99, "Apartamento", "150000,00"),
        asset(2008, "00027", "1", 99, "Sítio com gado", "100000,00"),  # sq 1 again: other town
        asset(2008, "00027", "9", 99, "Fazenda", "5,00"),  # a council candidate
    ],
    2020: [
        asset(2020, "00019", "250000000001", 14, "lote 4", "20000,00"),  # terra nua, no word
        asset(2020, "00019", "250000000001", 21, "Caminhonete da fazenda", "50000,00"),
        asset(2020, "00019", "250000000002", 13, "Terreno em Fazenda Rio Grande", "10,00"),
        asset(2020, "00019", "250000000002", 32, "Quotas da Agropecuária X Ltda", "600000,00"),
        asset(2020, "00027", "250000000003", 29, "30 vacas", "-5,00"),  # unread
        asset(2020, "00035", "250000000005", 13, "imóvel rural", "1000,00", el=571),  # suppl.
    ],
}

CAND_SCHEMA = {
    "ano_eleicao": pl.Int32,
    "cd_eleicao": pl.Int32,
    "cd_cargo": pl.Utf8,
    "sg_ue": pl.Utf8,
    "sq_candidato": pl.Utf8,
    "cd_ocupacao": pl.Utf8,
}
CANDIDATES = [
    (2008, 30, "11", "00019", "1", "257"),
    (2008, 30, "11", "00019", "2", "601"),  # agricultor: ruralist by occupation
    (2008, 30, "11", "00027", "1", "999"),
    (2008, 30, "13", "00027", "9", "601"),  # council: not in the output
    (2020, 426, "11", "00019", "250000000001", "602"),
    (2020, 426, "11", "00019", "250000000002", "257"),
    (2020, 426, "11", "00027", "250000000003", "999"),
    (2020, 426, "11", "00027", "250000000004", "999"),  # declared nothing
    (2020, 571, "11", "00035", "250000000005", "999"),
]


def stage(store, *, asset_rows=None, candidates=None):
    files = []
    for year in (2008, 2020):
        rows = (asset_rows or ASSET_ROWS)[year]
        body = csv_bytes(HEADER[year], [[r[h] for h in HEADER[year]] for r in rows])
        blob = make_zip(
            {
                f"bem_candidato_{year}_BRASIL.csv": body,
                f"bem_candidato_{year}_RO.csv": b"never read",
                "leiame.pdf": b"%PDF",
            }
        )
        path = f"{ASSETS}bem_candidato_{year}.zip"
        store.create(path, blob)
        files.append(entry(path, blob))
    frame = pl.DataFrame(candidates or CANDIDATES, schema=CAND_SCHEMA, orient="row")
    cblob = parquet(frame)
    store.create(CANDS + "candidates.parquet", cblob)
    return (
        {"dataset": "tse_assets", "gcs_prefix": ASSETS, "files": files},
        {
            "dataset": "tse_candidates",
            "gcs_prefix": CANDS,
            "files": [entry(CANDS + "candidates.parquet", cblob)],
        },
    )


def run(store, manifests, tmp_path, **kwargs):
    options = {"years": (2008, 2020), "max_unread": 0.5, "min_declaring": 0.5}
    options.update(kwargs)
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    return build(
        store,
        *manifests,
        derived_root=DERIVED,
        tmp_dir=work,
        code_commit="abc",
        created_at="2026-12-03T00:00:00+00:00",
        **options,
    )


@pytest.fixture
def built(tmp_path):
    store = MemoryStore()
    manifest = run(store, stage(store), tmp_path)
    table = pl.read_parquet(io.BytesIO(store.read_bytes(manifest["files"][0]["path"])))
    return store, manifest, table


def one(table, year, ue, sq):
    found = table.filter(
        (pl.col("ano_eleicao") == year) & (pl.col("sg_ue") == ue) & (pl.col("sq_candidato") == sq)
    )
    assert found.height == 1
    return found.to_dicts()[0]


def test_one_row_per_mayoral_candidacy_with_the_contract_schema(built):
    _, manifest, table = built
    assert manifest["status"] == "created"
    assert table.schema == pl.Schema(cra.SCHEMA)
    assert table.height == 8  # the council candidate is left out
    assert manifest["files"][0]["path"].startswith(DERIVED)


def test_2008_rests_on_words_and_keys_include_the_municipality(built):
    _, _, table = built
    first = one(table, 2008, "00019", "1")
    assert (first["n_items"], first["n_rural"], first["rural"]) == (2, 1, True)
    assert first["rural_value"] == pytest.approx(800000.0)
    assert first["cms_ruralist"]  # fazenda above R$ 500,000
    other = one(table, 2008, "00027", "1")  # the same sq in another municipality
    assert (other["n_items"], other["rural"], other["cms_ruralist"]) == (1, True, False)
    farmer = one(table, 2008, "00019", "2")
    assert (farmer["rural"], farmer["farm_occupation"], farmer["cms_ruralist"]) == (
        False,
        True,
        True,
    )


def test_2020_terra_nua_types_and_false_matches(built):
    _, _, table = built
    a = one(table, 2020, "00019", "250000000001")
    assert (a["n_items"], a["n_rural"], a["n_terra_nua"], a["n_rural_keyword"]) == (2, 1, 1, 0)
    assert a["rural_value"] == pytest.approx(20000.0)  # the truck is not rural
    b = one(table, 2020, "00019", "250000000002")
    assert (b["rural"], b["n_rural"]) == (False, 0)  # a city name; quotas never count
    # their rule counts quotas, and has no place-name exclusions ("Fazenda Rio Grande")
    assert b["cms_value"] == pytest.approx(600010.0)
    assert b["cms_ruralist"]
    c = one(table, 2020, "00027", "250000000003")
    assert (c["rural"], c["n_value_unread"], c["rural_value"]) == (True, 1, 0.0)
    d = one(table, 2020, "00027", "250000000004")
    assert (d["n_items"], d["rural"], d["rural_value"]) == (0, False, 0.0)
    e = one(table, 2020, "00035", "250000000005")  # a supplementary election
    assert (e["cd_eleicao"], e["rural"]) == (571, True)


def test_no_text_reaches_the_output_or_the_notes(built):
    store, manifest, table = built
    blob = store.read_bytes(manifest["files"][0]["path"])
    assert SENTINEL.encode() not in blob
    assert b"Fazenda" not in blob and b"FAZENDA" not in blob
    assert SENTINEL not in manifest["notes"]
    assert set(table.columns) == set(cra.SCHEMA)


def test_notes_hold_counts_per_year(built):
    _, manifest, _ = built
    notes = manifest["notes"]
    assert "Y2008: mayoral_candidacies=3, declaring=3, items=4" in notes
    assert "Y2020: mayoral_candidacies=5, declaring=4, items=6, value_unread=1, rural=3" in notes
    assert "occupations=234:0,601:1,602:0,606:0" in notes


def test_second_run_is_unchanged(tmp_path):
    store = MemoryStore()
    manifests = stage(store)
    first = run(store, manifests, tmp_path)
    write_manifest(first, store, tmp_path / "m.json")
    second = run(store, manifests, tmp_path)
    assert second["status"] == "unchanged"
    assert second["gcs_prefix"] == first["gcs_prefix"]


def test_unread_values_above_the_share_stop(tmp_path):
    store = MemoryStore()
    with pytest.raises(BuildError, match="2020: 1 of 6 mayoral asset values"):
        run(store, stage(store), tmp_path, max_unread=0.01)
    assert not store.list(DERIVED)


def test_too_few_declaring_candidacies_stop(tmp_path):
    store = MemoryStore()
    with pytest.raises(BuildError, match="2020: 4 of 5 mayoral candidacies have an asset row"):
        run(store, stage(store), tmp_path, min_declaring=0.9)
    assert not store.list(DERIVED)


def test_no_farming_occupation_stops(tmp_path):
    store = MemoryStore()
    plain = [(*c[:5], "999") for c in CANDIDATES]
    with pytest.raises(BuildError, match="2008: no mayoral candidacy has occupation"):
        run(store, stage(store, candidates=plain), tmp_path)


def test_a_missing_column_names_the_role(tmp_path):
    with pytest.raises(BuildError, match="lacks columns for \\['value'\\]"):
        cra.map_columns([h for h in HEADER_2020 if h != "VR_BEM_CANDIDATO"])


def test_manifest_lists_its_inputs(built):
    _, manifest, _ = built
    assert manifest["inputs"] == [ASSETS + "_MANIFEST.json", CANDS + "_MANIFEST.json"]
    json.dumps(manifest)
