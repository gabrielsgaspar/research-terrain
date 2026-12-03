"""The `monthly_sum` mode of terrain.earthengine (CHIRPS, idea 0020) with a fake Earth Engine."""

from __future__ import annotations

import copy
import io
from datetime import date

import numpy as np
import pytest
import tifffile

from terrain import earthengine
from terrain.catalog import dataset
from terrain.earthengine import EarthEngineError, acquire_mapbiomas, check_monthly, export_params
from terrain.manifest import validate_manifest
from terrain.storage import MemoryStore

NAME = "chirps_monthly"
ROWS, COLS = 3, 4
SHAPE = (ROWS, COLS, 13)


def small_entry(years=(2019, 2020)):
    entry = copy.deepcopy(dataset(NAME))
    block = entry["earthengine"]
    block["years"] = list(years)
    block["grid_cells"] = {"x0": -1000, "x1": -1000 + COLS, "y0": -200, "y1": -200 + ROWS}
    return entry


def good_array(sea_cells=0):
    arr = np.zeros(SHAPE, dtype=np.uint16)
    arr[:, :, :12] = 1234
    arr[:, :, 12] = 1
    arr.reshape(-1, 13)[:sea_cells] = 0
    return arr


def tif_bytes(arr):
    buf = io.BytesIO()
    tifffile.imwrite(buf, arr, photometric="minisblack", planarconfig="contig")
    return buf.getvalue()


def days(year):
    return (date(year + 1, 1, 1) - date(year, 1, 1)).days


class FakeEE:
    def __init__(self, store, arrays=None):
        self.store, self.arrays = store, arrays or {}
        self.started, self.bands, self.images, self.tasks_ = [], ["precipitation"], {}, {}

    def asset_info(self, asset):
        return {"updateTime": "2026-11-01T00:00:00Z", "sizeBytes": None}

    def band_names(self, asset):
        return list(self.bands)

    def year_images(self, collection, year):
        return [f"{collection}/{year}{i:03d}" for i in range(self.images.get(year, days(year)))]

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


def run(store, ee, entry, tmp_path):
    return acquire_mapbiomas(
        store, ee, entry, date(2026, 12, 3), tmp_path, "abc", lambda s: None, lambda: 0.0
    )


def test_params_from_the_catalog_are_pinned():
    p = export_params(dataset(NAME))
    assert p["mode"] == "monthly_sum" and p["asset"] == "UCSB-CHG/CHIRPS/DAILY"
    assert p["crs"] == "EPSG:4326"
    assert p["crs_transform"] == [0.05, 0, -74.05, 0, -0.05, 5.3]
    assert p["dimensions"] == "905x782" and p["shape"] == (782, 905, 13)
    assert p["file_dimensions"] == [1024, 896]
    assert all(d % p["shard_size"] == 0 for d in p["file_dimensions"])
    assert p["file_dimensions"][0] >= 905 and p["file_dimensions"][1] >= 782  # one file a year
    assert p["years"] == list(range(1981, 2025)) and p["scale"] == 10
    assert p["bands"][1981] == "precipitation"
    assert p["files"][2024] == "chirps_monthly_2024.tif"
    # the grid's edges are CHIRPS's own: whole 0.05 degree steps from -180 and 50
    for edge in (p["crs_transform"][2], p["crs_transform"][5]):
        assert abs((edge + 180) / 0.05 - round((edge + 180) / 0.05)) < 1e-6


def test_created_run(tmp_path):
    store = MemoryStore()
    ee = FakeEE(store, arrays={2020: good_array(sea_cells=2)})
    m = run(store, ee, small_entry(), tmp_path)
    assert m["status"] == "created" and ee.started == [2019, 2020]
    assert m["gcs_prefix"] == "data/raw/chirps/monthly/2026-12-03/"
    assert [f["path"].rsplit("/", 1)[-1] for f in m["files"]] == [
        "chirps_monthly_2019.tif",
        "chirps_monthly_2020.tif",
    ]
    assert m["notes"] == "cells with data per year: 2019=12, 2020=10"
    assert m["sources"][0]["url"] == "UCSB-CHG/CHIRPS/DAILY" and m["sources"][0]["bytes"] is None
    assert validate_manifest(m, stage="acquire", dataset=NAME) == []


@pytest.mark.parametrize("found", [0, 364, 367])
def test_a_year_without_one_image_a_day_raises_before_any_export(tmp_path, found):
    store = MemoryStore()
    ee = FakeEE(store)
    ee.images = {2020: found}  # 2020 has 366 days
    with pytest.raises(EarthEngineError, match=f"{found} images for 2020, expected 366"):
        run(store, ee, small_entry(), tmp_path)
    assert ee.started == [] and store.list("") == []


def test_missing_band_raises_before_any_export(tmp_path):
    store = MemoryStore()
    ee = FakeEE(store)
    ee.bands = ["precip"]
    with pytest.raises(EarthEngineError, match="missing band precipitation"):
        run(store, ee, small_entry(), tmp_path)
    assert ee.started == []


def bad(kind):
    arr = good_array()
    if kind == "valid2":
        arr[0, 0, 12] = 2
    elif kind == "sea_value":
        arr[0, 0, 12] = 0  # no data, but its months keep 1234
    elif kind == "saturated":
        arr[1, 1, 3] = 65535
    elif kind == "few":
        arr[:, :, :] = 0
        arr[0, 0, 12] = 1
    elif kind == "shape":
        arr = arr[:, :, :12]
    elif kind == "dtype":
        arr = arr.astype(np.float32)
    return arr


@pytest.mark.parametrize(
    ("kind", "message"),
    [
        ("valid2", "valid band"),
        ("sea_value", "without data holds a value"),
        ("saturated", "ceiling"),
        ("few", "only 1 of 12 cells"),
        ("shape", "shape"),
        ("dtype", "dtype"),
    ],
)
def test_check_monthly_rejects_bad_files(tmp_path, kind, message):
    path = tmp_path / "x.tif"
    path.write_bytes(tif_bytes(bad(kind)))
    with pytest.raises(EarthEngineError, match=message):
        check_monthly(path, SHAPE, 0.4)


def test_check_monthly_rejects_unreadable(tmp_path):
    path = tmp_path / "x.tif"
    path.write_bytes(b"not a tiff")
    with pytest.raises(EarthEngineError, match="cannot be read"):
        check_monthly(path, SHAPE)


def test_export_code_follows_the_monthly_image_code(monkeypatch):
    params = export_params(small_entry())
    before = earthengine.export_code(params)
    shares = earthengine.export_code(export_params(dataset("mapbiomas_deforestation")))

    def other(self, year, params):  # a changed pixel computation
        return None

    monkeypatch.setattr(earthengine.RealEarthEngine, "_monthly", other)
    assert earthengine.export_code(params) != before
    # the other modes' code hash does not move with the monthly code
    assert earthengine.export_code(export_params(dataset("mapbiomas_deforestation"))) == shares


def test_grid_must_have_extent():
    entry = small_entry()
    entry["earthengine"]["grid_cells"]["x1"] = -1000
    with pytest.raises(EarthEngineError, match="grid_cells"):
        export_params(entry)
