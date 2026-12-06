"""Rapporteur (RP9) amendment money per municipality and year, 2020-2024 (idea 0033).

Contract of the output: data/contracts/rp9_panel.md. Decisions 0003 and 0011. RP9 amendments
are the CGU file's own rows: an amendment whose `Tipo de Emenda` is `Emenda de Relator` and
whose `Ano da Emenda` is a budget year 2020-2022 (the years of the rapporteur-general's
amendments, identificador RP9). One row per municipality and payment year 2020-2024 with:

- the RP9 money paid to the town government (recipients whose `Natureza Jurídica` is the
  municipality or one of its bodies) and to every recipient located in the town, by payment
  month (`EmendasParlamentares_PorFavorecido.csv`);
- the value of the agreements (convênios and contratos de repasse) funded by RP9 amendments
  whose place of spending is the town, by publication date
  (`EmendasParlamentares_Convenios.csv`): what was committed to the town;
- the population and the three yearly sums per inhabitant.

Rows of exploration-half municipalities (both exploration lists) go to the derived folder;
every other row goes to a sealed folder that this build only creates in and never reads.

`Código do Favorecido`, `Favorecido` and `Convenente` are never read. No name or identifier
is written to a column, a note or an exception message.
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
from terrain.builds.amendments_panel import _fetch_frame, _read_member
from terrain.builds.cell_outcomes import _upload
from terrain.builds.place_outcomes import read_lists
from terrain.builds.polling_place_tenure import BuildError, _fetch, _file
from terrain.manifest import MANIFEST_NAME, build_manifest, content_hash
from terrain.storage import Store

__all__ = ["BuildError", "build"]

DATASET = "rp9_panel"
OUTPUT = "town_year.parquet"
RP9_TYPE = "EMENDA DE RELATOR"  # normalised `Tipo de Emenda`
RP9_BUDGET_YEARS = (2020, 2021, 2022)  # LOA 2020-2022; struck down by the STF in Dec 2022
YEARS = (2020, 2021, 2022, 2023, 2024)  # payment and publication years: to the 2024 election
LAST_JAN_SEP_MONTH = 9  # the `_jan_sep` columns: January to September of the year
MIN_LAST_MONTH = 202409  # the RP9 payments must reach September 2024
MAX_TYPE_MISMATCH = 0.01  # RP9-coded payment rows whose own type is not the rapporteur's
MAX_MISSING_POPULATION = 0.01  # municipalities without a population, per year
AUTHOR_CODE = "8100"  # CGU's code of the rapporteur-general (cross-check, notes only)

AMENDMENT_COLUMNS = {
    "amendment": "Código da Emenda",
    "year": "Ano da Emenda",
    "type": "Tipo de Emenda",
    "author_code": "Código do Autor da Emenda",
}
PAYMENT_MEMBER = "emendasparlamentares_porfavorecido.csv"
PAYMENT_COLUMNS = {
    "amendment": "Código da Emenda",
    "type": "Tipo de Emenda",
    "ym": "Ano/Mês",
    "natureza": "Natureza Jurídica",
    "uf": "UF Favorecido",
    "muni": "Município Favorecido",
    "value": "Valor Recebido",
}
AGREEMENT_MEMBER = "emendasparlamentares_convenios.csv"
AGREEMENT_COLUMNS = {
    "amendment": "Código da Emenda",
    "place": "Localidade do gasto",
    "date": "Data Publicação Convênio",
    "number": "Número Convênio",
    "value": "Valor Convênio",
}
POPULATION_COLUMNS = ("ano", "id_municipio", "populacao")
MUNICIPALITY_COLUMNS = ("cd_ibge", "uf", "name_ibge")

SCHEMA: dict[str, Any] = {
    "cd_ibge": pl.Utf8,
    "uf": pl.Utf8,
    "year": pl.Int64,
    "population": pl.Int64,
    "rp9_gov_paid": pl.Float64,
    "rp9_gov_paid_jan_sep": pl.Float64,
    "n_pay_gov": pl.Int64,
    "rp9_all_paid": pl.Float64,
    "rp9_all_paid_jan_sep": pl.Float64,
    "n_pay_all": pl.Int64,
    "rp9_agreed": pl.Float64,
    "rp9_agreed_jan_sep": pl.Float64,
    "n_agreements": pl.Int64,
    "rp9_gov_paid_pc": pl.Float64,
    "rp9_all_paid_pc": pl.Float64,
    "rp9_agreed_pc": pl.Float64,
}
SUMS = (
    "rp9_gov_paid",
    "rp9_gov_paid_jan_sep",
    "rp9_all_paid",
    "rp9_all_paid_jan_sep",
    "rp9_agreed",
    "rp9_agreed_jan_sep",
)
PER_HEAD = {"rp9_gov_paid_pc": "rp9_gov_paid", "rp9_all_paid_pc": "rp9_all_paid",
            "rp9_agreed_pc": "rp9_agreed"}  # fmt: skip
TOLERANCE = 1e-6

# Every module whose code decides what this build writes: this file, `amendments_panel`
# (reading the CGU members, names, the recipient match) and the modules it imports.
CODE_MODULES = (
    Path(__file__),
    Path(ap.__file__),
    Path(parties.__file__),
    Path(terrain_explore.__file__),
    Path(place_outcomes.__file__),
    Path(cell_outcomes.__file__),
    Path(tenure.__file__),
)


def code_sources(modules: tuple[Path, ...] = CODE_MODULES) -> list[str]:
    return [m.read_text(encoding="utf-8") for m in sorted(modules)]


def input_hash(
    files: list[dict[str, Any]], split_shas: list[str], code: list[str] | None = None
) -> str:
    shas = ",".join(sorted(f["sha256"] for f in files))
    spec = f"budget={RP9_BUDGET_YEARS};years={YEARS};type={RP9_TYPE}"
    return content_hash(
        shas, ",".join(split_shas), spec, *(code_sources() if code is None else code)
    )


# --- Reading


def money(column: str) -> tuple[pl.Expr, pl.Expr]:
    """(cleaned text, value) of a Brazilian decimal column (`1.234,56`)."""
    cleaned = (
        pl.col(column)
        .str.strip_chars()
        .str.replace_all(r"R\$|\s", "")
        .str.replace_all(r"\.", "")
        .str.replace(",", ".", literal=True)
    )
    return cleaned, cleaned.cast(pl.Float64, strict=False)


def _values(frame: pl.DataFrame, what: str) -> pl.DataFrame:
    cleaned, value = money("value")
    bad = frame.filter(cleaned.fill_null("").str.len_chars() > 0).filter(value.is_null()).height
    if bad:
        raise BuildError(f"{bad} {what} rows have a value that is not a number")
    return frame.with_columns(value.fill_null(0.0).alias("value"))


def rp9_codes(amendments: pl.DataFrame) -> tuple[pl.DataFrame, dict[str, Any]]:
    """The RP9 amendment codes (`amendment`, `budget_year`) of `EmendasParlamentares.csv`.

    A code counts when it is a number, its normalised type is `EMENDA DE RELATOR` and its
    `Ano da Emenda` is in `RP9_BUDGET_YEARS`. Stops if a budget year has no code or an RP9 row
    has no four-digit year. Counts: codes per budget year, those with CGU's rapporteur-general
    author code, and rapporteur codes of other years.
    """
    frame = ap.with_norm(amendments, "type", "type_norm").with_columns(
        pl.col("amendment").str.strip_chars(), pl.col("year").str.strip_chars()
    )
    rapporteur = frame.filter(
        (pl.col("type_norm") == RP9_TYPE) & pl.col("amendment").str.contains(ap.AMENDMENT_CODE)
    )
    bad = rapporteur.filter(~pl.col("year").str.contains(r"^\d{4}$").fill_null(False)).height
    if bad:
        raise BuildError(
            f"{bad} rapporteur amendment rows have an Ano da Emenda that is not a year"
        )
    rapporteur = rapporteur.with_columns(pl.col("year").cast(pl.Int64))
    rp9 = rapporteur.filter(pl.col("year").is_in(RP9_BUDGET_YEARS))
    codes = rp9.select("amendment", pl.col("year").alias("budget_year")).unique()
    if codes["amendment"].is_duplicated().any():
        raise BuildError("an RP9 amendment code has two budget years")
    per_year = {y: codes.filter(pl.col("budget_year") == y).height for y in RP9_BUDGET_YEARS}
    missing = [y for y, n in per_year.items() if n == 0]
    if missing:
        raise BuildError(f"no RP9 amendment code for budget years {missing}")
    author = rp9.filter(pl.col("author_code").fill_null("").str.strip_chars() == AUTHOR_CODE)
    return codes.sort("amendment"), {
        "codes": per_year,
        "codes_author_8100": author.select("amendment").n_unique(),
        "other_rapporteur_codes": rapporteur.filter(~pl.col("year").is_in(RP9_BUDGET_YEARS))
        .select("amendment")
        .n_unique(),
    }


def rp9_payments(
    raw: pl.DataFrame, codes: pl.DataFrame, *, max_mismatch: float = MAX_TYPE_MISMATCH
) -> tuple[pl.DataFrame, dict[str, Any]]:
    """The payment rows of the RP9 codes: `ym` (YYYYMM), `gov`, `value`, `uf`, `muni`.

    `gov`: the normalised `Natureza Jurídica` is `MUNICIPIO` or ends in `MUNICIPAL` (the town
    government and its funds, agencies and foundations). Stops on a month in no accepted
    format, a value that is not a number, more than `max_mismatch` of the rows whose own type
    is not the rapporteur's, or a last payment month before `MIN_LAST_MONTH`.
    """
    rows = raw.with_columns(pl.col("amendment").str.strip_chars()).join(
        codes.select("amendment"), on="amendment", how="inner"
    )
    rows = ap.with_norm(rows, "type", "type_norm")
    mismatch = rows.filter(pl.col("type_norm") != RP9_TYPE).height
    if rows.height and mismatch > max_mismatch * rows.height:
        raise BuildError(f"{mismatch} of {rows.height} RP9 payment rows have another type")
    text = pl.col("ym").str.strip_chars()
    year, month = ap._month_parts(text)
    rows = rows.with_columns(
        (year * 100 + month).alias("ym_int"),
        (text.is_null() | (text == "")).alias("no_month"),
        month.is_between(1, 12).fill_null(False).alias("ok"),
    )
    bad = rows.filter(~pl.col("no_month") & ~pl.col("ok")).height
    if bad:
        raise BuildError(f"{bad} RP9 payment rows have an Ano/Mês in no accepted format")
    no_month = int(rows["no_month"].sum())
    rows = rows.filter(~pl.col("no_month")).drop("ym", "ok", "no_month").rename({"ym_int": "ym"})
    if rows.height == 0 or int(rows.select(pl.col("ym").max()).item()) < MIN_LAST_MONTH:
        raise BuildError(f"the RP9 payments end before {MIN_LAST_MONTH}")
    rows = _values(rows, "RP9 payment")
    rows = ap.with_norm(rows, "natureza", "natureza_norm").with_columns(
        (
            (pl.col("natureza_norm") == "MUNICIPIO")
            | pl.col("natureza_norm").str.ends_with("MUNICIPAL")
        ).alias("gov")
    )
    by_year = (
        rows.with_columns((pl.col("ym") // 100).alias("y"))
        .group_by("y")
        .agg(pl.len().alias("rows"), pl.col("value").sum().alias("value"))
    )
    stats = {
        "rows": rows.height,
        "type_mismatch": mismatch,
        "no_month": no_month,
        "first": int(rows.select(pl.col("ym").min()).item()),
        "last": int(rows.select(pl.col("ym").max()).item()),
        "outside_years": {
            int(y): (int(n), float(v))
            for y, n, v in by_year.sort("y").iter_rows()
            if int(y) not in YEARS
        },
    }
    kept = rows.filter((pl.col("ym") // 100).is_in(YEARS))
    return kept.select("ym", "gov", "value", "uf", "muni"), stats


PLACE = r"^(.+) - ([A-Z]{2})$"  # `Localidade do gasto` of a municipality: `NAME - UF`


def rp9_agreements(raw: pl.DataFrame, codes: pl.DataFrame) -> tuple[pl.DataFrame, dict[str, Any]]:
    """The agreements funded by RP9 codes, one row per `Número Convênio`: `ym` of the
    publication date (DD/MM/YYYY), `value`, and `muni`/`uf` from `Localidade do gasto`
    (`NAME - UF`; national, state and multiple places name no municipality).

    An agreement listed under several RP9 codes is counted once (its first row by place).
    Stops on a date in another format or a value that is not a number.
    """
    rows = raw.with_columns(pl.col("amendment").str.strip_chars()).join(
        codes.select("amendment"), on="amendment", how="inner"
    )
    date = pl.col("date").str.strip_chars()
    bad = rows.filter(~date.str.contains(r"^\d{2}/\d{2}/\d{4}$").fill_null(False)).height
    if bad:
        raise BuildError(f"{bad} RP9 agreement rows have a publication date in another format")
    rows = _values(rows, "RP9 agreement")
    n_rows = rows.height
    rows = (
        rows.with_columns(pl.col("number").str.strip_chars())
        .sort("number", "place")
        .unique("number", keep="first", maintain_order=True)
    )
    place = pl.col("place").fill_null("").str.strip_chars()
    rows = rows.with_columns(
        (date.str.slice(6, 4).cast(pl.Int64) * 100 + date.str.slice(3, 2).cast(pl.Int64)).alias(
            "ym"
        ),
        place.str.extract(PLACE, 1).fill_null("").alias("muni"),
        place.str.extract(PLACE, 2).fill_null("").alias("uf"),
    )
    by_year = rows.group_by(pl.col("ym") // 100).agg(pl.len(), pl.col("value").sum())
    stats = {
        "rows": n_rows,
        "agreements": rows.height,
        "listed_twice": n_rows - rows.height,
        "outside_years": {
            int(y): (int(n), float(v))
            for y, n, v in by_year.sort("ym").iter_rows()
            if int(y) not in YEARS
        },
    }
    kept = rows.filter((pl.col("ym") // 100).is_in(YEARS))
    return kept.select("ym", "value", "uf", "muni"), stats


# --- The table


def _sums(rows: pl.DataFrame, prefix: str, count: str) -> pl.DataFrame:
    jan_sep = (pl.col("ym") % 100) <= LAST_JAN_SEP_MONTH
    return (
        rows.filter(pl.col("cd_ibge").is_not_null())
        .with_columns((pl.col("ym") // 100).alias("year"))
        .group_by("cd_ibge", "year")
        .agg(
            pl.col("value").sum().alias(prefix),
            pl.col("value").filter(jan_sep).sum().alias(f"{prefix}_jan_sep"),
            pl.len().cast(pl.Int64).alias(count),
        )
    )


def town_year(
    paid: pl.DataFrame,
    agreed: pl.DataFrame,
    munis: pl.DataFrame,
    population: pl.DataFrame,
) -> tuple[pl.DataFrame, dict[str, int]]:
    """Every municipality of `munis` in every year of `YEARS`, with its sums (0 where none) and
    the population. A sum below 0 (refunds) is set to 0 and counted per column (both halves).
    Per-head columns are null where the population is null or 0."""
    grid = munis.select("cd_ibge", "uf").join(
        pl.DataFrame({"year": list(YEARS)}, schema={"year": pl.Int64}), how="cross"
    )
    parts = [
        _sums(paid.filter(pl.col("gov")), "rp9_gov_paid", "n_pay_gov"),
        _sums(paid, "rp9_all_paid", "n_pay_all"),
        _sums(agreed, "rp9_agreed", "n_agreements"),
    ]
    table = grid
    for part in parts:
        table = table.join(part, on=["cd_ibge", "year"], how="left")
    table = table.join(population, on=["cd_ibge", "year"], how="left").with_columns(
        *[pl.col(c).fill_null(0.0) for c in SUMS],
        *[pl.col(c).fill_null(0) for c in ("n_pay_gov", "n_pay_all", "n_agreements")],
    )
    floored = {c: table.filter(pl.col(c) < 0).height for c in SUMS}
    table = table.with_columns(pl.col(c).clip(lower_bound=0.0) for c in SUMS)
    pop = pl.col("population")
    table = table.with_columns(
        pl.when(pop > 0).then(pl.col(src) / pop).otherwise(None).alias(name)
        for name, src in PER_HEAD.items()
    )
    table = table.select([pl.col(n).cast(t) for n, t in SCHEMA.items()])
    return table.sort("cd_ibge", "year"), floored


def check_table(
    table: pl.DataFrame, towns: int, *, max_missing_population: float = MAX_MISSING_POPULATION
) -> None:
    """Every stop condition on the table (both halves). Counts only."""
    if table.select(pl.struct("cd_ibge", "year").is_duplicated().any()).item():
        raise BuildError("a (cd_ibge, year) appears twice")
    if table.height != towns * len(YEARS):
        raise BuildError(f"{table.height} rows, not {towns} x {len(YEARS)}")
    for column in (*SUMS, *PER_HEAD):
        if table.filter(pl.col(column) < 0).height:
            raise BuildError(f"{column} is below 0 somewhere")
    for base in ("rp9_gov_paid", "rp9_all_paid", "rp9_agreed"):
        if table.filter(pl.col(f"{base}_jan_sep") > pl.col(base) + TOLERANCE).height:
            raise BuildError(f"{base}_jan_sep exceeds {base} somewhere")
    for year in YEARS:
        rows = table.filter(pl.col("year") == year)
        missing = rows.filter(pl.col("population").is_null()).height
        if missing > max_missing_population * rows.height:
            raise BuildError(f"{year}: {missing} of {rows.height} municipalities lack a population")


def coverage_notes(name: str, located: pl.DataFrame, extra: pl.Expr | None = None) -> list[str]:
    """Per year: rows, value (BRL), the value matched to a municipality and its share, and the
    value of rows in the Federal District (`DF`: federal bodies, banks, Caixa)."""
    rows = located.with_columns((pl.col("ym") // 100).alias("year"))
    aggs = [
        pl.len().alias("rows"),
        pl.col("value").sum().alias("value"),
        pl.col("value").filter(pl.col("cd_ibge").is_not_null()).sum().alias("matched"),
        pl.col("value").filter(pl.col("recipient_uf") == "DF").sum().alias("df"),
    ]
    if extra is not None:
        aggs.append(pl.col("value").filter(extra).sum().alias("gov"))
    out = []
    for r in rows.group_by("year").agg(aggs).sort("year").iter_rows(named=True):
        share = r["matched"] / r["value"] if r["value"] else 0.0
        line = (
            f"{name}_{r['year']}: rows={r['rows']}, value_brl={r['value']:.2f}, "
            f"matched_brl={r['matched']:.2f}, matched_share={share:.4f}, df_brl={r['df']:.2f}"
        )
        if extra is not None:
            line += f", gov_brl={r['gov']:.2f}"
        out.append(line)
    return out


def build(
    store: Store,
    cgu_manifest: dict[str, Any],
    municipalities_manifest: dict[str, Any],
    population_manifest: dict[str, Any],
    *,
    derived_root: str,
    sealed_root: str,
    tmp_dir: Path,
    max_unmatched: float = ap.MAX_UNMATCHED_RECIPIENTS,
    code_commit: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build the town-year table, per half; return the manifest. The caller writes it when
    `status` is `created`. The sealed folder is never listed or read. Nothing is uploaded
    unless every check has passed."""
    explore, split_shas = read_lists(store)
    explore_ids = sorted(explore)
    cgu_entry = _file(cgu_manifest, "/EmendasParlamentares.zip")
    muni_entry = _file(municipalities_manifest, "/municipalities.parquet")
    pop_entry = _file(population_manifest, "/ibge_population_annual.parquet")
    hashed = input_hash([cgu_entry, muni_entry, pop_entry], split_shas)
    derived_prefix, sealed_prefix = f"{derived_root}{hashed}/", f"{sealed_root}{hashed}/"
    if store.exists(derived_prefix + MANIFEST_NAME):
        existing = json.loads(store.read_bytes(derived_prefix + MANIFEST_NAME))
        existing["status"] = "unchanged"
        return existing

    tmp_dir.mkdir(parents=True, exist_ok=True)
    munis = _fetch_frame(store, muni_entry, tmp_dir, MUNICIPALITY_COLUMNS)
    population = _fetch_frame(store, pop_entry, tmp_dir, POPULATION_COLUMNS).select(
        pl.col("id_municipio").cast(pl.Utf8).str.zfill(7).alias("cd_ibge"),
        pl.col("ano").cast(pl.Int64).alias("year"),
        pl.col("populacao").cast(pl.Int64).alias("population"),
    )
    if population.select(pl.struct("cd_ibge", "year").is_duplicated().any()).item():
        raise BuildError("population: a (municipality, year) appears twice")
    cgu_path = _fetch(store, cgu_entry, tmp_dir)
    try:
        amendments = _read_member(cgu_path, ap.AMENDMENTS_MEMBER, AMENDMENT_COLUMNS)
        payments_raw = _read_member(cgu_path, PAYMENT_MEMBER, PAYMENT_COLUMNS)
        agreements_raw = _read_member(cgu_path, AGREEMENT_MEMBER, AGREEMENT_COLUMNS)
    finally:
        cgu_path.unlink(missing_ok=True)

    codes, code_stats = rp9_codes(amendments)
    paid, pay_stats = rp9_payments(payments_raw, codes)
    agreed, agr_stats = rp9_agreements(agreements_raw, codes)
    del amendments, payments_raw, agreements_raw
    paid_m, paid_dropped = ap.match_recipients(paid, munis, max_unmatched=max_unmatched)
    agreed_m, agreed_dropped = ap.match_recipients(agreed, munis, max_unmatched=max_unmatched)
    table, floored = town_year(paid_m, agreed_m, munis, population)
    check_table(table, munis.height)

    half = table.filter(pl.col("cd_ibge").is_in(explore_ids))
    towns_with = half.group_by("cd_ibge").agg(
        (pl.col("rp9_gov_paid") > 0).any().alias("gov"),
        (pl.col("rp9_all_paid") > 0).any().alias("all"),
        (pl.col("rp9_agreed") > 0).any().alias("agreed"),
    )
    notes = [
        f"budget_years={RP9_BUDGET_YEARS}, years={YEARS[0]}-{YEARS[-1]}, towns={munis.height}",
        "rp9_codes="
        + ap._years(code_stats["codes"])
        + f", codes_author_8100={code_stats['codes_author_8100']}"
        f", other_rapporteur_codes={code_stats['other_rapporteur_codes']}",
        f"rp9_payment_rows={pay_stats['rows']}, type_mismatch={pay_stats['type_mismatch']}, "
        f"no_month={pay_stats['no_month']}, first={ap._month(pay_stats['first'])}, "
        f"last={ap._month(pay_stats['last'])}",
        "rp9_payments_outside_years="
        + (
            ",".join(f"{y}:{n}/{v:.2f}" for y, (n, v) in pay_stats["outside_years"].items())
            or "none"
        ),  # fmt: skip
        f"rp9_agreement_rows={agr_stats['rows']}, agreements={agr_stats['agreements']}, "
        f"listed_twice={agr_stats['listed_twice']}",
        "rp9_agreements_outside_years="
        + (
            ",".join(f"{y}:{n}/{v:.2f}" for y, (n, v) in agr_stats["outside_years"].items())
            or "none"
        ),  # fmt: skip
        *coverage_notes("paid", paid_m, pl.col("gov")),
        *coverage_notes("agreed", agreed_m),
        f"paid_dropped_no_municipality={ap._years(paid_dropped['no_municipality'])}",
        f"paid_dropped_unmatched={ap._years(paid_dropped['unmatched'])}",
        f"agreed_dropped_no_municipality={ap._years(agreed_dropped['no_municipality'])}",
        f"agreed_dropped_unmatched={ap._years(agreed_dropped['unmatched'])}",
        "floored_to_zero=" + ",".join(f"{c}:{n}" for c, n in floored.items()),
        f"exploration_half: rows={half.height}, towns={towns_with.height}, "
        f"towns_with_gov_paid={int(towns_with['gov'].sum())}, "
        f"towns_with_all_paid={int(towns_with['all'].sum())}, "
        f"towns_with_agreed={int(towns_with['agreed'].sum())}, "
        f"rows_without_population={half.filter(pl.col('population').is_null()).height}",
    ]
    notes.extend(
        line.replace("top_unmatched_recipients", "paid_top_unmatched")
        for line in ap.placeholder_notes(paid_dropped)
        if line.startswith("top_unmatched")
    )

    derived_dir, sealed_dir = tmp_dir / "derived", tmp_dir / "sealed"
    derived_dir.mkdir(exist_ok=True)
    sealed_dir.mkdir(exist_ok=True)
    is_explore = table["cd_ibge"].is_in(explore_ids)
    sealed_file, derived_file = sealed_dir / OUTPUT, derived_dir / OUTPUT
    table.filter(~is_explore).write_parquet(sealed_file, compression="zstd", statistics=False)
    table.filter(is_explore).write_parquet(derived_file, compression="zstd", statistics=False)

    # Every check has passed. Sealed first; the manifest is the caller's last step.
    sealed_files = [_upload(store, sealed_prefix + OUTPUT, sealed_file)]
    files = [_upload(store, derived_prefix + OUTPUT, derived_file)]
    manifest = build_manifest(
        dataset=DATASET,
        stage="build",
        status="created",
        gcs_prefix=derived_prefix,
        files=files,
        inputs=[
            m["gcs_prefix"] + MANIFEST_NAME
            for m in (cgu_manifest, municipalities_manifest, population_manifest)
        ],
        notes="; ".join(notes),
        code_commit=code_commit,
        created_at=created_at,
    )
    manifest["sealed_files"] = sealed_files
    return manifest
