"""The churches gate: counts, validity, placebo and power for two designs (idea 0022, s1).

Idea 0022 (`research/ideas/0022-churches.md`), campaign `research/campaigns/0023-churches/`,
step s1 (its run is step s2). Decisions 0017 (bandwidth fixed in advance, validity by the design's
own model), 0011 and 0003 (national exploration half only: every input is restricted to it right
after it is read, before anything else) and 0021 (contradictions).

Design A, mayors: close mayoral races with exactly one finalist from PRB/Republicanos (10) or PSC
(20), by the model of `explore/0012_incumbency_gate.py` (loaded, not rewritten) at h = 0.135.
Design B, councillors: close within-list council pairs (|margin| <= 0.50% of valid votes) with
exactly one religious-titled candidate (`terrain.religioustitles`), by local randomisation: OLS of
Y on `treat` and election dummies, errors clustered by `cd_ibge`, re-flips within a pair.

For each design: counts, the decision 0017 validity test, the placebo on the years before the
election and the power. `pre_open` (openings in years e-4 to e-1 per 10,000 people) stands in for
the term outcome: no opening of a year after an election is read, and `town_year` rows of 2020 or
later are dropped as they are read. Only counts and estimates are written, never a name.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import re
import sys
import tempfile
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.religioustitles import OCCUPATION, TITLE, classify, is_evangelical_title, is_religious
from terrain.storage import GCSStore
from terrain.strongholds import (
    HEADLINE,
    candidacy_votes,
    main_election,
    margins,
    valid_votes,
    within_list_pairs,
)

REPO = Path(__file__).resolve().parents[1]
MANIFESTS = REPO / "data" / "manifests" / "build"


def _load(name: str, file: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, REPO / "explore" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses look the module up by name
    spec.loader.exec_module(module)
    return module


# The model of design A: sign_draws, flip, kernel_weights, fit, ri_draws, ri_p (not rewritten).
ig = _load("churches_incumbency_gate", "0012_incumbency_gate.py")

# The only columns read from the mayor panel: nothing measured at e+4, no `*_next`, no `amend_*`.
READ_COLUMNS_MAYOR = [
    "election",
    "cd_ibge",
    "uf",
    "party",
    "margin",
    "win",
    "fin_female",
    "fin_age",
    "fin_higher_ed",
    "party_held_mayor_lag",
    "ln_pop",
]
TOWN_YEAR_COLUMNS = ["cd_ibge", "year", "covered", "opened_all", "stock_all", "population"]
TOWN_COLUMNS = [
    "cd_ibge",
    "covered",
    "evangelical_share_2022",
    "catholic_share_2022",
    "population_2022",
    "stock_2022",
]
VOTES_COLUMNS = [
    "cd_eleicao",
    "sg_ue",
    "cd_ibge",
    "sq_candidato",
    "nr_turno",
    "cd_cargo",
    "cd_sit_tot_turno",
    "sq_coligacao",
    "qt_votos_nominais",
]
TURNOUT_COLUMNS = [
    "cd_eleicao",
    "sg_ue",
    "cd_ibge",
    "cd_cargo",
    "nr_turno",
    "qt_total_votos_validos",
]
CAND_COLUMNS = [
    "ano_eleicao",
    "cd_eleicao",
    "cd_cargo",
    "sg_ue",
    "sq_candidato",
    "nm_urna_candidato",
    "ds_ocupacao",
    "cd_genero",
    "cd_grau_instrucao",
    "dt_nascimento",
]

ELECTIONS = (2008, 2012, 2016, 2020)
PRE_ELECTIONS = (2008, 2012, 2016)
LAST_YEAR = 2019  # no town_year row of 2020 or later is ever used
PARTIES = ("10", "20")
H = 0.135
SEED = 20261203
DRAWS = 2000
MDE_K = 2.80  # z 0.975 + z 0.80
PLACEBO_SHARE = 0.25
PLACEBO_P = 0.05
OMNIBUS_MIN = 0.05
MDE_SHARE_MAX = 0.25
MIN_RACES = 300
MIN_PAIRS = 1000
NO_POWER = 99.0
EDGE = 1e-12
A_COVARIATES = (
    "fin_female",
    "fin_higher_ed",
    "party_held_mayor_lag",
    "fin_age",
    "ln_pop",
    "stock_lag",
)
B_COVARIATES = (
    "tit_female",
    "tit_higher_ed",
    "tit_age",
    "tit_evangelical",
    "ln_pop_e",
    "stock_lag",
)
PLACEBO_Y = "pre_open"

Read = Callable[[str, str, list[str]], pl.DataFrame]


class GateError(Exception):
    """The inputs cannot support the gate, or a kill-rule field could not be computed."""


# --- Reading: every file is restricted to the exploration half right after it is read


def _text(frame: pl.DataFrame) -> pl.DataFrame:
    return frame.with_columns(pl.col("cd_ibge").cast(pl.Utf8))


def load_mayor(read: Read, half: frozenset[str]) -> pl.DataFrame:
    """The four mayor panels (2008-2020), restricted, with `election` as Int64."""
    parts = []
    for e in ELECTIONS:
        frame = restrict(
            read("mayor_incumbency_panel", rf"panel_{e}\.parquet$", list(READ_COLUMNS_MAYOR)), half
        )
        parts.append(_text(frame).with_columns(pl.col("election").cast(pl.Int64)))
    return pl.concat(parts, how="vertical_relaxed")


def load_town_year(read: Read, half: frozenset[str]) -> pl.DataFrame:
    """`town_year` restricted, then only rows with `year` <= 2019."""
    frame = restrict(
        read("religious_org_panel", r"town_year\.parquet$", list(TOWN_YEAR_COLUMNS)), half
    )
    return _text(frame).filter(pl.col("year").cast(pl.Int64) <= LAST_YEAR)


def load_town(read: Read, half: frozenset[str]) -> pl.DataFrame:
    frame = restrict(read("religious_org_panel", r"town\.parquet$", list(TOWN_COLUMNS)), half)
    return _text(frame)


def pre_period(town_year: pl.DataFrame, elections: Sequence[int] = ELECTIONS) -> pl.DataFrame:
    """Per town and election e, from years e-4 to e-1 only: `pre_open`, `stock_lag`, `ln_pop_e`.

    `pre_open` = 10,000 x openings in e-4..e-1 / mean population of those years. `stock_lag` =
    10,000 x stock at e-1 / population at e-1. `ln_pop_e` = ln(population at e-1). Null when the
    town is not covered, a needed year is missing, or a population is null or 0.
    """
    frames = []
    for e in elections:
        window = town_year.filter(pl.col("year").cast(pl.Int64).is_between(e - 4, e - 1))
        per = window.group_by("cd_ibge").agg(
            pl.len().alias("_n"),
            pl.col("covered").fill_null(False).all().alias("_cov"),
            pl.col("opened_all").null_count().alias("_nopen"),
            pl.col("opened_all").sum().cast(pl.Float64).alias("_open"),
            (pl.col("population").fill_null(0) <= 0).any().alias("_badpop"),
            pl.col("population").cast(pl.Float64).mean().alias("_pop"),
        )
        pre_open = (
            pl.when((pl.col("_n") == 4) & pl.col("_cov") & (pl.col("_nopen") == 0))
            .then(
                pl.when(~pl.col("_badpop"))
                .then(10_000 * pl.col("_open") / pl.col("_pop"))
                .otherwise(None)
            )
            .otherwise(None)
            .cast(pl.Float64)
            .alias("pre_open")
        )
        per = per.select("cd_ibge", pre_open)
        last = town_year.filter(pl.col("year").cast(pl.Int64) == e - 1).select(
            "cd_ibge",
            pl.col("covered").fill_null(False).alias("_cov1"),
            pl.col("stock_all").cast(pl.Float64).alias("_stock"),
            pl.col("population").cast(pl.Float64).alias("_pop1"),
        )
        good = pl.col("_cov1") & (pl.col("_pop1") > 0)
        last = last.select(
            "cd_ibge",
            pl.when(good & pl.col("_stock").is_not_null())
            .then(10_000 * pl.col("_stock") / pl.col("_pop1"))
            .otherwise(None)
            .cast(pl.Float64)
            .alias("stock_lag"),
            pl.when(good)
            .then(pl.col("_pop1").log())
            .otherwise(None)
            .cast(pl.Float64)
            .alias("ln_pop_e"),
        )
        both = per.join(last, on="cd_ibge", how="full", coalesce=True)
        frames.append(both.with_columns(pl.lit(e).cast(pl.Int64).alias("election")))
    out = pl.concat(frames, how="vertical_relaxed")
    return out.select("cd_ibge", "election", "pre_open", "stock_lag", "ln_pop_e").sort(
        "cd_ibge", "election"
    )


# --- Design A


def design_a_races(panel: pl.DataFrame) -> pl.DataFrame:
    """One row per race with exactly one finalist of party 10 or 20: that finalist's row."""
    flagged = panel.with_columns(
        pl.col("party").cast(pl.Utf8).is_in(list(PARTIES)).fill_null(False).alias("_target")
    )
    count = flagged.group_by("election", "cd_ibge").agg(pl.col("_target").sum().alias("_n"))
    kept = flagged.join(count, on=["election", "cd_ibge"], how="left")
    return kept.filter(pl.col("_target") & (pl.col("_n") == 1)).drop("_target", "_n")


def design_a_table(panel: pl.DataFrame, pre: pl.DataFrame) -> pl.DataFrame:
    """The kept races with `pre_open` and `stock_lag`, and `race` as the 0012 module numbers it."""
    kept = design_a_races(panel).join(
        pre.select("cd_ibge", "election", "pre_open", "stock_lag"),
        on=["cd_ibge", "election"],
        how="left",
    )
    return ig.prepare(kept)


def counts_a(table: pl.DataFrame) -> dict[str, Any]:
    inside = table.filter(
        pl.Series(ig.kernel_weights(ig._col(table, "margin"), H, "triangular") > 0)
    )
    by_party = inside.get_column("party").cast(pl.Utf8)
    return {
        "races_h": int(inside.height),
        "by_election": {
            f"e{e}": int(inside.filter(pl.col("election") == e).height) for e in ELECTIONS
        },
        "by_party": {f"p{p}": int((by_party == p).sum()) for p in PARTIES},
        "races_h_2008_2016": int(
            inside.filter(pl.col("election").is_in(list(PRE_ELECTIONS))).height
        ),
    }


def _estimate_a(table: pl.DataFrame, y: str, draws: np.ndarray) -> dict[str, Any]:
    groups = [list(ELECTIONS)]
    result = ig.fit(table, y, H, groups)
    return {
        "b": float(result["b"][0]),
        "se": float(result["se"][0]),
        "draws": ig.ri_draws(table, y, H, groups, draws, (1.0,)),
        "units": int(result["n_units"]),
    }


def _mean_a(table: pl.DataFrame, y: str) -> float:
    inside = ig.kernel_weights(ig._col(table, "margin"), H, "triangular") > 0
    values = ig._col(table, y)[inside]
    values = values[np.isfinite(values)]
    return float(values.mean()) if values.size else float("nan")


# --- Design B


def close_pairs_year(
    cv: pl.DataFrame, turnout: pl.DataFrame, year: int
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Non-inverted pairs within `HEADLINE` of one year, and the (`sg_ue`, `cd_ibge`) crosswalk."""
    main = main_election(cv)
    paired = margins(within_list_pairs(candidacy_votes(cv, year, main)), valid_votes(turnout, main))
    close = paired.filter(~pl.col("inverted") & (pl.col("margin").abs() <= HEADLINE + EDGE))
    pairs = close.select(
        pl.col("cd_ibge").cast(pl.Utf8),
        pl.col("sg_ue").cast(pl.Utf8),
        pl.col("cd_eleicao").cast(pl.Int64),
        pl.lit(year).cast(pl.Int64).alias("election"),
        pl.col("margin").cast(pl.Float64),
        pl.col("elected_sq").cast(pl.Utf8).alias("sq_elected"),
        pl.col("other_sq").cast(pl.Utf8).alias("sq_other"),
    )
    crosswalk = cv.select(pl.col("sg_ue").cast(pl.Utf8), pl.col("cd_ibge").cast(pl.Utf8)).unique()
    return pairs, crosswalk


def load_close_pairs(read: Read, half: frozenset[str]) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Close pairs of 2008-2020, from candidate votes and turnout restricted as they are read."""
    pairs, walk = [], []
    for year in ELECTIONS:
        cv = restrict(
            read("tse_results", rf"candidate_votes_{year}\.parquet$", list(VOTES_COLUMNS)), half
        )
        turnout = restrict(
            read("tse_results", rf"turnout_{year}\.parquet$", list(TURNOUT_COLUMNS)), half
        )
        one, crosswalk = close_pairs_year(cv, turnout, year)
        pairs.append(one)
        walk.append(crosswalk)
    return pl.concat(pairs, how="vertical_relaxed"), pl.concat(walk).unique()


def load_candidates(read: Read, half: frozenset[str], crosswalk: pl.DataFrame) -> pl.DataFrame:
    """`candidates.parquet` of the four elections, restricted to the exploration half.

    The file has `sg_ue` (the TSE code) and no `cd_ibge`; the crosswalk comes from the
    restricted candidate votes, so only exploration towns match.
    """
    cands = read("tse_candidates", r"candidates\.parquet$", list(CAND_COLUMNS))
    cands = cands.filter(pl.col("ano_eleicao").cast(pl.Int64).is_in(list(ELECTIONS)))
    cands = cands.with_columns(pl.col("sg_ue").cast(pl.Utf8)).join(
        crosswalk, on="sg_ue", how="inner"
    )
    return restrict(cands, half)


def _birth_year(value: Any) -> int | None:
    hit = re.search(r"\d{4}", str(value)) if value is not None else None
    return int(hit.group(0)) if hit else None


def candidate_traits(cands: pl.DataFrame, need: pl.DataFrame) -> pl.DataFrame:
    """Per needed (`election`, `cd_eleicao`, `sg_ue`, `sq`): religious, kind and covariates.

    The first candidates row per key is used. No name leaves this function.
    """
    unique = cands.select(
        pl.col("ano_eleicao").cast(pl.Int64).alias("election"),
        pl.col("cd_eleicao").cast(pl.Int64),
        pl.col("sg_ue").cast(pl.Utf8),
        pl.col("sq_candidato").cast(pl.Utf8).alias("sq"),
        pl.col("nm_urna_candidato").cast(pl.Utf8).alias("_name"),
        pl.col("ds_ocupacao").cast(pl.Utf8).alias("_job"),
        pl.col("cd_genero").cast(pl.Utf8).alias("_gender"),
        pl.col("cd_grau_instrucao").cast(pl.Utf8).alias("_edu"),
        pl.col("dt_nascimento").cast(pl.Utf8).alias("_born"),
    ).unique(["election", "cd_eleicao", "sg_ue", "sq"], keep="first", maintain_order=True)
    keys = ["election", "cd_eleicao", "sg_ue", "sq"]
    rows = need.unique().join(unique, on=keys, how="left").to_dicts()
    out: dict[str, list[Any]] = {k: [] for k in keys}
    for k in ("religious", "kind", "tit_evangelical", "tit_female", "tit_higher_ed", "tit_age"):
        out[k] = []
    for row in rows:
        kind, word = classify(row["_name"], row["_job"])
        for k in keys:
            out[k].append(row[k])
        out["religious"].append(is_religious(row["_name"], row["_job"]))
        out["kind"].append(kind)
        out["tit_evangelical"].append(int(kind == TITLE and is_evangelical_title(word)))
        out["tit_female"].append(None if row["_gender"] is None else int(row["_gender"] == "4"))
        out["tit_higher_ed"].append(None if row["_edu"] is None else int(row["_edu"] == "8"))
        born = _birth_year(row["_born"])
        out["tit_age"].append(None if born is None else row["election"] - born)
    schema = {
        **{k: pl.Int64 if k in ("election", "cd_eleicao") else pl.Utf8 for k in keys},
        "religious": pl.Boolean,
        "kind": pl.Utf8,
        "tit_evangelical": pl.Int64,
        "tit_female": pl.Int64,
        "tit_higher_ed": pl.Int64,
        "tit_age": pl.Int64,
    }
    return pl.DataFrame(out, schema=schema)


def design_b_pairs(pairs: pl.DataFrame, cands: pl.DataFrame, pre: pl.DataFrame) -> pl.DataFrame:
    """Close pairs with exactly one religious candidate, with `r`, `treat` and the covariates.

    `treat` = the titled candidate is the elected one; `r` = margin if so, else -margin.
    """
    keys = ["election", "cd_eleicao", "sg_ue"]
    need = pl.concat(
        [
            pairs.select(*keys, pl.col("sq_elected").alias("sq")),
            pairs.select(*keys, pl.col("sq_other").alias("sq")),
        ]
    )
    traits = candidate_traits(cands, need)
    left = traits.rename({c: f"{c}_e" for c in traits.columns if c not in (*keys, "sq")})
    right = traits.rename({c: f"{c}_o" for c in traits.columns if c not in (*keys, "sq")})
    joined = (
        pairs.join(left, left_on=[*keys, "sq_elected"], right_on=[*keys, "sq"], how="left")
        .join(right, left_on=[*keys, "sq_other"], right_on=[*keys, "sq"], how="left")
        .with_columns(
            pl.col("religious_e").fill_null(False), pl.col("religious_o").fill_null(False)
        )
        .filter(pl.col("religious_e") != pl.col("religious_o"))
    )
    treat = pl.col("religious_e")

    def titled(name: str) -> pl.Expr:
        return pl.when(treat).then(pl.col(f"{name}_e")).otherwise(pl.col(f"{name}_o")).alias(name)

    out = joined.select(
        "election",
        "cd_ibge",
        "sg_ue",
        "margin",
        treat.cast(pl.Int64).alias("treat"),
        pl.when(treat).then(pl.col("margin")).otherwise(-pl.col("margin")).alias("r"),
        titled("kind"),
        titled("tit_female"),
        titled("tit_higher_ed"),
        titled("tit_age"),
        titled("tit_evangelical"),
    )
    out = out.join(
        pre.select("cd_ibge", "election", "pre_open", "stock_lag", "ln_pop_e"),
        on=["cd_ibge", "election"],
        how="left",
    )
    return out.sort("election", "cd_ibge", "sg_ue")


def counts_b(table: pl.DataFrame) -> dict[str, Any]:
    return {
        "pairs": int(table.height),
        "by_election": {
            f"e{e}": int(table.filter(pl.col("election") == e).height) for e in ELECTIONS
        },
        "evangelical_titles": int(table.filter(pl.col("tit_evangelical") == 1).height),
        "occupation_only": int(table.filter(pl.col("kind") == OCCUPATION).height),
        "pairs_2008_2016": int(table.filter(pl.col("election").is_in(list(PRE_ELECTIONS))).height),
    }


def _demean(values: np.ndarray, code: np.ndarray, n_groups: int) -> np.ndarray:
    """Subtract the group mean along the last axis (1-D, or each row of a 2-D array)."""
    out = np.array(values, dtype=float)
    for g in range(n_groups):
        mask = code == g
        out[..., mask] -= out[..., mask].mean(axis=-1, keepdims=True)
    return out


def ols_treat(table: pl.DataFrame, y: str, draws: np.ndarray) -> dict[str, Any]:
    """OLS of `y` on `treat` and election dummies; CR1 errors clustered by `cd_ibge`.

    `draws` is a (draws, pairs) matrix of +1/-1, one column per row of `table`: a -1 swaps
    `treat` inside the pair. Returns b, se, the b of every re-flip and the rows used.
    """
    if draws.ndim != 2 or draws.shape[1] != table.height:
        raise GateError(f"draws must have one column per pair ({table.height})")
    yv = ig._col(table, y)
    ok = np.isfinite(yv)
    out: dict[str, Any] = {
        "b": float("nan"),
        "se": float("nan"),
        "draws": np.full(draws.shape[0], np.nan),
        "units": int(ok.sum()),
    }
    if not ok.any():
        return out
    t = table.get_column("treat").cast(pl.Float64).to_numpy()[ok]
    _, code = np.unique(table.get_column("election").to_numpy()[ok], return_inverse=True)
    _, cluster = np.unique(table.get_column("cd_ibge").to_numpy()[ok], return_inverse=True)
    n, n_groups, n_clusters = int(ok.sum()), int(code.max() + 1), int(cluster.max() + 1)
    y_dm = _demean(yv[ok], code, n_groups)
    t_dm = _demean(t, code, n_groups)
    denom = float(t_dm @ t_dm)
    with np.errstate(invalid="ignore", divide="ignore"):
        if denom > 1e-12:
            b = float(t_dm @ y_dm) / denom
            out["b"] = b
            k = 1 + n_groups
            if n_clusters > 1 and n > k:
                score = np.bincount(cluster, weights=t_dm * (y_dm - b * t_dm))
                factor = n_clusters / (n_clusters - 1) * (n - 1) / (n - k)
                out["se"] = float(math.sqrt(factor * float(score @ score)) / denom)
        flipped = np.where(draws[:, ok] > 0, t, 1.0 - t)
        f_dm = _demean(flipped, code, n_groups)
        den = np.einsum("ij,ij->i", f_dm, f_dm)
        num = f_dm @ y_dm
        out["draws"] = np.where(den > 1e-12, num / np.where(den > 1e-12, den, 1.0), np.nan)
    return out


def _estimate_b(table: pl.DataFrame, y: str, draws: np.ndarray) -> dict[str, Any]:
    return ols_treat(table, y, draws)


def _mean_b(table: pl.DataFrame, y: str) -> float:
    values = ig._col(table, y)
    values = values[np.isfinite(values)]
    return float(values.mean()) if values.size else float("nan")


# --- Validity, placebo and power (the same for both designs)


def omnibus(names: Sequence[str], estimate: Callable[[str], dict[str, Any]]) -> dict[str, Any]:
    """Each covariate as Y; the omnibus p is set against the re-flip distribution of the smallest p.

    As the 0012 gate's `balance_at`: (1 + #{draws whose smallest p <= the observed smallest p}) /
    (draws + 1), each draw's own p taken from the same draws.
    """
    covariates: dict[str, Any] = {}
    p_obs = np.full(len(names), np.nan)
    p_draw = []
    for j, name in enumerate(names):
        e = estimate(name)
        p_obs[j] = ig.ri_p(e["b"], e["draws"])
        p_draw.append(ig._draw_p(e["draws"]))
        covariates[name] = {
            "b": e["b"],
            "se": e["se"],
            "ri_p": float(p_obs[j]),
            "units": e["units"],
        }
    out: dict[str, Any] = {
        "omnibus_p": float("nan"),
        "min_p": float("nan"),
        "min_p_covariate": None,
        "covariates": covariates,
    }
    if np.isfinite(p_obs).any():
        j = int(np.nanargmin(p_obs))
        out["min_p"] = float(p_obs[j])
        out["min_p_covariate"] = names[j]
        draw_min = np.column_stack(p_draw).min(axis=1)
        out["omnibus_p"] = (1 + int(np.sum(draw_min <= p_obs[j] + ig.PTOL))) / (draw_min.size + 1)
    return out


def placebo_fail(b: float, p: float, mean: float) -> int:
    """1 if |b| > 0.25 x mean and the randomisation p < 0.05, else 0."""
    if not (math.isfinite(b) and math.isfinite(p) and math.isfinite(mean)):
        raise GateError("the placebo b, its p or its mean is not a finite number")
    return int(abs(b) > PLACEBO_SHARE * mean and p < PLACEBO_P)


def placebo_power(
    estimate: Callable[[str], dict[str, Any]], mean: float
) -> tuple[dict[str, Any], dict[str, Any]]:
    """The placebo and power blocks, both from `pre_open` as the stand-in for the term outcome."""
    e = estimate(PLACEBO_Y)
    p = ig.ri_p(e["b"], e["draws"])
    finite = e["draws"][np.isfinite(e["draws"])]
    sd = float(np.std(finite, ddof=1)) if finite.size > 1 else float("nan")
    mde = MDE_K * sd
    if mean == 0:
        share = NO_POWER
    else:
        share = mde / mean if math.isfinite(mean) else float("nan")
    ready = math.isfinite(e["b"]) and math.isfinite(p) and math.isfinite(mean)
    placebo = {
        "b": e["b"],
        "se": e["se"],
        "ri_p": p,
        "units": e["units"],
        "mean": mean,
        "fail": placebo_fail(e["b"], p, mean) if ready else None,
    }
    return placebo, {"sd": sd, "mde": mde, "mde_share": share}


def run_design_a(panel: pl.DataFrame, pre: pl.DataFrame, n_draws: int = DRAWS) -> dict[str, Any]:
    table = design_a_table(panel, pre)
    draws = ig.sign_draws(ig.n_races(table), n_draws, SEED)
    cache: dict[str, dict[str, Any]] = {}

    def estimate(y: str) -> dict[str, Any]:
        if y not in cache:
            cache[y] = _estimate_a(table, y, draws)
        return cache[y]

    placebo, power = placebo_power(estimate, _mean_a(table, PLACEBO_Y))
    return {
        "counts": counts_a(table),
        "validity": omnibus(A_COVARIATES, estimate),
        "placebo": placebo,
        "power": power,
    }


def run_design_b(table: pl.DataFrame, n_draws: int = DRAWS) -> dict[str, Any]:
    draws = ig.sign_draws(table.height, n_draws, SEED)
    cache: dict[str, dict[str, Any]] = {}

    def estimate(y: str) -> dict[str, Any]:
        if y not in cache:
            cache[y] = _estimate_b(table, y, draws)
        return cache[y]

    placebo, power = placebo_power(estimate, _mean_b(table, PLACEBO_Y))
    return {
        "counts": counts_b(table),
        "validity": omnibus(B_COVARIATES, estimate),
        "placebo": placebo,
        "power": power,
    }


# --- k2a and coverage


def _pearson(x: np.ndarray, y: np.ndarray) -> float:
    if x.size < 3 or np.std(x) == 0 or np.std(y) == 0:
        return float("nan")
    return float(np.corrcoef(x, y)[0, 1])


def _rank(values: np.ndarray) -> np.ndarray:
    return pl.Series(values).rank("average").to_numpy().astype(float)


def k2a_block(town: pl.DataFrame) -> dict[str, Any]:
    """Correlation of the church stock per 10,000 people (2022) with the Censo 2022 shares."""
    use = town.filter(
        pl.col("covered").fill_null(False)
        & (pl.col("population_2022") > 0)
        & pl.col("stock_2022").is_not_null()
        & pl.col("evangelical_share_2022").is_not_null()
        & pl.col("catholic_share_2022").is_not_null()
    )
    stock = (
        10_000 * use["stock_2022"].cast(pl.Float64) / use["population_2022"].cast(pl.Float64)
    ).to_numpy()
    evang = use["evangelical_share_2022"].cast(pl.Float64).to_numpy()
    catho = use["catholic_share_2022"].cast(pl.Float64).to_numpy()
    return {
        "corr": _pearson(stock, evang),
        "spearman": _pearson(_rank(stock), _rank(evang)) if stock.size else float("nan"),
        "corr_catholic": _pearson(stock, catho),
        "n_towns": int(use.height),
    }


def coverage_block(town: pl.DataFrame) -> dict[str, Any]:
    return {
        "towns": int(town.height),
        "covered": int(town.filter(pl.col("covered").fill_null(False)).height),
    }


# --- The combined fields


def meets_count(a: dict[str, Any], b: dict[str, Any]) -> tuple[bool, bool]:
    return (
        a["counts"]["races_h"] >= MIN_RACES,
        b["counts"]["pairs"] >= MIN_PAIRS,
    )


def _usable(design: dict[str, Any], meets: bool) -> bool:
    return bool(
        meets
        and ig._all_finite(design["validity"])
        and ig._all_finite(design["placebo"])
        and ig._all_finite(design["power"])
        and design["validity"]["omnibus_p"] >= OMNIBUS_MIN
        and design["placebo"]["fail"] == 0
        and design["power"]["mde_share"] <= MDE_SHARE_MAX
    )


def combine(
    a: dict[str, Any], b: dict[str, Any], k2a: dict[str, Any], coverage: dict[str, Any]
) -> dict[str, Any]:
    """Every field step s2's rules read. Raises `GateError` if one cannot be computed."""
    meets = meets_count(a, b)
    live = [d for d, m in zip((a, b), meets, strict=True) if m]
    for d in live:
        if not (
            math.isfinite(d["validity"]["omnibus_p"])
            and math.isfinite(d["power"]["mde_share"])
            and d["placebo"]["fail"] is not None
        ):
            raise GateError("a design that meets its count has a field that is not a number")
    usable_a, usable_b = _usable(a, meets[0]), _usable(b, meets[1])
    finite = all(
        ig._all_finite(node)
        for node in (
            a["validity"],
            a["placebo"],
            a["power"],
            b["validity"],
            b["placebo"],
            b["power"],
            k2a,
        )
    )
    results = {
        "a": a,
        "b": b,
        "k1": {"both_below": int(not meets[0] and not meets[1])},
        "power": {"best_mde_share": min((d["power"]["mde_share"] for d in live), default=NO_POWER)},
        "validity": {
            "best_omnibus_p": max((d["validity"]["omnibus_p"] for d in live), default=0.0)
        },
        "placebo": {"all_fail": int(all(d["placebo"]["fail"] == 1 for d in live))},
        "design": {
            "usable_a": usable_a,
            "usable_b": usable_b,
            "n_usable": int(usable_a) + int(usable_b),
        },
        "k2a": k2a,
        "coverage": coverage,
        "estimates": {"finite": finite},
    }
    results = ig._clean(results)
    if results["k2a"]["corr"] is None:
        raise GateError("k2a.corr cannot be computed")
    return results


def build(read: Read, half: frozenset[str], n_draws: int = DRAWS) -> dict[str, Any]:
    """Read every input (restricted as it is read), run both designs, combine."""
    town_year = load_town_year(read, half)
    pre = pre_period(town_year)
    del town_year
    town = load_town(read, half)
    panel = load_mayor(read, half)
    a = run_design_a(panel, pre, n_draws)
    del panel
    pairs, crosswalk = load_close_pairs(read, half)
    cands = load_candidates(read, half, crosswalk)
    table = design_b_pairs(pairs, cands, pre)
    b = run_design_b(table, n_draws)
    return combine(a, b, k2a_block(town), coverage_block(town))


# --- Summary


def _fmt(value: Any, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def _design_section(label: str, d: dict[str, Any], count_key: str) -> list[str]:
    counts, val, plc, pw = d["counts"], d["validity"], d["placebo"], d["power"]
    early_key = "races_h_2008_2016" if count_key == "races_h" else "pairs_2008_2016"
    lines = [
        f"## {label}",
        "",
        f"Counts: {counts[count_key]} ({'races' if count_key == 'races_h' else 'pairs'}); "
        f"2008-2016: {counts[early_key]}.",
        "",
        "| Election | " + ("races" if count_key == "races_h" else "pairs") + " |",
        "| --- | --- |",
    ]
    lines += [f"| {e} | {counts['by_election'][f'e{e}']} |" for e in ELECTIONS]
    if count_key == "races_h":
        lines += [
            "",
            "By party: PRB/Republicanos "
            f"{counts['by_party']['p10']}, PSC {counts['by_party']['p20']}.",
        ]
    else:
        lines += [
            "",
            f"Evangelical titles {counts['evangelical_titles']}; "
            f"occupation only {counts['occupation_only']}.",
        ]
    lines += [
        "",
        "Validity (decision 0017 point 2):",
        "",
        "| Covariate | b | SE | randomisation p | rows |",
        "| --- | --- | --- | --- | --- |",
    ]
    for name, v in val["covariates"].items():
        lines.append(
            f"| {name} | {_fmt(v['b'])} | {_fmt(v['se'])} | {_fmt(v['ri_p'])} | {v['units']} |"
        )
    lines += [
        "",
        f"Omnibus p {_fmt(val['omnibus_p'])}; smallest p {_fmt(val['min_p'])} "
        f"({val['min_p_covariate'] or 'n/a'}).",
        "",
        f"Placebo on `pre_open`: b {_fmt(plc['b'])}, SE {_fmt(plc['se'])}, randomisation p "
        f"{_fmt(plc['ri_p'])}, mean {_fmt(plc['mean'])}, rows {plc['units']}; "
        f"placebo.fail = {plc['fail']}.",
        "",
        f"Power: SD of the re-flip draws {_fmt(pw['sd'])}; MDE = 2.80 x SD = {_fmt(pw['mde'])}; "
        f"MDE share of the mean {_fmt(pw['mde_share'])}.",
        "",
    ]
    return lines


def summarize(results: dict[str, Any]) -> str:
    a, b, k2a, d = results["a"], results["b"], results["k2a"], results["design"]
    lines = [
        "Gate of campaign 0023, step s1 (idea 0022). Exploration half only; counts and estimates, "
        "no names.",
        "",
        "- Design A, mayors: close races with exactly one PRB/Republicanos (10) or PSC (20) "
        "finalist; the 0012 gate's model, h = 0.135, triangular kernel. Source: "
        "`mayor_incumbency_panel`.",
        "- Design B, councillors: close within-list pairs (0.50% of valid votes) with exactly one "
        "religious-titled candidate (`terrain.religioustitles`). Sources: `tse_results`, "
        "`tse_candidates`.",
        "- Stock and openings: `religious_org_panel`, years up to 2019 only.",
        "",
        "`pre_open` (openings in the four years before the election, per 10,000 people) stands in "
        "for the term outcome in the placebo and the power: no opening of a year after an "
        "election is read.",
        "",
    ]
    lines += _design_section("Design A", a, "races_h")
    lines += _design_section("Design B", b, "pairs")
    lines += [
        "## k2a: is the stock a measure of evangelical presence?",
        "",
        f"Pearson {_fmt(k2a['corr'])}, Spearman {_fmt(k2a['spearman'])}, with the Catholic share "
        f"{_fmt(k2a['corr_catholic'])}, over {k2a['n_towns']} towns.",
        "",
        "## Usable designs",
        "",
        f"A: {d['usable_a']}; B: {d['usable_b']}; number usable: {d['n_usable']}. "
        f"k1.both_below {results['k1']['both_below']}; best MDE share "
        f"{_fmt(results['power']['best_mde_share'])}; best omnibus p "
        f"{_fmt(results['validity']['best_omnibus_p'])}; placebo.all_fail "
        f"{results['placebo']['all_fail']}; all finite: {results['estimates']['finite']}.",
        "",
        "## Caveats",
        "",
        "- The stock includes Catholic parishes and Afro-Brazilian houses.",
        '- The 2019 branch rule: see `data/contracts/receita_cnpj_religious.md`, "Known limits".',
        "- A balance test that passes is not proof of balance.",
        "- Nothing on the exploration half is a finding.",
    ]
    return "\n".join(lines)


# --- Entry point


def _paths(manifest: str, pattern: str) -> list[str]:
    data = json.loads((MANIFESTS / f"{manifest}.json").read_text(encoding="utf-8"))
    hits = sorted(
        f["path"]
        for f in data["files"]
        if re.search(pattern, f["path"]) and not f["path"].startswith("sealed/")
    )
    if not hits:
        raise SystemExit(f"{manifest}: no file matches {pattern}")
    return hits


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:

        def read(manifest: str, pattern: str, columns: list[str]) -> pl.DataFrame:
            remote = _paths(manifest, pattern)[0]
            local = Path(tmp) / Path(remote).name
            store.download(remote, local)
            frame = pl.read_parquet(local, columns=columns)
            local.unlink()
            return frame

        results = build(read, half)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
