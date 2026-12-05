"""Idea 0018's registered design: pure functions, no data read here.

Shares of a party group at a polling-place unit, the change between two elections, an OLS
of the change on a treatment with town fixed effects (standard errors clustered by town,
CR1) and randomisation inference that re-assigns the treatment within town. Plan:
confirm/pap/0018-flood-blame.md.

Party numbers are followed across elections with a frozen copy of `terrain.parties`
(mergers to 2023, and federations within one election), so a later edit there cannot
change this analysis; a test checks the copy against it.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass

import numpy as np
import polars as pl
from scipy import stats

MAYOR = 11
PRESIDENT = 1
GOVERNOR = 3
NON_VALID = (95, 96, 97, 98)  # blank, null and the TSE's other non-candidate codes
PTOL = 1e-12

# Frozen from terrain.parties on 2026-12-04: (year approved, absorbed number, number after).
MERGERS: tuple[tuple[int, str, str], ...] = (
    (2003, "18", "22"),
    (2003, "30", "22"),
    (2003, "41", "14"),
    (2006, "56", "22"),
    (2007, "26", "14"),
    (2019, "31", "19"),
    (2019, "44", "51"),
    (2019, "54", "65"),
    (2022, "25", "44"),
    (2022, "17", "44"),
    (2023, "90", "77"),
    (2023, "14", "25"),
    (2023, "51", "25"),
    (2023, "19", "20"),
)


class DesignError(ValueError):
    """The inputs break a rule of the plan."""


def successor(number: str, from_year: int, to_year: int) -> str:
    """Party `number` of the election in `from_year`, at the election in `to_year`: the
    mergers approved in from_year+1 .. to_year, one year at a time."""
    if to_year < from_year:
        raise DesignError("to_year is before from_year")
    by_year: dict[int, dict[str, str]] = {}
    for year, old, new in MERGERS:
        by_year.setdefault(year, {})[old] = new
    current = str(number)
    for year in sorted(by_year):
        if from_year < year <= to_year:
            current = by_year[year].get(current, current)
    return current


def federation_groups(pairs: Iterable[tuple[str | None, str | None]]) -> dict[str, str]:
    """Party -> `F<federation>` for the members of a federation of one election."""
    groups: dict[str, str] = {}
    for party, federation in pairs:
        if party is None or federation is None:
            continue
        party, federation = str(party).strip(), str(federation).strip()
        if not party or federation in ("", "-1"):
            continue
        group = "F" + federation
        if groups.setdefault(party, group) != group:
            raise DesignError("a party is in two federations of one election")
    return groups


def target_parties(party: str, from_year: int, to_year: int, groups: dict[str, str]) -> list[str]:
    """The parties of `to_year` that stand for `party` of `from_year`: its successor, and
    every other member of the successor's federation in `to_year`."""
    now = successor(party, from_year, to_year)
    group = groups.get(now)
    if group is None:
        return [now]
    return sorted({p for p, g in groups.items() if g == group} | {now})


# --- Results files (tse_results candidate_votes)


def _int(column: str) -> pl.Expr:
    return pl.col(column).cast(pl.Int64, strict=False)


def main_election(cv: pl.DataFrame, office: int = MAYOR) -> int:
    """The round-1 `cd_eleicao` with the most rows of `office` (the ordinary election)."""
    rows = (
        cv.filter((_int("cd_cargo") == office) & (_int("nr_turno") == 1))
        .group_by(_int("cd_eleicao").alias("e"))
        .len()
    )
    if rows.height == 0:
        raise DesignError("no first-round rows of the office")
    return int(rows.sort(["len", "e"], descending=[True, False])["e"][0])


def _votes(cv: pl.DataFrame) -> pl.Expr:
    if "qt_votos_nominais_validos" in cv.columns:
        valid = _int("qt_votos_nominais_validos")
        if "qt_votos_nominais" in cv.columns:
            return valid.fill_null(_int("qt_votos_nominais"))
        return valid
    return _int("qt_votos_nominais")


def mayor_winners(cv: pl.DataFrame) -> pl.DataFrame:
    """(`cd_ibge`, `party`): the winner of each town's ordinary mayoral election, from
    counted votes summed over zones in the deciding round (round 2 where the town has
    one, under the main election's code or the next, else round 1). A tie goes to the
    smaller `sq_candidato`."""
    main = main_election(cv)
    mayor = cv.filter(_int("cd_cargo") == MAYOR).with_columns(
        _int("cd_eleicao").alias("e"), _int("nr_turno").alias("t"), _votes(cv).alias("v")
    )
    round2 = mayor.filter((pl.col("t") == 2) & pl.col("e").is_in([main, main + 1]))
    runoff = round2["cd_ibge"].unique().implode()
    round1 = mayor.filter(
        (pl.col("e") == main) & (pl.col("t") == 1) & ~pl.col("cd_ibge").is_in(runoff)
    )
    totals = (
        pl.concat([round2, round1])
        .group_by("cd_ibge", "sq_candidato")
        .agg(pl.col("v").sum(), pl.col("nr_partido").first().str.strip_chars().alias("party"))
    )
    return (
        totals.sort(["cd_ibge", "v", "sq_candidato"], descending=[False, True, False])
        .unique(subset=["cd_ibge"], keep="first", maintain_order=True)
        .select("cd_ibge", "party")
    )


def mayor_candidacies(cv: pl.DataFrame) -> pl.DataFrame:
    """(`cd_ibge`, `party`): parties with a round-1 ordinary mayoral candidacy that has
    counted votes."""
    main = main_election(cv)
    return (
        cv.filter(
            (_int("cd_cargo") == MAYOR) & (_int("nr_turno") == 1) & (_int("cd_eleicao") == main)
        )
        .group_by("cd_ibge", pl.col("nr_partido").str.strip_chars().alias("party"))
        .agg(_votes(cv).sum().alias("v"))
        .filter(pl.col("v") > 0)
        .select("cd_ibge", "party")
        .unique()
    )


# --- Section votes (section_votes) to places


PLACE = ["cd_ibge", "nr_zona", "nr_local_votacao"]


def mayor_place_votes(sv: pl.DataFrame) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Round-1 ordinary mayoral votes by place.

    Returns (totals, parties): totals has `valid` (candidate votes not annulled in the
    results) and `cast` (every vote: candidate, blank, null, annulled) per place; parties
    has `party` (the mayoral number, which is the party number) and `votes` per place.
    """
    main = main_election(sv)
    rows = sv.filter(
        (_int("cd_cargo") == MAYOR) & (_int("nr_turno") == 1) & (_int("cd_eleicao") == main)
    ).with_columns(
        pl.col("cd_ibge").cast(pl.Utf8),
        _int("nr_zona").cast(pl.Int32).alias("nr_zona"),
        _int("nr_local_votacao").cast(pl.Int32).alias("nr_local_votacao"),
        _int("qt_votos").alias("q"),
    )
    valid = (pl.col("vote_type") == "candidate") & ~pl.col("annulled_in_results").fill_null(False)
    totals = rows.group_by(PLACE).agg(
        pl.col("q").filter(valid).sum().alias("valid"), pl.col("q").sum().alias("cast")
    )
    parties = (
        rows.filter(valid)
        .group_by(*PLACE, _int("nr_votavel").cast(pl.Utf8).alias("party"))
        .agg(pl.col("q").sum().alias("votes"))
    )
    return totals, parties


def unit_shares(
    units: pl.DataFrame,
    links: pl.DataFrame,
    totals: pl.DataFrame,
    parties: pl.DataFrame,
    targets: pl.DataFrame,
) -> pl.DataFrame:
    """(`unit`, `valid`, `cast`, `target`) for one election.

    `links` maps the election's places (PLACE) to `unit`; `targets` lists (`cd_ibge`,
    `party`) to count in the share. A unit sums every place linked to it. Units with no
    linked place have nulls.
    """
    linked = links.join(totals, on=PLACE, how="inner")
    tot = linked.group_by("unit").agg(pl.col("valid").sum(), pl.col("cast").sum())
    hit = (
        links.join(parties, on=PLACE, how="inner")
        .join(targets, on=["cd_ibge", "party"], how="inner")
        .group_by("unit")
        .agg(pl.col("votes").sum().alias("target"))
    )
    return (
        units.select("unit")
        .join(tot, on="unit", how="left")
        .join(hit, on="unit", how="left")
        .with_columns(
            pl.when(pl.col("valid").is_not_null())
            .then(pl.col("target").fill_null(0))
            .otherwise(None)
            .alias("target")
        )
    )


# --- The estimator


@dataclass(frozen=True)
class Fit:
    b: float
    se: float
    p_cluster: float
    q025: float
    q975: float
    n: int
    towns: int
    treated: int
    mean_control: float


def _demean(values: np.ndarray, group: np.ndarray) -> np.ndarray:
    _, inverse = np.unique(group, return_inverse=True)
    sums = np.bincount(inverse, weights=values)
    counts = np.bincount(inverse)
    return values - (sums / counts)[inverse]


def fe_ols(y: np.ndarray, d: np.ndarray, town: np.ndarray) -> Fit:
    """OLS of y on d with town fixed effects; CR1 errors clustered by town.

    By Frisch-Waugh-Lovell, b = sum(d~ y~) / sum(d~^2) with d~, y~ demeaned within town.
    The variance is G/(G-1) * (N-1)/(N-2) * sum_g (sum_i d~ e)^2 / (sum d~^2)^2, where e
    are the residuals and G the towns in the sample: pyfixest's default CRV1 (fixed effects
    nested in the clusters are not counted). The p value and the 95% interval use a t
    distribution with G-1 degrees of freedom. `towns` reports the towns with treatment
    variation, the ones that identify b; NaN estimates where fewer than 2 have it.
    """
    y, d = np.asarray(y, dtype=float), np.asarray(d, dtype=float)
    town = np.asarray(town)
    dt, yt = _demean(d, town), _demean(y, town)
    sxx = float(dt @ dt)
    _, inverse = np.unique(town, return_inverse=True)
    varying = np.bincount(inverse, weights=dt * dt) > PTOL
    g = int(varying.sum())
    n = int(len(y))
    treated = int(d.sum())
    control = y[d == 0]
    mean_control = float(control.mean()) if control.size else math.nan
    if sxx <= PTOL or g < 2:
        nan = math.nan
        return Fit(nan, nan, nan, nan, nan, n, g, treated, mean_control)
    b = float(dt @ yt) / sxx
    e = yt - b * dt
    scores = np.bincount(inverse, weights=dt * e)
    clusters = int(varying.size)
    factor = (clusters / (clusters - 1)) * ((n - 1) / (n - 2)) if n > 2 else math.nan
    se = math.sqrt(factor * float(scores @ scores)) / sxx
    tcrit = float(stats.t.ppf(0.975, clusters - 1))
    p = float(2 * stats.t.sf(abs(b / se), clusters - 1)) if se > 0 else math.nan
    return Fit(b, se, p, b - tcrit * se, b + tcrit * se, n, g, treated, mean_control)


def within_town_draws(
    y: np.ndarray, d: np.ndarray, town: np.ndarray, draws: int, seed: int
) -> np.ndarray:
    """The FE estimate under `draws` re-assignments of d, each a uniform permutation of d
    within town (the number treated in each town is kept). Generator PCG64(`seed`)."""
    y, d = np.asarray(y, dtype=float), np.asarray(d, dtype=float)
    town = np.asarray(town)
    yt = _demean(y, town)
    _, inverse = np.unique(town, return_inverse=True)
    order = np.argsort(inverse, kind="stable")
    grouped = inverse[order]
    rng = np.random.Generator(np.random.PCG64(seed))
    out = np.full(draws, np.nan)
    for i in range(draws):
        perm = order[np.lexsort((rng.random(len(y)), grouped))]
        dd = np.empty_like(d)
        dd[order] = d[perm]
        dt = _demean(dd, town)
        sxx = float(dt @ dt)
        if sxx > PTOL:
            out[i] = float(dt @ yt) / sxx
    return out


def ri_p(observed: float, b_draws: np.ndarray) -> float:
    """(1 + #{|draw| >= |observed|}) / (draws + 1), two-sided; NaN if not finite."""
    if not math.isfinite(observed):
        return math.nan
    with np.errstate(invalid="ignore"):
        hits = int(np.sum(np.abs(b_draws) >= abs(observed) - PTOL))
    return (1 + hits) / (b_draws.size + 1)


def towns_with_both(frame: pl.DataFrame, flag: str) -> pl.DataFrame:
    """`frame` restricted to towns with at least one unit where `flag` is true and one
    where it is false."""
    keep = (
        frame.group_by("cd_ibge")
        .agg(pl.col(flag).cast(pl.Int64).sum().alias("t"), pl.len().alias("n"))
        .filter((pl.col("t") >= 1) & (pl.col("t") < pl.col("n")))
        .select("cd_ibge")
    )
    return frame.join(keep, on="cd_ibge", how="semi")
