"""The shows panel: TCE-PR commitments for artists with their buyers' drivers (idea 0015).

Contract of the output: data/contracts/tcepr_shows_panel.md. Decisions 0001 and 0011.

Reads the 13 yearly acquires of `tcepr_shows` (2013-2025, de-identified by
`terrain.tcepr`), adds the 7-digit IBGE code from `municipalities`, and the drivers declared
in `research/ideas/0015-same-show-different-price.md`:

- the mayor's term and re-election eligibility (`mayor_incumbency_panel`, the winner's
  `finalist_eligible` of the election that started the term);
- the pre-election window (January to June of 2016, 2020 and 2024) and the COVID months;
- population (`ibge_population_annual`), current revenue per inhabitant (the acquire's
  revenue files), Pix reais of the year before per inhabitant (`cgu_amendments`, every
  Paraná town, zero where it received none);
- the middleman flag (`creditor_n_artists` of at least 2).

Rows of exploration-half municipalities (both exploration lists) go to the derived folder;
every other row, and every row whose code matches no municipality, goes only to a sealed
folder that this build creates in and never reads. Eligibility comes from the derived
incumbency panel, which holds exploration-half rows only, so sealed rows have it null.
`coverage.parquet` (derived only) holds counts per year, and the reais of rows whose
municipality code matches nothing (their half is unknown).

No input of this build holds an identifier: the acquire dropped them. `cgu_amendments`'s
`Código do Favorecido` and `Favorecido` are never read (`amendments_panel.read_cgu`).
"""

from __future__ import annotations

import gzip
import io
import json
import re
from pathlib import Path
from typing import Any

import polars as pl

from terrain import showtext, tcepr
from terrain.builds import amendments_panel as ap
from terrain.builds.amendments_panel import _fetch_frame
from terrain.builds.cell_outcomes import _upload
from terrain.builds.place_outcomes import read_lists
from terrain.builds.polling_place_tenure import BuildError, _fetch, _file
from terrain.manifest import MANIFEST_NAME, build_manifest, content_hash
from terrain.profile import write_profile
from terrain.storage import Store

__all__ = ["BuildError", "build"]

DATASET = "tcepr_shows_panel"
YEARS = tuple(range(2013, 2026))
UF = "PR"
N_MUNICIPALITIES = 399  # Paraná, DTB 2024
ELECTIONS = (2016, 2020, 2024)  # municipal elections inside YEARS
TERMS = (2012, 2016, 2020)  # elections whose terms YEARS cover with eligibility
PRE_ELECTION_MONTHS = (1, 6)  # January to June of an election year (Lei 9.504/97, art. 75)
COVID = (202003, 202112)  # commitments in these months, both included, are flagged
MIDDLEMAN_ARTISTS = 2  # creditor paid for at least this many distinct artists in the year
# The artist-key rule (declared in idea 0015 before the gate): see `artist_keys`.
KEY_ARTICLES = frozenset({"A", "O", "OS", "AS"})
KEY_TAILS = re.compile(
    r"\s+(E\s+(SUA|SEU|SEUS|SUAS)?\s*(BANDA|GRUPO|CONJUNTO|MUSICOS|CONVIDADOS?)|AO\s+VIVO)$"
)
MIN_PREFIX_WORDS = 2  # a shorter key absorbs a longer one only with at least this many words
PANEL_COLUMNS = ("cd_ibge", "win", "finalist_eligible")
POPULATION_COLUMNS = ap.POPULATION_COLUMNS

# Every module whose code decides what this build writes: this file, the acquire's module
# (its column names), `showtext` (the normalisation behind the artist key), and the modules
# of `amendments_panel` whose CGU readers it calls.
CODE_MODULES = (
    Path(__file__),
    Path(tcepr.__file__),
    Path(showtext.__file__),
    *ap.CODE_MODULES,
)

COMMITMENT_TYPES: dict[str, Any] = {
    "cd_ibge6": pl.Utf8,
    "id_empenho": pl.Utf8,
    "entity_id": pl.Utf8,
    "year": pl.Int64,
    "dt_empenho": pl.Date,
    "dt_liquidacao": pl.Date,
    "vl_empenho": pl.Float64,
    "vl_estorno": pl.Float64,
    "element": pl.Utf8,
    "item": pl.Utf8,
    "subfunction": pl.Utf8,
    "fonte_origem": pl.Utf8,
    "modality": pl.Utf8,
    "no_bid": pl.Boolean,
    "creditor_is_firm": pl.Boolean,
    "creditor_n_artists": pl.Int64,
    "verdict": pl.Utf8,
    "artist": pl.Utf8,
    "show_date": pl.Date,
    "includes_travel": pl.Boolean,
    "tabular_text": pl.Boolean,
}
ADDED: dict[str, Any] = {
    "cd_ibge": pl.Utf8,
    "artist_key": pl.Utf8,
    "ym": pl.Int64,
    "vl_net": pl.Float64,
    "fully_reversed": pl.Boolean,
    "term_election": pl.Int64,
    "pre_election": pl.Boolean,
    "covid": pl.Boolean,
    "eligible": pl.Boolean,
    "term_limited": pl.Boolean,
    "population": pl.Int64,
    "revenue_pc": pl.Float64,
    "pix_prev_reais": pl.Float64,
    "pix_prev_pc": pl.Float64,
    "middleman": pl.Boolean,
}
SCHEMA: dict[str, Any] = {**COMMITMENT_TYPES, **ADDED}
REVENUE_TYPES: dict[str, Any] = {
    "cd_ibge6": pl.Utf8,
    "year": pl.Int64,
    "current_revenue": pl.Float64,
    "revenue_months": pl.Int64,
}
TOWN_SCHEMA: dict[str, Any] = {
    "cd_ibge": pl.Utf8,
    "year": pl.Int64,
    "population": pl.Int64,
    "current_revenue": pl.Float64,
    "revenue_months": pl.Int64,
    "pix_reais": pl.Float64,
    "term_election": pl.Int64,
    "eligible": pl.Boolean,
    "commitments": pl.Int64,
    "one_show": pl.Int64,
}
COVERAGE_SCHEMA: dict[str, Any] = {
    "year": pl.Int64,
    "rows_explore": pl.Int64,
    "rows_sealed": pl.Int64,
    "rows_unmatched": pl.Int64,
    "reais_unmatched": pl.Float64,
    "towns_explore_without_revenue": pl.Int64,
    "towns_explore_without_eligibility": pl.Int64,
}
COMMITMENTS = "commitments.parquet"
TOWNS = "towns.parquet"
COVERAGE = "coverage.parquet"


def code_sources(modules: tuple[Path, ...] | None = None) -> list[str]:
    return [
        m.read_text(encoding="utf-8") for m in sorted(CODE_MODULES if modules is None else modules)
    ]


def input_hash(
    files: list[dict[str, Any]], split_shas: list[str], code: list[str] | None = None
) -> str:
    shas = ",".join(sorted(f["sha256"] for f in files))
    sources = code_sources() if code is None else code
    spec = f"years={YEARS};terms={TERMS};pre={PRE_ELECTION_MONTHS};covid={COVID}"
    return content_hash(shas, ",".join(split_shas), spec, *sources)


def term_of(year: pl.Expr) -> pl.Expr:
    """The municipal election whose term covers `year`: 2013-2016 -> 2012, ..."""
    return ((year - 1) // 4) * 4


# --- Reading


def read_gz_csv(path: Path, types: dict[str, Any]) -> pl.DataFrame:
    """A gzip CSV of the acquire, every column read as text, then typed by `types`.

    The header must hold exactly the columns of `types`, in order. Empty cells are null.
    A typed column whose text cannot be read stops the build, with the count only.
    """
    with gzip.open(path, "rb") as f:
        data = f.read()
    frame = pl.read_csv(io.BytesIO(data), infer_schema=False)
    if frame.columns != list(types):
        raise BuildError(f"{path.name}: columns differ from the acquire's contract")
    typed_cols = []
    for col, dtype in types.items():
        text = pl.col(col).str.strip_chars()
        text = pl.when(text == "").then(None).otherwise(text)
        if dtype == pl.Boolean:
            expr = text.replace_strict({"True": True, "False": False}, default=None)
        elif dtype == pl.Date:
            expr = text.str.to_date("%Y-%m-%d", strict=False)
        elif dtype == pl.Utf8:
            expr = text
        else:
            expr = text.cast(dtype, strict=False)
        typed_cols.append(expr.cast(dtype).alias(f"__{col}"))
    both = frame.with_columns(typed_cols)
    for col in types:
        filled = pl.col(col).str.strip_chars().fill_null("") != ""
        bad = both.filter(filled & pl.col(f"__{col}").is_null()).height
        if bad:
            raise BuildError(f"{path.name}: {bad} cells of {col} cannot be read")
    return both.select([pl.col(f"__{c}").alias(c) for c in types])


def acquire_entries(manifests: dict[int, dict[str, Any]]) -> dict[int, tuple[dict, dict]]:
    """(commitments entry, revenue entry) of each year; every year of YEARS is needed."""
    missing = [y for y in YEARS if y not in manifests]
    if missing:
        raise BuildError(f"no tcepr_shows acquire manifest for {len(missing)} years: {missing}")
    return {
        y: (
            _file(manifests[y], f"/commitments_{y}.csv.gz"),
            _file(manifests[y], f"/revenue_{y}.csv.gz"),
        )
        for y in YEARS
    }


def paran_municipalities(munis: pl.DataFrame) -> pl.DataFrame:
    """(`cd_ibge`, `cd_ibge6`) of Paraná; stops unless there are 399 with unique 6-digit codes."""
    pr = munis.filter(pl.col("uf") == UF).select(
        "cd_ibge", pl.col("cd_ibge").str.slice(0, 6).alias("cd_ibge6")
    )
    if pr.height != N_MUNICIPALITIES or pr["cd_ibge6"].is_duplicated().any():
        raise BuildError(
            f"municipalities: {pr.height} Paraná municipalities, expected {N_MUNICIPALITIES} "
            "with unique 6-digit codes"
        )
    return pr


def eligibility(panels: dict[int, pl.DataFrame]) -> pl.DataFrame:
    """(`term_election`, `cd_ibge`, `eligible`): the winner's `finalist_eligible` per term."""
    parts = []
    for e, panel in sorted(panels.items()):
        winners = panel.filter(pl.col("win").fill_null(False))
        if winners["cd_ibge"].is_duplicated().any():
            raise BuildError(f"mayor_incumbency_panel {e}: a municipality has two winners")
        parts.append(
            winners.select(
                pl.lit(e, dtype=pl.Int64).alias("term_election"),
                pl.col("cd_ibge").cast(pl.Utf8),
                pl.col("finalist_eligible").cast(pl.Boolean).alias("eligible"),
            )
        )
    return pl.concat(parts)


def pix_per_year(payments: pl.DataFrame, pr: pl.DataFrame) -> pl.DataFrame:
    """(`cd_ibge`, `year`, `pix_reais`) for every Paraná town and year from 2012 on.

    Individual Pix payments (`amendments_panel.parse_payments`), matched to a municipality
    by state and name (`match_recipients`), summed by payment year. A town-year with no
    payment is 0, so the value is defined for every town.
    """
    pix = payments.filter(pl.col("pix") & pl.col("cd_ibge").is_not_null()).with_columns(
        (pl.col("ym") // 100).alias("year")
    )
    sums = pix.group_by("cd_ibge", "year").agg(pl.col("value").sum().alias("pix_reais"))
    grid = pr.select("cd_ibge").join(
        pl.DataFrame({"year": list(range(YEARS[0] - 1, YEARS[-1] + 1))}), how="cross"
    )
    return grid.join(sums, on=["cd_ibge", "year"], how="left").with_columns(
        pl.col("pix_reais").fill_null(0.0)
    )


# --- The panel


def _key_base(artist: str) -> str:
    """Accents, case and spacing folded, leading articles and 'e banda'-type tails dropped."""
    words = showtext.normalise(artist).split()
    while words and words[0] in KEY_ARTICLES:
        words = words[1:]
    text = " ".join(words)
    while True:
        cut = KEY_TAILS.sub("", text).strip()
        if cut == text:
            return text
        text = cut


def artist_keys(artists: list[str]) -> dict[str, str]:
    """The declared artist-key rule (idea 0015): raw artist -> merged key.

    1. `_key_base`: accents, case and spacing folded; leading articles and 'e banda'-type
       tails (`KEY_TAILS`) dropped.
    2. Word-prefix merging: a key whose first words are another key of at least
       `MIN_PREFIX_WORDS` words takes the shortest such key ("ZECA E JUCA AO VIVO" ->
       "ZECA E JUCA"). A one-word key never absorbs another.

    Applied once to the artists of every year and town, so the same text always gets the
    same key. An artist whose base is empty keeps no key (it is left out of the map).
    """
    bases = {a: _key_base(a) for a in set(artists) if a}
    present = {b for b in bases.values() if b}
    out: dict[str, str] = {}
    for raw, b in bases.items():
        if not b:
            continue
        words = b.split()
        key = b
        for n in range(MIN_PREFIX_WORDS, len(words)):
            prefix = " ".join(words[:n])
            if prefix in present:
                key = prefix
                break
        out[raw] = key
    return out


def commitments_table(
    rows: pl.DataFrame,
    pr: pl.DataFrame,
    elig: pl.DataFrame,
    population: pl.DataFrame,
    revenue: pl.DataFrame,
    pix: pl.DataFrame,
) -> pl.DataFrame:
    """Every acquired row with the code, the window flags and the declared drivers."""
    ym = (pl.col("dt_empenho").dt.year() * 100 + pl.col("dt_empenho").dt.month()).cast(pl.Int64)
    month = pl.col("dt_empenho").dt.month()
    pop = population.select(
        pl.col("id_municipio").cast(pl.Utf8).alias("cd_ibge"),
        pl.col("ano").cast(pl.Int64).alias("year"),
        pl.col("populacao").cast(pl.Int64).alias("population"),
    )
    pop_prev = pop.select(
        "cd_ibge", (pl.col("year") + 1).alias("year"), pl.col("population").alias("pop_prev")
    )
    pix_prev = pix.select(
        "cd_ibge", (pl.col("year") + 1).alias("year"), pl.col("pix_reais").alias("pix_prev_reais")
    )
    rev = revenue.join(pr, on="cd_ibge6", how="inner").select("cd_ibge", "year", "current_revenue")
    out = (
        rows.join(pr, on="cd_ibge6", how="left")
        .with_columns(
            ym.alias("ym"),
            (pl.col("vl_empenho") - pl.col("vl_estorno").fill_null(0.0)).alias("vl_net"),
            term_of(pl.col("year")).alias("term_election"),
            (pl.col("year").is_in(list(ELECTIONS)) & month.is_between(*PRE_ELECTION_MONTHS)).alias(
                "pre_election"
            ),
            ym.is_between(*COVID).alias("covid"),
            (pl.col("creditor_n_artists") >= MIDDLEMAN_ARTISTS).alias("middleman"),
        )
        .with_columns((pl.col("vl_net") <= 0).alias("fully_reversed"))
        .join(elig, on=["term_election", "cd_ibge"], how="left")
        .with_columns((~pl.col("eligible")).alias("term_limited"))
        .join(pop, on=["cd_ibge", "year"], how="left")
        .join(pop_prev, on=["cd_ibge", "year"], how="left")
        .join(rev, on=["cd_ibge", "year"], how="left")
        .join(pix_prev, on=["cd_ibge", "year"], how="left")
        .with_columns(
            (pl.col("current_revenue") / pl.col("population")).alias("revenue_pc"),
            (pl.col("pix_prev_reais") / pl.col("pop_prev")).alias("pix_prev_pc"),
        )
    )
    return out.select([pl.col(c).cast(t) for c, t in SCHEMA.items()]).sort("cd_ibge6", "id_empenho")


def towns_table(
    pr: pl.DataFrame,
    elig: pl.DataFrame,
    population: pl.DataFrame,
    revenue: pl.DataFrame,
    pix: pl.DataFrame,
    table: pl.DataFrame,
) -> pl.DataFrame:
    """One row per Paraná town and year of YEARS, with or without commitments."""
    grid = pr.join(pl.DataFrame({"year": list(YEARS)}), how="cross")
    pop = population.select(
        pl.col("id_municipio").cast(pl.Utf8).alias("cd_ibge"),
        pl.col("ano").cast(pl.Int64).alias("year"),
        pl.col("populacao").cast(pl.Int64).alias("population"),
    )
    counts = table.group_by("cd_ibge", "year").agg(
        pl.len().cast(pl.Int64).alias("commitments"),
        (pl.col("verdict") == "one_show").sum().cast(pl.Int64).alias("one_show"),
    )
    out = (
        grid.join(revenue, on=["cd_ibge6", "year"], how="left")
        .join(pop, on=["cd_ibge", "year"], how="left")
        .join(pix, on=["cd_ibge", "year"], how="left")
        .with_columns(term_of(pl.col("year")).alias("term_election"))
        .join(elig, on=["term_election", "cd_ibge"], how="left")
        .join(counts, on=["cd_ibge", "year"], how="left")
        .with_columns(pl.col("commitments").fill_null(0), pl.col("one_show").fill_null(0))
    )
    return out.select([pl.col(c).cast(t) for c, t in TOWN_SCHEMA.items()]).sort("cd_ibge", "year")


def check_tables(table: pl.DataFrame, towns: pl.DataFrame) -> None:
    """Columns as the contract says; no identifier-shaped text; one row per key."""
    if table.columns != list(SCHEMA) or towns.columns != list(TOWN_SCHEMA):
        raise BuildError("an output's columns differ from the contract")
    for col in ("artist", "modality", "fonte_origem"):
        bad = table.filter(pl.col(col).fill_null("").str.contains(r"\d{11}")).height
        if bad:
            raise BuildError(f"{bad} cells of {col} hold 11 or more digits in a row")
    if table.select(pl.struct("cd_ibge6", "id_empenho").is_duplicated().any()).item():
        n = table.select(pl.struct("cd_ibge6", "id_empenho").is_duplicated().sum()).item()
        write_profile("tcepr_commitment_key", [("all", "duplicate", int(n))])
        raise BuildError(f"{n} commitments share a municipality and idEmpenho")
    if towns.select(pl.struct("cd_ibge", "year").is_duplicated().any()).item():
        raise BuildError("towns: a town and year appear twice")


def coverage(table: pl.DataFrame, towns: pl.DataFrame, explore_ids: list[str]) -> pl.DataFrame:
    is_explore = pl.col("cd_ibge").is_in(explore_ids)
    rows = []
    for y in YEARS:
        t = table.filter(pl.col("year") == y)
        unmatched = t.filter(pl.col("cd_ibge").is_null())
        tw = towns.filter((pl.col("year") == y) & is_explore)
        rows.append(
            {
                "year": y,
                "rows_explore": t.filter(is_explore).height,
                "rows_sealed": t.filter(~(is_explore.fill_null(False))).height,
                "rows_unmatched": unmatched.height,
                "reais_unmatched": float(unmatched["vl_empenho"].sum()),
                "towns_explore_without_revenue": tw.filter(
                    pl.col("current_revenue").is_null()
                ).height,
                "towns_explore_without_eligibility": tw.filter(
                    pl.col("eligible").is_null() & pl.col("year").is_between(2013, 2024)
                ).height,
            }
        )
    return pl.DataFrame(rows, schema=COVERAGE_SCHEMA)


# --- Build


def build(
    store: Store,
    acquire_manifests: dict[int, dict[str, Any]],
    municipalities_manifest: dict[str, Any],
    panel_manifest: dict[str, Any],
    cgu_manifest: dict[str, Any],
    population_manifest: dict[str, Any],
    *,
    derived_root: str,
    sealed_root: str,
    tmp_dir: Path,
    code_commit: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build `commitments.parquet` and `towns.parquet` per half, and `coverage.parquet`.

    Returns the manifest; the caller writes it when `status` is `created`. The sealed folder
    is never listed or read. Nothing is uploaded unless every check has passed.
    """
    explore, split_shas = read_lists(store)
    explore_ids = sorted(explore)
    yearly = acquire_entries(acquire_manifests)
    muni_entry = _file(municipalities_manifest, "/municipalities.parquet")
    panel_entries = {e: _file(panel_manifest, f"/panel_{e}.parquet") for e in TERMS}
    cgu_entry = _file(cgu_manifest, ".zip")
    pop_entry = _file(population_manifest, ".parquet")
    entries = [
        *(f for pair in yearly.values() for f in pair),
        muni_entry,
        *panel_entries.values(),
        cgu_entry,
        pop_entry,
    ]
    hashed = input_hash(entries, split_shas)
    derived_prefix = f"{derived_root}{hashed}/"
    sealed_prefix = f"{sealed_root}{hashed}/"
    if store.exists(derived_prefix + MANIFEST_NAME):
        existing = json.loads(store.read_bytes(derived_prefix + MANIFEST_NAME))
        existing["status"] = "unchanged"
        return existing

    munis_full = _fetch_frame(store, muni_entry, tmp_dir, ap.MUNICIPALITY_COLUMNS)
    pr = paran_municipalities(munis_full)
    panels = {
        e: _fetch_frame(store, entry, tmp_dir, PANEL_COLUMNS) for e, entry in panel_entries.items()
    }
    elig = eligibility(panels)
    population = _fetch_frame(store, pop_entry, tmp_dir, POPULATION_COLUMNS)

    cgu_path = _fetch(store, cgu_entry, tmp_dir)
    try:
        raw = ap.read_cgu(cgu_path)
    finally:
        cgu_path.unlink(missing_ok=True)
    individual, stats = ap.parse_payments(raw)
    del raw
    ap.check_payment_stats(stats)
    in_pr = individual.filter(pl.col("uf").str.strip_chars().str.to_uppercase() == UF)
    paid, _ = ap.match_recipients(in_pr, munis_full)
    pix = pix_per_year(paid, pr)
    del individual, in_pr, paid

    frames, revenues, notes = [], [], []
    for y, (c_entry, r_entry) in yearly.items():
        c_path, r_path = _fetch(store, c_entry, tmp_dir), _fetch(store, r_entry, tmp_dir)
        try:
            c = read_gz_csv(c_path, COMMITMENT_TYPES)
            r = read_gz_csv(r_path, REVENUE_TYPES)
        finally:
            c_path.unlink(missing_ok=True)
            r_path.unlink(missing_ok=True)
        if c.filter(pl.col("year") != y).height or r.filter(pl.col("year") != y).height:
            raise BuildError(f"{y}: the acquire's files hold another year")
        frames.append(c)
        revenues.append(r)
    rows = pl.concat(frames)
    revenue = pl.concat(revenues)
    keys = artist_keys(rows["artist"].drop_nulls().to_list())
    rows = rows.with_columns(
        pl.col("artist")
        .replace_strict(keys, default=None, return_dtype=pl.Utf8)
        .alias("artist_key")
    )
    table = commitments_table(rows, pr, elig, population, revenue, pix)
    towns = towns_table(pr, elig, population, revenue, pix, table)
    check_tables(table, towns)
    cov = coverage(table, towns, explore_ids)

    for row in cov.iter_rows(named=True):
        notes.append(
            f"{row['year']}: explore={row['rows_explore']}, sealed={row['rows_sealed']}, "
            f"unmatched={row['rows_unmatched']}, "
            f"towns_without_revenue={row['towns_explore_without_revenue']}, "
            f"towns_without_eligibility={row['towns_explore_without_eligibility']}"
        )
    half = table.filter(pl.col("cd_ibge").is_in(explore_ids))
    one = half.filter(pl.col("verdict") == "one_show")
    every_one = table.filter(pl.col("verdict") == "one_show")
    notes.append(
        f"artist keys (one_show, both halves): before={every_one['artist'].n_unique()}, "
        f"after={every_one['artist_key'].n_unique()}"
    )
    notes.append(
        f"explore: commitments={half.height}, one_show={one.height}, "
        f"artists={one['artist'].n_unique()}, artist_keys={one['artist_key'].n_unique()}, "
        f"towns={half['cd_ibge'].n_unique()}"
    )

    derived_dir, sealed_dir = tmp_dir / "derived", tmp_dir / "sealed"
    derived_dir.mkdir(exist_ok=True)
    sealed_dir.mkdir(exist_ok=True)
    local: list[tuple[Path, Path]] = []
    for name, frame in ((COMMITMENTS, table), (TOWNS, towns)):
        is_explore = pl.col("cd_ibge").is_in(explore_ids).fill_null(False)
        sealed_file, derived_file = sealed_dir / name, derived_dir / name
        frame.filter(~is_explore).write_parquet(sealed_file)
        frame.filter(is_explore).write_parquet(derived_file)
        local.append((sealed_file, derived_file))
    coverage_file = derived_dir / COVERAGE
    cov.write_parquet(coverage_file)

    # Every check has passed. Sealed first; the manifest is the caller's last step.
    sealed_files = [_upload(store, sealed_prefix + p.name, p) for p, _ in local]
    files = [_upload(store, derived_prefix + p.name, p) for _, p in local]
    files.append(_upload(store, derived_prefix + coverage_file.name, coverage_file))
    manifest = build_manifest(
        dataset=DATASET,
        stage="build",
        status="created",
        gcs_prefix=derived_prefix,
        files=files,
        inputs=[
            m["gcs_prefix"] + MANIFEST_NAME
            for m in (
                *(acquire_manifests[y] for y in YEARS),
                municipalities_manifest,
                panel_manifest,
                cgu_manifest,
                population_manifest,
            )
        ],
        notes="; ".join(notes),
        code_commit=code_commit,
        created_at=created_at,
    )
    manifest["sealed_files"] = sealed_files
    return manifest
