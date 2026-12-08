"""amendments_monthly_2024 (idea 0043) on the amendments panel's synthetic world.

The world, its payments and its staging come from `test_build_amendments_panel`. The world
has cycle A only (mayors 2016, general elections 2014 and 2018), so the tests run the build
on cycle A extended to 2020-10: 70 months, as cycle B from 2019-01 to 2024-10 on real data.
The keys must be the panel's exploration rows, every month once at least, the budget year
kept, and the months up to October of t1 must add up to `amendments_monthly`.
"""

import io
import json
import random
from pathlib import Path

import polars as pl
import pytest
import test_build_amendments_panel as world

from terrain.builds import amendments_monthly as am
from terrain.builds import amendments_monthly_2024 as m24
from terrain.builds import amendments_panel as ap
from terrain.builds.amendments_monthly_2024 import BuildError, build
from terrain.catalog import dataset
from terrain.manifest import validate_manifest, write_manifest
from terrain.storage import MemoryStore

DERIVED = "data/derived/amendments_monthly_2024/"
R1, R2, R3, C1, C2 = world.R1, world.R2, world.R3, world.C1, world.C2
IND, PIX, pay = world.IND, world.PIX, world.pay
LAST = 202010  # the test's extension: October of t1 (2018) plus two years
MONTHS = 70  # 2015-01 to 2020-10
SEEDS = (1, 2, 3, 4, 5)
EXPLORE_KEYS = [("1001", R1), ("1002", R1), ("1003", R1), ("2001", C1)]
Y2019, Y2020 = "201900000002", "202000000001"  # amendment codes of budget years 2019, 2020


def extension_rows():
    """Payments after October 2018: outside the panel's windows, so the link is the same."""
    return [
        pay("100", "João da Mata", IND, "2019/03", "RO", "ALTA FLORESTA D'OESTE", "400,00"),
        # one month, two budget years
        pay("100", "João da Mata", IND, "2020/02", "RO", "ALTA FLORESTA D'OESTE", "100,00"),
        pay("100", "João da Mata", PIX, "2020/02", "RO", "ALTA FLORESTA D'OESTE", "250,00", Y2019),
        # no amendment code: no budget year
        pay(
            "100",
            "João da Mata",
            IND,
            "2020/05",
            "RO",
            "ALTA FLORESTA D'OESTE",
            "60,00",
            "Sem informação",
        ),
        # a refund alone in its month and budget year
        pay("100", "João da Mata", IND, "2020/10", "RO", "ALTA FLORESTA D'OESTE", "-500,00", Y2019),
        # after the last month
        pay("100", "João da Mata", IND, "2020/11", "RO", "ALTA FLORESTA D'OESTE", "1,00", Y2020),
        pay("300", "Pedro Souza", PIX, "2019/12", "AC", "ACRELANDIA", "80,00", Y2020),
        # a confirmation-half town
        pay("200", "Maria Oliveira", IND, "2020/03", "RO", "ARIQUEMES", "999,00", Y2020),
    ]


def run(store, manifests, tmp_path, **kwargs):
    options = {"cycle": "A", "last_month": LAST, "min_rows": 1, "max_rows": 100}
    options.update(kwargs)
    tmp = tmp_path / "m24"
    tmp.mkdir(parents=True, exist_ok=True)
    general, cgu, results, candidates, municipalities, _, chamber, _ = manifests
    return build(
        store,
        general,
        cgu,
        results,
        candidates,
        municipalities,
        chamber,
        derived_root=DERIVED,
        tmp_dir=tmp,
        code_commit="abc",
        created_at="2026-12-08T00:00:00+00:00",
        **options,
    )


def read(store, path):
    return pl.read_parquet(io.BytesIO(store.read_bytes(path)))


def table_of(store, manifest):
    (path,) = [f["path"] for f in manifest["files"]]
    return read(store, path)


def stage(store, extra=()):
    return world.stage(store, cgu=world.cgu_zip(world.cgu_rows() + list(extra)))


@pytest.fixture
def built(tmp_path):
    store = MemoryStore()
    manifests = stage(store, extension_rows())
    before = set(store.list(""))
    manifest = run(store, manifests, tmp_path)
    return store, manifest, table_of(store, manifest), before, manifests


def cell(table, deputy, cd_ibge, ym):
    return table.filter(
        (pl.col("deputy") == deputy) & (pl.col("cd_ibge") == cd_ibge) & (pl.col("ym") == ym)
    )


# --- 1. The months and the rows


def test_the_months():
    assert m24.month_range(ap.CYCLES["B"]) == (201901, 202410)
    months = m24.months(ap.CYCLES["B"])
    assert len(months) == 70 and months[0] == 201901 and months[-1] == 202410
    assert 202213 not in months and 202211 in months and 202301 in months
    assert len(m24.months(ap.CYCLES["A"], LAST)) == MONTHS
    with pytest.raises(BuildError, match="not a month"):
        m24.month_range(ap.CYCLES["B"], 202413)
    with pytest.raises(BuildError, match="not a month"):
        m24.month_range(ap.CYCLES["B"], 201812)


def test_keys_are_the_panels_exploration_rows_in_every_month(built):
    _, manifest, table, _, _ = built
    assert table.schema == pl.Schema(m24.SCHEMA)
    assert set(table["cycle"]) == {"A"}
    keys = sorted(set(zip(table["deputy"], table["cd_ibge"], strict=True)))
    assert keys == sorted(EXPLORE_KEYS)
    cells = table.select("deputy", "cd_ibge", "ym").unique()
    assert cells.height == len(EXPLORE_KEYS) * MONTHS
    assert set(table["ym"]) == set(m24.months(ap.CYCLES["A"], LAST))
    assert table.height == cells.height + 1  # 2020-02 has two budget years
    assert validate_manifest(manifest, stage="build", dataset=m24.DATASET) == []


def test_payments_by_month_and_budget_year(built):
    _, _, table, _, _ = built
    march = cell(table, "1001", R1, 201903)
    assert march.select("budget_year", "amend_total", "amend_pix", "n_pay").rows() == [
        (2016, 400.0, 0.0, 1)
    ]
    feb = cell(table, "1001", R1, 202002)
    assert feb.select("budget_year", "amend_total", "amend_pix", "n_pay").rows() == [
        (2016, 100.0, 0.0, 1),
        (2019, 250.0, 250.0, 1),
    ]
    no_code = cell(table, "1001", R1, 202005)
    assert no_code.select("budget_year", "amend_total", "n_pay").rows() == [(None, 60.0, 1)]
    empty = cell(table, "1001", R1, 202004)
    assert empty.select("budget_year", "amend_total", "amend_pix", "n_pay").rows() == [
        (None, 0.0, 0.0, 0)
    ]
    refund = cell(table, "1001", R1, 202010)
    assert refund.select("budget_year", "amend_total", "n_pay").rows() == [(2019, 0.0, 1)]
    assert cell(table, "2001", C1, 201912)["amend_pix"].to_list() == [80.0]
    assert cell(table, "1001", R1, 201810)["amend_total"].to_list() == [9999.0]
    assert table.filter(pl.col("ym") > LAST).height == 0


def test_months_to_october_of_t1_add_up_to_amendments_monthly(built, tmp_path):
    store, _, table, _, manifests = built
    general, cgu, results, candidates, municipalities, _, chamber, _ = manifests
    tmp = tmp_path / "am"
    tmp.mkdir()
    old = am.build(
        store,
        general,
        cgu,
        results,
        candidates,
        municipalities,
        chamber,
        derived_root="data/derived/amendments_monthly/",
        sealed_root="sealed/outcomes/amendments_monthly/",
        tmp_dir=tmp,
        cycles=("A",),
        min_rows=1,
        max_rows=100,
    )
    (path,) = [f["path"] for f in old["files"]]
    before = read(store, path)
    summed = (
        table.filter(pl.col("ym") <= 201810)
        .group_by("deputy", "cd_ibge", "ym")
        .agg(pl.col("amend_total").sum(), pl.col("amend_pix").sum(), pl.col("n_pay").sum())
        .sort("deputy", "cd_ibge", "ym")
    )
    expected = before.select(summed.columns).sort("deputy", "cd_ibge", "ym")
    assert summed.height == expected.height == len(EXPLORE_KEYS) * 46
    assert summed.equals(expected)


def test_a_code_with_several_years_takes_the_earliest():
    years = pl.DataFrame({"amendment": ["1", "1", "2"], "year": [2021, 2020, 2022]})
    first, multi = m24.budget_years(years)
    assert dict(first.sort("amendment").iter_rows()) == {"1": 2020, "2": 2022}
    assert multi == 1


# --- 2. Notes, identifiers, the half and the path


def test_manifest_notes(built):
    _, manifest, _, _, _ = built
    notes = manifest["notes"].split("; ")
    first = next(n for n in notes if n.startswith("A: "))
    assert first.startswith(f"A: rows={len(EXPLORE_KEYS) * MONTHS + 1}, panel_rows=4, ")
    assert f"months={MONTHS} (2015-01..2020-10), deputy_authors=4, money_share=" in first
    assert "A_floored_to_zero=amend_total:1,amend_pix:0" in notes
    assert "A_payment_rows_by_budget_year=2015:1,2016:9,2019:2,2020:1,none:1" in notes
    assert "first_payment_month=2015-01, last=2026-09" in notes
    assert any(n.startswith("amendment_codes_with_several_years=0") for n in notes)


def test_no_identifier_in_any_output(built):
    store, manifest, table, before, _ = built
    forbidden = [*world.NAMES, *[s.lower() for s in world.SENTINEL_FAVORECIDO]]
    forbidden += [world.CPF1, world.CPF2, world.CPF3, "favorecido"]
    assert not any(w in c.lower() for c in table.columns for w in ("cpf", "nome", "name"))
    assert "code" not in table.columns and "author" not in table.columns
    for column, dtype in table.schema.items():
        if dtype == pl.Utf8:
            for value in table[column].drop_nulls().unique().to_list():
                assert not any(w in value.lower() for w in forbidden)
                assert value not in world.CODES
    text = json.dumps(manifest).lower()
    assert not any(w in text for w in forbidden)
    for code in world.CODES:
        assert f"={code}" not in text and f":{code}," not in text
    new = set(store.list("")) - before
    assert new and all(p.startswith(DERIVED) for p in new)


def test_only_exploration_towns_and_nothing_sealed(built):
    store, manifest, table, _, _ = built
    assert set(table["cd_ibge"]) == {R1, C1}
    assert "sealed_files" not in manifest
    assert store.list("sealed/") == []
    assert manifest["gcs_prefix"].startswith(DERIVED)
    (path,) = [f["path"] for f in manifest["files"]]
    assert path.endswith("/monthly_A.parquet")


def test_catalog_entry_is_derived_and_not_sealed():
    entry = dataset("amendments_monthly_2024")
    assert entry["derived"] == DERIVED
    assert "sealed" not in entry
    assert entry["contract"] == "data/contracts/amendments_monthly_2024.md"
    assert Path(m24.__file__).parents[3].joinpath(entry["contract"]).exists()


def test_pipeline_script_reads_the_six_manifests():
    source = (
        Path(m24.__file__).parents[3] / "pipeline" / "build" / "amendments_monthly_2024.py"
    ).read_text(encoding="utf-8")
    for name in (
        "tse_general",
        "cgu_amendments",
        "tse_results",
        "tse_candidates",
        "municipalities",
        "camara_deputies",
    ):
        assert f'"{name}"' in source
    assert "sealed" not in source


def test_a_second_run_is_unchanged(built, tmp_path):
    store, manifest, _, _, manifests = built
    write_manifest(manifest, store, tmp_path / "manifest.json")
    assert run(store, manifests, tmp_path)["status"] == "unchanged"


def test_the_hash_changes_with_the_code_an_input_or_the_months():
    files = [{"sha256": "a" * 64}]
    base = m24.input_hash(files, ["s1", "s2"], "B")
    sources = m24.code_sources()
    assert len(sources) == len(m24.CODE_MODULES)
    for i in range(len(sources)):
        changed = list(sources)
        changed[i] += "\n# changed"
        assert m24.input_hash(files, ["s1", "s2"], "B", code=changed) != base
    assert m24.input_hash([{"sha256": "b" * 64}], ["s1", "s2"], "B") != base
    assert m24.input_hash(files, ["s1", "s3"], "B") != base
    assert m24.input_hash(files, ["s1", "s2"], "B", last=202409) != base
    assert m24.input_hash(files, ["s1", "s2"], "A", last=202010) != base


def test_code_modules_list_this_file_and_every_data_module_it_imports():
    from terrain import explore, parties
    from terrain.builds import cell_outcomes, place_outcomes, polling_place_tenure

    expected = {m24.__file__, ap.__file__, parties.__file__, explore.__file__}
    expected |= {place_outcomes.__file__, cell_outcomes.__file__, polling_place_tenure.__file__}
    assert set(m24.CODE_MODULES) == {Path(p) for p in expected}


def test_amendments_monthly_is_not_imported():
    source = Path(m24.__file__).read_text(encoding="utf-8")
    assert "import amendments_monthly" not in source
    assert "amendments_monthly as" not in source


# --- 3. The stop rules: profile first, counts only, nothing uploaded


def read_profile(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check(table, **kwargs):
    options = {
        "name": "A",
        "keys": len(EXPLORE_KEYS),
        "month_list": m24.months(ap.CYCLES["A"], LAST),
        "panel_rows": 10,
        "min_rows": 1,
        "max_rows": 100,
    }
    options.update(kwargs)
    m24.check_table(table=table, **options)


def test_check_table_passes_on_the_world(built):
    check(built[2])


def test_stop_on_a_duplicate_key(built, tmp_path, monkeypatch):
    target = tmp_path / "profile.json"
    monkeypatch.setenv("TERRAIN_PROFILE_OUT", str(target))
    table = built[2]
    with pytest.raises(BuildError, match="appears twice"):
        check(pl.concat([table, table.filter(pl.col("budget_year").is_null()).head(1)]))
    got = read_profile(target)
    assert got["check"] == "monthly_key" and ["all", "duplicate", 2] in got["counts"]


def test_stop_on_a_missing_month(built, tmp_path, monkeypatch):
    target = tmp_path / "profile.json"
    monkeypatch.setenv("TERRAIN_PROFILE_OUT", str(target))
    table = built[2]
    with pytest.raises(BuildError, match=f"not {len(EXPLORE_KEYS) * MONTHS}"):
        check(table.filter(~((pl.col("ym") == 201501) & (pl.col("cd_ibge") == C1))))
    assert read_profile(target)["check"] == "monthly_grid"


def test_stop_on_an_empty_month_with_a_year_or_money(built, tmp_path, monkeypatch):
    target = tmp_path / "profile.json"
    monkeypatch.setenv("TERRAIN_PROFILE_OUT", str(target))
    table = built[2]
    bad = table.with_columns(
        pl.when(pl.col("n_pay") == 0)
        .then(2020)
        .otherwise(pl.col("budget_year"))
        .alias("budget_year")
    )
    with pytest.raises(BuildError, match="without payments has a budget year"):
        check(bad)
    assert read_profile(target)["check"] == "monthly_empty_months"


def test_stop_on_negative_money_or_more_pix_than_total(built, tmp_path, monkeypatch):
    target = tmp_path / "profile.json"
    monkeypatch.setenv("TERRAIN_PROFILE_OUT", str(target))
    table = built[2]
    negative = table.with_columns(
        pl.when(pl.col("n_pay") > 0).then(-1.0).otherwise(0.0).alias("amend_total")
    )
    with pytest.raises(BuildError, match="amend_total below 0"):
        check(negative)
    got = read_profile(target)
    assert got["check"] == "monthly_money"
    assert all(cat in ("ok", "out_of_range", "inconsistent") for _, cat, _ in got["counts"])
    more = table.with_columns(
        pl.when(pl.col("n_pay") > 0).then(5.0).otherwise(0.0).alias("amend_pix")
    )
    with pytest.raises(BuildError, match="more Pix"):
        check(more)


def test_a_failing_check_writes_its_profile_and_uploads_nothing(tmp_path, monkeypatch):
    target = tmp_path / "profile.json"
    monkeypatch.setenv("TERRAIN_PROFILE_OUT", str(target))
    store = MemoryStore()
    manifests = stage(store, extension_rows())
    with pytest.raises(BuildError, match="10 panel rows, outside 11-100"):
        run(store, manifests, tmp_path, min_rows=11)
    assert store.list(DERIVED) == [] and store.list("sealed/") == []
    got = read_profile(target)
    assert got == {"check": "monthly_panel_rows", "counts": [["all", "out_of_range", 10]]}


def test_the_recipient_rule_writes_its_profile_before_it_stops(tmp_path, monkeypatch):
    target = tmp_path / "profile.json"
    monkeypatch.setenv("TERRAIN_PROFILE_OUT", str(target))
    store = MemoryStore()
    nowhere = pay("100", "João da Mata", IND, "2019/04", "RO", "NOWHERE TOWN", "1,00")
    manifests = stage(store, [*extension_rows(), nowhere])
    with pytest.raises(BuildError, match="2019: 1 of 3 recipient rows match no municipality"):
        run(store, manifests, tmp_path)
    assert store.list(DERIVED) == []
    got = read_profile(target)
    assert got["check"] == "recipient_municipality"
    assert ["2019", "ok", 2] in got["counts"] and ["2019", "not_in_reference", 1] in got["counts"]
    assert "nowhere" not in json.dumps(got).lower()


def test_a_wrong_sha_stops_the_build(tmp_path):
    store = MemoryStore()
    manifests = stage(store)
    manifests[1]["files"][0]["sha256"] = "0" * 64
    with pytest.raises(BuildError, match="does not match"):
        run(store, manifests, tmp_path)


# --- 4. Random payments after the windows, five seeds

AUTHORS = {
    "1001": ("100", "João da Mata", "RO", ("ALTA FLORESTA D'OESTE", "ARIQUEMES", "CABIXI")),
    "1002": ("200", "Maria Oliveira", "RO", ("ALTA FLORESTA D'OESTE", "ARIQUEMES")),
    "2001": ("300", "Pedro Souza", "AC", ("ACRELANDIA", "ASSIS BRASIL")),
}
TOWN = {
    "ALTA FLORESTA D'OESTE": R1,
    "ARIQUEMES": R2,
    "CABIXI": R3,
    "ACRELANDIA": C1,
    "ASSIS BRASIL": C2,
}


def brl(cents: int) -> str:
    sign, cents = ("-" if cents < 0 else ""), abs(cents)
    return f"{sign}{cents // 100:,}".replace(",", ".") + f",{cents % 100:02d}"


def random_rows(seed: int):
    """Payments from 2018-11 to 2020-10 (none in the panel's windows); refunds only on Pix
    rows, so a row never has more Pix than total."""
    rng = random.Random(seed)
    data, expected = [], []
    for _ in range(40):
        deputy = rng.choice(sorted(AUTHORS))
        code, name, uf, towns = AUTHORS[deputy]
        town = rng.choice(towns)
        year, month = rng.choice(
            [(2018, 11), (2018, 12), *[(y, m) for y in (2019, 2020) for m in range(1, 11)]]
        )
        is_pix = rng.random() < 0.5
        cents = rng.randint(-30000, 100000) if is_pix else rng.randint(1, 100000)
        budget = rng.choice([2017, 2018, 2019, 2020, None])
        amendment = "Sem informação" if budget is None else f"{budget}{rng.randint(1, 3):08d}"
        kind = PIX if is_pix else IND
        data.append(pay(code, name, kind, f"{year}/{month:02d}", uf, town, brl(cents), amendment))
        expected.append((deputy, TOWN[town], year * 100 + month, budget, cents / 100, is_pix))
    return data, expected


@pytest.mark.parametrize("seed", SEEDS)
def test_random_payments_land_in_their_month_and_budget_year(tmp_path, seed):
    data, rows = random_rows(seed)
    store = MemoryStore()
    manifest = run(store, stage(store, data), tmp_path)
    table = table_of(store, manifest)
    # the grid: every exploration key in every month, nothing else
    assert sorted(set(zip(table["deputy"], table["cd_ibge"], strict=True))) == sorted(EXPLORE_KEYS)
    assert table.select("deputy", "cd_ibge", "ym").unique().height == len(EXPLORE_KEYS) * MONTHS
    assert set(table["cd_ibge"]) <= {R1, C1}
    assert table.filter((pl.col("amend_total") < 0) | (pl.col("amend_pix") < 0)).height == 0
    assert table.filter(pl.col("amend_pix") > pl.col("amend_total") + 1e-6).height == 0
    # the payments, computed here from the rows: exploration keys only, floored per row
    frame = pl.DataFrame(
        rows,
        schema={
            "deputy": pl.Utf8,
            "cd_ibge": pl.Utf8,
            "ym": pl.Int64,
            "budget_year": pl.Int64,
            "value": pl.Float64,
            "pix": pl.Boolean,
        },
        orient="row",
    ).join(
        pl.DataFrame(EXPLORE_KEYS, schema=["deputy", "cd_ibge"], orient="row"),
        on=["deputy", "cd_ibge"],
        how="semi",
    )
    want = (
        frame.group_by("deputy", "cd_ibge", "ym", "budget_year")
        .agg(
            pl.col("value").sum().clip(lower_bound=0.0).alias("amend_total"),
            pl.col("value").filter(pl.col("pix")).sum().clip(lower_bound=0.0).alias("amend_pix"),
            pl.len().cast(pl.Int64).alias("n_pay"),
        )
        .sort("deputy", "cd_ibge", "ym", "budget_year", nulls_last=True)
    )
    got = (
        table.filter((pl.col("ym") >= 201811) & (pl.col("n_pay") > 0))
        .select(want.columns)
        .sort("deputy", "cd_ibge", "ym", "budget_year", nulls_last=True)
    )
    assert got.select("deputy", "cd_ibge", "ym", "budget_year", "n_pay").equals(
        want.select("deputy", "cd_ibge", "ym", "budget_year", "n_pay")
    )
    for column in ("amend_total", "amend_pix"):
        assert got[column].to_list() == pytest.approx(want[column].to_list())
    # an empty month is one row; a paid month has one row per budget year
    per_cell = table.group_by("deputy", "cd_ibge", "ym").agg(
        pl.len().alias("n"), (pl.col("n_pay") == 0).sum().alias("empty")
    )
    assert per_cell.filter((pl.col("empty") > 0) & (pl.col("n") != 1)).height == 0
    assert "1002" not in set(table.filter(pl.col("cd_ibge") == R2)["deputy"])
