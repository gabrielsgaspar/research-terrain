"""Build the SAMU 192 panel: mobile urgency units per municipality and year (idea 0021).

Contract of the output: data/contracts/samu_panel.md. Inputs: the four
`datasus_cnes_st_<first>_<last>` acquires (CNES establishments, December
2005-2024, written by `terrain.cnes`) and the built `municipalities` table.

One row per municipality of `municipalities` and year: the number of CNES
establishments of type 42 (a SAMU 192 mobile unit, one row per vehicle), of
type 76 (an urgency regulation centre) and of any type, and the first year
with a type-42 unit. CNES gives a 6-digit municipality code; the 7-digit
IBGE code is the one whose first six digits match. The panel is a
treatment, not an outcome, and holds every municipality: explore scripts
restrict it to the exploration half like any other input.
"""

from __future__ import annotations

import gzip
import json
import re
from pathlib import Path
from typing import Any

import polars as pl

import terrain.cnes as cnes_acquire
from terrain.manifest import MANIFEST_NAME, build_manifest, content_hash, sha256_file
from terrain.profile import write_profile
from terrain.storage import Store

DATASET = "samu_panel"
OUTPUT_NAME = "samu_panel.parquet"
MUNICIPALITIES_FILE = "municipalities.parquet"
YEARS = tuple(range(2005, 2025))
MOBILE_URGENCY = cnes_acquire.MOBILE_URGENCY  # "42"
REGULATION = "76"  # Central de Regulação das Urgências
MAX_UNMATCHED_SHARE = 0.01  # of a year's rows whose code matches no municipality
# The Federal District has one municipality, Brasília (530010), but CNES gives
# its administrative regions codes of their own (530020-530180: 1,368 rows in
# December 2005, data-pipeline run 47201579987). Every 53xxxx code is Brasília.
DF_PREFIX = "53"
BRASILIA = "530010"
_YEAR_FILE = re.compile(r"cnes_st_(\d{4})12\.csv\.gz$")


class BuildError(ValueError):
    """Raised when an input or a check breaks the contract."""


def year_files(acquires: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
    """Year -> file entry of `cnes_st_<year>12.csv.gz`, over all acquire manifests.

    Every year of YEARS must appear exactly once.
    """
    found: dict[int, dict[str, Any]] = {}
    for m in acquires:
        for f in m["files"]:
            hit = _YEAR_FILE.search(f["path"])
            if hit is None:
                continue
            year = int(hit.group(1))
            if year in found:
                raise BuildError(f"year {year} is in more than one acquire")
            found[year] = f
    missing = [y for y in YEARS if y not in found]
    if missing:
        raise BuildError(f"no CNES file for {missing}")
    extra = sorted(set(found) - set(YEARS))
    if extra:
        raise BuildError(f"CNES files for years outside the panel: {extra}")
    return found


def read_year(data: bytes) -> pl.DataFrame:
    """The acquire's gzip CSV, every column as text."""
    frame = pl.read_csv(gzip.decompress(data), infer_schema=False)
    needed = {"codufmun", "tp_unid"}
    if not needed <= set(frame.columns):
        raise BuildError(f"CNES file lacks {sorted(needed - set(frame.columns))}")
    return frame


def code_map(municipalities: pl.DataFrame) -> pl.DataFrame:
    """`cd6` (first six digits) -> `cd_ibge`; the six digits must be unique."""
    table = municipalities.select("cd_ibge").with_columns(cd6=pl.col("cd_ibge").str.slice(0, 6))
    dup = table.filter(pl.col("cd6").is_duplicated())
    if dup.height:
        raise BuildError(f"{dup.height} municipalities share their first six digits")
    return table


def year_counts(
    year: int, frame: pl.DataFrame, codes: pl.DataFrame
) -> tuple[pl.DataFrame, int, int]:
    """Counts per municipality for one year, the rows whose code matches none,
    and the Federal District rows moved from a region's code to Brasília's.

    Stops, after writing a profile, if more than MAX_UNMATCHED_SHARE of the
    year's rows match no municipality.
    """
    code = pl.col("codufmun")
    in_region = code.str.starts_with(DF_PREFIX) & (code != BRASILIA)
    df_regions = int(frame.select(in_region.sum()).item())
    cd6 = pl.when(in_region).then(pl.lit(BRASILIA)).otherwise(code).alias("cd6")
    counts = (
        frame.group_by(cd6)
        .agg(
            n_mobile_urgency=(pl.col("tp_unid") == MOBILE_URGENCY).sum().cast(pl.Int64),
            n_regulation=(pl.col("tp_unid") == REGULATION).sum().cast(pl.Int64),
            n_establishments=pl.len().cast(pl.Int64),
        )
        .join(codes, on="cd6", how="left")
    )
    unmatched = int(counts.filter(pl.col("cd_ibge").is_null())["n_establishments"].sum())
    if frame.height and unmatched / frame.height > MAX_UNMATCHED_SHARE:
        write_profile(
            "samu_municipality_code",
            [
                (str(year), "ok", frame.height - unmatched),
                (str(year), "not_in_reference", unmatched),
            ],
        )
        raise BuildError(
            f"{year}: {unmatched} of {frame.height} CNES rows match no municipality "
            f"(more than {MAX_UNMATCHED_SHARE:.0%})"
        )
    matched = counts.filter(pl.col("cd_ibge").is_not_null()).drop("cd6")
    return matched.with_columns(year=pl.lit(year, dtype=pl.Int64)), unmatched, df_regions


def panel(municipalities: pl.DataFrame, years: dict[int, pl.DataFrame]) -> tuple[pl.DataFrame, str]:
    """The municipality x year panel, and the manifest notes (counts only)."""
    codes = code_map(municipalities)
    parts, notes = [], []
    for year in sorted(years):
        counts, unmatched, df_regions = year_counts(year, years[year], codes)
        parts.append(counts)
        notes.append(
            f"{year}: rows={years[year].height} unmatched_rows={unmatched} "
            f"df_region_rows={df_regions} "
            f"towns_with_type42={int((counts['n_mobile_urgency'] > 0).sum())} "
            f"type42={int(counts['n_mobile_urgency'].sum())} "
            f"towns_in_cnes={counts.height}"
        )
    grid = codes.select("cd_ibge").join(
        pl.DataFrame({"year": sorted(years)}, schema={"year": pl.Int64}), how="cross"
    )
    out = (
        grid.join(pl.concat(parts), on=["cd_ibge", "year"], how="left")
        .with_columns(pl.col("n_mobile_urgency", "n_regulation", "n_establishments").fill_null(0))
        .with_columns(in_cnes=pl.col("n_establishments") > 0)
    )
    first = (
        out.filter(pl.col("n_mobile_urgency") > 0)
        .group_by("cd_ibge")
        .agg(first_samu_year=pl.col("year").min())
    )
    out = (
        out.join(first, on="cd_ibge", how="left")
        .select(
            "cd_ibge",
            "year",
            "n_mobile_urgency",
            "n_regulation",
            "n_establishments",
            "in_cnes",
            "first_samu_year",
        )
        .sort("cd_ibge", "year")
    )
    ever = first.height
    covered = int(out["in_cnes"].sum())
    head = (
        f"municipalities={codes.height}; years={len(years)}; town_years={out.height}; "
        f"town_years_in_cnes={covered}; towns_ever_type42={ever}"
    )
    return out, head + "; " + "; ".join(notes)


# --- Build


# Every module whose code decides what this build writes: this one and the
# acquire that wrote the CSVs (its column order and the type code).
CODE_MODULES = (Path(__file__), Path(cnes_acquire.__file__))


def code_sources(modules: tuple[Path, ...] = CODE_MODULES) -> list[str]:
    return [m.read_text(encoding="utf-8") for m in sorted(modules)]


def input_hash(files: list[dict[str, Any]], code: list[str] | None = None) -> str:
    shas = ",".join(sorted(f["sha256"] for f in files))
    return content_hash(shas, *(code_sources() if code is None else code))


def _file(manifest: dict[str, Any], suffix: str) -> dict[str, Any]:
    found = [f for f in manifest["files"] if f["path"].endswith(suffix)]
    if len(found) != 1:
        raise BuildError(f"{manifest.get('dataset')}: expected one file ending {suffix}")
    return found[0]


def _fetch(store: Store, entry: dict[str, Any], tmp_dir: Path) -> Path:
    target = tmp_dir / entry["path"].rsplit("/", 1)[-1]
    store.download(entry["path"], target)
    if sha256_file(target) != entry["sha256"]:
        raise BuildError(f"{target.name} does not match the sha256 in its manifest")
    return target


def build(
    store: Store,
    acquire_manifests: list[dict[str, Any]],
    municipalities_manifest: dict[str, Any],
    *,
    derived_root: str,
    tmp_dir: Path,
    code_commit: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build `samu_panel.parquet` into `<derived_root><hash>/`; return the manifest.

    The caller writes the manifest when `status` is `created`. When the output
    path already has a manifest, nothing is read or written and the status is
    `unchanged`.
    """
    files = year_files(acquire_manifests)
    table_entry = _file(municipalities_manifest, MUNICIPALITIES_FILE)
    prefix = f"{derived_root}{input_hash([*files.values(), table_entry])}/"
    if store.exists(prefix + MANIFEST_NAME):
        existing = json.loads(store.read_bytes(prefix + MANIFEST_NAME))
        existing["status"] = "unchanged"
        return existing

    tmp_dir.mkdir(parents=True, exist_ok=True)
    municipalities = pl.read_parquet(_fetch(store, table_entry, tmp_dir))
    years = {y: read_year(_fetch(store, f, tmp_dir).read_bytes()) for y, f in files.items()}
    table, notes = panel(municipalities, years)

    out_path = tmp_dir / OUTPUT_NAME
    table.write_parquet(out_path, compression="zstd", statistics=False)
    store.create(prefix + OUTPUT_NAME, out_path)
    return build_manifest(
        dataset=DATASET,
        stage="build",
        status="created",
        gcs_prefix=prefix,
        files=[
            {
                "path": prefix + OUTPUT_NAME,
                "sha256": sha256_file(out_path),
                "bytes": out_path.stat().st_size,
            }
        ],
        inputs=[
            *(m["gcs_prefix"] + MANIFEST_NAME for m in acquire_manifests),
            municipalities_manifest["gcs_prefix"] + MANIFEST_NAME,
        ],
        notes=notes,
        code_commit=code_commit,
        created_at=created_at,
    )
