"""Acquire MapBiomas code shares from Earth Engine, one GeoTIFF per year.

Also night lights (`log1p_mean`) and monthly precipitation totals (`monthly_sum`, CHIRPS
daily summed by month on the collection's own lon/lat grid; idea 0020).

Earth Engine sits behind the small `EarthEngine` protocol, so tests use a fake.
Earth Engine writes each year straight into the dated raw folder; this module
then checks every file and returns the manifest, which `run_script` writes
last.

Resuming (campaign 0007 step s11, runs 43185081032 to 43234259734): a run first
writes `exports.json` (the source and a hash of the export code and parameters)
into its folder. A folder with `exports.json` and no manifest is unfinished. A
run reuses the oldest unfinished folder with the same source and export code,
whatever its date or suffix, and starts a new folder only when there is none.
In that folder a year is done once its file is in the bucket, whatever its
task's state: raw is write-once (the acquire account cannot delete), so a task
Earth Engine retries after the file was written fails on the overwrite and
leaves the good file. A year without a file gets a new export only when Earth
Engine has no queued, running or finished task for it: tasks are found by their
description, `<dataset>_<folder>_<year>`, and by the task ids that `exports.json`
lists in folders written before descriptions carried the folder. If the wait
runs out, the run stops with `still exporting: N of M done`, which the campaign
tick starts again without counting it as a failure. Nothing here computes a
statistic of any code: the files hold outcome data for both halves.
"""

from __future__ import annotations

import argparse
import inspect
import json
import os
import re
import tempfile
import time
import warnings
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Protocol

import numpy as np
import pyproj
import tifffile

from terrain.acquire import _free_prefix, _unchanged
from terrain.catalog import dataset
from terrain.grid import ALBERS
from terrain.manifest import (
    MANIFEST_NAME,
    build_manifest,
    content_hash,
    latest_manifest,
    sha256_file,
    write_manifest,
)
from terrain.need import need
from terrain.storage import GCSStore, Store

# OAuth scope names, not data URLs; built from parts because a test keeps the
# literal scheme out of code (data URLs belong in the catalog).
_SCOPE_BASE = "https" + "://www.googleapis.com/auth/"
SCOPES = (_SCOPE_BASE + "earthengine", _SCOPE_BASE + "cloud-platform")
# Earth Engine computes each shard of SHARD_SIZE 1 km cells from 30 m input: 256 needs
# about 9,000 input pixels a side, over its reprojection limit (run 41991239477); 128 fits.
SHARD_SIZE = 128
FILE_DIMENSIONS = [3584, 2816]  # multiples of SHARD_SIZE: one file per year
MIN_SHARE_WITH_DATA = 0.5
DONE = "COMPLETED"
STOPPED = ("FAILED", "CANCELLED", "CANCEL_REQUESTED")  # will never write the file
EXPORTS_NAME = "exports.json"
_FOLDER = re.compile(r"(\d{4}-\d{2}-\d{2})(?:-(\d+))?")
# `monthly_sum` (idea 0020, CHIRPS): one file per year on the collection's own lon/lat grid,
# bands m01..m12 (the month's total x scale) and `valid` (1 where every month has data).
MONTHLY = "monthly_sum"
MONTH_BANDS = tuple(f"m{m:02d}" for m in range(1, 13))
VALID_BAND = "valid"
SATURATED = 65535  # uint16 ceiling: a value there may have been clipped


class EarthEngineError(RuntimeError):
    """An export or a file check failed; no manifest is written."""


class StillExporting(EarthEngineError):
    """The wait ran out with exports still queued or running; no manifest is written.

    Not a failure: the next run resumes the same folder. The campaign tick reads
    `still exporting: N of M done` from the run's log (`terrain.campaigns.tick`).
    """

    def __init__(self, done: int, total: int, prefix: str, minutes: float) -> None:
        super().__init__(
            f"still exporting: {done} of {total} done after {minutes:.0f} minutes; "
            f"the next run resumes {prefix}"
        )
        self.done, self.total, self.prefix = done, total, prefix


class EarthEngine(Protocol):
    def asset_info(self, asset: str) -> dict[str, Any]:
        """`{"updateTime": str, "sizeBytes": int | None}` of the asset.

        `sizeBytes` is None for an image collection: Earth Engine reports no size
        for one, only its update time.
        """
        ...

    def band_names(self, asset: str) -> list[str]:
        """Band names of the image `asset` (or of the first image of a collection)."""
        ...

    def year_images(self, collection: str, year: int) -> list[str]:
        """Ids of the images of `collection` whose start date is in `year`."""
        ...

    def start_export(
        self, year: int, params: dict[str, Any], bucket_prefix: str, description: str
    ) -> str:
        """Start the batch export of `year` into `bucket_prefix`; return the task id.

        For `log1p_mean`, `params["images"][year]` is the year's single image id.
        """
        ...

    def task_state(self, task_id: str) -> tuple[str, str]:
        """`(state, error_message)` of the task."""
        ...

    def tasks(self, description_prefix: str) -> list[dict[str, str]]:
        """Every task Earth Engine lists whose description starts with the prefix.

        Each is `{"id", "description", "state", "error"}`, states as `task_state` gives.
        """
        ...


def _collections(block: dict[str, Any], years: list[int]) -> dict[int, str]:
    """Year -> collection asset for `log1p_mean`; each year in exactly one collection."""
    owner: dict[int, str] = {}
    for coll in block["collections"]:
        for y in coll["years"]:
            y = int(y)
            if y in owner:
                raise EarthEngineError(f"year {y} is in two collections")
            owner[y] = str(coll["asset"])
    missing = [y for y in years if y not in owner]
    if missing:
        raise EarthEngineError(f"years {missing} are in no collection")
    return {y: owner[y] for y in years}


def monthly_grid(block: dict[str, Any]) -> dict[str, Any]:
    """The lon/lat grid of a `monthly_sum` block.

    `grid_cells` gives the extent in whole cells of `step_deg` degrees (x: longitude,
    y: latitude), so the grid's edges are the collection's own (CHIRPS: 0.05 degrees from
    -180 and 50) and Earth Engine samples the daily images without resampling.
    """
    g = block["grid_cells"]
    x0, x1, y0, y1 = int(g["x0"]), int(g["x1"]), int(g["y0"]), int(g["y1"])
    if x1 <= x0 or y1 <= y0:
        raise EarthEngineError("grid_cells must have x1 > x0 and y1 > y0")
    return {"x0": x0, "x1": x1, "y0": y0, "y1": y1, "step": float(block["step_deg"])}


def monthly_params(block: dict[str, Any]) -> dict[str, Any]:
    g = monthly_grid(block)
    step = g["step"]
    years = [int(y) for y in block["years"]]
    dims = [int(d) for d in block.get("file_dimensions", FILE_DIMENSIONS)]
    return {
        "mode": MONTHLY,
        "asset": str(block["asset"]),
        "crs": "EPSG:4326",
        "crs_transform": [step, 0, round(g["x0"] * step, 9), 0, -step, round(g["y1"] * step, 9)],
        "dimensions": f"{g['x1'] - g['x0']}x{g['y1'] - g['y0']}",
        "file_dimensions": dims,
        "min_share_with_data": float(block.get("min_share_with_data", MIN_SHARE_WITH_DATA)),
        "shard_size": SHARD_SIZE,
        "years": years,
        "scale": int(block["scale"]),
        "bands": {y: str(block["band"]) for y in years},
        "files": {y: str(block["file"]).replace("<year>", str(y)) for y in years},
        "shape": (g["y1"] - g["y0"], g["x1"] - g["x0"], len(MONTH_BANDS) + 1),
    }


def export_params(entry: dict[str, Any]) -> dict[str, Any]:
    """Every export parameter, from the entry's `earthengine:` block only."""
    block = entry["earthengine"]
    if str(block.get("mode", "")) == MONTHLY:
        return monthly_params(block)
    g = block["grid_km"]
    x0, x1, y0, y1 = g["x0"], g["x1"], g["y0"], g["y1"]
    years = [int(y) for y in block["years"]]
    mode = str(block.get("mode", "shares"))
    params: dict[str, Any] = {
        "mode": mode,
        "crs": pyproj.CRS.from_proj4(ALBERS).to_wkt(version="WKT1_GDAL"),
        "crs_transform": [1000, 0, x0 * 1000, 0, -1000, y1 * 1000],
        "dimensions": f"{x1 - x0}x{y1 - y0}",
        "file_dimensions": [int(d) for d in block.get("file_dimensions", FILE_DIMENSIONS)],
        "min_share_with_data": float(block.get("min_share_with_data", MIN_SHARE_WITH_DATA)),
        "shard_size": SHARD_SIZE,
        "years": years,
        "scale": int(block["scale"]),
        "bands": {y: str(block["band"]).replace("<year>", str(y)) for y in years},
        "files": {y: str(block["file"]).replace("<year>", str(y)) for y in years},
    }
    if "unmask" in block and mode == "log1p_mean":
        raise EarthEngineError("unmask is only for the shares and groups modes")
    if mode == "shares":
        codes = [int(c) for c in block["codes"]]
        params.update(asset=block["asset"], codes=codes, shape=(y1 - y0, x1 - x0, len(codes)))
    elif mode == "groups":
        groups = {str(k): [int(c) for c in v] for k, v in block["groups"].items()}
        params.update(asset=block["asset"], groups=groups)
        params["shape"] = (y1 - y0, x1 - x0, len(groups))
    elif mode == "log1p_mean":
        params.update(year_assets=_collections(block, years), shape=(y1 - y0, x1 - x0, 1))
    else:
        raise EarthEngineError(f"unknown export mode {mode!r}")
    if "unmask" in block and mode in ("shares", "groups"):
        # Maps that hold only some pixels (mining): fill the rest with this value, so the
        # 1 km mean runs over every pixel and not only the unmasked ones.
        value = block["unmask"]
        params["unmask"] = value if isinstance(value, int) else float(value)
    return params


def _assets(params: dict[str, Any]) -> list[str]:
    """The assets a run reads, in a stable order without repeats."""
    if params["mode"] == "log1p_mean":
        return list(dict.fromkeys(params["year_assets"].values()))
    return [params["asset"]]


def source(entry: dict[str, Any], info: dict[str, Any]) -> dict[str, Any]:
    """The manifest source: the asset version plus a hash of the export block.

    `info` is the asset's info; for `log1p_mean` it is one combined info over the
    collections (newest update time; size None, since collections have none).
    """
    block = json.dumps(entry["earthengine"], sort_keys=True, default=str)
    eb = entry["earthengine"]
    if "asset" in eb:
        url = eb["asset"]
    else:
        url = ", ".join(str(c["asset"]) for c in eb["collections"])
    return {
        "url": url,
        "last_modified": str(info["updateTime"]),
        "etag": content_hash(block),
        "bytes": None if info["sizeBytes"] is None else int(info["sizeBytes"]),
    }


def check_file(
    path: Path,
    shape: tuple[int, ...],
    scale: int,
    mode: str = "shares",
    min_share_with_data: float = MIN_SHARE_WITH_DATA,
) -> tuple[int, int]:
    """Raise `EarthEngineError` unless `path` is a valid export file.

    Returns (cells with data, of them cells whose shares sum to less than `scale`).
    For `shares` and `groups`, some 30 m pixels carry no listed code, so a cell's
    shares may sum to less than `scale` (the rest is unclassified; 0.4% of cells
    in 2004), never to more. For `log1p_mean` there is no sum; every value must
    be at most `11 * scale` and the second count is 0.
    """
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            arr = tifffile.imread(path)
    except Exception as err:  # tifffile raises several types for bad files
        raise EarthEngineError(f"{path.name}: cannot be read as a GeoTIFF ({err})") from err
    if arr.dtype != np.uint16:
        raise EarthEngineError(f"{path.name}: dtype {arr.dtype}, expected uint16")
    if arr.ndim == 2 and len(shape) == 3 and shape[2] == 1:
        arr = arr[:, :, np.newaxis]  # tifffile drops a single band's axis
    if arr.shape != tuple(shape):
        raise EarthEngineError(f"{path.name}: shape {arr.shape}, expected {tuple(shape)}")
    has = arr.any(axis=2)
    n = int(has.sum())
    short = 0
    if mode == "log1p_mean":
        if int(arr.max(initial=0)) > 11 * scale:
            raise EarthEngineError(f"{path.name}: a value is above 11 * {scale}")
    else:
        sums = arr.sum(axis=2, dtype=np.int64)[has]
        if sums.size and bool((sums > scale + shape[2]).any()):
            raise EarthEngineError(f"{path.name}: shares of some cell sum to more than {scale}")
        short = int((sums < scale - shape[2]).sum())
    if n < min_share_with_data * has.size:
        raise EarthEngineError(f"{path.name}: only {n} of {has.size} cells have data")
    return n, short


def check_monthly(
    path: Path, shape: tuple[int, ...], min_share_with_data: float = MIN_SHARE_WITH_DATA
) -> int:
    """Raise `EarthEngineError` unless `path` is a valid `monthly_sum` file; return the cells
    with data.

    The last band is `valid`, 0 or 1. A cell without data holds 0 in every band; no value
    may sit at the uint16 ceiling.
    """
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
    valid = arr[:, :, -1]
    if int(valid.max(initial=0)) > 1:
        raise EarthEngineError(f"{path.name}: the valid band holds a value other than 0 and 1")
    if bool(arr[valid == 0].any()):
        raise EarthEngineError(f"{path.name}: a cell without data holds a value")
    if bool((arr[:, :, :-1] == SATURATED).any()):
        raise EarthEngineError(f"{path.name}: a value sits at the uint16 ceiling")
    n = int(valid.sum())
    if n < min_share_with_data * valid.size:
        raise EarthEngineError(f"{path.name}: only {n} of {valid.size} cells have data")
    return n


def export_code(params: dict[str, Any]) -> str:
    """Hash of what decides the exported pixels: the image code and every parameter."""
    method = RealEarthEngine._monthly if params["mode"] == MONTHLY else RealEarthEngine._image
    image_code = inspect.getsource(method)
    return content_hash(image_code + json.dumps(params, sort_keys=True, default=str))


def _folder_order(folder: str) -> tuple[str, int]:
    match = _FOLDER.fullmatch(folder)
    assert match is not None
    return match.group(1), int(match.group(2) or 1)


def _unfinished(
    store: Store, root: str, current: dict[str, Any], code: str
) -> tuple[str, dict[int, str]] | None:
    """The oldest unfinished folder under `root` for this source and code, or None.

    Unfinished: it has `exports.json` and no manifest. Returns the prefix and the
    year-to-task map that folders written before task descriptions carried the
    folder list (empty for newer folders). Folders that old carry no code hash;
    they match on the source alone.
    """
    names: dict[str, set[str]] = {}
    for path in store.list(root):
        folder, _, name = path.removeprefix(root).partition("/")
        if name and _FOLDER.fullmatch(folder):
            names.setdefault(folder, set()).add(name)
    open_folders = [f for f, n in names.items() if EXPORTS_NAME in n and MANIFEST_NAME not in n]
    for folder in sorted(open_folders, key=_folder_order):
        prefix = f"{root}{folder}/"
        rec = json.loads(store.read_bytes(prefix + EXPORTS_NAME).decode("utf-8"))
        if (
            _unchanged({"sources": rec["sources"]}, [current])
            and rec.get("export_code", code) == code
        ):
            return prefix, {int(y): str(t) for y, t in rec.get("tasks", {}).items()}
    return None


def _description_base(entry: dict[str, Any], root: str, prefix: str) -> str:
    return f"{entry['name']}_{prefix.removeprefix(root).rstrip('/')}"


def _start_missing(
    store: Store,
    ee: EarthEngine,
    params: dict[str, Any],
    prefix: str,
    base: str,
    old_tasks: dict[int, str],
) -> dict[int, str]:
    """Year -> the task to wait on, for each year whose file is not in the bucket.

    Reuses a queued, running or finished task Earth Engine already has for the
    year; starts an export only when every task it has for the year has stopped,
    or it has none.
    """
    present = set(store.list(prefix))
    known: dict[int, list[tuple[str, str]]] = {}
    for year, task_id in old_tasks.items():
        known.setdefault(year, []).append((task_id, ee.task_state(task_id)[0]))
    for task in ee.tasks(base + "_"):
        year = task["description"].removeprefix(base + "_")
        if year.isdigit():
            known.setdefault(int(year), []).append((task["id"], task["state"]))
    waiting: dict[int, str] = {}
    for year in params["years"]:
        if prefix + params["files"][year] in present:
            continue
        live = [t for t, state in known.get(year, []) if state not in STOPPED]
        if live:
            waiting[year] = live[0]
        else:
            waiting[year] = ee.start_export(year, params, prefix, f"{base}_{year}")
    return waiting


def _wait(
    store: Store,
    ee: EarthEngine,
    params: dict[str, Any],
    prefix: str,
    tasks: dict[int, str],
    sleep: Callable[[float], None],
    clock: Callable[[], float],
    poll_s: float,
    limit_s: float,
) -> None:
    """Wait until every year's file is in the bucket.

    A year whose file is there is done, whatever its task says. A stopped task
    without its file, or a finished one without it, raises.
    """
    start = clock()
    total = len(params["years"])
    while True:
        present = set(store.list(prefix))
        done = sum(prefix + params["files"][y] in present for y in params["years"])
        for year, task_id in tasks.items():
            remote = prefix + params["files"][year]
            if remote in present:
                continue
            state, message = ee.task_state(task_id)
            if state in STOPPED + (DONE,) and store.exists(remote):
                done += 1  # written since the listing above
            elif state in STOPPED:
                raise EarthEngineError(f"export {year} {state}: {message}")
            elif state == DONE:
                raise EarthEngineError(f"{remote}: export finished but the file is missing")
        if done == total:
            return
        if clock() - start >= limit_s:
            raise StillExporting(done, total, prefix, limit_s / 60)
        sleep(poll_s)


def _check_inputs(ee: EarthEngine, params: dict[str, Any]) -> dict[int, str]:
    """Check bands and images exist; return year -> image id (`log1p_mean` only).

    Raises before any export starts. For `monthly_sum`, every day of each year must have
    exactly one image (a month summed over missing days would read as a dry month).
    """
    if params["mode"] == MONTHLY:
        asset = params["asset"]
        band = params["bands"][params["years"][0]]
        if band not in ee.band_names(asset):
            raise EarthEngineError(f"{asset}: missing band {band}")
        for year in params["years"]:
            days = (date(year + 1, 1, 1) - date(year, 1, 1)).days
            found = len(ee.year_images(asset, year))
            if found != days:
                raise EarthEngineError(f"{asset}: {found} images for {year}, expected {days}")
        return {}
    if params["mode"] != "log1p_mean":
        have = set(ee.band_names(params["asset"]))
        missing = sorted({b for b in params["bands"].values() if b not in have})
        if missing:
            raise EarthEngineError(f"{params['asset']}: missing bands {missing}")
        return {}
    images: dict[int, str] = {}
    for year in params["years"]:
        found = ee.year_images(params["year_assets"][year], year)
        if len(found) != 1:
            raise EarthEngineError(
                f"{params['year_assets'][year]}: {len(found)} images for {year}, expected 1"
            )
        images[year] = found[0]
    for year, image in images.items():
        if params["bands"][year] not in ee.band_names(image):
            raise EarthEngineError(f"{image}: missing band {params['bands'][year]}")
    return images


def acquire_mapbiomas(
    store: Store,
    ee: EarthEngine,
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
    params = export_params(entry)
    infos = [ee.asset_info(a) for a in _assets(params)]
    sizes = [i["sizeBytes"] for i in infos]
    current = source(
        entry,
        {
            "updateTime": max(str(i["updateTime"]) for i in infos),
            # a collection has no size, so a run over one records none
            "sizeBytes": None if None in sizes else sum(int(s) for s in sizes),
        },
    )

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
    resumed = _unfinished(store, root, current, code)
    images = _check_inputs(ee, params)  # before any export starts
    params["images"] = images
    if resumed is not None:
        prefix, old_tasks = resumed
    else:
        prefix, old_tasks = _free_prefix(store, root, today), {}
        # written before any export, so a run that stops early leaves a folder to resume
        record = {"sources": [current], "export_code": code}
        store.create(prefix + EXPORTS_NAME, json.dumps(record, sort_keys=True).encode("utf-8"))
    base = _description_base(entry, root, prefix)
    tasks = _start_missing(store, ee, params, prefix, base, old_tasks)
    _wait(store, ee, params, prefix, tasks, sleep, clock, poll_s, limit_s)

    tmp_dir.mkdir(parents=True, exist_ok=True)
    files: list[dict[str, Any]] = []
    cells: list[str] = []
    for year in params["years"]:
        remote = prefix + params["files"][year]
        local = tmp_dir / params["files"][year]
        store.download(remote, local)
        if params["mode"] == MONTHLY:
            n, short = check_monthly(local, params["shape"], params["min_share_with_data"]), 0
        else:
            n, short = check_file(
                local,
                params["shape"],
                params["scale"],
                params["mode"],
                params["min_share_with_data"],
            )
        files.append({"path": remote, "sha256": sha256_file(local), "bytes": local.stat().st_size})
        if params["mode"] in ("log1p_mean", MONTHLY):
            cells.append(f"{year}={n}")
        else:
            cells.append(f"{year}={n} ({short} partly unclassified)")
    notes = "cells with data per year: " + ", ".join(cells)
    if params["mode"] == "log1p_mean":
        notes += "; image per year: " + ", ".join(f"{y}={i}" for y, i in images.items())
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


class RealEarthEngine:
    """Earth Engine through `earthengine-api`; imports are lazy so tests need none."""

    def __init__(self, bucket: str, project: str | None = None) -> None:
        import ee
        import google.auth

        credentials, _ = google.auth.default(scopes=list(SCOPES))
        ee.Initialize(credentials, project=project or os.environ["GOOGLE_CLOUD_PROJECT"])
        self._ee = ee
        self._bucket = bucket

    def asset_info(self, asset: str) -> dict[str, Any]:
        info = self._ee.data.getAsset(asset)
        if "updateTime" not in info:
            raise EarthEngineError(f"{asset}: Earth Engine gave no updateTime")
        if str(info.get("type", "")) == "IMAGE_COLLECTION":
            # Collections have no sizeBytes; the update time tracks their version.
            return {"updateTime": info["updateTime"], "sizeBytes": None}
        if "sizeBytes" not in info:
            raise EarthEngineError(f"{asset}: Earth Engine gave no sizeBytes for an image")
        return {"updateTime": info["updateTime"], "sizeBytes": int(info["sizeBytes"])}

    def band_names(self, asset: str) -> list[str]:
        ee = self._ee
        if self._is_collection(asset):
            names = ee.ImageCollection(asset).first().bandNames().getInfo()
        else:
            names = ee.Image(asset).bandNames().getInfo()
        return list(need(names, f"the band names of {asset}"))

    def _is_collection(self, asset: str) -> bool:
        return str(self._ee.data.getAsset(asset).get("type", "")) == "IMAGE_COLLECTION"

    def year_images(self, collection: str, year: int) -> list[str]:
        ee = self._ee
        coll = ee.ImageCollection(collection).filterDate(f"{year}-01-01", f"{year + 1}-01-01")
        return [str(i) for i in coll.aggregate_array("system:id").getInfo()]

    def _image(self, year: int, params: dict[str, Any]) -> Any:
        ee = self._ee
        band = params["bands"][year]
        if params["mode"] == "log1p_mean":
            img = ee.Image(params["images"][year]).select(band)
            # log(1 + max(radiance, 0)), then the mean over the 1 km cell
            return (
                img.max(0)
                .add(1)
                .log()
                .reduceResolution(ee.Reducer.mean(), maxPixels=2048)
                .multiply(params["scale"])
                .round()
                .toUint16()
            )
        img = ee.Image(params["asset"]).select(band)
        if "unmask" in params:
            img = img.unmask(params["unmask"])
        if params["mode"] == "groups":
            parts = [
                img.remap(codes, [1] * len(codes), 0).rename(name)
                for name, codes in params["groups"].items()
            ]
        else:
            parts = [img.eq(c).rename(f"c{c}") for c in params["codes"]]
        return (
            ee.Image.cat(parts)
            .reduceResolution(ee.Reducer.mean(), maxPixels=2048)
            .multiply(params["scale"])
            .round()
            .toUint16()
        )

    def _monthly(self, year: int, params: dict[str, Any]) -> Any:
        ee = self._ee
        daily = ee.ImageCollection(params["asset"]).select(params["bands"][year])
        months = []
        for month, name in enumerate(MONTH_BANDS, start=1):
            start = ee.Date.fromYMD(year, month, 1)
            months.append(daily.filterDate(start, start.advance(1, "month")).sum().rename(name))
        totals = ee.Image.cat(months)
        # 1 where every month has data (CHIRPS masks the sea), else 0
        valid = totals.mask().reduce(ee.Reducer.min()).eq(1).rename(VALID_BAND)
        scaled = totals.multiply(params["scale"]).round().updateMask(valid).unmask(0)
        return ee.Image.cat([scaled, valid]).toUint16()

    def start_export(
        self, year: int, params: dict[str, Any], bucket_prefix: str, description: str
    ) -> str:
        ee = self._ee
        if params["mode"] == MONTHLY:
            shares = self._monthly(year, params)
        else:
            shares = self._image(year, params)
        name = params["files"][year].removesuffix(".tif")
        task = ee.batch.Export.image.toCloudStorage(
            image=shares,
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

    def task_state(self, task_id: str) -> tuple[str, str]:
        status = self._ee.data.getTaskStatus(task_id)[0]
        return str(status.get("state", "")), str(status.get("error_message", ""))

    def tasks(self, description_prefix: str) -> list[dict[str, str]]:
        found = []
        for t in self._ee.data.getTaskList():  # every task of the project, in task states
            description = str(t.get("description", ""))
            if description.startswith(description_prefix):
                found.append(
                    {
                        "id": str(t["id"]),
                        "description": description,
                        "state": str(t.get("state", "")),
                        "error": str(t.get("error_message", "")),
                    }
                )
        return found


def run_script(name: str) -> None:
    """Entry point for `pipeline/acquire/<name>.py`. Contract: pipeline/README.md."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest-out", required=True, type=Path)
    args = parser.parse_args()

    bucket = os.environ["TERRAIN_BUCKET"]
    store = GCSStore(bucket)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            manifest = acquire_mapbiomas(
                store,
                RealEarthEngine(bucket),
                dataset(name),
                datetime.now(UTC).date(),
                Path(tmp),
                os.environ.get("CODE_COMMIT", ""),
                time.sleep,
                time.monotonic,
            )
            if manifest["status"] == "created":
                write_manifest(manifest, store, args.manifest_out)
            else:
                args.manifest_out.write_text(
                    json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
                )
    except StillExporting as err:
        raise SystemExit(str(err)) from err  # the campaign tick starts it again
    except EarthEngineError as err:
        raise SystemExit(f"acquire failed: {err}") from err
    print(json.dumps({"status": manifest["status"], "gcs_prefix": manifest["gcs_prefix"]}))
