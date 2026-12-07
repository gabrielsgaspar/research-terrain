"""Build the Pix-by-class panel: individual Pix payments per town, author and payment year
2020-2024, split by the budget functions the town declared in its plans of action (idea
0028, build 2). Exploration half only.

Contract of the output: data/contracts/pix_class_panel.md. Decisions 0003, 0011 and 0022.

Inputs: the `cgu_amendments` zip (`EmendasParlamentares_PorFavorecido.csv`, read as
`amendments_panel` reads it), `municipalities`, the exploration-half `plans.parquet` of
`transferegov_pix_plans` and both exploration lists.

- **Payments.** Individual amendments of type transferências especiais (Pix), payment year
  (`Ano/Mês`) 2020-2024, the recipient matched to a municipality by `amendments_panel`'s
  rules. The author is `Código do Autor da Emenda`.
- **Plans.** A payment is matched to the plans of action with the same amendment number and
  town, and split over them in proportion to their value (by their count where the values
  add up to 0 or less). With no plan it is `pix_no_plan`.
- **Classes (official codes, R-OFFICIAL).** A plan's value is split equally over the
  distinct functions it lists (the source does not split it). Each function goes to its
  validation class (`CLASSES`, the map of idea 0028); a function outside the map goes to
  `pix_other`; a plan with no function goes to `pix_no_code`. Model classes are not used:
  they wait for the validation of decision 0022 (idea 0028, kill rule k4b).

Checks, each stopping the build after a profile (counts only):
- a plan town that is not in the exploration lists (the plans input is not the
  exploration-half file);
- a payment year 2020-2024 with no Pix payment to an identified exploration-half town;
- in a payment year, less than `MIN_PLAN_SHARE` of the exploration-half Pix value matched to
  a plan;
- a split that does not add up to the payment within R$ 1, or a key twice.

Only rows of exploration-half towns are written; a row of any other town is never written
anywhere, and there is no sealed folder. `author_year.parquet` sums each author's Pix to
every identified town (both halves) per year: one number per author and year, no town.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import polars as pl

from terrain.builds import amendments_panel as ap
from terrain.builds.cell_outcomes import _upload
from terrain.builds.place_outcomes import read_lists
from terrain.builds.polling_place_tenure import BuildError, _fetch, _file
from terrain.manifest import MANIFEST_NAME, build_manifest, content_hash
from terrain.profile import write_profile
from terrain.storage import Store

__all__ = ["BuildError", "build"]

DATASET = "pix_class_panel"
YEARS = (2020, 2021, 2022, 2023, 2024)
# Validation classes of idea 0028 and their official budget functions (Portaria MOG 42/1999).
CLASSES: dict[str, tuple[str, ...]] = {
    "saude": ("10",),
    "educ_social": ("08", "12"),
    "obras": ("15", "26"),
    "eventos": ("13", "27"),
    "maquinas": ("20",),
    "admin": ("04",),
}
FUNCTION_CLASS = {f: c for c, fs in CLASSES.items() for f in fs}
SPLIT = (*CLASSES, "other", "no_code")  # where a matched plan's value goes
COLUMNS = ("pix", *(f"pix_{c}" for c in SPLIT), "pix_no_plan")
MIN_PLAN_SHARE = 0.80  # of a payment year's exploration-half Pix value
TOLERANCE = 1.0  # reais
PLAN_COLUMNS = ("amendment", "cd_ibge", "value", "functions")
OUTPUTS = ("town_author_year.parquet", "author_year.parquet")

# Every module whose code decides what this build writes; its source is part of the output
# path. `amendments_panel` reads and matches the payments.
CODE_MODULES = (Path(__file__), *ap.CODE_MODULES)


def code_sources(modules: tuple[Path, ...] = CODE_MODULES) -> list[str]:
    return [m.read_text(encoding="utf-8") for m in sorted(set(modules))]


def input_hash(
    files: list[dict[str, Any]], split_shas: list[str], code: list[str] | None = None
) -> str:
    shas = ",".join(sorted(f["sha256"] for f in files))
    return content_hash(shas, ",".join(split_shas), *(code_sources() if code is None else code))


# --- Payments --------------------------------------------------------------------------------


def pix_payments(raw: pl.DataFrame, munis: pl.DataFrame) -> tuple[pl.DataFrame, dict[str, Any]]:
    """Individual Pix payments of 2020-2024 with `cd_ibge` (null where no town matched),
    `author_code`, `amendment` and `year`; and the recipient counts of `match_recipients`.

    Stops (through `amendments_panel`) on a month in no accepted format, a value that is not
    a number, or a year in which more than 2% of the named recipients match no town.
    """
    payments, _ = ap.parse_payments(raw)
    pix = payments.filter(pl.col("pix") & (pl.col("ym") // 100).is_between(YEARS[0], YEARS[-1]))
    matched, counts = ap.match_recipients(pix, munis)
    out = matched.select(
        "cd_ibge",
        pl.col("code").str.strip_chars().fill_null("").alias("author_code"),
        pl.col("amendment").str.strip_chars().fill_null("").alias("amendment"),
        (pl.col("ym") // 100).alias("year"),
        "value",
    )
    return out, counts


def check_years(half: pl.DataFrame) -> None:
    """Every payment year has Pix payments to identified exploration-half towns."""
    have = {int(y): int(n) for y, n in half.group_by("year").len().iter_rows()}
    missing = [y for y in YEARS if not have.get(y)]
    if missing:
        write_profile(
            "pix_payment_years",
            [(str(y), "ok" if have.get(y) else "empty", have.get(y, 0)) for y in YEARS],
        )
        raise BuildError(f"no Pix payment to an exploration-half town in {missing[0]}")


# --- Plans -----------------------------------------------------------------------------------


def plan_shares(plans: pl.DataFrame) -> pl.DataFrame:
    """One row per (amendment, cd_ibge) and split target: the share of a payment of that
    amendment to that town that goes to the target.

    A payment is split over its plans by their value (by their count where the values add
    up to 0 or less); a plan's part is split equally over its distinct functions, a function
    outside `CLASSES` going to `other` and a plan with no function to `no_code`.
    """
    key = ["amendment", "cd_ibge"]
    p = plans.select(
        *key,
        pl.col("value").fill_null(0.0),
        pl.col("functions").fill_null([]).list.unique().alias("functions"),
    ).with_row_index("plan")
    p = p.with_columns(
        pl.col("value").sum().over(key).alias("total"), pl.len().over(key).alias("n_plans")
    ).with_columns(
        pl.when(pl.col("total") > 0)
        .then(pl.col("value").clip(lower_bound=0.0) / pl.col("total"))
        .otherwise(1.0 / pl.col("n_plans"))
        .alias("weight")
    )
    # Where every plan is valued but some are negative, the weights can miss 1: rescale.
    p = p.with_columns(pl.col("weight") / pl.col("weight").sum().over(key))
    coded = (
        p.filter(pl.col("functions").list.len() > 0)
        .with_columns(pl.col("functions").list.len().alias("n_f"))
        .explode("functions")
        .with_columns(
            pl.col("functions")
            .replace_strict(FUNCTION_CLASS, default="other", return_dtype=pl.Utf8)
            .alias("target"),
            (pl.col("weight") / pl.col("n_f")).alias("share"),
        )
    )
    uncoded = p.filter(pl.col("functions").list.len() == 0).with_columns(
        pl.lit("no_code").alias("target"), pl.col("weight").alias("share")
    )
    cols = [*key, "target", "share"]
    return (
        pl.concat([coded.select(cols), uncoded.select(cols)])
        .group_by(*key, "target")
        .agg(pl.col("share").sum())
        .sort(*key, "target")
    )


def split_payments(half: pl.DataFrame, shares: pl.DataFrame) -> pl.DataFrame:
    """The exploration-half payments, one row per payment and target, with `amount`; a
    payment with no plan has the target `no_plan`."""
    key = ["amendment", "cd_ibge"]
    rows = half.with_row_index("payment")
    joined = rows.join(shares, on=key, how="left")
    return joined.with_columns(
        pl.col("target").fill_null("no_plan"),
        (pl.col("value") * pl.col("share").fill_null(1.0)).alias("amount"),
    )


def check_plan_match(half: pl.DataFrame, shares: pl.DataFrame) -> dict[int, float]:
    """Share of each payment year's exploration-half Pix value with a matched plan; stop
    below `MIN_PLAN_SHARE`."""
    keys = shares.select("amendment", "cd_ibge").unique().with_columns(pl.lit(True).alias("has"))
    j = half.join(keys, on=["amendment", "cd_ibge"], how="left").with_columns(
        pl.col("has").fill_null(False)
    )
    by_year = (
        j.group_by("year")
        .agg(
            pl.col("value").filter(pl.col("has")).sum().alias("with"),
            pl.col("value").sum().alias("all"),
            pl.col("has").sum().alias("rows_with"),
            (~pl.col("has")).sum().alias("rows_without"),
        )
        .sort("year")
    )
    share = {
        int(y): (w / a if a > 0 else 1.0)
        for y, w, a in by_year.select("year", "with", "all").iter_rows()
    }
    low = [y for y, s in share.items() if s < MIN_PLAN_SHARE]
    if low:
        counts = []
        for y, rw, ro in by_year.select("year", "rows_with", "rows_without").iter_rows():
            counts += [(str(y), "ok", int(rw)), (str(y), "not_in_reference", int(ro))]
        write_profile("pix_plan_match", counts)
        y = low[0]
        raise BuildError(
            f"{y}: only {share[y]:.1%} of the exploration-half Pix value has a matched plan "
            f"(at least {MIN_PLAN_SHARE:.0%} expected)"
        )
    return share


# --- Tables ----------------------------------------------------------------------------------


def town_author_year(split: pl.DataFrame) -> pl.DataFrame:
    """One row per (cd_ibge, author_code, year) with any payment: `pix`, the split columns
    and `n_payments`. Nominal reais."""
    key = ["cd_ibge", "author_code", "year"]
    totals = split.group_by(*key).agg(
        pl.col("amount").sum().alias("pix"), pl.col("payment").n_unique().alias("n_payments")
    )
    parts = (
        split.group_by(*key, "target")
        .agg(pl.col("amount").sum())
        .pivot(on="target", index=key, values="amount")
    )
    for target in (*SPLIT, "no_plan"):
        if target not in parts.columns:
            parts = parts.with_columns(pl.lit(0.0).alias(target))
    parts = parts.select(
        *key, *(pl.col(t).fill_null(0.0).alias(f"pix_{t}") for t in (*SPLIT, "no_plan"))
    )
    out = totals.join(parts, on=key, how="left")
    return out.select(*key, *COLUMNS, pl.col("n_payments").cast(pl.Int64)).sort(key)


def author_year(payments: pl.DataFrame) -> pl.DataFrame:
    """Each author's Pix to identified towns (both halves) per year: `pix_all_towns` and
    `towns_all`. One row per author and year; no town."""
    return (
        payments.filter(pl.col("cd_ibge").is_not_null())
        .group_by("author_code", "year")
        .agg(
            pl.col("value").sum().alias("pix_all_towns"),
            pl.col("cd_ibge").n_unique().cast(pl.Int64).alias("towns_all"),
        )
        .sort("author_code", "year")
    )


def check_outputs(table: pl.DataFrame) -> None:
    """The split adds up to `pix` within R$ 1 on every row; each key once."""
    parts = pl.sum_horizontal([pl.col(c) for c in COLUMNS[1:]])
    bad = table.filter((parts - pl.col("pix")).abs() > TOLERANCE)
    if bad.height:
        write_profile(
            "pix_class_split",
            [("all", "ok", table.height - bad.height), ("all", "inconsistent", bad.height)],
        )
        raise BuildError(f"{bad.height} rows: the class split does not add up to the Pix paid")
    dup = table.select(pl.struct("cd_ibge", "author_code", "year").is_duplicated().sum()).item()
    if dup:
        write_profile(
            "pix_class_key", [("all", "ok", table.height - dup), ("all", "duplicate", dup)]
        )
        raise BuildError(f"{dup} rows share a town, author and year")


def _notes(
    payments: pl.DataFrame,
    half: pl.DataFrame,
    table: pl.DataFrame,
    plan_share: dict[int, float],
    counts: dict[str, Any],
    plans: pl.DataFrame,
) -> str:
    notes = []
    for y in YEARS:
        p = payments.filter(pl.col("year") == y)
        h = half.filter(pl.col("year") == y)
        t = table.filter(pl.col("year") == y)
        pix = float(t["pix"].sum())
        shares = ", ".join(
            f"{c}={(float(t[f'pix_{c}'].sum()) / pix if pix else 0.0):.4f}"
            for c in (*SPLIT, "no_plan")
        )
        notes.append(
            f"{y}: pix_rows={p.height}, no_municipality_or_unmatched="
            f"{counts['no_municipality'].get(y, 0) + counts['unmatched'].get(y, 0)}, "
            f"explore_rows={h.height}, explore_value={float(h['value'].sum()):.2f}, "
            f"plan_matched_value_share={plan_share.get(y, 0.0):.4f}, "
            f"towns={t['cd_ibge'].n_unique()}, authors={t['author_code'].n_unique()}, "
            f"rows={t.height}, value_shares: {shares}"
        )
    negative = table.filter(pl.col("pix") < 0).height
    odd_codes = half.filter(~pl.col("amendment").str.contains(r"^\d{12}$")).height
    notes.append(
        f"rows={table.height}, towns={table['cd_ibge'].n_unique()}, "
        f"authors={table['author_code'].n_unique()}, rows_below_zero={negative}, "
        f"explore_payment_rows_without_12_digit_amendment={odd_codes}, "
        f"plans_read={plans.height}, plans_without_function="
        f"{plans.filter(pl.col('functions').fill_null([]).list.len() == 0).height}"
    )
    return "; ".join(notes)


# --- Build -----------------------------------------------------------------------------------


def build(
    store: Store,
    cgu_manifest: dict[str, Any],
    municipalities_manifest: dict[str, Any],
    plans_manifest: dict[str, Any],
    *,
    derived_root: str,
    tmp_dir: Path,
    code_commit: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build the two Parquet files into `<derived_root><hash>/`; return the manifest.

    The caller writes the manifest when `status` is `created`. Nothing is uploaded unless
    every check has passed; no sealed folder is created or read.
    """
    explore, split_shas = read_lists(store)
    cgu_entry = _file(cgu_manifest, "/EmendasParlamentares.zip")
    muni_entry = _file(municipalities_manifest, "/municipalities.parquet")
    plans_entry = _file(plans_manifest, "/plans.parquet")
    hashed = input_hash([cgu_entry, muni_entry, plans_entry], split_shas)
    derived_prefix = f"{derived_root}{hashed}/"
    if store.exists(derived_prefix + MANIFEST_NAME):
        existing = json.loads(store.read_bytes(derived_prefix + MANIFEST_NAME))
        existing["status"] = "unchanged"
        return existing

    tmp_dir.mkdir(parents=True, exist_ok=True)
    munis = ap._fetch_frame(store, muni_entry, tmp_dir, ap.MUNICIPALITY_COLUMNS)
    plans = ap._fetch_frame(store, plans_entry, tmp_dir, PLAN_COLUMNS)
    outside = plans.filter(~pl.col("cd_ibge").is_in(sorted(explore)).fill_null(False)).height
    if outside:
        write_profile(
            "pix_plan_towns",
            [("all", "ok", plans.height - outside), ("all", "not_in_reference", outside)],
        )
        raise BuildError(f"{outside} plans belong to a town outside the exploration lists")
    cgu_path = _fetch(store, cgu_entry, tmp_dir)
    try:
        raw = ap.read_cgu(cgu_path)
    finally:
        cgu_path.unlink(missing_ok=True)

    payments, counts = pix_payments(raw, munis)
    half = payments.filter(pl.col("cd_ibge").is_in(sorted(explore)).fill_null(False))
    check_years(half)
    shares = plan_shares(plans)
    plan_share = check_plan_match(half, shares)
    table = town_author_year(split_payments(half, shares))
    check_outputs(table)
    authors = author_year(payments)
    notes = _notes(payments, half, table, plan_share, counts, plans)

    out_dir = tmp_dir / "derived"
    out_dir.mkdir(exist_ok=True)
    local: list[Path] = []
    for name, frame in zip(OUTPUTS, (table, authors), strict=True):
        target = out_dir / name
        frame.write_parquet(target, compression="zstd", statistics=False)
        local.append(target)

    # Every check has passed. The manifest is the caller's last step.
    files = [_upload(store, derived_prefix + p.name, p) for p in local]
    return build_manifest(
        dataset=DATASET,
        stage="build",
        status="created",
        gcs_prefix=derived_prefix,
        files=files,
        inputs=[
            m["gcs_prefix"] + MANIFEST_NAME
            for m in (cgu_manifest, municipalities_manifest, plans_manifest)
        ],
        notes=notes,
        code_commit=code_commit,
        created_at=created_at,
    )
