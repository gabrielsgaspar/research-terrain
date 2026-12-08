"""Monthly amendment payments of cycle B's panel rows to October 2024, by budget year (idea 0043).

Contract of the output: data/contracts/amendments_monthly_2024.md. Exploration half only:
rows of municipalities outside both exploration lists are never written anywhere, so there
is no sealed folder. One row per cycle, deputy, municipality, month and budget year (`Ano da
Emenda`) with a payment, and one row with a null budget year for a month with no payment.
The rows are those of `amendments_panel` (the same deputies, author link and municipalities,
from `terrain.builds.amendments_panel`), from January of the year before the mayoral
election to `LAST_MONTH`, past the end of `amendments_monthly` (October of t1). This build
does not change `amendments_monthly`; it reads the same inputs.

Names and CPFs are used only in memory, inside the author link. No CPF, voter ID, name,
author code or favorecido code, and no hash of one, is written to a column, a note, a
profile or an exception message.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import polars as pl

from terrain import explore as terrain_explore
from terrain import parties
from terrain.builds import amendments_panel as ap
from terrain.builds import cell_outcomes, place_outcomes
from terrain.builds import polling_place_tenure as tenure
from terrain.builds.amendments_panel import CYCLES, Cycle, _fetch_frame
from terrain.builds.cell_outcomes import _upload
from terrain.builds.place_outcomes import read_lists
from terrain.builds.polling_place_tenure import BuildError, _fetch, _file
from terrain.manifest import MANIFEST_NAME, build_manifest, content_hash
from terrain.profile import write_profile
from terrain.storage import Store

__all__ = ["BuildError", "build"]

DATASET = "amendments_monthly_2024"
CYCLE = "B"  # deputies elected in 2018, mayors elected in 2020
LAST_MONTH = 202410  # October 2024, the month of the mayors' re-run

SCHEMA: dict[str, Any] = {
    "cycle": pl.Utf8,
    "deputy": pl.Utf8,
    "cd_ibge": pl.Utf8,
    "ym": pl.Int64,
    "budget_year": pl.Int64,
    "amend_total": pl.Float64,
    "amend_pix": pl.Float64,
    "n_pay": pl.Int64,
}
KEY = ("cycle", "deputy", "cd_ibge", "ym", "budget_year")
PAYMENTS = ("amend_total", "amend_pix")

# Every module whose code decides what this build writes. Its source is part of the output
# path: this file, `amendments_panel` (the rows, the author link, the CGU payments) and the
# modules it imports (`parties`, `explore`, `place_outcomes`, `cell_outcomes`,
# `polling_place_tenure`).
CODE_MODULES = (
    Path(__file__),
    Path(ap.__file__),
    Path(parties.__file__),
    Path(terrain_explore.__file__),
    Path(place_outcomes.__file__),
    Path(cell_outcomes.__file__),
    Path(tenure.__file__),
)


def output_name(cycle: str) -> str:
    return f"monthly_{cycle}.parquet"


def code_sources(modules: tuple[Path, ...] | None = None) -> list[str]:
    return [
        m.read_text(encoding="utf-8") for m in sorted(CODE_MODULES if modules is None else modules)
    ]


def month_range(cycle: Cycle, last: int = LAST_MONTH) -> tuple[int, int]:
    """The first and last month (YYYYMM): January of m-1 to `last`."""
    first = (cycle.m - 1) * 100 + 1
    if not (1 <= last % 100 <= 12 and last > first):
        raise BuildError(f"the last month {last} is not a month after {first}")
    return first, last


def months(cycle: Cycle, last: int = LAST_MONTH) -> list[int]:
    first, last = month_range(cycle, last)
    return [y * 100 + m for y in range(first // 100, last // 100 + 1) for m in range(1, 13)
            if first <= y * 100 + m <= last]  # fmt: skip


def input_hash(
    files: list[dict[str, Any]],
    split_shas: list[str],
    cycle: str = CYCLE,
    last: int = LAST_MONTH,
    code: list[str] | None = None,
) -> str:
    shas = ",".join(sorted(f["sha256"] for f in files))
    sources = code_sources() if code is None else code
    spec = f"{cycle}={tuple(CYCLES[cycle])}:{month_range(CYCLES[cycle], last)}"
    return content_hash(shas, ",".join(split_shas), spec, *sources)


def budget_years(years: pl.DataFrame) -> tuple[pl.DataFrame, int]:
    """(`amendment`, `budget_year`), one row per amendment code: the earliest `Ano da Emenda`
    of `EmendasParlamentares.csv` (`amendments_panel.read_amendment_years`). Returns the codes
    that have more than one year too (a count)."""
    first = years.group_by("amendment").agg(
        pl.col("year").min().alias("budget_year"), pl.len().alias("n")
    )
    return first.select("amendment", "budget_year"), first.filter(pl.col("n") > 1).height


def deputy_payments(
    paid: pl.DataFrame,
    author_map: pl.DataFrame,
    years: pl.DataFrame,
    span: tuple[int, int],
    towns: list[str],
) -> pl.DataFrame:
    """(`deputy`, `cd_ibge`, `ym`, `budget_year`, `value`, `pix`): the payments of the months
    in `span` to a municipality of `towns` by the authors linked as deputies (`author_map`,
    from `amendments_panel.cycle_link`). An author is `Código do Autor da Emenda` with the
    normalised name, as in the link. `budget_year` (from `budget_years`) is null where the
    payment's amendment code has no year."""
    rows = paid.filter(
        pl.col("ym").is_between(*span) & pl.col("cd_ibge").is_in(towns)
    ).with_columns(
        pl.col("code").fill_null(""),
        pl.col("amendment").fill_null("").str.strip_chars(),
    )
    rows = ap.with_norm(rows, "author", "name_norm")
    return (
        rows.join(author_map, on=["code", "name_norm"], how="inner")
        .join(years, on="amendment", how="left")
        .select("deputy", "cd_ibge", "ym", "budget_year", "value", "pix")
    )


def monthly_table(
    name: str, keys: pl.DataFrame, payments: pl.DataFrame, month_list: list[int]
) -> tuple[pl.DataFrame, dict[str, int]]:
    """Every (`deputy`, `cd_ibge`) of `keys` in every month of `month_list`: one row per
    budget year with a payment row in the month (total, Pix and payment rows, negative ones
    summed with the rest; a row below 0 set to 0), or one row with a null `budget_year` and
    zeros if the month has no payment row. Returns the table and the rows set to 0, per
    column."""
    sums = payments.group_by(["deputy", "cd_ibge", "ym", "budget_year"]).agg(
        pl.col("value").sum().alias("amend_total"),
        pl.col("value").filter(pl.col("pix")).sum().alias("amend_pix"),
        pl.len().cast(pl.Int64).alias("n_pay"),
    )
    grid = (
        keys.select("deputy", "cd_ibge")
        .unique()
        .join(pl.DataFrame({"ym": month_list}, schema={"ym": pl.Int64}), how="cross")
    )
    on = ["deputy", "cd_ibge", "ym"]
    paid = grid.join(sums, on=on, how="inner")
    empty = grid.join(sums, on=on, how="anti").with_columns(
        pl.lit(None, dtype=pl.Int64).alias("budget_year"),
        *[pl.lit(0.0).alias(c) for c in PAYMENTS],
        pl.lit(0, dtype=pl.Int64).alias("n_pay"),
    )
    cols = ["deputy", "cd_ibge", "ym", "budget_year", *PAYMENTS, "n_pay"]
    table = pl.concat([paid.select(cols), empty.select(cols)], how="vertical_relaxed").with_columns(
        pl.lit(name).alias("cycle")
    )
    floored = {c: table.filter(pl.col(c) < 0).height for c in PAYMENTS}
    table = table.with_columns(pl.col(c).clip(lower_bound=0.0) for c in PAYMENTS)
    table = table.select([pl.col(n).cast(t) for n, t in SCHEMA.items()])
    return table.sort(["deputy", "cd_ibge", "ym", "budget_year"], nulls_last=True), floored


def _profile(check: str, counts: dict[tuple[str, str], int]) -> None:
    write_profile(check, counts or {("all", "ok"): 0})


def _by_year(frame: pl.DataFrame, category: pl.Expr) -> dict[tuple[str, str], int]:
    """Rows of `frame` per payment year (from `ym`) and category."""
    counted = frame.group_by((pl.col("ym") // 100).alias("y"), category.alias("c")).len()
    return {(str(y), str(c)): int(n) for y, c, n in counted.iter_rows()}


def check_table(
    name: str,
    table: pl.DataFrame,
    keys: int,
    month_list: list[int],
    panel_rows: int,
    *,
    min_rows: int = ap.MIN_ROWS,
    max_rows: int = ap.MAX_ROWS,
) -> None:
    """Every stop condition, on the exploration rows. Counts only; each check writes its
    profile (`terrain.profile`) before it raises. `keys` are the exploration panel rows,
    `panel_rows` the panel rows of both halves, bound as the panel's rows are."""
    if not min_rows <= panel_rows <= max_rows:
        _profile("monthly_panel_rows", {("all", "out_of_range"): panel_rows})
        raise BuildError(f"{name}: {panel_rows} panel rows, outside {min_rows}-{max_rows}")

    twice = table.select(pl.struct(*KEY).is_duplicated()).to_series()
    if twice.any():
        dup = int(twice.sum())
        _profile("monthly_key", {("all", "ok"): table.height - dup, ("all", "duplicate"): dup})
        raise BuildError(f"{name}: a (cycle, deputy, cd_ibge, ym, budget_year) appears twice")

    cells = table.select("deputy", "cd_ibge", "ym").unique()
    expected = keys * len(month_list)
    outside = cells.filter(~pl.col("ym").is_in(month_list)).height
    if cells.height != expected or outside:
        _profile(
            "monthly_grid",
            {("all", "ok"): cells.height - outside, ("all", "outside_window"): outside},
        )
        raise BuildError(f"{name}: {cells.height} key-months, not {expected}")

    pay = pl.col("n_pay")
    no_year = pl.col("budget_year").is_null()
    bad_empty = (pay == 0) & (~no_year | (pl.col("amend_total") != 0))
    if table.filter(bad_empty | (pay < 0)).height:
        cat = pl.when(bad_empty | (pay < 0)).then(pl.lit("inconsistent")).otherwise(pl.lit("ok"))
        _profile("monthly_empty_months", _by_year(table, cat))
        raise BuildError(f"{name}: a month without payments has a budget year or money")
    shared = table.filter(pay == 0).join(
        table.filter(pay > 0).select("deputy", "cd_ibge", "ym"),
        on=["deputy", "cd_ibge", "ym"],
        how="semi",
    )
    if shared.height:
        _profile("monthly_empty_months", {("all", "duplicate"): shared.height})
        raise BuildError(f"{name}: {shared.height} months have both an empty and a paid row")

    low = pl.any_horizontal([pl.col(c) < 0 for c in PAYMENTS])
    more = pl.col("amend_pix") > pl.col("amend_total") + 1e-6
    if table.filter(low | more).height:
        cat = (
            pl.when(low)
            .then(pl.lit("out_of_range"))
            .when(more)
            .then(pl.lit("inconsistent"))
            .otherwise(pl.lit("ok"))
        )
        _profile("monthly_money", _by_year(table, cat))
        for column in PAYMENTS:
            n = table.filter(pl.col(column) < 0).height
            if n:
                raise BuildError(f"{name}: {n} rows have {column} below 0")
        raise BuildError(f"{name}: a row has more Pix than its total")


def match_recipients(
    payments: pl.DataFrame,
    munis: pl.DataFrame,
    *,
    max_unmatched: float = ap.MAX_UNMATCHED_RECIPIENTS,
) -> tuple[pl.DataFrame, dict[str, dict[int, Any]]]:
    """`amendments_panel.match_recipients` with its recipient rule (at most `max_unmatched`
    of a year's rows that name a municipality match none), here so that the rule writes its
    profile before it stops the build: per year, rows matched (`ok`), unmatched
    (`not_in_reference`), CGU's placeholder (`placeholder`) and with no municipality
    (`empty`)."""
    paid, dropped = ap.match_recipients(payments, munis, max_unmatched=1.0)
    total = {
        int(y): int(n)
        for y, n in payments.group_by((pl.col("ym") // 100).alias("y")).len().iter_rows()
    }
    counts: dict[tuple[str, str], int] = {}
    failed: list[tuple[int, int, int]] = []
    for year, n in sorted(total.items()):
        none = dropped["no_municipality"].get(year, 0)
        holder = dropped["placeholder"].get(year, 0)
        unmatched = dropped["unmatched"].get(year, 0)
        named = n - none
        counts |= {
            (str(year), "ok"): named - unmatched,
            (str(year), "not_in_reference"): unmatched,
            (str(year), "placeholder"): holder,
            (str(year), "empty"): none - holder,
        }
        if unmatched > max_unmatched * named:
            failed.append((year, unmatched, named))
    if failed:
        _profile("recipient_municipality", counts)
        year, unmatched, named = failed[0]
        raise BuildError(f"{year}: {unmatched} of {named} recipient rows match no municipality")
    return paid, dropped


def entries(
    general_manifest: dict[str, Any], results_manifest: dict[str, Any], cycle: str
) -> tuple[dict[tuple[str, int], dict[str, Any]], dict[int, dict], dict[int, dict]]:
    """The candidacy zips (t0-4 and t0) and the mayoral results (m) of the cycle."""
    cy = CYCLES[cycle]
    general = {
        ("consulta_cand", y): _file(general_manifest, f"/consulta_cand_{y}.zip")
        for y in (cy.t0 - 4, cy.t0)
    }
    votes = {cy.m: _file(results_manifest, f"/candidate_votes_{cy.m}.parquet")}
    turnout = {cy.m: _file(results_manifest, f"/turnout_{cy.m}.parquet")}
    return general, votes, turnout


def _years_note(frame: pl.DataFrame) -> str:
    counted = (
        frame.group_by("budget_year")
        .agg(pl.col("n_pay").sum())
        .sort("budget_year", nulls_last=True)
    )
    return ",".join(
        f"{'none' if y is None else y}:{n}" for y, n in counted.iter_rows()
    ) or "none"  # fmt: skip


def build(
    store: Store,
    general_manifest: dict[str, Any],
    cgu_manifest: dict[str, Any],
    results_manifest: dict[str, Any],
    candidates_manifest: dict[str, Any],
    municipalities_manifest: dict[str, Any],
    chamber_manifest: dict[str, Any],
    *,
    derived_root: str,
    tmp_dir: Path,
    cycle: str = CYCLE,
    last_month: int = LAST_MONTH,
    min_rows: int = ap.MIN_ROWS,
    max_rows: int = ap.MAX_ROWS,
    code_commit: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build the cycle's exploration-half Parquet file; return the manifest.

    The file goes to `<derived_root><hash>/`. The caller writes the manifest
    (`terrain.manifest.write_manifest`) when `status` is `created`. Rows of municipalities
    outside the exploration lists are never written. Nothing is uploaded unless every check
    has passed.
    """
    cy = CYCLES[cycle]
    span = month_range(cy, last_month)
    month_list = months(cy, last_month)
    explore, split_shas = read_lists(store)
    general, vote_entries, turnout_entries = entries(general_manifest, results_manifest, cycle)
    cgu_entry = _file(cgu_manifest, "/EmendasParlamentares.zip")
    muni_entry = _file(municipalities_manifest, "/municipalities.parquet")
    cand_entry = _file(candidates_manifest, "/candidates.parquet")
    chamber_entry = _file(chamber_manifest, "/deputados.csv")
    files = [
        cgu_entry,
        muni_entry,
        cand_entry,
        chamber_entry,
        *general.values(),
        *vote_entries.values(),
        *turnout_entries.values(),
    ]
    hashed = input_hash(files, split_shas, cycle, last_month)
    derived_prefix = f"{derived_root}{hashed}/"
    if store.exists(derived_prefix + MANIFEST_NAME):
        existing = json.loads(store.read_bytes(derived_prefix + MANIFEST_NAME))
        existing["status"] = "unchanged"
        return existing

    munis = _fetch_frame(store, muni_entry, tmp_dir, ap.MUNICIPALITY_COLUMNS)
    tse_codes = munis.filter(pl.col("cd_tse").is_not_null())["cd_tse"]
    if tse_codes.is_duplicated().any():
        dup = int(tse_codes.is_duplicated().sum())
        _profile(
            "municipality_tse_code",
            {("all", "ok"): tse_codes.len() - dup, ("all", "duplicate"): dup},
        )
        raise BuildError("municipalities: a cd_tse appears twice")
    attrs = _fetch_frame(store, cand_entry, tmp_dir, ap.CANDIDATE_COLUMNS)
    chamber_path = _fetch(store, chamber_entry, tmp_dir)
    try:
        chamber = ap.read_chamber(chamber_path)
    finally:
        chamber_path.unlink(missing_ok=True)
    cgu_path = _fetch(store, cgu_entry, tmp_dir)
    try:
        raw = ap.read_cgu(cgu_path)
        years, year_stats = ap.read_amendment_years(cgu_path)
    finally:
        cgu_path.unlink(missing_ok=True)
    individual, stats = ap.parse_payments(raw)
    del raw
    ap.check_payment_stats(stats)
    if stats["last"] < span[1]:
        missing = len([m for m in month_list if m > stats["last"]])
        _profile(
            "payment_months",
            {("all", "ok"): len(month_list) - missing, ("all", "outside_window"): missing},
        )
        raise BuildError(f"the latest payment month is {stats['last']}, before {span[1]}")
    years_by_author = ap.author_years(individual, years)
    first_years, multi = budget_years(years)
    # The author link reads the cycle's panel windows; the table reads every month of span.
    ranges = [cy.pre, cy.post, span]
    in_any = pl.any_horizontal([pl.col("ym").is_between(*r) for r in ranges])
    paid, dropped = match_recipients(individual.filter(in_any), munis)
    del individual

    explore_ids = sorted(explore)
    link = ap.cycle_link(cycle, store, general, paid, years_by_author, chamber, tmp_dir)
    mayors = ap._mayors(store, vote_entries, turnout_entries, cy.m, tmp_dir, attrs)
    deputies = link.deputies.select("sq", "uf", "party", "elected")
    all_keys = ap.panel_keys(deputies, mayors, munis).select("deputy", "cd_ibge")
    keys = all_keys.filter(pl.col("cd_ibge").is_in(explore_ids))
    payments = deputy_payments(paid, link.author_map, first_years, span, explore_ids)
    table, floored = monthly_table(cycle, keys, payments, month_list)
    del paid

    n_keys = keys.unique().height
    share = link.counts["money_share"]
    paid_rows = table.filter(pl.col("n_pay") > 0)
    notes = [
        f"{cycle}: rows={table.height}, panel_rows={n_keys}, "
        f"months={len(month_list)} ({ap._month(span[0])}..{ap._month(span[1])}), "
        f"deputy_authors={link.counts['deputies']}, "
        f"money_share={'none' if share is None else f'{share:.4f}'}",
        f"{cycle}_rows_with_payments={paid_rows.height}, "
        f"rows_without_payments={table.height - paid_rows.height}",
        f"{cycle}_payment_rows_by_budget_year={_years_note(paid_rows)}",
        f"{cycle}_floored_to_zero=" + ",".join(f"{c}:{n}" for c, n in floored.items()),
        f"amendment_codes_with_several_years={multi}, "
        f"amendment_rows_without_code={year_stats['skipped']}",
        f"dropped_recipient_rows_no_municipality={ap._years(dropped['no_municipality'])}",
        f"dropped_recipient_rows_unmatched={ap._years(dropped['unmatched'])}",
        *ap.placeholder_notes(dropped),
        f"first_payment_month={ap._month(stats['first'])}, last={ap._month(stats['last'])}",
    ]

    check_table(
        cycle,
        table,
        n_keys,
        month_list,
        all_keys.height,
        min_rows=min_rows,
        max_rows=max_rows,
    )

    local = tmp_dir / "derived"
    local.mkdir(exist_ok=True)
    out = local / output_name(cycle)
    table.write_parquet(out)

    # Every check has passed. The manifest is the caller's last step.
    out_files = [_upload(store, derived_prefix + out.name, out)]
    return build_manifest(
        dataset=DATASET,
        stage="build",
        status="created",
        gcs_prefix=derived_prefix,
        files=out_files,
        inputs=[
            m["gcs_prefix"] + MANIFEST_NAME
            for m in (
                general_manifest,
                cgu_manifest,
                results_manifest,
                candidates_manifest,
                municipalities_manifest,
                chamber_manifest,
            )
        ],
        notes="; ".join(notes),
        code_commit=code_commit,
        created_at=created_at,
    )
