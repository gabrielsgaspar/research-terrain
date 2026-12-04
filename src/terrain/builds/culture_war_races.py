"""Close-race panel for idea 0024: finalists' and rivals' culture-war platform content.

Contract of the output: data/contracts/culture_war_races.md. Decisions 0001, 0011, 0017.

One row per finalist of the two-finalist mayoral races of 2016 and 2020: exactly the rows of
`mayor_incumbency_panel` for those elections, rebuilt here with that build's own code, with
the finalist's candidacy (`sq_candidato`) kept in memory to find its platform. For each row:

- the finalist's platform: its status (text, no_text, unreadable, no_pdf; the rules of
  `terrain.builds.platform_segments`), its segments (`terrain.platformtext.segments`) and the
  segments the keyword rule `terrain.culturewar` flags;
- the rivals at e: the other round-1 mayoral candidacies with votes in the town whose party
  is not the finalist's;
- the rivals at e+4: the round-1 mayoral candidacies with votes in the town whose party is
  not the finalist's party followed through mergers and federations to e+4
  (`mayor_incumbency_panel`'s rule), leaving out the finalist themself (linked by CPF or
  título, in memory only, as that panel links them).

The rivals' counts are summed over their platforms. Rows of exploration-half municipalities
(both exploration lists) go to the derived folder; every other row goes to a sealed folder
that this build only creates in and never reads. `coverage.parquet` (derived only) counts the
exploration half's round-1 candidacies with votes by platform status, per year.

No text is written anywhere: only counts. No CPF, título, name or hash of one is written to a
column, note or message.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

import polars as pl

from terrain import culturewar, platforms, platformtext
from terrain.builds import amendments_panel as ap
from terrain.builds import mayor_finance_panel as fp
from terrain.builds import mayor_incumbency_panel as mpi
from terrain.builds import platform_segments as ps
from terrain.builds.amendments_panel import _fetch_frame
from terrain.builds.cell_outcomes import _upload
from terrain.builds.place_outcomes import read_lists
from terrain.builds.polling_place_tenure import BuildError, _fetch, _file
from terrain.manifest import MANIFEST_NAME, build_manifest, content_hash
from terrain.profile import write_profile
from terrain.storage import Store

__all__ = ["BuildError", "build"]

DATASET = "culture_war_races"
ELECTIONS = (2016, 2020)
STEP = 4
YEARS = (2016, 2020, 2024)  # the platform years read: each election and its e+4
MIN_RUNNERS_WITH_PDF = 0.50  # of a year's round-1 candidacies with votes (both halves)
TOLERANCE = 1e-9
STATUSES = ps.STATUSES  # text, no_text, unreadable, no_pdf

# Every module whose code decides what this build writes: this file, the keyword rule, the
# platform modules (and theirs), and the races and rivals code of the two panels (and theirs).
CODE_MODULES = tuple(
    dict.fromkeys(
        (
            Path(__file__),
            Path(culturewar.__file__),
            *ps.CODE_MODULES,
            *fp.CODE_MODULES,
        )
    )
)

RIVAL_COUNTS = ("candidacies", "text", "segments", "cw_segments", "cw_platforms")
SCHEMA: dict[str, Any] = {
    "election": pl.Int64,
    "cd_ibge": pl.Utf8,
    "party": pl.Utf8,
    "round": pl.Int64,
    "margin": pl.Float64,
    "win": pl.Boolean,
    "fin_status": pl.Utf8,
    "fin_segments": pl.Int64,
    "fin_cw_segments": pl.Int64,
    "fin_cw_themes": pl.Utf8,
    **{f"rivals_now_{c}": pl.Int64 for c in RIVAL_COUNTS},
    "held_next": pl.Boolean,
    **{f"rivals_next_{c}": pl.Int64 for c in RIVAL_COUNTS},
}
COVERAGE_SCHEMA: dict[str, Any] = {
    "year": pl.Int64,
    "candidacies": pl.Int64,
    "with_pdf": pl.Int64,
    **{s: pl.Int64 for s in STATUSES},
    "segments": pl.Int64,
}
COVERAGE = "coverage.parquet"
PANEL_COLUMNS = ("election", "cd_ibge", "party", "margin")
MEASURE_SCHEMA: dict[str, Any] = {
    "sq_n": pl.Utf8,
    "status": pl.Utf8,
    "segments": pl.Int64,
    "cw_segments": pl.Int64,
    "cw_themes": pl.Utf8,
}


def output_name(election: int) -> str:
    return f"races_{election}.parquet"


def code_sources(modules: tuple[Path, ...] | None = None) -> list[str]:
    return [
        m.read_text(encoding="utf-8") for m in sorted(CODE_MODULES if modules is None else modules)
    ]


def input_hash(
    files: list[dict[str, Any]], split_shas: list[str], code: list[str] | None = None
) -> str:
    shas = ",".join(sorted(f["sha256"] for f in files))
    sources = code_sources() if code is None else code
    spec = f"elections={ELECTIONS},years={YEARS}"
    return content_hash(shas, ",".join(split_shas), spec, *sources)


def _sq(column: str) -> pl.Expr:
    """A candidacy number as text without spaces or leading zeros (files pad it differently)."""
    return pl.col(column).cast(pl.Utf8).str.strip_chars().str.strip_chars_start("0")


# --- The platform acquires


def acquire_files(
    manifests: dict[int, dict[str, dict[str, Any]]], blocks: dict[str, list[str]]
) -> dict[int, list[dict[str, Any]]]:
    """The Parquet files of each year's acquires (`YEARS`), one per state, sorted by path.

    Stops unless the blocks hold the 26 states once each, every year has a manifest for every
    block, and each block's files are exactly its states, once each (the rules of
    `platform_segments.acquire_entries`, for this build's years)."""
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


# --- One year's platforms


def platform_measures(pdfs: pl.DataFrame, counts: Counter[str]) -> pl.DataFrame:
    """Per candidacy with a PDF (`sq_n`): status, segments, culture-war segments and the
    themes found (`cw_themes`, comma-separated in `culturewar.THEMES` order, "" if none).
    Texts stay in memory; `counts` gets the segmenter's counts."""
    rows: list[dict[str, Any]] = []
    for r in ps.candidacy_texts(pdfs).iter_rows(named=True):
        status = ps.status_of(r["readable"], r["chars"], r["pages"])
        segs = platformtext.segments(r["text"], counts) if status == "text" else []
        flagged = 0
        seen: set[str] = set()
        for s in segs:
            found = culturewar.themes(s)
            if found:
                flagged += 1
                seen.update(found)
        rows.append(
            {
                "sq_n": str(r["sq_candidato"]).strip().lstrip("0"),
                "status": status,
                "segments": len(segs),
                "cw_segments": flagged,
                "cw_themes": ",".join(t for t in culturewar.THEMES if t in seen),
            }
        )
    out = pl.DataFrame(rows, schema=MEASURE_SCHEMA, orient="row")
    if out["sq_n"].is_duplicated().any():
        raise BuildError("two PDFs' candidacy numbers differ only in leading zeros")
    return out


def with_measures(frame: pl.DataFrame, measures: pl.DataFrame) -> pl.DataFrame:
    """`frame` (with `sq_candidato`) and its platform measure; no PDF is `no_pdf`, 0 segments."""
    return (
        frame.with_columns(_sq("sq_candidato").alias("sq_n"))
        .join(measures, on="sq_n", how="left")
        .with_columns(
            pl.col("status").fill_null("no_pdf"),
            pl.col("segments").fill_null(0),
            pl.col("cw_segments").fill_null(0),
            pl.col("cw_themes").fill_null(""),
        )
        .drop("sq_n")
    )


def check_runner_pdfs(year: int, runners: pl.DataFrame, minimum: float) -> None:
    """Stops if fewer than `minimum` of the year's round-1 candidacies with votes (both
    halves) have a PDF: a join that matches nothing would otherwise read as no platforms
    (profile `platform_runner_pdf`)."""
    n = runners.height
    with_pdf = runners.filter(pl.col("status") != "no_pdf").height
    if n == 0 or with_pdf < minimum * n:
        write_profile(
            "platform_runner_pdf",
            [(str(year), "ok", with_pdf), (str(year), "not_in_reference", n - with_pdf)],
        )
        raise BuildError(
            f"{year}: {with_pdf} of {n} round-1 mayoral candidacies with votes have a "
            f"platform PDF (at least {minimum:.0%})"
        )


# --- Races


def finalists(
    cv: pl.DataFrame, turnout: pl.DataFrame, attrs: pl.DataFrame, year: int
) -> pl.DataFrame:
    """The finalists of `year`'s two-finalist races, as `mayor_incumbency_panel.mayor_year`
    finds them, with `sq_candidato` and the link keys (in memory): `cd_ibge`, `sg_ue`,
    `sq_candidato`, `party`, `round`, `margin`, KEYS."""
    main = ap.main_election(cv)
    rows = mpi.deciding_round(cv, main)
    votes = mpi.candidacy_votes(rows)
    cattrs = mpi.attributes(attrs, year, main)
    pairs = ap.races(votes, ap.valid_votes_mayor(turnout, rows)).join(
        cattrs, on=["sg_ue", "sq_candidato"], how="left"
    )
    per_race = pairs.group_by("sg_ue").agg(
        pl.col("party").null_count().alias("no_party"),
        pl.col("party").n_unique().alias("parties"),
    )
    dropped = per_race.filter((pl.col("no_party") > 0) | (pl.col("parties") < 2))["sg_ue"]
    pairs = pairs.filter(~pl.col("sg_ue").is_in(dropped.to_list()))
    return pairs.select(
        "cd_ibge",
        "sg_ue",
        "sq_candidato",
        "party",
        pl.when(pl.col("runoff")).then(2).otherwise(1).cast(pl.Int64).alias("round"),
        ((pl.col("own") - pl.col("other")) / pl.col("valid")).alias("margin"),
        *mpi.KEYS,
    )


def _rival_sums(pairs: pl.DataFrame, prefix: str) -> pl.DataFrame:
    """(`cd_ibge`, `party`) with the rivals' counts summed (0 when it has none)."""
    return pairs.group_by("cd_ibge", "party").agg(
        pl.len().cast(pl.Int64).alias(f"{prefix}_candidacies"),
        (pl.col("status") == "text").sum().cast(pl.Int64).alias(f"{prefix}_text"),
        pl.col("segments").sum().cast(pl.Int64).alias(f"{prefix}_segments"),
        pl.col("cw_segments").sum().cast(pl.Int64).alias(f"{prefix}_cw_segments"),
        (pl.col("cw_segments") > 0).sum().cast(pl.Int64).alias(f"{prefix}_cw_platforms"),
    )


def rivals_now(fins: pl.DataFrame, runners: pl.DataFrame) -> pl.DataFrame:
    """Per finalist: the other round-1 candidacies with votes of its election and town whose
    party is not the finalist's (a candidacy without a party counts as a rival)."""
    pairs = (
        fins.select("cd_ibge", "party", pl.col("sq_candidato").alias("fin_sq"))
        .join(
            runners.select(
                "cd_ibge", pl.col("party").alias("r_party"), "sq_candidato", "status",
                "segments", "cw_segments",
            ),
            on="cd_ibge",
        )
        .filter(
            (pl.col("sq_candidato") != pl.col("fin_sq"))
            & (pl.col("r_party").is_null() | (pl.col("r_party") != pl.col("party")))
        )
    )  # fmt: skip
    return _rival_sums(pairs, "rivals_now")


def rivals_next(
    fins: pl.DataFrame, runners: pl.DataFrame, groups: dict[str, str], e: int
) -> tuple[pl.DataFrame, int]:
    """Per finalist: the round-1 candidacies with votes at e+4 in its town whose party group
    (`mayor_incumbency_panel`'s: followed through mergers, a federation's parties as one) is
    not the finalist's party's at e+4, leaving out the finalist themself (same CPF or título,
    in memory). Also the number of rivals without a party (counted as rivals)."""
    f = mpi.with_successor(fins.select("cd_ibge", "party", *mpi.KEYS), "party", e, e + STEP)
    f = mpi._grouped(f, "party_then", groups, "fin_group").drop("party_then")
    r = mpi._grouped(runners, "party", groups, "r_group").select(
        "cd_ibge",
        "r_group",
        "status",
        "segments",
        "cw_segments",
        *[pl.col(k).alias(f"r_{k}") for k in mpi.KEYS],
    )
    pairs = f.join(r, on="cd_ibge")
    same_person = pl.any_horizontal(
        [(pl.col(k) == pl.col(f"r_{k}")).fill_null(False) for k in mpi.KEYS]
    )
    other_party = pl.col("r_group").is_null() | (pl.col("r_group") != pl.col("fin_group"))
    pairs = pairs.filter(other_party & ~same_person)
    no_party = pairs.filter(pl.col("r_group").is_null()).height
    return _rival_sums(pairs, "rivals_next"), no_party


def election_table(
    e: int,
    fins: pl.DataFrame,
    runners_now: pl.DataFrame,
    runners_next: pl.DataFrame,
    groups: dict[str, str],
) -> tuple[pl.DataFrame, dict[str, int]]:
    """The rows of election `e` with the contract's columns, sorted by `cd_ibge` and `party`,
    and counts for the notes."""
    now = rivals_now(fins, runners_now)
    later, no_party = rivals_next(fins, runners_next, groups, e)
    held = runners_next["cd_ibge"].drop_nulls().unique().to_list()
    zero_now = [pl.col(f"rivals_now_{c}").fill_null(0) for c in RIVAL_COUNTS]
    next_cols = [
        pl.when(pl.col("held_next")).then(pl.col(f"rivals_next_{c}").fill_null(0))
        for c in RIVAL_COUNTS
    ]
    rows = (
        fins.join(now, on=["cd_ibge", "party"], how="left")
        .join(later, on=["cd_ibge", "party"], how="left")
        .with_columns(
            pl.lit(e, dtype=pl.Int64).alias("election"),
            (pl.col("margin") > 0).alias("win"),
            pl.col("status").alias("fin_status"),
            pl.col("segments").alias("fin_segments"),
            pl.col("cw_segments").alias("fin_cw_segments"),
            pl.col("cw_themes").alias("fin_cw_themes"),
            pl.col("cd_ibge").is_in(held).alias("held_next"),
        )
        .with_columns(zero_now)
        .with_columns(next_cols)
    )
    unlinkable = fins.filter(~mpi._linkable()).height
    table = rows.select([pl.col(n).cast(t) for n, t in SCHEMA.items()]).sort(["cd_ibge", "party"])
    return table, {"rivals_next_without_party": no_party, "finalists_unlinkable": unlinkable}


# --- Checks


def check_against_panel(
    e: int, table: pl.DataFrame, panel: pl.DataFrame, explore: list[str]
) -> None:
    """Stops unless the exploration half's (`cd_ibge`, `party`, `margin`) rows are exactly
    the incumbency panel's (profile `panel_rows`)."""
    half = table.filter(pl.col("cd_ibge").is_in(explore)).select("cd_ibge", "party", "margin")
    joined = half.join(
        panel.select("cd_ibge", "party", pl.col("margin").alias("panel_margin")),
        on=["cd_ibge", "party"],
        how="full",
        coalesce=True,
    )
    not_panel = joined.filter(pl.col("panel_margin").is_null()).height
    missing = joined.filter(pl.col("margin").is_null()).height
    off = joined.filter((pl.col("margin") - pl.col("panel_margin")).abs() > TOLERANCE).height
    if not_panel or missing or off:
        write_profile(
            "panel_rows",
            [
                (str(e), "ok", joined.height - not_panel - missing - off),
                (str(e), "not_in_reference", not_panel),
                (str(e), "inconsistent", off),
                (str(e), "other", missing),
            ],
        )
        raise BuildError(
            f"{e}: the rows are not the incumbency panel's: not_in_panel={not_panel}, "
            f"panel_rows_missing={missing}, margin_differs={off}"
        )


def check_table(e: int, table: pl.DataFrame) -> None:
    """The contract's columns; no 11-, 12- or 14-digit number in a text column; counts not
    below 0; text segments no more than segments."""
    if table.schema != pl.Schema(SCHEMA):
        raise BuildError(f"{e}: the columns differ from the contract")
    identifiers = [
        c
        for c, t in table.schema.items()
        if t == pl.Utf8 and table[c].str.contains(r"^\s*(\d{11}|\d{12}|\d{14})\s*$").any()
    ]
    if identifiers:
        raise BuildError(f"{e}: a text column holds an 11-, 12- or 14-digit number")
    ints = [c for c, t in SCHEMA.items() if t == pl.Int64 and c not in ("election", "round")]
    if table.filter(pl.any_horizontal(pl.col(c) < 0 for c in ints)).height:
        raise BuildError(f"{e}: a count is below 0")
    over = [("fin_cw_segments", "fin_segments")] + [
        (f"rivals_{w}_cw_segments", f"rivals_{w}_segments") for w in ("now", "next")
    ]
    if table.filter(pl.any_horizontal(pl.col(a) > pl.col(b) for a, b in over)).height:
        raise BuildError(f"{e}: more culture-war segments than segments")


def coverage(year: int, runners: pl.DataFrame) -> dict[str, Any]:
    """Counts of the round-1 candidacies with votes given (the build gives the exploration
    half's) by platform status."""
    by = Counter(runners["status"].to_list())
    return {
        "year": year,
        "candidacies": runners.height,
        "with_pdf": runners.height - by["no_pdf"],
        **{s: by[s] for s in STATUSES},
        "segments": int(runners["segments"].sum() or 0),
    }


def _finalist_notes(e: int, table: pl.DataFrame) -> str:
    """Treatment-side counts only (no rival count): finalists with a culture-war segment, by
    theme, and races with exactly one such finalist, in all and at |margin| <= 0.135."""
    cw = table.with_columns((pl.col("fin_cw_segments") > 0).alias("cw"))
    per_race = cw.group_by("cd_ibge").agg(
        pl.col("cw").sum().alias("n_cw"), pl.col("margin").abs().max().alias("abs_margin")
    )
    one = per_race.filter(pl.col("n_cw") == 1)

    def has_theme(theme: str) -> pl.Expr:
        return pl.col("fin_cw_themes").str.split(",").list.contains(theme)

    return (
        f"E{e} explore: finalists={cw.height}, finalists_text="
        f"{cw.filter(pl.col('fin_status') == 'text').height}, finalists_cw="
        f"{cw.filter(pl.col('cw')).height}, races={per_race.height}, races_one_cw={one.height}, "
        f"races_one_cw_within_0.135={one.filter(pl.col('abs_margin') <= 0.135).height}, "
        f"races_two_cw={per_race.filter(pl.col('n_cw') == 2).height}, "
        + ", ".join(
            f"finalists_theme_{t}={cw.filter(has_theme(t)).height}" for t in culturewar.THEMES
        )
    )


def _year_note(year: int, c: Counter[str], cov: dict[str, Any]) -> str:
    keys = ["pdfs", "pdfs_runners", "runners", "runners_with_pdf"]
    parts = [f"{k}={c[k]}" for k in keys]
    parts += [f"status_{s}={c[f'status_{s}']}" for s in STATUSES]
    parts += [f"explore_{k}={cov[k]}" for k in ("candidacies", "with_pdf", *STATUSES)]
    return f"Y{year} (both halves unless explore_): " + ", ".join(parts)


# --- Build


def build(
    store: Store,
    acquire_manifests: dict[int, dict[str, dict[str, Any]]],
    results_manifest: dict[str, Any],
    candidates_manifest: dict[str, Any],
    parties_manifest: dict[str, Any],
    panel_manifest: dict[str, Any],
    *,
    blocks: dict[str, list[str]],
    derived_root: str,
    sealed_root: str,
    tmp_dir: Path,
    min_runners_with_pdf: float = MIN_RUNNERS_WITH_PDF,
    code_commit: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build the per-election, per-half Parquet files and `coverage.parquet`; return the
    manifest. The caller writes it when `status` is `created`. The sealed folder is never
    listed or read. Nothing is uploaded unless every check has passed."""
    explore, split_shas = read_lists(store)
    explore_ids = sorted(explore)
    yearly = acquire_files(acquire_manifests, blocks)
    vote_entries = {y: _file(results_manifest, f"/candidate_votes_{y}.parquet") for y in YEARS}
    turnout_entries = {e: _file(results_manifest, f"/turnout_{e}.parquet") for e in ELECTIONS}
    next_years = [e + STEP for e in ELECTIONS]
    coalition_entries = {y: _file(parties_manifest, f"/coalitions_{y}.parquet") for y in next_years}
    cand_entry = _file(candidates_manifest, "/candidates.parquet")
    panel_entries = {e: _file(panel_manifest, "/" + mpi.output_name(e)) for e in ELECTIONS}
    entries = [
        *(f for files in yearly.values() for f in files),
        *vote_entries.values(),
        *turnout_entries.values(),
        *coalition_entries.values(),
        cand_entry,
        *panel_entries.values(),
    ]
    hashed = input_hash(entries, split_shas)
    derived_prefix = f"{derived_root}{hashed}/"
    sealed_prefix = f"{sealed_root}{hashed}/"
    if store.exists(derived_prefix + MANIFEST_NAME):
        existing = json.loads(store.read_bytes(derived_prefix + MANIFEST_NAME))
        existing["status"] = "unchanged"
        return existing

    attrs = _fetch_frame(store, cand_entry, tmp_dir, mpi.CANDIDATE_COLUMNS)
    is_explore = pl.col("cd_ibge").is_in(explore_ids)
    runners: dict[int, pl.DataFrame] = {}
    fins: dict[int, pl.DataFrame] = {}
    cov: list[dict[str, Any]] = []
    notes: list[str] = []
    for y in YEARS:
        cv = _fetch_frame(store, vote_entries[y], tmp_dir, mpi.VOTES_COLUMNS)
        frames = []
        for f in yearly[y]:
            path = _fetch(store, f, tmp_dir)
            try:
                frames.append(ps.read_pdfs(path))
            finally:
                path.unlink(missing_ok=True)
        pdfs = pl.concat(frames)
        del frames
        if pdfs.filter(pl.col("year") != y).height:
            raise BuildError(f"{y}: the acquire's files hold another year")
        counts: Counter[str] = Counter()
        measures = platform_measures(pdfs, counts)
        counts["pdfs"] = pdfs.height
        del pdfs
        runners[y] = with_measures(fp.runners(cv, attrs, y), measures)
        check_runner_pdfs(y, runners[y], min_runners_with_pdf)
        counts["runners"] = runners[y].height
        counts["runners_with_pdf"] = runners[y].filter(pl.col("status") != "no_pdf").height
        matched = runners[y].select(_sq("sq_candidato").alias("sq_n"))
        counts["pdfs_runners"] = measures.join(matched, on="sq_n", how="semi").height
        for s in STATUSES:
            counts[f"status_{s}"] = runners[y].filter(pl.col("status") == s).height
        if y in ELECTIONS:
            t = _fetch_frame(store, turnout_entries[y], tmp_dir, mpi.TURNOUT_COLUMNS)
            fins[y] = with_measures(finalists(cv, t, attrs, y), measures)
        c = coverage(y, runners[y].filter(is_explore))
        cov.append(c)
        notes.append(_year_note(y, counts, c))
        del measures
    del attrs

    tables: dict[int, pl.DataFrame] = {}
    for e in ELECTIONS:
        groups = mpi._groups(store, coalition_entries[e + STEP], tmp_dir, e + STEP)
        table, counts_e = election_table(e, fins[e], runners[e], runners[e + STEP], groups)
        panel = _fetch_frame(store, panel_entries[e], tmp_dir, PANEL_COLUMNS).drop("election")
        check_against_panel(e, table, panel, explore_ids)
        check_table(e, table)
        tables[e] = table
        notes.append(_finalist_notes(e, table.filter(is_explore)))
        notes.append(
            f"E{e}: rows_both_halves={table.height}, "
            + ", ".join(f"{k}={v}" for k, v in sorted(counts_e.items()))
        )

    derived_dir, sealed_dir = tmp_dir / "derived", tmp_dir / "sealed"
    derived_dir.mkdir(exist_ok=True)
    sealed_dir.mkdir(exist_ok=True)
    local: list[tuple[Path, Path]] = []
    for e, table in tables.items():
        sealed_file, derived_file = sealed_dir / output_name(e), derived_dir / output_name(e)
        table.filter(~is_explore).write_parquet(sealed_file)
        table.filter(is_explore).write_parquet(derived_file)
        local.append((sealed_file, derived_file))
    coverage_file = derived_dir / COVERAGE
    pl.DataFrame(cov, schema=COVERAGE_SCHEMA).write_parquet(coverage_file)

    # Every check has passed. Sealed first; the manifest is the caller's last step.
    sealed_files = [_upload(store, sealed_prefix + p.name, p) for p, _ in local]
    files = [_upload(store, derived_prefix + p.name, p) for _, p in local]
    files.append(_upload(store, derived_prefix + COVERAGE, coverage_file))
    manifest = build_manifest(
        dataset=DATASET,
        stage="build",
        status="created",
        gcs_prefix=derived_prefix,
        files=files,
        inputs=[
            m["gcs_prefix"] + MANIFEST_NAME
            for m in (
                *(acquire_manifests[y][b] for y in YEARS for b in sorted(blocks)),
                results_manifest,
                candidates_manifest,
                parties_manifest,
                panel_manifest,
            )
        ],
        notes="; ".join(notes),
        code_commit=code_commit,
        created_at=created_at,
    )
    manifest["sealed_files"] = sealed_files
    return manifest
