"""When Pix lands: amendment payments and procurement-mode commitments per town and month
(idea 0049, campaign 0047, step s3).

Contract of the output: data/contracts/pix_landing_panel.md. Decisions 0001 and 0011 (the nine
states are outside the Legal Amazon, so both exploration lists apply).

For the exploration-half towns of nine states it writes, per town and month:

- the individual-amendment reais paid to the town government, Pix and tied apart (CGU,
  `amendments_panel`'s payment rules and `rp9_panel`'s town-government rule);
- the reais committed by procurement-mode class: waiver (W), competitive (C) and other (O)
  (the acquire `mides_mode_monthly`);
- each town's 2015-2019 waiver mix, the label table and the state x year totals by class.

Exploration-half rows only: a row of any other town is never written anywhere, and the build
creates no sealed folder. Nothing here estimates anything or compares months.

`Código do Favorecido`, `Favorecido`, `Código do Autor da Emenda` and `Nome do Autor da
Emenda` are never read. No name, CPF, CNPJ, author or recipient code is written to a column,
a note or an exception message.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import polars as pl

from terrain import explore as terrain_explore
from terrain import parties, showtext
from terrain.builds import amendments_panel as ap
from terrain.builds import cell_outcomes, place_outcomes
from terrain.builds import polling_place_tenure as tenure
from terrain.builds.amendments_panel import _fetch_frame, _read_member
from terrain.builds.cell_outcomes import _upload
from terrain.builds.place_outcomes import read_lists
from terrain.builds.polling_place_tenure import BuildError, _fetch, _file
from terrain.manifest import MANIFEST_NAME, build_manifest, content_hash
from terrain.profile import write_profile
from terrain.storage import Store

__all__ = ["BuildError", "both_words", "build", "mode_class"]

DATASET = "pix_landing_panel"
STATES = ("CE", "MG", "PB", "PE", "PR", "RJ", "RS", "SC", "SP")
PAY_FIRST, PAY_LAST = 201501, 202606  # 138 months
COMMIT_FIRST, COMMIT_LAST = 201501, 202512  # 132 months
MIX_YEARS = (2015, 2016, 2017, 2018, 2019)
POPULATION_LAST_YEAR = 2025  # the population file ends here; later months use this year
YEARS = tuple(range(2015, 2026))  # years of the commitments and the population checks
WAIVER_WORDS = ("DISPENSA", "INEXIG")
COMPETITIVE_WORDS = (
    "PREGAO",
    "CONCORRENCIA",
    "TOMADA",
    "CONVITE",
    "CONCURSO",
    "LEILAO",
    "REGIME DIFERENCIADO",
)
RDC = re.compile(r"\bRDC\b")
RDC_PATTERN = r"\bRDC\b"
MAX_LABELS_PER_STATE = 300
MAX_BAD_KEY = 0.01
MAX_MISSING_POPULATION = 0.01
MANY_LABELS = "MANY LABELS"
CODE_LENGTH = 7
CLASSES = ("W", "C", "O")

MODE_FILE = "/mides_mode_monthly.parquet"
CGU_FILE = "/EmendasParlamentares.zip"
MUNICIPALITIES_FILE = "/municipalities.parquet"
POPULATION_FILE = "/ibge_population_annual.parquet"
PAYMENT_MEMBER = "emendasparlamentares_porfavorecido.csv"
PAYMENT_COLUMNS = {
    "type": "Tipo de Emenda",
    "ym": "Ano/Mês",
    "natureza": "Natureza Jurídica",
    "uf": "UF Favorecido",
    "muni": "Município Favorecido",
    "value": "Valor Recebido",
}
MODE_TYPES: dict[str, Any] = {
    "ano": pl.Int64,
    "mes": pl.Int64,
    "sigla_uf": pl.Utf8,
    "id_municipio": pl.Utf8,
    "modalidade_licitacao": pl.Utf8,
    "n_empenhos": pl.Int64,
    "sum_valor_final": pl.Float64,
}
MUNICIPALITY_COLUMNS = ("cd_ibge", "uf", "name_ibge")
POPULATION_COLUMNS = ("ano", "id_municipio", "populacao")

PAYMENTS_SCHEMA: dict[str, Any] = {
    "cd_ibge": pl.Utf8,
    "uf": pl.Utf8,
    "ym": pl.Int64,
    "year": pl.Int64,
    "month": pl.Int64,
    "population": pl.Int64,
    "pix": pl.Float64,
    "tied": pl.Float64,
    "n_pay_pix": pl.Int64,
    "n_pay_tied": pl.Int64,
    "pix_pc": pl.Float64,
    "tied_pc": pl.Float64,
}
COMMITMENTS_SCHEMA: dict[str, Any] = {
    "cd_ibge": pl.Utf8,
    "uf": pl.Utf8,
    "ym": pl.Int64,
    "year": pl.Int64,
    "month": pl.Int64,
    "population": pl.Int64,
    "n_all": pl.Int64,
    "v_all": pl.Float64,
    "w": pl.Float64,
    "c": pl.Float64,
    "o": pl.Float64,
    "n_w": pl.Int64,
    "n_c": pl.Int64,
    "n_o": pl.Int64,
    "w_pc": pl.Float64,
    "c_pc": pl.Float64,
    "o_pc": pl.Float64,
    "all_pc": pl.Float64,
}
TOWNS_SCHEMA: dict[str, Any] = {
    "cd_ibge": pl.Utf8,
    "uf": pl.Utf8,
    "w_1519": pl.Float64,
    "c_1519": pl.Float64,
    "omega": pl.Float64,
    "omega_from": pl.Utf8,
}
LABELS_SCHEMA: dict[str, Any] = {
    "uf": pl.Utf8,
    "label": pl.Utf8,
    "mode_class": pl.Utf8,
    "both_words": pl.Boolean,
    "n_empenhos": pl.Int64,
    "town_months": pl.Int64,
    "first_year": pl.Int64,
    "last_year": pl.Int64,
}
STATE_YEAR_SCHEMA: dict[str, Any] = {
    "uf": pl.Utf8,
    "year": pl.Int64,
    "towns": pl.Int64,
    "town_months": pl.Int64,
    "v_w": pl.Float64,
    "v_c": pl.Float64,
    "v_o": pl.Float64,
    "n_w": pl.Int64,
    "n_c": pl.Int64,
    "n_o": pl.Int64,
}
OUTPUTS: dict[str, dict[str, Any]] = {
    "payments.parquet": PAYMENTS_SCHEMA,
    "commitments.parquet": COMMITMENTS_SCHEMA,
    "towns.parquet": TOWNS_SCHEMA,
    "labels.parquet": LABELS_SCHEMA,
    "state_year.parquet": STATE_YEAR_SCHEMA,
}

# Every module whose code decides what this build writes: this file, `amendments_panel` (the
# CGU member reader, month parser, recipient match) with the modules it imports, `showtext`
# (the label's normal form), and the helpers taken from other builds.
CODE_MODULES = (
    Path(__file__),
    Path(ap.__file__),
    Path(showtext.__file__),
    Path(parties.__file__),
    Path(terrain_explore.__file__),
    Path(place_outcomes.__file__),
    Path(cell_outcomes.__file__),
    Path(tenure.__file__),
)


def code_sources(modules: tuple[Path, ...] | None = None) -> list[str]:
    return [
        m.read_text(encoding="utf-8") for m in sorted(CODE_MODULES if modules is None else modules)
    ]


def input_hash(
    files: list[dict[str, Any]], split_shas: list[str], code: list[str] | None = None
) -> str:
    shas = ",".join(sorted(f["sha256"] for f in files))
    spec = (
        f"states={STATES};pay={PAY_FIRST}-{PAY_LAST};commit={COMMIT_FIRST}-{COMMIT_LAST};"
        f"mix={MIX_YEARS};waiver={WAIVER_WORDS};competitive={COMPETITIVE_WORDS};rdc={RDC_PATTERN};"
        f"max_labels={MAX_LABELS_PER_STATE};max_bad_key={MAX_BAD_KEY};"
        f"max_missing_population={MAX_MISSING_POPULATION}"
    )
    sources = code_sources() if code is None else code
    return content_hash(shas, ",".join(split_shas), spec, *sources)


# --- The mode class


def _has_waiver(text: str) -> bool:
    return any(word in text for word in WAIVER_WORDS)


def _has_competitive(text: str) -> bool:
    return any(word in text for word in COMPETITIVE_WORDS) or RDC.search(text) is not None


def both_words(label: str | None) -> bool:
    """True when the label holds a waiver word and a competitive word (it is W)."""
    text = showtext.normalise(label or "")
    return _has_waiver(text) and _has_competitive(text)


def mode_class(label: str | None) -> str:
    """`W` (waiver word), else `C` (competitive word or the whole word RDC), else `O`.

    The label is normalised first (`terrain.showtext.normalise`); "" stays "".
    """
    text = showtext.normalise(label or "")
    if _has_waiver(text):
        return "W"
    if _has_competitive(text):
        return "C"
    return "O"


# --- Reading


def months(first: int, last: int) -> list[int]:
    """Every month YYYYMM from `first` to `last`, inclusive."""
    return [
        y * 100 + m
        for y in range(first // 100, last // 100 + 1)
        for m in range(1, 13)
        if first <= y * 100 + m <= last
    ]


PAY_MONTHS = months(PAY_FIRST, PAY_LAST)
COMMIT_MONTHS = months(COMMIT_FIRST, COMMIT_LAST)


def read_modes(path: Path) -> pl.DataFrame:
    """The acquire's columns, typed. A missing column or a cell that does not cast stops."""
    schema = pl.read_parquet_schema(path)
    missing = [c for c in MODE_TYPES if c not in schema]
    if missing:
        raise BuildError(f"{path.name} lacks {len(missing)} columns the build needs")
    frame = pl.read_parquet(path, columns=list(MODE_TYPES))
    try:
        frame = frame.select([pl.col(c).cast(t) for c, t in MODE_TYPES.items()])
    except pl.exceptions.PolarsError as err:
        raise BuildError(f"{path.name}: a cell cannot be read as its type") from err
    for column in ("n_empenhos", "sum_valor_final"):
        nulls = frame[column].null_count()
        if nulls:
            raise BuildError(f"{path.name}: {nulls} rows have no {column}")
    return frame.with_columns(pl.col("modalidade_licitacao").fill_null(""))


def _profile(check: str, counts: dict[tuple[str, str], int]) -> None:
    if counts:
        write_profile(check, counts)


def _year_period(year: pl.Expr) -> pl.Expr:
    return (
        pl.when(year.is_between(YEARS[0], YEARS[-1]))
        .then(year.cast(pl.Utf8))
        .otherwise(pl.lit("all"))
    )


def _state_counts(frame: pl.DataFrame) -> dict[str, int]:
    out: dict[str, int] = {}
    for uf, n in frame.group_by(pl.col("sigla_uf").fill_null("??")).len().iter_rows():
        out[str(uf)] = int(n)
    return dict(sorted(out.items()))


# --- Commitments


def check_keys(modes: pl.DataFrame) -> tuple[pl.DataFrame, dict[str, int], dict[str, int]]:
    """Add `ym`; drop rows with a bad key. Returns the good rows, rows and bad rows per state.

    A bad key: null `ano` or `mes`, `mes` outside 1-12, or an `id_municipio` that is not 7
    digits. Above `MAX_BAD_KEY` of a state's rows, or a key (`ano`, `mes`, `sigla_uf`,
    `id_municipio`, label) twice, the build stops (profile `pix_landing_key`).
    """
    bad_expr = (
        pl.col("ano").is_null()
        | pl.col("mes").is_null()
        | ~pl.col("mes").is_between(1, 12)
        | ~pl.col("id_municipio").str.contains(rf"^\d{{{CODE_LENGTH}}}$")
    ).fill_null(True)
    dup_expr = pl.struct(
        "ano", "mes", "sigla_uf", "id_municipio", "modalidade_licitacao"
    ).is_duplicated()
    frame = modes.with_columns(
        (pl.col("ano") * 100 + pl.col("mes")).alias("ym"),
        bad_expr.alias("_bad"),
        dup_expr.alias("_dup"),
    )
    rows = _state_counts(frame)
    bad = _state_counts(frame.filter(pl.col("_bad")))
    over = {uf: n for uf, n in bad.items() if n > MAX_BAD_KEY * rows[uf]}
    duplicates = int(frame["_dup"].sum())
    if over or duplicates:
        grouped = frame.group_by(
            _year_period(pl.col("ano")).alias("period"),
            pl.when(pl.col("_dup"))
            .then(pl.lit("duplicate"))
            .when(pl.col("_bad"))
            .then(pl.lit("out_of_range"))
            .otherwise(pl.lit("ok"))
            .alias("category"),
        ).len()
        _profile(
            "pix_landing_key",
            {(str(p), str(c)): int(n) for p, c, n in grouped.iter_rows()},
        )
        found = ", ".join(f"{uf}: {n} of {rows[uf]}" for uf, n in sorted(over.items()))
        raise BuildError(
            f"acquire rows with a bad key above {MAX_BAD_KEY:.0%} of a state's rows ({found}); "
            f"rows with a key twice: {duplicates}"
        )
    return frame.filter(~pl.col("_bad")).drop("_bad", "_dup"), rows, bad


def classify_labels(rows: pl.DataFrame) -> pl.DataFrame:
    """Add `label` (normalised), `mode_class` and `both_words` to the acquire rows."""
    raw = rows["modalidade_licitacao"].unique().to_list()
    lookup = pl.DataFrame(
        {
            "modalidade_licitacao": raw,
            "label": [showtext.normalise(r or "") for r in raw],
            "mode_class": [mode_class(r) for r in raw],
            "both_words": [both_words(r) for r in raw],
        },
        schema={
            "modalidade_licitacao": pl.Utf8,
            "label": pl.Utf8,
            "mode_class": pl.Utf8,
            "both_words": pl.Boolean,
        },
    )
    return rows.join(lookup, on="modalidade_licitacao", how="left")


def commitment_rows(
    modes: pl.DataFrame, towns: pl.DataFrame, all_ids: frozenset[str]
) -> tuple[pl.DataFrame, dict[str, Any]]:
    """The acquire rows of the exploration towns, in `COMMIT_MONTHS`, classified.

    Returns the rows (`cd_ibge`, `uf`, `ym`, `label`, `mode_class`, `both_words`,
    `n_empenhos`, `sum_valor_final`) and counts per state: `rows`, `bad_key`, `outside_months`,
    `other_half` (the code is in `municipalities`, not among the towns) and `unknown_town`.
    """
    good, rows, bad = check_keys(modes)
    in_months = good.filter(pl.col("ym").is_between(COMMIT_FIRST, COMMIT_LAST))
    outside = _state_counts(good.filter(~pl.col("ym").is_between(COMMIT_FIRST, COMMIT_LAST)))
    town_ids = towns["cd_ibge"].to_list()
    is_town = pl.col("id_municipio").is_in(town_ids)
    is_known = pl.col("id_municipio").is_in(sorted(all_ids))
    other_half = _state_counts(in_months.filter(~is_town & is_known))
    unknown = _state_counts(in_months.filter(~is_town & ~is_known))
    kept = in_months.filter(is_town).join(
        towns.rename({"cd_ibge": "id_municipio"}), on="id_municipio", how="left"
    )
    kept = classify_labels(kept).with_columns(pl.col("id_municipio").alias("cd_ibge"))
    kept = kept.select(
        "cd_ibge",
        "uf",
        "ym",
        "label",
        "mode_class",
        "both_words",
        "n_empenhos",
        "sum_valor_final",
    )
    return kept, {
        "rows": rows,
        "bad_key": bad,
        "outside_months": outside,
        "other_half": other_half,
        "unknown_town": unknown,
    }


def commitments_table(rows: pl.DataFrame, population: pl.DataFrame) -> pl.DataFrame:
    """One row per reporting town-month (`n_all` > 0), with sums by class and per head."""
    value, count = pl.col("sum_valor_final"), pl.col("n_empenhos")

    def part(kind: str) -> tuple[pl.Expr, pl.Expr]:
        is_kind = pl.col("mode_class") == kind
        return value.filter(is_kind).sum(), count.filter(is_kind).sum()

    (w, n_w), (c, n_c), (o, n_o) = part("W"), part("C"), part("O")
    table = (
        rows.group_by("cd_ibge", "uf", "ym")
        .agg(
            count.sum().alias("n_all"),
            value.sum().alias("v_all"),
            w.alias("w"),
            c.alias("c"),
            o.alias("o"),
            n_w.alias("n_w"),
            n_c.alias("n_c"),
            n_o.alias("n_o"),
        )
        .filter(pl.col("n_all") > 0)
        .with_columns((pl.col("ym") // 100).alias("year"), (pl.col("ym") % 100).alias("month"))
        .join(
            population.rename({"year": "year_pop"}),
            left_on=["cd_ibge", "year"],
            right_on=["cd_ibge", "year_pop"],
            how="left",
        )
    )
    pop = pl.col("population")
    per_head = {"w_pc": "w", "c_pc": "c", "o_pc": "o", "all_pc": "v_all"}
    table = table.with_columns(
        pl.when(pop > 0).then(pl.col(src) / pop).otherwise(None).alias(name)
        for name, src in per_head.items()
    )
    return table.select([pl.col(n).cast(t) for n, t in COMMITMENTS_SCHEMA.items()]).sort(
        "cd_ibge", "ym"
    )


def towns_table(commitments: pl.DataFrame, town_list: pl.DataFrame) -> pl.DataFrame:
    """One row per town: the 2015-2019 sums of `w` and `c` and the waiver mix `omega`.

    The town's own `w / (w + c)` when both sums are at least 0 and their total is above 0
    (`omega_from` "town"); else the value-weighted mean of the state's towns that have one
    ("state"); else null ("none").
    """
    sums = (
        commitments.filter(pl.col("year").is_in(MIX_YEARS))
        .group_by("cd_ibge")
        .agg(pl.col("w").sum().alias("w_1519"), pl.col("c").sum().alias("c_1519"))
    )
    table = (
        town_list.join(sums, on="cd_ibge", how="left")
        .with_columns(pl.col("w_1519").fill_null(0.0), pl.col("c_1519").fill_null(0.0))
        .with_columns(
            (
                (pl.col("w_1519") >= 0)
                & (pl.col("c_1519") >= 0)
                & (pl.col("w_1519") + pl.col("c_1519") > 0)
            ).alias("_own")
        )
    )
    own = pl.col("_own")
    state = table.group_by("uf").agg(
        pl.col("w_1519").filter(own).sum().alias("_sw"),
        (pl.col("w_1519") + pl.col("c_1519")).filter(own).sum().alias("_st"),
        own.any().alias("_has"),
    )
    table = table.join(state, on="uf", how="left").with_columns(
        pl.when(own)
        .then(pl.col("w_1519") / (pl.col("w_1519") + pl.col("c_1519")))
        .when(pl.col("_has"))
        .then(pl.col("_sw") / pl.col("_st"))
        .otherwise(None)
        .alias("omega"),
        pl.when(own)
        .then(pl.lit("town"))
        .when(pl.col("_has"))
        .then(pl.lit("state"))
        .otherwise(pl.lit("none"))
        .alias("omega_from"),
    )
    return table.select([pl.col(n).cast(t) for n, t in TOWNS_SCHEMA.items()]).sort("cd_ibge")


def labels_table(rows: pl.DataFrame, commitments: pl.DataFrame) -> tuple[pl.DataFrame, list[str]]:
    """One row per state and distinct label of the rows of reporting town-months.

    A state with more than `MAX_LABELS_PER_STATE` labels gets one row per class instead
    (`MANY LABELS`). Counts only. Returns the table and the states collapsed.
    """
    reporting = commitments.select("cd_ibge", "ym")
    kept = rows.join(reporting, on=["cd_ibge", "ym"], how="inner")
    year = pl.col("ym") // 100
    per_label = kept.group_by("uf", "label").agg(
        pl.col("mode_class").first(),
        pl.col("both_words").first(),
        pl.col("n_empenhos").sum().alias("n_empenhos"),
        pl.struct("cd_ibge", "ym").n_unique().alias("town_months"),
        year.min().alias("first_year"),
        year.max().alias("last_year"),
    )
    sizes = per_label.group_by("uf").len()
    many = sorted(sizes.filter(pl.col("len") > MAX_LABELS_PER_STATE)["uf"].to_list())
    collapsed = (
        kept.filter(pl.col("uf").is_in(many))
        .group_by("uf", "mode_class")
        .agg(
            pl.lit(MANY_LABELS).alias("label"),
            pl.lit(False).alias("both_words"),
            pl.col("n_empenhos").sum().alias("n_empenhos"),
            pl.struct("cd_ibge", "ym").n_unique().alias("town_months"),
            year.min().alias("first_year"),
            year.max().alias("last_year"),
        )
    )
    columns = list(LABELS_SCHEMA)
    table = pl.concat(
        [per_label.filter(~pl.col("uf").is_in(many)).select(columns), collapsed.select(columns)]
    )
    table = table.select([pl.col(n).cast(t) for n, t in LABELS_SCHEMA.items()])
    return table.sort(["uf", "n_empenhos", "label"], descending=[False, True, False]), many


def state_year_table(commitments: pl.DataFrame) -> pl.DataFrame:
    """One row per state and year with at least one reporting town-month."""
    table = commitments.group_by("uf", "year").agg(
        pl.col("cd_ibge").n_unique().alias("towns"),
        pl.len().alias("town_months"),
        pl.col("w").sum().alias("v_w"),
        pl.col("c").sum().alias("v_c"),
        pl.col("o").sum().alias("v_o"),
        pl.col("n_w").sum().alias("n_w"),
        pl.col("n_c").sum().alias("n_c"),
        pl.col("n_o").sum().alias("n_o"),
    )
    return table.select([pl.col(n).cast(t) for n, t in STATE_YEAR_SCHEMA.items()]).sort(
        "uf", "year"
    )


# --- Payments


def gov_expr() -> pl.Expr:
    """The recipient is a town government: `Natureza Jurídica`, normalised, is `MUNICIPIO` or
    ends in `MUNICIPAL`."""
    natureza = pl.col("natureza_norm")
    return (natureza == "MUNICIPIO") | natureza.str.ends_with("MUNICIPAL")


def payment_rows(
    raw: pl.DataFrame, munis: pl.DataFrame, town_ids: list[str], *, max_unmatched: float
) -> tuple[pl.DataFrame, dict[str, Any]]:
    """The individual-amendment rows in `PAY_MONTHS` that went to a town government of one of
    the towns, with `cd_ibge`, `ym`, `pix`, `value`; and the notes' counts.

    Runs `ap.parse_payments`, `ap.check_payment_stats`, then `ap.match_recipients` (its 2%
    rule and counts unchanged).
    """
    individual, stats = ap.parse_payments(raw)
    ap.check_payment_stats(stats)
    inside = individual.filter(pl.col("ym").is_between(PAY_FIRST, PAY_LAST))
    pix_early = inside.filter(pl.col("pix") & (pl.col("ym") < ap.PIX_FROM)).height
    matched, dropped = ap.match_recipients(
        inside.select("ym", "value", "uf", "muni", "natureza", "pix"),
        munis,
        max_unmatched=max_unmatched,
    )
    located = ap.with_norm(matched, "natureza", "natureza_norm").filter(
        pl.col("cd_ibge").is_in(town_ids)
    )
    located = located.with_columns(gov_expr().alias("gov"))
    return located, {
        "rows": inside.height,
        "outside_months": individual.height - inside.height,
        "pix_before_2020": pix_early,
        "dropped": dropped,
    }


def payments_table(
    located: pl.DataFrame, town_list: pl.DataFrame, population: pl.DataFrame
) -> tuple[pl.DataFrame, dict[str, int]]:
    """Every town in every month of `PAY_MONTHS`, with `pix` and `tied` (0 where none).

    Only rows with `gov` count. A town-month sum below 0 (refunds) is set to 0 and counted
    per column. Months of 2026 use the 2025 population. Per head columns are null where the
    population is null or 0.
    """
    grid = town_list.join(pl.DataFrame({"ym": PAY_MONTHS}, schema={"ym": pl.Int64}), how="cross")
    gov = located.filter(pl.col("gov"))
    value, is_pix = pl.col("value"), pl.col("pix")
    sums = gov.group_by("cd_ibge", "ym").agg(
        value.filter(is_pix).sum().alias("pix"),
        value.filter(~is_pix).sum().alias("tied"),
        is_pix.sum().cast(pl.Int64).alias("n_pay_pix"),
        (~is_pix).sum().cast(pl.Int64).alias("n_pay_tied"),
    )
    table = (
        grid.join(sums, on=["cd_ibge", "ym"], how="left")
        .with_columns(
            pl.col("pix").fill_null(0.0),
            pl.col("tied").fill_null(0.0),
            pl.col("n_pay_pix").fill_null(0),
            pl.col("n_pay_tied").fill_null(0),
            (pl.col("ym") // 100).alias("year"),
            (pl.col("ym") % 100).alias("month"),
        )
        .with_columns(
            pl.min_horizontal(pl.col("year"), pl.lit(POPULATION_LAST_YEAR)).alias("year_pop")
        )
        .join(population.rename({"year": "year_pop"}), on=["cd_ibge", "year_pop"], how="left")
    )
    floored = {c: table.filter(pl.col(c) < 0).height for c in ("pix", "tied")}
    table = table.with_columns(pl.col(c).clip(lower_bound=0.0) for c in ("pix", "tied"))
    pop = pl.col("population")
    table = table.with_columns(
        pl.when(pop > 0).then(pl.col("pix") / pop).otherwise(None).alias("pix_pc"),
        pl.when(pop > 0).then(pl.col("tied") / pop).otherwise(None).alias("tied_pc"),
    )
    table = table.select([pl.col(n).cast(t) for n, t in PAYMENTS_SCHEMA.items()])
    return table.sort("cd_ibge", "ym"), floored


# --- Checks


def check_population(town_list: pl.DataFrame, population: pl.DataFrame) -> None:
    """In a year of `YEARS`, more than `MAX_MISSING_POPULATION` of the towns without a
    population stops the build (profile `pix_landing_population`)."""
    have = population.filter(pl.col("population").is_not_null())
    counts: dict[tuple[str, str], int] = {}
    failed = []
    total = town_list.height
    for year in YEARS:
        present = town_list.join(have.filter(pl.col("year") == year), on="cd_ibge", how="inner")
        missing = total - present.height
        counts[(str(year), "ok")] = present.height
        counts[(str(year), "empty")] = missing
        if missing > MAX_MISSING_POPULATION * total:
            failed.append(f"{year}: {missing} of {total}")
    if failed:
        _profile("pix_landing_population", {k: v for k, v in counts.items() if v or k[1] == "ok"})
        raise BuildError("towns without a population above 1%: " + ", ".join(failed))


def check_pix(payments: pl.DataFrame) -> None:
    """No town-month with `pix` above 0 in 2020-2025 stops the build."""
    if (
        payments.filter(
            (pl.col("year") >= 2020) & (pl.col("year") <= 2025) & (pl.col("pix") > 0)
        ).height
        == 0
    ):
        raise BuildError("no town-month has Pix money above 0 in 2020-2025")


def check_outputs(frames: dict[str, pl.DataFrame], town_ids: list[str], n_towns: int) -> None:
    """The contract's checks on the five outputs. Counts only."""
    for name, schema in OUTPUTS.items():
        frame = frames[name]
        if frame.columns != list(schema) or frame.schema != pl.Schema(schema):
            raise BuildError(f"{name}: the columns differ from the contract")
    for name in ("payments.parquet", "commitments.parquet"):
        if frames[name].select(pl.struct("cd_ibge", "ym").is_duplicated().any()).item():
            raise BuildError(f"{name}: a (cd_ibge, ym) appears twice")
    pay = frames["payments.parquet"]
    if pay.height != n_towns * len(PAY_MONTHS):
        raise BuildError(
            f"payments.parquet has {pay.height} rows, not {n_towns} x {len(PAY_MONTHS)}"
        )
    for name in ("payments.parquet", "commitments.parquet", "towns.parquet"):
        if frames[name].filter(~pl.col("cd_ibge").is_in(town_ids)).height:
            raise BuildError(f"{name}: a town outside the exploration towns")
    for column in ("pix", "tied"):
        if pay.filter(pl.col(column) < 0).height:
            raise BuildError(f"payments.parquet: {column} is below 0 somewhere")
    if frames["labels.parquet"].filter(~pl.col("mode_class").is_in(CLASSES)).height:
        raise BuildError("labels.parquet: a mode_class other than W, C, O")
    omega = frames["towns.parquet"]["omega"]
    if omega.filter((omega < 0) | (omega > 1)).len():
        raise BuildError("towns.parquet: an omega outside 0 to 1")


# --- Notes


def _by_year(counts: dict[int, Any], fmt: str = "") -> str:
    return ap._years(counts, fmt)


def _payment_notes(located: pl.DataFrame) -> list[str]:
    """National sums per year of the nine states' exploration towns: town governments and any
    recipient, Pix and other apart. Reais per year only, none per town."""
    value = pl.col("value")
    pix, gov = pl.col("pix"), pl.col("gov")
    sums = (
        located.with_columns((pl.col("ym") // 100).alias("year"))
        .group_by("year")
        .agg(
            value.filter(gov & pix).sum().alias("gov_pix"),
            value.filter(gov & ~pix).sum().alias("gov_other"),
            value.filter(pix).sum().alias("any_pix"),
            value.filter(~pix).sum().alias("any_other"),
            pl.len().alias("rows"),
        )
        .sort("year")
    )
    return [
        f"paid_{r['year']}: rows={r['rows']}, gov_pix_brl={r['gov_pix']:.2f}, "
        f"gov_other_brl={r['gov_other']:.2f}, any_pix_brl={r['any_pix']:.2f}, "
        f"any_other_brl={r['any_other']:.2f}"
        for r in sums.iter_rows(named=True)
    ]


def _commitment_notes(
    rows: pl.DataFrame, counts: dict[str, Any], commitments: pl.DataFrame, states: list[str]
) -> list[str]:
    notes = []
    labels = rows.group_by("uf").agg(pl.col("label").n_unique().alias("n"))
    distinct = {r["uf"]: int(r["n"]) for r in labels.iter_rows(named=True)}
    for uf in states:
        part = rows.filter(pl.col("uf") == uf)
        by_class = {
            r["mode_class"]: (int(r["rows"]), int(r["n"]))
            for r in part.group_by("mode_class")
            .agg(pl.len().alias("rows"), pl.col("n_empenhos").sum().alias("n"))
            .iter_rows(named=True)
        }
        classes = ", ".join(
            f"{k}_rows={by_class.get(k, (0, 0))[0]}, {k}_n_empenhos={by_class.get(k, (0, 0))[1]}"
            for k in CLASSES
        )
        reporting = {
            int(r["year"]): int(r["n"])
            for r in commitments.filter(pl.col("uf") == uf)
            .group_by("year")
            .agg(pl.len().alias("n"))
            .iter_rows(named=True)
        }
        notes.append(
            f"{uf}: acquire_rows={counts['rows'].get(uf, 0)}, "
            f"bad_key={counts['bad_key'].get(uf, 0)}, "
            f"outside_months={counts['outside_months'].get(uf, 0)}, "
            f"other_half={counts['other_half'].get(uf, 0)}, "
            f"unknown_town={counts['unknown_town'].get(uf, 0)}, "
            f"distinct_labels={distinct.get(uf, 0)}, {classes}, "
            f"both_words_rows={part.filter(pl.col('both_words')).height}, "
            f"reporting_town_months={_by_year(reporting)}"
        )
    return notes


def _omega_notes(towns: pl.DataFrame, states: list[str]) -> list[str]:
    notes = []
    for uf in states:
        part = towns.filter(pl.col("uf") == uf)
        by_from = {
            r["omega_from"]: int(r["n"])
            for r in part.group_by("omega_from").agg(pl.len().alias("n")).iter_rows(named=True)
        }
        notes.append(
            f"omega_{uf}: town={by_from.get('town', 0)}, state={by_from.get('state', 0)}, "
            f"none={by_from.get('none', 0)}"
        )
    return notes


# --- Build


def build(
    store: Store,
    mode_manifest: dict[str, Any],
    cgu_manifest: dict[str, Any],
    municipalities_manifest: dict[str, Any],
    population_manifest: dict[str, Any],
    *,
    derived_root: str,
    tmp_dir: Path,
    max_unmatched: float = ap.MAX_UNMATCHED_RECIPIENTS,
    code_commit: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build the five Parquet files into `<derived_root><hash>/`; return the manifest.

    The caller writes the manifest when `status` is `created`. Everything is built and checked
    locally; nothing is uploaded unless every check has passed, and no sealed folder is
    created or read.
    """
    explore, split_shas = read_lists(store)
    mode_entry = _file(mode_manifest, MODE_FILE)
    cgu_entry = _file(cgu_manifest, CGU_FILE)
    muni_entry = _file(municipalities_manifest, MUNICIPALITIES_FILE)
    pop_entry = _file(population_manifest, POPULATION_FILE)
    hashed = input_hash([mode_entry, cgu_entry, muni_entry, pop_entry], split_shas)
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
        munis.filter(pl.col("uf").is_in(STATES) & pl.col("cd_ibge").is_in(sorted(explore)))
        .select("cd_ibge", "uf")
        .sort("cd_ibge")
    )
    town_ids = town_list["cd_ibge"].to_list()
    if not town_ids:
        raise BuildError("no exploration town in the nine states")
    population = _fetch_frame(store, pop_entry, tmp_dir, POPULATION_COLUMNS).select(
        pl.col("id_municipio").cast(pl.Utf8).str.zfill(CODE_LENGTH).alias("cd_ibge"),
        pl.col("ano").cast(pl.Int64).alias("year"),
        pl.col("populacao").cast(pl.Int64).alias("population"),
    )
    if population.select(pl.struct("cd_ibge", "year").is_duplicated().any()).item():
        raise BuildError("population: a (municipality, year) appears twice")
    check_population(town_list, population)

    mode_path = _fetch(store, mode_entry, tmp_dir)
    try:
        modes = read_modes(mode_path)
    finally:
        mode_path.unlink(missing_ok=True)
    rows, counts = commitment_rows(modes, town_list, frozenset(munis["cd_ibge"].to_list()))
    del modes

    cgu_path = _fetch(store, cgu_entry, tmp_dir)
    try:
        raw = _read_member(cgu_path, PAYMENT_MEMBER, PAYMENT_COLUMNS)
    finally:
        cgu_path.unlink(missing_ok=True)
    located, pay_stats = payment_rows(raw, munis, town_ids, max_unmatched=max_unmatched)
    del raw

    payments, floored = payments_table(located, town_list, population)
    check_pix(payments)
    commitments = commitments_table(rows, population)
    towns = towns_table(commitments, town_list)
    labels, many = labels_table(rows, commitments)
    state_year = state_year_table(commitments)
    frames = {
        "payments.parquet": payments,
        "commitments.parquet": commitments,
        "towns.parquet": towns,
        "labels.parquet": labels,
        "state_year.parquet": state_year,
    }
    check_outputs(frames, town_ids, town_list.height)

    states = sorted(town_list["uf"].unique().to_list())
    per_state = town_list.group_by("uf").len().sort("uf")
    dropped = pay_stats["dropped"]
    notes = [
        f"states={','.join(STATES)}, pay_months={PAY_FIRST}-{PAY_LAST}, "
        f"commit_months={COMMIT_FIRST}-{COMMIT_LAST}, towns={town_list.height}",
        "towns_per_state=" + ",".join(f"{uf}:{n}" for uf, n in per_state.iter_rows()),
        f"payment_rows={pay_stats['rows']}, outside_months={pay_stats['outside_months']}, "
        f"pix_rows_before_2020-01={pay_stats['pix_before_2020']}",
        *_payment_notes(located),
        "floored_to_zero=" + ",".join(f"{c}:{n}" for c, n in floored.items()),
        f"dropped_no_municipality={_by_year(dropped['no_municipality'])}",
        f"dropped_unmatched={_by_year(dropped['unmatched'])}",
        *ap.placeholder_notes(dropped),
        *_commitment_notes(rows, counts, commitments, states),
        *_omega_notes(towns, states),
        "states_over_label_cap=" + (",".join(many) if many else "none"),
    ]

    out_dir = tmp_dir / "derived"
    out_dir.mkdir(exist_ok=True)
    local: list[Path] = []
    for name, frame in frames.items():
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
            for m in (mode_manifest, cgu_manifest, municipalities_manifest, population_manifest)
        ],
        notes="; ".join(notes),
        code_commit=code_commit,
        created_at=created_at,
    )
