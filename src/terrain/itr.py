"""The rural land tax (ITR) transferred to each municipality, from the Tesouro files (idea 0017).

Facts of the files: data/contracts/tesouro_transfers.md. Rules fixed here, before any ITR value
was read (decided by the planner under Gabriel's delegation of 2026-12-03):

- A row is ITR when `Item transferência` is exactly `ITR`. Its `Transferência` sub-label is
  `ITR` (the transfer), `FUNDEB` (the share withheld for FUNDEB) or `AJUSTE FUNDEB` (an
  adjustment of that share; found by the first real build, run 47208329364, in the 2020-01
  file); the 2018-05 file has no sub-label column. The gross ITR of a municipality and month is
  the sum of the three ten-day columns of all its ITR rows. Any other sub-label of an ITR row
  stops the build.
- Problems are collected over every file before the build stops, so one run lists them all
  (`file_problems`); only labels, months, names and counts are named.
- Every row is keyed on the year and month columns inside the file (`ANO` or `Ano`, `Mês`),
  never on the file's name.
- A month held by two files must have the same ITR sums per municipality in both; one is kept.
  Different sums stop the build.
- A municipality in a month's file with no ITR row received 0 that month.
- A year with a month the source never published (`UNPUBLISHED`: October 2022) is an unknown
  year for every municipality (`UNKNOWN_YEARS`), never a year of 11 months: ITR money comes in
  around the September due date, so a missing October would understate towns unevenly, while a
  year unknown for all is the same for all (decided by the planner under Gabriel's delegation
  of 2026-12-03). Means over a window use the window's other years; the agreement rule skips
  the year.
- The agreement year (`agreement_year`): the first year t, from 2008, in which the yearly ITR
  of t and of the next year with data are both at least `JUMP` times the median of the yearly
  ITR of the up to three years before t (years in `UNKNOWN_YEARS` skipped; at least one
  known). Under the agreement (Lei 11.250/2005) the
  municipality keeps 100% of the ITR instead of 50%, so its transfer about doubles; 1.8 leaves
  room for noise, and the second year rules out a one-year spike. A later return to 50% is not
  looked for.
"""

from __future__ import annotations

import statistics
import unicodedata
from pathlib import Path
from typing import Any

import polars as pl

from terrain.builds.polling_place_tenure import BuildError

ITEM = "ITR"
SUB_LABELS = ("ITR", "FUNDEB", "AJUSTE FUNDEB")
NO_SUB = "(no column)"
JUMP = 1.8
BASE_YEARS = 3
FIRST_JUMP_YEAR = 2008
CHUNK_BYTES = 1 << 24
MONEY_TOLERANCE = 0.01  # reais: two copies of a month must agree within this
# Months no Tesouro file holds because the source never published them (none of the CKAN
# dataset's 146 resources holds 2022-10; checked 2026-12-03), and the years they make unknown.
UNPUBLISHED = frozenset({(2022, 10)})
UNKNOWN_YEARS = frozenset(y for y, _ in UNPUBLISHED)

# The columns read, by role: the first name found in the header is used.
COLUMNS: dict[str, tuple[str, ...]] = {
    "name": ("Município",),
    "uf": ("UF",),
    "year": ("ANO", "Ano"),
    "month": ("Mês",),
    "item": ("Item transferência",),
    "d1": ("1º Decêndio",),
    "d2": ("2º Decêndio",),
    "d3": ("3º Decêndio",),
}
OPTIONAL: dict[str, tuple[str, ...]] = {"sub": ("Transferência",)}
DAYS = ("d1", "d2", "d3")


def normalise_name(text: str | None) -> str:
    """Upper case, no accents, apostrophes, hyphens and other signs as spaces, single spaces:
    the comparison the municipalities build uses for names."""
    if text is None:
        return ""
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    kept = "".join(c if c.isalnum() else " " for c in plain.upper())
    return " ".join(kept.split())


def map_columns(header: list[str], name: str) -> dict[str, str]:
    """{role: header name}; optional roles only when present. Stops naming the missing roles."""
    found = {role: next((n for n in names if n in header), None) for role, names in COLUMNS.items()}
    missing = [role for role, col in found.items() if col is None]
    if missing:
        raise BuildError(f"{name} lacks columns for {missing}; columns found: {header}")
    out = {role: str(col) for role, col in found.items()}
    for role, names in OPTIONAL.items():
        col = next((n for n in names if n in header), None)
        if col is not None:
            out[role] = col
    return out


def amount(column: str) -> pl.Expr:
    """Reais from the file's text: empty or a lone `-` is 0 (the 2021-08 file writes `-` for
    an empty ten-day column); a comma marks the decimal (then dots group thousands); otherwise a
    point marks it. Unreadable text is null."""
    text = pl.col(column).cast(pl.Utf8).str.strip_chars().fill_null("")
    decimal = (
        pl.when(text.str.contains(","))
        .then(text.str.replace_all(r"\.", "").str.replace(",", ".", literal=True))
        .otherwise(text)
    )
    empty = (text == "") | (text == "-")
    return pl.when(empty).then(pl.lit(0.0)).otherwise(decimal.cast(pl.Float64, strict=False))


def read_file(path: Path, tmp_dir: Path, name: str) -> tuple[pl.DataFrame, pl.DataFrame, dict]:
    """One Tesouro file: its ITR sums per (uf, name, year, month) and every (uf, name, year,
    month) it holds, and counts: rows, ITR rows, rows without a readable year or month, ITR
    rows with an unreadable amount, and ITR rows per sub-label (`NO_SUB` where the file has no
    sub-label column). The file is decoded (Latin-1) into a temporary UTF-8 file, read and
    deleted. It never stops on its content: `file_problems` judges the counts."""
    target = tmp_dir / f"{path.name}.utf8.csv"
    try:
        with path.open("rb") as src, target.open("wb") as out:
            while chunk := src.read(CHUNK_BYTES):
                out.write(chunk.decode("latin-1").encode("utf-8"))
        header = pl.read_csv(
            target, separator=";", quote_char='"', infer_schema=False, n_rows=0
        ).columns
        mapping = map_columns(header, name)
        raw = pl.read_csv(
            target,
            separator=";",
            quote_char='"',
            infer_schema=False,
            columns=list(mapping.values()),
        )
    finally:
        target.unlink(missing_ok=True)
    raw = raw.select(pl.col(col).alias(role) for role, col in mapping.items())
    rows = raw.with_columns(
        pl.col("name").str.strip_chars(),
        pl.col("uf").str.strip_chars().str.to_uppercase(),
        pl.col("year").str.strip_chars().cast(pl.Int64, strict=False),
        pl.col("month").str.strip_chars().cast(pl.Int64, strict=False),
        pl.col("item").str.strip_chars(),
        *(amount(d).alias(d) for d in DAYS),
    )
    bad_period = rows.filter(
        pl.col("year").is_null() | pl.col("month").is_null() | ~pl.col("month").is_between(1, 12)
    ).height
    itr = rows.filter(pl.col("item") == ITEM)
    unread = itr.filter(pl.any_horizontal(pl.col(d).is_null() for d in DAYS)).height
    if "sub" in itr.columns:
        labels = itr.select(pl.col("sub").str.strip_chars().fill_null("")).to_series()
        sub_labels = dict(sorted(labels.value_counts().iter_rows()))
    else:
        sub_labels = {NO_SUB: itr.height} if itr.height else {}
    keys = ["uf", "name", "year", "month"]
    sums = itr.group_by(keys).agg(
        pl.sum_horizontal(*DAYS).sum().alias("amount"), pl.len().alias("n_rows")
    )
    towns = rows.select(keys).unique()
    counts = {
        "rows": rows.height,
        "itr_rows": itr.height,
        "bad_period": bad_period,
        "unread": unread,
        "sub_labels": sub_labels,
    }
    return sums, towns, counts


def file_problems(per_file: dict[str, dict[str, Any]]) -> list[str]:
    """Every problem in the files' counts (`read_file`), as short messages: rows without a
    readable year or month, ITR rows with an unreadable amount, and ITR sub-labels outside
    `SUB_LABELS` (with their rows over all files and the number of files)."""
    out = []
    for name in sorted(per_file):
        c = per_file[name]
        if c["bad_period"]:
            out.append(f"{name}: {c['bad_period']} rows have no readable year or month")
        if c["unread"]:
            out.append(f"{name}: {c['unread']} ITR rows have an amount that cannot be read")
    other: dict[str, list[int]] = {}
    for c in per_file.values():
        for label, n in c["sub_labels"].items():
            if label not in SUB_LABELS and label != NO_SUB:
                other.setdefault(label, []).append(n)
    for label in sorted(other):
        out.append(
            f"ITR sub-label {label!r} is not in {list(SUB_LABELS)}: {sum(other[label])} rows in "
            f"{len(other[label])} files"
        )
    return out


def merge_months(
    files: list[tuple[str, pl.DataFrame, pl.DataFrame]],
) -> tuple[pl.DataFrame, pl.DataFrame, dict[str, Any]]:
    """Keep one copy of each (year, month): the file first by name. Another file holding the
    same month must have the same ITR sum for every municipality (within MONEY_TOLERANCE), and
    the same municipalities. Returns the ITR sums, the municipalities of each month and counts:
    the months held twice (as YYYY-MM) and `conflicts`, one message per month copy that differs
    (the caller stops on any)."""
    owner: dict[tuple[int, int], str] = {}
    kept_sums, kept_towns = [], []
    twice: list[str] = []
    conflicts: list[str] = []
    by_name = {name: (sums, towns) for name, sums, towns in files}
    for name in sorted(by_name):
        sums, towns = by_name[name]
        months = sorted(set(towns.select("year", "month").iter_rows()))
        for ym in months:
            in_sums = sums.filter((pl.col("year") == ym[0]) & (pl.col("month") == ym[1]))
            in_towns = towns.filter((pl.col("year") == ym[0]) & (pl.col("month") == ym[1]))
            if ym not in owner:
                owner[ym] = name
                kept_sums.append(in_sums)
                kept_towns.append(in_towns)
                continue
            twice.append(f"{ym[0]}-{ym[1]:02d}")
            first_sums, first_towns = by_name[owner[ym]]
            a = first_sums.filter((pl.col("year") == ym[0]) & (pl.col("month") == ym[1]))
            b = in_sums
            joined = a.join(b, on=["uf", "name"], how="full", coalesce=True, suffix="_b")
            differ = joined.filter(
                (pl.col("amount").fill_null(0.0) - pl.col("amount_b").fill_null(0.0)).abs()
                > MONEY_TOLERANCE
            ).height
            ta = first_towns.filter((pl.col("year") == ym[0]) & (pl.col("month") == ym[1]))
            towns_differ = (
                ta.select("uf", "name")
                .join(in_towns.select("uf", "name"), on=["uf", "name"], how="anti")
                .height
                + in_towns.select("uf", "name")
                .join(ta.select("uf", "name"), on=["uf", "name"], how="anti")
                .height
            )
            if differ or towns_differ:
                conflicts.append(
                    f"{ym[0]}-{ym[1]:02d} is in {owner[ym]} and {name} with different ITR for "
                    f"{differ} municipalities and {towns_differ} municipalities in one only"
                )
    sums = pl.concat(kept_sums) if kept_sums else pl.DataFrame()
    towns = pl.concat(kept_towns) if kept_towns else pl.DataFrame()
    return sums, towns, {"months_twice": twice, "months": sorted(owner), "conflicts": conflicts}


def check_months(months: list[tuple[int, int]], first: int, last: int) -> None:
    """Every month of the years `first` to `last` must be held by some file, except the
    months in `UNPUBLISHED`."""
    held = set(months) | UNPUBLISHED
    missing = [
        f"{y}-{m:02d}" for y in range(first, last + 1) for m in range(1, 13) if (y, m) not in held
    ]
    if missing:
        raise BuildError(
            f"no file holds {len(missing)} months of {first}-{last}: {', '.join(missing[:12])}"
        )


def yearly(sums: pl.DataFrame, towns: pl.DataFrame, complete_years: list[int]) -> pl.DataFrame:
    """Gross ITR per (uf, name, year) for the complete years: the sum of its months, 0 for a
    municipality present in a month's file without an ITR row. A municipality in no file of a
    year has no row for it; a year in `UNKNOWN_YEARS` has no row for any."""
    complete_years = [y for y in complete_years if y not in UNKNOWN_YEARS]
    present = (
        towns.filter(pl.col("year").is_in(complete_years)).select("uf", "name", "year").unique()
    )
    totals = (
        sums.filter(pl.col("year").is_in(complete_years))
        .group_by("uf", "name", "year")
        .agg(pl.col("amount").sum().alias("itr"))
    )
    return present.join(totals, on=["uf", "name", "year"], how="left").with_columns(
        pl.col("itr").fill_null(0.0)
    )


def _known_years(start: int, step: int, n: int, unknown: frozenset[int]) -> list[int]:
    """`n` years from `start` going by `step` (+1 or -1), skipping the years in `unknown`."""
    out, y = [], start
    while len(out) < n:
        if y not in unknown:
            out.append(y)
        y += step
    return out


def agreement_year(
    series: dict[int, float | None],
    *,
    jump: float = JUMP,
    unknown: frozenset[int] = UNKNOWN_YEARS,
) -> int | None:
    """The first year t (from FIRST_JUMP_YEAR, not in `unknown`) with ITR(t) and the ITR of the
    next year not in `unknown` both at least `jump` times the median of the known ITR of the
    BASE_YEARS years before t (years in `unknown` skipped), that median above 0; else None. A
    year whose own, next or every base value is unknown is skipped."""
    for t in sorted(series):
        if t < FIRST_JUMP_YEAR or t in unknown:
            continue
        now = series.get(t)
        after = series.get(_known_years(t + 1, 1, 1, unknown)[0])
        base_values = [series.get(s) for s in _known_years(t - 1, -1, BASE_YEARS, unknown)]
        known = [v for v in base_values if v is not None]
        if now is None or after is None or not known:
            continue
        base = statistics.median(known)
        if base > 0 and now >= jump * base and after >= jump * base:
            return t
    return None
