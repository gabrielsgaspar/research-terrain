"""Acquire smoke and burned area in a fixed window of each year from Earth Engine (idea 0023).

Rules decided by the planner under Gabriel's delegation of 2026-12-03, fixed before any
vote is read. One GeoTIFF per year on CHIRPS's 0.05 degree lon/lat grid (the
`chirps_monthly` grid, so `terrain.builds.rain_exposure`'s town overlaps apply), three
uint16 bands:

- `aod`: aerosol optical depth at 0.55 um (MODIS MAIAC, MCD19A2 granules), in the
  product's own units (AOD x 1000). Each 1 km pixel keeps only clear-sky retrievals (cloud
  mask, `AOD_QA` bits 0-2, equal to 001) and takes their mean over the window; the cell is
  the mean of the pixels that have one, so a day without a retrieval is missing, never
  zero. MAIAC sometimes masks thick smoke as cloud, which weakens the smoke contrast and
  does not create one. A negative cell mean is written as 0.
- `aod_share`: the share of the cell's 1 km pixels with at least one clear retrieval in
  the window, x `scale`. 0: no AOD data, and then `aod` is 0.
- `burned`: the share of the cell's 500 m pixels that burned inside the window (MODIS
  MCD64A1 `BurnDate`, the day of the year it burned), x `scale`. The build drops towns
  with local fire from it.

The window (`window` in the catalog, start and end days included) is the same calendar
days every year. The run stops before any export unless every day of each year's window
has AOD granules and each month the window touches has one burned-area image.

The source's `last_modified` is empty and its `etag` hashes the export block with the
image count of each window: MCD19A2 gains granules every day, so its update time would make
every resumed run look like a new source. Folders, resuming and still-exporting follow
`terrain.earthengine`, whose helpers this module reuses (it is a module of its own so the
builds that hash `terrain.earthengine` keep their paths).
"""

from __future__ import annotations

import argparse
import inspect
import json
import os
import tempfile
import time
import warnings
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any, Protocol

import numpy as np
import tifffile

from terrain import earthengine
from terrain.acquire import _free_prefix, _unchanged
from terrain.catalog import dataset
from terrain.earthengine import EarthEngineError, StillExporting
from terrain.manifest import build_manifest, content_hash, latest_manifest, sha256_file
from terrain.manifest import write_manifest as _write_manifest
from terrain.storage import GCSStore, Store

MODE = "smoke_window"
BANDS = ("aod", "aod_share", "burned")
CLOUD_BITS = 0b111  # AOD_QA bits 0-2: the cloud mask
CLEAR = 0b001  # cloud mask "clear" (MCD19A2 user guide)
AOD_MAX = 8000  # Optical_Depth_055's largest valid value, in its units (AOD x 1000)
MAX_PIXELS = 1024  # native pixels per 0.05 degree cell: about 36 (AOD) and 144 (burned)


class SmokeEngine(earthengine.EarthEngine, Protocol):
    """`terrain.earthengine.EarthEngine` plus a count of a window's images."""

    def window_images(
        self, collection: str, start: str, end: str, bounds: list[float]
    ) -> tuple[int, int]:
        """(images, distinct days with an image) of `collection` from `start` to the day
        before `end` (ISO dates) that touch `bounds` (west, south, east, north)."""
        ...


def _day(year: int, month_day: str) -> date:
    return date.fromisoformat(f"{year:04d}-{month_day}")


def smoke_params(block: dict[str, Any]) -> dict[str, Any]:
    """Every export parameter, from the entry's `earthengine:` block only."""
    if str(block.get("mode", "")) != MODE:
        raise EarthEngineError(f"the block's mode is not {MODE}")
    g = earthengine.monthly_grid(block)
    step = g["step"]
    years = sorted(int(y) for y in block["years"])
    windows: dict[int, list[str]] = {}
    burn_windows: dict[int, list[str]] = {}
    burn_days: dict[int, list[int]] = {}
    burn_months: dict[int, int] = {}
    for y in years:
        start = _day(y, str(block["window"]["start"]))
        end = _day(y, str(block["window"]["end"]))
        if end < start:
            raise EarthEngineError("the window must end on or after its start")
        after = (end + timedelta(days=1)).isoformat()
        windows[y] = [start.isoformat(), after]  # end exclusive, as Earth Engine filters
        burn_windows[y] = [start.replace(day=1).isoformat(), after]  # whole first month
        burn_days[y] = [start.timetuple().tm_yday, end.timetuple().tm_yday]
        burn_months[y] = (end.year - start.year) * 12 + end.month - start.month + 1
    return {
        "mode": MODE,
        "asset": str(block["asset"]),
        "band": str(block["band"]),
        "qa_band": str(block["qa_band"]),
        "burned_asset": str(block["burned_asset"]),
        "burned_band": str(block["burned_band"]),
        "crs": "EPSG:4326",
        "crs_transform": [step, 0, round(g["x0"] * step, 9), 0, -step, round(g["y1"] * step, 9)],
        "dimensions": f"{g['x1'] - g['x0']}x{g['y1'] - g['y0']}",
        "bounds": [round(g[k] * step, 9) for k in ("x0", "y0", "x1", "y1")],
        "file_dimensions": [int(d) for d in block["file_dimensions"]],
        "min_share_with_data": float(block["min_share_with_data"]),
        "shard_size": earthengine.SHARD_SIZE,
        "years": years,
        "scale": int(block["scale"]),
        "windows": windows,
        "burn_windows": burn_windows,
        "burn_days": burn_days,
        "burn_months": burn_months,
        "files": {y: str(block["file"]).replace("<year>", str(y)) for y in years},
        "shape": (g["y1"] - g["y0"], g["x1"] - g["x0"], len(BANDS)),
    }


def check_inputs(ee: SmokeEngine, params: dict[str, Any]) -> dict[int, list[int]]:
    """Raise before any export unless the bands exist, every day of each window has AOD
    granules and each month it touches has one burned-area image; return year -> [AOD
    granules, burned-area images]."""
    have = set(ee.band_names(params["asset"]))
    missing = [b for b in (params["band"], params["qa_band"]) if b not in have]
    if missing:
        raise EarthEngineError(f"{params['asset']}: missing bands {missing}")
    if params["burned_band"] not in set(ee.band_names(params["burned_asset"])):
        raise EarthEngineError(f"{params['burned_asset']}: missing band {params['burned_band']}")
    counts: dict[int, list[int]] = {}
    for y in params["years"]:
        start, end = params["windows"][y]
        want = (date.fromisoformat(end) - date.fromisoformat(start)).days
        images, days = ee.window_images(params["asset"], start, end, params["bounds"])
        if days != want:
            raise EarthEngineError(
                f"{params['asset']}: {days} of the {want} days of the {y} window have images"
            )
        b0, b1 = params["burn_windows"][y]
        burned, _ = ee.window_images(params["burned_asset"], b0, b1, params["bounds"])
        if burned != params["burn_months"][y]:
            raise EarthEngineError(
                f"{params['burned_asset']}: {burned} images for the {y} window, expected "
                f"{params['burn_months'][y]}"
            )
        counts[y] = [images, burned]
    return counts


def source(entry: dict[str, Any], counts: dict[int, list[int]]) -> dict[str, Any]:
    """The manifest source: both assets, and a hash of the export block and image counts."""
    block = entry["earthengine"]
    return {
        "url": f"{block['asset']}, {block['burned_asset']}",
        "last_modified": "",
        "etag": content_hash(
            json.dumps(block, sort_keys=True, default=str), json.dumps(counts, sort_keys=True)
        ),
        "bytes": None,
    }


def check_file(
    path: Path, shape: tuple[int, ...], scale: int, min_share_with_data: float
) -> tuple[int, int]:
    """Raise `EarthEngineError` unless `path` is a valid file; return (cells with AOD data,
    cells with burned area)."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            arr = tifffile.imread(path)
    except Exception as err:  # tifffile raises several types for bad files
        raise EarthEngineError(f"{path.name}: cannot be read as a GeoTIFF ({err})") from err
    if arr.dtype != np.uint16:
        raise EarthEngineError(f"{path.name}: dtype {arr.dtype}, expected uint16")
    if arr.shape != tuple(shape):
        raise EarthEngineError(f"{path.name}: shape {arr.shape}, expected {tuple(shape)}")
    aod, share, burned = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    if int(share.max(initial=0)) > scale or int(burned.max(initial=0)) > scale:
        raise EarthEngineError(f"{path.name}: a share is above {scale}")
    if bool(aod[share == 0].any()):
        raise EarthEngineError(f"{path.name}: a cell without AOD data holds an AOD value")
    if int(aod.max(initial=0)) > AOD_MAX:
        raise EarthEngineError(f"{path.name}: an AOD value is above {AOD_MAX}")
    n = int((share > 0).sum())
    if n < min_share_with_data * share.size:
        raise EarthEngineError(f"{path.name}: only {n} of {share.size} cells have AOD data")
    return n, int((burned > 0).sum())


def export_code(params: dict[str, Any]) -> str:
    """Hash of what decides the exported pixels: the image code and every parameter."""
    image_code = inspect.getsource(RealSmokeEngine._smoke)
    return content_hash(image_code + json.dumps(params, sort_keys=True, default=str))


def acquire_smoke(
    store: Store,
    ee: SmokeEngine,
    entry: dict[str, Any],
    today: date,
    tmp_dir: Path,
    code_commit: str,
    sleep: Callable[[float], None],
    clock: Callable[[], float],
    poll_s: float = 60,
    limit_s: float = 160 * 60,
) -> dict[str, Any]:
    """Run one acquire. Returns the manifest; the caller writes it when `created`."""
    root = entry["gcs"]
    params = smoke_params(entry["earthengine"])
    counts = check_inputs(ee, params)  # before any export starts
    current = source(entry, counts)

    old = latest_manifest(store, root)
    if old is not None and _unchanged(old, [current]):
        return build_manifest(
            dataset=entry["name"],
            stage="acquire",
            status="unchanged",
            gcs_prefix=old["gcs_prefix"],
            files=old["files"],
            sources=old["sources"],
            notes=old.get("notes", ""),
            code_commit=code_commit,
        )

    code = export_code(params)
    resumed = earthengine._unfinished(store, root, current, code)
    if resumed is not None:
        prefix, old_tasks = resumed
    else:
        prefix, old_tasks = _free_prefix(store, root, today), {}
        # written before any export, so a run that stops early leaves a folder to resume
        record = {"sources": [current], "export_code": code}
        store.create(
            prefix + earthengine.EXPORTS_NAME,
            json.dumps(record, sort_keys=True).encode("utf-8"),
        )
    base = earthengine._description_base(entry, root, prefix)
    tasks = earthengine._start_missing(store, ee, params, prefix, base, old_tasks)
    earthengine._wait(store, ee, params, prefix, tasks, sleep, clock, poll_s, limit_s)

    tmp_dir.mkdir(parents=True, exist_ok=True)
    files: list[dict[str, Any]] = []
    cells: list[str] = []
    for year in params["years"]:
        remote = prefix + params["files"][year]
        local = tmp_dir / params["files"][year]
        store.download(remote, local)
        n, burned = check_file(
            local, params["shape"], params["scale"], params["min_share_with_data"]
        )
        files.append({"path": remote, "sha256": sha256_file(local), "bytes": local.stat().st_size})
        cells.append(f"{year}={n} ({burned} with burned area)")
        local.unlink(missing_ok=True)
    notes = (
        "cells with AOD data per year: "
        + ", ".join(cells)
        + "; AOD granules and burned-area images per window: "
        + ", ".join(f"{y}={a}/{b}" for y, (a, b) in counts.items())
    )
    return build_manifest(
        dataset=entry["name"],
        stage="acquire",
        status="created",
        gcs_prefix=prefix,
        files=files,
        sources=[current],
        notes=notes,
        code_commit=code_commit,
    )


class RealSmokeEngine(earthengine.RealEarthEngine):
    """Earth Engine through `earthengine-api` for the smoke window."""

    def window_images(
        self, collection: str, start: str, end: str, bounds: list[float]
    ) -> tuple[int, int]:
        ee = self._ee
        coll = (
            ee.ImageCollection(collection)
            .filterDate(start, end)
            .filterBounds(ee.Geometry.Rectangle(bounds))
        )
        days = (
            coll.aggregate_array("system:time_start")
            .map(lambda t: ee.Date(t).format("YYYY-MM-dd"))
            .distinct()
        )
        return int(coll.size().getInfo()), int(days.size().getInfo())

    def _smoke(self, year: int, params: dict[str, Any]) -> Any:
        ee = self._ee
        region = ee.Geometry.Rectangle(params["bounds"])
        start, end = params["windows"][year]
        granules = ee.ImageCollection(params["asset"]).filterDate(start, end).filterBounds(region)
        band, qa = params["band"], params["qa_band"]
        native = granules.first().select(band).projection()

        def clear(img: Any) -> Any:
            cloud = img.select(qa).bitwiseAnd(CLOUD_BITS).eq(CLEAR)
            return img.select(band).updateMask(cloud)

        def coarse(img: Any, proj: Any) -> Any:
            return img.setDefaultProjection(proj).reduceResolution(
                ee.Reducer.mean(), maxPixels=MAX_PIXELS
            )

        # each 1 km pixel: the mean of its clear retrievals; masked if it has none
        pixel = granules.map(clear).mean()
        seen = pixel.mask().gt(0).unmask(0)
        share = coarse(seen, native).multiply(params["scale"]).round()
        aod = coarse(pixel, native).max(0).round().updateMask(share.gt(0)).unmask(0)

        b0, b1 = params["burn_windows"][year]
        lo, hi = params["burn_days"][year]
        burn = ee.ImageCollection(params["burned_asset"]).filterDate(b0, b1)
        burn = burn.select(params["burned_band"])
        burn_native = burn.first().projection()
        inside = burn.map(lambda img: img.gte(lo).And(img.lte(hi))).max().unmask(0)
        burned = coarse(inside, burn_native).multiply(params["scale"]).round()
        return ee.Image.cat(
            [aod.rename(BANDS[0]), share.rename(BANDS[1]), burned.rename(BANDS[2])]
        ).toUint16()

    def start_export(
        self, year: int, params: dict[str, Any], bucket_prefix: str, description: str
    ) -> str:
        ee = self._ee
        name = params["files"][year].removesuffix(".tif")
        task = ee.batch.Export.image.toCloudStorage(
            image=self._smoke(year, params),
            description=description,
            bucket=self._bucket,
            fileNamePrefix=bucket_prefix + name,
            crs=params["crs"],
            crsTransform=params["crs_transform"],
            dimensions=params["dimensions"],
            maxPixels=10_000_000_000,
            fileFormat="GeoTIFF",
            fileDimensions=params["file_dimensions"],
            shardSize=params["shard_size"],
        )
        task.start()
        return str(task.id)


def run_script(name: str) -> None:
    """Entry point for `pipeline/acquire/<name>.py`. Contract: pipeline/README.md."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest-out", required=True, type=Path)
    args = parser.parse_args()

    bucket = os.environ["TERRAIN_BUCKET"]
    store = GCSStore(bucket)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            manifest = acquire_smoke(
                store,
                RealSmokeEngine(bucket),
                dataset(name),
                datetime.now(UTC).date(),
                Path(tmp),
                os.environ.get("CODE_COMMIT", ""),
                time.sleep,
                time.monotonic,
            )
            if manifest["status"] == "created":
                _write_manifest(manifest, store, args.manifest_out)
            else:
                args.manifest_out.write_text(
                    json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
                )
    except StillExporting as err:
        raise SystemExit(str(err)) from err  # the campaign tick starts it again
    except EarthEngineError as err:
        raise SystemExit(f"acquire failed: {err}") from err
    print(json.dumps({"status": manifest["status"], "gcs_prefix": manifest["gcs_prefix"]}))
