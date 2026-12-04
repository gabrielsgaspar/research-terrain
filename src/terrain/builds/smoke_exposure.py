"""Smoke over each municipality before the 2024 election, and local fire (idea 0023).

Contract of the output: data/contracts/smoke_exposure.md. Rules decided by the planner
under Gabriel's delegation of 2026-12-03, fixed before any vote is read. Treatment-side
data (decisions 0003 and 0011): not split by half.

- Window: 25 August to 5 October of each year 2016-2024 (the `modis_smoke` acquire), the
  six weeks before the 6 October 2024 election.
- AOD: a municipality's mean is the mean of the `modis_smoke` cells (0.05 degrees) its
  polygon overlaps, each weighted by the overlap's area (degrees squared x cos(latitude),
  as in `terrain.builds.rain_exposure`) times the cell's share of 1 km pixels with a
  clear-sky retrieval (`aod_share`), so a pixel without a retrieval is missing, never
  zero. Null if no overlapped cell has AOD data.
- Exposure: `aod_diff` is the 2024 mean minus the 2020 mean; `aod_diff_base` is the 2024
  mean minus the mean of 2016-2023 (a check on 2020 being an odd year).
- Local fire: `local_fire` when the burned share of the town's area inside the window is
  at least `LOCAL_FIRE_SHARE` in 2024 or in 2020 (MODIS MCD64A1): those towns' smoke may
  be their own fire, so analyses drop them.
"""

from __future__ import annotations

import json
import shutil
import warnings
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl
import tifffile

from terrain import earthengine, earthengine_smoke
from terrain.builds import polling_place_tenure as tenure
from terrain.builds import rain_exposure
from terrain.builds.polling_place_tenure import BuildError, _fetch, _file, extract_edition
from terrain.manifest import MANIFEST_NAME, build_manifest, content_hash, sha256_file
from terrain.profile import write_profile
from terrain.storage import ObjectExistsError, Store

__all__ = ["BuildError", "build"]

DATASET = "smoke_exposure"
YEARS_FILE = "smoke_years.parquet"
EXPOSURE_FILE = "smoke_exposure.parquet"
BOUNDARIES_FILE = rain_exposure.BOUNDARIES_FILE
MUNICIPALITIES_FILE = rain_exposure.MUNICIPALITIES_FILE

ELECTION = 2024
BASE = 2020
CHECK_YEARS = tuple(range(2016, 2024))  # the 2016-2023 mean of `aod_diff_base`
LOCAL_FIRE_SHARE = 0.01
TOLERANCE = 1e-9  # a share at the rule itself counts, whatever the float rounding
AOD_UNITS = 1000  # the acquire's `aod` band is AOD x 1000
MAX_NO_DATA = 5  # towns without AOD data in 2020 or 2024 before the build stops
LOW_SHARE = 0.5  # towns with less of their area under AOD data are counted in the notes

YEARS_SCHEMA = pl.Schema(
    {
        "cd_ibge": pl.Utf8,
        "year": pl.Int32,
        "aod": pl.Float64,
        "aod_data_share": pl.Float64,
        "burned_share": pl.Float64,
    }
)
EXPOSURE_SCHEMA = pl.Schema(
    {
        "cd_ibge": pl.Utf8,
        "aod_2024": pl.Float64,
        "aod_2020": pl.Float64,
        "aod_2016_2023": pl.Float64,
        "aod_diff": pl.Float64,
        "aod_diff_base": pl.Float64,
        "aod_data_share_2024": pl.Float64,
        "aod_data_share_2020": pl.Float64,
        "burned_share_2024": pl.Float64,
        "burned_share_2020": pl.Float64,
        "local_fire": pl.Boolean,
    }
)

# Every module whose code decides what this build writes: the acquire's band layout
# (`earthengine_smoke`, which takes its grid from `earthengine`), the town overlaps
# (`rain_exposure`) and the file helpers (`polling_place_tenure`).
CODE_MODULES = (
    Path(__file__),
    Path(earthengine_smoke.__file__),
    Path(earthengine.__file__),
    Path(rain_exposure.__file__),
    Path(tenure.__file__),
)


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


def read_year(path: Path, shape: tuple[int, ...]) -> np.ndarray:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        arr = tifffile.imread(path)
    if arr.dtype != np.uint16 or arr.shape != tuple(shape):
        raise BuildError(f"{path.name}: dtype {arr.dtype} shape {arr.shape}, expected {shape}")
    return arr.reshape(-1, shape[2])


def town_year(
    flat: np.ndarray, owner: np.ndarray, weights: np.ndarray, n: int, scale: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """`(aod, aod_data_share, burned_share)` per town for one year's cells (cells, 3), each
    already cut to the overlaps (`owner[i]` is the town of overlap `i`)."""
    total = np.bincount(owner, weights=weights, minlength=n)
    seen = weights * flat[:, 1] / scale
    den = np.bincount(owner, weights=seen, minlength=n)
    num = np.bincount(owner, weights=seen * flat[:, 0], minlength=n)
    burned = np.bincount(owner, weights=weights * flat[:, 2] / scale, minlength=n)
    with np.errstate(invalid="ignore", divide="ignore"):
        aod = np.where(den > 0, num / den / AOD_UNITS, np.nan)
        return aod, den / total, burned / total


def exposure_rows(codes: list[str], years: pl.DataFrame) -> pl.DataFrame:
    def year(y: int, column: str, name: str) -> pl.DataFrame:
        return years.filter(pl.col("year") == y).select("cd_ibge", pl.col(column).alias(name))

    base = (
        years.filter(pl.col("year").is_in(CHECK_YEARS))
        .group_by("cd_ibge")
        .agg(
            # a town missing any 2016-2023 year has no mean
            pl.when(pl.col("aod").null_count() == 0)
            .then(pl.col("aod").mean())
            .otherwise(None)
            .alias("aod_2016_2023")
        )
    )
    out = pl.DataFrame({"cd_ibge": codes})
    for frame in (
        year(ELECTION, "aod", "aod_2024"),
        year(BASE, "aod", "aod_2020"),
        base,
        year(ELECTION, "aod_data_share", "aod_data_share_2024"),
        year(BASE, "aod_data_share", "aod_data_share_2020"),
        year(ELECTION, "burned_share", "burned_share_2024"),
        year(BASE, "burned_share", "burned_share_2020"),
    ):
        out = out.join(frame, on="cd_ibge", how="left")
    out = out.with_columns(
        (pl.col("aod_2024") - pl.col("aod_2020")).alias("aod_diff"),
        (pl.col("aod_2024") - pl.col("aod_2016_2023")).alias("aod_diff_base"),
        (
            (pl.col("burned_share_2024") >= LOCAL_FIRE_SHARE - TOLERANCE)
            | (pl.col("burned_share_2020") >= LOCAL_FIRE_SHARE - TOLERANCE)
        ).alias("local_fire"),
    )
    return out.select(list(EXPOSURE_SCHEMA)).cast(EXPOSURE_SCHEMA).sort("cd_ibge")


def _quantiles(values: pl.Series) -> str:
    v = values.drop_nulls()
    if v.is_empty():
        return "none"
    q = [float(v.quantile(p, interpolation="linear") or 0.0) for p in (0.1, 0.5, 0.9)]
    return f"p10 {q[0]:.3f}, p50 {q[1]:.3f}, p90 {q[2]:.3f}"


def build(
    store: Store,
    smoke_manifest: dict[str, Any],
    boundaries_manifest: dict[str, Any],
    municipalities_manifest: dict[str, Any],
    smoke_block: dict[str, Any],
    *,
    derived_root: str,
    tmp_dir: Path,
    code_commit: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build the two Parquet files into `<derived_root><hash>/`; return the manifest.

    `smoke_block` is the `earthengine:` block of the `modis_smoke` catalog entry. When the
    output path already has a manifest, nothing is read or written and the status is
    `unchanged`. Everything is built and checked locally before any upload.
    """
    params = earthengine_smoke.smoke_params(smoke_block)
    grid = earthengine.monthly_grid(smoke_block)
    years = list(params["years"])
    needed = {ELECTION, BASE, *CHECK_YEARS}
    if not needed <= set(years):
        raise BuildError(f"the acquire lacks years {sorted(needed - set(years))}")
    year_entries = {y: _file(smoke_manifest, "/" + params["files"][y]) for y in years}
    boundaries_entry = _file(boundaries_manifest, "/" + BOUNDARIES_FILE)
    municipalities_entry = _file(municipalities_manifest, "/" + MUNICIPALITIES_FILE)
    entries = [*year_entries.values(), boundaries_entry, municipalities_entry]
    prefix = f"{derived_root}{input_hash(entries, smoke_block)}/"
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
    polygons = rain_exposure.read_boundaries(extract_edition(zip_path, work))
    shutil.rmtree(work, ignore_errors=True)
    zip_path.unlink(missing_ok=True)
    missing = sorted(set(codes) - set(polygons))
    if missing:
        raise BuildError(f"{len(missing)} municipalities have no polygon")

    owners, offsets, weights = [], [], []
    for i, code in enumerate(codes):
        off, w = rain_exposure.overlap(polygons[code], grid)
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

    frames = []
    for year in years:
        aod, share, burned = town_year(
            load(year)[flat_offsets], owner, flat_weights, len(codes), params["scale"]
        )
        frames.append(
            pl.DataFrame(
                {
                    "cd_ibge": codes,
                    "year": [year] * len(codes),
                    "aod": aod,
                    "aod_data_share": share,
                    "burned_share": burned,
                }
            )
        )
    by_year = (
        pl.concat(frames)
        .with_columns(pl.col("aod").fill_nan(None))
        .cast(YEARS_SCHEMA)
        .select(list(YEARS_SCHEMA))
        .sort("cd_ibge", "year")
    )
    exposure = exposure_rows(codes, by_year)

    counts = check_coverage(by_year, len(codes))
    no_data = {y: counts[(str(y), "empty")] for y in (BASE, ELECTION)}
    if sum(no_data.values()) > MAX_NO_DATA:
        write_profile("smoke_aod_coverage", counts)
        raise BuildError(
            f"{no_data[BASE]} towns have no AOD data in {BASE} and {no_data[ELECTION]} in "
            f"{ELECTION} (at most {MAX_NO_DATA} in all)"
        )

    out = tmp_dir / "out"
    out.mkdir(exist_ok=True)
    files = []
    for name, frame in ((YEARS_FILE, by_year), (EXPOSURE_FILE, exposure)):
        local = out / name
        frame.write_parquet(local, compression="zstd")
        try:
            store.create(prefix + name, local)
        except ObjectExistsError as err:
            raise BuildError(f"{prefix + name} already exists; nothing more was written") from err
        files.append(
            {"path": prefix + name, "sha256": sha256_file(local), "bytes": local.stat().st_size}
        )

    clean = exposure.filter(~pl.col("local_fire"))
    notes = [
        f"municipalities={len(codes)}, years={years[0]}-{years[-1]}, window "
        f"{smoke_block['window']['start']} to {smoke_block['window']['end']}",
        f"cells_overlapped={len(np.unique(flat_offsets))}",
        "towns without AOD data per year: "
        + ", ".join(f"{y}={counts[(str(y), 'empty')]}" for y in years),
        f"under_{LOW_SHARE:.0%}_of_area_with_AOD_data: 2024="
        f"{int((exposure['aod_data_share_2024'] < LOW_SHARE).sum())}, 2020="
        f"{int((exposure['aod_data_share_2020'] < LOW_SHARE).sum())}",
        f"local_fire (burned >= {LOCAL_FIRE_SHARE:.0%} of the area in the window): "
        f"2024={int((exposure['burned_share_2024'] >= LOCAL_FIRE_SHARE - TOLERANCE).sum())}, "
        f"2020={int((exposure['burned_share_2020'] >= LOCAL_FIRE_SHARE - TOLERANCE).sum())}, "
        f"either={int(exposure['local_fire'].sum())}",
        f"without local fire, both halves: aod_2020 {_quantiles(clean['aod_2020'])}; "
        f"aod_2024 {_quantiles(clean['aod_2024'])}; aod_diff {_quantiles(clean['aod_diff'])}; "
        f"aod_diff_base {_quantiles(clean['aod_diff_base'])}",
    ]
    return build_manifest(
        dataset=DATASET,
        stage="build",
        status="created",
        gcs_prefix=prefix,
        files=files,
        inputs=[
            m["gcs_prefix"] + MANIFEST_NAME
            for m in (smoke_manifest, boundaries_manifest, municipalities_manifest)
        ],
        notes="; ".join(notes),
        code_commit=code_commit,
        created_at=created_at,
    )


def check_coverage(by_year: pl.DataFrame, n: int) -> dict[tuple[str, str], int]:
    """(year, "ok" or "empty") -> towns with and without AOD data, for every year."""
    counts: dict[tuple[str, str], int] = {}
    for (year,), part in by_year.group_by(["year"], maintain_order=True):
        empty = int(part["aod"].null_count())
        counts[(str(year), "empty")] = empty
        counts[(str(year), "ok")] = n - empty
    return counts
