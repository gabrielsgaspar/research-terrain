"""Individual-amendment reais paid per town and year, Pix and other apart (idea 0052).

Contract of the output: data/contracts/town_individual_amendments.md. Decisions 0001 and 0011
(national: both exploration lists apply).

For every exploration-half town of every state and every payment year it writes the reais of
individual amendments paid to the town government and to every recipient located in the town,
Pix ("Transferências Especiais") and other apart, with the payment rows behind each sum. The
rows are found by `pix_landing_panel.payment_rows`, unchanged: `amendments_panel`'s payment
rules and recipient match, and `rp9_panel`'s town-government rule.

Exploration-half rows only, exactly as `pix_landing_panel`: the Pix share is an outcome of
idea 0052, so a row of any other town is never written anywhere, and the build creates no
sealed folder. Explore code cannot read `data/raw/` (decision 0011), so this table is how an
exploration reads the CGU payments. Nothing here estimates anything.

`Código do Favorecido`, `Favorecido`, `Código do Autor da Emenda` and `Nome do Autor da
Emenda` are never read. No name, CPF, CNPJ, author or recipient code is written to a column,
a note or an exception message.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import polars as pl

from terrain.builds import amendments_panel as ap
from terrain.builds import pix_landing_panel as landing
from terrain.builds.amendments_panel import _fetch_frame, _read_member
from terrain.builds.cell_outcomes import _upload
from terrain.builds.place_outcomes import read_lists
from terrain.builds.polling_place_tenure import BuildError, _fetch, _file
from terrain.manifest import MANIFEST_NAME, build_manifest, content_hash
from terrain.profile import write_profile
from terrain.storage import Store

__all__ = ["BuildError", "build", "period_of", "town_year_table"]

DATASET = "town_individual_amendments"
OUTPUT = "town_year.parquet"
# The payment months are those of `pix_landing_panel` (2015-01 to 2026-06): the last year is
# partial, and flagged with every year after the window.
FIRST_YEAR, LAST_YEAR = landing.PAY_FIRST // 100, landing.PAY_LAST // 100
YEARS = tuple(range(FIRST_YEAR, LAST_YEAR + 1))
WINDOW_FIRST, WINDOW_LAST = 2020, 2024  # Pix exists from January 2020 (EC 105/2019)
BEFORE_PIX, WINDOW, AFTER_WINDOW = "before_pix", "window", "after_window"
PERIODS = (BEFORE_PIX, WINDOW, AFTER_WINDOW)
KINDS = ("gov_pix", "gov_other", "all_pix", "all_other")

CGU_FILE = landing.CGU_FILE
MUNICIPALITIES_FILE = landing.MUNICIPALITIES_FILE
MUNICIPALITY_COLUMNS = landing.MUNICIPALITY_COLUMNS
PAYMENT_MEMBER = landing.PAYMENT_MEMBER
PAYMENT_COLUMNS = landing.PAYMENT_COLUMNS

SCHEMA: dict[str, Any] = {
    "cd_ibge": pl.Utf8,
    "uf": pl.Utf8,
    "year": pl.Int64,
    "period": pl.Utf8,
    "gov_pix": pl.Float64,
    "gov_other": pl.Float64,
    "all_pix": pl.Float64,
    "all_other": pl.Float64,
    "n_gov_pix": pl.Int64,
    "n_gov_other": pl.Int64,
    "n_all_pix": pl.Int64,
    "n_all_other": pl.Int64,
}

# Every module whose code decides what this build writes: this file and `pix_landing_panel`
# (the payment rows and the town-government rule) with every module it lists.
CODE_MODULES = (Path(__file__), Path(landing.__file__), *landing.CODE_MODULES[1:])


def code_sources(modules: tuple[Path, ...] | None = None) -> list[str]:
    return [
        m.read_text(encoding="utf-8") for m in sorted(CODE_MODULES if modules is None else modules)
    ]


def input_hash(
    files: list[dict[str, Any]], split_shas: list[str], code: list[str] | None = None
) -> str:
    shas = ",".join(sorted(f["sha256"] for f in files))
    spec = (
        f"years={FIRST_YEAR}-{LAST_YEAR};window={WINDOW_FIRST}-{WINDOW_LAST};"
        f"pay={landing.PAY_FIRST}-{landing.PAY_LAST};periods={PERIODS};kinds={KINDS}"
    )
    sources = code_sources() if code is None else code
    return content_hash(shas, ",".join(split_shas), spec, *sources)


def period_of(year: int) -> str:
    """`before_pix` (to 2019), `window` (2020-2024) or `after_window` (2025 on)."""
    if year < WINDOW_FIRST:
        return BEFORE_PIX
    return WINDOW if year <= WINDOW_LAST else AFTER_WINDOW


# --- The table


def town_year_table(located: pl.DataFrame, town_list: pl.DataFrame) -> pl.DataFrame:
    """Every town of `town_list` in every year of `YEARS`, with the four sums (0 where none).

    `located`: the rows of `landing.payment_rows` (`cd_ibge`, `ym`, `pix`, `value`, `gov`).
    `gov_*` sum the rows paid to the town government; `all_*` sum every recipient located in
    the town, the government included. Refunds (negative rows) are summed with the rest and
    nothing is floored: a sum can be below 0. `n_*` count the rows, negative ones included.
    """
    value, is_pix, gov = pl.col("value"), pl.col("pix"), pl.col("gov")
    sums = (
        located.with_columns((pl.col("ym") // 100).alias("year"))
        .group_by("cd_ibge", "year")
        .agg(
            value.filter(gov & is_pix).sum().alias("gov_pix"),
            value.filter(gov & ~is_pix).sum().alias("gov_other"),
            value.filter(is_pix).sum().alias("all_pix"),
            value.filter(~is_pix).sum().alias("all_other"),
            (gov & is_pix).sum().alias("n_gov_pix"),
            (gov & ~is_pix).sum().alias("n_gov_other"),
            is_pix.sum().alias("n_all_pix"),
            (~is_pix).sum().alias("n_all_other"),
        )
    )
    years = pl.DataFrame(
        {"year": list(YEARS), "period": [period_of(y) for y in YEARS]},
        schema={"year": pl.Int64, "period": pl.Utf8},
    )
    table = (
        town_list.select("cd_ibge", "uf")
        .join(years, how="cross")
        .join(sums, on=["cd_ibge", "year"], how="left")
        .with_columns(pl.col(c).fill_null(0.0) for c in KINDS)
        .with_columns(pl.col(f"n_{c}").fill_null(0) for c in KINDS)
    )
    return table.select([pl.col(n).cast(t) for n, t in SCHEMA.items()]).sort("cd_ibge", "year")


# --- Checks


def check_pix(table: pl.DataFrame) -> None:
    """No town-year of the window with Pix paid to the town government stops the build
    (profile `town_amendments_pix`: town-years per year, with and without)."""
    window = table.filter(pl.col("period") == WINDOW)
    if window.filter(pl.col("gov_pix") > 0).height:
        return
    counts: dict[tuple[str, str], int] = {}
    for year, n in window.group_by("year").len().sort("year").iter_rows():
        counts[(str(year), "empty")] = int(n)
    if counts:
        write_profile("town_amendments_pix", counts)
    raise BuildError(
        f"no town-year has Pix money above 0 paid to a town government in "
        f"{WINDOW_FIRST}-{WINDOW_LAST}"
    )


def check_output(table: pl.DataFrame, town_ids: list[str]) -> None:
    """The contract's checks on the output. Counts only."""
    if table.columns != list(SCHEMA) or table.schema != pl.Schema(SCHEMA):
        raise BuildError(f"{OUTPUT}: the columns differ from the contract")
    if table.select(pl.struct("cd_ibge", "year").is_duplicated().any()).item():
        raise BuildError(f"{OUTPUT}: a (cd_ibge, year) appears twice")
    if table.height != len(town_ids) * len(YEARS):
        raise BuildError(f"{OUTPUT} has {table.height} rows, not {len(town_ids)} x {len(YEARS)}")
    if table.filter(~pl.col("cd_ibge").is_in(town_ids)).height:
        raise BuildError(f"{OUTPUT}: a town outside the exploration towns")
    if table.filter(~pl.col("period").is_in(PERIODS)).height:
        raise BuildError(f"{OUTPUT}: a period outside the contract")
    for part in ("pix", "other"):
        if table.filter(pl.col(f"n_gov_{part}") > pl.col(f"n_all_{part}")).height:
            raise BuildError(f"{OUTPUT}: more town-government rows than rows ({part})")
        if table.filter((pl.col(f"n_all_{part}") < 0) | (pl.col(f"n_gov_{part}") < 0)).height:
            raise BuildError(f"{OUTPUT}: a row count below 0 ({part})")
    if table.select(pl.any_horizontal(pl.col(c).is_null() for c in SCHEMA).any()).item():
        raise BuildError(f"{OUTPUT}: a null cell")


# --- Notes


def _year_notes(table: pl.DataFrame) -> list[str]:
    """Reais and rows per year and kind, summed over the exploration towns only."""
    sums = (
        table.group_by("year")
        .agg(
            *(pl.col(c).sum() for c in KINDS),
            *(pl.col(f"n_{c}").sum() for c in KINDS),
        )
        .sort("year")
    )
    notes = []
    for r in sums.iter_rows(named=True):
        reais = ", ".join(f"{c}_brl={r[c]:.2f}" for c in KINDS)
        rows = ", ".join(f"n_{c}={r[f'n_{c}']}" for c in KINDS)
        notes.append(f"paid_{r['year']} ({period_of(int(r['year']))}): {reais}, {rows}")
    return notes


def _unmatched_share(dropped: dict[str, Any], rows: int) -> float:
    return sum(dropped["unmatched"].values()) / rows if rows else 0.0


# --- Build


def build(
    store: Store,
    cgu_manifest: dict[str, Any],
    municipalities_manifest: dict[str, Any],
    *,
    derived_root: str,
    tmp_dir: Path,
    max_unmatched: float = ap.MAX_UNMATCHED_RECIPIENTS,
    code_commit: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build `town_year.parquet` into `<derived_root><hash>/`; return the manifest.

    The caller writes the manifest when `status` is `created`. Everything is built and checked
    locally; nothing is uploaded unless every check has passed, and no sealed folder is
    created or read.
    """
    explore, split_shas = read_lists(store)
    cgu_entry = _file(cgu_manifest, CGU_FILE)
    muni_entry = _file(municipalities_manifest, MUNICIPALITIES_FILE)
    hashed = input_hash([cgu_entry, muni_entry], split_shas)
    derived_prefix = f"{derived_root}{hashed}/"
    if store.exists(derived_prefix + MANIFEST_NAME):
        existing = json.loads(store.read_bytes(derived_prefix + MANIFEST_NAME))
        existing["status"] = "unchanged"
        return existing

    tmp_dir.mkdir(parents=True, exist_ok=True)
    munis = _fetch_frame(store, muni_entry, tmp_dir, MUNICIPALITY_COLUMNS).with_columns(
        pl.col("cd_ibge").cast(pl.Utf8), pl.col("uf").cast(pl.Utf8)
    )
    town_list = (
        munis.filter(pl.col("cd_ibge").is_in(sorted(explore)))
        .select("cd_ibge", "uf")
        .sort("cd_ibge")
    )
    town_ids = town_list["cd_ibge"].to_list()
    if not town_ids:
        raise BuildError("no exploration town in municipalities")

    cgu_path = _fetch(store, cgu_entry, tmp_dir)
    try:
        raw = _read_member(cgu_path, PAYMENT_MEMBER, PAYMENT_COLUMNS)
    finally:
        cgu_path.unlink(missing_ok=True)
    # Only the rows of the exploration towns come back: the match drops every other code.
    located, pay_stats = landing.payment_rows(raw, munis, town_ids, max_unmatched=max_unmatched)
    del raw
    located = located.select("cd_ibge", "ym", "pix", "value", "gov")

    table = town_year_table(located, town_list)
    check_pix(table)
    check_output(table, town_ids)

    per_state = town_list.group_by("uf").len().sort("uf")
    dropped = pay_stats["dropped"]
    notes = [
        f"states=all, years={FIRST_YEAR}-{LAST_YEAR} ({LAST_YEAR} to month "
        f"{landing.PAY_LAST % 100:02d}), window={WINDOW_FIRST}-{WINDOW_LAST}, "
        f"towns={town_list.height}, rows={table.height}",
        "towns_per_state=" + ",".join(f"{uf}:{n}" for uf, n in per_state.iter_rows()),
        "exploration half only: every town count and every sum of reais below is over the "
        "exploration towns",
        *_year_notes(table),
        f"file_individual_rows_in_months={pay_stats['rows']}, "
        f"outside_months={pay_stats['outside_months']}, "
        f"pix_rows_before_2020-01={pay_stats['pix_before_2020']}",
        f"unmatched_row_share={_unmatched_share(dropped, pay_stats['rows']):.6f}",
        f"dropped_unmatched={ap._years(dropped['unmatched'])}",
        f"dropped_no_municipality={ap._years(dropped['no_municipality'])}",
    ]

    out_dir = tmp_dir / "derived"
    out_dir.mkdir(exist_ok=True)
    target = out_dir / OUTPUT
    table.write_parquet(target, compression="zstd", statistics=False)

    # Every check has passed. The manifest is the caller's last step.
    files = [_upload(store, derived_prefix + OUTPUT, target)]
    return build_manifest(
        dataset=DATASET,
        stage="build",
        status="created",
        gcs_prefix=derived_prefix,
        files=files,
        inputs=[m["gcs_prefix"] + MANIFEST_NAME for m in (cgu_manifest, municipalities_manifest)],
        notes="; ".join(notes),
        code_commit=code_commit,
        created_at=created_at,
    )
