"""Which municipalities border which, from the IBGE 2024 municipal boundaries (idea 0026).

Contract of the output: data/contracts/municipal_neighbours.md. The rule was decided by the
planner under Gabriel's delegation of 2026-12-03, fixed before any outcome of idea 0026 is
read. Geography only (decisions 0003 and 0011): not split by half; explore scripts restrict
the towns they study, and may read a neighbour of either half for a treatment-side fact.

- Two municipalities are neighbours when their polygons (`BR_Municipios_2024`, SIRGAS 2000
  degrees) come within `TOUCH_DEGREES` of each other: a shared edge or a shared corner
  ("queen" contiguity), with a tolerance of about 11 m for the slivers and gaps of a
  digitised map. Water does not join two towns: two banks of a river that is not inside
  either polygon are not neighbours, and islands may have none.
- The two lagoons of Rio Grande do Sul ("Area Operacional", 4300001 and 4300002) are not
  municipalities and are dropped before the test, as in `terrain.builds.rain_exposure`.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import polars as pl
import shapely

from terrain.builds import polling_place_tenure as tenure
from terrain.builds import rain_exposure
from terrain.builds.polling_place_tenure import BuildError, _fetch, _file, extract_edition
from terrain.manifest import MANIFEST_NAME, build_manifest, content_hash, sha256_file
from terrain.profile import write_profile
from terrain.storage import ObjectExistsError, Store

__all__ = ["BuildError", "build", "neighbour_pairs"]

DATASET = "municipal_neighbours"
NEIGHBOURS_FILE = "neighbours.parquet"
BOUNDARIES_FILE = rain_exposure.BOUNDARIES_FILE
MUNICIPALITIES_FILE = rain_exposure.MUNICIPALITIES_FILE

TOUCH_DEGREES = 1e-4  # about 11 m at the equator
MAX_ISOLATED = 40  # municipalities with no neighbour (islands) before the build stops

SCHEMA = pl.Schema({"cd_ibge": pl.Utf8, "cd_ibge_neighbour": pl.Utf8})

# Every module whose code decides what this build writes: the polygon reader
# (`rain_exposure`) and the file helpers (`polling_place_tenure`).
CODE_MODULES = (Path(__file__), Path(rain_exposure.__file__), Path(tenure.__file__))


def code_sources(modules: tuple[Path, ...] | None = None) -> list[str]:
    return [
        m.read_text(encoding="utf-8") for m in sorted(CODE_MODULES if modules is None else modules)
    ]


def input_hash(files: list[dict[str, Any]], code: list[str] | None = None) -> str:
    shas = ",".join(sorted(f["sha256"] for f in files))
    sources = code_sources() if code is None else code
    return content_hash(shas, f"touch={TOUCH_DEGREES}", *sources)


def neighbour_pairs(polygons: dict[str, Any], codes: list[str]) -> pl.DataFrame:
    """Both directions of every pair of `codes` whose polygons lie within `TOUCH_DEGREES`,
    sorted by `cd_ibge`, `cd_ibge_neighbour`. A town is never its own neighbour."""
    geoms = [polygons[c] for c in codes]
    tree = shapely.STRtree(geoms)
    left, right = tree.query(geoms, predicate="dwithin", distance=TOUCH_DEGREES)
    keep = left != right
    return (
        pl.DataFrame(
            {
                "cd_ibge": [codes[i] for i in left[keep]],
                "cd_ibge_neighbour": [codes[j] for j in right[keep]],
            },
            schema=SCHEMA,
        )
        .unique()
        .sort("cd_ibge", "cd_ibge_neighbour")
    )


def check_isolated(pairs: pl.DataFrame, codes: list[str]) -> dict[tuple[str, str], int]:
    """("all", "ok" or "empty") -> municipalities with a neighbour and without one."""
    has = set(pairs["cd_ibge"].to_list())
    with_any = sum(1 for code in codes if code in has)
    return {("all", "ok"): with_any, ("all", "empty"): len(codes) - with_any}


def build(
    store: Store,
    boundaries_manifest: dict[str, Any],
    municipalities_manifest: dict[str, Any],
    *,
    derived_root: str,
    tmp_dir: Path,
    code_commit: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build `neighbours.parquet` into `<derived_root><hash>/`; return the manifest.

    When the output path already has a manifest, nothing is read or written and the status
    is `unchanged`. Everything is built and checked locally before any upload.
    """
    boundaries_entry = _file(boundaries_manifest, "/" + BOUNDARIES_FILE)
    municipalities_entry = _file(municipalities_manifest, "/" + MUNICIPALITIES_FILE)
    prefix = f"{derived_root}{input_hash([boundaries_entry, municipalities_entry])}/"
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
    invalid = sum(1 for c in codes if not polygons[c].is_valid)

    pairs = neighbour_pairs(polygons, codes)
    counts = check_isolated(pairs, codes)
    isolated = counts[("all", "empty")]
    if isolated > MAX_ISOLATED:
        write_profile("neighbours_isolated", counts)
        raise BuildError(
            f"{isolated} municipalities have no neighbour (at most {MAX_ISOLATED}, the islands)"
        )

    out = tmp_dir / "out"
    out.mkdir(exist_ok=True)
    local = out / NEIGHBOURS_FILE
    pairs.write_parquet(local, compression="zstd")
    try:
        store.create(prefix + NEIGHBOURS_FILE, local)
    except ObjectExistsError as err:
        raise BuildError(f"{prefix + NEIGHBOURS_FILE} already exists; nothing was written") from err
    files = [
        {
            "path": prefix + NEIGHBOURS_FILE,
            "sha256": sha256_file(local),
            "bytes": local.stat().st_size,
        }
    ]

    per_town = sorted(pairs.group_by("cd_ibge").len()["len"].to_list()) or [0]
    mid = len(per_town) // 2
    median = per_town[mid] if len(per_town) % 2 else (per_town[mid - 1] + per_town[mid]) / 2
    notes = [
        f"municipalities={len(codes)}, touch_degrees={TOUCH_DEGREES}",
        f"pairs (both directions)={pairs.height}",
        f"with no neighbour={isolated}",
        f"invalid polygons (kept)={invalid}",
        "neighbours per town with any: "
        f"min {per_town[0]}, median {float(median):.1f}, max {per_town[-1]}",
    ]
    return build_manifest(
        dataset=DATASET,
        stage="build",
        status="created",
        gcs_prefix=prefix,
        files=files,
        inputs=[
            m["gcs_prefix"] + MANIFEST_NAME for m in (boundaries_manifest, municipalities_manifest)
        ],
        notes="; ".join(notes),
        code_commit=code_commit,
        created_at=created_at,
    )
