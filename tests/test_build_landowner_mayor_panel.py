"""The landowner mayor panel on the incumbency panel's synthetic world (2016, 2020 and 2024).

The world is `test_build_mayor_incumbency_panel`'s: R1 and C1 are in the exploration half, the
rest go to sealed. Its incumbency panel is built first, here, and read as this build's input.
Rural-asset flags, farm areas and the Tesouro transfer files are made up here; every amount is
synthetic.
"""

import json
import math

import polars as pl
import pytest
import test_build_mayor_incumbency_panel as world

from terrain import itr
from terrain.builds import landowner_mayor_panel as lp
from terrain.builds.landowner_mayor_panel import BuildError, build
from terrain.manifest import write_manifest
from terrain.storage import MemoryStore

R1, R2, R3, C1, C2, C3 = world.R1, world.R2, world.R3, world.C1, world.C2, world.C3
TSE, EL = world.TSE, world.EL
DERIVED = "data/derived/landowner_mayor_panel/"
SEALED = "sealed/outcomes/landowner_mayor_panel/"
ASSETS = "data/derived/candidate_rural_assets/a1/"
MUNIS = "data/derived/municipalities/m2/"
FARM = "data/raw/ibge/farm_area_2017/2026-12-03/"
TESOURO = "data/raw/tesouro/transfers/all/2026-12-03/"
YEARS = (2011, 2025)

# --- Rural-asset flags (candidate_rural_assets' columns): (year, muni, sq, items, rural, cms)
ASSET_ROWS = [
    (2016, R1, "m1", 3, True, False),
    (2016, R1, "m2", 1, False, False),
    (2016, R1, "m3", 0, False, False),
    (2016, R2, "m4", 2, False, False),
    (2016, R2, "m6", 2, False, False),
    (2016, R2, "m5", 1, True, True),  # third: not a finalist
    (2016, R3, "m7", 1, True, False),
    (2016, R3, "m8", 4, True, True),
    (2016, C1, "m9", 0, False, True),  # farming occupation: CMS rule only
    (2016, C1, "m10", 2, True, False),
    # C2's m11 is missing from the table; m12 is there
    (2016, C2, "m12", 1, False, False),
    (2020, R1, "n1", 2, False, False),
    (2020, R1, "n2", 1, True, True),
    (2020, R2, "n3", 1, False, False),
    (2020, R2, "n4", 1, False, False),
    (2020, R3, "o1", 1, True, False),
    (2020, R3, "o2", 1, False, False),
    (2020, C1, "p1", 1, False, False),
    (2020, C1, "p2", 1, True, False),
    (2024, R1, "s1", 1, False, False),
    (2024, R1, "s2", 1, True, False),
    (2024, R2, "t1", 1, False, False),
    (2024, R2, "t2", 1, False, False),
    (2024, R3, "u1", 1, False, False),
    (2024, R3, "u2", 1, False, False),
    (2024, C1, "r1", 1, False, False),
    (2024, C1, "r2", 1, False, False),
]
ASSET_SCHEMA = {
    "ano_eleicao": pl.Int64,
    "cd_eleicao": pl.Int64,
    "sg_ue": pl.Utf8,
    "sq_candidato": pl.Utf8,
    "n_items": pl.Int64,
    "rural": pl.Boolean,
    "cms_ruralist": pl.Boolean,
}


def asset_table(rows=None):
    data = [(y, EL[y], TSE[m], sq, n, r, c) for y, m, sq, n, r, c in (rows or ASSET_ROWS)]
    # the same unit and sq in a supplementary election: a different candidacy, never read
    data.append((2016, 150, TSE[R3], "m7", 9, False, False))
    # R1's rural 2020 finalist's key again under the run-off code, with other rows (as in the
    # real 2008 table, run 47218688726): the row under the main code is the one read
    data.append((2020, EL[2020] + 1, TSE[R1], "n2", 0, False, False))
    return pl.DataFrame(data, schema=ASSET_SCHEMA, orient="row")


def municipalities():
    data = [
        (R1, TSE[R1], "RO", "Alta Floresta d'Oeste", "ALTA FLORESTA D'OESTE"),
        (R2, TSE[R2], "RO", "Ariquemes", "ARIQUEMES"),
        (R3, TSE[R3], "RO", "Cabixi", "CABIXI"),
        (C1, TSE[C1], "AC", "Acrelândia", "ACRELÂNDIA"),
        (C2, TSE[C2], "AC", "Assis Brasil", "ASSIS BRASIL DO ACRE"),  # TSE name differs
        (C3, TSE[C3], "AC", "Brasiléia", "BRASILÉIA"),
    ]
    schema = ["cd_ibge", "cd_tse", "uf", "name_ibge", "name_tse"]
    return pl.DataFrame(data, schema=schema, orient="row")


# --- Farm area (SIDRA's JSON)
AREA = {R1: "100", R2: "200", R3: "50", C1: "60", C2: "X", C3: "70"}


def farm_json(area=None):
    head = {"D1C": "Município (Código)", "D2C": "Variável (Código)", "V": "Valor"}
    rows = [head]
    for code, ha in (area or AREA).items():
        rows.append({"D1C": code, "D2C": "184", "V": ha, "MN": "Hectares"})
        rows.append({"D1C": code, "D2C": "183", "V": "10", "MN": "Unidades"})
    return json.dumps(rows).encode("utf-8")


# --- Tesouro files: yearly ITR per municipality (made up), spread over the months


def itr_of(town, year):
    if town == "R1":
        return 2400.0 if year >= 2018 else 1200.0  # doubles in 2018 and stays: agreement
    if town == "R2":
        return 1200.0
    if town == "R3":
        return 0.0
    if town == "C1":
        return 1800.0 if year == 2014 else 600.0  # a one-year spike: no agreement
    if town == "C2":
        return 1200.0
    raise KeyError(town)


# (uf, name as the Tesouro writes it, town key); C3 is in no file; a ghost has no IBGE code
TOWNS = [
    ("RO", "ALTA FLORESTA DOESTE", "R1"),  # matched with the spaces removed
    ("RO", "Ariquemes", "R2"),
    ("RO", "Cabixi", "R3"),
    ("AC", "Acrelândia", "C1"),
    ("AC", "Assis Brasil do Acre", "C2"),  # only the TSE name fits
    ("AC", "Cidade Fantasma", None),
]
HEADER = [
    "Município", "UF", "ANO", "Mês", "1º Decêndio", "2º Decêndio", "3º Decêndio",
    "Item transferência", "Transferência",
]  # fmt: skip


def month_rows(year, month, *, sub=True, comma=False, pad=True, scale=1.0):
    out = []
    for uf, name, town in TOWNS:
        mm = f"{month:02d}" if pad else str(month)
        fpm = [name, uf, str(year), mm, "5.00", "5.00", "5.00", "FPM", "FPM"]
        out.append(fpm if sub else fpm[:-1])
        if town is None:
            continue
        v = itr_of(town, year) / 12 * scale
        # January carries an AJUSTE FUNDEB row (as the real 2020-01 file does): the month's
        # gross ITR is still v only if every ITR row is summed
        parts = [("ITR", v * 0.8), ("FUNDEB", v * 0.2)]
        if month == 1:
            parts = [("ITR", v * 0.8), ("FUNDEB", v * 0.25), ("AJUSTE FUNDEB", -v * 0.05)]
        for label, d3 in parts:
            text = f"{d3:.4f}".replace(".", ",") if comma else f"{d3:.4f}"
            empty = "-" if comma else ""  # the 2021-08 file writes "-" for an empty column
            row = [name, uf, str(year), mm, "0", empty, text, "ITR", label]
            out.append(row if sub else row[:-1])
    return out


def tesouro_csv(months, *, sub=True, comma=False, year_col="ANO", pad=True, scale=1.0):
    header = [year_col if h == "ANO" else h for h in HEADER]
    if not sub:
        header = header[:-1]
    lines = [";".join(header) + ";"]
    for y, m in months:
        for row in month_rows(y, m, sub=sub, comma=comma, pad=pad, scale=scale):
            lines.append(";".join(row) + ";")
    return ("\r\n".join(lines) + "\r\n").encode("latin-1")


def all_months(year, skip=()):
    return [(year, m) for m in range(1, 13) if m not in skip]


def tesouro_files(*, drop=None, conflict=False, bad_sub=False):
    files = {}
    for y in range(2011, 2026):
        # 2018-05 and 2021-08 come in their own files below; 2022-10 is in none (as in the
        # real source), so 2022 is an unknown year
        skip = {2018: (5,), 2021: (8,), 2022: (10,)}.get(y, ())
        months = [ym for ym in all_months(y, skip) if ym != drop]
        files[f"Transferencia_Municipios_{y}_aaaa.csv"] = tesouro_csv(months)
    files["Transferencia_Mensal_Municipios_201805_bbbb.csv"] = tesouro_csv([(2018, 5)], sub=False)
    files["Transferencia_Mensal_Municipios_202108_cccc.csv"] = tesouro_csv(
        [(2021, 8)], comma=True, year_col="Ano", pad=False
    )
    # March 2023 again, in a second file: the same sums (or not, for `conflict`)
    files["Transferencia_Mensal_Municipios_202303_dddd.csv"] = tesouro_csv(
        [(2023, 3)], scale=2.0 if conflict else 1.0
    )
    files["Transferencia_Mensal_Municipios_202602_eeee.csv"] = tesouro_csv(all_months(2026)[:9])
    # the real early copy of 2023-03 that EXCLUDED_FILES leaves out: it would conflict if read
    files["Transferencia_Mensal_Municipios_202303_1e7f22f4.csv"] = tesouro_csv(
        [(2023, 3)], scale=3.0
    )
    if bad_sub:
        body = tesouro_csv([(2019, 1)]).replace(b";ITR;FUNDEB;", b";ITR;OUTRO;")
        files["Transferencia_Municipios_2019_aaaa.csv"] = body
    return files


def stage(tmp_path, *, assets=None, area=None, tesouro=None, munis=None):
    store = MemoryStore()
    manifests = world.stage(store)
    panel = world.run(store, manifests, tmp_path / "panel")
    results, candidates, population = manifests[0], manifests[1], manifests[4]

    def put(prefix, name, blob, dataset):
        store.create(prefix + name, blob)
        return {
            "dataset": dataset,
            "gcs_prefix": prefix,
            "files": [world.entry(prefix + name, blob)],
        }

    asset_m = put(ASSETS, "rural_assets.parquet", world.parquet(asset_table(assets)), "a")
    muni_m = put(MUNIS, "municipalities.parquet", world.parquet(munis or municipalities()), "m")
    farm_m = put(FARM, "censo_agro_2017_area.json", farm_json(area), "ibge_farm_area_2017")
    files = []
    for name, blob in (tesouro or tesouro_files()).items():
        store.create(TESOURO + name, blob)
        files.append(world.entry(TESOURO + name, blob))
    half = len(files) // 2  # two acquire manifests, as the 20 real batches are
    tesouro_m = [
        {"dataset": "tesouro_transfers_a", "gcs_prefix": TESOURO, "files": files[:half]},
        {"dataset": "tesouro_transfers_b", "gcs_prefix": TESOURO, "files": files[half:]},
    ]
    inputs = [results, candidates, asset_m, panel, muni_m, population, farm_m, tesouro_m]
    return store, inputs


def run(store, inputs, tmp_path, **kwargs):
    tmp = tmp_path / "work"
    tmp.mkdir(parents=True, exist_ok=True)
    options = {
        "elections": (2016, 2020, 2024),
        "itr_years": YEARS,
        "min_races": 1,
        "max_races": 100,
        "max_unmatched": 0.2,  # one ghost name in six
        "max_missing_assets": 0.2,  # C2's m11
        "min_farm_towns": 5,
    }
    options.update(kwargs)
    return build(
        store,
        *inputs,
        derived_root=DERIVED,
        sealed_root=SEALED,
        tmp_dir=tmp,
        code_commit="abc",
        created_at="2026-12-03T00:00:00+00:00",
        **options,
    )


@pytest.fixture
def built(tmp_path):
    store, inputs = stage(tmp_path)
    manifest = run(store, inputs, tmp_path)
    return store, manifest, inputs


def whole(store, manifest, election):
    name = "/" + lp.output_name(election)
    paths = [f["path"] for f in manifest["files"] + manifest["sealed_files"]]
    return pl.concat([world.read(store, p) for p in paths if p.endswith(name)])


def race(table, cd_ibge):
    found = table.filter(pl.col("cd_ibge") == cd_ibge)
    assert found.height == 1
    return found.to_dicts()[0]


# --- The rows


def test_one_row_per_race_with_the_contract_schema(built):
    store, manifest, _ = built
    assert manifest["status"] == "created"
    for e, codes in ((2016, {R1, R2, R3, C1, C2}), (2020, {R1, R2, R3, C1}), (2024, None)):
        table = whole(store, manifest, e)
        assert table.schema == pl.Schema(lp.SCHEMA)
        if codes:
            assert set(table["cd_ibge"]) == codes
        assert table["election"].unique().to_list() == [e]
        assert table["main_cycle"].unique().to_list() == [e in (2016, 2020)]


def test_exploration_half_in_derived_and_the_rest_only_in_sealed(built):
    store, manifest, _ = built
    for f in manifest["files"]:
        assert f["path"].startswith(DERIVED)
        assert set(world.read(store, f["path"])["cd_ibge"]) <= {R1, C1}
    for f in manifest["sealed_files"]:
        assert f["path"].startswith(SEALED)
        assert not set(world.read(store, f["path"])["cd_ibge"]) & {R1, C1}


def test_the_landholders_margin_and_parties(built):
    store, manifest, _ = built
    t = whole(store, manifest, 2016)
    r1 = race(t, R1)  # m1 (party 10, 500) beat m2 (party 20, 300) of 900 valid
    assert (r1["n_rural"], r1["party_rural"], r1["party_other"]) == (1, "10", "20")
    assert r1["margin_rural"] == pytest.approx(200 / 900)
    assert r1["rural_wins"] is True
    assert (r1["n_cms"], r1["margin_cms"], r1["cms_wins"]) == (0, None, None)
    c1 = race(t, C1)  # m10 (rural, lost) against m9 (CMS rule only, won)
    assert (c1["n_rural"], c1["rural_wins"], c1["party_rural"]) == (1, False, "25")
    assert c1["margin_rural"] == pytest.approx(-600 / 800)
    assert (c1["n_cms"], c1["cms_wins"]) == (1, True)
    assert c1["margin_cms"] == pytest.approx(600 / 800)
    r3 = race(t, R3)  # both rural; the supplementary election's row is not read
    assert (r3["n_rural"], r3["margin_rural"], r3["party_rural"]) == (2, None, None)
    r2 = race(t, R2)  # the run-off decides; the rural third candidate is not a finalist
    assert (r2["round"], r2["n_rural"], r2["n_declaring"]) == (2, 0, 2)


def test_a_finalist_missing_from_the_asset_table_leaves_the_race_unclassified(built):
    store, manifest, _ = built
    c2 = race(whole(store, manifest, 2016), C2)
    assert (c2["n_in_assets"], c2["n_rural"], c2["n_cms"], c2["margin_rural"]) == (
        1,
        None,
        None,
        None,
    )
    assert "E2016: races=2, races_both_halves=5, finalists_not_in_assets=1" in manifest["notes"]


def test_a_key_under_both_codes_is_one_candidacy(built):
    store, manifest, _ = built
    r1 = race(whole(store, manifest, 2020), R1)
    assert (r1["n_in_assets"], r1["n_declaring"], r1["n_rural"]) == (2, 2, 1)
    assert "asset_keys_under_both_codes=1 (rows differ 1)," in manifest["notes"]


def test_the_main_code_row_is_read_and_the_run_off_code_only_without_it():
    main = EL[2020]
    rows = [
        (2020, main, TSE[R2], "n3", 1, False, False),
        (2020, main + 1, TSE[R2], "n3", 2, True, False),  # another candidacy of the same key
        (2020, main + 1, TSE[R2], "n9", 3, True, True),  # only under the run-off code
    ]
    flags, counts = lp.asset_flags(
        pl.DataFrame(rows, schema=ASSET_SCHEMA, orient="row"), 2020, main
    )
    got = {r["sq_n"]: (r["declared"], r["rural"], r["cms"]) for r in flags.iter_rows(named=True)}
    assert got == {"n3": (True, False, False), "n9": (True, True, True)}
    assert counts == {"both": 1, "both_differ": 1}
    twice = pl.DataFrame([rows[0], rows[0]], schema=ASSET_SCHEMA, orient="row")
    with pytest.raises(BuildError, match="appears twice under one election code"):
        lp.asset_flags(twice, 2020, main)


def test_too_many_missing_finalists_stop(tmp_path):
    store, inputs = stage(tmp_path)
    with pytest.raises(BuildError, match="2016: 1 of 10 finalists are not in"):
        run(store, inputs, tmp_path, max_missing_assets=0.05)
    assert not store.list(DERIVED) and not store.list(SEALED)


# --- ITR


def test_itr_windows_logs_and_the_agreement(built):
    store, manifest, _ = built
    r1 = race(whole(store, manifest, 2016), R1)
    assert r1["itr_pre"] == pytest.approx(1200.0)  # 2015
    assert r1["itr_post"] == pytest.approx((1200 + 3 * 2400) / 4)  # 2017-2020
    assert r1["itr_lag"] == pytest.approx(1200.0)  # 2013-2016
    assert r1["itr_lag_control"] == pytest.approx(1200.0)  # 2011
    assert r1["ln_itr_ha_pre"] == pytest.approx(math.log(1200 / 100))
    assert r1["ln_itr_ha_post"] == pytest.approx(math.log(2100 / 100))
    assert r1["ln_itr_pc_pre"] == pytest.approx(math.log(1200 / 1000))  # population 1,000
    assert (r1["agreement_year"], r1["at_risk"], r1["agree_in_term"]) == (2018, True, True)
    later = race(whole(store, manifest, 2020), R1)
    assert (later["at_risk"], later["agree_in_term"]) == (False, None)


def test_no_agreement_is_false_only_when_the_term_is_known(built):
    store, manifest, _ = built
    for e, expected in ((2016, False), (2020, False), (2024, None)):
        r2 = race(whole(store, manifest, e), R2)
        assert (r2["agreement_year"], r2["at_risk"], r2["agree_in_term"]) == (None, True, expected)
    late = race(whole(store, manifest, 2024), R2)
    assert late["itr_post"] is None  # 2025-2028 are not all known
    assert late["itr_pre"] == pytest.approx(1200.0)


def test_a_spike_zero_itr_and_a_suppressed_area(built):
    store, manifest, _ = built
    t = whole(store, manifest, 2016)
    c1 = race(t, C1)
    assert c1["agreement_year"] is None  # 2014's spike does not last
    assert c1["itr_lag"] == pytest.approx((600 + 1800 + 600 + 600) / 4)  # 2013-2016
    r3 = race(t, R3)
    assert (r3["itr_pre"], r3["ln_itr_ha_pre"], r3["ln_itr_pc_pre"]) == (0.0, None, None)
    c2 = race(t, C2)  # matched by its TSE name; its farm area is suppressed
    assert c2["itr_pre"] == pytest.approx(1200.0)
    assert (c2["farm_ha"], c2["ln_itr_ha_pre"]) == (None, None)


def test_itr_notes_count_files_months_and_names(built):
    _, manifest, _ = built
    notes = manifest["notes"]
    assert (
        "itr: files=19, excluded_files=Transferencia_Mensal_Municipios_202303_1e7f22f4.csv,"
        in notes
    )
    assert "months=2011-01..2026-09, complete_years=2011-2025" in notes
    assert "months_in_two_files=2023-03" in notes
    assert "name_pairs=6, unmatched=1 (AC:CIDADE FANTASMA)" in notes
    assert "by_compact=RO:ALTA FLORESTA DOESTE," in notes
    assert "farm_area: municipalities=6, area_numeric=5, area_missing=1" in notes


def test_a_missing_month_stops(tmp_path):
    store, inputs = stage(tmp_path, tesouro=tesouro_files(drop=(2019, 7)))
    with pytest.raises(BuildError, match="no file holds 1 months of 2011-2025: 2019-07"):
        run(store, inputs, tmp_path)
    assert not store.list(DERIVED) and not store.list(SEALED)


def test_a_month_in_two_files_that_differ_stops(tmp_path):
    store, inputs = stage(tmp_path, tesouro=tesouro_files(conflict=True))
    with pytest.raises(BuildError, match="2023-03 is in"):
        run(store, inputs, tmp_path)


def test_every_tesouro_problem_is_listed_in_one_stop(tmp_path):
    # an unknown sub-label in January 2019, and the rest of 2019 missing: one stop names both
    store, inputs = stage(tmp_path, tesouro=tesouro_files(bad_sub=True))
    with pytest.raises(BuildError) as err:
        run(store, inputs, tmp_path)
    message = str(err.value)
    assert message.startswith("2 Tesouro problems: ")
    assert "ITR sub-label 'OUTRO' is not in ['ITR', 'FUNDEB', 'AJUSTE FUNDEB']" in message
    assert "no file holds 11 months of 2011-2025: 2019-02" in message


def test_the_notes_count_itr_rows_per_sub_label(tmp_path):
    store, inputs = stage(tmp_path)
    notes = run(store, inputs, tmp_path)["notes"]
    labels = notes.split("itr_sub_labels=")[1].split(",")[0]
    assert labels.startswith("(no column):") and "AJUSTE FUNDEB:" in labels


def test_windows_leave_out_the_unknown_year():
    series = pl.DataFrame(
        [("1", y, float(y - 2020)) for y in (2021, 2023, 2024)] + [("2", 2021, 1.0)],
        schema=["cd_ibge", "year", "itr"],
        orient="row",
    )
    out = lp._window(series, [2021, 2022, 2023, 2024], "itr_post").sort("cd_ibge")
    # town 1: mean of 2021, 2023 and 2024; town 2 lacks 2023 and 2024
    assert out.rows() == [("1", pytest.approx(8 / 3)), ("2", None)]


def test_the_2020_term_is_decided_without_2022(built):
    store, manifest, _ = built
    t = whole(store, manifest, 2020)
    assert t["itr_post"].null_count() < t.height  # the term mean exists without 2022
    assert t.filter(pl.col("at_risk").fill_null(False))["agree_in_term"].null_count() == 0
    assert "unpublished_months=2022-10, unknown_years=2022," in manifest["notes"]


def test_name_variants_are_normalised_state_names_with_ibge_codes():
    assert lp.NAME_VARIANTS
    for (uf, name), code in lp.NAME_VARIANTS.items():
        assert len(uf) == 2 and uf.isupper()
        assert name == itr.normalise_name(name)
        assert len(code) == 7 and code.isdigit()


def test_a_reviewed_variant_gives_the_code(monkeypatch):
    monkeypatch.setattr(lp, "NAME_VARIANTS", {("AC", "CIDADE FANTASMA"): C3})
    pairs = pl.DataFrame(
        [("AC", "Cidade Fantasma"), ("AC", "Acrelândia")], schema=["uf", "name"], orient="row"
    )
    walk, counts = lp.crosswalk(pairs, municipalities(), 0.01)
    assert dict(walk.select("name", "cd_ibge").iter_rows())["Cidade Fantasma"] == C3
    assert (counts["by_variant"], counts["unmatched"]) == (1, [])


def test_a_stop_on_names_lists_every_unmatched_and_ambiguous_name():
    munis = municipalities()
    twin = pl.DataFrame(
        [("1100999", "00999", "RO", "Cabixi", "CABIXI")], schema=munis.columns, orient="row"
    )
    ghosts = [("AC", f"Fantasma {i:02d}") for i in range(12)]
    pairs = pl.DataFrame(
        [("RO", "Cabixi"), ("AC", "Acrelândia"), *ghosts], schema=["uf", "name"], orient="row"
    )
    with pytest.raises(BuildError) as err:
        lp.crosswalk(pairs, pl.concat([munis, twin]), 0.01)
    message = str(err.value)
    assert "Tesouro names that fit two municipalities: ['RO:CABIXI']" in message
    assert "12 of 13 Tesouro municipality names have no IBGE code" in message
    assert all(f"AC:FANTASMA {i:02d}" in message for i in range(12))


def test_too_many_unmatched_names_stop(tmp_path):
    store, inputs = stage(tmp_path)
    with pytest.raises(BuildError, match="1 of 6 Tesouro municipality names have no IBGE code"):
        run(store, inputs, tmp_path, max_unmatched=0.01)


def test_too_few_farm_areas_stop(tmp_path):
    store, inputs = stage(tmp_path)
    with pytest.raises(BuildError, match="5 municipalities have a farm area, not 6"):
        run(store, inputs, tmp_path, min_farm_towns=6)


# --- Checks and idempotence


def test_a_race_count_unlike_the_panels_stops(tmp_path):
    store, inputs = stage(tmp_path)
    panel = dict(inputs[3])
    panel["notes"] = panel["notes"].replace("races_both_halves=5", "races_both_halves=6")
    inputs[3] = panel
    with pytest.raises(BuildError, match="2016: the races are not the incumbency panel's"):
        run(store, inputs, tmp_path)


def test_no_identifier_or_candidacy_key_in_an_output(built):
    store, manifest, _ = built
    for f in manifest["files"] + manifest["sealed_files"]:
        table = world.read(store, f["path"])
        assert not {"sq_candidato", "sg_ue", "nr_cpf_candidato"} & set(table.columns)
        blob = store.read_bytes(f["path"])
        for number in world.CPFS:
            assert number.encode() not in blob
    assert "m1" not in manifest["notes"].split()


def test_second_run_is_unchanged(tmp_path):
    store, inputs = stage(tmp_path)
    first = run(store, inputs, tmp_path)
    write_manifest(first, store, tmp_path / "m.json")
    second = run(store, inputs, tmp_path)
    assert second["status"] == "unchanged"
    assert second["gcs_prefix"] == first["gcs_prefix"]


def test_manifest_lists_every_input(built):
    _, manifest, inputs = built
    assert len(manifest["inputs"]) == 7 + 2
    assert manifest["inputs"][2] == ASSETS + "_MANIFEST.json"
    json.dumps(manifest)
