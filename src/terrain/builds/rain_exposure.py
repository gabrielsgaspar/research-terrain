"""Monthly municipal precipitation and extreme-rain and drought exposure (idea 0020).

Contract of the output: data/contracts/rain_exposure.md. Decided by the planner under
Gabriel's delegation of 2026-12-03; the rules below are fixed before any platform is read.
Treatment-side data (decisions 0003 and 0011): not split by half.

- Precipitation: a municipality's monthly total is the mean of the CHIRPS cells it overlaps
  (the `chirps_monthly` acquire, 0.05 degree lon/lat cells), each weighted by the area of the
  overlap (degrees squared times the cosine of the cell's centre latitude) and counted only
  where the cell has data (`valid`).
- Window: the 48 months that end with the month before the deadline for registering
  candidacies (`REGISTRATION`): platforms are filed with the registration, so the window
  closes before they are written.
- Normal: both thresholds come from the town's 1981-2010 months only (`NORMAL`), so no
  exposure window (2012-2024) sets its own threshold. The acquire runs 1981-2024.
- Extreme rain: the town's own 99th percentile (`P99`, linear interpolation) of its 360
  monthly totals of the normal. A town is `exposed` if any month of the window is strictly
  above it.
- Drought: the 12-month total ending each month (from December 1981), minus the town's
  mean of such totals ending in the same calendar month within the normal, over their
  standard deviation (`ddof` 1; 30 totals for December, 29 for the other months). A town is
  in `drought` if the anomaly stays below `DROUGHT_Z` for at least `DROUGHT_MONTHS`
  consecutive months within the window: a sustained severe drought. A standardized anomaly,
  not a gamma-fitted SPI: hence "SPI-like". (Tightened from "any month below" before any
  platform was labelled, when that rule marked 66-71% of towns in every window; decided by
  the planner under Gabriel's delegation of 2026-12-03 on treatment-side counts only.)
"""

from __future__ import annotations

import json
import math
import shutil
import warnings
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl
import shapefile
import shapely
import tifffile
from shapely.geometry import shape as to_shapely

from terrain import earthengine
from terrain.builds import polling_place_tenure as tenure
from terrain.builds.polling_place_tenure import BuildError, _fetch, _file, extract_edition
from terrain.manifest import MANIFEST_NAME, build_manifest, content_hash, sha256_file
from terrain.storage import ObjectExistsError, Store

__all__ = ["BuildError", "build"]

DATASET = "rain_exposure"
MONTHLY_FILE = "rain_monthly.parquet"
EXPOSURE_FILE = "rain_exposure.parquet"
BOUNDARIES_FILE = "BR_Municipios_2024.zip"
MUNICIPALITIES_FILE = "municipalities.parquet"
DROPPED = frozenset({"4300001", "4300002"})  # the lagoons of Rio Grande do Sul

# Deadlines for registering candidacies (Law 9,504/1997 art. 11; 2020: Constitutional
# Amendment 107/2020 moved it to 26 September).
REGISTRATION = {2016: date(2016, 8, 15), 2020: date(2020, 9, 26), 2024: date(2024, 8, 15)}
WINDOW_MONTHS = 48
NORMAL = (1981, 2010)  # first and last year of the climate normal the thresholds come from
P99 = 99.0
DROUGHT_Z = -1.5
DROUGHT_MONTHS = 6  # consecutive window months below DROUGHT_Z for `drought`
SPI_MONTHS = 12
MAX_NO_DATA = 5  # municipalities without a single cell with data before the build stops
LOW_SHARE = 0.5  # municipalities with less of their area under data are counted in the notes

MONTHLY_SCHEMA = pl.Schema(
    {
        "cd_ibge": pl.Utf8,
        "year": pl.Int32,
        "month": pl.Int32,
        "precip_mm": pl.Float64,
        "data_share": pl.Float64,
    }
)
EXPOSURE_SCHEMA = pl.Schema(
    {
        "cd_ibge": pl.Utf8,
        "election": pl.Int32,
        "window_start": pl.Utf8,
        "window_end": pl.Utf8,
        "p99_mm": pl.Float64,
        "max_mm": pl.Float64,
        "months_above_p99": pl.Int32,
        "exposed": pl.Boolean,
        "spi12_min": pl.Float64,
        "months_spi12_below": pl.Int32,
        "longest_spi12_run": pl.Int32,
        "drought": pl.Boolean,
    }
)

# Every module whose code decides what this build writes. `earthengine` holds the band
# layout of the acquire files; `polling_place_tenure` the file helpers.
CODE_MODULES = (Path(__file__), Path(earthengine.__file__), Path(tenure.__file__))


def code_sources(modules: tuple[Path, ...] | None = None) -> list[str]:
    return [
        m.read_text(encoding="utf-8") for m in sorted(CODE_MODULES if modules is None else modules)
    ]


def input_hash(
    files: list[dict[str, Any]], block: dict[str, Any], code: list[str] | None = None
) -> str:
    shas = ",".join(sorted(f["sha256"] for f in files))
    sources = code_sources() if code is None else code
    return content_hash(shas, json.dumps(block, sort_keys=True, default=str), *sources)


# --- Months


def month_index(year: int, month: int, first_year: int) -> int:
    return (year - first_year) * 12 + month - 1


def window(election: int) -> tuple[tuple[int, int], tuple[int, int]]:
    """((year, month) of the first month, (year, month) of the last) of the election's window."""
    deadline = REGISTRATION[election]
    end = deadline.year * 12 + deadline.month - 2  # the month before, as year * 12 + month - 1
    start = end - (WINDOW_MONTHS - 1)
    return (start // 12, start % 12 + 1), (end // 12, end % 12 + 1)


def _label(ym: tuple[int, int]) -> str:
    return f"{ym[0]:04d}-{ym[1]:02d}"


# --- Boundaries and cells


def read_boundaries(shp_path: Path) -> dict[str, Any]:
    """Every municipality polygon (SIRGAS 2000 degrees) by `CD_MUN`, without the lagoons."""
    parts: dict[str, list[Any]] = {}
    reader = shapefile.Reader(str(shp_path), encoding="utf-8")
    try:
        for item in reader.iterShapeRecords():
            record, shape = item.record, item.shape
            if record is None or shape is None:
                raise BuildError("the boundaries hold a row without a record or a shape")
            code = str(record.as_dict()["CD_MUN"])
            if code not in DROPPED and shape.points:
                parts.setdefault(code, []).append(to_shapely(shape.__geo_interface__))
    finally:
        reader.close()
    if not parts:
        raise BuildError("the boundaries hold no municipality")
    return {c: g[0] if len(g) == 1 else shapely.union_all(g) for c, g in sorted(parts.items())}


def overlap(polygon: Any, grid: dict[str, Any]) -> tuple[np.ndarray, np.ndarray]:
    """`(offsets, weights)`: the flat `row * columns + column` index of every grid cell the
    polygon overlaps and the overlap's area weight (degrees squared x cos(latitude))."""
    step, x0, y1 = grid["step"], grid["x0"], grid["y1"]
    rows, cols = grid["y1"] - grid["y0"], grid["x1"] - grid["x0"]
    minx, miny, maxx, maxy = polygon.bounds
    c0, c1 = math.floor(minx / step - x0), math.ceil(maxx / step - x0)
    r0, r1 = math.floor(y1 - maxy / step), math.ceil(y1 - miny / step)
    if c0 < 0 or r0 < 0 or c1 > cols or r1 > rows:
        raise BuildError("a municipality reaches outside the CHIRPS grid")
    cc, rr = np.meshgrid(np.arange(c0, c1), np.arange(r0, r1))
    cc, rr = cc.ravel(), rr.ravel()
    left = (x0 + cc) * step
    top = (y1 - rr) * step
    boxes = shapely.box(left, top - step, left + step, top)
    shapely.prepare(polygon)
    area = np.zeros(len(boxes))
    inside = shapely.contains_properly(polygon, boxes)
    area[inside] = step * step
    edge = ~inside & shapely.intersects(polygon, boxes)
    if edge.any():
        area[edge] = shapely.area(shapely.intersection(boxes[edge], polygon))
    weights = area * np.cos(np.radians(top - step / 2))
    keep = weights > 0
    return rr[keep] * cols + cc[keep], weights[keep]


def read_year(path: Path, shape: tuple[int, ...]) -> np.ndarray:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        arr = tifffile.imread(path)
    if arr.dtype != np.uint16 or arr.shape != tuple(shape):
        raise BuildError(f"{path.name}: dtype {arr.dtype} shape {arr.shape}, expected {shape}")
    return arr.reshape(-1, shape[2])


def municipal_months(
    years: list[int],
    read: Callable[[int], np.ndarray],
    owner: np.ndarray,
    offsets: np.ndarray,
    weights: np.ndarray,
    n: int,
    scale: int,
) -> tuple[np.ndarray, np.ndarray]:
    """`(precip, share)`, each (municipalities, months): the weighted mean total in mm (NaN
    where no overlapping cell has data) and the share of the overlap weight with data.

    `read(year)` gives the year's file as (cells, 13); one year is held at a time."""
    months = len(years) * 12
    precip = np.full((n, months), np.nan)
    share = np.zeros((n, months))
    total = np.bincount(owner, weights=weights, minlength=n)
    for i, year in enumerate(years):
        flat = read(year)[offsets]
        w = weights * flat[:, -1]
        den = np.bincount(owner, weights=w, minlength=n)
        for m in range(12):
            num = np.bincount(owner, weights=w * flat[:, m], minlength=n)
            col = i * 12 + m
            with np.errstate(invalid="ignore", divide="ignore"):
                precip[:, col] = np.where(den > 0, num / den / scale, np.nan)
            share[:, col] = den / total
    return precip, share


# --- Exposure rules


def normal_columns(months: int, first_year: int) -> np.ndarray:
    """True for the month columns whose year is inside `NORMAL`."""
    year = first_year + np.arange(months) // 12
    return (year >= NORMAL[0]) & (year <= NORMAL[1])


def spi_like(precip: np.ndarray, first_year: int) -> np.ndarray:
    """12-month totals standardized within each row by calendar end month, with the mean and
    standard deviation of the totals ending inside `NORMAL`; NaN before the first full 12
    months and where a calendar month's standard deviation is 0."""
    n, months = precip.shape
    normal = normal_columns(months, first_year)
    sums = np.full((n, months), np.nan)
    if months >= SPI_MONTHS:
        csum = np.cumsum(np.concatenate([np.zeros((n, 1)), precip], axis=1), axis=1)
        sums[:, SPI_MONTHS - 1 :] = csum[:, SPI_MONTHS:] - csum[:, : months - SPI_MONTHS + 1]
    z = np.full((n, months), np.nan)
    for cal in range(12):
        cols = np.arange(cal, months, 12)
        block = sums[:, cols]
        base = block[:, normal[cols]]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            mean = np.nanmean(base, axis=1, keepdims=True)
            sd = np.nanstd(base, axis=1, ddof=1, keepdims=True)
        with np.errstate(invalid="ignore", divide="ignore"):
            z[:, cols] = np.where(sd > 0, (block - mean) / sd, np.nan)
    return z


def longest_run(mask: np.ndarray) -> np.ndarray:
    """Per row, the longest run of consecutive True values."""
    n, months = mask.shape
    run = np.zeros(n, dtype=np.int64)
    best = np.zeros(n, dtype=np.int64)
    for t in range(months):
        run = np.where(mask[:, t], run + 1, 0)
        best = np.maximum(best, run)
    return best


def exposure_rows(
    codes: list[str], precip: np.ndarray, first_year: int, elections: list[int]
) -> pl.DataFrame:
    months = precip.shape[1]
    normal = normal_columns(months, first_year)
    if first_year > NORMAL[0] or first_year + months // 12 - 1 < NORMAL[1]:
        raise BuildError(f"the acquired months do not cover the {NORMAL[0]}-{NORMAL[1]} normal")
    has = ~np.isnan(precip).any(axis=1)
    p99 = np.full(len(codes), np.nan)
    if has.any():
        p99[has] = np.percentile(precip[has][:, normal], P99, axis=1, method="linear")
    z = spi_like(precip, first_year)
    frames = []
    for election in elections:
        start, end = window(election)
        a = month_index(*start, first_year)
        b = month_index(*end, first_year) + 1
        if a < 0 or b > precip.shape[1]:
            raise BuildError(f"the {election} window is outside the acquired months")
        win, zwin = precip[:, a:b], z[:, a:b]
        above = (win > p99[:, None]).sum(axis=1)
        below = (zwin < DROUGHT_Z).sum(axis=1)
        streak = longest_run(zwin < DROUGHT_Z)
        if np.isnan(zwin[has]).any():
            raise BuildError(f"the {election} window has a month without a 12-month anomaly")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            max_mm, zmin = np.nanmax(win, axis=1), np.nanmin(zwin, axis=1)
        frames.append(
            pl.DataFrame(
                {
                    "cd_ibge": codes,
                    "election": [election] * len(codes),
                    "window_start": [_label(start)] * len(codes),
                    "window_end": [_label(end)] * len(codes),
                    "p99_mm": p99,
                    "max_mm": max_mm,
                    "months_above_p99": above,
                    "exposed": above > 0,
                    "spi12_min": zmin,
                    "months_spi12_below": below,
                    "longest_spi12_run": streak,
                    "drought": streak >= DROUGHT_MONTHS,
                },
                schema_overrides={
                    "months_above_p99": pl.Int32,
                    "months_spi12_below": pl.Int32,
                    "longest_spi12_run": pl.Int32,
                },
            ).with_columns(
                # a town without data in every month has no exposure, not "unexposed"
                *(
                    pl.when(pl.Series(has)).then(pl.col(c)).otherwise(None).alias(c)
                    for c in EXPOSURE_SCHEMA
                    if c not in ("cd_ibge", "election", "window_start", "window_end")
                )
            )
        )
    out = pl.concat(frames).with_columns(pl.col("election").cast(pl.Int32))
    out = out.with_columns(pl.col(c).fill_nan(None) for c in ("p99_mm", "max_mm", "spi12_min"))
    return out.select(list(EXPOSURE_SCHEMA)).cast(EXPOSURE_SCHEMA).sort("cd_ibge", "election")


# --- Build


def build(
    store: Store,
    chirps_manifest: dict[str, Any],
    boundaries_manifest: dict[str, Any],
    municipalities_manifest: dict[str, Any],
    chirps_block: dict[str, Any],
    *,
    derived_root: str,
    tmp_dir: Path,
    elections: tuple[int, ...] = tuple(sorted(REGISTRATION)),
    code_commit: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build the two Parquet files into `<derived_root><hash>/`; return the manifest.

    `chirps_block` is the `earthengine:` block of the `chirps_monthly` catalog entry. When
    the output path already has a manifest, nothing is read or written and the status is
    `unchanged`. Everything is built and checked locally before any upload.
    """
    params = earthengine.monthly_params(chirps_block)
    grid = earthengine.monthly_grid(chirps_block)
    years = sorted(params["years"])
    if years != list(range(years[0], years[-1] + 1)):
        raise BuildError("the acquired years are not consecutive")
    year_entries = {y: _file(chirps_manifest, "/" + params["files"][y]) for y in years}
    boundaries_entry = _file(boundaries_manifest, "/" + BOUNDARIES_FILE)
    municipalities_entry = _file(municipalities_manifest, "/" + MUNICIPALITIES_FILE)
    entries = [*year_entries.values(), boundaries_entry, municipalities_entry]
    prefix = f"{derived_root}{input_hash(entries, chirps_block)}/"
    if store.exists(prefix + MANIFEST_NAME):
        existing = json.loads(store.read_bytes(prefix + MANIFEST_NAME))
        existing["status"] = "unchanged"
        return existing

    path = _fetch(store, municipalities_entry, tmp_dir)
    munis = pl.read_parquet(path, columns=["cd_ibge"]).sort("cd_ibge")
    path.unlink(missing_ok=True)
    if munis["cd_ibge"].is_duplicated().any():
        raise BuildError("a municipality appears twice in the municipalities table")
    codes = munis["cd_ibge"].to_list()

    zip_path = _fetch(store, boundaries_entry, tmp_dir)
    work = tmp_dir / "boundaries"
    work.mkdir(exist_ok=True)
    polygons = read_boundaries(extract_edition(zip_path, work))
    shutil.rmtree(work, ignore_errors=True)
    zip_path.unlink(missing_ok=True)
    missing = sorted(set(codes) - set(polygons))
    if missing:
        raise BuildError(f"{len(missing)} municipalities have no polygon")

    owners, offsets, weights = [], [], []
    for i, code in enumerate(codes):
        off, w = overlap(polygons[code], grid)
        owners.append(np.full(len(off), i))
        offsets.append(off)
        weights.append(w)
    owner = np.concatenate(owners)
    flat_offsets = np.concatenate(offsets)
    flat_weights = np.concatenate(weights)

    def load(year: int) -> np.ndarray:
        path = _fetch(store, year_entries[year], tmp_dir)
        try:
            return read_year(path, params["shape"])
        finally:
            path.unlink(missing_ok=True)

    precip, share = municipal_months(
        years, load, owner, flat_offsets, flat_weights, len(codes), params["scale"]
    )

    no_data = [c for c, row in zip(codes, precip, strict=True) if np.isnan(row).all()]
    gaps = [
        c for c, row in zip(codes, precip, strict=True) if np.isnan(row).any() and c not in no_data
    ]
    if len(no_data) + len(gaps) > MAX_NO_DATA:
        raise BuildError(
            f"{len(no_data)} municipalities have no CHIRPS data and {len(gaps)} lack some "
            f"months (at most {MAX_NO_DATA} in all)"
        )
    low = int((share.min(axis=1) < LOW_SHARE).sum())

    n, months = precip.shape
    monthly = pl.DataFrame(
        {
            "cd_ibge": np.repeat(np.array(codes, dtype=object), months),
            "year": np.tile(np.repeat(np.array(years), 12), n),
            "month": np.tile(np.arange(1, 13), n * len(years)),
            "precip_mm": precip.ravel(),
            "data_share": share.ravel(),
        }
    ).with_columns(pl.col("precip_mm").fill_nan(None))
    monthly = monthly.cast(MONTHLY_SCHEMA).select(list(MONTHLY_SCHEMA))
    exposure = exposure_rows(codes, precip, years[0], list(elections))

    out = tmp_dir / "out"
    out.mkdir(exist_ok=True)
    files = []
    for name, frame in ((MONTHLY_FILE, monthly), (EXPOSURE_FILE, exposure)):
        local = out / name
        frame.write_parquet(local, compression="zstd")
        try:
            store.create(prefix + name, local)
        except ObjectExistsError as err:
            raise BuildError(f"{prefix + name} already exists; nothing more was written") from err
        files.append(
            {"path": prefix + name, "sha256": sha256_file(local), "bytes": local.stat().st_size}
        )

    notes = [
        f"municipalities={n}, months={months} ({years[0]}-01 to {years[-1]}-12)",
        f"thresholds from the {NORMAL[0]}-{NORMAL[1]} normal; exposed: a window month above "
        f"the p{P99:g}; drought: at least {DROUGHT_MONTHS} consecutive window months with the "
        f"12-month anomaly below {DROUGHT_Z}",
        f"cells_overlapped={len(np.unique(flat_offsets))}",
        f"no_data={len(no_data)} ({', '.join(no_data) or 'none'}), "
        f"some_months_missing={len(gaps)} ({', '.join(gaps) or 'none'})",
        f"under_{LOW_SHARE:.0%}_of_area_with_data={low}",
    ]
    for election in elections:
        e = exposure.filter(pl.col("election") == election)
        start, end = window(election)
        notes.append(
            f"{election} window {_label(start)} to {_label(end)}: "
            f"exposed={int(e['exposed'].sum())}, drought={int(e['drought'].sum())}, "
            f"both={int((e['exposed'] & e['drought']).sum())}, "
            f"neither={int((~e['exposed'] & ~e['drought']).sum())}, "
            f"any_month_below={int((e['months_spi12_below'] > 0).sum())}"
        )
    return build_manifest(
        dataset=DATASET,
        stage="build",
        status="created",
        gcs_prefix=prefix,
        files=files,
        inputs=[
            m["gcs_prefix"] + MANIFEST_NAME
            for m in (chirps_manifest, boundaries_manifest, municipalities_manifest)
        ],
        notes="; ".join(notes),
        code_commit=code_commit,
        created_at=created_at,
    )
