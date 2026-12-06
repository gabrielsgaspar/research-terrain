"""The MUNIC risk-instrument build (idea 0036) on synthetic editions and planted rain."""

from __future__ import annotations

import hashlib
import io
import zipfile
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from terrain.builds import munic_risk_panel as m
from terrain.builds import rain_exposure as rx
from terrain.catalog import dataset
from terrain.manifest import MANIFEST_NAME, validate_manifest
from terrain.ods import write_ods
from terrain.storage import MemoryStore

DERIVED = "data/derived/munic_risk_panel/"
A, B, C = "2900108", "2900207", "2900306"
TOWNS = [A, B, C]
FIXED = (2026, 1, 1, 0, 0, 0)


# --- Synthetic editions


def filter_columns(edition: int) -> list[str]:
    return sorted({c for fs in m.FILTERS[edition].values() for c, _, _ in fs})


def sheet(edition: int, answers: dict[str, dict[str, str]]) -> list[list[str]]:
    """The edition's risk sheet. `answers[town]` maps item names and filter columns to text;
    an item not given is "Não", a filter column not given is empty."""
    source = m.SOURCES[edition]
    items = list(m.ITEMS)
    filters = filter_columns(edition)
    header = [source.code, "OTHER", *(m.column_of(edition, i) for i in items), *filters]
    rows = [header]
    for town, given in answers.items():
        code = town[:6] if edition == 2013 else town
        cells = [code, "x"]
        cells += [given.get(i, "Não") for i in items]
        cells += [given.get(f, "") for f in filters]
        rows.append(cells)
    return rows


def ods_bytes(tmp_path: Path, edition: int, rows: list[list[str]]) -> bytes:
    path = tmp_path / f"munic_{edition}.ods"
    write_ods(path, {"Dicionário": [["x"]], m.SOURCES[edition].sheet: rows})
    data = path.read_bytes()
    member = m.SOURCES[edition].member
    if member is None:
        return data
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(zipfile.ZipInfo(member, date_time=FIXED), data)
    return buf.getvalue()


def default_answers() -> dict[int, dict[str, dict[str, str]]]:
    """A: gains the PMRR in 2017 and a warning system in 2020, loses the PMRR in 2025.
    B: has no planning instrument in 2013 (filter) and does not know its structures in 2017.
    C: refuses everything in 2020."""
    skip13 = {i: "Não aplicável" for i, s in m.ITEMS.items() if s[0] == "planning"}
    struct17 = {i: "-" for i, s in m.ITEMS.items() if s[0] == "structures"}
    refused = {i: "Recusa" for i in m.ITEMS}
    return {
        2013: {A: {}, B: {**skip13, "A182": "Nenhum instrumento"}, C: {"compdec": "Sim"}},
        2017: {A: {"pmrr": "Sim"}, B: {**struct17, "MGRD205": "Sim"}, C: {"compdec": "Sim"}},
        2020: {A: {"pmrr": "Sim", "flood_warning": "Sim"}, B: {}, C: refused},
        2025: {A: {"flood_warning": "Sim"}, B: {"nudec": "Sim"}, C: {"compdec": "Sim"}},
    }


# --- Planted rain


def rain_frame(spikes: dict[str, list[tuple[int, int]]], missing: tuple[str, int, int] | None):
    rows = []
    for t, town in enumerate(TOWNS):
        for year in range(1981, 2025):
            for month in range(1, 13):
                # wetter years only inside the normal, so no window month passes the p99 alone
                value = 100.0 + 10 * t + (year % 7 if year <= 2010 else 0) + month
                if (year, month) in spikes.get(town, []):
                    value = 900.0
                if missing == (town, year, month):
                    value = None
                rows.append((town, year, month, value, 1.0))
    return pl.DataFrame(
        rows,
        schema={
            "cd_ibge": pl.Utf8,
            "year": pl.Int32,
            "month": pl.Int32,
            "precip_mm": pl.Float64,
            "data_share": pl.Float64,
        },
        orient="row",
    )


SPIKES = {A: [(2015, 3)], B: [(2017, 6), (2019, 1), (2019, 2)]}


# --- Store


def put(store: MemoryStore, path: str, data: bytes) -> dict:
    store.create(path, data)
    return {"path": path, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}


def parquet(df: pl.DataFrame) -> bytes:
    buf = io.BytesIO()
    df.write_parquet(buf)
    return buf.getvalue()


def stage(store, tmp_path, answers=None, towns=None, spikes=None, missing=None):
    answers = answers or default_answers()
    raw = "data/raw/ibge/munic/2026-12-06/"
    files = [
        put(store, raw + m.SOURCES[e].file, ods_bytes(tmp_path, e, sheet(e, answers[e])))
        for e in m.EDITIONS
    ]
    munic = {"dataset": "munic_risk", "gcs_prefix": raw, "files": files}
    mun_prefix = "data/derived/municipalities/abc/"
    mun_df = pl.DataFrame({"cd_ibge": towns or TOWNS})
    municipalities = {
        "dataset": "municipalities",
        "gcs_prefix": mun_prefix,
        "files": [put(store, mun_prefix + m.MUNICIPALITIES_FILE, parquet(mun_df))],
    }
    rain_prefix = "data/derived/rain_exposure/def/"
    rain_df = rain_frame(SPIKES if spikes is None else spikes, missing)
    rain = {
        "dataset": "rain_exposure",
        "gcs_prefix": rain_prefix,
        "files": [put(store, rain_prefix + m.RAIN_FILE, parquet(rain_df))],
    }
    return munic, municipalities, rain


def run(store, manifests, tmp_path):
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    return m.build(
        store,
        *manifests,
        derived_root=DERIVED,
        tmp_dir=work,
        code_commit="abc",
        created_at="2026-12-06T00:00:00+00:00",
    )


def read(store, manifest, name) -> pl.DataFrame:
    return pl.read_parquet(io.BytesIO(store.read_bytes(manifest["gcs_prefix"] + name)))


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    tmp_path = tmp_path_factory.mktemp("munic")
    store = MemoryStore()
    manifests = stage(store, tmp_path)
    manifest = run(store, manifests, tmp_path)
    return store, manifest, manifests, tmp_path


def held(items: pl.DataFrame, town: str, edition: int, item: str):
    row = items.filter(
        (pl.col("cd_ibge") == town) & (pl.col("edition") == edition) & (pl.col("item") == item)
    )
    assert row.height == 1
    return row.row(0, named=True)


# --- Tests


def test_catalog_and_constants_agree():
    entry = dataset("munic_risk_panel")
    assert entry["derived"] == DERIVED
    names = [f["url"].rsplit("/", 1)[-1] for f in dataset("munic_risk")["acquire"]["files"]]
    assert sorted(names) == sorted(s.file for s in m.SOURCES.values())
    assert m.NORMAL == rx.NORMAL
    assert m.P99 == rx.P99
    assert len(m.ITEMS) == 24
    assert {s[0] for s in m.ITEMS.values()} == set(m.GROUPS)


def test_manifest_is_valid_and_files_match(built):
    store, manifest, _, _ = built
    assert validate_manifest(manifest, stage="build", dataset="munic_risk_panel") == []
    assert manifest["status"] == "created"
    for f in manifest["files"]:
        assert hashlib.sha256(store.read_bytes(f["path"])).hexdigest() == f["sha256"]
    assert "2013: towns=3" in manifest["notes"]


def test_second_run_is_unchanged(built):
    store, manifest, manifests, tmp_path = built
    store.create(manifest["gcs_prefix"] + MANIFEST_NAME, b'{"status": "created"}')
    again = run(store, manifests, tmp_path)
    assert again["status"] == "unchanged"


def test_item_table_shape_and_schema(built):
    store, manifest, _, _ = built
    items = read(store, manifest, m.ITEMS_FILE)
    assert items.schema == m.ITEMS_SCHEMA
    assert items.height == 3 * 24 * 4
    assert items.select("cd_ibge", "edition", "item").is_duplicated().sum() == 0


def test_2013_six_digit_codes_map_to_ibge_codes(built):
    store, manifest, _, _ = built
    items = read(store, manifest, m.ITEMS_FILE)
    assert set(items.filter(pl.col("edition") == 2013)["cd_ibge"]) == set(TOWNS)


def test_answers_and_filters(built):
    store, manifest, _, _ = built
    items = read(store, manifest, m.ITEMS_FILE)
    assert held(items, A, 2017, "pmrr")["held"] is True
    assert held(items, A, 2013, "pmrr")["held"] is False
    none13 = held(items, B, 2013, "pmrr")
    assert (none13["held"], none13["how"], none13["answer_raw"]) == (
        False,
        "filter_none",
        "Não aplicável",
    )
    unknown17 = held(items, B, 2017, "compdec")
    assert (unknown17["held"], unknown17["how"]) == (None, "filter_unknown")
    refused = held(items, C, 2020, "nudec")
    assert (refused["held"], refused["how"]) == (None, "unknown")


def test_changes(built):
    store, manifest, _, _ = built
    changes = read(store, manifest, m.CHANGES_FILE)
    assert changes.schema == m.CHANGES_SCHEMA
    assert changes.height == 3 * 3

    def row(town, edition):
        r = changes.filter((pl.col("cd_ibge") == town) & (pl.col("edition") == edition))
        return r.row(0, named=True)

    a17 = row(A, 2017)
    assert (a17["prev_edition"], a17["items_valid"], a17["n_new"], a17["n_lost"]) == (
        2013,
        24,
        1,
        0,
    )
    assert a17["any_new"] is True
    a25 = row(A, 2025)
    assert (a25["n_new"], a25["n_lost"], a25["held_prev"], a25["held_now"]) == (0, 1, 2, 1)
    assert a25["any_new"] is False
    b17 = row(B, 2017)  # two structures unknown in 2017
    assert b17["items_valid"] == 22
    c20 = row(C, 2020)  # refused everything in 2020
    assert c20["items_valid"] == 0
    assert c20["any_new"] is None


def test_shock_windows_skip_survey_years(built):
    store, manifest, _, _ = built
    changes = read(store, manifest, m.CHANGES_FILE)

    def shock(town, edition):
        r = changes.filter((pl.col("cd_ibge") == town) & (pl.col("edition") == edition))
        return r.row(0, named=True)

    assert shock(A, 2017)["months_above_p99"] == 1
    assert shock(A, 2017)["exposed"] is True
    assert shock(A, 2017)["max_mm"] == 900.0
    assert shock(A, 2017)["window_start"] == "2014-01"
    assert shock(A, 2017)["window_months"] == 36
    assert shock(A, 2020)["exposed"] is False
    # B's June 2017 spike is in a survey year; its two 2019 spikes are in the 2020 window.
    assert shock(B, 2017)["exposed"] is False
    assert shock(B, 2020)["months_above_p99"] == 2
    assert shock(C, 2025)["exposed"] is False
    assert shock(C, 2025)["max_ratio"] < 1


def test_p99_comes_from_the_normal_only(tmp_path):
    store = MemoryStore()
    # A spike in every month of 2021-2024 cannot raise the threshold.
    spikes = {A: [(y, mo) for y in range(2021, 2025) for mo in range(1, 13)]}
    manifest = run(store, stage(store, tmp_path, spikes=spikes), tmp_path)
    changes = read(store, manifest, m.CHANGES_FILE)
    a25 = changes.filter((pl.col("cd_ibge") == A) & (pl.col("edition") == 2025)).row(0, named=True)
    assert a25["months_above_p99"] == 48
    expected = np.percentile(
        [100.0 + (y % 7) + mo for y in range(1981, 2011) for mo in range(1, 13)], 99
    )
    assert a25["p99_mm"] == pytest.approx(expected)


def test_a_missing_rain_month_gives_null_exposure(tmp_path):
    store = MemoryStore()
    manifest = run(store, stage(store, tmp_path, missing=(C, 2022, 5)), tmp_path)
    changes = read(store, manifest, m.CHANGES_FILE)
    c = changes.filter(pl.col("cd_ibge") == C).sort("edition")
    assert c["exposed"].to_list() == [False, False, None]
    assert c["months_above_p99"].to_list()[2] is None


def test_an_unexplained_skip_stops_the_build(tmp_path):
    answers = default_answers()
    answers[2017][A] = {"pmrr": "-"}  # no "Nenhum" box ticked
    store = MemoryStore()
    with pytest.raises(m.BuildError, match="skip no filter explains"):
        run(store, stage(store, tmp_path, answers=answers), tmp_path)


def test_an_unknown_answer_stops_the_build(tmp_path):
    answers = default_answers()
    answers[2020][A] = {"pmrr": "Talvez"}
    store = MemoryStore()
    with pytest.raises(m.BuildError, match="outside the rules"):
        run(store, stage(store, tmp_path, answers=answers), tmp_path)


def test_a_code_that_is_not_a_municipality_stops_the_build(tmp_path):
    store = MemoryStore()
    with pytest.raises(m.BuildError, match="not one municipality"):
        run(store, stage(store, tmp_path, towns=[A, B]), tmp_path)


def test_a_repeated_code_stops_the_build():
    rows = [{"CODMUN": A}, {"CODMUN": A}]
    with pytest.raises(m.BuildError, match="1 repeated"):
        m.map_codes(rows, 2020, TOWNS)


def test_an_ambiguous_six_digit_code_stops_the_build():
    with pytest.raises(m.BuildError, match="1 ambiguous"):
        m.map_codes([{"A1": "290010"}], 2013, ["2900108", "2900109"])


def test_a_missing_column_stops_the_build(tmp_path):
    rows = sheet(2020, default_answers()[2020])
    rows[0] = [c if c != "MGRD177" else "MGRD999" for c in rows[0]]
    data = ods_bytes(tmp_path, 2020, rows)
    with pytest.raises(m.BuildError, match="MGRD177"):
        m.read_edition(data, 2020)


@pytest.mark.parametrize("seed", [0, 1, 2, 3, 4])
def test_change_counts_add_up(seed):
    rng = np.random.default_rng(seed)
    choices = np.array(["Sim", "Não", "Recusa"])
    frames = []
    for edition in m.EDITIONS:
        coded = [
            (
                town,
                {m.column_of(edition, i): str(rng.choice(choices)) for i in m.ITEMS},
            )
            for town in TOWNS
        ]
        frames.append(m.item_rows(coded, edition))
    changes = m.change_rows(pl.concat(frames))
    diff = changes["held_now"] - changes["held_prev"]
    assert (changes["n_new"] - changes["n_lost"] == diff).all()
    assert (changes["n_new"] <= changes["items_valid"]).all()
    assert changes.height == 3 * 3
