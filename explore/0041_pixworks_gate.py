"""The gate for Pix and visible works: coverage and power on the real rows (idea 0041, s1).

Idea 0041 (`research/ideas/0041-pix-buys-visible-works.md`, "Design", "Power (R-POWER)" and its
kill criteria k1 and k2), campaign `research/campaigns/0041-pix-buys-visible-works/campaign.md`,
step s1; its run is step s2. Decisions 0001, 0007 and 0011: the national exploration half only,
every frame restricted right after it is read. Data contracts:
`data/contracts/transferegov_pix_plans.md` and `data/contracts/function_spending_panel.md`.

The script builds the class treatment (official function codes, accepted plans by plan year, per
inhabitant), counts the towns with visible Pix money and with reported accounts (k1, k2),
recomputes the idea's power check on a stand-in outcome built from 2015-2019 spending (k3) and
checks that every gate number is finite (k4). From 2020-2024 it reads only `reported` and
`population` of the panel: no town spending of those years. The stand-in's standard error is a
design number; its coefficient is neither computed nor written. Nothing here is a finding.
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

Z = z_multiplier()  # 2.8016 (decision 0007)
IPCA = 1.33  # IPCA 2020-2024 (idea 0041)
SHIFT = 5  # years: the stand-in outcome of year t is the spending of year t - SHIFT
CLASSES = {"obras": ["15", "26"], "eventos": ["13", "27"], "maquinas": ["20"]}
MDE_FAIL = 99.0  # `power.mde` when the fit cannot be made: k3 then kills
THRESHOLDS = {"visible_towns_min": 1500, "reported_share_min": 0.95, "mde_max": 0.20}
# The idea's own numbers: for comparison only, never in a rule.
IDEA_SE = 0.0587
IDEA_MDE = 0.165
IDEA_BENCHMARK = 0.17
FIT_YEARS = range(2020, 2025)

PLAN_COLUMNS = ["cd_ibge", "plan_year", "plan_status", "recipient", "value", "functions"]
# Years 2019-2024 read only these four columns: never `total_spending` or an `fn_*` column.
RECENT_COLUMNS = ["cd_ibge", "year", "reported", "population"]
RECENT_YEARS = (2019, 2024)
FUNCTION_COLUMNS = [f"fn_{f}" for f in ("13", "15", "20", "26", "27")]
HIST_COLUMNS = [*RECENT_COLUMNS, "total_spending", *FUNCTION_COLUMNS]
HIST_YEARS = (2013, 2019)


class GateError(Exception):
    """A fit that cannot be made; the message names the reason, never a value."""


# --- Reading


def read_plans(frame: pl.DataFrame, half: frozenset[str]) -> pl.DataFrame:
    """Plans of the exploration half only, as read (`PLAN_COLUMNS`)."""
    frame = restrict(frame.select(PLAN_COLUMNS).with_columns(pl.col("cd_ibge").cast(pl.Utf8)), half)
    return frame


def read_panel(
    path: Path, years: tuple[int, int], columns: list[str], half: frozenset[str]
) -> pl.DataFrame:
    """One part of the panel: filter on `year` first, then select, then restrict to the half."""
    frame = (
        pl.scan_parquet(path)
        .filter(pl.col("year").is_between(years[0], years[1]))
        .select(columns)
        .collect()
    )
    return restrict(frame.with_columns(pl.col("cd_ibge").cast(pl.Utf8)), half)


# --- Treatment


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


def plan_values(plans: pl.DataFrame) -> pl.DataFrame:
    """Accepted plans of towns, plan years 2019-2024: reais by (cd_ibge, cls, year)."""
    accepted = plans.filter(
        (pl.col("plan_status") == "CIENTE")
        & (pl.col("recipient") == "municipality")
        & pl.col("plan_year").is_between(2019, 2024)
    )
    parts = [
        accepted.group_by("cd_ibge", "plan_year")
        .agg(_class_value(cls).sum().alias("v"))
        .with_columns(pl.lit(cls).alias("cls"))
        .select("cd_ibge", "cls", pl.col("plan_year").cast(pl.Int64).alias("year"), "v")
        for cls in CLASSES
    ]
    return pl.concat(parts)


def treatment(plans: pl.DataFrame, recent: pl.DataFrame) -> pl.DataFrame:
    """Town x class x year, 2019-2024: `x`, `x_lag` (year t-1), `x_lead` (year t+1).

    `x` = the class value of the year's plans over the town's population of the year (null
    without a population above 0). A year with no plan has value 0, so the lag of 2020 exists
    (0 without a 2019 plan); a lag or lead is null only where the other year's `x` is.
    """
    classes = pl.DataFrame({"cls": list(CLASSES)})
    grid = (
        recent.select(
            "cd_ibge",
            pl.col("year").cast(pl.Int64),
            pl.col("reported").cast(pl.Boolean),
            pl.col("population").cast(pl.Float64),
        )
        .join(classes, how="cross")
        .join(plan_values(plans), on=["cd_ibge", "cls", "year"], how="left")
        .with_columns(
            pl.col("v").fill_null(0.0),
        )
        .with_columns(
            pl.when(pl.col("population") > 0)
            .then(pl.col("v") / pl.col("population"))
            .otherwise(None)
            .alias("x")
        )
    )
    lag = grid.select(
        "cd_ibge", "cls", (pl.col("year") + 1).alias("year"), pl.col("x").alias("x_lag")
    )
    lead = grid.select(
        "cd_ibge", "cls", (pl.col("year") - 1).alias("year"), pl.col("x").alias("x_lead")
    )
    return grid.join(lag, on=["cd_ibge", "cls", "year"], how="left").join(
        lead, on=["cd_ibge", "cls", "year"], how="left"
    )


def fit_rows(table: pl.DataFrame) -> pl.DataFrame:
    """Rows F: year 2020-2024, `reported` true and a population above 0 in year t."""
    return table.filter(
        (pl.col("year") >= FIT_YEARS.start)
        & pl.col("reported").fill_null(False)
        & (pl.col("population") > 0)
    )


# --- Coverage (k1, k2)


def _by_year(frame: pl.DataFrame) -> dict[str, int]:
    """Distinct towns of `frame` by year, 2020-2024 (0 for a year without rows)."""
    counts = {
        int(y): int(n)
        for y, n in frame.group_by("year").agg(pl.col("cd_ibge").n_unique()).iter_rows()
    }
    return {str(y): counts.get(y, 0) for y in FIT_YEARS}


def coverage_block(
    plans: pl.DataFrame, recent: pl.DataFrame, table: pl.DataFrame, f: pl.DataFrame
) -> dict[str, Any]:
    """Counts the kill rules k1 and k2 read, and the treatment-side counts reported only."""
    panel = recent.filter(pl.col("year") >= FIT_YEARS.start)
    reported = panel.filter(pl.col("reported").fill_null(False))
    panel_towns = int(panel["cd_ibge"].n_unique())
    reported_towns = int(reported["cd_ibge"].n_unique())
    all_reported_rows = table.filter(
        (pl.col("year") >= FIT_YEARS.start) & pl.col("reported").fill_null(False)
    )
    visible = f.filter(pl.col("x") > 0)
    by_status = plans.group_by(pl.col("plan_status").fill_null("null")).len()
    share_treated: dict[str, float | None] = {}
    mean_x: dict[str, float | None] = {}
    for cls in CLASSES:
        x = f.filter(pl.col("cls") == cls)["x"]
        share_treated[cls] = float((x > 0).mean()) if x.len() else None  # ty: ignore[invalid-argument-type]  # polars
        mean_x[cls] = float(x.mean()) if x.len() else None  # ty: ignore[invalid-argument-type]  # polars
    return {
        "visible_towns": int(visible["cd_ibge"].n_unique()),
        "reported_share": reported_towns / panel_towns if panel_towns else None,
        "panel_towns": panel_towns,
        "reported_towns": reported_towns,
        "reported_by_year": _by_year(reported),
        "plans": {str(s): int(n) for s, n in by_status.iter_rows()},
        "visible_towns_by_year": _by_year(visible),
        "share_treated": share_treated,
        "mean_x": mean_x,
        "rows_f": int(f.height),
        "towns_f": int(f["cd_ibge"].n_unique()),
        "rows_dropped_population": int(
            all_reported_rows.filter(~(pl.col("population") > 0).fill_null(False)).height
        ),
    }


# --- Stand-in outcome (k3)


def _class_sum(cls: str) -> pl.Expr:
    """Sum of the class's function columns; null if any of them is null."""
    return reduce(lambda a, b: a + b, (pl.col(f"fn_{f}").cast(pl.Float64) for f in CLASSES[cls]))


def hist_long(hist: pl.DataFrame) -> pl.DataFrame:
    """2013-2019 rows by class: `s` (class spending), reported and population of that year."""
    parts = [
        hist.select(
            "cd_ibge",
            pl.lit(cls).alias("cls"),
            pl.col("year").cast(pl.Int64).alias("year5"),
            pl.col("reported").cast(pl.Boolean).alias("reported5"),
            pl.col("population").cast(pl.Float64).alias("pop5"),
            _class_sum(cls).alias("s"),
        )
        for cls in CLASSES
    ]
    return pl.concat(parts)


def stand_in_rows(f: pl.DataFrame, hist: pl.DataFrame) -> pl.DataFrame:
    """Rows G: F's rows whose town reported year t-5 and has a class spending `s` of that year.

    `ystar` = `s` x IPCA / population of year t; `ystar_alt` divides by the population of t-5.
    """
    rows = (
        f.with_columns((pl.col("year") - SHIFT).alias("year5"))
        .join(hist_long(hist), on=["cd_ibge", "cls", "year5"], how="left")
        .filter(pl.col("reported5").fill_null(False) & pl.col("s").is_not_null())
    )
    return rows.with_columns(
        (pl.col("s") * IPCA / pl.col("population")).alias("ystar"),
        pl.when(pl.col("pop5") > 0)
        .then(pl.col("s") * IPCA / pl.col("pop5"))
        .otherwise(None)
        .alias("ystar_alt"),
        (pl.col("cd_ibge") + "_" + pl.col("cls")).alias("tc"),
        (pl.col("cls") + "_" + pl.col("year").cast(pl.Utf8)).alias("cy"),
    )


def _feols(rows: pl.DataFrame, formula: str) -> Any:
    import pyfixest as pf

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return pf.feols(formula, data=rows, vcov={"CRV1": "cd_ibge"})


def fit_se(rows: pl.DataFrame, formula: str, terms: list[str]) -> tuple[float, int]:
    """SE of the sum of `terms` and the fit's observations. Only the variance matrix is read.

    Raises `GateError` if there is no row, a term has no variation, the fit fails, or a term is
    dropped from it. No coefficient is read or returned.
    """
    if rows.height == 0:
        raise GateError("no rows")
    for term in terms:
        if rows[term].n_unique() < 2:
            raise GateError(f"{term} has no variation")
    try:
        model = _feols(rows, formula)
        names = list(model._coefnames)  # ty: ignore[unresolved-attribute]  # pyfixest private
        v = np.asarray(model._vcov, dtype=float)  # ty: ignore[unresolved-attribute]  # pyfixest private
        n_fit = int(model._N)  # ty: ignore[unresolved-attribute]  # pyfixest private
    except Exception as exc:  # any failure of the fit is a gate stop, not a crash
        raise GateError(f"the fit failed ({type(exc).__name__})") from exc
    if any(t not in names for t in terms):
        raise GateError("a term was dropped by the fit")
    idx = [names.index(t) for t in terms]
    var = float(v[np.ix_(idx, idx)].sum())
    if not (math.isfinite(var) and var > 0):
        raise GateError("the variance is not a positive number")
    return math.sqrt(var), n_fit


def _failed(rows: pl.DataFrame, why: str) -> dict[str, Any]:
    """The block of a failed primary fit: MDE 99, so that k3 kills, and every number finite."""
    return {
        "se": MDE_FAIL / Z,
        "mde": MDE_FAIL,
        "margin": MDE_FAIL / 0.25,
        "n": int(rows.height),
        "n_fit": 0,
        "towns": int(rows["cd_ibge"].n_unique()),
        "error": why,
    }


def power_block(g: pl.DataFrame) -> dict[str, Any]:
    """The primary stand-in fit: SE of x + x_lag, MDE = Z x SE. Writes no coefficient."""
    null_lag = int(g["x_lag"].is_null().sum())
    rows = g.filter(pl.col("x_lag").is_not_null())
    try:
        se, n_fit = fit_se(rows, "ystar ~ x + x_lag | tc + cy", ["x", "x_lag"])
    except GateError as exc:
        return {**_failed(g, str(exc)), "rows_null_lag": null_lag}
    mde = Z * se
    return {
        "se": se,
        "mde": mde,
        "margin": mde / 0.25,
        "n": int(g.height),
        "n_fit": n_fit,
        "towns": int(g["cd_ibge"].n_unique()),
        "rows_null_lag": null_lag,
    }


def _reported_only(rows: pl.DataFrame, formula: str, terms: list[str]) -> dict[str, Any]:
    try:
        se, n_fit = fit_se(rows, formula, terms)
    except GateError as exc:
        return {"se": None, "mde": None, "n": int(rows.height), "error": str(exc)}
    return {"se": se, "mde": Z * se, "n": int(rows.height), "n_fit": n_fit}


def power_same_year(g: pl.DataFrame) -> dict[str, Any]:
    """Reported only: `ystar ~ x | tc + cy`."""
    return _reported_only(g, "ystar ~ x | tc + cy", ["x"])


def power_lead(g: pl.DataFrame) -> dict[str, Any]:
    """Reported only: the lead term's SE on G's rows of 2020-2023 with a lag and a lead."""
    sub = g.filter(pl.col("year") <= 2023)
    null_lead = int((sub["x_lag"].is_null() | sub["x_lead"].is_null()).sum())
    rows = sub.filter(pl.col("x_lag").is_not_null() & pl.col("x_lead").is_not_null())
    out = _reported_only(rows, "ystar ~ x + x_lag + x_lead | tc + cy", ["x_lead"])
    return {**out, "rows_null_lead": null_lead}


def power_alt(g: pl.DataFrame) -> dict[str, Any]:
    """Reported only: the stand-in divided by the population of year t-5."""
    rows = g.filter(pl.col("x_lag").is_not_null() & pl.col("ystar_alt").is_not_null())
    return _reported_only(
        rows.with_columns(pl.col("ystar_alt").alias("ystar")),
        "ystar ~ x + x_lag | tc + cy",
        ["x", "x_lag"],
    )


# --- Benchmark (reported only, pre-period)


def benchmark_block(hist: pl.DataFrame, mean_x: dict[str, float | None]) -> dict[str, Any]:
    """Within-town slope of a class's spending on total spending, 2013-2019, per inhabitant."""
    rows = hist.filter(
        pl.col("reported").fill_null(False)
        & (pl.col("population") > 0)
        & pl.col("total_spending").is_not_null()
    )
    out: dict[str, Any] = {"n": int(rows.height)}
    for cls in CLASSES:
        sub = rows.select(
            "cd_ibge",
            pl.col("year").cast(pl.Utf8),
            (_class_sum(cls) / pl.col("population")).alias("y"),
            (pl.col("total_spending") / pl.col("population")).alias("t"),
        ).filter(pl.col("y").is_not_null())
        out[cls] = None
        if sub.height < 2 or sub["t"].n_unique() < 2:
            continue
        try:
            model = _feols(sub, "y ~ t | cd_ibge + year")
            out[cls] = float(model.coef()["t"])
        except Exception:  # a failed benchmark fit is reported as null: no rule reads it
            out[cls] = None
    weights = [mean_x.get(cls) for cls in CLASSES]
    slopes = [out[cls] for cls in CLASSES]
    usable = all(w is not None for w in weights) and all(b is not None for b in slopes)
    total = sum(w for w in weights if w is not None)
    out["weighted"] = (
        sum(w * b for w, b in zip(weights, slopes, strict=True) if w is not None and b is not None)
        / total
        if usable and total > 0
        else None
    )
    return out


# --- Results


def _all_finite(value: Any) -> bool:
    if isinstance(value, dict):
        return all(_all_finite(v) for v in value.values())
    if value is None:
        return False
    if isinstance(value, (float, np.floating)):
        return bool(np.isfinite(value))
    return True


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


def build_results(plans: pl.DataFrame, recent: pl.DataFrame, hist: pl.DataFrame) -> dict[str, Any]:
    """Everything the gate reports, from frames already restricted to the exploration half."""
    table = treatment(plans, recent)
    f = fit_rows(table)
    coverage = coverage_block(plans, recent, table, f)
    g = stand_in_rows(f, hist)
    power = power_block(g)
    numbers = {
        "power": {k: v for k, v in power.items() if k != "error"},
        "visible_towns": coverage["visible_towns"],
        "reported_share": coverage["reported_share"],
    }
    return _clean(
        {
            "thresholds": THRESHOLDS,
            "coverage": coverage,
            "power": power,
            "power_same_year": power_same_year(g),
            "power_lead": power_lead(g),
            "power_alt": power_alt(g),
            "benchmark": benchmark_block(hist, coverage["mean_x"]),
            "idea": {"se": IDEA_SE, "mde": IDEA_MDE, "benchmark": IDEA_BENCHMARK},
            "estimates": {"finite": _all_finite(numbers)},
        }
    )


def run(store: Store, plans_path: str, panel_path: str) -> tuple[str, dict[str, Any]]:
    """Read the two files through `store`, restrict, and return (summary.md, results)."""
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:
        local_plans = Path(tmp) / "plans.parquet"
        store.download(plans_path, local_plans)
        plans = read_plans(pl.read_parquet(local_plans, columns=PLAN_COLUMNS), half)
        local_plans.unlink()
        local_panel = Path(tmp) / "town_year.parquet"
        store.download(panel_path, local_panel)
        recent = read_panel(local_panel, RECENT_YEARS, RECENT_COLUMNS, half)
        hist = read_panel(local_panel, HIST_YEARS, HIST_COLUMNS, half)
        local_panel.unlink()
    results = build_results(plans, recent, hist)
    return summarize(results), results


# --- Summary


def _fmt(value: float | None, digits: int = 4) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def summarize(results: dict[str, Any]) -> str:
    cov, pw, th = results["coverage"], results["power"], results["thresholds"]
    same, lead, alt = results["power_same_year"], results["power_lead"], results["power_alt"]
    bench = results["benchmark"]
    lines = [
        "Gate of idea 0041 (campaign 0041, s1): national exploration half, Pix plans and the "
        "function spending panel.",
        "",
        "No town spending of 2020-2024 was read: only `reported` and `population` of those years. "
        "The stand-in's SE is a design number and its coefficient is not computed or used. "
        "Nothing here is a finding.",
        "",
        "## Coverage (k1, k2)",
        "",
        f"- Towns of the fit rows with an accepted plan on a visible class "
        f"(coverage.visible_towns) = {cov['visible_towns']} (bar {th['visible_towns_min']}).",
        f"- Share of exploration towns with a reported year in 2020-2024 "
        f"(coverage.reported_share) = {_fmt(cov['reported_share'])} (bar "
        f"{th['reported_share_min']}); {cov['reported_towns']} of {cov['panel_towns']} towns.",
        f"- Reported only: fit rows {cov['rows_f']} of {cov['towns_f']} towns; rows left out for "
        f"a missing population {cov['rows_dropped_population']}; towns by year with reported "
        f"accounts {cov['reported_by_year']}; towns with visible Pix by year "
        f"{cov['visible_towns_by_year']}; plans by status {cov['plans']}; share of rows treated "
        f"{cov['share_treated']}; mean Pix per inhabitant {cov['mean_x']}.",
        "",
        "## Stand-in power (k3)",
        "",
        f"- Primary (x + x_lag): SE {_fmt(pw['se'])}, MDE (power.mde) {_fmt(pw['mde'])} against "
        f"the bar {th['mde_max']}; margin {_fmt(pw['margin'])}; {pw['n']} rows, {pw['n_fit']} "
        f"in the fit, {pw['towns']} towns; {pw['rows_null_lag']} rows left out for a null lag. "
        f"The idea's own numbers: SE {IDEA_SE}, MDE {IDEA_MDE}. A value of {MDE_FAIL:g} means "
        "the fit could not be made" + (f" ({pw['error']})." if "error" in pw else "."),
        f"- Reported only: same year SE {_fmt(same['se'])}, MDE {_fmt(same['mde'])}; lead term "
        f"SE {_fmt(lead['se'])}, MDE {_fmt(lead['mde'])} ({lead['n']} rows, "
        f"{lead['rows_null_lead']} left out for a null lag or lead); population of t-5: SE "
        f"{_fmt(alt['se'])}, MDE {_fmt(alt['mde'])}.",
        "",
        "## Benchmark (reported only, 2013-2019)",
        "",
        f"- Slopes of class spending on total spending: obras {_fmt(bench['obras'])}, eventos "
        f"{_fmt(bench['eventos'])}, maquinas {_fmt(bench['maquinas'])}; weighted "
        f"{_fmt(bench['weighted'])} (the idea's {IDEA_BENCHMARK}); {bench['n']} rows.",
        "",
        f"All gate numbers finite (estimates.finite): {results['estimates']['finite']}.",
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
    summary, results = run(store, plans_path, panel_path)
    write_results(args.out_dir, summary, results)


if __name__ == "__main__":
    main()
