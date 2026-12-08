"""Main run for Pix and visible works: pass-through, lead and secondaries (idea 0041, s3).

Idea 0041 (`research/ideas/0041-pix-buys-visible-works.md`), campaign
`research/campaigns/0041-pix-buys-visible-works/campaign.md`, step s3; its run is step s4.
Decisions 0001, 0007 and 0011: the national exploration half only, every frame restricted right
after it is read. Data contracts: `data/contracts/transferegov_pix_plans.md`,
`data/contracts/function_spending_panel.md` and `data/contracts/mayor_incumbency_panel.md`.

The treatment and the fit rows F are the gate's (`0041_pixworks_gate.py`), for five classes: three
visible (obras, eventos, maquinas) and two services (saude, educ_social). The outcome `y` is the
class's town spending per inhabitant of 2020-2024. Exploration half only: not a finding until the
confirmation half.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import tempfile
import warnings
from functools import reduce
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.power import z_multiplier
from terrain.storage import GCSStore, Store

REPO = Path(__file__).resolve().parents[1]
MANIFESTS = REPO / "data" / "manifests" / "build"

Z = z_multiplier()  # decision 0007
BOUND = 1.959964  # 95% two-sided normal bound
BENCHMARK = 0.17  # the idea's benchmark
BAR = 0.42  # the idea's judgement bar for the pass-through
IDEA_MDE = 0.165  # the idea's stand-in MDE, for comparison only
MDE_LIMIT = 0.25
LEAD_LIMIT = 0.25
FLYPAPER_BAR = 0.5
VISIBLE = {"obras": ["15", "26"], "eventos": ["13", "27"], "maquinas": ["20"]}
SERVICES = {"saude": ["10"], "educ_social": ["08", "12"]}
CLASSES = {**VISIBLE, **SERVICES}
FIT_YEARS = range(2020, 2025)

PLAN_COLUMNS = ["cd_ibge", "plan_year", "plan_status", "recipient", "value", "functions"]
FUNCTION_COLUMNS = [f"fn_{f}" for f in ("08", "10", "12", "13", "15", "20", "26", "27")]
PANEL_COLUMNS = [
    "cd_ibge",
    "year",
    "reported",
    "population",
    "total_spending",
    *FUNCTION_COLUMNS,
]
PANEL_YEARS = (2019, 2024)
INCUMBENCY_COLUMNS = ["cd_ibge", "win", "finalist_eligible"]

FINITE_FIELDS = [
    ("main", "b0"),
    ("main", "b1"),
    ("main", "sum"),
    ("main", "sum_se"),
    ("main", "sum_p"),
    ("main", "ci_high"),
    ("power", "mde"),
    ("lead", "b"),
    ("lead", "se"),
    ("lead", "p"),
    ("lead", "fail"),
]
LAG_KEYS = [
    "b0",
    "b0_se",
    "b0_p",
    "b1",
    "b1_se",
    "b1_p",
    "sum",
    "sum_se",
    "sum_p",
    "ci_low",
    "ci_high",
    "n_fit",
]


class FitError(Exception):
    """A fit that cannot be made; the message names the reason, never a value."""


# --- Reading


def read_plans(frame: pl.DataFrame, half: frozenset[str]) -> pl.DataFrame:
    """Plans of the exploration half only, as read (`PLAN_COLUMNS`)."""
    return restrict(frame.select(PLAN_COLUMNS).with_columns(pl.col("cd_ibge").cast(pl.Utf8)), half)


def read_panel(path: Path, half: frozenset[str]) -> pl.DataFrame:
    """Panel years 2019-2024, the listed columns, restricted to the half."""
    frame = (
        pl.scan_parquet(path)
        .filter(pl.col("year").is_between(PANEL_YEARS[0], PANEL_YEARS[1]))
        .select(PANEL_COLUMNS)
        .collect()
    )
    return restrict(frame.with_columns(pl.col("cd_ibge").cast(pl.Utf8)), half)


def read_incumbency(path: Path, half: frozenset[str]) -> pl.DataFrame:
    """`win` and `finalist_eligible` only, restricted to the half."""
    frame = pl.scan_parquet(path).select(INCUMBENCY_COLUMNS).collect()
    return restrict(frame.with_columns(pl.col("cd_ibge").cast(pl.Utf8)), half)


# --- Treatment (the gate's, for five classes)


def _class_value(cls: str) -> pl.Expr:
    """A plan's value x (its functions in class `cls`) / (all its functions); 0 without any."""
    nf = pl.col("functions").list.len().fill_null(0)
    k = (
        pl.col("functions")
        .list.eval(pl.element().is_in(CLASSES[cls]).cast(pl.Int64))
        .list.sum()
        .fill_null(0)
    )
    value = pl.col("value").cast(pl.Float64).fill_null(0.0)
    return pl.when(nf > 0).then(value * k / nf).otherwise(0.0)


def _accepted(plans: pl.DataFrame) -> pl.DataFrame:
    return plans.filter(
        (pl.col("plan_status") == "CIENTE")
        & (pl.col("recipient") == "municipality")
        & pl.col("plan_year").is_between(2019, 2024)
    )


def plan_values(plans: pl.DataFrame) -> pl.DataFrame:
    """Accepted plans of towns, plan years 2019-2024: reais by (cd_ibge, cls, year)."""
    accepted = _accepted(plans)
    parts = [
        accepted.group_by("cd_ibge", "plan_year")
        .agg(_class_value(cls).sum().alias("v"))
        .with_columns(pl.lit(cls).alias("cls"))
        .select("cd_ibge", "cls", pl.col("plan_year").cast(pl.Int64).alias("year"), "v")
        for cls in CLASSES
    ]
    return pl.concat(parts)


def _class_sum(cls: str) -> pl.Expr:
    """Sum of the class's function columns; null if any of them is null."""
    return reduce(lambda a, b: a + b, (pl.col(f"fn_{f}").cast(pl.Float64) for f in CLASSES[cls]))


def treatment(plans: pl.DataFrame, panel: pl.DataFrame) -> pl.DataFrame:
    """Town x class x year, 2019-2024: `x`, `x_lag`, `x_lead` and the outcome `y`.

    `x` = the class value of the year's plans over the town's population of the year (null
    without a population above 0). A year with no plan has value 0, so the lag of 2020 exists
    (0 without a 2019 plan). `y` = the class's function spending over the population of year t;
    null if any of its columns is null.
    """
    base = panel.select(
        "cd_ibge",
        pl.col("year").cast(pl.Int64),
        pl.col("reported").cast(pl.Boolean),
        pl.col("population").cast(pl.Float64),
        *[pl.col(c).cast(pl.Float64) for c in FUNCTION_COLUMNS],
    )
    parts = [
        base.select(
            "cd_ibge",
            "year",
            "reported",
            "population",
            pl.lit(cls).alias("cls"),
            _class_sum(cls).alias("s"),
        )  # fmt: skip
        for cls in CLASSES
    ]
    grid = (
        pl.concat(parts)
        .join(plan_values(plans), on=["cd_ibge", "cls", "year"], how="left")
        .with_columns(pl.col("v").fill_null(0.0))
        .with_columns(
            pl.when(pl.col("population") > 0)
            .then(pl.col("v") / pl.col("population"))
            .otherwise(None)
            .alias("x"),
            pl.when(pl.col("population") > 0)
            .then(pl.col("s") / pl.col("population"))
            .otherwise(None)
            .alias("y"),
        )
    )
    lag = grid.select(
        "cd_ibge", "cls", (pl.col("year") + 1).alias("year"), pl.col("x").alias("x_lag")
    )
    lead = grid.select(
        "cd_ibge", "cls", (pl.col("year") - 1).alias("year"), pl.col("x").alias("x_lead")
    )
    return (
        grid.join(lag, on=["cd_ibge", "cls", "year"], how="left")
        .join(lead, on=["cd_ibge", "cls", "year"], how="left")
        .with_columns(
            (pl.col("cd_ibge") + "_" + pl.col("cls")).alias("tc"),
            (pl.col("cls") + "_" + pl.col("year").cast(pl.Utf8)).alias("cy"),
            pl.col("year").cast(pl.Utf8).alias("yr"),
        )
    )


def fit_rows(table: pl.DataFrame) -> pl.DataFrame:
    """Rows F: year 2020-2024, `reported` true and a population above 0 in year t."""
    return table.filter(
        (pl.col("year") >= FIT_YEARS.start)
        & pl.col("reported").fill_null(False)
        & (pl.col("population") > 0)
    )


def flypaper_table(plans: pl.DataFrame, panel: pl.DataFrame) -> pl.DataFrame:
    """Town x year rows of 2020-2024: `y` = total spending, `x` = all accepted Pix value, per head.

    Plans with no function count here (their value is in no class).
    """
    values = (
        _accepted(plans)
        .group_by("cd_ibge", "plan_year")
        .agg(pl.col("value").cast(pl.Float64).fill_null(0.0).sum().alias("v"))
        .select("cd_ibge", pl.col("plan_year").cast(pl.Int64).alias("year"), "v")
    )
    grid = (
        panel.select(
            "cd_ibge",
            pl.col("year").cast(pl.Int64),
            pl.col("reported").cast(pl.Boolean),
            pl.col("population").cast(pl.Float64),
            pl.col("total_spending").cast(pl.Float64),
        )
        .join(values, on=["cd_ibge", "year"], how="left")
        .with_columns(pl.col("v").fill_null(0.0))
        .with_columns(
            pl.when(pl.col("population") > 0)
            .then(pl.col("v") / pl.col("population"))
            .otherwise(None)
            .alias("x"),
            pl.when(pl.col("population") > 0)
            .then(pl.col("total_spending") / pl.col("population"))
            .otherwise(None)
            .alias("y"),
        )
    )
    lag = grid.select("cd_ibge", (pl.col("year") + 1).alias("year"), pl.col("x").alias("x_lag"))
    return (
        grid.join(lag, on=["cd_ibge", "year"], how="left")
        .filter(
            (pl.col("year") >= FIT_YEARS.start)
            & pl.col("reported").fill_null(False)
            & (pl.col("population") > 0)
            & pl.col("total_spending").is_not_null()
        )
        .with_columns(pl.col("year").cast(pl.Utf8).alias("yr"))
    )


# --- Fits


class Fit:
    """One pyfixest fit: coefficients, their variance matrix and the observations used."""

    def __init__(self, beta: dict[str, float], v: np.ndarray, names: list[str], n_fit: int):
        self.beta = beta
        self.v = v
        self.names = names
        self.n_fit = n_fit

    def stat(self, term: str) -> tuple[float, float, float]:
        """(coefficient, SE, two-sided normal p-value)."""
        i = self.names.index(term)
        return _stat(self.beta[term], float(self.v[i, i]))

    def total(self, terms: list[str]) -> tuple[float, float, float]:
        """The sum of `terms`: its SE from sqrt of the sum of their variance matrix."""
        idx = [self.names.index(t) for t in terms]
        return _stat(sum(self.beta[t] for t in terms), float(self.v[np.ix_(idx, idx)].sum()))


def _stat(b: float, var: float) -> tuple[float, float, float]:
    if not (math.isfinite(var) and var > 0):
        raise FitError("the variance is not a positive number")
    se = math.sqrt(var)
    return b, se, math.erfc(abs(b / se) / math.sqrt(2.0))


def fit_model(rows: pl.DataFrame, formula: str, terms: list[str]) -> Fit:
    """Fit with CRV1 by `cd_ibge`. Raises `FitError` if a term cannot be estimated."""
    import pyfixest as pf

    if rows.height == 0:
        raise FitError("no rows")
    for term in terms:
        if rows[term].n_unique() < 2:
            raise FitError(f"{term} has no variation")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            model = pf.feols(formula, data=rows, vcov={"CRV1": "cd_ibge"})
        names = list(model._coefnames)  # ty: ignore[unresolved-attribute]  # pyfixest private
        v = np.asarray(model._vcov, dtype=float)  # ty: ignore[unresolved-attribute]  # pyfixest private
        n_fit = int(model._N)  # ty: ignore[unresolved-attribute]  # pyfixest private
        coef = model.coef()
        beta = {n: float(coef[n]) for n in names}
    except Exception as exc:  # any failure of the fit is reported, not a crash
        raise FitError(f"the fit failed ({type(exc).__name__})") from exc
    if any(t not in names for t in terms):
        raise FitError("a term was dropped by the fit")
    return Fit(beta, v, names, n_fit)


def prep(rows: pl.DataFrame, need: tuple[str, ...] = ("x_lag",)) -> tuple[pl.DataFrame, dict]:
    """Drop rows with a null `y`, then rows with a null term of `need`; count both."""
    null_y = int(rows["y"].is_null().sum())
    rows = rows.filter(pl.col("y").is_not_null())
    counts: dict[str, int] = {"rows_null_y": null_y}
    for col in need:
        counts[f"rows_null_{col.removeprefix('x_')}"] = int(rows[col].is_null().sum())
        rows = rows.filter(pl.col(col).is_not_null())
    return rows, counts


def cells(rows: pl.DataFrame) -> dict[str, int]:
    """Rows, towns and rows with `x` above 0: written before the fit (note N016)."""
    return {
        "n": int(rows.height),
        "towns": int(rows["cd_ibge"].n_unique()),
        "n_treated": int(rows.filter(pl.col("x") > 0).height),
    }


def lag_block(rows: pl.DataFrame, fe: str = "tc + cy") -> dict[str, Any]:
    """`y ~ x + x_lag | fe`: b0, b1, their sum, SEs, p-values and the 95% interval."""
    clean, counts = prep(rows)
    out: dict[str, Any] = {**cells(clean), **counts, **dict.fromkeys(LAG_KEYS)}
    try:
        fit = fit_model(clean, f"y ~ x + x_lag | {fe}", ["x", "x_lag"])
        out["b0"], out["b0_se"], out["b0_p"] = fit.stat("x")
        out["b1"], out["b1_se"], out["b1_p"] = fit.stat("x_lag")
        s, se, p = fit.total(["x", "x_lag"])
        out.update(
            {
                "sum": s,
                "sum_se": se,
                "sum_p": p,
                "ci_low": s - BOUND * se,
                "ci_high": s + BOUND * se,
                "n_fit": fit.n_fit,
            }
        )
    except FitError as exc:
        out["error"] = str(exc)
    return out


def same_year_block(rows: pl.DataFrame) -> dict[str, Any]:
    """`y ~ x | tc + cy` on the primary rows."""
    clean, counts = prep(rows, need=())
    out: dict[str, Any] = {**cells(clean), **counts, "b": None, "se": None, "p": None}
    out["n_fit"] = None
    try:
        fit = fit_model(clean, "y ~ x | tc + cy", ["x"])
        out["b"], out["se"], out["p"] = fit.stat("x")
        out["n_fit"] = fit.n_fit
    except FitError as exc:
        out["error"] = str(exc)
    return out


def main_blocks(visible: pl.DataFrame) -> tuple[dict[str, Any], dict[str, Any]]:
    """The primary model and its power numbers."""
    block = lag_block(visible)
    block["benchmark"] = BENCHMARK
    block["above_benchmark"] = None if block["sum"] is None else block["sum"] - BENCHMARK
    power: dict[str, Any] = {
        "mde": None,
        "margin": None,
        "idea_mde": IDEA_MDE,
        "ratio_to_idea": None,
    }
    if block["sum_se"] is not None:
        mde = Z * block["sum_se"]
        power.update({"mde": mde, "margin": mde / MDE_LIMIT, "ratio_to_idea": mde / IDEA_MDE})
    return block, power


def lead_block(visible: pl.DataFrame) -> dict[str, Any]:
    """The idea's k4: `y ~ x + x_lag + x_lead | tc + cy` on visible rows of 2020-2023."""
    sub = visible.filter(pl.col("year") <= 2023)
    clean, counts = prep(sub, need=("x_lag", "x_lead"))
    out: dict[str, Any] = {
        **cells(clean),
        **counts,
        **dict.fromkeys(["b", "se", "p", "sum", "sum_se", "n_fit", "fail"]),
    }
    try:
        fit = fit_model(clean, "y ~ x + x_lag + x_lead | tc + cy", ["x", "x_lag", "x_lead"])
        out["b"], out["se"], out["p"] = fit.stat("x_lead")
        out["sum"], out["sum_se"], _ = fit.total(["x", "x_lag"])
        out["n_fit"] = fit.n_fit
        if math.isfinite(out["b"]) and math.isfinite(out["p"]):
            out["fail"] = int(out["b"] > LEAD_LIMIT and out["p"] < 0.05)
    except FitError as exc:
        out["error"] = str(exc)
    return out


# --- Reported only


def first_term_towns(incumbency: pl.DataFrame) -> tuple[set[str], set[str]]:
    """Towns whose 2020 winner has `finalist_eligible` true, and those with it false.

    A town with two winner rows raises `ValueError`. Towns with no winner row or a null
    `finalist_eligible` are in neither set.
    """
    win = _as_bool(incumbency, "win")
    eligible = _as_bool(incumbency, "finalist_eligible")
    winners = incumbency.select("cd_ibge", win.alias("win"), eligible.alias("eligible")).filter(
        pl.col("win").fill_null(False)
    )
    counts = winners.group_by("cd_ibge").len()
    if counts.filter(pl.col("len") > 1).height:
        raise ValueError("a town has two winner rows in panel_2020")
    known = winners.filter(pl.col("eligible").is_not_null())
    yes = set(known.filter(pl.col("eligible"))["cd_ibge"])
    no = set(known.filter(~pl.col("eligible"))["cd_ibge"])
    return yes, no


def _as_bool(frame: pl.DataFrame, column: str) -> pl.Expr:
    """The column as a boolean, whether it is stored as a boolean, a number or text."""
    dtype = frame.schema[column]
    col = pl.col(column)
    if dtype == pl.Boolean:
        return col
    if dtype == pl.Utf8:
        flag = col.str.to_lowercase().is_in(["true", "1"])
    else:
        flag = col.cast(pl.Float64) != 0
    return pl.when(col.is_not_null()).then(flag).otherwise(None)


def first_term_block(visible: pl.DataFrame, incumbency: pl.DataFrame) -> dict[str, Any]:
    yes, no = first_term_towns(incumbency)
    towns = set(visible["cd_ibge"])
    return {
        "eligible": lag_block(visible.filter(pl.col("cd_ibge").is_in(sorted(yes)))),
        "not_eligible": lag_block(visible.filter(pl.col("cd_ibge").is_in(sorted(no)))),
        "towns_unknown": len(towns - yes - no),
    }


def by_year_block(f: pl.DataFrame) -> dict[str, Any]:
    """Rows of F and rows with `x` above 0 by class and year; no outcome split."""
    out: dict[str, Any] = {}
    for cls in CLASSES:
        sub = f.filter(pl.col("cls") == cls)
        out[cls] = {
            str(y): {
                "rows": int(sub.filter(pl.col("year") == y).height),
                "treated": int(sub.filter((pl.col("year") == y) & (pl.col("x") > 0)).height),
            }
            for y in FIT_YEARS
        }
    return out


# --- Results


def _clean(value: Any) -> Any:
    """JSON-safe: NaN and infinity become null."""
    if isinstance(value, dict):
        return {str(k): _clean(v) for k, v in value.items()}
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (float, np.floating)):
        return float(value) if np.isfinite(value) else None
    if isinstance(value, np.integer):
        return int(value)
    return value


def _is_finite_number(value: Any) -> bool:
    if isinstance(value, bool) or value is None:
        return False
    return isinstance(value, (int, float, np.integer, np.floating)) and bool(np.isfinite(value))


def build_results(
    plans: pl.DataFrame,
    panel: pl.DataFrame,
    incumbency: pl.DataFrame,
) -> dict[str, Any]:
    """Everything the run reports, from frames already restricted to the exploration half."""
    table = treatment(plans, panel)
    f = fit_rows(table)
    visible = f.filter(pl.col("cls").is_in(list(VISIBLE)))
    main, power = main_blocks(visible)
    lead = lead_block(visible)
    results: dict[str, Any] = {
        "main": main,
        "power": power,
        "lead": lead,
        "same_year": same_year_block(visible),
        "by_class": {
            cls: lag_block(f.filter(pl.col("cls") == cls), fe="cd_ibge + yr") for cls in VISIBLE
        },
        "services": {
            cls: lag_block(f.filter(pl.col("cls") == cls), fe="cd_ibge + yr") for cls in SERVICES
        },
        "flypaper": {
            **lag_block(flypaper_table(plans, panel), fe="cd_ibge + yr"),
            "bar": FLYPAPER_BAR,
        },
        "by_period": {
            "2020_2022": lag_block(visible.filter(pl.col("year") <= 2022)),
            "2023_2024": lag_block(visible.filter(pl.col("year") >= 2023)),
        },
        "first_term": first_term_block(visible, incumbency),
        "by_year": by_year_block(f),
    }
    finite = all(_is_finite_number(results[a].get(b)) for a, b in FINITE_FIELDS)
    results["estimates"] = {"finite": finite}
    return _clean(results)


def run(
    store: Store, plans_path: str, panel_path: str, incumbency_path: str
) -> tuple[str, dict[str, Any]]:
    """Read the three files through `store`, restrict, and return (summary.md, results)."""
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:
        local = Path(tmp) / "plans.parquet"
        store.download(plans_path, local)
        plans = read_plans(pl.read_parquet(local, columns=PLAN_COLUMNS), half)
        local.unlink()
        local = Path(tmp) / "town_year.parquet"
        store.download(panel_path, local)
        panel = read_panel(local, half)
        local.unlink()
        local = Path(tmp) / "panel_2020.parquet"
        store.download(incumbency_path, local)
        incumbency = read_incumbency(local, half)
        local.unlink()
    results = build_results(plans, panel, incumbency)
    return summarize(results), results


# --- Summary


def _fmt(value: Any, digits: int = 4) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def _row(name: str, b: dict[str, Any]) -> str:
    note = f" ({b['error']})" if "error" in b else ""
    if "sum" in b:
        return (
            f"- {name}: beta_0 + beta_1 = {_fmt(b['sum'])} (SE {_fmt(b['sum_se'])}, "
            f"p {_fmt(b['sum_p'])}); beta_0 {_fmt(b['b0'])}, beta_1 {_fmt(b['b1'])}; "
            f"{b['n']} rows, {b['towns']} towns, {b['n_treated']} treated{note}."
        )
    return (
        f"- {name}: b = {_fmt(b['b'])} (SE {_fmt(b['se'])}, p {_fmt(b['p'])}); "
        f"{b['n']} rows, {b['towns']} towns, {b['n_treated']} treated{note}."
    )


def summarize(results: dict[str, Any]) -> str:
    main, power, lead = results["main"], results["power"], results["lead"]
    ft = results["first_term"]
    lines = [
        "Main run of idea 0041 (campaign 0041, s3): national exploration half, Pix plans and "
        "town spending on visible functions, 2020-2024.",
        "",
        "## Primary result",
        "",
        f"- Cumulative pass-through beta_0 + beta_1 (main.sum) = {_fmt(main['sum'])} reais per "
        f"real, 95% interval [{_fmt(main['ci_low'])}, {_fmt(main['ci_high'])}] (SE "
        f"{_fmt(main['sum_se'])}); beta_0 {_fmt(main['b0'])}, beta_1 {_fmt(main['b1'])}.",
        f"- Against the benchmark {BENCHMARK} (above it by {_fmt(main['above_benchmark'])}) and "
        f"the bar {BAR}.",
        f"- {main['n']} rows ({main['n_fit']} in the fit), {main['towns']} towns, "
        f"{main['n_treated']} rows with Pix; {main['rows_null_y']} rows left out for a null "
        f"spending, {main['rows_null_lag']} for a null lag."
        + (f" The fit failed: {main['error']}." if "error" in main else ""),
        "",
        "## Power",
        "",
        f"- Realised MDE (power.mde) = {_fmt(power['mde'])} against {MDE_LIMIT} (margin "
        f"{_fmt(power['margin'])}) and the idea's stand-in {IDEA_MDE} (ratio "
        f"{_fmt(power['ratio_to_idea'])}).",
        "",
        "## Lead (k4)",
        "",
        f"- Coefficient on next year's Pix (lead.b) = {_fmt(lead['b'])} (SE {_fmt(lead['se'])}, "
        f"p {_fmt(lead['p'])}); lead.fail = {lead['fail']} (1 only if the lead is above "
        f"{LEAD_LIMIT} and p below 0.05; a negative lead is reported, not a kill). "
        f"{lead['n']} rows." + (f" The fit failed: {lead['error']}." if "error" in lead else ""),
        "",
        "## Reported only (no rule reads these)",
        "",
        _row("same year", results["same_year"]),
        *[_row(f"class {cls}", b) for cls, b in results["by_class"].items()],
        *[_row(f"services {cls}", b) for cls, b in results["services"].items()],
        _row(f"flypaper (total spending; judgement bar {FLYPAPER_BAR})", results["flypaper"]),
        _row("2020-2022", results["by_period"]["2020_2022"]),
        _row(
            "2023-2024 (EC 126/2022 raised the amendment quota)", results["by_period"]["2023_2024"]
        ),
        _row("first term eligible", ft["eligible"]),
        _row("first term not eligible", ft["not_eligible"]),
        f"- Towns with an unknown first-term status, left out of both: {ft['towns_unknown']}.",
        "- Rows and treated rows by class and year are in results.json (by_year).",
        "",
        "## Caveats",
        "",
        "- Exploration half only. Not a finding until the confirmation half.",
        "- The timing of Pix within a town is not random: a town that plans a work may ask for "
        "Pix and spend its own money too. The lead tests the most direct version.",
        "- Booking across functions biases each class toward zero.",
        "- Plans are declarations, not payments.",
        "",
        f"All kill-rule fields finite (estimates.finite): {results['estimates']['finite']}.",
    ]
    return "\n".join(lines)


# --- Entry point


def _paths(manifest: str, pattern: str) -> str:
    data = json.loads((MANIFESTS / f"{manifest}.json").read_text(encoding="utf-8"))
    sealed = {f["path"] for f in data.get("sealed_files", [])}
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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    plans_path = _paths("transferegov_pix_plans", r"(^|/)plans\.parquet$")
    panel_path = _paths("function_spending_panel", r"(^|/)town_year\.parquet$")
    incumbency_path = _paths("mayor_incumbency_panel", r"(^|/)panel_2020\.parquet$")
    summary, results = run(store, plans_path, panel_path, incumbency_path)
    write_results(args.out_dir, summary, results)


if __name__ == "__main__":
    main()
