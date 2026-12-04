"""The smoke-window acquire (terrain.earthengine_smoke, idea 0023) with a fake Earth Engine."""

from __future__ import annotations

import copy
import io
import json
from datetime import date

import numpy as np
import pytest
import tifffile

from terrain import earthengine, earthengine_smoke
from terrain.catalog import dataset
from terrain.earthengine import EarthEngineError
from terrain.earthengine_smoke import acquire_smoke, check_file, smoke_params
from terrain.manifest import MANIFEST_NAME, validate_manifest
from terrain.storage import MemoryStore

NAME = "modis_smoke"
ROWS, COLS = 3, 4
SHAPE = (ROWS, COLS, 3)


def small_entry(years=(2020, 2024)):
    entry = copy.deepcopy(dataset(NAME))
    block = entry["earthengine"]
    block["years"] = list(years)
    block["grid_cells"] = {"x0": -1000, "x1": -1000 + COLS, "y0": -200, "y1": -200 + ROWS}
    return entry


def good_array(no_data_cells=0):
    arr = np.zeros(SHAPE, dtype=np.uint16)
    arr[:, :, 0] = 250  # AOD 0.25
    arr[:, :, 1] = 10000
    arr[0, 0, 2] = 300  # 3% of one cell burned
    arr.reshape(-1, 3)[:no_data_cells, :2] = 0
    return arr


def tif_bytes(arr):
    buf = io.BytesIO()
    tifffile.imwrite(buf, arr, photometric="minisblack", planarconfig="contig")
    return buf.getvalue()


class FakeEE:
    def __init__(self, store, arrays=None):
        self.store, self.arrays = store, arrays or {}
        self.started, self.tasks_, self.calls = [], {}, []
        self.bands = {
            "MODIS/061/MCD19A2_GRANULES": ["Optical_Depth_055", "AOD_QA"],
            "MODIS/061/MCD64A1": ["BurnDate"],
        }
        self.days = {}  # year -> AOD days with images; default every day
        self.burned = {}  # year -> burned-area images; default 3

    def band_names(self, asset):
        return list(self.bands[asset])

    def window_images(self, collection, start, end, bounds):
        self.calls.append((collection, start, end, tuple(bounds)))
        year = int(start[:4])
        if collection == "MODIS/061/MCD64A1":
            return self.burned.get(year, 3), 3
        want = (date.fromisoformat(end) - date.fromisoformat(start)).days
        return 120 * want, self.days.get(year, want)

    def start_export(self, year, params, bucket_prefix, description):
        self.started.append(year)
        self.params = params
        self.store.create(
            bucket_prefix + params["files"][year], tif_bytes(self.arrays.get(year, good_array()))
        )
        self.tasks_[f"T{year}"] = description
        return f"T{year}"

    def task_state(self, task_id):
        return ("COMPLETED", "")

    def tasks(self, prefix):
        return [
            {"id": t, "description": d, "state": "COMPLETED", "error": ""}
            for t, d in self.tasks_.items()
            if d.startswith(prefix)
        ]


def run(store, ee, entry, tmp_path, today=date(2026, 12, 4)):
    return acquire_smoke(store, ee, entry, today, tmp_path, "abc", lambda s: None, lambda: 0.0)


def test_params_from_the_catalog_are_pinned():
    p = smoke_params(dataset(NAME)["earthengine"])
    assert p["mode"] == "smoke_window"
    assert (p["asset"], p["band"], p["qa_band"]) == (
        "MODIS/061/MCD19A2_GRANULES",
        "Optical_Depth_055",
        "AOD_QA",
    )
    assert (p["burned_asset"], p["burned_band"]) == ("MODIS/061/MCD64A1", "BurnDate")
    # the chirps_monthly grid, so rain_exposure's town overlaps apply
    chirps = earthengine.monthly_params(dataset("chirps_monthly")["earthengine"])
    for key in ("crs", "crs_transform", "dimensions", "file_dimensions"):
        assert p[key] == chirps[key]
    assert p["shape"] == (782, 905, 3) and p["bounds"] == [-74.05, -33.8, -28.8, 5.3]
    assert p["years"] == list(range(2016, 2025)) and p["scale"] == 10000
    assert p["files"][2024] == "modis_smoke_2024.tif"
    # 25 August to 5 October, both included; Earth Engine's end date is exclusive
    assert p["windows"][2024] == ["2024-08-25", "2024-10-06"]
    assert p["burn_windows"][2024] == ["2024-08-01", "2024-10-06"]
    assert p["burn_days"][2024] == [238, 279]  # a leap year
    assert p["burn_days"][2023] == [237, 278]
    assert all(m == 3 for m in p["burn_months"].values())


def test_created_run(tmp_path):
    store = MemoryStore()
    ee = FakeEE(store, arrays={2024: good_array(no_data_cells=2)})
    m = run(store, ee, small_entry(), tmp_path)
    assert m["status"] == "created" and ee.started == [2020, 2024]
    assert m["gcs_prefix"] == "data/raw/modis/smoke/2026-12-04/"
    assert [f["path"].rsplit("/", 1)[-1] for f in m["files"]] == [
        "modis_smoke_2020.tif",
        "modis_smoke_2024.tif",
    ]
    assert m["notes"] == (
        "cells with AOD data per year: 2020=12 (1 with burned area), "
        "2024=10 (1 with burned area); AOD granules and burned-area images per window: "
        "2020=5040/3, 2024=5040/3"
    )
    src = m["sources"][0]
    assert src["url"] == "MODIS/061/MCD19A2_GRANULES, MODIS/061/MCD64A1"
    assert src["last_modified"] == "" and src["bytes"] is None
    assert validate_manifest(m, stage="acquire", dataset=NAME) == []
    # the counts are asked for the window, over the grid's bounds
    assert ("MODIS/061/MCD19A2_GRANULES", "2024-08-25", "2024-10-06") == ee.calls[2][:3]
    assert ee.calls[3][1:3] == ("2024-08-01", "2024-10-06")


def test_second_run_is_unchanged_and_new_counts_are_a_new_source(tmp_path):
    store = MemoryStore()
    first = run(store, FakeEE(store), small_entry(), tmp_path)
    store.create(first["gcs_prefix"] + MANIFEST_NAME, json.dumps(first).encode("utf-8"))
    ee = FakeEE(store)
    again = run(store, ee, small_entry(), tmp_path)
    assert again["status"] == "unchanged" and ee.started == []
    assert again["gcs_prefix"] == first["gcs_prefix"]
    # reprocessed granules change the count, so the source is new
    ee = FakeEE(store)
    ee.days = {}
    original = ee.window_images

    def more(collection, start, end, bounds):
        images, days = original(collection, start, end, bounds)
        return (images + 1 if collection != "MODIS/061/MCD64A1" else images), days

    ee.window_images = more
    new = run(store, ee, small_entry(), tmp_path, today=date(2026, 12, 5))
    assert new["status"] == "created" and new["gcs_prefix"].endswith("2026-12-05/")


def test_an_unfinished_folder_is_resumed(tmp_path):
    store = MemoryStore()
    entry = small_entry()
    params = smoke_params(entry["earthengine"])
    ee = FakeEE(store)
    counts = earthengine_smoke.check_inputs(ee, params)
    record = {
        "sources": [earthengine_smoke.source(entry, counts)],
        "export_code": earthengine_smoke.export_code(params),
    }
    prefix = "data/raw/modis/smoke/2026-12-03/"
    store.create(prefix + earthengine.EXPORTS_NAME, json.dumps(record).encode("utf-8"))
    store.create(prefix + "modis_smoke_2020.tif", tif_bytes(good_array()))
    ee = FakeEE(store)
    m = run(store, ee, entry, tmp_path)
    assert m["gcs_prefix"] == prefix and ee.started == [2024]


def test_a_window_day_without_granules_raises_before_any_export(tmp_path):
    store = MemoryStore()
    ee = FakeEE(store)
    ee.days = {2024: 41}
    with pytest.raises(EarthEngineError, match="41 of the 42 days of the 2024 window"):
        run(store, ee, small_entry(), tmp_path)
    assert ee.started == [] and store.list("") == []


@pytest.mark.parametrize("found", [2, 4])
def test_burned_images_must_be_one_a_month(tmp_path, found):
    store = MemoryStore()
    ee = FakeEE(store)
    ee.burned = {2020: found}
    with pytest.raises(EarthEngineError, match=f"{found} images for the 2020 window, expected 3"):
        run(store, ee, small_entry(), tmp_path)
    assert ee.started == []


@pytest.mark.parametrize(
    ("asset", "bands", "words"),
    [
        ("MODIS/061/MCD19A2_GRANULES", ["Optical_Depth_055"], "missing bands \\['AOD_QA'\\]"),
        ("MODIS/061/MCD64A1", ["FirstDay"], "missing band BurnDate"),
    ],
)
def test_missing_band_raises_before_any_export(tmp_path, asset, bands, words):
    store = MemoryStore()
    ee = FakeEE(store)
    ee.bands[asset] = bands
    with pytest.raises(EarthEngineError, match=words):
        run(store, ee, small_entry(), tmp_path)
    assert ee.started == []


def test_window_must_not_end_before_it_starts():
    block = small_entry()["earthengine"]
    block["window"] = {"start": "10-05", "end": "08-25"}
    with pytest.raises(EarthEngineError, match="end on or after"):
        smoke_params(block)


def test_other_modes_are_refused():
    with pytest.raises(EarthEngineError, match="not smoke_window"):
        smoke_params(dataset("chirps_monthly")["earthengine"])


def bad(kind):
    arr = good_array()
    if kind == "share":
        arr[0, 1, 1] = 10001
    elif kind == "burned":
        arr[0, 1, 2] = 10001
    elif kind == "aod_without_share":
        arr[1, 1, 1] = 0
    elif kind == "aod_max":
        arr[1, 1, 0] = 8001
    elif kind == "few":
        arr[:, :, :2] = 0
        arr[0, 0, :2] = [100, 5000]
    elif kind == "shape":
        arr = arr[:, :, :2]
    elif kind == "dtype":
        arr = arr.astype(np.float32)
    return arr


@pytest.mark.parametrize(
    ("kind", "message"),
    [
        ("share", "a share is above 10000"),
        ("burned", "a share is above 10000"),
        ("aod_without_share", "without AOD data holds an AOD value"),
        ("aod_max", "above 8000"),
        ("few", "only 1 of 12 cells"),
        ("shape", "shape"),
        ("dtype", "dtype"),
    ],
)
def test_check_file_rejects_bad_files(tmp_path, kind, message):
    path = tmp_path / "x.tif"
    path.write_bytes(tif_bytes(bad(kind)))
    with pytest.raises(EarthEngineError, match=message):
        check_file(path, SHAPE, 10000, 0.4)


def test_check_file_rejects_unreadable(tmp_path):
    path = tmp_path / "x.tif"
    path.write_bytes(b"not a tiff")
    with pytest.raises(EarthEngineError, match="cannot be read"):
        check_file(path, SHAPE, 10000, 0.4)


def test_check_file_counts(tmp_path):
    path = tmp_path / "x.tif"
    path.write_bytes(tif_bytes(good_array(no_data_cells=3)))
    assert check_file(path, SHAPE, 10000, 0.4) == (9, 1)


def test_export_code_follows_the_smoke_image_code(monkeypatch):
    params = smoke_params(small_entry()["earthengine"])
    before = earthengine_smoke.export_code(params)
    chirps = earthengine.export_code(earthengine.export_params(dataset("chirps_monthly")))

    def other(self, year, params):  # a changed pixel computation
        return None

    monkeypatch.setattr(earthengine_smoke.RealSmokeEngine, "_smoke", other)
    assert earthengine_smoke.export_code(params) != before
    assert earthengine.export_code(earthengine.export_params(dataset("chirps_monthly"))) == chirps


def test_cloud_mask_is_the_clear_value_of_bits_0_to_2():
    # AOD_QA bits 0-2: 001 clear, 010 possibly cloudy, 011 cloudy (MCD19A2 user guide)
    qa = np.array([0b001, 0b010, 0b011, 0b1000_0000_0001, 0b0110_0000_0000])
    clear = (qa & earthengine_smoke.CLOUD_BITS) == earthengine_smoke.CLEAR
    assert clear.tolist() == [True, False, False, True, False]
