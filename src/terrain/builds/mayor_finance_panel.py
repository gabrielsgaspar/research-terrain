"""Campaign money four years later: the mayoral finance panel (idea 0012, campaign 0017).

Contract of the output: data/contracts/mayor_finance_panel.md. Decisions 0003, 0011 and 0016.

Exactly the rows of `mayor_incumbency_panel` for elections 2016 and 2020 (`election`,
`cd_ibge`, `party`), rebuilt here with that build's own code (`mayor_year`), for both halves.
For each row, the campaign receipts at e+4 of two candidacies: the party's round-1 mayoral
candidacy (`party_next`, any party of its federation) and the finalist's own (linked by CPF or
título in memory only, as the panel links them). Receipts come from TSE's candidate accounts
(`tse_campaign_finance`), summed by source: the public campaign fund (FEFC), the party fund
and all other sources. Rows of exploration-half municipalities (both exploration lists) go to
the derived folder; every other row goes to a sealed folder that this build only creates in
and never reads. `coverage.parquet` (derived only) holds counts per year.

The receipts files hold donors' names and CPF or CNPJ, and candidates' CPFs. Those columns are
never read: only the columns named in `COLUMNS` are parsed, and a mapped name that looks like
an identifier column stops the build. No CPF, voter ID, name or hash of one is written to a
column, a note or an exception message.
"""

from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path
from typing import Any

import polars as pl

from terrain.builds import amendments_panel as ap
from terrain.builds import mayor_incumbency_panel as mpi
from terrain.builds.amendments_panel import _fetch_frame
from terrain.builds.cell_outcomes import _upload
from terrain.builds.place_outcomes import read_lists
from terrain.builds.polling_place_tenure import BuildError, _fetch, _file
from terrain.manifest import MANIFEST_NAME, build_manifest, content_hash
from terrain.profile import write_profile
from terrain.storage import Store

__all__ = ["BuildError", "build"]

DATASET = "mayor_finance_panel"
ELECTIONS = (2016, 2020)
STEP = 4
MAYOR = 11
MIN_COVERAGE = 0.80  # round-1 mayoral candidacies with votes that have accounts, per year
SOURCE_TOLERANCE = 1.0  # reais: the three sources must add to the total within this
CHUNK_BYTES = 1 << 24

# The receipts member of each zip (facts checked on 2026-11-30, data/catalog.yaml).
MEMBER = "receitas_candidatos_{year}_BRASIL.csv"

# The receipts columns this build reads, by role: the first name found in the header is used.
# A repair (decision 0016) may add a name to a role; never a role that reads an identifier.
COLUMNS: dict[str, tuple[str, ...]] = {
    "year": ("AA_ELEICAO",),
    "round": ("ST_TURNO",),
    "accounts_type": ("TP_PRESTACAO_CONTAS",),
    "unit": ("SG_UE",),
    "office": ("CD_CARGO",),
    "candidacy": ("SQ_CANDIDATO",),
    "source_code": ("CD_FONTE_RECEITA",),
    "source_label": ("DS_FONTE_RECEITA",),
    "value": ("VR_RECEITA",),
}
# Header names that hold or may hold a personal identifier or a name: never read.
IDENTIFIER_COLUMN = re.compile(r"CPF|CNPJ|TITULO|NM_|RECIBO|DOCUMENTO", re.IGNORECASE)

# (code, label) of `CD_FONTE_RECEITA` / `DS_FONTE_RECEITA` and the column each sums into.
# "-1"/"#NULO" is the zero-value row TSE writes for accounts with no receipt: it counts as a
# row of the accounts (has_accounts) but into no source, so a non-zero one breaks the sum.
SOURCES: dict[tuple[str, str], str | None] = {
    ("2", "FUNDO ESPECIAL"): "fefc",
    ("0", "FUNDO PARTIDARIO"): "party_fund",
    ("1", "OUTROS RECURSOS"): "other",
    ("-1", "#NULO"): None,
}
MONEY = ("total", "fefc", "party_fund", "other")

SCHEMA: dict[str, Any] = {
    "election": pl.Int64,
    "cd_ibge": pl.Utf8,
    "party": pl.Utf8,
    "party_total_next": pl.Float64,
    "party_fefc_next": pl.Float64,
    "party_fund_next": pl.Float64,
    "party_other_next": pl.Float64,
    "party_has_accounts_next": pl.Boolean,
    "fin_total_next": pl.Float64,
    "fin_fefc_next": pl.Float64,
    "fin_fund_next": pl.Float64,
    "fin_other_next": pl.Float64,
    "fin_has_accounts_next": pl.Boolean,
}
OUT_NAME = {"total": "total", "fefc": "fefc", "party_fund": "fund", "other": "other"}
COVERAGE_SCHEMA: dict[str, Any] = {
    "year": pl.Int64,
    "candidacies": pl.Int64,
    "with_accounts": pl.Int64,
    "share": pl.Float64,
}
PANEL_COLUMNS = ("election", "cd_ibge", "party", "party_runs_next", "finalist_runs_next")

# Every module whose code decides what this build writes: this file and every module the
# incumbency panel's path hashes (its races and links are recomputed here with its code).
CODE_MODULES = (Path(__file__), *mpi.CODE_MODULES)


def output_name(election: int) -> str:
    return f"panel_{election}.parquet"


def code_sources(modules: tuple[Path, ...] | None = None) -> list[str]:
    return [
        m.read_text(encoding="utf-8") for m in sorted(CODE_MODULES if modules is None else modules)
    ]


def input_hash(
    files: list[dict[str, Any]],
    split_shas: list[str],
    elections: tuple[int, ...] = ELECTIONS,
    code: list[str] | None = None,
) -> str:
    shas = ",".join(sorted(f["sha256"] for f in files))
    sources = code_sources() if code is None else code
    spec = ",".join(str(e) for e in sorted(elections))
    return content_hash(shas, ",".join(split_shas), spec, *sources)


def _norm(column: str) -> pl.Expr:
    """A TSE code as text without spaces or leading zeros (files pad codes differently)."""
    return pl.col(column).cast(pl.Utf8).str.strip_chars().str.strip_chars_start("0")


# --- Reading the receipts


def map_columns(header: list[str], columns: dict[str, tuple[str, ...]] = COLUMNS) -> dict[str, str]:
    """{role: header name} for every role; stops naming the missing roles and the header."""
    for names in columns.values():
        bad = [n for n in names if IDENTIFIER_COLUMN.search(n)]
        if bad:
            raise BuildError(f"the column table maps an identifier column: {bad}")
    found = {role: next((n for n in names if n in header), None) for role, names in columns.items()}
    missing = [role for role, name in found.items() if name is None]
    if missing:
        raise BuildError(
            f"the receipts file lacks columns for {missing} (looked for "
            f"{[columns[r] for r in missing]}); columns found: {header}"
        )
    return {role: str(name) for role, name in found.items()}


def read_receipts(zip_path: Path, tmp_dir: Path, year: int) -> pl.DataFrame:
    """The mapped columns of the year's receipts member, as text, renamed to their roles.

    The member is decoded (Latin-1) in chunks into a temporary UTF-8 file, read and deleted.
    Only the mapped columns are parsed; the others never enter a frame.
    """
    member = MEMBER.format(year=year)
    target = tmp_dir / f"receipts_{year}.utf8.csv"
    try:
        with zipfile.ZipFile(zip_path) as zf:
            if member not in zf.namelist():
                raise BuildError(f"{zip_path.name} has no member {member}")
            with zf.open(member) as src, target.open("wb") as out:
                while chunk := src.read(CHUNK_BYTES):
                    out.write(chunk.decode("latin-1").encode("utf-8"))
        header = pl.read_csv(
            target, separator=";", quote_char='"', infer_schema=False, n_rows=0
        ).columns
        mapping = map_columns(header)
        frame = pl.read_csv(
            target,
            separator=";",
            quote_char='"',
            infer_schema=False,
            columns=list(mapping.values()),
        )
    finally:
        target.unlink(missing_ok=True)
    return frame.select(pl.col(name).alias(role) for role, name in mapping.items())


def parse_receipts(raw: pl.DataFrame, year: int) -> tuple[pl.DataFrame, dict[str, Any]]:
    """Mayoral receipts of `year` with `value` in reais and the source each sums into.

    Stops (counts only) on a value that cannot be read or a (code, label) source pair that is
    not one of `SOURCES`. Returns the rows and counts for the notes.
    """
    rows = raw.filter(
        (pl.col("office").cast(pl.Int64, strict=False) == MAYOR)
        & (pl.col("year").cast(pl.Int64, strict=False) == year)
    )
    text = pl.col("value").str.strip_chars()
    decimal = (
        pl.when(text.str.contains(","))
        .then(text.str.replace_all(r"\.", "").str.replace(",", "."))
        .otherwise(text)
    )
    rows = rows.with_columns(
        decimal.cast(pl.Float64, strict=False).alias("reais"),
        pl.col("source_code").str.strip_chars().alias("source_code"),
        pl.col("source_label").str.strip_chars().alias("source_label"),
    )
    unread = rows.filter(pl.col("reais").is_null()).height
    if unread:
        write_profile(
            "receipt_values",
            [(str(year), "ok", rows.height - unread), (str(year), "unparseable", unread)],
        )
        raise BuildError(f"{year}: {unread} mayoral receipt values cannot be read as reais")
    pairs = rows.group_by("source_code", "source_label").len().sort("len", descending=True)
    unknown = [(c, lab, n) for c, lab, n in pairs.iter_rows() if (c, lab) not in SOURCES]
    if unknown:
        write_profile(
            "receipt_sources",
            [(str(year), "ok", rows.height - sum(n for *_, n in unknown))]
            + [(str(year), "not_in_reference", sum(n for *_, n in unknown))],
        )
        listed = ", ".join(f"{c}/{lab}: {n} rows" for c, lab, n in unknown[:10])
        raise BuildError(f"{year}: receipt sources not in the table: {listed}")
    lookup = pl.DataFrame(
        {
            "source_code": [k[0] for k in SOURCES],
            "source_label": [k[1] for k in SOURCES],
            "into": list(SOURCES.values()),
        },
        schema={"source_code": pl.Utf8, "source_label": pl.Utf8, "into": pl.Utf8},
    )
    rows = rows.join(lookup, on=["source_code", "source_label"], how="left")
    counts = {
        "rows": rows.height,
        "round2_rows": rows.filter(pl.col("round").cast(pl.Int64, strict=False) == 2).height,
        "no_receipt_rows": rows.filter(pl.col("into").is_null()).height,
        "by_source": {
            str(k or "none"): n
            for k, n in rows.group_by("into").len().sort("into", nulls_last=True).iter_rows()
        },
        "accounts_types": {
            str(k): n
            for k, n in rows.unique(subset=["unit", "candidacy"])
            .group_by("accounts_type")
            .len()
            .sort("accounts_type")
            .iter_rows()
        },
    }
    return rows, counts


def candidacy_money(rows: pl.DataFrame, year: int) -> pl.DataFrame:
    """One row per candidacy with accounts: `sg_ue_n`, `sq_n` (normalised keys), the four sums
    in reais and `n_rows`. Stops on a total or a source below 0 after netting, or sources that
    do not add up."""
    money = rows.group_by(_norm("unit").alias("sg_ue_n"), _norm("candidacy").alias("sq_n")).agg(
        pl.col("reais").sum().alias("total"),
        *(pl.col("reais").filter(pl.col("into") == kind).sum().alias(kind) for kind in MONEY[1:]),
        pl.len().alias("n_rows"),
    )
    negative = money.filter(pl.any_horizontal(pl.col(k) < 0 for k in MONEY)).height
    if negative:
        write_profile(
            "candidacy_totals",
            [(str(year), "ok", money.height - negative), (str(year), "out_of_range", negative)],
        )
        raise BuildError(f"{year}: {negative} mayoral candidacies have a sum below 0 after netting")
    parts = pl.col("fefc") + pl.col("party_fund") + pl.col("other")
    off = money.filter((parts - pl.col("total")).abs() > SOURCE_TOLERANCE).height
    if off:
        write_profile(
            "source_sums",
            [(str(year), "ok", money.height - off), (str(year), "inconsistent", off)],
        )
        raise BuildError(f"{year}: {off} mayoral candidacies' sources do not add to the total")
    return money


# --- Candidacies at e+4


def runners(cv: pl.DataFrame, attrs: pl.DataFrame, year: int) -> pl.DataFrame:
    """Round-1 mayoral candidacies with votes of `year` (the incumbency panel's `runners`),
    with their keys: `cd_ibge`, `sg_ue`, `sq_candidato`, `party` and the link keys."""
    main = ap.main_election(cv)
    first = cv.filter(
        (pl.col("cd_cargo").cast(pl.Int64, strict=False) == MAYOR)
        & (pl.col("nr_turno").cast(pl.Int64, strict=False) == 1)
        & (pl.col("cd_eleicao").cast(pl.Int64, strict=False) == main)
    ).with_columns(pl.lit(False).alias("runoff"))
    votes = mpi.candidacy_votes(first)
    cattrs = mpi.attributes(attrs, year, main)
    return votes.join(cattrs, on=["sg_ue", "sq_candidato"], how="left").select(
        "cd_ibge", "sg_ue", "sq_candidato", "party", *mpi.KEYS
    )


def coverage(year: int, cands: pl.DataFrame, money: pl.DataFrame) -> dict[str, Any]:
    """Round-1 mayoral candidacies with votes (both halves) and those with accounts."""
    keyed = cands.select(_norm("sg_ue").alias("sg_ue_n"), _norm("sq_candidato").alias("sq_n"))
    with_accounts = keyed.join(money.select("sg_ue_n", "sq_n"), on=["sg_ue_n", "sq_n"]).height
    n = keyed.height
    return {
        "year": year,
        "candidacies": n,
        "with_accounts": with_accounts,
        "share": with_accounts / n if n else 0.0,
    }


def check_coverage(table: list[dict[str, Any]], minimum: float = MIN_COVERAGE) -> None:
    """Stops if fewer than `minimum` of a year's candidacies have accounts (profile
    `accounts_coverage`): a year whose keys do not join would otherwise read as no money."""
    low = [c for c in table if c["share"] < minimum]
    if low:
        write_profile(
            "accounts_coverage",
            [(str(c["year"]), "ok", c["with_accounts"]) for c in table]
            + [
                (str(c["year"]), "not_in_reference", c["candidacies"] - c["with_accounts"])
                for c in table
            ],
        )
        c = low[0]
        raise BuildError(
            f"{c['year']}: {c['with_accounts']} of {c['candidacies']} mayoral candidacies "
            f"with votes have accounts, below {minimum:.0%}"
        )


def _sum_links(links: pl.DataFrame, money: pl.DataFrame, prefix: str) -> pl.DataFrame:
    """(`cd_ibge`, `party`) with the money of its linked candidacies, summed; 0 and has_accounts
    false for a candidacy without accounts."""
    keyed = links.with_columns(
        _norm("sg_ue").alias("sg_ue_n"), _norm("sq_candidato").alias("sq_n")
    ).join(money, on=["sg_ue_n", "sq_n"], how="left")
    return keyed.group_by("cd_ibge", "party").agg(
        *(pl.col(k).fill_null(0.0).sum().alias(f"{prefix}_{OUT_NAME[k]}_next") for k in MONEY),
        pl.col("n_rows").is_not_null().any().alias(f"{prefix}_has_accounts_next"),
        pl.len().alias(f"{prefix}_candidacies"),
    )


def party_links(
    finalists: pl.DataFrame, after: pl.DataFrame, groups: dict[str, str], e: int
) -> pl.DataFrame:
    """The round-1 candidacies at e+4 of each finalist's party followed through mergers to
    e+4, or of any party of its federation there: `cd_ibge`, `party`, `sg_ue`, `sq_candidato`."""
    fin = mpi.with_successor(finalists.select("cd_ibge", "party"), "party", e, e + STEP)
    fin = mpi._grouped(fin, "party_then", groups, "group").drop("party_then")
    later = mpi._grouped(after, "party", groups, "group").filter(pl.col("group").is_not_null())
    return fin.join(
        later.select("cd_ibge", "group", "sg_ue", "sq_candidato"), on=["cd_ibge", "group"]
    ).select("cd_ibge", "party", "sg_ue", "sq_candidato")


def finalist_links(finalists: pl.DataFrame, after: pl.DataFrame) -> pl.DataFrame:
    """The finalist's own round-1 candidacy at e+4 in the same municipality, by CPF or título
    (in memory): `cd_ibge`, `party`, `sg_ue`, `sq_candidato`."""
    parts = []
    for key in mpi.KEYS:
        target = after.filter(pl.col(key).is_not_null()).select(
            "cd_ibge", key, "sg_ue", "sq_candidato"
        )
        parts.append(
            finalists.filter(pl.col(key).is_not_null())
            .select("cd_ibge", "party", key)
            .join(target, on=["cd_ibge", key])
            .select("cd_ibge", "party", "sg_ue", "sq_candidato")
        )
    return pl.concat(parts).unique(maintain_order=True)


def election_table(
    e: int,
    finalists: pl.DataFrame,
    after: pl.DataFrame,
    groups: dict[str, str],
    money: pl.DataFrame,
) -> tuple[pl.DataFrame, dict[str, int]]:
    """The rows of election `e` with the contract's columns, sorted by `cd_ibge` and `party`;
    also counts for the notes (rows whose party or finalist links two candidacies)."""
    party = _sum_links(party_links(finalists, after, groups, e), money, "party")
    own = _sum_links(finalist_links(finalists, after), money, "fin")
    rows = (
        finalists.select("cd_ibge", "party")
        .join(party, on=["cd_ibge", "party"], how="left")
        .join(own, on=["cd_ibge", "party"], how="left")
        .with_columns(pl.lit(e, dtype=pl.Int64).alias("election"))
    )
    counts = {
        "party_two_candidacies": rows.filter(pl.col("party_candidacies") > 1).height,
        "finalist_two_candidacies": rows.filter(pl.col("fin_candidacies") > 1).height,
    }
    table = rows.select([pl.col(n).cast(t) for n, t in SCHEMA.items()]).sort(["cd_ibge", "party"])
    return table, counts


# --- Checks


def check_against_panel(
    e: int, table: pl.DataFrame, panel: pl.DataFrame, races_both_halves: int, explore: list[str]
) -> None:
    """Stops unless the rows are the incumbency panel's: on the exploration half the same
    (`cd_ibge`, `party`) rows, a party candidacy exactly where `party_runs_next` is true and a
    finalist candidacy exactly where `finalist_runs_next` is true; in both halves the panel
    manifest's race count (profile `panel_rows`)."""
    half = table.filter(pl.col("cd_ibge").is_in(explore))
    joined = half.join(
        panel.with_columns(pl.lit(True).alias("_in_panel")),
        on=["cd_ibge", "party"],
        how="full",
        coalesce=True,
    )
    not_panel = joined.filter(pl.col("_in_panel").is_null()).height
    missing = joined.filter(pl.col("election").is_null()).height
    both = joined.filter(pl.col("_in_panel").is_not_null() & pl.col("election").is_not_null())
    party_off = both.filter(
        pl.col("party_total_next").is_not_null() != pl.col("party_runs_next").fill_null(False)
    ).height
    fin_off = both.filter(
        pl.col("fin_total_next").is_not_null() != pl.col("finalist_runs_next").fill_null(False)
    ).height
    races = table.select("cd_ibge").unique().height
    bad = {
        "not_in_panel": not_panel,
        "panel_rows_missing": missing,
        "party_run_differs": party_off,
        "finalist_run_differs": fin_off,
        "races_differ": int(races != races_both_halves),
    }
    if any(bad.values()):
        write_profile(
            "panel_rows",
            [
                (str(e), "ok", both.height),
                (str(e), "not_in_reference", not_panel),
                (str(e), "inconsistent", party_off + fin_off),
                (str(e), "other", missing + bad["races_differ"]),
            ],
        )
        raise BuildError(
            f"{e}: the rows are not the incumbency panel's: "
            + ", ".join(f"{k}={n}" for k, n in bad.items())
            + f" (races here {races}, in the panel manifest {races_both_halves})"
        )


def check_table(e: int, table: pl.DataFrame) -> None:
    """The contract's columns; no 11-, 12- or 14-digit number in a text column."""
    if table.schema != pl.Schema(SCHEMA):
        raise BuildError(f"{e}: the columns differ from the contract")
    identifiers = [
        c
        for c, t in table.schema.items()
        if t == pl.Utf8 and table[c].str.contains(r"^\s*(\d{11}|\d{12}|\d{14})\s*$").any()
    ]
    if identifiers:
        raise BuildError(f"{e}: a text column holds an 11-, 12- or 14-digit number")


def panel_races(manifest: dict[str, Any], e: int) -> int:
    """`races_both_halves` of election `e` in the incumbency panel's manifest notes."""
    found = re.search(rf"E{e}: [^;]*races_both_halves=(\d+)", manifest.get("notes", ""))
    if not found:
        raise BuildError(f"the incumbency panel's manifest has no race count for {e}")
    return int(found.group(1))


def _accounts_notes(year: int, counts: dict[str, Any], cov: dict[str, Any], unmatched: int) -> str:
    sources = ",".join(f"{k}:{n}" for k, n in counts["by_source"].items())
    types = ",".join(f"{k}:{n}" for k, n in counts["accounts_types"].items())
    return (
        f"Y{year}: mayoral_receipt_rows={counts['rows']}, round2_rows={counts['round2_rows']}, "
        f"no_receipt_rows={counts['no_receipt_rows']}, rows_by_source={sources}, "
        f"candidacies_by_accounts_type={types}, "
        f"candidacies_with_votes={cov['candidacies']}, with_accounts={cov['with_accounts']}, "
        f"coverage={cov['share']:.4f}, accounts_without_a_candidacy_with_votes={unmatched}"
    )


# --- Build


def build(
    store: Store,
    results_manifest: dict[str, Any],
    candidates_manifest: dict[str, Any],
    parties_manifest: dict[str, Any],
    panel_manifest: dict[str, Any],
    finance_manifest: dict[str, Any],
    *,
    derived_root: str,
    sealed_root: str,
    tmp_dir: Path,
    elections: tuple[int, ...] = ELECTIONS,
    min_coverage: float = MIN_COVERAGE,
    code_commit: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build the per-election, per-half Parquet files and `coverage.parquet`; return the
    manifest. The caller writes it (`terrain.manifest.write_manifest`) when `status` is
    `created`. The sealed folder is never listed or read. Nothing is uploaded unless every
    check has passed."""
    explore, split_shas = read_lists(store)
    explore_ids = sorted(explore)
    years = sorted({y for e in elections for y in (e, e + STEP)})
    next_years = sorted({e + STEP for e in elections})
    vote_entries = {y: _file(results_manifest, f"/candidate_votes_{y}.parquet") for y in years}
    turnout_entries = {e: _file(results_manifest, f"/turnout_{e}.parquet") for e in elections}
    coalition_entries = {y: _file(parties_manifest, f"/coalitions_{y}.parquet") for y in next_years}
    cand_entry = _file(candidates_manifest, "/candidates.parquet")
    panel_entries = {e: _file(panel_manifest, "/" + output_name(e)) for e in elections}
    finance_entries = {y: _file(finance_manifest, f"_{y}.zip") for y in next_years}
    entries = [
        cand_entry,
        *vote_entries.values(),
        *turnout_entries.values(),
        *coalition_entries.values(),
        *panel_entries.values(),
        *finance_entries.values(),
    ]
    hashed = input_hash(entries, split_shas, elections)
    derived_prefix = f"{derived_root}{hashed}/"
    sealed_prefix = f"{sealed_root}{hashed}/"
    if store.exists(derived_prefix + MANIFEST_NAME):
        existing = json.loads(store.read_bytes(derived_prefix + MANIFEST_NAME))
        existing["status"] = "unchanged"
        return existing

    # Money per candidacy at each e+4, and the coverage of each year.
    attrs = _fetch_frame(store, cand_entry, tmp_dir, mpi.CANDIDATE_COLUMNS)
    after: dict[int, pl.DataFrame] = {}
    money: dict[int, pl.DataFrame] = {}
    cov: list[dict[str, Any]] = []
    notes: list[str] = []
    for y in next_years:
        cv = _fetch_frame(store, vote_entries[y], tmp_dir, mpi.VOTES_COLUMNS)
        after[y] = runners(cv, attrs, y)
        path = _fetch(store, finance_entries[y], tmp_dir)
        try:
            raw = read_receipts(path, tmp_dir, y)
        finally:
            path.unlink(missing_ok=True)
        rows, counts = parse_receipts(raw, y)
        del raw
        money[y] = candidacy_money(rows, y)
        c = coverage(y, after[y], money[y])
        cov.append(c)
        keyed = after[y].select(
            _norm("sg_ue").alias("sg_ue_n"), _norm("sq_candidato").alias("sq_n")
        )
        unmatched = money[y].join(keyed, on=["sg_ue_n", "sq_n"], how="anti").height
        notes.append(_accounts_notes(y, counts, c, unmatched))
    check_coverage(cov, min_coverage)

    tables: dict[int, pl.DataFrame] = {}
    for e in sorted(elections):
        year = mpi._year(store, vote_entries, turnout_entries, e, tmp_dir, attrs, check_codes=False)
        groups = mpi._groups(store, coalition_entries[e + STEP], tmp_dir, e + STEP)
        table, counts = election_table(e, year.finalists, after[e + STEP], groups, money[e + STEP])
        panel = _fetch_frame(store, panel_entries[e], tmp_dir, PANEL_COLUMNS).drop("election")
        check_against_panel(e, table, panel, panel_races(panel_manifest, e), explore_ids)
        check_table(e, table)
        tables[e] = table
        half = table.filter(pl.col("cd_ibge").is_in(explore_ids))

        def n(expr: pl.Expr, rows: pl.DataFrame = half) -> int:
            return rows.filter(expr).height

        notes.append(
            f"E{e}: rows={half.height}, rows_both_halves={table.height}, "
            f"party_candidacy_next={n(pl.col('party_total_next').is_not_null())}, "
            f"party_with_accounts={n(pl.col('party_has_accounts_next'))}, "
            f"finalist_candidacy_next={n(pl.col('fin_total_next').is_not_null())}, "
            f"finalist_with_accounts={n(pl.col('fin_has_accounts_next'))}, "
            f"party_two_candidacies={counts['party_two_candidacies']}, "
            f"finalist_two_candidacies={counts['finalist_two_candidacies']}"
        )
    del attrs

    derived_dir, sealed_dir = tmp_dir / "derived", tmp_dir / "sealed"
    derived_dir.mkdir(exist_ok=True)
    sealed_dir.mkdir(exist_ok=True)
    local: list[tuple[Path, Path]] = []
    for e, table in tables.items():
        is_explore = table["cd_ibge"].is_in(explore_ids)
        sealed_file, derived_file = sealed_dir / output_name(e), derived_dir / output_name(e)
        table.filter(~is_explore).write_parquet(sealed_file)
        table.filter(is_explore).write_parquet(derived_file)
        local.append((sealed_file, derived_file))
    coverage_file = derived_dir / "coverage.parquet"
    pl.DataFrame(cov, schema=COVERAGE_SCHEMA).write_parquet(coverage_file)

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
                results_manifest,
                candidates_manifest,
                parties_manifest,
                panel_manifest,
                finance_manifest,
            )
        ],
        notes="; ".join(notes),
        code_commit=code_commit,
        created_at=created_at,
    )
    manifest["sealed_files"] = sealed_files
    return manifest
