"""Which Rio Grande do Sul polling places lay in the May 2024 flood (idea 0018).

Contract of the output: data/contracts/flood_places.md.

Treatment only: no vote is read. Every polling place of Rio Grande do Sul (IBGE codes
starting 43) in the built `polling_places` of 2016, 2020 and 2024 gets, from its own
coordinate in that year:

- `in_basin`: inside the Guaíba basin (`rhguaiba_bacia`), the area the flood layers cover;
- `flooded`: inside the validated Sentinel-2 extent, the union of the water of 6 May
  2024 (validated), the mud of 6 May and the Sinos-Gravataí water of 8 May (validated);
- `flooded_100m`: within 100 m of that extent;
- `flooded_ada`: inside the directly affected area (ADA) layer of 6 May.

All four are null for a place without a coordinate. Distances are in metres on SIRGAS 2000
/ UTM 22S (EPSG:31982). The rules are those of the counts check of 2026-12-03 (idea 0018).

A second file lists the sections of Rio Grande do Sul in the TSE polling-place files of the
same years (round 1): the place each votes at, its registered voters (`qt_eleitor`), and,
where the TSE records one, the place it was moved from (`nr_local_votacao_original`). It
gives turnout's denominator and the section-to-place link.
"""

from __future__ import annotations

import fnmatch
import io
import json
import sqlite3
import zipfile
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl
import shapely
from pyproj import Transformer

from terrain.manifest import MANIFEST_NAME, build_manifest, content_hash, sha256_file
from terrain.profile import write_profile
from terrain.storage import Store

DATASET = "flood_places"
YEARS = (2016, 2020, 2024)
RS_PREFIX = "43"  # IBGE state code of Rio Grande do Sul
RS = "RS"
GPKG = "cheias_rhguaiba_2024_db_v11.gpkg"
WATER_0506 = "rhguaiba_sentinel2_agua_obs_06052024_validada"
MUD_0506 = "rhguaiba_sentinel2_lama_obs_20240506"
WATER_0508 = "rhguaiba-sinosgravatai_sentinel2_agua_obs_08052024_validada"
EXTENT_LAYERS = (WATER_0506, MUD_0506, WATER_0508)
ADA = "analise_ada_inundacao_20240506"
BASIN = "rhguaiba_bacia"
LAYERS = (*EXTENT_LAYERS, ADA, BASIN)
METRIC = "EPSG:31982"  # SIRGAS 2000 / UTM 22S, metres
BUFFER_M = 100.0
TSE_MEMBER = "eleitorado_local_votacao_*.csv"
# The only TSE columns read. The phone column is never selected.
TSE_COLUMNS = (
    "aa_eleicao",
    "nr_turno",
    "sg_uf",
    "cd_municipio",
    "nr_zona",
    "nr_secao",
    "nr_local_votacao",
    "qt_eleitor_secao",
    "nr_local_votacao_original",
)
MAX_MISSING_COORD_SHARE = 0.05  # of a year's RS places
MAX_UNPLACED_SHARE = 0.01  # RS sections whose place is not in polling_places
PLACE_KEY = ["ano", "cd_ibge", "sg_ue", "nr_zona", "nr_local_votacao"]
SECTION_KEY = ["ano", "sg_ue", "nr_zona", "nr_secao"]
FLAGS = ["in_basin", "flooded", "flooded_100m", "flooded_ada"]
PLACES_FILE = "flood_places.parquet"
SECTIONS_FILE = "flood_sections.parquet"
PLACE_COLUMNS = [*PLACE_KEY, "panel_id", "lat", "long", "conf_dist_km", *FLAGS]
SECTION_COLUMNS = [
    "ano",
    "cd_ibge",
    "sg_ue",
    "nr_zona",
    "nr_secao",
    "nr_local_votacao",
    "qt_eleitor",
    "nr_local_votacao_original",
]


class BuildError(ValueError):
    """Raised when an input or a check breaks the contract."""


# --- The flood layers


def gpkg_geometry(blob: bytes) -> shapely.Geometry:
    """A GeoPackage geometry blob: the `GP` header (8 bytes plus its envelope), then WKB."""
    if blob[:2] != b"GP":
        raise BuildError("a geometry blob lacks the GeoPackage header")
    envelope = (blob[3] >> 1) & 0b111
    sizes = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}
    if envelope not in sizes:
        raise BuildError(f"unknown GeoPackage envelope code {envelope}")
    return shapely.from_wkb(blob[8 + sizes[envelope] :])


def _to_metric(geom: shapely.Geometry, srs: int) -> shapely.Geometry:
    t = Transformer.from_crs(f"EPSG:{srs}", METRIC, always_xy=True)

    def move(xy: np.ndarray) -> np.ndarray:
        x, y = t.transform(xy[:, 0], xy[:, 1])
        return np.column_stack([x, y])

    return shapely.transform(geom, move)


def read_layer(con: sqlite3.Connection, name: str) -> tuple[shapely.Geometry, int]:
    """The union of a layer's valid 2D polygons, in metres, and its number of features."""
    row = con.execute(
        "SELECT column_name, srs_id FROM gpkg_geometry_columns WHERE table_name = ?", (name,)
    ).fetchone()
    if row is None:
        raise BuildError(f"the GeoPackage has no layer {name}")
    column, srs = row
    blobs = [b for (b,) in con.execute(f'SELECT "{column}" FROM "{name}"') if b]
    if not blobs:
        raise BuildError(f"layer {name} is empty")
    geoms = [shapely.make_valid(shapely.force_2d(gpkg_geometry(b))) for b in blobs]
    return _to_metric(shapely.union_all(geoms), int(srs)), len(blobs)


class Layers:
    """The extent, the ADA layer and the basin, in metres, prepared for point tests."""

    def __init__(self, gpkg: Path) -> None:
        con = sqlite3.connect(f"file:{gpkg}?mode=ro", uri=True)
        try:
            read = {name: read_layer(con, name) for name in LAYERS}
        finally:
            con.close()
        self.features = {name: n for name, (_, n) in read.items()}
        self.extent = shapely.union_all([read[name][0] for name in EXTENT_LAYERS])
        self.ada = read[ADA][0]
        self.basin = read[BASIN][0]
        for g in (self.extent, self.ada, self.basin):
            shapely.prepare(g)

    def areas_km2(self) -> dict[str, float]:
        return {
            "extent": self.extent.area / 1e6,
            "ada": self.ada.area / 1e6,
            "basin": self.basin.area / 1e6,
            "extent_outside_basin": self.extent.difference(self.basin).area / 1e6,
        }

    def flags(self, lon: np.ndarray, lat: np.ndarray) -> dict[str, np.ndarray]:
        """The four flags for points in degrees (EPSG:4326); None where a coordinate is NaN."""
        out = {f: np.full(len(lon), None, dtype=object) for f in FLAGS}
        located = np.flatnonzero(~(np.isnan(lon) | np.isnan(lat)))
        if not len(located):
            return out
        t = Transformer.from_crs("EPSG:4326", METRIC, always_xy=True)
        x, y = t.transform(lon[located], lat[located])
        pts = shapely.points(x, y)
        out["in_basin"][located] = shapely.contains(self.basin, pts)
        out["flooded"][located] = shapely.contains(self.extent, pts)
        out["flooded_100m"][located] = shapely.dwithin(self.extent, pts, BUFFER_M)
        out["flooded_ada"][located] = shapely.contains(self.ada, pts)
        return out


def place_flags(places: pl.DataFrame, layers: Layers) -> pl.DataFrame:
    """`places` (with `lat`, `long`) plus the four flags."""
    lon = places["long"].cast(pl.Float64).fill_null(float("nan")).to_numpy()
    lat = places["lat"].cast(pl.Float64).fill_null(float("nan")).to_numpy()
    flags = layers.flags(lon, lat)
    return places.with_columns(pl.Series(f, list(flags[f]), dtype=pl.Boolean) for f in FLAGS)


# --- The TSE sections


def _tse_member(zf: zipfile.ZipFile) -> str:
    members = [n for n in zf.namelist() if fnmatch.fnmatch(n.lower(), TSE_MEMBER)]
    if len(members) != 1:
        raise BuildError(f"expected one {TSE_MEMBER} member, found {len(members)}")
    return members[0]


def _int(column: str) -> pl.Expr:
    """Whole numbers; empty, `-1` and other negative codes become null."""
    value = pl.col(column).str.strip_chars().cast(pl.Int64, strict=False)
    return pl.when(value >= 0).then(value).otherwise(None)


def read_sections(zip_path: Path, year: int) -> pl.DataFrame:
    """Round-1 sections of Rio Grande do Sul in one TSE polling-place zip.

    Columns: `sg_ue`, `nr_zona`, `nr_secao`, `nr_local_votacao`, `qt_eleitor`,
    `nr_local_votacao_original` (null where the TSE gives none or it equals the place).
    """
    with zipfile.ZipFile(zip_path) as zf:
        raw = zf.read(_tse_member(zf)).decode("latin-1")
    df = pl.read_csv(io.BytesIO(raw.encode("utf-8")), separator=";", infer_schema=False)
    del raw
    df = df.rename({c: c.strip().lower() for c in df.columns})
    lacking = [c for c in TSE_COLUMNS if c not in df.columns and c != "nr_local_votacao_original"]
    if lacking:
        raise BuildError(f"{year}: the TSE file lacks columns {lacking}")
    df = df.select(
        pl.col(c) if c in df.columns else pl.lit(None, dtype=pl.String).alias(c)
        for c in TSE_COLUMNS
    )
    df = df.filter(
        (pl.col("sg_uf").str.strip_chars() == RS)
        & (_int("nr_turno") == 1)
        & (_int("aa_eleicao") == year)
    )
    out = df.select(
        pl.col("cd_municipio").str.strip_chars().str.zfill(5).alias("sg_ue"),
        _int("nr_zona").cast(pl.Int32).alias("nr_zona"),
        _int("nr_secao").cast(pl.Int32).alias("nr_secao"),
        _int("nr_local_votacao").cast(pl.Int32).alias("nr_local_votacao"),
        _int("qt_eleitor_secao").alias("qt_eleitor"),
        _int("nr_local_votacao_original").cast(pl.Int32).alias("original"),
    )
    return out.with_columns(
        pl.when(pl.col("original") != pl.col("nr_local_votacao"))
        .then(pl.col("original"))
        .otherwise(None)
        .alias("nr_local_votacao_original")
    ).drop("original")


# --- Checks


def check_unique(df: pl.DataFrame, key: list[str], what: str) -> None:
    dup = df.select(key).is_duplicated()
    if dup.any():
        write_profile(
            f"{DATASET}_{what}_key",
            [
                (str(y), "duplicate" if d else "ok", n)
                for (y, d), n in _count(df["ano"], dup).items()
            ],
        )
        raise BuildError(f"{int(dup.sum())} {what} rows repeat their key")


def _count(years: pl.Series, flags: pl.Series) -> dict[tuple[int, bool], int]:
    frame = pl.DataFrame({"y": years, "f": flags}).group_by("y", "f").len()
    return {(int(y), bool(f)): int(n) for y, f, n in frame.iter_rows()}


def check_coordinates(places: pl.DataFrame, max_share: float = MAX_MISSING_COORD_SHARE) -> None:
    """Each year's RS places without a coordinate stay under `max_share`."""
    missing = places["lat"].is_null() | places["long"].is_null()
    counts = _count(places["ano"], missing)
    for y in sorted({y for y, _ in counts}):
        bad, total = counts.get((y, True), 0), counts.get((y, True), 0) + counts.get((y, False), 0)
        if total and bad / total > max_share:
            write_profile(
                f"{DATASET}_coordinates",
                [(str(y), "empty" if f else "ok", n) for (y, f), n in counts.items()],
            )
            raise BuildError(f"{y}: {bad} of {total} RS places have no coordinate")


def check_sections_placed(
    sections: pl.DataFrame, places: pl.DataFrame, max_share: float = MAX_UNPLACED_SHARE
) -> pl.Series:
    """Sections whose (year, TSE code, zone, place) is not an RS place: under `max_share` a
    year. Returns the flag (True where placed)."""

    def key(df: pl.DataFrame) -> pl.Series:
        return df.select(
            pl.concat_str(["ano", "sg_ue", "nr_zona", "nr_local_votacao"], separator="|")
        ).to_series()

    placed = key(sections).is_in(key(places).drop_nulls().unique().implode()).fill_null(False)
    placed = placed.alias("placed")
    counts = _count(sections["ano"], placed)
    for y in sorted({y for y, _ in counts}):
        bad, good = counts.get((y, False), 0), counts.get((y, True), 0)
        if bad + good and bad / (bad + good) > max_share:
            write_profile(
                f"{DATASET}_sections_placed",
                [(str(y), "ok" if f else "not_in_reference", n) for (y, f), n in counts.items()],
            )
            raise BuildError(f"{y}: {bad} of {bad + good} RS sections match no RS place")
    return placed


def check_extent_in_basin(areas: dict[str, float], max_share: float = 0.01) -> None:
    """The flood extent lies inside the basin (to `max_share` of its area)."""
    if areas["extent"] <= 0 or areas["basin"] <= 0:
        raise BuildError("an empty flood extent or basin")
    if areas["extent_outside_basin"] > max_share * areas["extent"]:
        raise BuildError("more than 1% of the flood extent lies outside the basin")


# --- Build


def _file(manifest: dict[str, Any], suffix: str) -> dict[str, Any]:
    found = [f for f in manifest["files"] if f["path"].endswith(suffix)]
    if len(found) != 1:
        raise BuildError(f"{manifest.get('dataset')}: expected one file ending {suffix}")
    return found[0]


# Every module whose code decides what this build writes. Its source is part of
# the output path. This build imports no other data-handling terrain module.
CODE_MODULES = (Path(__file__),)


def code_sources(modules: tuple[Path, ...] | None = None) -> list[str]:
    return [
        m.read_text(encoding="utf-8") for m in sorted(CODE_MODULES if modules is None else modules)
    ]


def input_hash(
    files: Iterable[dict[str, Any]], years: tuple[int, ...], code: list[str] | None = None
) -> str:
    shas = ",".join(sorted(f["sha256"] for f in files))
    sources = code_sources() if code is None else code
    return content_hash(shas, ",".join(str(y) for y in sorted(years)), *sources)


def _fetch(store: Store, entry: dict[str, Any], tmp_dir: Path) -> Path:
    target = tmp_dir / entry["path"].rsplit("/", 1)[-1]
    store.download(entry["path"], target)
    if sha256_file(target) != entry["sha256"]:
        raise BuildError(f"{target.name} does not match the sha256 in its manifest")
    return target


def rs_places(frame: pl.DataFrame) -> pl.DataFrame:
    return frame.filter(pl.col("cd_ibge").cast(pl.Utf8).str.starts_with(RS_PREFIX)).select(
        pl.col("ano").cast(pl.Int32),
        pl.col("cd_ibge").cast(pl.Utf8),
        pl.col("sg_ue").cast(pl.Utf8),
        pl.col("nr_zona").cast(pl.Int32),
        pl.col("nr_local_votacao").cast(pl.Int32),
        pl.col("panel_id").cast(pl.Utf8),
        pl.col("lat").cast(pl.Float64),
        pl.col("long").cast(pl.Float64),
        pl.col("conf_dist_km").cast(pl.Float64),
    )


def _place_note(places: pl.DataFrame) -> str:
    parts = []
    for y in sorted(places["ano"].unique().to_list()):
        p = places.filter(pl.col("ano") == y)
        sums = {f: int(p[f].fill_null(False).sum()) for f in FLAGS}
        parts.append(
            f"{y}: rs_places={p.height}, no_coordinate={int(p['in_basin'].is_null().sum())}, "
            f"panel_id={int(p['panel_id'].is_not_null().sum())}, "
            + ", ".join(f"{f}={n}" for f, n in sums.items())
        )
    return "; ".join(parts)


def _section_note(sections: pl.DataFrame) -> str:
    """Counts per year; `sections` carries the `placed` flag."""
    parts = []
    for y in sorted(sections["ano"].unique().to_list()):
        s = sections.filter(pl.col("ano") == y)
        parts.append(
            f"{y}: rs_sections={s.height}, unplaced={int((~s['placed']).sum())}, "
            f"no_voter_count={int(s['qt_eleitor'].is_null().sum())}, "
            f"moved_with_original={int(s['nr_local_votacao_original'].is_not_null().sum())}"
        )
    return "; ".join(parts)


def build(
    store: Store,
    flood_manifest: dict[str, Any],
    polling_places_manifest: dict[str, Any],
    tse_places_manifest: dict[str, Any],
    *,
    derived_root: str,
    tmp_dir: Path,
    years: tuple[int, ...] = YEARS,
    max_missing_coord_share: float = MAX_MISSING_COORD_SHARE,
    max_unplaced_share: float = MAX_UNPLACED_SHARE,
    code_commit: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build `flood_places.parquet` and `flood_sections.parquet` into
    `<derived_root><hash>/`; return the manifest.

    The caller writes the manifest when `status` is `created`. When the output path
    already has a manifest, nothing is read or written and the status is `unchanged`.
    """
    gpkg_entry = _file(flood_manifest, GPKG)
    place_entries = {
        y: _file(polling_places_manifest, f"polling_places_{y}.parquet") for y in years
    }
    tse_entries = {
        y: _file(tse_places_manifest, f"eleitorado_local_votacao_{y}.zip") for y in years
    }
    entries = [gpkg_entry, *place_entries.values(), *tse_entries.values()]
    prefix = f"{derived_root}{input_hash(entries, years)}/"
    if store.exists(prefix + MANIFEST_NAME):
        existing = json.loads(store.read_bytes(prefix + MANIFEST_NAME))
        existing["status"] = "unchanged"
        return existing

    gpkg = _fetch(store, gpkg_entry, tmp_dir)
    layers = Layers(gpkg)
    gpkg.unlink()
    areas = layers.areas_km2()
    check_extent_in_basin(areas)

    frames = []
    for y in sorted(years):
        path = _fetch(store, place_entries[y], tmp_dir)
        frames.append(rs_places(pl.read_parquet(path)))
        path.unlink()
    places = pl.concat(frames).sort(PLACE_KEY)
    check_unique(places, PLACE_KEY, "place")
    check_coordinates(places, max_missing_coord_share)
    places = place_flags(places, layers).select(PLACE_COLUMNS)

    town = places.select("sg_ue", "cd_ibge").unique()
    if town["sg_ue"].is_duplicated().any():
        raise BuildError("an RS TSE code has two IBGE codes in polling_places")
    parts = []
    for y in sorted(years):
        path = _fetch(store, tse_entries[y], tmp_dir)
        parts.append(read_sections(path, y).with_columns(pl.lit(y, dtype=pl.Int32).alias("ano")))
        path.unlink()
    sections = pl.concat(parts).join(town, on="sg_ue", how="left")
    check_unique(sections, SECTION_KEY, "section")
    sections = sections.with_columns(check_sections_placed(sections, places, max_unplaced_share))
    section_note = _section_note(sections)
    sections = sections.select(SECTION_COLUMNS).sort(SECTION_KEY)

    out_places = tmp_dir / PLACES_FILE
    out_sections = tmp_dir / SECTIONS_FILE
    places.write_parquet(out_places)
    sections.write_parquet(out_sections)
    notes = [
        "areas_km2: " + ", ".join(f"{k}={v:.0f}" for k, v in areas.items()),
        "features: " + ", ".join(f"{k}={v}" for k, v in layers.features.items()),
        _place_note(places),
        section_note,
    ]
    files: list[dict[str, Any]] = []
    for path in (out_places, out_sections):
        store.create(prefix + path.name, path)
        files.append(
            {"path": prefix + path.name, "sha256": sha256_file(path), "bytes": path.stat().st_size}
        )
    return build_manifest(
        dataset=DATASET,
        stage="build",
        status="created",
        gcs_prefix=prefix,
        files=files,
        inputs=[
            m["gcs_prefix"] + MANIFEST_NAME
            for m in (flood_manifest, polling_places_manifest, tse_places_manifest)
        ],
        notes="; ".join(notes),
        code_commit=code_commit,
        created_at=created_at,
    )
