"""The MiDES shows panel: show payments per town and month, with coverage (idea 0034).

Contract of the output: data/contracts/mides_shows_panel.md. Decisions 0001 and 0011.

Reads the two MiDES acquires (`mides_shows`, `mides_commitment_counts`) and the two
exploration lists. It applies idea 0034's payment rule, counts payments per
exploration-half town and month, marks which town-months report any commitment at all, and
marks each election window (E-1, E, E+1) covered only if all 36 of its months are reported.

Exploration-half rows only: a row of any other town is never written anywhere, and the
build creates no sealed folder. Nothing here reads a text label (`descricao`) or compares
periods: it counts.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import polars as pl

from terrain import datarule
from terrain.builds import cell_outcomes, place_outcomes, polling_place_tenure
from terrain.builds.cell_outcomes import _upload
from terrain.builds.place_outcomes import read_lists
from terrain.builds.polling_place_tenure import BuildError, _fetch, _file
from terrain.manifest import MANIFEST_NAME, build_manifest, content_hash
from terrain.profile import write_profile
from terrain.storage import Store

__all__ = ["BuildError", "build"]

DATASET = "mides_shows_panel"
YEARS = tuple(range(2003, 2026))
ELECTIONS = tuple(range(2004, 2025, 2))  # 11 election years
EXCLUDED_E = 2020  # a covered window of E = 2020 is never in the design
ELEMENTS = ("36", "39")  # expense elements that pay for services
SUBFUNCTION = "392"  # cultural diffusion
MAX_SHARE = 0.01  # a check on a state's rows stops the build above this share
WINDOW_MONTHS = 36
CODE_LENGTH = 7  # digits of an IBGE municipality code

# Every module whose code decides what this build writes: this file, the helpers it takes
# from other builds (the reader of the lists, the checked download, the upload) and the
# bounded data rule check (decision 0016).
CODE_MODULES = (
    Path(__file__),
    Path(place_outcomes.__file__),
    Path(polling_place_tenure.__file__),
    Path(cell_outcomes.__file__),
    Path(datarule.__file__),
)

SHOWS_FILE = "/mides_shows.parquet"
COUNTS_FILE = "/mides_commitment_counts.parquet"
SHOWS_TYPES: dict[str, Any] = {
    "sigla_uf": pl.Utf8,
    "id_municipio": pl.Utf8,
    "ano": pl.Int64,
    "mes": pl.Int64,
    "id_empenho_bd": pl.Utf8,
    "value": pl.Float64,
    "valor_anulacao": pl.Float64,
    "element": pl.Utf8,
    "item": pl.Utf8,
    "element_from": pl.Utf8,
    "subfunction": pl.Utf8,
    "verdict": pl.Utf8,
    "show_date": pl.Date,
}
LOOSE = ("ano", "mes")  # a cell that does not read becomes null, then a `bad_key` row
NO_TOWN_RULE = "counts_no_town"
NO_TOWN_WHAT = "commitment-count rows with no id_municipio (MiDES gives the commitment no town)"
SHARED_RULE = "shared_id_annulments"
SHARED_WHAT = (
    "commitments whose id MiDES gives to several commitments with annulments "
    "(each annulment row is repeated on every commitment of the id)"
)
COUNTS_TYPES: dict[str, Any] = {
    "ano": pl.Int64,
    "mes": pl.Int64,
    "sigla_uf": pl.Utf8,
    "id_municipio": pl.Utf8,
    "n_empenhos": pl.Int64,
}
PAYMENTS_SCHEMA: dict[str, Any] = {
    "sigla_uf": pl.Utf8,
    "cd_ibge": pl.Utf8,
    "ano": pl.Int64,
    "mes": pl.Int64,
    "ym": pl.Int64,
    "id_empenho_bd": pl.Utf8,
    "value": pl.Float64,
    "vl_net": pl.Float64,
    "fully_reversed": pl.Boolean,
    "element": pl.Utf8,
    "item": pl.Utf8,
    "element_from": pl.Utf8,
    "subfunction": pl.Utf8,
    "element_rule": pl.Utf8,
    "verdict": pl.Utf8,
    "show_date": pl.Date,
    "payment": pl.Boolean,
}
TOWN_MONTH_SCHEMA: dict[str, Any] = {
    "sigla_uf": pl.Utf8,
    "cd_ibge": pl.Utf8,
    "year": pl.Int64,
    "month": pl.Int64,
    "ym": pl.Int64,
    "n_empenhos": pl.Int64,
    "reported": pl.Boolean,
    "payments": pl.Int64,
    "payments_one_show": pl.Int64,
    "reais": pl.Float64,
}
WINDOWS_SCHEMA: dict[str, Any] = {
    "sigla_uf": pl.Utf8,
    "cd_ibge": pl.Utf8,
    "election": pl.Int64,
    "arm": pl.Utf8,
    "months_reported": pl.Int64,
    "covered": pl.Boolean,
    "in_design": pl.Boolean,
}
COVERAGE_SCHEMA: dict[str, Any] = {
    "sigla_uf": pl.Utf8,
    "year": pl.Int64,
    "towns": pl.Int64,
    "town_months_reported": pl.Int64,
    "rows": pl.Int64,
    "payments": pl.Int64,
}
PAYMENTS = "payments.parquet"
TOWN_MONTH = "town_month.parquet"
WINDOWS = "windows.parquet"
COVERAGE = "coverage.parquet"
OUTPUT_FILES = (PAYMENTS, TOWN_MONTH, WINDOWS, COVERAGE)


def code_sources(modules: tuple[Path, ...] | None = None) -> list[str]:
    return [
        m.read_text(encoding="utf-8") for m in sorted(CODE_MODULES if modules is None else modules)
    ]


def input_hash(
    files: list[dict[str, Any]], split_shas: list[str], code: list[str] | None = None
) -> str:
    shas = ",".join(sorted(f["sha256"] for f in files))
    sources = code_sources() if code is None else code
    spec = (
        f"years={YEARS};elections={ELECTIONS};excluded={EXCLUDED_E};elements={ELEMENTS};"
        f"subfunction={SUBFUNCTION};max_share={MAX_SHARE};window={WINDOW_MONTHS}"
    )
    return content_hash(shas, ",".join(split_shas), spec, *sources)


# --- Reading


def _typed(path: Path, types: dict[str, Any], loose: tuple[str, ...]) -> pl.DataFrame:
    schema = pl.read_parquet_schema(path)
    missing = [c for c in types if c not in schema]
    if missing:
        raise BuildError(f"{path.name} lacks {len(missing)} columns the build needs: {missing}")
    frame = pl.read_parquet(path, columns=list(types))
    try:
        return frame.select([pl.col(c).cast(t, strict=c not in loose) for c, t in types.items()])
    except pl.exceptions.PolarsError as err:
        raise BuildError(f"{path.name}: a cell cannot be read as its type") from err


def read_shows(path: Path) -> pl.DataFrame:
    """The columns of `mides_shows` the build uses, typed. `ano` and `mes` may become null."""
    frame = _typed(path, SHOWS_TYPES, LOOSE)
    nulls = frame["value"].null_count()
    if nulls:
        raise BuildError(f"{path.name}: {nulls} rows have no value")
    return frame


def read_counts(path: Path) -> pl.DataFrame:
    """The commitment counts, typed. A cell that does not cast, or is null, stops the build.

    The one exception: a null `id_municipio` (a commitment MiDES gives no town) is kept here
    and dropped by `drop_no_town`, under its bounded data rule. An `id_municipio` that does
    not cast still stops the build.
    """
    loose = tuple(c for c in COUNTS_TYPES if c != "id_municipio")
    frame = _typed(path, COUNTS_TYPES, loose)
    for col in loose:
        nulls = frame[col].null_count()
        if nulls:
            raise BuildError(f"{path.name}: {nulls} cells of {col} cannot be read")
    return frame


def drop_no_town(counts: pl.DataFrame) -> tuple[pl.DataFrame, str]:
    """Drop count rows with a null `id_municipio`; return the rest and the data-rule line.

    Such rows belong to no town. Decision 0016: the rule is measured in `n_empenhos` per year
    of 2003-2025 over all states, and the build stops if any year is above 1%. Rows of
    other years join nothing in the panel, so the rule changes nothing there.
    """
    no_town = pl.col("id_municipio").is_null()
    by_year = (
        counts.filter(pl.col("ano").is_between(YEARS[0], YEARS[-1]))
        .group_by("ano")
        .agg(
            pl.col("n_empenhos").filter(no_town).sum().alias("covered"),
            pl.col("n_empenhos").sum().alias("total"),
        )
    )
    sums = {int(r["ano"]): (r["covered"], r["total"]) for r in by_year.iter_rows(named=True)}
    periods = {str(y): sums.get(y, (0, 0)) for y in YEARS}
    try:
        line = datarule.check_rule(NO_TOWN_RULE, NO_TOWN_WHAT, "n_empenhos", periods)
    except datarule.DataRuleError as err:
        raise BuildError(str(err)) from err
    return counts.filter(~no_town), line


def _period(ano: pl.Expr) -> pl.Expr:
    return (
        pl.when(ano.is_between(YEARS[0], YEARS[-1]))
        .then(ano.cast(pl.Utf8))
        .otherwise(pl.lit("all"))
    )


def _profile(check: str, frame: pl.DataFrame, flag: str, category: str) -> None:
    """Rows per year and category ("ok" or `category`, by the boolean column `flag`)."""
    grouped = frame.group_by(
        _period(pl.col("ano")).alias("period"), pl.col(flag).alias("flag")
    ).len()
    counts = {
        (r["period"], category if r["flag"] else "ok"): int(r["len"])
        for r in grouped.iter_rows(named=True)
    }
    if counts:
        write_profile(check, counts)


def _state_rows(frame: pl.DataFrame) -> dict[str, int]:
    return {
        r["sigla_uf"]: int(r["len"]) for r in frame.group_by("sigla_uf").len().iter_rows(named=True)
    }


# --- Checks on the rows read


def keys(shows: pl.DataFrame) -> tuple[pl.DataFrame, dict[str, int]]:
    """Drop rows with a bad key; return the rest and the dropped count per state.

    A bad key: null `ano` or `mes`, `mes` outside 1-12, `ano` outside 2003-2025, a `cd_ibge`
    (`id_municipio`) that is not 7 digits, or no state. Above 1% of a state's rows, the
    build stops (profile `mides_shows_panel_key`).
    """
    bad_expr = (
        pl.col("ano").is_null()
        | pl.col("mes").is_null()
        | ~pl.col("mes").is_between(1, 12)
        | ~pl.col("ano").is_between(YEARS[0], YEARS[-1])
        | pl.col("cd_ibge").is_null()
        | ~pl.col("cd_ibge").str.contains(rf"^\d{{{CODE_LENGTH}}}$")
        | pl.col("sigla_uf").is_null()
    ).fill_null(True)
    frame = shows.with_columns(pl.col("id_municipio").alias("cd_ibge")).with_columns(
        bad_expr.alias("_bad")
    )
    rows = _state_rows(frame.filter(pl.col("sigla_uf").is_not_null()))
    bad = _state_rows(frame.filter(pl.col("_bad") & pl.col("sigla_uf").is_not_null()))
    unassigned = frame.filter(pl.col("sigla_uf").is_null()).height
    over = {uf: n for uf, n in bad.items() if n / rows[uf] > MAX_SHARE}
    if over or unassigned / max(frame.height, 1) > MAX_SHARE:
        _profile("mides_shows_panel_key", frame, "_bad", "out_of_range")
        found = ", ".join(f"{uf}: {n} of {rows[uf]}" for uf, n in sorted(over.items()))
        raise BuildError(
            f"rows with a bad key above {MAX_SHARE:.0%} of a state's rows ({found}); "
            f"rows without a state: {unassigned}"
        )
    good = frame.filter(~pl.col("_bad")).drop("_bad")
    return good, bad


def combine_annulments(shows: pl.DataFrame) -> tuple[pl.DataFrame, dict[str, int]]:
    """One row per commitment's annulment rows; return the rest and the rows merged per state.

    MiDES gives some commitments one row per annulment: the rows of one (`sigla_uf`,
    `id_empenho_bd`) agree on every column the build reads except `valor_anulacao`, which
    holds that annulment (> 0). Such rows become one row whose `valor_anulacao` is their
    sum. Rows with no annulment (null or 0) and rows without an id are left as they are.
    """
    annulled = pl.col("id_empenho_bd").is_not_null() & (pl.col("valor_anulacao") > 0).fill_null(
        False
    )
    key = [c for c in shows.columns if c != "valor_anulacao"]
    merged = (
        shows.filter(annulled)
        .group_by(key, maintain_order=True)
        .agg(pl.col("valor_anulacao").sum())
        .select(shows.columns)
    )
    out = pl.concat([merged, shows.filter(~annulled)])
    before, after = _state_rows(shows), _state_rows(out)
    return out, {uf: n - after.get(uf, 0) for uf, n in before.items() if n != after.get(uf, 0)}


def drop_shared_annulments(shows: pl.DataFrame) -> tuple[pl.DataFrame, dict[str, int], str]:
    """Drop ids held by several commitments when any has an annulment; return the rule line.

    Where MiDES gives one id to several commitments, each annulment row of the id is
    repeated on every commitment, so no annulment can be attributed to one of them. All rows
    of such an id are dropped under the bounded data rule `shared_id_annulments` (decision
    0016): measured in rows (commitments, after `combine_annulments`) per year of 2003-2025
    over all states; the build stops if any year is above 1%. Ids held by several
    commitments without any annulment are kept (check 3 judges them).
    """
    has_id = pl.col("id_empenho_bd").is_not_null()
    ids = pl.struct("sigla_uf", "id_empenho_bd")
    shared = (
        has_id
        & (pl.len().over(ids) > 1)
        & (pl.col("valor_anulacao") > 0).fill_null(False).any().over(ids)
    )
    frame = shows.with_columns(shared.alias("_shared"))
    by_year = frame.group_by("ano").agg(pl.col("_shared").sum().alias("covered"), pl.len())
    sums = {int(r["ano"]): (r["covered"], r["len"]) for r in by_year.iter_rows(named=True)}
    periods = {str(y): sums.get(y, (0, 0)) for y in YEARS}
    try:
        line = datarule.check_rule(SHARED_RULE, SHARED_WHAT, "rows", periods)
    except datarule.DataRuleError as err:
        raise BuildError(str(err)) from err
    kept = frame.filter(~pl.col("_shared")).drop("_shared")
    dropped = _state_rows(frame.filter(pl.col("_shared")))
    return kept, dropped, line


def dedupe(shows: pl.DataFrame) -> tuple[pl.DataFrame, dict[str, int]]:
    """Check (`sigla_uf`, `id_empenho_bd`) twice among non-null ids; drop exact duplicates.

    Run after `combine_annulments` and `drop_shared_annulments`.

    Rows beyond the first of a pair above 1% of a state's rows stop the build (profile
    `mides_shows_panel_dup`). Below that, exact duplicate rows are dropped; the dropped
    count per state is returned.
    """
    has_id = pl.col("id_empenho_bd").is_not_null()
    frame = shows.with_columns(
        (pl.struct("sigla_uf", "id_empenho_bd").is_duplicated() & has_id).alias("_dup")
    )
    stats = frame.group_by("sigla_uf").agg(
        pl.len().alias("rows"),
        (has_id.sum() - pl.col("id_empenho_bd").drop_nulls().n_unique()).alias("surplus"),
    )
    over = {
        r["sigla_uf"]: (int(r["surplus"]), int(r["rows"]))
        for r in stats.iter_rows(named=True)
        if r["surplus"] / r["rows"] > MAX_SHARE
    }
    if over:
        _profile("mides_shows_panel_dup", frame, "_dup", "duplicate")
        found = ", ".join(f"{uf}: {s} of {n}" for uf, (s, n) in sorted(over.items()))
        raise BuildError(
            f"repeated commitment ids above {MAX_SHARE:.0%} of a state's rows ({found})"
        )
    frame = frame.drop("_dup")
    kept = pl.concat(
        [frame.filter(has_id).unique(maintain_order=True), frame.filter(~has_id)]
    ).select(frame.columns)
    dropped = {
        uf: n - _state_rows(kept).get(uf, 0)
        for uf, n in _state_rows(frame).items()
        if n != _state_rows(kept).get(uf, 0)
    }
    return kept, dropped


def check_counts(counts: pl.DataFrame) -> None:
    """A town-month twice in the commitment counts stops the build (profile `..._counts`)."""
    key = pl.struct("sigla_uf", "id_municipio", "ano", "mes")
    framed = counts.with_columns(key.is_duplicated().alias("_dup"))
    if framed["_dup"].any():
        _profile("mides_shows_panel_counts", framed, "_dup", "duplicate")
        raise BuildError(f"{int(framed['_dup'].sum())} commitment-count rows repeat a town-month")


# --- The payment rule and the panel


def element_rules(shows: pl.DataFrame) -> dict[str, str]:
    """`text` for a state with more than half its rows `none` in `element_from`, else `code`."""
    stats = shows.group_by("sigla_uf").agg(
        pl.len().alias("rows"),
        (pl.col("element_from").fill_null("none") == "none").sum().alias("none"),
    )
    return {
        r["sigla_uf"]: "text" if 2 * r["none"] > r["rows"] else "code"
        for r in stats.iter_rows(named=True)
    }


def payments(shows: pl.DataFrame, rules: dict[str, str]) -> pl.DataFrame:
    """One row per show row, with `vl_net`, `element_rule` and `payment` (the payment rule)."""
    table = pl.DataFrame(
        {"sigla_uf": list(rules), "element_rule": list(rules.values())},
        schema={"sigla_uf": pl.Utf8, "element_rule": pl.Utf8},
    )
    out = (
        shows.join(table, on="sigla_uf", how="left")
        .with_columns(
            pl.col("element_rule").fill_null("code"),
            (pl.col("value") - pl.col("valor_anulacao").fill_null(0.0)).alias("vl_net"),
            (pl.col("ano") * 100 + pl.col("mes")).alias("ym"),
        )
        .with_columns((pl.col("vl_net") <= 0).alias("fully_reversed"))
        .with_columns(
            (
                ~pl.col("fully_reversed")
                & (
                    (pl.col("element_rule") == "text")
                    | pl.col("element").is_in(list(ELEMENTS)).fill_null(False)
                    | (pl.col("subfunction") == SUBFUNCTION).fill_null(False)
                )
            ).alias("payment")
        )
    )
    return out.select([pl.col(c).cast(t) for c, t in PAYMENTS_SCHEMA.items()]).sort(
        "cd_ibge", "ym", "id_empenho_bd"
    )


def measured_states(shows: pl.DataFrame) -> list[str]:
    """The states with at least one row in `mides_shows`."""
    return sorted(shows["sigla_uf"].drop_nulls().unique().to_list())


def towns(counts: pl.DataFrame, explore: frozenset[str], measured: list[str]) -> pl.DataFrame:
    """(`sigla_uf`, `cd_ibge`): exploration towns of measured states with a row in the counts."""
    return (
        counts.filter(
            pl.col("sigla_uf").is_in(measured) & pl.col("id_municipio").is_in(sorted(explore))
        )
        .select("sigla_uf", pl.col("id_municipio").alias("cd_ibge"))
        .unique()
        .sort("sigla_uf", "cd_ibge")
    )


def all_months() -> list[int]:
    return [y * 100 + m for y in YEARS for m in range(1, 13)]


def town_month(town_list: pl.DataFrame, counts: pl.DataFrame, pay: pl.DataFrame) -> pl.DataFrame:
    """One row per town and month of 2003-2025, with the counts and payments."""
    grid = town_list.join(pl.DataFrame({"ym": all_months()}, schema={"ym": pl.Int64}), how="cross")
    reported = counts.select(
        "sigla_uf",
        pl.col("id_municipio").alias("cd_ibge"),
        (pl.col("ano") * 100 + pl.col("mes")).alias("ym"),
        "n_empenhos",
    )
    paid = (
        pay.filter(pl.col("payment"))
        .group_by("cd_ibge", "ym")
        .agg(
            pl.len().alias("payments"),
            (pl.col("verdict") == "one_show").sum().alias("payments_one_show"),
            pl.col("vl_net").sum().alias("reais"),
        )
    )
    out = (
        grid.join(reported, on=["sigla_uf", "cd_ibge", "ym"], how="left")
        .join(paid, on=["cd_ibge", "ym"], how="left")
        .with_columns(
            pl.col("n_empenhos").fill_null(0),
            pl.col("payments").fill_null(0),
            pl.col("payments_one_show").fill_null(0),
            pl.col("reais").fill_null(0.0),
            (pl.col("ym") // 100).alias("year"),
            (pl.col("ym") % 100).alias("month"),
        )
        .with_columns((pl.col("n_empenhos") > 0).alias("reported"))
    )
    return out.select([pl.col(c).cast(t) for c, t in TOWN_MONTH_SCHEMA.items()]).sort(
        "cd_ibge", "ym"
    )


def windows(tm: pl.DataFrame) -> pl.DataFrame:
    """One row per town and election year E: reported months of E-1 to E+1, `covered`."""
    parts = []
    for e in ELECTIONS:
        first, last = (e - 1) * 100 + 1, (e + 1) * 100 + 12
        part = (
            tm.filter(pl.col("ym").is_between(first, last))
            .group_by("sigla_uf", "cd_ibge")
            .agg(pl.col("reported").sum().alias("months_reported"))
            .with_columns(
                pl.lit(e).alias("election"),
                pl.lit("municipal" if e % 4 == 0 else "general").alias("arm"),
            )
        )
        parts.append(part)
    out = pl.concat(parts).with_columns(
        (pl.col("months_reported") == WINDOW_MONTHS).alias("covered")
    )
    out = out.with_columns(
        (pl.col("covered") & (pl.col("election") != EXCLUDED_E)).alias("in_design")
    )
    return out.select([pl.col(c).cast(t) for c, t in WINDOWS_SCHEMA.items()]).sort(
        "cd_ibge", "election"
    )


def coverage(
    town_list: pl.DataFrame, tm: pl.DataFrame, pay: pl.DataFrame, measured: list[str]
) -> pl.DataFrame:
    """Per measured state and year: towns, reported town-months, show rows and payments."""
    grid = pl.DataFrame({"sigla_uf": measured}, schema={"sigla_uf": pl.Utf8}).join(
        pl.DataFrame({"year": list(YEARS)}, schema={"year": pl.Int64}), how="cross"
    )
    n_towns = town_list.group_by("sigla_uf").agg(pl.len().alias("towns"))
    reported = tm.group_by("sigla_uf", "year").agg(pl.col("reported").sum().alias("n_reported"))
    rows = pay.group_by("sigla_uf", pl.col("ano").alias("year")).agg(
        pl.len().alias("rows"), pl.col("payment").sum().alias("n_payments")
    )
    out = (
        grid.join(n_towns, on="sigla_uf", how="left")
        .join(reported, on=["sigla_uf", "year"], how="left")
        .join(rows, on=["sigla_uf", "year"], how="left")
        .with_columns(
            pl.col("towns").fill_null(0),
            pl.col("n_reported").fill_null(0).alias("town_months_reported"),
            pl.col("rows").fill_null(0),
            pl.col("n_payments").fill_null(0).alias("payments"),
        )
    )
    return out.select([pl.col(c).cast(t) for c, t in COVERAGE_SCHEMA.items()]).sort(
        "sigla_uf", "year"
    )


def check_outputs(
    pay: pl.DataFrame, tm: pl.DataFrame, win: pl.DataFrame, cov: pl.DataFrame
) -> None:
    """Columns as the contract says; a town-month or a town-window never twice."""
    expected = (PAYMENTS_SCHEMA, TOWN_MONTH_SCHEMA, WINDOWS_SCHEMA, COVERAGE_SCHEMA)
    for frame, schema in zip((pay, tm, win, cov), expected, strict=True):
        if frame.columns != list(schema):
            raise BuildError("an output's columns differ from the contract")
    if tm.select(pl.struct("cd_ibge", "ym").is_duplicated().any()).item():
        raise BuildError("town_month: a town and month appear twice")
    if win.select(pl.struct("cd_ibge", "election").is_duplicated().any()).item():
        raise BuildError("windows: a town and election appear twice")


# --- Build


def _notes(
    *,
    read: int,
    states: list[str],
    rows: dict[str, int],
    bad: dict[str, int],
    merged: dict[str, int],
    shared: dict[str, int],
    dup: dict[str, int],
    half: pl.DataFrame,
    pay: pl.DataFrame,
    rules: dict[str, str],
    town_list: pl.DataFrame,
    unmeasured: list[str],
    win: pl.DataFrame,
    outside_grid: int,
) -> str:
    outside = _state_rows(half)
    n_towns = _state_rows(town_list)
    paid = _state_rows(pay.filter(pl.col("payment")))
    reversed_ = _state_rows(pay.filter(pl.col("fully_reversed")))
    notes = [f"rows read={read}"]
    for uf in states:
        by_from = {
            r["element_from"]: int(r["len"])
            for r in half.filter(pl.col("sigla_uf") == uf)
            .group_by(pl.col("element_from").fill_null("none"))
            .len()
            .iter_rows(named=True)
        }
        removed = bad.get(uf, 0) + merged.get(uf, 0) + shared.get(uf, 0) + dup.get(uf, 0)
        left_over = rows.get(uf, 0) - removed - outside.get(uf, 0)
        kinds = "/".join(f"{k}:{by_from.get(k, 0)}" for k in ("code", "name", "none"))
        notes.append(
            f"{uf}: rows={rows.get(uf, 0)}, bad_key={bad.get(uf, 0)}, "
            f"annulment_rows_merged={merged.get(uf, 0)}, "
            f"shared_id_annulments_dropped={shared.get(uf, 0)}, "
            f"exact_duplicates_dropped={dup.get(uf, 0)}, "
            f"outside_half={left_over}, "
            f"element_rule={rules.get(uf, 'code')}, element_from={kinds}, "
            f"fully_reversed={reversed_.get(uf, 0)}, payments={paid.get(uf, 0)}, "
            f"towns={n_towns.get(uf, 0)}"
        )
    notes.append("unmeasured: " + (", ".join(unmeasured) if unmeasured else "none"))
    notes.append(f"count rows outside 2003-2025 or months 1-12={outside_grid}")
    design = (
        win.filter(pl.col("in_design"))
        .group_by("sigla_uf", "arm", "election")
        .len()
        .sort("sigla_uf", "arm", "election")
    )
    parts = [
        f"{r['sigla_uf']} {r['arm']} {r['election']}={r['len']}"
        for r in design.iter_rows(named=True)
    ]
    notes.append("in_design town-windows: " + ("; ".join(parts) if parts else "none"))
    return "; ".join(notes)


def build(
    store: Store,
    shows_manifest: dict[str, Any],
    counts_manifest: dict[str, Any],
    *,
    derived_root: str,
    tmp_dir: Path,
    code_commit: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build the four Parquet files into `<derived_root><hash>/`; return the manifest.

    The caller writes the manifest when `status` is `created`. Everything is built and
    checked locally; nothing is uploaded unless every check has passed, and no sealed
    folder is created or read.
    """
    explore, split_shas = read_lists(store)
    shows_entry = _file(shows_manifest, SHOWS_FILE)
    counts_entry = _file(counts_manifest, COUNTS_FILE)
    hashed = input_hash([shows_entry, counts_entry], split_shas)
    derived_prefix = f"{derived_root}{hashed}/"
    if store.exists(derived_prefix + MANIFEST_NAME):
        existing = json.loads(store.read_bytes(derived_prefix + MANIFEST_NAME))
        existing["status"] = "unchanged"
        return existing

    shows_path = _fetch(store, shows_entry, tmp_dir)
    counts_path = _fetch(store, counts_entry, tmp_dir)
    try:
        raw = read_shows(shows_path)
        counts = read_counts(counts_path)
    finally:
        shows_path.unlink(missing_ok=True)
        counts_path.unlink(missing_ok=True)
    if raw.height == 0:
        raise BuildError("mides_shows holds no rows")
    counts, no_town_rule = drop_no_town(counts)

    measured = measured_states(raw)
    unmeasured = sorted(set(counts["sigla_uf"].unique().to_list()) - set(measured))
    rows = _state_rows(raw.filter(pl.col("sigla_uf").is_not_null()))
    keyed, bad = keys(raw)
    combined, merged = combine_annulments(keyed)
    attributed, shared, shared_rule = drop_shared_annulments(combined)
    deduped, dup = dedupe(attributed)
    check_counts(counts)
    in_grid = counts.filter(
        pl.col("ano").is_between(YEARS[0], YEARS[-1]) & pl.col("mes").is_between(1, 12)
    )

    # The rule reads all of a state's rows (after bad_key, the annulment merge, the shared-id
    # rule and dedupe), as the issue words it.
    rules = element_rules(deduped)
    half = deduped.filter(pl.col("cd_ibge").is_in(sorted(explore)))
    pay = payments(half, rules)
    town_list = towns(counts, explore, measured)
    tm = town_month(town_list, in_grid, pay)
    win = windows(tm)
    cov = coverage(town_list, tm, pay, measured)
    check_outputs(pay, tm, win, cov)

    notes = _notes(
        read=raw.height,
        states=measured,
        rows=rows,
        bad=bad,
        merged=merged,
        shared=shared,
        dup=dup,
        half=half,
        pay=pay,
        rules=rules,
        town_list=town_list,
        unmeasured=unmeasured,
        win=win,
        outside_grid=counts.height - in_grid.height,
    )
    notes = f"{notes}; {no_town_rule}; {shared_rule}"

    out_dir = tmp_dir / "derived"
    out_dir.mkdir(exist_ok=True)
    local: list[Path] = []
    for name, frame in zip(OUTPUT_FILES, (pay, tm, win, cov), strict=True):
        target = out_dir / name
        frame.write_parquet(target)
        local.append(target)

    # Every check has passed. The manifest is the caller's last step.
    files = [_upload(store, derived_prefix + p.name, p) for p in local]
    return build_manifest(
        dataset=DATASET,
        stage="build",
        status="created",
        gcs_prefix=derived_prefix,
        files=files,
        inputs=[m["gcs_prefix"] + MANIFEST_NAME for m in (shows_manifest, counts_manifest)],
        notes=notes,
        code_commit=code_commit,
        created_at=created_at,
    )
