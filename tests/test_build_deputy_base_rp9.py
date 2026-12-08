"""deputy_base_rp9 (idea 0040, campaign 0039) on synthetic inputs.

Every town code, deputy id, speech count, payment and RP9 value is made up inside the test.

The world: towns A, B (first exploration list), C, D (second list) and OUT (in neither).
2018 pairs: deputy 1 in A and B (author linked), deputy 2 in C (not linked), deputy 3 in OUT.
The panel also holds a 2014 pair (deputy 1, D) and a 2022 pair (deputy 2, A).
"""

from __future__ import annotations

import hashlib
import io
import json
import random
from collections.abc import Callable
from pathlib import Path
from typing import Any

import polars as pl
import pytest

from terrain.builds import deputy_base_panel as dbp
from terrain.builds import deputy_base_rp9 as rp9
from terrain.builds.deputy_base_rp9 import BuildError
from terrain.explore import EXPLORE_LIST, EXPLORE_LIST_NON_AMAZON
from terrain.manifest import MANIFEST_NAME, validate_manifest
from terrain.storage import MemoryStore

DERIVED = "data/derived/deputy_base_rp9/"
SEEDS = [0, 1, 2, 3, 4]

A, B, C, D, OUT = "1100015", "1100023", "1100031", "1100056", "1100049"
TOWNS = [A, B, C, D, OUT]
PAIRS = [(2018, 1, A), (2018, 1, B), (2018, 2, C), (2018, 3, OUT), (2014, 1, D), (2022, 2, A)]
LINKED = {1: True, 2: False, 3: True}

# (deputy, year) -> speeches; (deputy, town, year) -> speeches naming the town
DEPUTY_YEARS = {
    (1, 2019): 10,
    (1, 2021): 4,
    (1, 2023): 7,
    (2, 2020): 5,
    (2, 2022): 6,
    (3, 2019): 1,
    (1, 2015): 3,
    (2, 2023): 2,
}
TOWN_SPEECHES = {
    (1, A, 2019): 3,
    (1, A, 2021): 1,
    (1, A, 2023): 2,
    (1, B, 2020): 4,  # deputy 1 named B in 2020 without a deputy_years row: mentions only
    (2, C, 2022): 2,
}
# individual payments of linked deputies: (deputy, town, year) -> reais
PAYMENTS = {(1, A, 2019): 100.0, (1, A, 2020): 200.0, (1, A, 2023): 500.0, (1, B, 2022): 70.0}
# rain: one month above the p99 of 100 mm in (A, 2020) and (B, 2023); (C, 2023) misses a month
SHOCKS = {(A, 2020), (B, 2023)}
MISSING_MONTH = (C, 2023, 6)


def parquet(frame: pl.DataFrame) -> bytes:
    buf = io.BytesIO()
    frame.write_parquet(buf)
    return buf.getvalue()


def entry(path: str, blob: bytes) -> dict[str, Any]:
    return {"path": path, "sha256": hashlib.sha256(blob).hexdigest(), "bytes": len(blob)}


def town_shock(town: str, year: int) -> bool | None:
    if (town, year) == MISSING_MONTH[:2]:
        return None
    return (town, year) in SHOCKS


def panel_row(t0: int, deputy: int, town: str, year: int) -> dict[str, Any]:
    linked = LINKED[deputy]
    now = PAYMENTS.get((deputy, town, year), 0.0) if linked else None
    nxt = PAYMENTS.get((deputy, town, year + 1), 0.0) if linked else None
    mentions = TOWN_SPEECHES.get((deputy, town, year), 0)
    return {
        "t0": t0,
        "deputy_id": deputy,
        "cd_ibge": town,
        "year": year,
        "uf": "RO",
        "rgint": "R1",
        "spoke": (deputy, year) in DEPUTY_YEARS,
        "speeches_deputy": DEPUTY_YEARS.get((deputy, year), 0),
        "mentions": mentions,
        "mention": mentions > 0,
        "shock": town_shock(town, year),
        "months_above_p99": 0,
        "max_ratio": None,
        "drought": None,
        "author_linked": linked,
        "paid_now": now,
        "paid_now_any": None if now is None else now > 0,
        "paid_next": nxt,
        "paid_next_any": None if nxt is None else nxt > 0,
        "pix_next": None if nxt is None else 0.0,
    }


def rp9_values(town: str, year: int) -> dict[str, Any]:
    i = TOWNS.index(town) + 1
    gov = float(100 * i + year - 2020)
    if (town, year) == (A, 2021):
        gov = 0.0
    everything = gov * 2 + 5
    return {
        "cd_ibge": town,
        "year": year,
        "population": 1000 * i + year,
        "rp9_gov_paid": gov,
        "rp9_gov_paid_pc": gov / 10,
        "rp9_all_paid": everything,
        "rp9_all_paid_pc": everything / 10,
    }


def rain_rows() -> list[dict[str, Any]]:
    rows = []
    for town in TOWNS:
        for year in range(1981, 2025):
            for month in range(1, 13):
                if (town, year, month) == MISSING_MONTH:
                    continue
                mm = 50.0 + (month * 7 + year) % 11
                if (town, year) in SHOCKS and month == 3:
                    mm = 150.0
                rows.append({"cd_ibge": town, "year": year, "month": month, "precip_mm": mm})
    return rows


class World:
    """Everything staged in a fake store, and the manifests that point to it."""

    def __init__(
        self,
        seed: int = 0,
        panel: Callable[[list[dict]], list[dict]] | None = None,
        rp9_table: Callable[[list[dict]], list[dict]] | None = None,
        rp9_drop_column: str | None = None,
        salt: str = "",
    ) -> None:
        self.store = MemoryStore()
        self.rng = random.Random(seed)
        self.store.create(EXPLORE_LIST, f"code_ibge\n{A}\n{B}\n".encode())
        self.store.create(EXPLORE_LIST_NON_AMAZON, f"code_ibge\n{C}\n{D}\n".encode())
        pair_rows = [
            {
                "t0": t0,
                "deputy_id": d,
                "cd_ibge": t,
                "uf": "RO",
                "rgint": "R1",
                "author_linked": LINKED[d],
            }
            for t0, d, t in PAIRS
        ]
        year_rows = [
            panel_row(t0, d, t, y) for t0, d, t in PAIRS for y in range(t0 + 1, t0 + 5) if y <= 2024
        ]
        year_rows = panel(year_rows) if panel else year_rows
        rp9_rows = [rp9_values(t, y) for t in TOWNS for y in range(2020, 2025)]
        rp9_rows = rp9_table(rp9_rows) if rp9_table else rp9_rows
        rp9_frame = pl.DataFrame(rp9_rows, schema=rp9.RP9_COLUMNS)
        if rp9_drop_column:
            rp9_frame = rp9_frame.drop(rp9_drop_column)
        towns = pl.DataFrame(
            [
                {"deputy_id": d, "cd_ibge": t, "year": y, "speeches": n}
                for (d, t, y), n in TOWN_SPEECHES.items()
            ],
            schema=dbp.TOWNS_COLUMNS,
        )
        dy = pl.DataFrame(
            [{"deputy_id": d, "year": y, "speeches": n} for (d, y), n in DEPUTY_YEARS.items()],
            schema=dbp.DEPUTY_YEARS_COLUMNS,
        )
        monthly = pl.DataFrame(rain_rows(), schema=dbp.RAIN_COLUMNS)
        p99 = pl.DataFrame(
            {"cd_ibge": TOWNS, "p99_mm": [100.0 + len(salt)] * len(TOWNS)},
            schema=dbp.P99_COLUMNS,
        )
        self.panel = self.put(
            "deputy_base_panel",
            "data/derived/deputy_base_panel/h/",
            {
                "pairs.parquet": parquet(self.shuffled(pair_rows, dbp.PAIRS_SCHEMA)),
                "pair_years.parquet": parquet(self.shuffled(year_rows, dbp.PAIR_YEARS_SCHEMA)),
            },
        )
        self.rp9 = self.put(
            "rp9_panel",
            "data/derived/rp9_panel/h/",
            {"town_year.parquet": parquet(rp9_frame.sample(fraction=1.0, seed=seed))},
        )
        self.speech = self.put(
            "camara_speech_towns",
            "data/derived/camara_speech_towns/h/",
            {"towns.parquet": parquet(towns), "deputy_years.parquet": parquet(dy)},
        )
        self.rain = self.put(
            "rain_exposure",
            "data/derived/rain_exposure/h/",
            {"rain_monthly.parquet": parquet(monthly), "rain_exposure.parquet": parquet(p99)},
        )

    def shuffled(self, rows: list[dict], schema: dict) -> pl.DataFrame:
        rows = list(rows)
        self.rng.shuffle(rows)
        return pl.DataFrame(rows, schema=schema)

    def put(self, name: str, prefix: str, files: dict[str, bytes]) -> dict[str, Any]:
        entries = []
        for file, blob in files.items():
            self.store.create(prefix + file, blob)
            entries.append(entry(prefix + file, blob))
        return {"dataset": name, "gcs_prefix": prefix, "files": entries}

    def build(self, tmp_path: Path) -> dict[str, Any]:
        return rp9.build(
            self.store,
            self.panel,
            self.rp9,
            self.speech,
            self.rain,
            derived_root=DERIVED,
            tmp_dir=tmp_path,
            code_commit="abc",
            created_at="2026-12-08T00:00:00+00:00",
        )

    def output(self, manifest: dict[str, Any]) -> pl.DataFrame:
        path = manifest["files"][0]["path"]
        return pl.read_parquet(io.BytesIO(self.store.read_bytes(path)))


def row(frame: pl.DataFrame, deputy: int, town: str, year: int) -> dict[str, Any]:
    found = frame.filter(
        (pl.col("deputy_id") == deputy) & (pl.col("cd_ibge") == town) & (pl.col("year") == year)
    )
    assert found.height == 1
    return found.row(0, named=True)


def objects(world: World) -> list[str]:
    return world.store.list("")


# --- Done when 1: the rows


@pytest.mark.parametrize("seed", SEEDS)
def test_five_rows_per_2018_pair_exploration_half_only(tmp_path, seed):
    world = World(seed)
    manifest = world.build(tmp_path)
    assert manifest["status"] == "created"
    assert validate_manifest(manifest, stage="build", dataset="deputy_base_rp9") == []
    out = world.output(manifest)
    assert out.columns == list(rp9.OUTPUT_SCHEMA)
    assert len(out.columns) == 15 + 18
    assert out.schema == pl.Schema(rp9.OUTPUT_SCHEMA)
    assert out["t0"].unique().to_list() == [2018]
    keys = out.select("deputy_id", "cd_ibge").unique().sort("deputy_id", "cd_ibge")
    assert keys.rows() == [(1, A), (1, B), (2, C)]  # no OUT, no 2014 pair (D), no 2022 pair
    assert out.height == 15
    for deputy, town in keys.rows():
        years = out.filter((pl.col("deputy_id") == deputy) & (pl.col("cd_ibge") == town))["year"]
        assert years.to_list() == [2019, 2020, 2021, 2022, 2023]
    assert out.equals(out.sort("deputy_id", "cd_ibge", "year"))
    assert OUT not in out["cd_ibge"].to_list() and D not in out["cd_ibge"].to_list()


# --- Done when 2: the copied rows


@pytest.mark.parametrize("seed", SEEDS)
def test_2019_2022_rows_equal_the_panel_rows(tmp_path, seed):
    world = World(seed)
    out = world.output(world.build(tmp_path))
    for deputy, town in ((1, A), (1, B), (2, C)):
        for year in (2019, 2020, 2021, 2022):
            want = panel_row(2018, deputy, town, year)
            got = row(out, deputy, town, year)
            for column in rp9.COPIED:
                assert got[column] == want[column], (deputy, town, year, column)


@pytest.mark.parametrize("missing_year", [2019, 2020, 2021, 2022])
def test_a_missing_panel_year_stops_the_build(tmp_path, missing_year):
    def drop(rows):
        return [
            r
            for r in rows
            if not (r["t0"] == 2018 and r["deputy_id"] == 1 and r["cd_ibge"] == B)
            or r["year"] != missing_year
        ]

    world = World(panel=drop)
    before = objects(world)
    with pytest.raises(BuildError, match=f"panel pair-years: {missing_year} not_in_reference=1"):
        world.build(tmp_path)
    assert objects(world) == before


def test_a_panel_pair_year_twice_stops_the_build(tmp_path):
    def twice(rows):
        return [*rows, panel_row(2018, 1, A, 2020)]

    with pytest.raises(BuildError, match="2020 duplicate=2"):
        World(panel=twice).build(tmp_path)


# --- Done when 3: the 2023 rows by hand


def test_2023_rows_by_hand(tmp_path):
    world = World()
    out = world.output(world.build(tmp_path))
    first = row(out, 1, A, 2023)
    assert first["spoke"] is True
    assert first["speeches_deputy"] == 7
    assert first["mentions"] == 2 and first["mention"] is True
    assert first["shock"] is False
    assert first["author_linked"] is True
    assert first["paid_now"] == 500.0 == row(out, 1, A, 2022)["paid_now"] + 500.0
    assert first["paid_now_any"] is True
    second = row(out, 1, B, 2023)
    assert second["shock"] is True  # a month above the p99
    assert second["spoke"] is True and second["mentions"] == 0 and second["mention"] is False
    assert second["paid_now"] == 0.0 and second["paid_now_any"] is False
    third = row(out, 2, C, 2023)
    assert third["shock"] is None  # a 2023 month is missing
    assert third["spoke"] is True and third["speeches_deputy"] == 2
    assert third["author_linked"] is False
    assert third["paid_now"] is None and third["paid_now_any"] is None
    assert (third["uf"], third["rgint"]) == ("RO", "R1")


def test_2023_paid_now_is_the_2022_paid_next(tmp_path):
    world = World()
    out = world.output(world.build(tmp_path))
    for deputy, town in ((1, A), (1, B)):
        want = panel_row(2018, deputy, town, 2022)["paid_next"]
        assert row(out, deputy, town, 2023)["paid_now"] == want
    assert row(out, 1, B, 2022)["paid_now"] == 70.0 and row(out, 1, B, 2023)["paid_now"] == 0.0


# --- Done when 4: the RP9 columns by hand


def test_rp9_columns_by_hand(tmp_path):
    world = World()
    out = world.output(world.build(tmp_path))
    zero = {
        "rp9_gov": 0.0,
        "rp9_gov_any": False,
        "rp9_gov_pc": 0.0,
        "rp9_all": 0.0,
        "rp9_all_any": False,
        "rp9_all_pc": 0.0,
    }
    # town A: gov 100 + (year - 2020), except 0 in 2021; all = 2 gov + 5
    got = row(out, 1, A, 2019)
    assert {k: got[k] for k in zero} == zero
    assert got["population"] is None
    assert (got["rp9_gov_next"], got["rp9_gov_next_any"], got["rp9_gov_next_pc"]) == (
        100.0,
        True,
        10.0,
    )
    assert (got["rp9_all_next"], got["rp9_all_next_any"], got["rp9_all_next_pc"]) == (
        205.0,
        True,
        20.5,
    )
    assert (got["rp9_gov_prev"], got["rp9_gov_prev_any"], got["rp9_gov_prev_pc"]) == (
        0.0,
        False,
        0.0,
    )
    got = row(out, 1, A, 2020)
    assert (got["rp9_gov"], got["rp9_gov_any"], got["rp9_gov_pc"]) == (100.0, True, 10.0)
    assert (got["rp9_all"], got["rp9_all_any"], got["rp9_all_pc"]) == (205.0, True, 20.5)
    assert (got["rp9_gov_next"], got["rp9_gov_next_any"], got["rp9_gov_next_pc"]) == (
        0.0,
        False,
        0.0,
    )
    assert (got["rp9_all_next"], got["rp9_all_next_any"], got["rp9_all_next_pc"]) == (
        5.0,
        True,
        0.5,
    )
    for column in ("rp9_gov_prev", "rp9_all_prev", "rp9_gov_prev_pc", "rp9_all_prev_pc"):
        assert got[column] == 0.0
    assert got["rp9_gov_prev_any"] is False and got["rp9_all_prev_any"] is False
    assert got["population"] == 1000 + 2020
    got = row(out, 1, A, 2021)
    assert (got["rp9_gov"], got["rp9_gov_any"]) == (0.0, False)
    assert (got["rp9_gov_prev"], got["rp9_gov_prev_any"]) == (100.0, True)
    assert (got["rp9_all_prev"], got["rp9_all_prev_pc"]) == (205.0, 20.5)
    assert (got["rp9_gov_next"], got["rp9_gov_next_pc"]) == (102.0, 10.2)
    got = row(out, 1, A, 2023)  # next reads 2024
    assert (got["rp9_gov"], got["rp9_gov_pc"]) == (103.0, 10.3)
    assert (got["rp9_gov_next"], got["rp9_gov_next_any"], got["rp9_gov_next_pc"]) == (
        104.0,
        True,
        10.4,
    )
    assert (got["rp9_all_next"], got["rp9_all_next_pc"]) == (213.0, 21.3)
    assert (got["rp9_gov_prev"], got["rp9_all_prev"]) == (102.0, 209.0)
    assert got["population"] == 1000 + 2023
    other = row(out, 2, C, 2022)  # town C is the third: gov 300 + (year - 2020)
    assert (other["rp9_gov"], other["rp9_gov_next"], other["rp9_gov_prev"]) == (302.0, 303.0, 301.0)


def test_a_missing_rp9_town_year_stops_the_build(tmp_path):
    def drop(rows):
        return [r for r in rows if not (r["cd_ibge"] == B and r["year"] == 2022)]

    world = World(rp9_table=drop)
    before = objects(world)
    with pytest.raises(BuildError, match="rp9 town-years: 2022 not_in_reference=1"):
        world.build(tmp_path)
    assert objects(world) == before


def test_a_missing_2024_rp9_town_year_stops_the_build(tmp_path):
    def drop(rows):
        return [r for r in rows if r["year"] != 2024]

    with pytest.raises(BuildError, match="2024 not_in_reference=3"):
        World(rp9_table=drop).build(tmp_path)


def test_an_rp9_town_not_in_the_pairs_may_be_missing(tmp_path):
    def drop(rows):
        return [r for r in rows if r["cd_ibge"] not in (D, OUT)]

    assert World(rp9_table=drop).build(tmp_path)["status"] == "created"


def test_a_negative_rp9_value_stops_the_build(tmp_path):
    def negative(rows):
        rows[0]["rp9_gov_paid"] = -1.0
        return rows

    with pytest.raises(BuildError, match="out_of_range=1"):
        World(rp9_table=negative).build(tmp_path)


def test_a_missing_input_column_stops_the_build(tmp_path):
    with pytest.raises(BuildError, match="lacks 1 columns"):
        World(rp9_drop_column="rp9_all_paid_pc").build(tmp_path)


def test_a_wrong_manifest_stops_the_build(tmp_path):
    world = World()
    with pytest.raises(BuildError, match="expected the manifest of rp9_panel"):
        rp9.build(
            world.store,
            world.panel,
            world.speech,
            world.speech,
            world.rain,
            derived_root=DERIVED,
            tmp_dir=tmp_path,
        )


# --- Done when 5: the self-check


def test_a_panel_mentions_disagreement_stops_the_build(tmp_path):
    def wrong(rows):
        for r in rows:
            if (r["t0"], r["deputy_id"], r["cd_ibge"], r["year"]) == (2018, 1, A, 2019):
                r["mentions"] = 99
        return rows

    world = World(panel=wrong)
    before = objects(world)
    with pytest.raises(BuildError) as caught:
        world.build(tmp_path)
    message = str(caught.value)
    assert "self-check" in message and "mentions=1" in message and "2019 inconsistent=1" in message
    for private in (A, B, C, "99"):
        assert private not in message
    assert objects(world) == before


def test_a_panel_shock_disagreement_stops_the_build(tmp_path):
    def wrong(rows):
        for r in rows:
            if (r["t0"], r["deputy_id"], r["cd_ibge"], r["year"]) == (2018, 1, A, 2019):
                r["shock"] = True  # the rain files say False
        return rows

    with pytest.raises(BuildError) as caught:
        World(panel=wrong).build(tmp_path)
    message = str(caught.value)
    assert "shock=1" in message and "mentions=0" in message
    assert A not in message


def test_a_null_panel_shock_is_not_a_disagreement(tmp_path):
    def null(rows):
        for r in rows:
            if (r["t0"], r["deputy_id"], r["cd_ibge"], r["year"]) == (2018, 1, A, 2020):
                r["shock"] = None
        return rows

    world = World(panel=null)
    manifest = world.build(tmp_path)
    assert row(world.output(manifest), 1, A, 2020)["shock"] is None


def test_a_panel_spoke_disagreement_stops_the_build(tmp_path):
    def wrong(rows):
        for r in rows:
            if (r["t0"], r["deputy_id"], r["cd_ibge"], r["year"]) == (2018, 2, C, 2020):
                r["spoke"] = False
        return rows

    with pytest.raises(BuildError, match="spoke=1"):
        World(panel=wrong).build(tmp_path)


# --- Done when 6: the hash


def test_hash_changes_with_an_input_sha_and_with_the_code():
    files = [{"sha256": "aa"}, {"sha256": "bb"}]
    base = rp9.input_hash(files, ["s1", "s2"], code=["x", "y"])
    assert rp9.input_hash(list(reversed(files)), ["s1", "s2"], code=["x", "y"]) == base
    assert (
        rp9.input_hash([{"sha256": "aa"}, {"sha256": "cc"}], ["s1", "s2"], code=["x", "y"]) != base
    )
    assert rp9.input_hash(files, ["s1", "s3"], code=["x", "y"]) != base
    assert rp9.input_hash(files, ["s1", "s2"], code=["x", "z"]) != base
    assert rp9.input_hash(files, ["s1", "s2"]) != base


def test_hash_covers_this_build_and_every_panel_module():
    modules = {p.resolve() for p in rp9.CODE_MODULES}
    assert Path(rp9.__file__).resolve() in modules
    assert {p.resolve() for p in dbp.CODE_MODULES} <= modules
    assert len(rp9.code_sources()) == len(rp9.CODE_MODULES)
    assert "t0=2018" in rp9.spec() and "2019-2023" in rp9.spec() and "2020-2024" in rp9.spec()


def test_a_changed_input_gives_a_new_path_and_a_second_build_is_unchanged(tmp_path):
    first = World()
    created = first.build(tmp_path)
    assert created["status"] == "created"
    first.store.create(
        created["gcs_prefix"] + MANIFEST_NAME, (json.dumps(created) + "\n").encode("utf-8")
    )
    again = first.build(tmp_path)
    assert again["status"] == "unchanged"
    assert again["gcs_prefix"] == created["gcs_prefix"]
    assert [k for k in objects(first) if k.startswith(DERIVED)] == sorted(
        [created["files"][0]["path"], created["gcs_prefix"] + MANIFEST_NAME]
    )
    other = World(salt="x")  # a different rain file: another SHA-256
    assert other.build(tmp_path)["gcs_prefix"] != created["gcs_prefix"]


# --- Done when 7: nothing uploaded on a failure, never a sealed path


def test_a_failed_check_uploads_nothing(tmp_path):
    def first_2018(rows):
        for r in rows:
            if r["t0"] == 2018 and r["cd_ibge"] == A and r["year"] == 2019 and r["deputy_id"] == 1:
                r["mentions"] += 5
        return rows

    world = World(panel=first_2018)
    before = objects(world)
    with pytest.raises(BuildError):
        world.build(tmp_path)
    assert objects(world) == before
    assert not [k for k in objects(world) if k.startswith(DERIVED)]


def test_a_negative_payment_uploads_nothing(tmp_path):
    def negative(rows):
        for r in rows:
            if r["t0"] == 2018 and r["deputy_id"] == 1 and r["cd_ibge"] == A and r["year"] == 2020:
                r["paid_now"] = -5.0
        return rows

    world = World(panel=negative)
    with pytest.raises(BuildError, match="out_of_range=1"):
        world.build(tmp_path)
    assert not [k for k in objects(world) if k.startswith(DERIVED)]


def test_no_sealed_path_is_written_or_read(tmp_path):
    world = World()
    manifest = world.build(tmp_path)
    assert not [k for k in objects(world) if "sealed" in k]
    assert all("sealed" not in f["path"] for f in manifest["files"])
    assert [f["path"] for f in manifest["files"]] == [manifest["gcs_prefix"] + "pair_years.parquet"]
    source = Path(rp9.__file__).read_text(encoding="utf-8")
    assert "sealed_files" not in source.replace("never `sealed_files`", "")
    assert "sealed/" not in source


def test_a_sealed_file_of_a_manifest_is_never_read(tmp_path):
    world = World()
    world.panel["sealed_files"] = [{"path": "sealed/outcomes/x/pairs.parquet", "sha256": "0"}]
    assert world.build(tmp_path)["status"] == "created"


# --- Notes and the pipeline entry


def test_notes_hold_counts_only(tmp_path):
    world = World()
    manifest = world.build(tmp_path)
    notes = manifest["notes"]
    assert "pairs=3, deputies=2" in notes
    assert "pair_years=2019:3/2020:3/2021:3/2022:3/2023:3" in notes
    assert "pair_years_spoke=2019:2/2020:1/2021:2/2022:1/2023:3" in notes
    assert "null_shock=2019:0/2020:0/2021:0/2022:0/2023:1" in notes
    assert "author_linked_rows=10" in notes
    assert "rp9_gov_any=2019:0/2020:3/2021:2/2022:3/2023:3" in notes
    assert "towns_rp9_gov_any_2020_2023=3" in notes
    assert "self_check_disagreements spoke=0, mentions=0, shock=0" in notes
    for town in TOWNS:
        assert town not in notes


def test_pipeline_script_builds_its_manifest_list():
    source = (
        Path(rp9.__file__).parents[3] / "pipeline" / "build" / "deputy_base_rp9.py"
    ).read_text(encoding="utf-8")
    for name in ("deputy_base_panel", "rp9_panel", "camara_speech_towns", "rain_exposure"):
        assert f'_load("build", "{name}")' in source
    assert 'dataset("deputy_base_rp9")' in source
    assert "sealed" not in source
