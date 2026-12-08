"""The weather-and-the-mayor's-party main run (idea 0045, campaign 0043, step s3; its run is s4).

Idea 0045 (`research/ideas/0045-weather-and-the-mayors-party.md`, "Claim", "Prediction", "Design"
and kill criteria k4-k6), campaign `research/campaigns/0043-weather-mayors/campaign.md`. Decisions
0001, 0007 and 0011: the national exploration half only, every frame restricted right after it is
read. Data contracts: `rain_exposure`, `mayor_incumbency_panel` and `politics_panel`.

The shocks and rows F are the gate's (`explore/0045_weathervote_gate.py`), copied here and not
imported. The primary fit is `y ~ anyshock | cd_ibge + uf_e` on F, with `y` = `party_wins_next`,
clustered by town; six blocks are reported only. Nothing here is a finding.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import tempfile
import warnings
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from terrain.builds.rain_exposure import P99, month_index, normal_columns, spi_like
from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.power import z_multiplier
from terrain.storage import GCSStore, Store

REPO = Path(__file__).resolve().parents[1]
MANIFESTS = REPO / "data" / "manifests" / "build"

# The only columns read from each file: no `margin`, `party_next`, `party_runs_next`,
# `finalist_runs_next`, `finalist_wins_next`, `amend_after_*` or any other column.
RAIN_COLUMNS = ["cd_ibge", "year", "month", "precip_mm"]
PANEL_COLUMNS = [
    "election",
    "cd_ibge",
    "uf",
    "win",
    "party_held_mayor_lag",
    "party_wins_next",
    "finalist_eligible",
]
POLITICS_COLUMNS = ["cd_ibge", "election", "n_mayor_cands", "enc_mayor"]
COHORTS = (2004, 2008, 2012, 2016, 2020)
ELECTIONS = (2008, 2012, 2016, 2020, 2024)  # e; cohorts c = e - 4
Z = z_multiplier()  # 2.8016 (decision 0007)
DROUGHT_Z = -2.0  # local: the build's own cut-off (-1.5) is not used
CI_Z = 1.959964
SMALLEST_EFFECT = 0.05
NORTHEAST = ("MA", "PI", "CE", "RN", "PB", "PE", "AL", "SE", "BA")
SHOCK_COLUMNS = ["n_ext", "spi_min", "ext", "dr", "anyshock"]
RESULT_KEYS = (
    "main",
    "power",
    "split_types",
    "by_region",
    "by_eligible",
    "by_election",
    "count",
    "competition",
    "coverage",
    "estimates",
)


# --- Rain and shocks (copied from the gate)


def rain_matrix(frame: pl.DataFrame) -> tuple[list[str], np.ndarray, int]:
    """Town codes, the town x month matrix P (null as NaN) and the first year.

    Every town must have every month from January of the first year to December of the last, once.
    Raises `ValueError` naming the count of towns that do not.
    """
    if frame.height == 0:
        raise ValueError("no rain rows")
    ordered = frame.select(
        pl.col("cd_ibge").cast(pl.Utf8),
        (pl.col("year").cast(pl.Int64) * 12 + pl.col("month").cast(pl.Int64) - 1).alias("ym"),
        pl.col("precip_mm").cast(pl.Float64).fill_null(float("nan")).alias("p"),
    ).sort("cd_ibge", "ym")
    low, high = int(ordered["ym"].min()), int(ordered["ym"].max())
    if low % 12 != 0 or high % 12 != 11:
        raise ValueError("the rain months do not run from January to December")
    expected = high - low + 1
    per_town = ordered.group_by("cd_ibge").agg(
        pl.len().alias("n"),
        pl.col("ym").n_unique().alias("u"),
        pl.col("ym").min().alias("lo"),
        pl.col("ym").max().alias("hi"),
    )
    bad = per_town.filter(
        (pl.col("n") != expected)
        | (pl.col("u") != expected)
        | (pl.col("lo") != low)
        | (pl.col("hi") != high)
    )
    if bad.height:
        raise ValueError(f"{bad.height} towns have a gap or a missing month in the rain rows")
    codes = ordered["cd_ibge"].unique(maintain_order=True).to_list()
    matrix = ordered["p"].to_numpy().reshape(len(codes), expected)
    return codes, matrix, low // 12


def p99_of(precip: np.ndarray, first: int) -> np.ndarray:
    """Per town, the 99th percentile of the 1981-2010 months (linear); NaN without full months.

    The same rule as `exposure_rows` in `terrain.builds.rain_exposure`.
    """
    normal = normal_columns(precip.shape[1], first)
    if not normal.any():
        raise ValueError("the rain months do not cover the climate normal")
    has = ~np.isnan(precip).any(axis=1)
    p99 = np.full(precip.shape[0], np.nan)
    if has.any():
        p99[has] = np.percentile(precip[has][:, normal], P99, axis=1, method="linear")
    return p99


def window_shocks(
    precip: np.ndarray, zmat: np.ndarray, p99: np.ndarray, first: int, e: int
) -> pl.DataFrame:
    """The shocks of the 12 months from October of e - 1 to September of e, one row per town.

    `n_ext`: window months with P strictly above the town's p99. `spi_min`: the smallest `zmat`
    value in the window. `ext`: `n_ext` >= 1. `dr`: `spi_min` <= DROUGHT_Z. `anyshock`: `ext`
    or `dr`, as 0/1. All are null for a town with a NaN month anywhere in its row of P, or a NaN
    `zmat` value in the window. Raises `ValueError` if the window is outside the matrix.
    """
    a = month_index(e - 1, 10, first)
    b = month_index(e, 9, first) + 1
    if a < 0 or b > precip.shape[1]:
        raise ValueError(f"the {e} window is outside the rain months")
    has = ~np.isnan(precip).any(axis=1)
    zwin = zmat[:, a:b]
    ok = has & ~np.isnan(zwin).any(axis=1)
    with np.errstate(invalid="ignore"):
        n_ext = (precip[:, a:b] > p99[:, None]).sum(axis=1).astype(np.int64)
    spi_min = np.min(zwin, axis=1)
    out = pl.DataFrame({"n_ext": n_ext, "spi_min": spi_min, "ok": ok}).select(
        pl.when(pl.col("ok")).then(pl.col("n_ext")).alias("n_ext"),
        pl.when(pl.col("ok")).then(pl.col("spi_min")).alias("spi_min"),
    )
    out = out.with_columns(
        (pl.col("n_ext") >= 1).alias("ext"), (pl.col("spi_min") <= DROUGHT_Z).alias("dr")
    )
    return out.with_columns((pl.col("ext") | pl.col("dr")).cast(pl.Int64).alias("anyshock"))


def town_shocks(rain: pl.DataFrame) -> tuple[pl.DataFrame, int]:
    """(`cd_ibge`, `e`, shocks) per town and election, and the count of towns without `has`."""
    codes, precip, first = rain_matrix(rain)
    p99 = p99_of(precip, first)
    zmat = spi_like(precip, first)
    frames = [
        window_shocks(precip, zmat, p99, first, e).with_columns(
            pl.Series("cd_ibge", codes), pl.lit(e, dtype=pl.Int64).alias("e")
        )
        for e in ELECTIONS
    ]
    no_rain = int(np.isnan(precip).any(axis=1).sum())
    return pl.concat(frames).select("cd_ibge", "e", *SHOCK_COLUMNS), no_rain


# --- Rows


def prepare_panel(frame: pl.DataFrame, half: frozenset[str]) -> pl.DataFrame:
    """Restrict to the exploration half and fix the key type."""
    frame = restrict(frame, half, "cd_ibge")
    return frame.with_columns(pl.col("cd_ibge").cast(pl.Utf8))


def winner_rows(panels: list[pl.DataFrame]) -> pl.DataFrame:
    """The rows with `win` true of each panel, with `e` = `election` + 4.

    Keeps `party_wins_next` as `y` (0/1, null stays null) and `finalist_eligible`. A `cd_ibge`
    with two such rows in one panel raises `ValueError` naming the count.
    """
    parts = []
    for panel in panels:
        won = panel.filter(pl.col("win").fill_null(False))
        dup = won.group_by("election", "cd_ibge").len().filter(pl.col("len") > 1)
        if dup.height:
            raise ValueError(f"{dup.height} towns have more than one winner row in one panel")
        parts.append(
            won.select(
                pl.col("cd_ibge").cast(pl.Utf8),
                pl.col("uf").cast(pl.Utf8),
                (pl.col("election").cast(pl.Int64) + 4).alias("e"),
                pl.col("party_held_mayor_lag").cast(pl.Boolean),
                pl.col("party_wins_next").cast(pl.Boolean).cast(pl.Float64).alias("y"),
                pl.col("finalist_eligible").cast(pl.Boolean),
            )
        )
    if not parts:
        raise ValueError("no panels")
    return pl.concat(parts)


def build_f(winners: pl.DataFrame, shocks: pl.DataFrame) -> tuple[pl.DataFrame, dict[str, int]]:
    """Rows F: shock not null, `y` not null and `party_held_mayor_lag` not null.

    Adds `uf_e`. The counters are each counted on the winner rows.
    """
    joined = winners.join(shocks, on=["cd_ibge", "e"], how="left")
    keep = (
        pl.col("anyshock").is_not_null()
        & pl.col("y").is_not_null()
        & pl.col("party_held_mayor_lag").is_not_null()
    )
    counters = {
        "rows_no_shock": int(joined["anyshock"].is_null().sum()),
        "rows_next_null": int(joined["y"].is_null().sum()),
        "rows_placebo_null": int(joined["party_held_mayor_lag"].is_null().sum()),
    }
    f = joined.filter(keep).with_columns(
        pl.concat_str([pl.col("uf"), pl.col("e").cast(pl.Utf8)], separator="_").alias("uf_e")
    )
    return f, counters


def coverage(f: pl.DataFrame) -> dict[str, Any]:
    """The gate's counts on F, so the two records can be compared."""
    shock = pl.col("anyshock") == 1
    by_election: dict[str, dict[str, int]] = {}
    for e in ELECTIONS:
        sub = f.filter(pl.col("e") == e)
        by_election[str(e)] = {"rows": sub.height, "shock_rows": sub.filter(shock).height}
    return {
        "rows": f.height,
        "shock_rows": f.filter(shock).height,
        "towns": int(f["cd_ibge"].n_unique()),
        "by_election": by_election,
    }


# --- Fits


def _num(value: Any) -> float | None:
    """A finite float, or None."""
    try:
        x = float(value)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _is_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float, np.integer, np.floating))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _normal_p(z: float) -> float:
    return math.erfc(abs(z) / math.sqrt(2.0))


def fit(
    data: pl.DataFrame, outcome: str, terms: list[str], cluster: str = "cd_ibge"
) -> dict[str, Any]:
    """`feols(outcome ~ terms | cd_ibge + uf_e)` with `CRV1` on `cluster`.

    Returns `terms` {term: {b, se, p}}, `n_fit`, and `vcov` (a dict of covariances by term pair,
    for the difference of two terms). A dropped term raises `ValueError`.
    """
    import pyfixest as pf

    cols = [outcome, *terms, "cd_ibge", "uf", "uf_e"]
    sub = data.select(list(dict.fromkeys(cols))).with_columns(
        pl.col(t).cast(pl.Float64) for t in terms
    )
    formula = f"{outcome} ~ {' + '.join(terms)} | cd_ibge + uf_e"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model = pf.feols(formula, data=sub, vcov={"CRV1": cluster})
    coef, se, pval = model.coef(), model.se(), model.pvalue()
    missing = [t for t in terms if t not in coef.index]
    if missing:
        raise ValueError("a term was dropped")
    names = list(coef.index)
    matrix = np.asarray(model.variance_covariance.vcov, dtype=float)
    out_terms = {t: {"b": _num(coef[t]), "se": _num(se[t]), "p": _num(pval[t])} for t in terms}
    vcov = {f"{s}|{t}": _num(matrix[names.index(s), names.index(t)]) for s in terms for t in terms}
    return {"terms": out_terms, "n_fit": int(model._N), "vcov": vcov}


def difference(result: dict[str, Any], a: str, b: str) -> dict[str, Any]:
    """`a` minus `b`, with its SE from the fit's covariance matrix and a normal p-value."""
    ta, tb = result["terms"][a], result["terms"][b]
    cov = result["vcov"]
    if None in (ta["b"], tb["b"], cov[f"{a}|{a}"], cov[f"{b}|{b}"], cov[f"{a}|{b}"]):
        return {"b": None, "se": None, "p": None}
    var = cov[f"{a}|{a}"] + cov[f"{b}|{b}"] - 2.0 * cov[f"{a}|{b}"]
    diff = ta["b"] - tb["b"]
    if var <= 0:
        return {"b": _num(diff), "se": None, "p": None}
    se = math.sqrt(var)
    return {"b": _num(diff), "se": _num(se), "p": _num(_normal_p(diff / se))}


def cell_counts(data: pl.DataFrame, treat: dict[str, str]) -> dict[str, Any]:
    """Before a fit: rows, towns, treated rows per term, `uf_e` cells and town clusters (N016).

    `treat` maps a term to a polars expression string: "eq1" counts rows equal to 1, "gt0" rows
    above 0.
    """
    n_treated = {}
    for term, how in treat.items():
        col = data[term].cast(pl.Float64)
        n_treated[term] = int((col > 0).sum() if how == "gt0" else (col == 1).sum())
    towns = int(data["cd_ibge"].n_unique()) if data.height else 0
    return {
        "n": data.height,
        "n_towns": towns,
        "n_treated": n_treated,
        "n_cells": int(data["uf_e"].n_unique()) if data.height else 0,
        "n_clusters_town": towns,
    }


def _block(
    data: pl.DataFrame,
    outcome: str,
    terms: list[str],
    treat: dict[str, str] | None = None,
    pairs: dict[str, tuple[str, str]] | None = None,
) -> dict[str, Any]:
    """One reported-only block: counts, then the fit. A failed fit writes nulls and `error`."""
    treat = treat or {t: "eq1" for t in terms}
    block: dict[str, Any] = cell_counts(data, treat)
    block["n_fit"] = None
    block["terms"] = {t: {"b": None, "se": None, "p": None} for t in terms}
    block["error"] = None
    for name in pairs or {}:
        block[name] = {"b": None, "se": None, "p": None}
    try:
        result = fit(data, outcome, terms)
    except Exception as exc:  # reported only: the type only, never a value
        block["error"] = type(exc).__name__
        return block
    block["n_fit"] = result["n_fit"]
    block["terms"] = result["terms"]
    for name, (a, b) in (pairs or {}).items():
        block[name] = difference(result, a, b)
    return block


# --- Primary model and reading


def reading(ci_abs_max: float | None, p: float | None) -> str | None:
    """The reading: against, effect or undecided, in that order of precedence.

    `against` if the interval lies inside (-0.05, 0.05), else `effect` if p < 0.05, else
    `undecided`. The kill rules, not this field, decide the step.
    """
    if ci_abs_max is None or p is None:
        return None
    if ci_abs_max < SMALLEST_EFFECT:
        return "against"
    if p < 0.05:
        return "effect"
    return "undecided"


def main_blocks(f: pl.DataFrame) -> tuple[dict[str, Any], dict[str, Any]]:
    """The `main` and `power` blocks."""
    main: dict[str, Any] = {
        "b": None,
        "se_town": None,
        "p": None,
        "n": f.height,
        "n_fit": None,
        "base": _num(f["y"].mean()) if f.height else None,
        "ci_low": None,
        "ci_high": None,
        "ci_abs_max": None,
        "se_state": None,
        "p_state": None,
        "reading": None,
        "error": None,
        **{
            k: v
            for k, v in cell_counts(
                f.with_columns(pl.col("anyshock").cast(pl.Float64)), {"anyshock": "eq1"}
            ).items()
            if k != "n"
        },
    }
    power: dict[str, Any] = {"mde": None, "margin": None, "mde_state": None}
    if f.height == 0:
        main["error"] = "F is empty"
        return main, power
    if f["anyshock"].n_unique() < 2:
        main["error"] = "anyshock does not vary on F"
        return main, power
    try:
        town = fit(f, "y", ["anyshock"])
    except Exception as exc:  # a failed fit writes nulls; the type only, never a value
        main["error"] = type(exc).__name__
        return main, power
    t = town["terms"]["anyshock"]
    main.update({"b": t["b"], "se_town": t["se"], "p": t["p"], "n_fit": town["n_fit"]})
    try:
        state = fit(f, "y", ["anyshock"], cluster="uf")["terms"]["anyshock"]
        main["se_state"], main["p_state"] = state["se"], state["p"]
    except Exception:  # reported only: the town fit stands
        pass
    if t["b"] is not None and t["se"] is not None:
        main["ci_low"] = t["b"] - CI_Z * t["se"]
        main["ci_high"] = t["b"] + CI_Z * t["se"]
        main["ci_abs_max"] = max(abs(main["ci_low"]), abs(main["ci_high"]))
    main["reading"] = reading(main["ci_abs_max"], main["p"])
    if t["se"] is not None:
        power["mde"] = Z * t["se"]
        power["margin"] = power["mde"] / SMALLEST_EFFECT
    if main["se_state"] is not None:
        power["mde_state"] = Z * main["se_state"]
    return main, power


# --- Reported blocks


def split_types(f: pl.DataFrame) -> dict[str, Any]:
    data = f.with_columns(pl.col("ext").cast(pl.Float64), pl.col("dr").cast(pl.Float64))
    return _block(data, "y", ["ext", "dr"])


def by_region(f: pl.DataFrame) -> dict[str, Any]:
    ne = pl.col("uf").is_in(NORTHEAST)
    data = f.with_columns(
        (pl.col("anyshock") * ne.cast(pl.Int64)).alias("shock_ne"),
        (pl.col("anyshock") * (~ne).cast(pl.Int64)).alias("shock_rest"),
    )
    return _block(data, "y", ["shock_ne", "shock_rest"], pairs={"diff": ("shock_ne", "shock_rest")})


def by_eligible(f: pl.DataFrame) -> dict[str, Any]:
    known = f.filter(pl.col("finalist_eligible").is_not_null())
    elig = pl.col("finalist_eligible").cast(pl.Int64)
    data = known.with_columns(
        (pl.col("anyshock") * elig).alias("shock_elig"),
        (pl.col("anyshock") * (1 - elig)).alias("shock_not"),
    )
    block = _block(
        data, "y", ["shock_elig", "shock_not"], pairs={"diff": ("shock_elig", "shock_not")}
    )
    block["rows_left_out"] = f.height - known.height
    return block


def by_election(f: pl.DataFrame) -> dict[str, Any]:
    data = f.with_columns(
        (pl.col("anyshock") * (pl.col("e") == e).cast(pl.Int64)).alias(f"shock_{e}")
        for e in ELECTIONS
    )
    return _block(data, "y", [f"shock_{e}" for e in ELECTIONS])


def count(f: pl.DataFrame) -> dict[str, Any]:
    data = f.with_columns(pl.col("n_ext").clip(0, 3).alias("n_ext3"))
    return _block(data, "y", ["n_ext3"], treat={"n_ext3": "gt0"})


def competition(f: pl.DataFrame, politics: pl.DataFrame) -> dict[str, Any]:
    """F joined (inner) to `politics_panel` of election e (not c), then one fit per outcome."""
    joined = f.join(
        politics.select(
            pl.col("cd_ibge").cast(pl.Utf8),
            pl.col("election").cast(pl.Int64).alias("e"),
            pl.col("n_mayor_cands").cast(pl.Float64),
            pl.col("enc_mayor").cast(pl.Float64),
        ),
        on=["cd_ibge", "e"],
        how="inner",
    )
    out: dict[str, Any] = {"rows_without_politics": f.height - joined.height}
    for outcome in ("n_mayor_cands", "enc_mayor"):
        sub = joined.filter(pl.col(outcome).is_not_null())
        block = _block(sub, outcome, ["anyshock"])
        block["mean_y"] = _num(sub[outcome].mean()) if sub.height else None
        out[outcome] = block
    return out


# --- Results


def _clean(value: Any) -> Any:
    """JSON-safe: NaN and infinity become null; keys become strings."""
    if isinstance(value, dict):
        return {str(k): _clean(v) for k, v in value.items()}
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (float, np.floating)):
        return float(value) if np.isfinite(value) else None
    if isinstance(value, np.integer):
        return int(value)
    return value


def _guard(name: str, build: Any, *args: Any) -> dict[str, Any]:
    """A reported block that cannot even be built writes only `error`."""
    try:
        return build(*args)
    except Exception as exc:  # reported only
        return {"error": type(exc).__name__, "block": name}


def build_results(
    rain: pl.DataFrame, panels: list[pl.DataFrame], politics: pl.DataFrame
) -> dict[str, Any]:
    """Everything the run reports. All inputs are restricted and prepared already."""
    shocks, _ = town_shocks(rain)
    winners = winner_rows(panels)
    f, _ = build_f(winners, shocks)
    main, power = main_blocks(f)
    finite = all(
        _is_number(x)
        for x in (main["b"], main["se_town"], main["p"], power["mde"], main["ci_abs_max"])
    )
    return _clean(
        {
            "main": main,
            "power": power,
            "split_types": _guard("split_types", split_types, f),
            "by_region": _guard("by_region", by_region, f),
            "by_eligible": _guard("by_eligible", by_eligible, f),
            "by_election": _guard("by_election", by_election, f),
            "count": _guard("count", count, f),
            "competition": _guard("competition", competition, f, politics),
            "coverage": coverage(f),
            "estimates": {"finite": finite},
        }
    )


def run(store: Store, paths: dict[str, str]) -> tuple[str, dict[str, Any]]:
    """Read the files through `store`, restrict, and return (summary.md, results).

    `paths` has `rain`, `panel_<c>` for each cohort c and `politics_<e>` for each election e.
    """
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:

        def read(key: str, columns: list[str]) -> pl.DataFrame:
            local = Path(tmp) / f"{key}.parquet"
            store.download(paths[key], local)
            frame = restrict(pl.read_parquet(local, columns=columns), half, "cd_ibge")
            local.unlink()
            return frame

        rain = read("rain", RAIN_COLUMNS)
        panels = [prepare_panel(read(f"panel_{c}", PANEL_COLUMNS), half) for c in COHORTS]
        politics = pl.concat([read(f"politics_{e}", POLITICS_COLUMNS) for e in ELECTIONS])
    results = build_results(rain, panels, politics)
    return summarize(results), results


# --- Summary


def _fmt(value: float | None, digits: int = 4) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def _pp(value: float | None) -> str:
    return "n/a" if value is None else f"{100 * value:.2f}"


def _terms_line(block: dict[str, Any]) -> str:
    if block.get("error"):
        return f"error: {block['error']}"
    parts = [
        f"{t}: b {_fmt(v['b'])}, SE {_fmt(v['se'])}, p {_fmt(v['p'])}"
        for t, v in block["terms"].items()
    ]
    return "; ".join(parts) + f" ({block['n_fit']} rows fitted)"


def summarize(results: dict[str, Any]) -> str:
    m, pw, est = results["main"], results["power"], results["estimates"]
    lines = [
        "Main run of idea 0045 (campaign 0043, s3): national exploration half. Does a month of "
        "extreme rain or a severe drought from October of e - 1 to September of e change the "
        "chance that the mayor's party wins again at e? Fit "
        "`y ~ anyshock | cd_ibge + uf_e`, clustered by town.",
        "",
        "## Primary result",
        "",
        f"- effect of a shock: {_pp(m['b'])} percentage points (SE {_pp(m['se_town'])}, "
        f"p {_fmt(m['p'])}); 95% interval {_pp(m['ci_low'])} to {_pp(m['ci_high'])} points, "
        f"against the 5 points worth knowing",
        f'- reading: {m["reading"]} ("against" if the interval lies inside -5 to 5 points, '
        'else "effect" if p < 0.05, else "undecided"; the kill rules decide the step)',
        f"- rows {m['n']} ({m['n_fit']} fitted), rows with a shock {m['n_treated']['anyshock']}, "
        f"towns {m['n_towns']}, state x election cells {m['n_cells']}, mean of y {_fmt(m['base'])}",
        f"- state-clustered SE {_pp(m['se_state'])} points, p {_fmt(m['p_state'])} (reported only)",
        f"- MDE = {Z:.4f} x SE = {_pp(pw['mde'])} points; "
        f"margin over 5 points {_fmt(pw['margin'])}; "
        f"MDE with the state SE {_pp(pw['mde_state'])} points",
        f"- error: {m['error']}; all primary numbers finite: {est['finite']}",
        "",
        "## Reported only",
        "",
    ]
    for name in ("split_types", "by_region", "by_eligible", "by_election", "count"):
        block = results[name]
        lines.append(f"- {name}: {_terms_line(block)}")
        if isinstance(block.get("diff"), dict):
            lines.append(
                f"  - difference: b {_fmt(block['diff']['b'])}, SE {_fmt(block['diff']['se'])}"
            )
    comp = results["competition"]
    lines.append(
        f"- competition: rows of F without a politics row: {comp.get('rows_without_politics')}"
    )
    for outcome in ("n_mayor_cands", "enc_mayor"):
        if outcome in comp:
            lines.append(
                f"  - {outcome}: {_terms_line(comp[outcome])}; mean {_fmt(comp[outcome]['mean_y'])}"
            )
    cov = results["coverage"]
    lines += [
        f"- coverage: rows {cov['rows']}, shock rows {cov['shock_rows']}, towns {cov['towns']}",
        "",
        "## Caveats",
        "",
        "- Exploration half only. Not a finding until the confirmation half.",
        "- A month above the 99th percentile is not always a disaster, and CHIRPS is coarse, so "
        "the estimate is the effect of a physical shock, diluted toward zero.",
        "- Relief is political (declarations go more to aligned mayors). That is a mechanism of "
        "a positive term, not a threat to the shock's randomness.",
    ]
    return "\n".join(lines)


# --- Entry point


def _paths(manifest: str, pattern: str) -> str:
    data = json.loads((MANIFESTS / f"{manifest}.json").read_text(encoding="utf-8"))
    sealed = {f["path"] if isinstance(f, dict) else str(f) for f in data.get("sealed_files") or []}
    hits = sorted(
        f["path"]
        for f in data["files"]
        if re.search(pattern, f["path"])
        and not f["path"].startswith("sealed/")
        and f["path"] not in sealed
    )
    if not hits:
        raise SystemExit(f"{manifest}: no file matches {pattern}")
    return hits[0]


def resolve_paths() -> dict[str, str]:
    """The path of every input file, from the three manifests."""
    paths = {"rain": _paths("rain_exposure", r"(^|/)rain_monthly\.parquet$")}
    for c in COHORTS:
        paths[f"panel_{c}"] = _paths("mayor_incumbency_panel", rf"(^|/)panel_{c}\.parquet$")
    for e in ELECTIONS:
        paths[f"politics_{e}"] = _paths("politics_panel", rf"(^|/)politics_panel_{e}\.parquet$")
    return paths


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    summary, results = run(store, resolve_paths())
    write_results(args.out_dir, summary, results)


if __name__ == "__main__":
    main()
