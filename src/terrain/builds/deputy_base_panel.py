"""Federal deputies' base towns per year, with speech, money, votes and rain (idea 0035).

Contract of the output: data/contracts/deputy_base_panel.md. Decisions 0001 and 0011.
Campaign 0036, step s1 (the campaign runs it as step s2).

For each federal deputy of legislature 55, 56 or 57 the build finds the deputy's base
towns (a town where the deputy's candidacy at t0 = 2014, 2018 or 2022 had at least 5% of
the town's valid votes for federal deputy) and writes one row per deputy, exploration-half
base town and year of the term (t0 + 1 to t0 + 4, cut at 2024) with:

- whether the deputy's speech metadata named the town that year (`camara_speech_towns`);
- the deputy's individual amendment payments to the town, linked by the author rules of
  `amendments_panel`;
- the town's extreme-rain shock (a month above the town's own 1981-2010 99th percentile);
- per deputy and town, the vote shares at the elections before and after the term.

`pre_pair_years.parquet` holds the speech columns of the 2011-2014 pre-period for the
deputies of legislature 54 (no rain, money or votes of it).

Names, CPFs and CGU author codes are used in memory only; no output, note, profile or error
message holds one. Exploration-half rows only: a town outside both exploration lists is never
written anywhere, and the build creates no sealed folder. Nothing is uploaded unless every
check has passed.
"""

from __future__ import annotations

import json
import re
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np
import polars as pl

from terrain import ods
from terrain.builds import (
    amendments_panel as ap,
)
from terrain.builds import (
    cell_outcomes,
    municipalities,
    place_outcomes,
    polling_place_tenure,
    rain_exposure,
)
from terrain.builds.cell_outcomes import _upload
from terrain.builds.municipalities import normalise_name
from terrain.builds.place_outcomes import read_lists
from terrain.builds.polling_place_tenure import BuildError, _fetch, _file
from terrain.manifest import MANIFEST_NAME, build_manifest, content_hash
from terrain.profile import write_profile
from terrain.storage import Store

__all__ = ["BuildError", "build"]

DATASET = "deputy_base_panel"
TERMS = (2014, 2018, 2022)  # t0
LEGISLATURE = {2014: 55, 2018: 56, 2022: 57}
CYCLE = {2014: "A", 2018: "B", 2022: "C"}  # the `amendments_panel` cycle of each t0
PRE_LEGISLATURE = 54
PRE_YEARS = (2011, 2014)  # the pre-period, inclusive
SPEECH_LEGISLATURES = (54, 55, 56, 57)
LAST_YEAR = 2024  # rain and speeches end here
BASE_SHARE = 0.05  # idea 0035's rule, fixed
BASE_INVERSE = 20  # 1 / BASE_SHARE: `votes * 20 >= valid` is the exact test of `share >= 0.05`
RAIN_FIRST = 1981
RAIN_LAST = 2024
RAIN_MONTHS = (RAIN_LAST - RAIN_FIRST + 1) * 12
PAY_FIRST = TERMS[0] + 1  # payment years read: t0 + 1 to t0 + 5 of every term
PAY_LAST = TERMS[-1] + 5
SEPTEMBER = 9
DTB_MEMBER = "relatorio_dtb_brasil_2024_municipios.ods"
DTB_CODE = "Código Município Completo"
DTB_REGION = "Região Geográfica Intermediária"
TSE_YEARS = (2010, 2014, 2018, 2022, 2026)
VOTE_YEARS = (2014, 2018, 2022, 2026)
IBGE_CODE = re.compile(r"^\d{7}$")

# Every module whose code decides what this build writes. Its source is part of the output
# path: this file, `amendments_panel` (the readers, the author link, the payments),
# `rain_exposure` (`spi_like`, `longest_run`, the constants), `municipalities`
# (`normalise_name`), `ods` (the DTB reader), `place_outcomes` (`read_lists`),
# `polling_place_tenure` (`_file`, `_fetch`), `cell_outcomes` (`_upload`) and
# `terrain.builds.amendments_panel`'s own helpers are covered by `amendments_panel`.
CODE_MODULES = (
    Path(__file__),
    Path(ap.__file__),
    Path(rain_exposure.__file__),
    Path(municipalities.__file__),
    Path(ods.__file__),
    Path(place_outcomes.__file__),
    Path(polling_place_tenure.__file__),
    Path(cell_outcomes.__file__),
)

DEPUTY_COLUMNS: dict[str, Any] = {
    "deputy_id": pl.Int64,
    "legislature": pl.Int64,
    "speeches": pl.Int64,
}
TOWNS_COLUMNS: dict[str, Any] = {
    "deputy_id": pl.Int64,
    "cd_ibge": pl.Utf8,
    "year": pl.Int64,
    "speeches": pl.Int64,
}
DEPUTY_YEARS_COLUMNS: dict[str, Any] = {
    "deputy_id": pl.Int64,
    "year": pl.Int64,
    "speeches": pl.Int64,
}
RAIN_COLUMNS: dict[str, Any] = {
    "cd_ibge": pl.Utf8,
    "year": pl.Int64,
    "month": pl.Int64,
    "precip_mm": pl.Float64,
}
P99_COLUMNS: dict[str, Any] = {"cd_ibge": pl.Utf8, "p99_mm": pl.Float64}
MUNICIPALITY_COLUMNS: dict[str, Any] = {
    "cd_ibge": pl.Utf8,
    "cd_tse": pl.Utf8,
    "uf": pl.Utf8,
    "name_ibge": pl.Utf8,
}

PAIRS_SCHEMA: dict[str, Any] = {
    "t0": pl.Int64,
    "deputy_id": pl.Int64,
    "cd_ibge": pl.Utf8,
    "uf": pl.Utf8,
    "rgint": pl.Utf8,
    "votes_t0": pl.Int64,
    "valid_t0": pl.Int64,
    "share_t0": pl.Float64,
    "top_t0": pl.Boolean,
    "elected_t0": pl.Boolean,
    "ran_t1": pl.Boolean,
    "votes_t1": pl.Int64,
    "valid_t1": pl.Int64,
    "share_t1": pl.Float64,
    "d_share": pl.Float64,
    "shock_term": pl.Boolean,
    "term_months": pl.Int64,
    "drought_term": pl.Boolean,
    "author_linked": pl.Boolean,
}
PAIR_YEARS_SCHEMA: dict[str, Any] = {
    "t0": pl.Int64,
    "deputy_id": pl.Int64,
    "cd_ibge": pl.Utf8,
    "year": pl.Int64,
    "uf": pl.Utf8,
    "rgint": pl.Utf8,
    "spoke": pl.Boolean,
    "speeches_deputy": pl.Int64,
    "mentions": pl.Int64,
    "mention": pl.Boolean,
    "shock": pl.Boolean,
    "months_above_p99": pl.Int64,
    "max_ratio": pl.Float64,
    "drought": pl.Boolean,
    "author_linked": pl.Boolean,
    "paid_now": pl.Float64,
    "paid_now_any": pl.Boolean,
    "paid_next": pl.Float64,
    "paid_next_any": pl.Boolean,
    "pix_next": pl.Float64,
}
PRE_SCHEMA: dict[str, Any] = {
    "deputy_id": pl.Int64,
    "cd_ibge": pl.Utf8,
    "year": pl.Int64,
    "uf": pl.Utf8,
    "spoke": pl.Boolean,
    "speeches_deputy": pl.Int64,
    "mentions": pl.Int64,
    "mention": pl.Boolean,
}
LINK_SCHEMA: dict[str, Any] = {
    "t0": pl.Int64,
    "deputies": pl.Int64,
    "linked_civil": pl.Int64,
    "linked_ballot": pl.Int64,
    "unlinked": pl.Int64,
    "double_links": pl.Int64,
    "speeches_all": pl.Int64,
    "speeches_linked": pl.Int64,
    "speech_share": pl.Float64,
    "authors": pl.Int64,
    "authors_linked": pl.Int64,
    "authors_no_deputy": pl.Int64,
    "senators": pl.Int64,
    "ambiguous": pl.Int64,
    "unmatched": pl.Int64,
    "money_share": pl.Float64,
    "t1_unlinked_cpfs": pl.Int64,
}
OUTPUTS = {
    "pairs.parquet": PAIRS_SCHEMA,
    "pair_years.parquet": PAIR_YEARS_SCHEMA,
    "pre_pair_years.parquet": PRE_SCHEMA,
    "link.parquet": LINK_SCHEMA,
}
PAYMENT_COLUMNS = ("paid_now", "paid_next", "pix_next")

# --- Hashing


def code_sources(modules: tuple[Path, ...] | None = None) -> list[str]:
    return [
        m.read_text(encoding="utf-8") for m in sorted(CODE_MODULES if modules is None else modules)
    ]


def spec() -> str:
    """The constants of the design, as part of the output hash."""
    return (
        f"terms={TERMS};legislatures={LEGISLATURE};pre={PRE_LEGISLATURE},{PRE_YEARS};"
        f"base_share={BASE_SHARE};last_year={LAST_YEAR};rain={RAIN_FIRST}-{RAIN_LAST};"
        f"normal={rain_exposure.NORMAL};drought={rain_exposure.DROUGHT_Z},"
        f"{rain_exposure.DROUGHT_MONTHS};payments={PAY_FIRST}-{PAY_LAST};"
        f"term_window=Jan t0+1 to Sep t0+4 (2022: to Dec 2024)"
    )


def input_hash(
    files: list[dict[str, Any]], split_shas: list[str], code: list[str] | None = None
) -> str:
    shas = ",".join(sorted(f["sha256"] for f in files))
    sources = code_sources() if code is None else code
    return content_hash(shas, ",".join(split_shas), spec(), *sources)


# --- Reading


def _typed(frame: pl.DataFrame, columns: dict[str, Any], what: str) -> pl.DataFrame:
    missing = [c for c in columns if c not in frame.columns]
    if missing:
        raise BuildError(f"{what} lacks {len(missing)} columns the build needs: {missing}")
    try:
        return frame.select([pl.col(c).cast(t) for c, t in columns.items()])
    except pl.exceptions.PolarsError as err:
        raise BuildError(f"{what}: a cell cannot be read as its type") from err


def read_parquet_typed(store: Store, entry: dict[str, Any], tmp_dir: Path, columns: dict) -> Any:
    """The `columns` of a staged parquet file, typed. Stops on a missing column."""
    path = _fetch(store, entry, tmp_dir)
    try:
        schema = pl.read_parquet_schema(path)
        missing = [c for c in columns if c not in schema]
        if missing:
            raise BuildError(f"{path.name} lacks {len(missing)} columns the build needs: {missing}")
        return _typed(pl.read_parquet(path, columns=list(columns)), columns, path.name)
    finally:
        path.unlink(missing_ok=True)


def read_deputados(path: Path) -> pl.DataFrame:
    """`deputy_id`, `nome` and `civil` of the Câmara's `deputados.csv` (names stay in memory).

    The deputy id is the number at the end of `uri`. A row with no such number is dropped; a
    deputy id that appears twice keeps the first row in name order.
    """
    raw = pl.read_csv(
        path, separator=";", quote_char='"', infer_schema=False, encoding="utf8-lossy"
    )
    raw = raw.rename({c: c.lstrip("﻿").strip() for c in raw.columns})
    missing = [c for c in ("uri", "nome", "nomeCivil") if c not in raw.columns]
    if missing:
        raise BuildError(f"{path.name} lacks {len(missing)} columns the build needs")
    frame = raw.select(
        pl.col("uri").str.extract(r"(\d+)\s*$", 1).cast(pl.Int64, strict=False).alias("deputy_id"),
        pl.col("nome").alias("nome"),
        pl.col("nomeCivil").alias("civil"),
    ).drop_nulls("deputy_id")
    return frame.sort("deputy_id", "nome", "civil").unique(
        subset=["deputy_id"], keep="first", maintain_order=True
    )


def read_rgint(ods_bytes: bytes) -> pl.DataFrame:
    """`cd_ibge` and `rgint` (the intermediate region) of the DTB sheet.

    The header row is the one holding `Código Município Completo`. A code that is not 7 digits
    or repeated stops the build.
    """
    try:
        rows = ods.read_sheet(ods_bytes)
    except ods.OdsError as err:
        raise BuildError(f"DTB: {err}") from err
    start = next((i for i, row in enumerate(rows) if DTB_CODE in row), None)
    if start is None:
        raise BuildError(f"DTB: no header row with {DTB_CODE!r}")
    header = rows[start]
    if DTB_REGION not in header:
        raise BuildError(f"DTB: no column {DTB_REGION!r}")
    code_at, region_at = header.index(DTB_CODE), header.index(DTB_REGION)
    found: dict[str, str] = {}
    malformed = repeated = 0
    for row in rows[start + 1 :]:
        code = row[code_at].strip() if len(row) > code_at else ""
        if not code:
            continue
        if not IBGE_CODE.fullmatch(code):
            malformed += 1
            continue
        if code in found:
            repeated += 1
            continue
        found[code] = row[region_at].strip() if len(row) > region_at else ""
    if malformed or repeated:
        _profile(
            "deputy_base_dtb",
            {
                ("all", "unparseable"): malformed,
                ("all", "duplicate"): repeated,
                ("all", "ok"): len(found),
            },
        )
        if malformed:
            raise BuildError(f"DTB: {malformed} codes are not 7-digit IBGE codes")
        raise BuildError(f"DTB: {repeated} codes appear twice")
    if not found:
        raise BuildError("DTB: no municipalities")
    return pl.DataFrame(
        {"cd_ibge": list(found), "rgint": list(found.values())},
        schema={"cd_ibge": pl.Utf8, "rgint": pl.Utf8},
    )


def dtb_regions(zip_path: Path) -> pl.DataFrame:
    """`read_rgint` of the DTB member of `DTB_2024.zip`."""
    with zipfile.ZipFile(zip_path) as zf:
        members = [n for n in zf.namelist() if n.rsplit("/", 1)[-1].lower() == DTB_MEMBER]
        if len(members) != 1:
            raise BuildError(f"expected one {DTB_MEMBER} member, found {len(members)}")
        data = zf.read(members[0])
    return read_rgint(data)


# --- The deputy link (names in memory only)


class DeputyLink(NamedTuple):
    link: pl.DataFrame  # deputy_id, sq, how (civil or ballot)
    counts: dict[str, int]


def link_deputies(
    deputies: pl.DataFrame, names: pl.DataFrame, candidacies: pl.DataFrame
) -> DeputyLink:
    """Link the Câmara deputies of one legislature to t0 federal-deputy candidacies.

    `deputies`: `deputy_id`, `speeches`. `names`: `deputy_id`, `nome`, `civil`.
    `candidacies`: `sq`, `name_urn`, `name_full`. First `normalise_name(civil)` equal to
    `normalise_name(name_full)` of exactly one candidacy; if none or several, any
    `author_keys` of `nome` equal to any `author_keys` of `name_urn` of exactly one
    candidacy; otherwise unlinked. A candidacy linked to two deputy ids unlinks both
    (`double_links`). Counts: `deputies`, `linked_civil`, `linked_ballot`, `unlinked`,
    `double_links` and the speeches of each group.
    """
    people = deputies.select("deputy_id", "speeches").join(names, on="deputy_id", how="left")
    by_civil: dict[str, set[str]] = defaultdict(set)
    by_ballot: dict[str, set[str]] = defaultdict(set)
    for sq, urn, full in candidacies.select("sq", "name_urn", "name_full").iter_rows():
        key = normalise_name(full or "")
        if key:
            by_civil[key].add(sq)
        for k in ap.author_keys(urn):
            by_ballot[k].add(sq)
    found: list[tuple[int, str, str]] = []
    for deputy_id, civil, nome in people.select("deputy_id", "civil", "nome").iter_rows():
        key = normalise_name(civil or "")
        hits = by_civil.get(key, set()) if key else set()
        how = "civil"
        if len(hits) != 1:
            hits = set()
            for k in ap.author_keys(nome):
                hits |= by_ballot.get(k, set())
            how = "ballot"
        if len(hits) == 1:
            found.append((int(deputy_id), next(iter(hits)), how))
    link = pl.DataFrame(
        found, schema={"deputy_id": pl.Int64, "sq": pl.Utf8, "how": pl.Utf8}, orient="row"
    )
    doubled = link.filter(pl.col("sq").is_duplicated())
    double_links = doubled["sq"].n_unique()
    link = link.filter(~pl.col("sq").is_duplicated()).sort("deputy_id")

    speeches = people.select("deputy_id", "speeches")

    def group(how: str | None) -> tuple[int, int]:
        ids = link if how is None else link.filter(pl.col("how") == how)
        rows = speeches.join(ids.select("deputy_id"), on="deputy_id", how="semi")
        return ids.height, int(rows["speeches"].sum() or 0)

    n_civil, s_civil = group("civil")
    n_ballot, s_ballot = group("ballot")
    n_linked, s_linked = group(None)
    s_all = int(speeches["speeches"].sum() or 0)
    return DeputyLink(
        link.select("deputy_id", "sq", "how"),
        {
            "deputies": people.height,
            "linked_civil": n_civil,
            "linked_ballot": n_ballot,
            "unlinked": people.height - n_linked,
            "double_links": double_links,
            "speeches_all": s_all,
            "speeches_civil": s_civil,
            "speeches_ballot": s_ballot,
            "speeches_linked": s_linked,
            "speeches_unlinked": s_all - s_linked,
        },
    )


# --- Votes and bases


def base_votes(votes: pl.DataFrame, link: pl.DataFrame, candidacies: pl.DataFrame) -> pl.DataFrame:
    """The base pairs of one election, all towns.

    `votes`: `sq`, `cd_ibge`, `votes` of every deputy candidacy (round 1, summed over zones).
    `link`: `deputy_id`, `sq`. `candidacies`: `sq`, `elected`. `valid_t0` is the town's sum
    over every candidacy, `share_t0` the linked candidacy's votes over it, `top_t0` true for
    the candidacy (every tied one) with the most votes in the town. A base town has
    `share_t0` >= 0.05, tested on the exact ratio (`votes * 20 >= valid`).
    """
    totals = votes.group_by("cd_ibge").agg(
        pl.col("votes").sum().alias("valid_t0"), pl.col("votes").max().alias("top_votes")
    )
    mine = (
        link.select("deputy_id", "sq")
        .join(votes.select("sq", "cd_ibge", pl.col("votes").alias("votes_t0")), on="sq")
        .join(totals, on="cd_ibge")
        .join(candidacies.select("sq", pl.col("elected").alias("elected_t0")), on="sq")
    )
    base = mine.filter(
        (pl.col("valid_t0") > 0)
        & (pl.col("votes_t0") > 0)
        & (pl.col("votes_t0") * BASE_INVERSE >= pl.col("valid_t0"))
    )
    return base.select(
        "deputy_id",
        "sq",
        "cd_ibge",
        "votes_t0",
        "valid_t0",
        (pl.col("votes_t0") / pl.col("valid_t0")).alias("share_t0"),
        (pl.col("votes_t0") == pl.col("top_votes")).alias("top_t0"),
        pl.col("elected_t0").fill_null(False),
    ).sort("deputy_id", "cd_ibge")


def next_election(
    base: pl.DataFrame,
    linked: pl.DataFrame,
    cand1: pl.DataFrame,
    votes1: pl.DataFrame,
) -> tuple[pl.DataFrame, int]:
    """Add `ran_t1`, `votes_t1`, `valid_t1`, `share_t1` and `d_share` to the base pairs.

    `linked`: `sq`, `uf`, `cpf` of the t0 candidacies linked to a deputy id. `cand1`: `sq`,
    `uf`, `cpf` of the t1 federal-deputy candidacies; `votes1`: `uf`, `sq`, `cd_ibge`,
    `votes`. The link is the CPF in the same state (`link_to_t1`; the CPF stays in memory).
    `ran_t1` is true for a linked candidacy with statewide votes above 0. `share_t1` and
    `d_share` are null where `ran_t1` is false or the town's t1 valid votes are 0. Returns
    the frame and the number of t0 candidacies whose CPF cannot link.
    """
    t1_link, unlinked = ap.link_to_t1(linked.select("sq", "uf", "cpf"), cand1, votes1)
    totals = votes1.group_by("cd_ibge").agg(pl.col("votes").sum().alias("valid_t1"))
    own = votes1.select(
        pl.col("sq").alias("sq1"), "cd_ibge", pl.col("votes").alias("votes_in_town")
    )
    out = (
        base.join(t1_link, on="sq", how="left")
        .join(own, on=["sq1", "cd_ibge"], how="left")
        .join(totals, on="cd_ibge", how="left")
        .with_columns(pl.col("ran_t1").fill_null(False))
    )
    ran = pl.col("ran_t1")
    out = out.with_columns(
        pl.when(ran).then(pl.col("votes_in_town").fill_null(0)).alias("votes_t1"),
    ).with_columns(
        pl.when(ran & (pl.col("valid_t1").fill_null(0) > 0))
        .then(pl.col("votes_t1") / pl.col("valid_t1"))
        .alias("share_t1")
    )
    out = out.with_columns((pl.col("share_t1") - pl.col("share_t0")).alias("d_share"))
    return out.drop("sq1", "votes_in_town"), unlinked


# --- Speech columns


def speech_cols(keys: pl.DataFrame, towns: pl.DataFrame, dy: pl.DataFrame) -> pl.DataFrame:
    """Add `spoke`, `speeches_deputy`, `mentions` and `mention` to rows with `deputy_id`,
    `cd_ibge` and `year`.

    `spoke`: the deputy has a row in `deputy_years` that year; `speeches_deputy` its
    `speeches` (0 if none); `mentions`: `speeches` of `towns` for the deputy, town and
    year (0 if no row); `mention`: `mentions` > 0.
    """
    spoken = dy.select("deputy_id", "year", pl.col("speeches").alias("_speeches"))
    named = towns.select("deputy_id", "cd_ibge", "year", pl.col("speeches").alias("_mentions"))
    return (
        keys.join(spoken, on=["deputy_id", "year"], how="left")
        .join(named, on=["deputy_id", "cd_ibge", "year"], how="left")
        .with_columns(
            pl.col("_speeches").is_not_null().alias("spoke"),
            pl.col("_speeches").fill_null(0).alias("speeches_deputy"),
            pl.col("_mentions").fill_null(0).alias("mentions"),
        )
        .with_columns((pl.col("mentions") > 0).alias("mention"))
        .drop("_speeches", "_mentions")
    )


# --- Rain


class Rain(NamedTuple):
    codes: list[str]
    precip: np.ndarray  # (towns, months), NaN where a month is missing or null
    z: np.ndarray  # the 12-month anomaly (`spi_like`), NaN where it cannot be read
    p99: np.ndarray  # (towns,), NaN where null


def anomaly(precip: np.ndarray) -> np.ndarray:
    """`spi_like` of the rows, NaN where a 12-month window holds a missing month.

    A town with a missing month in the 1981-2010 normal gets no anomaly at all: the normal
    would be wrong. Later missing months only blank the windows that contain them.
    """
    n, months = precip.shape
    if n == 0:
        return np.zeros((0, months))
    bad = np.isnan(precip)
    z = rain_exposure.spi_like(np.where(bad, 0.0, precip), RAIN_FIRST)
    window = rain_exposure.SPI_MONTHS
    counts = np.concatenate([np.zeros((n, 1)), np.cumsum(bad, axis=1)], axis=1)
    inside = counts[:, window:] - counts[:, : months - window + 1]
    z[:, window - 1 :] = np.where(inside > 0, np.nan, z[:, window - 1 :])
    normal = rain_exposure.normal_columns(months, RAIN_FIRST)
    z[bad[:, normal].any(axis=1)] = np.nan
    return z


def rain_arrays(monthly: pl.DataFrame, p99: pl.DataFrame, codes: list[str]) -> Rain:
    """Monthly precipitation (1981-2024) and `p99_mm` of the `codes` towns as arrays.

    A town or month missing from `monthly`, or with a null `precip_mm`, is NaN.
    """
    precip = np.full((len(codes), RAIN_MONTHS), np.nan)
    index = pl.DataFrame({"cd_ibge": codes}, schema={"cd_ibge": pl.Utf8}).with_row_index("row")
    cells = (
        monthly.filter(pl.col("precip_mm").is_not_null() & pl.col("precip_mm").is_not_nan())
        .join(index, on="cd_ibge", how="inner")
        .select(
            pl.col("row"),
            ((pl.col("year") - RAIN_FIRST) * 12 + pl.col("month") - 1).alias("col"),
            "precip_mm",
        )
        .filter(pl.col("col").is_between(0, RAIN_MONTHS - 1))
    )
    if cells.height:
        precip[cells["row"].to_numpy(), cells["col"].to_numpy()] = cells["precip_mm"].to_numpy()
    limits = np.full(len(codes), np.nan)
    have = (
        index.join(p99.drop_nulls("p99_mm"), on="cd_ibge", how="inner")
        .select("row", "p99_mm")
        .unique(subset="row")
    )
    if have.height:
        limits[have["row"].to_numpy()] = have["p99_mm"].to_numpy()
    return Rain(codes, precip, anomaly(precip), limits)


def _known(frame: pl.DataFrame, known: np.ndarray, columns: list[str]) -> pl.DataFrame:
    """Null the `columns` of the rows where `known` is false."""
    flagged = frame.with_columns(pl.Series("_known", known))
    return flagged.with_columns(
        pl.when(pl.col("_known")).then(pl.col(c)).otherwise(None).alias(c) for c in columns
    ).drop("_known")


def rain_year(rain: Rain, years: list[int]) -> pl.DataFrame:
    """Per town and year: `shock`, `months_above_p99`, `max_ratio`, `drought`.

    `months_above_p99`: months of the year with `precip_mm` > `p99_mm`; `shock`: that is
    above 0; `max_ratio`: the largest `precip_mm / p99_mm`; `drought`: the longest run of
    consecutive months of the year with the 12-month anomaly below `DROUGHT_Z` is at least
    `DROUGHT_MONTHS`. A town-year with a missing `precip_mm` month or a null `p99_mm` has
    all four null.
    """
    schema = {
        "cd_ibge": pl.Utf8,
        "year": pl.Int64,
        "shock": pl.Boolean,
        "months_above_p99": pl.Int64,
        "max_ratio": pl.Float64,
        "drought": pl.Boolean,
    }
    parts = [pl.DataFrame(schema=schema)]
    for year in years:
        cols = slice((year - RAIN_FIRST) * 12, (year - RAIN_FIRST) * 12 + 12)
        precip, z = rain.precip[:, cols], rain.z[:, cols]
        known = ~np.isnan(precip).any(axis=1) & ~np.isnan(rain.p99)
        with np.errstate(invalid="ignore", divide="ignore"):
            months_above = (precip > rain.p99[:, None]).sum(axis=1)
            ratio = np.max(precip / rain.p99[:, None], axis=1)
        ratio = np.where(known & (rain.p99 > 0) & np.isfinite(ratio), ratio, np.nan)
        streak = rain_exposure.longest_run(z < rain_exposure.DROUGHT_Z)
        frame = pl.DataFrame(
            {
                "cd_ibge": rain.codes,
                "year": [year] * len(rain.codes),
                "shock": months_above > 0,
                "months_above_p99": months_above.astype(np.int64),
                "max_ratio": ratio,
                "drought": streak >= rain_exposure.DROUGHT_MONTHS,
            },
            schema=schema,
        )
        frame = frame.with_columns(pl.col("max_ratio").fill_nan(None))
        parts.append(_known(frame, known, ["shock", "months_above_p99", "drought"]))
    return pl.concat(parts)


def term_window(t0: int) -> tuple[int, int]:
    """First and last month column of the term (index from January `RAIN_FIRST`): January
    t0 + 1 to September t0 + 4 (the month before the October election), and for t0 = 2022
    January 2023 to December 2024, where the rain ends."""
    first = (t0 + 1 - RAIN_FIRST) * 12
    if t0 + 4 > LAST_YEAR:
        return first, RAIN_MONTHS - 1
    return first, (t0 + 4 - RAIN_FIRST) * 12 + SEPTEMBER - 1


def rain_term(rain: Rain, t0: int) -> pl.DataFrame:
    """Per town: `shock_term`, `term_months`, `drought_term` of the term of `t0`.

    `shock_term`: any month of the term window (`term_window`) above `p99_mm`;
    `term_months`: the months of the window with a `precip_mm`; `drought_term`: the drought
    rule over the window's months. Null where a month of the window is missing or `p99_mm`
    is null.
    """
    first, last = term_window(t0)
    precip, z = rain.precip[:, first : last + 1], rain.z[:, first : last + 1]
    expected = last - first + 1
    months = (~np.isnan(precip)).sum(axis=1)
    known = (months == expected) & ~np.isnan(rain.p99)
    with np.errstate(invalid="ignore"):
        shock = (precip > rain.p99[:, None]).any(axis=1)
    drought = rain_exposure.longest_run(z < rain_exposure.DROUGHT_Z) >= rain_exposure.DROUGHT_MONTHS
    frame = pl.DataFrame(
        {
            "cd_ibge": rain.codes,
            "shock_term": shock,
            "term_months": months.astype(np.int64),
            "drought_term": drought,
        },
        schema={
            "cd_ibge": pl.Utf8,
            "shock_term": pl.Boolean,
            "term_months": pl.Int64,
            "drought_term": pl.Boolean,
        },
    )
    return _known(frame, known, ["shock_term", "drought_term"])


# --- Money (author names and codes in memory only)


class Money(NamedTuple):
    payments: pl.DataFrame  # deputy_id, cd_ibge, year, value, pix_value (floored at 0)
    linked_ids: list[int]  # deputy ids with at least one linked author
    counts: dict[str, Any]


def money(
    paid: pl.DataFrame,
    years_by_author: pl.DataFrame,
    candidacies: pl.DataFrame,
    senators: pl.DataFrame,
    extra_names: pl.DataFrame,
    deputy_link: pl.DataFrame,
    t0: int,
) -> Money:
    """The individual amendment payments of the term, by the deputy id of their author.

    The author assembly is `amendments_panel`'s `link_cycle`, with the payment window of years
    t0 + 1 to t0 + 5: authors are (`code`, normalised name) of the payments in the window who
    have an individual amendment of the legislature (`Ano da Emenda` t0 + 2 to t0 + 5,
    `current_authors`); `top_uf` is the state that got most of their money; they are linked by
    `author_link` to every t0 federal-deputy candidacy (`candidacies`: `sq`, `uf`, `name_urn`,
    `name_full`) with `extra_names` (the Câmara `nome` of the linked deputy, as another name of
    its candidacy) and the senators. An author linked to a candidacy that has a deputy id
    (`deputy_link`: `deputy_id`, `sq`) gives that deputy id its payments; one linked to a
    candidacy with no deputy id is counted (`authors_no_deputy`) and its payments are not used.

    `paid`: individual payments (`amendment`, `code`, `author`, `ym`, `value`, `recipient_uf`,
    `cd_ibge`, `pix`). The sums per deputy id, town and calendar year include refunds and are
    floored at 0.
    """
    cycle = ap.CYCLES[CYCLE[t0]]
    year = pl.col("ym") // 100
    mine = paid.filter(year.is_between(t0 + 1, t0 + 5)).with_columns(pl.col("code").fill_null(""))
    mine = ap.with_norm(mine, "author", "name_norm")
    current = (
        ap.with_norm(
            ap.current_authors(years_by_author, cycle).with_columns(pl.col("code").fill_null("")),
            "author",
            "name_norm",
        )
        .select("code", "name_norm")
        .unique()
    )
    keys = ["code", "name_norm"]
    kept = mine.join(current, on=keys, how="semi")
    authors = (
        kept.group_by(keys)
        .agg(pl.col("author").min().alias("name"))
        .sort(keys)
        .with_row_index("aid")
    )
    empty = {
        "authors": authors.height,
        "authors_linked": 0,
        "authors_no_deputy": 0,
        "senators": 0,
        "ambiguous": 0,
        "unmatched": authors.height,
        "money_share": None,
    }
    no_payments = pl.DataFrame(
        schema={
            "deputy_id": pl.Int64,
            "cd_ibge": pl.Utf8,
            "year": pl.Int64,
            "value": pl.Float64,
            "pix_value": pl.Float64,
        }
    )
    if authors.height == 0:
        return Money(no_payments, [], empty)
    rows = kept.join(authors.select("aid", *keys), on=keys, how="inner")
    authors = authors.join(ap.top_uf(rows), on="aid", how="left")
    names = candidacies.select("sq", "uf", "name_urn", "name_full")
    names = pl.concat([names, extra_names.select(names.columns)])
    link, counts = ap.author_link(authors.select("aid", "name", "top_uf"), names, senators)
    valued = rows.join(link, on="aid", how="inner")
    with_id = valued.join(deputy_link.select("deputy_id", "sq"), on="sq", how="left")
    is_deputy = pl.col("kind") == "deputy"
    mapped = with_id.filter(is_deputy & pl.col("deputy_id").is_not_null())

    def total(frame: pl.DataFrame) -> float:
        return float(frame["value"].sum()) if frame.height else 0.0

    pool = total(valued) - total(valued.filter(pl.col("kind") == "senator"))
    author_ids = link.filter(is_deputy).join(deputy_link.select("deputy_id", "sq"), on="sq")
    linked = int(author_ids.height)
    sums = (
        mapped.filter(pl.col("cd_ibge").is_not_null())
        .group_by("deputy_id", "cd_ibge", (pl.col("ym") // 100).alias("year"))
        .agg(
            pl.col("value").sum().alias("value"),
            pl.col("value").filter(pl.col("pix")).sum().alias("pix_value"),
        )
        .with_columns(
            pl.col("value").clip(lower_bound=0.0), pl.col("pix_value").clip(lower_bound=0.0)
        )
        .select(list(no_payments.columns))
        .sort("deputy_id", "cd_ibge", "year")
    )
    return Money(
        sums,
        sorted(author_ids["deputy_id"].unique().to_list()),
        {
            "authors": counts["authors"],
            "authors_linked": linked,
            "authors_no_deputy": counts["deputies"] - linked,
            "senators": counts["senators"],
            "ambiguous": counts["ambiguous"],
            "unmatched": counts["unmatched"],
            "money_share": total(mapped) / pool if pool else None,
        },
    )


def pay_columns(keys: pl.DataFrame, payments: pl.DataFrame, linked_ids: list[int]) -> pl.DataFrame:
    """Add `author_linked`, `paid_now`, `paid_now_any`, `paid_next`, `paid_next_any` and
    `pix_next` to rows with `deputy_id`, `cd_ibge` and `year`.

    `paid_now` is the sum in the year, `paid_next` the sum in the next year, `pix_next` the
    Pix part of it; 0 where there is no payment, null where `author_linked` is false.
    """
    now = payments.select("deputy_id", "cd_ibge", "year", pl.col("value").alias("_now"))
    nxt = payments.select(
        "deputy_id",
        "cd_ibge",
        (pl.col("year") - 1).alias("year"),
        pl.col("value").alias("_next"),
        pl.col("pix_value").alias("_pix"),
    )
    out = (
        keys.join(now, on=["deputy_id", "cd_ibge", "year"], how="left")
        .join(nxt, on=["deputy_id", "cd_ibge", "year"], how="left")
        .with_columns(pl.col("deputy_id").is_in(linked_ids).alias("author_linked"))
    )
    linked = pl.col("author_linked")

    def known(column: str) -> pl.Expr:
        return pl.when(linked).then(pl.col(column).fill_null(0.0)).otherwise(None)

    return (
        out.with_columns(
            known("_now").alias("paid_now"),
            known("_next").alias("paid_next"),
            known("_pix").alias("pix_next"),
        )
        .with_columns(
            (pl.col("paid_now") > 0).alias("paid_now_any"),
            (pl.col("paid_next") > 0).alias("paid_next_any"),
        )
        .drop("_now", "_next", "_pix")
    )


# --- Checks


def _profile(check: str, counts: dict[tuple[str, str], int]) -> None:
    write_profile(check, counts or {("all", "ok"): 0})


def check_rain(p99: pl.DataFrame) -> None:
    """A town with more than one `p99_mm` stops the build."""
    per_town = p99.group_by("cd_ibge").agg(pl.col("p99_mm").n_unique().alias("n"))
    bad = per_town.filter(pl.col("n") > 1).height
    if bad:
        _profile(
            "deputy_base_rain",
            {
                ("all", "inconsistent"): bad,
                ("all", "ok"): per_town.height - bad,
            },
        )
        raise BuildError(f"{bad} of {per_town.height} towns have more than one p99_mm")


def check_regions(pairs: pl.DataFrame, t0: int) -> None:
    """A town of `pairs` with no `rgint` (missing from the DTB) stops the build."""
    missing = pairs.filter(pl.col("rgint").is_null() | (pl.col("rgint") == ""))
    if missing.height:
        _profile(
            "deputy_base_region",
            {
                (str(t0), "not_in_reference"): missing["cd_ibge"].n_unique(),
                (str(t0), "ok"): pairs["cd_ibge"].n_unique() - missing["cd_ibge"].n_unique(),
            },
        )
        raise BuildError(
            f"{t0}: {missing['cd_ibge'].n_unique()} towns of the pairs have no intermediate region"
        )


def check_outputs(tables: dict[str, pl.DataFrame], explore: frozenset[str]) -> None:
    """Columns as in the contract; no pair or pair-year twice; every `cd_ibge` in an
    exploration list; `share_t0` from 0.05 to 1; no negative payment column."""
    for name, schema in OUTPUTS.items():
        if tables[name].columns != list(schema):
            raise BuildError(f"{name}: columns differ from the contract")
    pairs, years, pre = (
        tables["pairs.parquet"],
        tables["pair_years.parquet"],
        tables["pre_pair_years.parquet"],
    )
    found: dict[tuple[str, str], int] = {}

    def add(period: object, category: str, n: int) -> None:
        if n:
            found[(str(period), category)] = found.get((str(period), category), 0) + n

    for t0 in sorted(pairs["t0"].unique().to_list()):
        part = pairs.filter(pl.col("t0") == t0)
        add(
            t0,
            "duplicate",
            int(part.select(pl.struct("deputy_id", "cd_ibge").is_duplicated().sum()).item()),
        )
        add(t0, "not_in_reference", sum(1 for c in part["cd_ibge"] if c not in explore))
        low_or_high = (pl.col("share_t0") < BASE_SHARE) | (pl.col("share_t0") > 1)
        add(t0, "out_of_range", part.filter(low_or_high | pl.col("share_t0").is_null()).height)
    for t0 in sorted(years["t0"].unique().to_list()):
        part = years.filter(pl.col("t0") == t0)
        keys = pl.struct("deputy_id", "cd_ibge", "year")
        add(t0, "duplicate", int(part.select(keys.is_duplicated().sum()).item()))
        add(t0, "not_in_reference", sum(1 for c in part["cd_ibge"] if c not in explore))
        negative = pl.any_horizontal(pl.col(c) < 0 for c in PAYMENT_COLUMNS)
        add(t0, "out_of_range", part.filter(negative.fill_null(False)).height)
    keys = pl.struct("deputy_id", "cd_ibge", "year")
    add("all", "duplicate", int(pre.select(keys.is_duplicated().sum()).item()))
    add("all", "not_in_reference", sum(1 for c in pre["cd_ibge"] if c not in explore))
    if found:
        found.setdefault(("all", "ok"), pairs.height + years.height + pre.height)
        _profile("deputy_base_output", found)
        raise BuildError(
            "output checks failed: "
            + ", ".join(f"{p} {c}={n}" for (p, c), n in sorted(found.items()) if c != "ok")
        )


# --- Assembly of one term


class Term(NamedTuple):
    t0: int
    base: pl.DataFrame  # all-town base pairs with the t1 columns; `sq` kept
    candidacies: pl.DataFrame  # t0 federal-deputy candidacies (`cpf` in memory only)
    votes: pl.DataFrame
    link: DeputyLink
    money: Money
    t1_unlinked: int


def _candidacies(store: Store, entry: dict[str, Any], tmp_dir: Path, *, with_cpf: bool):
    path = _fetch(store, entry, tmp_dir)
    try:
        return ap.read_candidacies(path, tmp_dir, with_cpf=with_cpf)
    finally:
        path.unlink(missing_ok=True)


def _votes(store: Store, entry: dict[str, Any], tmp_dir: Path, munis: pl.DataFrame):
    path = _fetch(store, entry, tmp_dir)
    try:
        return ap.read_votes(path, tmp_dir, munis)
    finally:
        path.unlink(missing_ok=True)


def _share(part: int, whole: int) -> str:
    return f"{part / whole:.4f}" if whole else "n/a"


def _per_year(counts: dict[int, Any], fmt: str = "") -> str:
    return ",".join(f"{y}:{n:{fmt}}" for y, n in sorted(counts.items())) or "none"


def link_row(t0: int, term: Term) -> dict[str, Any]:
    c, m = term.link.counts, term.money.counts
    return {
        "t0": t0,
        "deputies": c["deputies"],
        "linked_civil": c["linked_civil"],
        "linked_ballot": c["linked_ballot"],
        "unlinked": c["unlinked"],
        "double_links": c["double_links"],
        "speeches_all": c["speeches_all"],
        "speeches_linked": c["speeches_linked"],
        "speech_share": c["speeches_linked"] / c["speeches_all"] if c["speeches_all"] else None,
        "authors": m["authors"],
        "authors_linked": m["authors_linked"],
        "authors_no_deputy": m["authors_no_deputy"],
        "senators": m["senators"],
        "ambiguous": m["ambiguous"],
        "unmatched": m["unmatched"],
        "money_share": m["money_share"],
        "t1_unlinked_cpfs": term.t1_unlinked,
    }


def term_pairs(
    term: Term,
    explore: frozenset[str],
    place: pl.DataFrame,
    rain_t: pl.DataFrame,
) -> pl.DataFrame:
    """The exploration-half base pairs of a term with the town's region and term rain.

    `place`: `cd_ibge`, `uf`, `rgint`; `rain_t`: `rain_term` of the towns.
    """
    half = term.base.filter(pl.col("cd_ibge").is_in(sorted(explore)))
    joined = (
        half.join(place, on="cd_ibge", how="left")
        .join(rain_t, on="cd_ibge", how="left")
        .with_columns(
            pl.lit(term.t0).alias("t0"),
            pl.col("deputy_id").is_in(term.money.linked_ids).alias("author_linked"),
        )
    )
    return _typed(joined, PAIRS_SCHEMA, "pairs").sort("t0", "deputy_id", "cd_ibge")


def term_pair_years(
    t0: int,
    pairs: pl.DataFrame,
    towns: pl.DataFrame,
    dy: pl.DataFrame,
    rain_y: pl.DataFrame,
    payments: pl.DataFrame,
    linked_ids: list[int],
) -> pl.DataFrame:
    """One row per pair and term year, with the speech, rain and money columns."""
    years = pl.DataFrame({"year": list(range(t0 + 1, min(t0 + 4, LAST_YEAR) + 1))}).cast(
        {"year": pl.Int64}
    )
    keys = pairs.select("t0", "deputy_id", "cd_ibge", "uf", "rgint").join(years, how="cross")
    out = speech_cols(keys, towns, dy)
    out = out.join(rain_y, on=["cd_ibge", "year"], how="left")
    out = pay_columns(out, payments, linked_ids)
    return _typed(out, PAIR_YEARS_SCHEMA, "pair_years").sort("t0", "deputy_id", "cd_ibge", "year")


def pre_period(
    deputies: pl.DataFrame,
    names: pl.DataFrame,
    term: Term,
    explore: frozenset[str],
    uf_of: pl.DataFrame,
    towns: pl.DataFrame,
    dy: pl.DataFrame,
) -> tuple[pl.DataFrame, dict[str, int]]:
    """The 2011-2014 speech columns of the legislature-54 deputies at their 2014 bases.

    `term` is the t0 = 2014 term (candidacies and votes); the legislature-54 deputies are
    linked to a 2014 federal-deputy candidacy by the same rule, and their bases are their
    2014 base towns in the exploration half. No rain, money or vote column.
    """
    link = link_deputies(deputies, names, term.candidacies)
    base = base_votes(term.votes, link.link, term.candidacies)
    half = base.filter(pl.col("cd_ibge").is_in(sorted(explore)))
    years = pl.DataFrame({"year": list(range(PRE_YEARS[0], PRE_YEARS[1] + 1))}).cast(
        {"year": pl.Int64}
    )
    keys = half.select("deputy_id", "cd_ibge").join(years, how="cross")
    rows = speech_cols(keys, towns, dy).join(uf_of, on="cd_ibge", how="left")
    out = _typed(rows, PRE_SCHEMA, "pre_pair_years").sort("deputy_id", "cd_ibge", "year")
    counts = {
        "deputies": link.counts["deputies"],
        "linked": link.link.height,
        "pairs": half.height,
        "pair_years": out.height,
        "spoke": int(out["spoke"].sum() or 0),
    }
    return out, counts


# --- Build


def tse_entries(manifest: dict[str, Any]) -> dict[tuple[str, int], dict[str, Any]]:
    """The `tse_general` zips the build reads, by (kind, year)."""
    out: dict[tuple[str, int], dict[str, Any]] = {}
    for year in TSE_YEARS:
        out[("consulta_cand", year)] = _file(manifest, f"/consulta_cand_{year}.zip")
    for year in VOTE_YEARS:
        out[("votacao_candidato_munzona", year)] = _file(
            manifest, f"/votacao_candidato_munzona_{year}.zip"
        )
    return out


def build(
    store: Store,
    general_manifest: dict[str, Any],
    chamber_manifest: dict[str, Any],
    speech_manifests: list[dict[str, Any]],
    towns_manifest: dict[str, Any],
    cgu_manifest: dict[str, Any],
    rain_manifest: dict[str, Any],
    municipalities_manifest: dict[str, Any],
    dtb_manifest: dict[str, Any],
    *,
    derived_root: str,
    tmp_dir: Path,
    code_commit: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build the four parquet files into `<derived_root><hash>/`; return the manifest.

    The caller writes the manifest when `status` is `created`. Everything is built and
    checked locally; nothing is uploaded unless every check has passed, and no sealed folder
    is created or read.
    """
    names = sorted(str(m.get("dataset")) for m in speech_manifests)
    expected = [f"camara_speeches_{n}" for n in SPEECH_LEGISLATURES]
    if names != expected:
        raise BuildError(f"expected the acquires {expected}, got {names}")
    by_leg = {
        leg: m
        for leg, m in zip(
            SPEECH_LEGISLATURES,
            sorted(speech_manifests, key=lambda m: str(m.get("dataset"))),
            strict=True,
        )
    }
    explore, split_shas = read_lists(store)
    general = tse_entries(general_manifest)
    chamber_entry = _file(chamber_manifest, "/deputados.csv")
    deputy_entries = {leg: _file(m, "/deputies.parquet") for leg, m in by_leg.items()}
    towns_entry = _file(towns_manifest, "/towns.parquet")
    dy_entry = _file(towns_manifest, "/deputy_years.parquet")
    cgu_entry = _file(cgu_manifest, "/EmendasParlamentares.zip")
    monthly_entry = _file(rain_manifest, "/rain_monthly.parquet")
    p99_entry = _file(rain_manifest, "/rain_exposure.parquet")
    muni_entry = _file(municipalities_manifest, "/municipalities.parquet")
    dtb_entry = _file(dtb_manifest, "/DTB_2024.zip")
    entries = [
        *general.values(),
        chamber_entry,
        *deputy_entries.values(),
        towns_entry,
        dy_entry,
        cgu_entry,
        monthly_entry,
        p99_entry,
        muni_entry,
        dtb_entry,
    ]
    hashed = input_hash(entries, split_shas)
    derived_prefix = f"{derived_root}{hashed}/"
    if store.exists(derived_prefix + MANIFEST_NAME):
        existing = json.loads(store.read_bytes(derived_prefix + MANIFEST_NAME))
        existing["status"] = "unchanged"
        return existing

    munis = read_parquet_typed(store, muni_entry, tmp_dir, MUNICIPALITY_COLUMNS)
    tse_munis = munis.filter(pl.col("cd_tse").is_not_null())
    twice = int(tse_munis["cd_tse"].is_duplicated().sum())
    if twice:
        _profile(
            "deputy_base_muni",
            {("all", "duplicate"): twice, ("all", "ok"): tse_munis.height - twice},
        )
        raise BuildError(f"municipalities: {twice} rows share a cd_tse")
    towns = read_parquet_typed(store, towns_entry, tmp_dir, TOWNS_COLUMNS)
    dy = read_parquet_typed(store, dy_entry, tmp_dir, DEPUTY_YEARS_COLUMNS)
    deputies = {
        leg: read_parquet_typed(store, e, tmp_dir, DEPUTY_COLUMNS)
        .group_by("deputy_id")
        .agg(pl.col("speeches").sum())
        for leg, e in deputy_entries.items()
    }
    chamber_path = _fetch(store, chamber_entry, tmp_dir)
    try:
        chamber = read_deputados(chamber_path)
    finally:
        chamber_path.unlink(missing_ok=True)
    dtb_path = _fetch(store, dtb_entry, tmp_dir)
    try:
        regions = dtb_regions(dtb_path)
    finally:
        dtb_path.unlink(missing_ok=True)
    place = munis.select("cd_ibge", "uf").join(regions, on="cd_ibge", how="left")

    # CGU payments: individual, with the recipient town.
    cgu_path = _fetch(store, cgu_entry, tmp_dir)
    try:
        raw = ap.read_cgu(cgu_path)
        years, year_stats = ap.read_amendment_years(cgu_path)
    finally:
        cgu_path.unlink(missing_ok=True)
    individual, stats = ap.parse_payments(raw)
    del raw
    ap.check_payment_stats(stats)
    years_by_author = ap.author_years(individual, years)
    windowed = individual.filter((pl.col("ym") // 100).is_between(PAY_FIRST, PAY_LAST))
    del individual
    paid, dropped = ap.match_recipients(windowed, munis.select("cd_ibge", "uf", "name_ibge"))

    terms: dict[int, Term] = {}
    for t0 in TERMS:
        terms[t0] = _term(
            t0, store, general, chamber, deputies[LEGISLATURE[t0]], tse_munis, paid,
            years_by_author, tmp_dir,
        )  # fmt: skip

    p99 = read_parquet_typed(store, p99_entry, tmp_dir, P99_COLUMNS)
    check_rain(p99)
    one_p99 = p99.group_by("cd_ibge").agg(pl.col("p99_mm").first())
    half_ids = sorted(explore)
    codes = sorted(
        {
            c
            for t in terms.values()
            for c in t.base.filter(pl.col("cd_ibge").is_in(half_ids))["cd_ibge"]
        }
    )
    monthly = read_parquet_typed(store, monthly_entry, tmp_dir, RAIN_COLUMNS)
    rain = rain_arrays(monthly.filter(pl.col("cd_ibge").is_in(codes)), one_p99, codes)
    del monthly

    pair_tables: list[pl.DataFrame] = []
    year_tables: list[pl.DataFrame] = []
    link_rows: list[dict[str, Any]] = []
    notes: list[str] = []
    rain_all = rain_year(rain, list(range(PAY_FIRST, LAST_YEAR + 1)))
    for t0, term in terms.items():
        pairs = term_pairs(term, explore, place, rain_term(rain, t0))
        check_regions(pairs, t0)
        year_rows = term_pair_years(
            t0, pairs, towns, dy, rain_all, term.money.payments, term.money.linked_ids
        )
        pair_tables.append(pairs)
        year_tables.append(year_rows)
        link_rows.append(link_row(t0, term))
        notes.append(_term_notes(term, pairs, year_rows))

    pre, pre_counts = pre_period(
        deputies[PRE_LEGISLATURE],
        chamber,
        terms[2014],
        explore,
        place.select("cd_ibge", "uf"),
        towns,
        dy,
    )
    notes.append(
        f"pre-period {PRE_YEARS[0]}-{PRE_YEARS[1]}: legislature-{PRE_LEGISLATURE} "
        f"deputies={pre_counts['deputies']}, linked to a 2014 candidacy={pre_counts['linked']}, "
        f"pairs={pre_counts['pairs']}, pair_years={pre_counts['pair_years']}, "
        f"with spoke={pre_counts['spoke']}"
    )
    notes.append(
        f"recipient rows with no municipality={_per_year(dropped['no_municipality'])}; "
        f"unmatched={_per_year(dropped['unmatched'])}; "
        f"amendment rows without code={year_stats['skipped']}"
    )

    tables = {
        "pairs.parquet": pl.concat(pair_tables),
        "pair_years.parquet": pl.concat(year_tables),
        "pre_pair_years.parquet": pre,
        "link.parquet": pl.DataFrame(link_rows, schema=LINK_SCHEMA),
    }
    tables = {n: _typed(f, OUTPUTS[n], n) for n, f in tables.items()}
    tables["pairs.parquet"] = tables["pairs.parquet"].sort("t0", "deputy_id", "cd_ibge")
    tables["pair_years.parquet"] = tables["pair_years.parquet"].sort(
        "t0", "deputy_id", "cd_ibge", "year"
    )
    check_outputs(tables, explore)

    out_dir = tmp_dir / "derived"
    out_dir.mkdir(exist_ok=True)
    local: list[Path] = []
    for name, frame in tables.items():
        dest = out_dir / name
        frame.write_parquet(dest)
        local.append(dest)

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
            for m in (
                general_manifest,
                chamber_manifest,
                *speech_manifests,
                towns_manifest,
                cgu_manifest,
                rain_manifest,
                municipalities_manifest,
                dtb_manifest,
            )
        ],
        notes="; ".join(notes),
        code_commit=code_commit,
        created_at=created_at,
    )


def _term(
    t0: int,
    store: Store,
    general: dict[tuple[str, int], dict[str, Any]],
    chamber: pl.DataFrame,
    deputies: pl.DataFrame,
    tse_munis: pl.DataFrame,
    paid: pl.DataFrame,
    years_by_author: pl.DataFrame,
    tmp_dir: Path,
) -> Term:
    """The link, the bases, the next election and the money of one term."""
    old = _candidacies(store, general[("consulta_cand", t0 - 4)], tmp_dir, with_cpf=False)
    cand0 = _candidacies(store, general[("consulta_cand", t0)], tmp_dir, with_cpf=True)
    cand1 = _candidacies(store, general[("consulta_cand", t0 + 4)], tmp_dir, with_cpf=True)
    dep0 = cand0.filter(pl.col("cargo") == ap.DEPUTY)
    twice = int(dep0["sq"].is_duplicated().sum())
    if twice:
        _profile(
            "deputy_base_cand",
            {(str(t0), "duplicate"): twice, (str(t0), "ok"): dep0.height - twice},
        )
        raise BuildError(f"{t0}: {twice} rows of the t0 candidates repeat a candidacy")
    link = link_deputies(deputies, chamber, dep0)
    votes0, _ = _votes(store, general[("votacao_candidato_munzona", t0)], tmp_dir, tse_munis)
    votes1, _ = _votes(store, general[("votacao_candidato_munzona", t0 + 4)], tmp_dir, tse_munis)
    base = base_votes(votes0, link.link, dep0)
    linked_cands = dep0.join(link.link.select("sq"), on="sq", how="semi")
    base, t1_unlinked = next_election(
        base,
        linked_cands.select("sq", "uf", "cpf"),
        cand1.filter(pl.col("cargo") == ap.DEPUTY).select("sq", "uf", "cpf"),
        votes1,
    )
    extra = (
        link.link.join(chamber.select("deputy_id", "nome"), on="deputy_id", how="inner")
        .join(dep0.select("sq", "uf"), on="sq", how="inner")
        .select(
            "sq",
            "uf",
            pl.col("nome").alias("name_urn"),
            pl.lit(None, dtype=pl.Utf8).alias("name_full"),
        )
    )
    paid_money = money(
        paid,
        years_by_author,
        dep0,
        ap._senators(old, cand0, t0),
        extra,
        link.link,
        t0,
    )
    return Term(t0, base, dep0.drop("cpf"), votes0, link, paid_money, t1_unlinked)


def _term_notes(term: Term, pairs: pl.DataFrame, year_rows: pl.DataFrame) -> str:
    c, m = term.link.counts, term.money.counts
    deputies = pairs["deputy_id"].n_unique()
    shock = year_rows["shock"]
    null_town_years = (
        year_rows.filter(pl.col("shock").is_null()).select("cd_ibge", "year").n_unique()
    )
    return (
        f"{term.t0}: deputies={c['deputies']}, linked_civil={c['linked_civil']}, "
        f"linked_ballot={c['linked_ballot']}, unlinked={c['unlinked']}, "
        f"double_links={c['double_links']}, speeches_all={c['speeches_all']}, "
        f"speeches_civil={c['speeches_civil']}, speeches_ballot={c['speeches_ballot']}, "
        f"speeches_unlinked={c['speeches_unlinked']}, "
        f"base_pairs_all_towns={term.base.height}, base_pairs_exploration={pairs.height}, "
        f"mean_base_towns_per_deputy="
        f"{pairs.height / deputies if deputies else 0:.2f}, pair_years={year_rows.height}, "
        f"pair_years_spoke={int(year_rows['spoke'].sum() or 0)}, "
        f"shock_known={shock.is_not_null().sum()}, shock_true={int(shock.sum() or 0)}, "
        f"town_years_null_shock={null_town_years}, "
        f"authors={m['authors']}, authors_linked={m['authors_linked']}, "
        f"authors_no_deputy={m['authors_no_deputy']}, senators={m['senators']}, "
        f"ambiguous={m['ambiguous']}, unmatched={m['unmatched']}, "
        f"money_share={'n/a' if m['money_share'] is None else format(m['money_share'], '.4f')}, "
        f"t1_unlinked_cpfs={term.t1_unlinked}"
    )
