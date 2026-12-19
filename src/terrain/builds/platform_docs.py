"""Whole mayoral platforms of 2016, 2020 and 2024, exploration half only (idea 0050).

Contract of the output: data/contracts/platform_docs.md. Decisions 0001 and 0011.

Reads the acquires `tse_platforms_<year>_<block>` (the text of every platform PDF,
`terrain.platforms`; four blocks of states per year, which must hold the 26 states once
each), `tse_candidates` and `municipalities`. A PDF belongs to a candidacy by (`year`,
`sq_candidato`); only mayoral candidacies (`cd_cargo` 11) of the year's ordinary election
(`cd_tipo_eleicao` 2) in exploration-half municipalities (both exploration lists) are kept.
The candidacy's status follows `terrain.builds.platform_segments.status_of`. A platform with
extractable text is cut with `terrain.platformtext.segments` (ID-shaped digits and e-mail
addresses masked) and its segments are joined by a line break into one `text`.

Only exploration-half rows are written, to the derived folder. No row of another
municipality is written anywhere: this build has no sealed folder, and the text of the other
half is dropped in memory right after the files are read. No text is written to a note or an
exception message; the build checks that no output text holds an ID-shaped number.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

import polars as pl

from terrain import platforms, platformtext
from terrain.builds import amendments_panel as ap
from terrain.builds import platform_segments as ps
from terrain.builds.amendments_panel import _fetch_frame
from terrain.builds.cell_outcomes import _upload
from terrain.builds.place_outcomes import read_lists
from terrain.builds.polling_place_tenure import BuildError, _fetch, _file
from terrain.manifest import MANIFEST_NAME, build_manifest, content_hash
from terrain.profile import write_profile
from terrain.storage import Store

__all__ = ["BuildError", "build"]

DATASET = "platform_docs"
YEARS = (2016, 2020, 2024)
MIN_MATCH_SHARE = 0.80  # of a year's PDFs that must match a mayoral candidacy (both halves)
MAX_NO_TOWN_SHARE = 0.01  # of a year's mayoral candidacies whose sg_ue matches no town
SEPARATOR = "\n"  # between a platform's segments in `text`

# Every module whose code decides what this build writes: this file, the acquire's module,
# the text rules, and the modules of the helpers it imports.
CODE_MODULES = tuple(dict.fromkeys((Path(__file__), *ps.CODE_MODULES)))

DOC_SCHEMA: dict[str, Any] = {
    "year": pl.Int32,
    "cd_ibge": pl.Utf8,
    "sg_uf": pl.Utf8,
    "sg_ue": pl.Utf8,
    "sq_candidato": pl.Utf8,
    "cd_situacao_candidatura": pl.Utf8,
    "n_pdfs": pl.Int32,
    "pages": pl.Int32,
    "chars": pl.Int64,
    "status": pl.Utf8,
    "segments": pl.Int32,
    "words": pl.Int32,
    "headings": pl.Int32,
    "bullets": pl.Int32,
    "text": pl.Utf8,
}
COVERAGE_SCHEMA: dict[str, Any] = {
    "year": pl.Int32,
    "candidacies": pl.Int64,
    "with_pdf": pl.Int64,
    **{s: pl.Int64 for s in ps.STATUSES},
    "segments": pl.Int64,
    "words": pl.Int64,
}
COVERAGE = "coverage.parquet"


def docs_name(year: int) -> str:
    return f"docs_{year}.parquet"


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
    """The Parquet files of each year's acquires (`YEARS`), one per state, sorted by path.

    The rules of `platform_segments.acquire_entries`, for this build's years: the blocks
    hold the 26 states once each, every year has a manifest for every block, and each
    block's files are exactly its states, once each."""
    named = Counter(uf for ufs in blocks.values() for uf in ufs)
    twice = sorted(uf for uf, n in named.items() if n > 1)
    if twice or len(named) != ps.N_STATES:
        raise BuildError(
            f"the blocks hold {len(named)} states ({ps.N_STATES} expected); in two blocks: "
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
            states = Counter(ps.STATE_FILE.sub(r"\1", f["path"].rsplit("/", 1)[-1]) for f in got)
            wrong = sorted(set(states) ^ set(ufs)) + sorted(s for s, n in states.items() if n > 1)
            if wrong:
                raise BuildError(f"{name}: state files do not match the block: {','.join(wrong)}")
            files += got
        out[y] = sorted(files, key=lambda f: f["path"])
    return out


def mayoral_candidacies(cands: pl.DataFrame, munis: pl.DataFrame) -> tuple[pl.DataFrame, dict]:
    """One row per mayoral candidacy of the ordinary elections of `YEARS`, with `cd_ibge`.

    As `platform_segments.mayoral_candidacies`, for this build's years, keeping `sg_ue` (the
    key of `tse_candidates` and `tse_results` with `sq_candidato`). Stops if more than
    `MAX_NO_TOWN_SHARE` of a year's candidacies match no municipality. Returns the rows and
    counts per year: `duplicates` dropped, `no_town`.
    """
    rows = cands.filter(
        pl.col("ano_eleicao").cast(pl.Int64, strict=False).is_in(YEARS)
        & (pl.col("cd_cargo").cast(pl.Int64, strict=False) == ps.MAYOR)
        & (pl.col("cd_tipo_eleicao").cast(pl.Int64, strict=False) == ps.ORDINARY)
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
                "platform_docs_candidacy_town",
                [(str(y), "ok", n_after - no_town), (str(y), "not_in_reference", no_town)],
            )
            raise BuildError(
                f"{y}: {no_town} of {n_after} mayoral candidacies match no municipality "
                f"(at most {MAX_NO_TOWN_SHARE:.0%})"
            )
    out = rows.filter(pl.col("cd_ibge").is_not_null()).select(
        "year", "cd_ibge", "sg_uf", "sg_ue", "sq_candidato", "cd_situacao_candidatura"
    )
    return out.sort(["year", "cd_ibge", "sq_candidato"]), counts


def count_bullets(text: str) -> int:
    """Lines of the raw text that open with a bullet glyph or an enumerator."""
    return sum(
        1
        for line in text.replace("\f", "\n").split("\n")
        if platformtext.BULLET.match(line.strip())
    )


def year_docs(
    year: int, explore_cands: pl.DataFrame, pdfs: pl.DataFrame, counts: Counter[str]
) -> pl.DataFrame:
    """The year's rows (`DOC_SCHEMA`): every exploration-half mayoral candidacy given, with
    its platform's status and, when it has extractable text, its masked segments joined into
    `text`. `pdfs` holds only the PDFs of those candidacies."""
    texts = ps.candidacy_texts(pdfs)
    joined = explore_cands.join(texts, on=["year", "sq_candidato"], how="left")
    rows: list[dict[str, Any]] = []
    for r in joined.iter_rows(named=True):
        status = ps.status_of(r["readable"], r["chars"], r["pages"])
        segs: list[str] = []
        headings = bullets = 0
        if status == "text":
            own: Counter[str] = Counter()
            segs = platformtext.segments(r["text"], own)
            headings = own["headings"]
            bullets = count_bullets(r["text"])
        rows.append(
            {
                "year": year,
                "cd_ibge": r["cd_ibge"],
                "sg_uf": r["sg_uf"],
                "sg_ue": r["sg_ue"],
                "sq_candidato": r["sq_candidato"],
                "cd_situacao_candidatura": r["cd_situacao_candidatura"],
                "n_pdfs": r["n_pdfs"] or 0,
                "pages": r["pages"] or 0,
                "chars": r["chars"] or 0,
                "status": status,
                "segments": len(segs),
                "words": sum(len(s.split()) for s in segs),
                "headings": headings,
                "bullets": bullets,
                "text": SEPARATOR.join(segs),
            }
        )
        counts[f"status_{status}"] += 1
    return pl.DataFrame(rows, schema=DOC_SCHEMA, orient="row")


def check_no_identifiers(docs: pl.DataFrame) -> None:
    """Stop if any output text holds an ID-shaped number after masking."""
    bad = docs.filter(pl.col("text").str.contains(platformtext.ID_SHAPE.pattern)).height
    if bad:
        write_profile("platform_docs_ids", [("all", "other", bad)])
        raise BuildError(f"{bad} platforms hold an ID-shaped number after masking")


def coverage(docs: pl.DataFrame) -> pl.DataFrame:
    """Counts per year of the rows given (the exploration half's). Counts only."""
    out = docs.group_by("year").agg(
        pl.len().cast(pl.Int64).alias("candidacies"),
        (pl.col("status") != "no_pdf").sum().cast(pl.Int64).alias("with_pdf"),
        *[(pl.col("status") == s).sum().cast(pl.Int64).alias(s) for s in ps.STATUSES],
        pl.col("segments").sum().cast(pl.Int64).alias("segments"),
        pl.col("words").sum().cast(pl.Int64).alias("words"),
    )
    return out.select([pl.col(n).cast(t) for n, t in COVERAGE_SCHEMA.items()]).sort("year")


def build(
    store: Store,
    acquire_manifests: dict[int, dict[str, dict[str, Any]]],
    candidates_manifest: dict[str, Any],
    municipalities_manifest: dict[str, Any],
    *,
    blocks: dict[str, list[str]],
    derived_root: str,
    tmp_dir: Path,
    code_commit: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build `docs_<year>.parquet` and `coverage.parquet` for the exploration half; return
    the manifest. The caller writes it when `status` is `created`. Nothing is uploaded unless
    every check has passed."""
    explore, split_shas = read_lists(store)
    explore_ids = sorted(explore)
    yearly = acquire_entries(acquire_manifests, blocks)
    cand_entry = _file(candidates_manifest, "/candidates.parquet")
    muni_entry = _file(municipalities_manifest, "/municipalities.parquet")
    entries = [*(f for files in yearly.values() for f in files), cand_entry, muni_entry]
    hashed = input_hash(entries, split_shas)
    derived_prefix = f"{derived_root}{hashed}/"
    if store.exists(derived_prefix + MANIFEST_NAME):
        existing = json.loads(store.read_bytes(derived_prefix + MANIFEST_NAME))
        existing["status"] = "unchanged"
        return existing

    munis = _fetch_frame(store, muni_entry, tmp_dir, ap.MUNICIPALITY_COLUMNS)
    if munis.filter(pl.col("cd_tse").is_not_null())["cd_tse"].is_duplicated().any():
        raise BuildError("municipalities: a cd_tse appears twice")
    cands, cand_counts = mayoral_candidacies(
        _fetch_frame(store, cand_entry, tmp_dir, ps.CANDIDATE_COLUMNS), munis
    )
    explore_cands = cands.filter(pl.col("cd_ibge").is_in(explore_ids))

    out_dir = tmp_dir / "derived"
    out_dir.mkdir(exist_ok=True)
    local: list[Path] = []
    tables: list[pl.DataFrame] = []
    notes: list[str] = []
    for y, files in yearly.items():
        year_all = cands.filter(pl.col("year") == y)
        year_explore = explore_cands.filter(pl.col("year") == y)
        counts: Counter[str] = Counter()
        frames = []
        n_pdfs = n_matched = 0
        for f in files:
            path = _fetch(store, f, tmp_dir)
            try:
                frame = ps.read_pdfs(path)
            finally:
                path.unlink(missing_ok=True)
            if frame.filter(pl.col("year") != y).height:
                raise BuildError(f"{y}: the acquire's files hold another year")
            n_pdfs += frame.height
            n_matched += frame.join(
                year_all.select("sq_candidato"), on="sq_candidato", how="semi"
            ).height
            # Keep only the exploration half's PDFs; the other half's text is dropped here.
            frames.append(
                frame.join(year_explore.select("sq_candidato"), on="sq_candidato", how="semi")
            )
            del frame
        counts["pdfs"], counts["pdfs_matched"] = n_pdfs, n_matched
        if n_pdfs == 0 or n_matched < MIN_MATCH_SHARE * n_pdfs:
            write_profile(
                "platform_docs_pdf_candidacy",
                [(str(y), "ok", n_matched), (str(y), "not_in_reference", n_pdfs - n_matched)],
            )
            raise BuildError(
                f"{y}: {n_matched} of {n_pdfs} PDFs match a mayoral candidacy "
                f"(at least {MIN_MATCH_SHARE:.0%})"
            )
        docs = year_docs(y, year_explore, pl.concat(frames), counts)
        del frames
        check_no_identifiers(docs)
        notes.append(
            f"{y}: pdfs_both_halves={n_pdfs}, pdfs_matched_both_halves={n_matched}, "
            f"duplicate_candidacies={cand_counts['duplicates'][y]}, "
            f"candidacies_no_town={cand_counts['no_town'][y]}, "
            + ", ".join(f"explore_{s}={counts[f'status_{s}']}" for s in ps.STATUSES)
            + f", explore_segments={int(docs['segments'].sum())}, "
            f"explore_words={int(docs['words'].sum())}"
        )
        path = out_dir / docs_name(y)
        docs.write_parquet(path, compression="zstd")
        local.append(path)
        tables.append(docs.drop("text"))
        del docs

    coverage_file = out_dir / COVERAGE
    coverage(pl.concat(tables)).write_parquet(coverage_file)
    local.append(coverage_file)

    # Every check has passed; the manifest is the caller's last step.
    out_files = [_upload(store, derived_prefix + p.name, p) for p in local]
    return build_manifest(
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
