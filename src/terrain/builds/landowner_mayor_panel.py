"""Landowners in office: mayoral races with a rural-landholder finalist and the ITR after them
(idea 0017, campaign 0019).

Contract of the output: data/contracts/landowner_mayor_panel.md. Decisions 0003, 0011 and 0017.

One row per two-finalist mayoral race of 2008, 2012, 2016, 2020 and 2024. The races are the
incumbency panel's (`mayor_incumbency_panel.mayor_year`, recomputed here with its code and
checked against its rows); each finalist's candidacy is found again by its `sq_candidato` to
read its rural-asset flags (`candidate_rural_assets`). Each race holds the landholder's vote
margin when exactly one finalist holds rural land or cattle (the main rule) and, the same, under
Caldeira, Moreira and Silva's rule; the municipality's farm area (Censo Agropecuário 2017);
and its ITR transfers (Tesouro files, `terrain.itr`): the year before the election, the mean of
the term's four years, a lagged stand-in for the power check, their logs per hectare and per
inhabitant, and the year the transfer doubled (the agreement under which the municipality
keeps all of the ITR).

Rows of exploration-half municipalities (both exploration lists) go to the derived folder;
every other row goes to a sealed folder that this build only creates in and never reads. No
CPF, título, name, asset text or `sq_candidato` is written to a column, a note or a message.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import polars as pl

from terrain import itr
from terrain.builds import amendments_panel as ap
from terrain.builds import mayor_finance_panel as fp
from terrain.builds import mayor_incumbency_panel as mpi
from terrain.builds.amendments_panel import _fetch_frame
from terrain.builds.cell_outcomes import _upload
from terrain.builds.place_outcomes import read_lists
from terrain.builds.polling_place_tenure import BuildError, _fetch, _file
from terrain.manifest import MANIFEST_NAME, build_manifest, content_hash
from terrain.profile import write_profile
from terrain.storage import Store

__all__ = ["BuildError", "build"]

DATASET = "landowner_mayor_panel"
ELECTIONS = (2008, 2012, 2016, 2020, 2024)
MAIN_CYCLES = (2012, 2016, 2020)  # the cycles of the main estimate (planner's decision B)
PANEL_ELECTIONS = (2004, 2008, 2012, 2016, 2020)  # the incumbency panel's elections
STEP = 4
NORTHEAST = frozenset({"MA", "PI", "CE", "RN", "PB", "PE", "AL", "SE", "BA"})
ITR_YEARS = (2007, 2025)  # every month of these years must be in the Tesouro files
MAX_UNMATCHED = 0.01  # share of the files' (UF, name) pairs without an IBGE code
LIST_UNMATCHED = 300  # unmatched names named in a stop, for review
MAX_MISSING_ASSETS = 0.01  # share of a year's finalists not in candidate_rural_assets
MIN_FARM_TOWNS = 5500  # municipalities with a numeric farm area in the Censo table
FARM_AREA, FARM_COUNT = "184", "183"  # SIDRA variables: area (hectares), establishments
TOLERANCE = 1e-9

# Reviewed (UF, normalised Tesouro name) -> IBGE code, for names that match neither the IBGE
# nor the TSE name: old names and spellings the Tesouro files still use, each checked against
# IBGE's municipality list (servicodados.ibge.gov.br, 2026-12-03) in the same state. From the
# notes of build runs 47221319953 (the first 10) and 47228581658 (the other 39). "renamed":
# the town has a new name and kept its code. For 12 of the 14 the code sits where the old name
# falls in IBGE's alphabetical numbering within the state; São Domingos (PB) and Alto Paraíso
# (PR) are 1990s towns, numbered in the state's later block next to their old names.
NAME_VARIANTS: dict[tuple[str, str], str] = {
    ("AL", "MAJOR IZIDORO"): "2704401",  # Major Isidoro
    ("BA", "LIVRAMENTO DO BRUMADO"): "2919504",  # Livramento de Nossa Senhora (renamed)
    ("BA", "MUQUEM DE SAO FRANCISCO"): "2922250",  # Muquém do São Francisco
    ("BA", "SANTA TERESINHA"): "2928505",  # Santa Terezinha
    ("CE", "ITAPAGE"): "2306306",  # Itapajé
    ("MA", "LAGOA DOS RODRIGUES"): "2105948",  # Lago dos Rodrigues
    ("MG", "BRASOPOLIS"): "3108909",  # Brazópolis
    ("MG", "GOUVEA"): "3127602",  # Gouveia
    ("MG", "ITABIRINHA DE MANTENA"): "3131802",  # Itabirinha
    ("MG", "PONTE CHIQUE"): "3152131",  # Ponto Chique
    ("MS", "BATAIPORA"): "5002001",  # Batayporã
    ("MT", "POXOREO"): "5107008",  # Poxoréu
    ("PB", "PEDRO REGIO"): "2512721",  # Pedro Régis
    ("PB", "SANTAREM"): "2513653",  # Joca Claudino (renamed)
    ("PB", "SERIDO"): "2515401",  # São Vicente do Seridó (renamed)
    ("PB", "SAO BENTO DE POMBAL"): "2513927",  # São Bentinho (renamed)
    ("PB", "SAO DOMINGOS DE POMBAL"): "2513968",  # São Domingos (renamed)
    ("PE", "BELEM DE SAO FRANCISCO"): "2601607",  # Belém do São Francisco
    ("PE", "IGUARACI"): "2606903",  # Iguaracy
    ("PE", "ITAMARACA"): "2607604",  # Ilha de Itamaracá
    ("PE", "LAGOA DO ITAENGA"): "2608503",  # Lagoa de Itaenga
    ("PI", "CAPITAO GERVASIO DE OLIVEIRA"): "2202455",  # Capitão Gervásio Oliveira
    ("PI", "PAU DARCO"): "2207793",  # Pau D'Arco do Piauí
    ("PR", "VILA ALTA"): "4128625",  # Alto Paraíso (renamed)
    ("RJ", "ARMACAO DE BUZIOS"): "3300233",  # Armação dos Búzios
    ("RJ", "PARATI"): "3303807",  # Paraty
    ("RJ", "TRAJANO DE MORAIS"): "3305901",  # Trajano de Moraes
    ("RN", "AUGUSTO SEVERO"): "2401305",  # Campo Grande (renamed)
    ("RN", "PRESIDENTE JUSCELINO"): "2410306",  # Serra Caiada (renamed)
    ("RN", "SAO MIGUEL DE TOUROS"): "2412559",  # São Miguel do Gostoso (renamed)
    ("RO", "ALTO ALEGRE DO PARECIS"): "1100379",  # Alto Alegre dos Parecis
    ("RO", "JAMARI"): "1101104",  # Itapuã do Oeste (renamed)
    ("RS", "AGEGUA"): "4300034",  # Aceguá (misspelt)
    ("RS", "CHIAPETA"): "4305405",  # Chiapetta
    ("SC", "PICARRAS"): "4212809",  # Balneário Piçarras (renamed)
    ("SC", "PRESIDENTE CASTELO BRANCO"): "4213906",  # Presidente Castello Branco
    ("SC", "SAO MIGUEL DOESTE"): "4217204",  # São Miguel do Oeste
    ("SE", "GRACHO CARDOSO"): "2802601",  # Graccho Cardoso
    ("SP", "BRODOSQUI"): "3507803",  # Brodowski
    ("SP", "EMBU"): "3515004",  # Embu das Artes (renamed)
    ("SP", "FLORINIA"): "3516101",  # Florínea
    ("SP", "IPAUCU"): "3520905",  # Ipaussu
    ("SP", "MOJI DAS CRUZES"): "3530607",  # Mogi das Cruzes
    ("SP", "MOJI GUACU"): "3530706",  # Mogi Guaçu
    ("SP", "MOJI MIRIM"): "3530805",  # Mogi Mirim
    ("TO", "COUTO DE MAGALHAES"): "1706001",  # Couto Magalhães
    ("TO", "FORTALEZA DO TABOCAO"): "1708254",  # Tabocão (renamed)
    ("TO", "MOSQUITO"): "1713809",  # Palmeiras do Tocantins (renamed)
    ("TO", "SAO VALERIO DA NATIVIDADE"): "1720499",  # São Valério
}

# Tesouro files left out, each with the reason (by file name, as the acquire names it). A month
# held by two files that disagree still stops the build; a file is listed here only when the
# publisher's own later copies show which one is superseded.
EXCLUDED_FILES: dict[str, str] = {
    "Transferencia_Mensal_Municipios_202303_1e7f22f4.csv": (
        "an early copy of 2023-03 (CKAN resource 1e7f22f4, created 2023-03-30, 57,255 rows); "
        "the copy published 2023-04-04 (resource e3a5dd79) and the one re-published 2025-01-14 "
        "(resource 7aadd080) hold 76,727 rows each and agree with each other"
    ),
}

ASSET_COLUMNS = (
    "ano_eleicao",
    "cd_eleicao",
    "sg_ue",
    "sq_candidato",
    "n_items",
    "rural",
    "cms_ruralist",
)
MUNICIPALITY_COLUMNS = ("cd_ibge", "uf", "name_ibge", "name_tse")
PANEL_COLUMNS = ("cd_ibge", "party")

SCHEMA: dict[str, Any] = {
    "election": pl.Int64,
    "cd_ibge": pl.Utf8,
    "uf": pl.Utf8,
    "northeast": pl.Boolean,
    "main_cycle": pl.Boolean,
    "round": pl.Int64,
    "n_in_assets": pl.Int64,
    "n_declaring": pl.Int64,
    "n_rural": pl.Int64,
    "n_cms": pl.Int64,
    "margin_rural": pl.Float64,
    "rural_wins": pl.Boolean,
    "party_rural": pl.Utf8,
    "party_other": pl.Utf8,
    "margin_cms": pl.Float64,
    "cms_wins": pl.Boolean,
    "population_e": pl.Int64,
    "farm_ha": pl.Float64,
    "n_farms": pl.Int64,
    "itr_pre": pl.Float64,
    "itr_post": pl.Float64,
    "itr_lag": pl.Float64,
    "itr_lag_control": pl.Float64,
    "ln_itr_ha_pre": pl.Float64,
    "ln_itr_ha_post": pl.Float64,
    "ln_itr_ha_lag": pl.Float64,
    "ln_itr_ha_lag_control": pl.Float64,
    "ln_itr_pc_pre": pl.Float64,
    "ln_itr_pc_post": pl.Float64,
    "agreement_year": pl.Int64,
    "at_risk": pl.Boolean,
    "agree_in_term": pl.Boolean,
}

# Every module whose code decides what this build writes: this file, `itr` (the ITR rules),
# `mayor_finance_panel` (`panel_races`) and every module the incumbency panel's path hashes
# (its races are recomputed here with its code).
CODE_MODULES = (Path(__file__), Path(itr.__file__), Path(fp.__file__), *mpi.CODE_MODULES)


def output_name(election: int) -> str:
    return f"panel_{election}.parquet"


def code_sources(modules: tuple[Path, ...] | None = None) -> list[str]:
    return [
        m.read_text(encoding="utf-8") for m in sorted(CODE_MODULES if modules is None else modules)
    ]


def input_hash(
    files: list[dict[str, Any]],
    split_shas: list[str],
    spec: str,
    code: list[str] | None = None,
) -> str:
    shas = ",".join(sorted(f["sha256"] for f in files))
    sources = code_sources() if code is None else code
    return content_hash(shas, ",".join(split_shas), spec, *sources)


def _norm(column: str) -> pl.Expr:
    """A TSE code as text without spaces or leading zeros (files pad codes differently)."""
    return pl.col(column).cast(pl.Utf8).str.strip_chars().str.strip_chars_start("0")


# --- Races and the finalists' assets


def finalist_keys(
    cv: pl.DataFrame, turnout: pl.DataFrame, attrs: pl.DataFrame, e: int, finalists: pl.DataFrame
) -> pl.DataFrame:
    """The incumbency panel's finalists of `e` (`mayor_year`) with their `sg_ue` and
    `sq_candidato`: the races recomputed with the same functions, joined on (`cd_ibge`,
    `party`). Stops unless every finalist is found once with the same margin."""
    main = ap.main_election(cv)
    rows = mpi.deciding_round(cv, main)
    votes = mpi.candidacy_votes(rows)
    cattrs = mpi.attributes(attrs, e, main).select("sg_ue", "sq_candidato", "party")
    pairs = ap.races(votes, ap.valid_votes_mayor(turnout, rows)).join(
        cattrs, on=["sg_ue", "sq_candidato"], how="left"
    )
    pairs = pairs.select(
        "cd_ibge",
        "party",
        "sg_ue",
        "sq_candidato",
        ((pl.col("own") - pl.col("other")) / pl.col("valid")).alias("margin_keys"),
    )
    keyed = finalists.select("cd_ibge", "party", "round", "margin").join(
        pairs, on=["cd_ibge", "party"], how="left"
    )
    unfound = keyed.filter(pl.col("sq_candidato").is_null()).height
    twice = keyed.height - finalists.height
    off = keyed.filter((pl.col("margin") - pl.col("margin_keys")).abs() > TOLERANCE).height
    if unfound or twice or off:
        raise BuildError(
            f"{e}: the finalists' candidacies differ from the incumbency panel's races: "
            f"not found {unfound}, found twice {twice}, margin differs {off}"
        )
    return keyed.drop("margin_keys")


def asset_flags(assets: pl.DataFrame, e: int, main: int) -> tuple[pl.DataFrame, dict[str, int]]:
    """The mayoral candidacies of `e`'s main election (and its run-off code) in
    candidate_rural_assets, by normalised keys: `sg_ue_n`, `sq_n`, `declared`, `rural`, `cms`;
    and counts of the keys held under both codes (`both`) and of those whose two rows differ
    (`both_differ`).

    A (unit, `sq_candidato`) key can be held under both `main` and `main + 1`: the same
    candidacy listed for the run-off (the run-off code is `main` in some years' files and
    `main + 1` in others), or, before 2012, when the TSE numbered candidates within each
    municipality (research/lessons.md, 2026-11-02), another candidacy of a supplementary
    election in the same town. Every finalist is a candidate of the main election, so the row
    under `main` is used, and the one under `main + 1` only when there is none. Stops if a key
    repeats under one code."""
    year = assets.filter(
        (pl.col("ano_eleicao").cast(pl.Int64) == e)
        & pl.col("cd_eleicao").cast(pl.Int64).is_in([main, main + 1])
    ).select(
        _norm("sg_ue").alias("sg_ue_n"),
        _norm("sq_candidato").alias("sq_n"),
        pl.col("cd_eleicao").cast(pl.Int64).alias("code"),
        pl.col("n_items").cast(pl.Int64),
        pl.col("rural"),
        pl.col("cms_ruralist").alias("cms"),
    )
    keys = ["sg_ue_n", "sq_n"]
    if year.select(pl.struct(*keys, "code").is_duplicated().any()).item():
        raise BuildError(f"{e}: a mayoral candidacy appears twice under one election code")
    pairs = year.group_by(keys).agg(
        pl.len().alias("n"), pl.struct("n_items", "rural", "cms").n_unique().alias("versions")
    )
    counts = {
        "both": pairs.filter(pl.col("n") > 1).height,
        "both_differ": pairs.filter(pl.col("versions") > 1).height,
    }
    flags = (
        year.sort([*keys, "code"])
        .unique(subset=keys, keep="first", maintain_order=True)
        .select(*keys, (pl.col("n_items") > 0).alias("declared"), "rural", "cms")
    )
    return flags, counts


def race_table(keys: pl.DataFrame, flags: pl.DataFrame) -> tuple[pl.DataFrame, int]:
    """One row per race: the finalists' asset counts, and the landholder's margin and the two
    parties where exactly one finalist is rural (likewise the margin under the CMS rule).
    Returns the rows and the number of finalists not in the asset table."""
    fin = keys.with_columns(
        _norm("sg_ue").alias("sg_ue_n"), _norm("sq_candidato").alias("sq_n")
    ).join(flags, on=["sg_ue_n", "sq_n"], how="left")
    missing = fin.filter(pl.col("rural").is_null()).height
    race = fin.group_by("cd_ibge").agg(
        pl.col("round").first(),
        pl.col("rural").is_not_null().sum().cast(pl.Int64).alias("n_in_assets"),
        pl.col("declared").fill_null(False).sum().cast(pl.Int64).alias("n_declaring"),
        pl.col("rural").fill_null(False).sum().cast(pl.Int64).alias("_rural"),
        pl.col("cms").fill_null(False).sum().cast(pl.Int64).alias("_cms"),
        pl.col("margin").filter(pl.col("rural").fill_null(False)).first().alias("_m_rural"),
        pl.col("party").filter(pl.col("rural").fill_null(False)).first().alias("_p_rural"),
        pl.col("party").filter(~pl.col("rural").fill_null(True)).first().alias("_p_other"),
        pl.col("margin").filter(pl.col("cms").fill_null(False)).first().alias("_m_cms"),
    )
    complete = pl.col("n_in_assets") == 2
    one_rural = complete & (pl.col("_rural") == 1)
    one_cms = complete & (pl.col("_cms") == 1)
    race = race.with_columns(
        pl.when(complete).then(pl.col("_rural")).alias("n_rural"),
        pl.when(complete).then(pl.col("_cms")).alias("n_cms"),
        pl.when(one_rural).then(pl.col("_m_rural")).alias("margin_rural"),
        pl.when(one_rural).then(pl.col("_p_rural")).alias("party_rural"),
        pl.when(one_rural).then(pl.col("_p_other")).alias("party_other"),
        pl.when(one_cms).then(pl.col("_m_cms")).alias("margin_cms"),
    ).with_columns(
        (pl.col("margin_rural") > 0).alias("rural_wins"),
        (pl.col("margin_cms") > 0).alias("cms_wins"),
    )
    return race.drop("_rural", "_cms", "_m_rural", "_p_rural", "_p_other", "_m_cms"), missing


def check_missing_assets(e: int, finalists: int, missing: int, maximum: float) -> None:
    if finalists and missing / finalists > maximum:
        write_profile(
            "finalists_in_assets",
            [(str(e), "ok", finalists - missing), (str(e), "not_in_reference", missing)],
        )
        raise BuildError(
            f"{e}: {missing} of {finalists} finalists are not in candidate_rural_assets, "
            f"above {maximum:.0%}"
        )


def check_against_panel(
    e: int, keys: pl.DataFrame, panel: pl.DataFrame, races_both_halves: int, explore: list[str]
) -> None:
    """The exploration half's (`cd_ibge`, `party`) are the incumbency panel's rows of `e`, and
    the race count in both halves is its manifest's (profile `panel_rows`)."""
    half = keys.filter(pl.col("cd_ibge").is_in(explore)).select("cd_ibge", "party")
    here_only = half.join(panel, on=["cd_ibge", "party"], how="anti").height
    panel_only = panel.join(half, on=["cd_ibge", "party"], how="anti").height
    races = keys.select("cd_ibge").unique().height
    if here_only or panel_only or races != races_both_halves:
        write_profile(
            "panel_rows",
            [
                (str(e), "ok", half.height - here_only),
                (str(e), "not_in_reference", here_only),
                (str(e), "other", panel_only + int(races != races_both_halves)),
            ],
        )
        raise BuildError(
            f"{e}: the races are not the incumbency panel's: rows here only {here_only}, in "
            f"the panel only {panel_only}, races {races} against {races_both_halves}"
        )


# --- Farm area and ITR


def read_farm_area(path: Path, min_towns: int) -> tuple[pl.DataFrame, dict[str, int]]:
    """`cd_ibge`, `farm_ha` (hectares; null where IBGE suppressed it) and `n_farms` from the
    SIDRA answer. Stops on a code that is not 7 digits, a missing variable or too few areas."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list) or len(data) < 2:
        raise BuildError(f"{path.name}: not the SIDRA array")
    rows = pl.DataFrame(
        [{k: str(r.get(k, "")) for k in ("D1C", "D2C", "V")} for r in data[1:]],
        schema={"D1C": pl.Utf8, "D2C": pl.Utf8, "V": pl.Utf8},
    )
    if not rows["D1C"].str.contains(r"^\d{7}$").all():
        raise BuildError(f"{path.name}: a municipality code is not 7 digits")
    if set(rows["D2C"].unique()) != {FARM_AREA, FARM_COUNT}:
        raise BuildError(f"{path.name}: the variables are not {FARM_COUNT} and {FARM_AREA}")
    wide = rows.pivot(on="D2C", index="D1C", values="V", aggregate_function="first")
    out = wide.select(
        pl.col("D1C").alias("cd_ibge"),
        pl.col(FARM_AREA).cast(pl.Float64, strict=False).alias("farm_ha"),
        pl.col(FARM_COUNT).cast(pl.Int64, strict=False).alias("n_farms"),
    )
    numeric = out.filter(pl.col("farm_ha").is_not_null()).height
    counts = {"towns": out.height, "area_numeric": numeric, "area_missing": out.height - numeric}
    if numeric < min_towns:
        raise BuildError(f"{path.name}: {numeric} municipalities have a farm area, not {min_towns}")
    return out, counts


def crosswalk(
    pairs: pl.DataFrame, munis: pl.DataFrame, max_unmatched: float
) -> tuple[pl.DataFrame, dict[str, Any]]:
    """`uf`, `name` (as in the Tesouro files) -> `cd_ibge`, within the same state: by the
    normalised IBGE or TSE name; then by that name with its spaces removed (`SAO JOAO DALIANCA`
    for `SAO JOAO D ALIANCA`); then NAME_VARIANTS. Stops, naming every problem, on names that
    fit two codes, or when more than `max_unmatched` of the pairs fit none (up to
    LIST_UNMATCHED named)."""
    lookup: dict[tuple[str, str], set[str]] = {}
    compact: dict[tuple[str, str], set[str]] = {}
    for code, uf, name_ibge, name_tse in munis.select(MUNICIPALITY_COLUMNS).iter_rows():
        for name in (name_ibge, name_tse):
            if name:
                norm = itr.normalise_name(name)
                lookup.setdefault((uf, norm), set()).add(code)
                compact.setdefault((uf, norm.replace(" ", "")), set()).add(code)
    out, unmatched, ambiguous, by_compact, by_variant = [], [], [], [], 0
    for uf, name in pairs.select("uf", "name").unique().sort("uf", "name").iter_rows():
        key = (uf, itr.normalise_name(name))
        codes = lookup.get(key, set())
        if not codes:
            codes = compact.get((uf, key[1].replace(" ", "")), set())
            if len(codes) == 1:
                by_compact.append(f"{uf}:{key[1]}")
        if len(codes) > 1:
            ambiguous.append(f"{uf}:{key[1]}")
        elif codes:
            out.append((uf, name, next(iter(codes))))
        elif key in NAME_VARIANTS:
            out.append((uf, name, NAME_VARIANTS[key]))
            by_variant += 1
        else:
            unmatched.append(f"{uf}:{key[1]}")
    total = len(out) + len(unmatched)
    counts = {
        "pairs": total,
        "unmatched": unmatched,
        "by_compact": by_compact,
        "by_variant": by_variant,
    }
    problems = []
    if ambiguous:
        problems.append(f"Tesouro names that fit two municipalities: {ambiguous}")
    if total and len(unmatched) / total > max_unmatched:
        write_profile(
            "tesouro_names",
            [("all", "ok", len(out)), ("all", "not_in_reference", len(unmatched))],
        )
        problems.append(
            f"{len(unmatched)} of {total} Tesouro municipality names have no IBGE code, above "
            f"{max_unmatched:.0%}: {unmatched[:LIST_UNMATCHED]}"
        )
    if problems:
        raise BuildError(" | ".join(problems))
    table = pl.DataFrame(
        out, schema={"uf": pl.Utf8, "name": pl.Utf8, "cd_ibge": pl.Utf8}, orient="row"
    )
    return table, counts


def itr_by_code(yearly: pl.DataFrame, walk: pl.DataFrame) -> tuple[pl.DataFrame, dict[str, int]]:
    """`cd_ibge`, `year`, `itr`: names of one code summed; a yearly total below 0 is null."""
    joined = yearly.join(walk, on=["uf", "name"], how="inner")
    two = joined.group_by("cd_ibge", "year").len().filter(pl.col("len") > 1).height
    per = joined.group_by("cd_ibge", "year").agg(pl.col("itr").sum())
    negative = per.filter(pl.col("itr") < 0).height
    per = per.with_columns(pl.when(pl.col("itr") >= 0).then(pl.col("itr")).alias("itr"))
    return per, {"code_years_two_names": two, "code_years_below_zero": negative}


def agreements(series: pl.DataFrame) -> pl.DataFrame:
    """`cd_ibge`, `agreement_year` (`itr.agreement_year` of its series)."""
    by_code: dict[str, dict[int, float | None]] = {}
    for code, year, value in series.select("cd_ibge", "year", "itr").iter_rows():
        by_code.setdefault(code, {})[year] = value
    return pl.DataFrame(
        [(c, itr.agreement_year(s)) for c, s in sorted(by_code.items())],
        schema={"cd_ibge": pl.Utf8, "agreement_year": pl.Int64},
        orient="row",
    )


def _window(series: pl.DataFrame, years: list[int], name: str) -> pl.DataFrame:
    """`cd_ibge` and `name`: the mean ITR of `years` without the years unknown for every
    municipality (`itr.UNKNOWN_YEARS`), null unless each of those is known."""
    used = [y for y in years if y not in itr.UNKNOWN_YEARS]
    return (
        series.filter(pl.col("year").is_in(used))
        .group_by("cd_ibge")
        .agg(pl.col("itr").mean().alias(name), pl.col("itr").count().alias("_n"))
        .with_columns(pl.when(pl.col("_n") == len(used)).then(pl.col(name)).alias(name))
        .drop("_n")
    )


def _ln_ratio(value: str, per: str) -> pl.Expr:
    v, d = pl.col(value), pl.col(per).cast(pl.Float64)
    return pl.when((v > 0) & (d > 0)).then((v / d).log())


def itr_columns(
    races: pl.DataFrame, series: pl.DataFrame, agree: pl.DataFrame, e: int, last_year: int
) -> pl.DataFrame:
    """The ITR columns of election `e` (see the contract)."""
    frames = {
        "itr_pre": [e - 1],
        "itr_post": [e + k for k in range(1, STEP + 1)],
        "itr_lag": [e - k for k in range(STEP - 1, -1, -1)],
        "itr_lag_control": [e - 5],
    }
    out = races
    for name, years in frames.items():
        out = out.join(_window(series, years, name), on="cd_ibge", how="left")
    # the term and the year after (the rule's confirming year), without the unknown years
    term = [e + k for k in range(1, STEP + 2) if e + k not in itr.UNKNOWN_YEARS]
    known = (
        series.filter(pl.col("year").is_in(term))
        .group_by("cd_ibge")
        .agg(pl.col("itr").count().alias("_known"))
    )
    out = out.join(agree, on="cd_ibge", how="left").join(known, on="cd_ibge", how="left")
    year = pl.col("agreement_year")
    at_risk = year.is_null() | (year > e)
    has_series = pl.col("cd_ibge").is_in(agree["cd_ibge"].to_list())
    decided = (pl.col("_known").fill_null(0) == len(term)) & (e + STEP + 1 <= last_year)
    in_term = year.is_between(e + 1, e + STEP)
    return out.with_columns(
        pl.when(has_series).then(at_risk).alias("at_risk"),
        pl.when(has_series & at_risk & (in_term.fill_null(False) | decided))
        .then(in_term.fill_null(False))
        .alias("agree_in_term"),
        _ln_ratio("itr_pre", "farm_ha").alias("ln_itr_ha_pre"),
        _ln_ratio("itr_post", "farm_ha").alias("ln_itr_ha_post"),
        _ln_ratio("itr_lag", "farm_ha").alias("ln_itr_ha_lag"),
        _ln_ratio("itr_lag_control", "farm_ha").alias("ln_itr_ha_lag_control"),
        _ln_ratio("itr_pre", "population_e").alias("ln_itr_pc_pre"),
        _ln_ratio("itr_post", "population_e").alias("ln_itr_pc_post"),
    ).drop("_known")


def check_table(e: int, table: pl.DataFrame) -> None:
    """The contract's columns; no 11-, 12- or 14-digit number in a text column; one row per
    municipality."""
    if table.schema != pl.Schema(SCHEMA):
        raise BuildError(f"{e}: the columns differ from the contract")
    if table["cd_ibge"].is_duplicated().any():
        raise BuildError(f"{e}: a municipality has two races")
    identifiers = [
        c
        for c, t in table.schema.items()
        if t == pl.Utf8 and table[c].str.contains(r"^\s*(\d{11}|\d{12}|\d{14})\s*$").any()
    ]
    if identifiers:
        raise BuildError(f"{e}: a text column holds an 11-, 12- or 14-digit number")


def _tesouro_files(manifests: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[str]]:
    """The Tesouro CSV files to read, and the names of those left out (EXCLUDED_FILES)."""
    files = [f for m in manifests for f in m["files"] if f["path"].endswith(".csv")]
    if not files:
        raise BuildError("the Tesouro manifests list no CSV file")
    names = [f["path"].rsplit("/", 1)[1] for f in files]
    if len(set(names)) != len(names):
        raise BuildError("two Tesouro files have the same name")
    kept = [f for f, n in zip(files, names, strict=True) if n not in EXCLUDED_FILES]
    return kept, sorted(n for n in names if n in EXCLUDED_FILES)


def read_itr(
    store: Store,
    files: list[dict[str, Any]],
    tmp_dir: Path,
    years: tuple[int, int],
) -> tuple[pl.DataFrame, pl.DataFrame, dict[str, Any]]:
    """Every Tesouro file, merged by month: the yearly ITR per (uf, name) of the complete
    years, the (uf, name) pairs of the files, counts, and every problem found (the files'
    content, month copies that differ, missing months), for the caller to stop on."""
    parsed = []
    per_file: dict[str, dict[str, Any]] = {}
    for entry in files:
        path = _fetch(store, entry, tmp_dir)
        try:
            sums, towns, counts = itr.read_file(path, tmp_dir, path.name)
        finally:
            path.unlink(missing_ok=True)
        per_file[path.name] = counts
        parsed.append((path.name, sums, towns))
    problems = itr.file_problems(per_file)
    sums, towns, merged = itr.merge_months(parsed)
    problems.extend(merged["conflicts"])
    try:
        itr.check_months(merged["months"], *years)
    except BuildError as err:
        problems.append(str(err))
    labels: dict[str, int] = {}
    for c in per_file.values():
        for label, n in c["sub_labels"].items():
            labels[label] = labels.get(label, 0) + n
    complete = list(range(years[0], years[1] + 1))
    table = itr.yearly(sums, towns, complete)
    per_year = towns.group_by("year").agg(pl.struct("uf", "name").n_unique().alias("n"))
    counts = {
        "files": len(files),
        "rows": sum(c["rows"] for c in per_file.values()),
        "itr_rows": sum(c["itr_rows"] for c in per_file.values()),
        "sub_labels": dict(sorted(labels.items())),
        "problems": problems,
        "months_twice": merged["months_twice"],
        "first_month": "{}-{:02d}".format(*merged["months"][0]),
        "last_month": "{}-{:02d}".format(*merged["months"][-1]),
        "towns_per_year": dict(sorted(per_year.iter_rows())),
    }
    return table, towns.select("uf", "name").unique(), counts


# --- Build


def build(
    store: Store,
    results_manifest: dict[str, Any],
    candidates_manifest: dict[str, Any],
    assets_manifest: dict[str, Any],
    panel_manifest: dict[str, Any],
    municipalities_manifest: dict[str, Any],
    population_manifest: dict[str, Any],
    farm_manifest: dict[str, Any],
    tesouro_manifests: list[dict[str, Any]],
    *,
    derived_root: str,
    sealed_root: str,
    tmp_dir: Path,
    elections: tuple[int, ...] = ELECTIONS,
    itr_years: tuple[int, int] = ITR_YEARS,
    min_races: int = mpi.MIN_RACES,
    max_races: int = mpi.MAX_RACES,
    max_unmatched: float = MAX_UNMATCHED,
    max_missing_assets: float = MAX_MISSING_ASSETS,
    min_farm_towns: int = MIN_FARM_TOWNS,
    code_commit: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build the per-election, per-half Parquet files; return the manifest. The caller writes it
    (`terrain.manifest.write_manifest`) when `status` is `created`. The sealed folder is never
    listed or read. Nothing is uploaded unless every check has passed."""
    explore, split_shas = read_lists(store)
    explore_ids = sorted(explore)
    vote_entries = {e: _file(results_manifest, f"/candidate_votes_{e}.parquet") for e in elections}
    turnout_entries = {e: _file(results_manifest, f"/turnout_{e}.parquet") for e in elections}
    checked = [e for e in elections if e in PANEL_ELECTIONS]
    panel_entries = {e: _file(panel_manifest, "/" + mpi.output_name(e)) for e in checked}
    cand_entry = _file(candidates_manifest, "/candidates.parquet")
    asset_entry = _file(assets_manifest, "/rural_assets.parquet")
    muni_entry = _file(municipalities_manifest, "/municipalities.parquet")
    pop_entry = _file(population_manifest, "/ibge_population_annual.parquet")
    farm_entry = _file(farm_manifest, "/censo_agro_2017_area.json")
    tesouro, excluded = _tesouro_files(tesouro_manifests)
    entries = [
        cand_entry,
        asset_entry,
        muni_entry,
        pop_entry,
        farm_entry,
        *vote_entries.values(),
        *turnout_entries.values(),
        *panel_entries.values(),
        *tesouro,
    ]
    spec = ",".join(str(e) for e in sorted(elections)) + f";itr={itr_years[0]}-{itr_years[1]}"
    hashed = input_hash(entries, split_shas, spec)
    derived_prefix = f"{derived_root}{hashed}/"
    sealed_prefix = f"{sealed_root}{hashed}/"
    if store.exists(derived_prefix + MANIFEST_NAME):
        existing = json.loads(store.read_bytes(derived_prefix + MANIFEST_NAME))
        existing["status"] = "unchanged"
        return existing

    notes: list[str] = []
    munis = _fetch_frame(store, muni_entry, tmp_dir, MUNICIPALITY_COLUMNS)
    population = _fetch_frame(store, pop_entry, tmp_dir, ap.POPULATION_COLUMNS).select(
        pl.col("ano").cast(pl.Int64),
        pl.col("id_municipio").cast(pl.Utf8).str.zfill(7).alias("cd_ibge"),
        pl.col("populacao").cast(pl.Int64).alias("population_e"),
    )
    farm_path = _fetch(store, farm_entry, tmp_dir)
    try:
        farm, farm_counts = read_farm_area(farm_path, min_farm_towns)
    finally:
        farm_path.unlink(missing_ok=True)
    notes.append(
        f"farm_area: municipalities={farm_counts['towns']}, "
        f"area_numeric={farm_counts['area_numeric']}, area_missing={farm_counts['area_missing']}"
    )

    yearly, pairs, itr_counts = read_itr(store, tesouro, tmp_dir, itr_years)
    problems = list(itr_counts["problems"])
    try:
        walk, walk_counts = crosswalk(pairs, munis, max_unmatched)
    except BuildError as err:
        problems.append(str(err))
    if problems:
        raise BuildError(f"{len(problems)} Tesouro problems: " + " | ".join(problems))
    series, code_counts = itr_by_code(yearly, walk)
    agree = agreements(series)
    unmatched = walk_counts["unmatched"]
    notes.append(
        f"itr: files={itr_counts['files']}, excluded_files={'+'.join(excluded) or 'none'}, "
        f"rows={itr_counts['rows']}, "
        f"itr_rows={itr_counts['itr_rows']}, itr_sub_labels="
        + "+".join(f"{k}:{n}" for k, n in itr_counts["sub_labels"].items())
        + f", months={itr_counts['first_month']}.."
        f"{itr_counts['last_month']}, complete_years={itr_years[0]}-{itr_years[1]}, "
        f"unpublished_months="
        + "+".join(f"{y}-{m:02d}" for y, m in sorted(itr.UNPUBLISHED))
        + f", unknown_years={'+'.join(str(y) for y in sorted(itr.UNKNOWN_YEARS))}, "
        f"months_in_two_files={'+'.join(itr_counts['months_twice']) or 'none'}, "
        f"name_pairs={walk_counts['pairs']}, unmatched={len(unmatched)}"
        f" ({'+'.join(unmatched[:LIST_UNMATCHED]) or 'none'}), "
        f"by_compact={'+'.join(walk_counts['by_compact']) or 'none'}, "
        f"by_variant={walk_counts['by_variant']}, "
        f"code_years_two_names={code_counts['code_years_two_names']}, "
        f"code_years_below_zero={code_counts['code_years_below_zero']}, "
        f"municipalities_with_series={agree.height}"
    )
    notes.append(
        "itr_towns_per_year="
        + ",".join(f"{y}:{n}" for y, n in itr_counts["towns_per_year"].items())
    )

    attrs = _fetch_frame(store, cand_entry, tmp_dir, mpi.CANDIDATE_COLUMNS)
    assets = _fetch_frame(store, asset_entry, tmp_dir, ASSET_COLUMNS)
    tables: dict[int, pl.DataFrame] = {}
    for e in sorted(elections):
        cv = _fetch_frame(store, vote_entries[e], tmp_dir, mpi.VOTES_COLUMNS)
        turnout = _fetch_frame(store, turnout_entries[e], tmp_dir, mpi.TURNOUT_COLUMNS)
        year = mpi.mayor_year(cv, turnout, attrs, e, check_codes=False)
        keys = finalist_keys(cv, turnout, attrs, e, year.finalists)
        if e in panel_entries:
            panel = _fetch_frame(store, panel_entries[e], tmp_dir, PANEL_COLUMNS)
            check_against_panel(e, keys, panel, fp.panel_races(panel_manifest, e), explore_ids)
        races = keys.select("cd_ibge").unique().height
        if not min_races <= races <= max_races:
            raise BuildError(f"{e}: {races} races, outside {min_races}-{max_races}")
        flags, in_both_codes = asset_flags(assets, e, ap.main_election(cv))
        race, missing = race_table(keys, flags)
        check_missing_assets(e, keys.height, missing, max_missing_assets)
        pop = population.filter(pl.col("ano") == e).drop("ano")
        race = (
            race.join(munis.select("cd_ibge", "uf"), on="cd_ibge", how="left")
            .join(pop, on="cd_ibge", how="left")
            .join(farm, on="cd_ibge", how="left")
        )
        race = itr_columns(race, series, agree, e, itr_years[1]).with_columns(
            pl.lit(e, dtype=pl.Int64).alias("election"),
            pl.col("uf").is_in(list(NORTHEAST)).alias("northeast"),
            pl.lit(e in MAIN_CYCLES).alias("main_cycle"),
        )
        table = race.select([pl.col(n).cast(t) for n, t in SCHEMA.items()]).sort("cd_ibge")
        check_table(e, table)
        tables[e] = table
        half = table.filter(pl.col("cd_ibge").is_in(explore_ids))

        def n(expr: pl.Expr, rows: pl.DataFrame = half) -> int:
            return rows.filter(expr).height

        notes.append(
            f"E{e}: races={half.height}, races_both_halves={table.height}, "
            f"finalists_not_in_assets={missing}, "
            f"asset_keys_under_both_codes={in_both_codes['both']} "
            f"(rows differ {in_both_codes['both_differ']}), "
            f"one_rural={n(pl.col('n_rural') == 1)}, two_rural={n(pl.col('n_rural') == 2)}, "
            f"no_rural={n(pl.col('n_rural') == 0)}, one_cms={n(pl.col('n_cms') == 1)}, "
            f"northeast={n(pl.col('northeast'))}, "
            f"with_farm_area={n(pl.col('farm_ha').is_not_null())}, "
            f"with_population={n(pl.col('population_e').is_not_null())}, "
            f"with_itr_pre={n(pl.col('itr_pre').is_not_null())}, "
            f"with_itr_post={n(pl.col('itr_post').is_not_null())}, "
            f"with_itr_lag={n(pl.col('itr_lag').is_not_null())}, "
            f"with_itr_lag_control={n(pl.col('itr_lag_control').is_not_null())}, "
            f"at_risk={n(pl.col('at_risk').fill_null(False))}"
        )
    del attrs, assets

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

    # Every check has passed. Sealed first; the manifest is the caller's last step.
    sealed_files = [_upload(store, sealed_prefix + p.name, p) for p, _ in local]
    files = [_upload(store, derived_prefix + p.name, p) for _, p in local]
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
                assets_manifest,
                panel_manifest,
                municipalities_manifest,
                population_manifest,
                farm_manifest,
                *tesouro_manifests,
            )
        ],
        notes="; ".join(notes),
        code_commit=code_commit,
        created_at=created_at,
    )
    manifest["sealed_files"] = sealed_files
    return manifest
