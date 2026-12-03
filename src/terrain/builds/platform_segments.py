"""Segments of the mayoral platforms of 2020 and 2024, split by half (idea 0020).

Contract of the output: data/contracts/platform_segments.md. Decisions 0001, 0011, 0018.

Reads the acquires `tse_platforms_<year>_<block>` (the text of every platform PDF, both
halves, `terrain.platforms`; four blocks of states per year, which must hold the 26 states
once each), `tse_candidates` and `municipalities`. A PDF belongs to a candidacy by
(`year`, `sq_candidato`); only mayoral candidacies (`cd_cargo` 11) of the year's ordinary
election (`cd_tipo_eleicao` 2) are kept. A candidacy's parts are read in part order. Its
platform has extractable text when its pages carry at least
`terrain.platformtext.CHARS_PER_PAGE` non-space characters each; only then is it cut into
segments (`terrain.platformtext.segments`, ID-shaped digits masked).

Rows of exploration-half municipalities (both exploration lists) go to the derived folder;
every other candidacy and segment goes only to a sealed folder that this build creates in
and never reads. `coverage.parquet` (derived only) holds exploration-half counts per year
and state. PDFs that match no mayoral candidacy have no half: they are counted in the notes
and written nowhere.

No text is written to a note or an exception message; the build checks that no output
segment holds an ID-shaped number.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

import polars as pl

from terrain import platforms, platformtext
from terrain.builds import amendments_panel as ap
from terrain.builds.amendments_panel import _fetch_frame
from terrain.builds.cell_outcomes import _upload
from terrain.builds.place_outcomes import read_lists
from terrain.builds.polling_place_tenure import BuildError, _fetch, _file
from terrain.manifest import MANIFEST_NAME, build_manifest, content_hash
from terrain.profile import write_profile
from terrain.storage import Store

__all__ = ["BuildError", "build"]

DATASET = "platform_segments"
YEARS = (2020, 2024)
MAYOR = 11
ORDINARY = 2  # cd_tipo_eleicao of the ordinary election
MIN_MATCH_SHARE = 0.90  # of a year's PDFs that must match a mayoral candidacy
MAX_NO_TOWN_SHARE = 0.01  # of a year's mayoral candidacies whose sg_ue matches no town
CANDIDATE_COLUMNS = (
    "ano_eleicao",
    "cd_tipo_eleicao",
    "cd_eleicao",
    "sg_uf",
    "sg_ue",
    "cd_cargo",
    "sq_candidato",
    "cd_situacao_candidatura",
)
PDF_COLUMNS = ("year", "uf", "sq_candidato", "part", "pages", "chars", "status", "text")

# Every module whose code decides what this build writes: this file, the acquire's module
# (its columns), the text rules, and the modules of the helpers it imports.
CODE_MODULES = (
    Path(__file__),
    Path(platforms.__file__),
    Path(platformtext.__file__),
    *ap.CODE_MODULES,
)

SEGMENT_SCHEMA: dict[str, Any] = {
    "year": pl.Int32,
    "cd_ibge": pl.Utf8,
    "sq_candidato": pl.Utf8,
    "seg": pl.Int32,
    "key": pl.Utf8,
    "words": pl.Int32,
    "text": pl.Utf8,
}
CANDIDACY_SCHEMA: dict[str, Any] = {
    "year": pl.Int32,
    "cd_ibge": pl.Utf8,
    "sg_uf": pl.Utf8,
    "sq_candidato": pl.Utf8,
    "cd_situacao_candidatura": pl.Utf8,
    "n_pdfs": pl.Int32,
    "pages": pl.Int32,
    "chars": pl.Int64,
    "status": pl.Utf8,
    "segments": pl.Int32,
}
STATUSES = ("text", "no_text", "unreadable", "no_pdf")
COVERAGE_SCHEMA: dict[str, Any] = {
    "year": pl.Int32,
    "uf": pl.Utf8,
    "candidacies": pl.Int64,
    "with_pdf": pl.Int64,
    **{s: pl.Int64 for s in STATUSES},
    "pdfs": pl.Int64,
    "pages": pl.Int64,
    "segments": pl.Int64,
}
CANDIDACIES = "candidacies.parquet"
COVERAGE = "coverage.parquet"
N_STATES = 26  # every state but DF, each in one block of acquires
STATE_FILE = re.compile(r"^platforms_\d{4}_([A-Z]{2})\.parquet$")


def segments_name(year: int) -> str:
    return f"segments_{year}.parquet"


def code_sources(modules: tuple[Path, ...] | None = None) -> list[str]:
    return [
        m.read_text(encoding="utf-8") for m in sorted(CODE_MODULES if modules is None else modules)
    ]


def input_hash(
    files: list[dict[str, Any]], split_shas: list[str], code: list[str] | None = None
) -> str:
    shas = ",".join(sorted(f["sha256"] for f in files))
    sources = code_sources() if code is None else code
    return content_hash(shas, ",".join(split_shas), f"years={YEARS}", *sources)


def acquire_entries(
    manifests: dict[int, dict[str, dict[str, Any]]], blocks: dict[str, list[str]]
) -> dict[int, list[dict[str, Any]]]:
    """The Parquet files of each year's acquires, one per state, sorted by path.

    `manifests` maps year -> block -> the manifest of `tse_platforms_<year>_<block>`.
    Stops unless the blocks hold the `N_STATES` states once each, every year has a manifest
    for every block, and each block's files are exactly its states, once each."""
    named = Counter(uf for ufs in blocks.values() for uf in ufs)
    twice = sorted(uf for uf, n in named.items() if n > 1)
    if twice or len(named) != N_STATES:
        raise BuildError(
            f"the blocks hold {len(named)} states ({N_STATES} expected); in two blocks: "
            f"{','.join(twice) or 'none'}"
        )
    out: dict[int, list[dict[str, Any]]] = {}
    for y in YEARS:
        files: list[dict[str, Any]] = []
        for b, ufs in sorted(blocks.items()):
            name = platforms.target(y, b)
            m = manifests.get(y, {}).get(b)
            if m is None:
                raise BuildError(f"no {name} manifest")
            if m.get("dataset") != name:
                raise BuildError(f"{name}: the manifest is for {m.get('dataset')}")
            got = [f for f in m["files"] if f["path"].endswith(".parquet")]
            states = Counter(STATE_FILE.sub(r"\1", f["path"].rsplit("/", 1)[-1]) for f in got)
            wrong = sorted(set(states) ^ set(ufs)) + sorted(s for s, n in states.items() if n > 1)
            if wrong:
                raise BuildError(f"{name}: state files do not match the block: {','.join(wrong)}")
            files += got
        out[y] = sorted(files, key=lambda f: f["path"])
    return out


# --- Candidacies


def mayoral_candidacies(cands: pl.DataFrame, munis: pl.DataFrame) -> tuple[pl.DataFrame, dict]:
    """One row per mayoral candidacy of the ordinary elections of `YEARS`, with `cd_ibge`.

    Stops if more than `MAX_NO_TOWN_SHARE` of a year's candidacies match no municipality.
    Returns the rows (`year`, `cd_ibge`, `sg_uf`, `sq_candidato`, `cd_situacao_candidatura`)
    and counts per year: `duplicates` dropped, `no_town`.
    """
    rows = cands.filter(
        pl.col("ano_eleicao").cast(pl.Int64, strict=False).is_in(YEARS)
        & (pl.col("cd_cargo").cast(pl.Int64, strict=False) == MAYOR)
        & (pl.col("cd_tipo_eleicao").cast(pl.Int64, strict=False) == ORDINARY)
    ).select(
        pl.col("ano_eleicao").cast(pl.Int32).alias("year"),
        pl.col("sg_uf"),
        pl.col("sg_ue").cast(pl.Utf8).str.zfill(5),
        pl.col("sq_candidato").cast(pl.Utf8),
        pl.col("cd_situacao_candidatura").cast(pl.Utf8),
        pl.col("cd_eleicao").cast(pl.Int64, strict=False),
    )
    before = rows.group_by("year").len()
    rows = rows.sort(["year", "sq_candidato", "cd_eleicao"]).unique(
        ["year", "sq_candidato"], keep="first", maintain_order=True
    )
    after = rows.group_by("year").len()
    towns = munis.filter(pl.col("cd_tse").is_not_null()).select("cd_tse", "cd_ibge")
    rows = rows.join(towns, left_on="sg_ue", right_on="cd_tse", how="left")
    counts: dict[str, dict[int, int]] = {"duplicates": {}, "no_town": {}}
    for y in YEARS:
        n_before = int(before.filter(pl.col("year") == y)["len"].sum())
        n_after = int(after.filter(pl.col("year") == y)["len"].sum())
        no_town = rows.filter((pl.col("year") == y) & pl.col("cd_ibge").is_null()).height
        counts["duplicates"][y] = n_before - n_after
        counts["no_town"][y] = no_town
        if n_after == 0 or no_town > MAX_NO_TOWN_SHARE * n_after:
            write_profile(
                "platform_candidacy_town",
                [(str(y), "ok", n_after - no_town), (str(y), "not_in_reference", no_town)],
            )
            raise BuildError(
                f"{y}: {no_town} of {n_after} mayoral candidacies match no municipality "
                f"(at most {MAX_NO_TOWN_SHARE:.0%})"
            )
    out = rows.filter(pl.col("cd_ibge").is_not_null()).select(
        "year", "cd_ibge", "sg_uf", "sq_candidato", "cd_situacao_candidatura"
    )
    return out.sort(["year", "cd_ibge", "sq_candidato"]), counts


# --- One year's PDFs


def read_pdfs(path: Path) -> pl.DataFrame:
    schema = pl.read_parquet_schema(path)
    if [c for c in PDF_COLUMNS if c not in schema]:
        raise BuildError(f"{path.name} lacks a column the build needs")
    return pl.read_parquet(path, columns=list(PDF_COLUMNS))


def candidacy_texts(pdfs: pl.DataFrame) -> pl.DataFrame:
    """Per (`year`, `sq_candidato`): PDFs, pages and characters of its readable parts, whether
    any part was readable, and the parts' text in part order."""
    ok = pl.col("status") == "ok"
    return (
        pdfs.sort(["year", "sq_candidato", "part"])
        .group_by(["year", "sq_candidato"], maintain_order=True)
        .agg(
            pl.len().cast(pl.Int32).alias("n_pdfs"),
            pl.col("pages").filter(ok).sum().cast(pl.Int32).alias("pages"),
            pl.col("chars").filter(ok).sum().cast(pl.Int64).alias("chars"),
            ok.any().alias("readable"),
            pl.col("text").filter(ok).str.join(platforms.PAGE_BREAK).alias("text"),
        )
    )


def status_of(readable: bool | None, chars: int | None, pages: int | None) -> str:
    if readable is None:
        return "no_pdf"
    if not readable:
        return "unreadable"
    return "text" if platformtext.has_text(int(chars or 0), int(pages or 0)) else "no_text"


def year_tables(
    year: int,
    candidacies: pl.DataFrame,
    pdfs: pl.DataFrame,
    counts: Counter[str],
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """The year's candidacy rows (every mayoral candidacy, `CANDIDACY_SCHEMA`) and segment
    rows (`SEGMENT_SCHEMA`). Stops if less than `MIN_MATCH_SHARE` of the PDFs match."""
    texts = candidacy_texts(pdfs)
    year_c = candidacies.filter(pl.col("year") == year)
    matched = texts.join(year_c.select("sq_candidato"), on="sq_candidato", how="semi")
    n_pdfs = pdfs.height
    n_matched = int(matched["n_pdfs"].sum() or 0)
    counts["pdfs"] = n_pdfs
    counts["pdfs_matched"] = n_matched
    counts["pdfs_unmatched"] = n_pdfs - n_matched
    if n_pdfs == 0 or n_matched < MIN_MATCH_SHARE * n_pdfs:
        write_profile(
            "platform_pdf_candidacy",
            [(str(year), "ok", n_matched), (str(year), "not_in_reference", n_pdfs - n_matched)],
        )
        raise BuildError(
            f"{year}: {n_matched} of {n_pdfs} PDFs match a mayoral candidacy "
            f"(at least {MIN_MATCH_SHARE:.0%})"
        )
    joined = year_c.join(texts, on=["year", "sq_candidato"], how="left")
    cand_rows: list[dict[str, Any]] = []
    seg_rows: list[dict[str, Any]] = []
    for r in joined.iter_rows(named=True):
        status = status_of(r["readable"], r["chars"], r["pages"])
        segs = platformtext.segments(r["text"], counts) if status == "text" else []
        for i, s in enumerate(segs, start=1):
            seg_rows.append(
                {
                    "year": year,
                    "cd_ibge": r["cd_ibge"],
                    "sq_candidato": r["sq_candidato"],
                    "seg": i,
                    "key": platformtext.text_key(s),
                    "words": len(s.split()),
                    "text": s,
                }
            )
        cand_rows.append(
            {
                "year": year,
                "cd_ibge": r["cd_ibge"],
                "sg_uf": r["sg_uf"],
                "sq_candidato": r["sq_candidato"],
                "cd_situacao_candidatura": r["cd_situacao_candidatura"],
                "n_pdfs": r["n_pdfs"] or 0,
                "pages": r["pages"] or 0,
                "chars": r["chars"] or 0,
                "status": status,
                "segments": len(segs),
            }
        )
        counts[f"status_{status}"] += 1
    cands = pl.DataFrame(cand_rows, schema=CANDIDACY_SCHEMA, orient="row")
    segs_df = pl.DataFrame(seg_rows, schema=SEGMENT_SCHEMA, orient="row")
    return cands, segs_df


# --- Checks and counts


def check_no_identifiers(segs: pl.DataFrame) -> None:
    """Stop if any output segment holds an ID-shaped number after masking."""
    bad = segs.filter(pl.col("text").str.contains(platformtext.ID_SHAPE.pattern)).height
    if bad:
        write_profile("platform_segment_ids", [("all", "other", bad)])
        raise BuildError(f"{bad} segments hold an ID-shaped number after masking")


def coverage(cands: pl.DataFrame) -> pl.DataFrame:
    """Counts per year and state, and per year over all states (`uf` "all"), of the
    candidacy rows given (the build gives the exploration half's). Counts only."""
    aggs = [
        pl.len().cast(pl.Int64).alias("candidacies"),
        (pl.col("status") != "no_pdf").sum().cast(pl.Int64).alias("with_pdf"),
        *[(pl.col("status") == s).sum().cast(pl.Int64).alias(s) for s in STATUSES],
        pl.col("n_pdfs").sum().cast(pl.Int64).alias("pdfs"),
        pl.col("pages").sum().cast(pl.Int64).alias("pages"),
        pl.col("segments").sum().cast(pl.Int64).alias("segments"),
    ]
    by_state = cands.group_by("year", pl.col("sg_uf").alias("uf")).agg(aggs)
    total = cands.group_by("year").agg(aggs).with_columns(pl.lit("all").alias("uf"))
    out = pl.concat([by_state, total.select(by_state.columns)])
    return out.select([pl.col(n).cast(t) for n, t in COVERAGE_SCHEMA.items()]).sort("year", "uf")


def _note(year: int, c: Counter[str], extra: dict[str, int]) -> str:
    keys = [
        "pdfs",
        "pdfs_matched",
        "pdfs_unmatched",
        *[f"status_{s}" for s in STATUSES],
        "headings",
        "short_dropped",
        "cut_long",
        "texts_in_capitals",
    ]
    parts = [f"{k}={c[k]}" for k in keys] + [f"{k}={v}" for k, v in sorted(extra.items())]
    return f"{year} (both halves): " + ", ".join(parts)


# --- Build


def build(
    store: Store,
    acquire_manifests: dict[int, dict[str, dict[str, Any]]],
    candidates_manifest: dict[str, Any],
    municipalities_manifest: dict[str, Any],
    *,
    blocks: dict[str, list[str]],
    derived_root: str,
    sealed_root: str,
    tmp_dir: Path,
    code_commit: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build the segment and candidacy files per half and `coverage.parquet`; return the
    manifest. The caller writes it when `status` is `created`. The sealed folder is never
    listed or read. Nothing is uploaded unless every check has passed."""
    explore, split_shas = read_lists(store)
    explore_ids = sorted(explore)
    yearly = acquire_entries(acquire_manifests, blocks)
    cand_entry = _file(candidates_manifest, "/candidates.parquet")
    muni_entry = _file(municipalities_manifest, "/municipalities.parquet")
    entries = [*(f for files in yearly.values() for f in files), cand_entry, muni_entry]
    hashed = input_hash(entries, split_shas)
    derived_prefix = f"{derived_root}{hashed}/"
    sealed_prefix = f"{sealed_root}{hashed}/"
    if store.exists(derived_prefix + MANIFEST_NAME):
        existing = json.loads(store.read_bytes(derived_prefix + MANIFEST_NAME))
        existing["status"] = "unchanged"
        return existing

    munis = _fetch_frame(store, muni_entry, tmp_dir, ap.MUNICIPALITY_COLUMNS)
    if munis.filter(pl.col("cd_tse").is_not_null())["cd_tse"].is_duplicated().any():
        raise BuildError("municipalities: a cd_tse appears twice")
    cands, cand_counts = mayoral_candidacies(
        _fetch_frame(store, cand_entry, tmp_dir, CANDIDATE_COLUMNS), munis
    )

    derived_dir, sealed_dir = tmp_dir / "derived", tmp_dir / "sealed"
    derived_dir.mkdir(exist_ok=True)
    sealed_dir.mkdir(exist_ok=True)
    is_explore = pl.col("cd_ibge").is_in(explore_ids)
    local: list[tuple[Path, Path]] = []
    cand_tables: list[pl.DataFrame] = []
    notes: list[str] = []
    for y, files in yearly.items():
        frames = []
        for f in files:
            path = _fetch(store, f, tmp_dir)
            try:
                frames.append(read_pdfs(path))
            finally:
                path.unlink(missing_ok=True)
        pdfs = pl.concat(frames)
        del frames
        if pdfs.filter(pl.col("year") != y).height:
            raise BuildError(f"{y}: the acquire's files hold another year")
        counts: Counter[str] = Counter()
        year_cands, segs = year_tables(y, cands, pdfs, counts)
        del pdfs
        check_no_identifiers(segs)
        explore_segs = segs.filter(is_explore)
        notes.append(
            _note(
                y,
                counts,
                {
                    "duplicate_candidacies": cand_counts["duplicates"][y],
                    "candidacies_no_town": cand_counts["no_town"][y],
                    "explore_segments": explore_segs.height,
                    "explore_distinct_keys": explore_segs["key"].n_unique(),
                },
            )
        )
        name = segments_name(y)
        sealed_file, derived_file = sealed_dir / name, derived_dir / name
        segs.filter(~is_explore).write_parquet(sealed_file, compression="zstd")
        explore_segs.write_parquet(derived_file, compression="zstd")
        local.append((sealed_file, derived_file))
        cand_tables.append(year_cands)
        del segs, explore_segs

    all_cands = pl.concat(cand_tables)
    sealed_file, derived_file = sealed_dir / CANDIDACIES, derived_dir / CANDIDACIES
    all_cands.filter(~is_explore).write_parquet(sealed_file)
    explore_cands = all_cands.filter(is_explore)
    explore_cands.write_parquet(derived_file)
    local.append((sealed_file, derived_file))
    cov = coverage(explore_cands)
    for row in cov.filter(pl.col("uf") == "all").iter_rows(named=True):
        notes.append(
            f"{row['year']} explore: candidacies={row['candidacies']}, "
            f"with_pdf={row['with_pdf']}, text={row['text']}, no_text={row['no_text']}, "
            f"unreadable={row['unreadable']}, no_pdf={row['no_pdf']}, "
            f"segments={row['segments']}"
        )
    coverage_file = derived_dir / COVERAGE
    cov.write_parquet(coverage_file)

    # Every check has passed. Sealed first; the manifest is the caller's last step.
    sealed_files = [_upload(store, sealed_prefix + p.name, p) for p, _ in local]
    out_files = [_upload(store, derived_prefix + p.name, p) for _, p in local]
    out_files.append(_upload(store, derived_prefix + COVERAGE, coverage_file))
    manifest = build_manifest(
        dataset=DATASET,
        stage="build",
        status="created",
        gcs_prefix=derived_prefix,
        files=out_files,
        inputs=[
            m["gcs_prefix"] + MANIFEST_NAME
            for m in (
                *(acquire_manifests[y][b] for y in YEARS for b in sorted(blocks)),
                candidates_manifest,
                municipalities_manifest,
            )
        ],
        notes="; ".join(notes),
        code_commit=code_commit,
        created_at=created_at,
    )
    manifest["sealed_files"] = sealed_files
    return manifest
