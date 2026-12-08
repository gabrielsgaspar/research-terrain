"""The gate for rebuilding after rain: shock, coverage, future-rain placebo and MDE (idea 0046, s1).

Idea 0046 (`research/ideas/0046-rebuilding-after-rain.md`, "Design", "Power pre-check" and its
kill criteria), campaign `research/campaigns/0044-rebuilding-after-rain/campaign.md`, step s1; its
run is step s2. Decisions 0001, 0007 and 0011: the national exploration half only, every frame
restricted right after it is read. Data contracts: `data/contracts/function_spending_panel.md`
and `data/contracts/rain_exposure.md`.

The script builds the calendar-year rain shock, counts the 2019-2024 design rows and fits the
planned model to a placebo: 2013-2018 spending against the shocks of t+3 and t+2, which cannot
have moved past spending. From 2019-2024 it reads no amount: the function columns only as one
null flag, computed inside the scan. Nothing here is a finding.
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

from terrain.builds.rain_exposure import NORMAL, P99, spi_like
from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.power import mde_from_se
from terrain.storage import GCSStore, Store

REPO = Path(__file__).resolve().parents[1]
MANIFESTS = REPO / "data" / "manifests" / "build"

FUNCTIONS = ["fn_06", "fn_15", "fn_16", "fn_17", "fn_26"]
SMALLEST = 0.0953  # the smallest effect worth knowing (idea 0046)
GATE_LIMIT = 0.0762  # 0.8 x SMALLEST
SIZE_LIMIT = 0.0477
P_LIMIT = 0.05
TEST_YEARS = (2019, 2024)
PLACEBO_YEARS = (2013, 2018)
SHOCK_YEARS = (2012, 2024)
RAIN_YEARS = (1981, 2024)
RAIN_MONTHS = (RAIN_YEARS[1] - RAIN_YEARS[0] + 1) * 12  # 528
REASONS = ["not_declared", "no_population", "function_null", "no_shock"]
SHOCK_RULE = (
    "ext = 1 if some month of the calendar year has precip_mm strictly above the town's p99 of "
    "its 1981-2010 monthly totals (linear percentile); null for a town with a null or missing "
    "month"
)


class GateError(Exception):
    """A fit or a read that cannot be made; the message names the reason, never a value."""


# --- Shock


def shocks(rain: pl.DataFrame, half: frozenset[str]) -> pl.DataFrame:
    """`cd_ibge`, `year`, `ext` (Int8), `spi12_min` for 2012-2024, towns of the half only."""
    frame = restrict(
        rain.select(
            pl.col("cd_ibge").cast(pl.Utf8),
            pl.col("year").cast(pl.Int64),
            pl.col("month").cast(pl.Int64),
            pl.col("precip_mm").cast(pl.Float64).fill_nan(None),
        ),
        half,
    ).filter(
        pl.col("year").is_between(*RAIN_YEARS) & pl.col("month").is_between(1, 12),
    )
    if frame.select(pl.struct("cd_ibge", "year", "month").is_duplicated().any()).item():
        raise GateError("a town and month repeat in the rain file")
    stats = frame.group_by("cd_ibge").agg(
        pl.len().alias("n"), pl.col("precip_mm").null_count().alias("nulls")
    )
    complete = stats.filter((pl.col("n") == RAIN_MONTHS) & (pl.col("nulls") == 0))["cd_ibge"]
    years = list(range(SHOCK_YEARS[0], SHOCK_YEARS[1] + 1))
    parts: list[pl.DataFrame] = []

    ordered = frame.filter(pl.col("cd_ibge").is_in(complete.implode())).sort(
        "cd_ibge", "year", "month"
    )
    if ordered.height:
        towns = ordered["cd_ibge"].gather_every(RAIN_MONTHS)
        arr = ordered["precip_mm"].to_numpy().reshape(-1, RAIN_MONTHS)
        normal = (np.arange(RAIN_MONTHS) // 12 + RAIN_YEARS[0] >= NORMAL[0]) & (
            np.arange(RAIN_MONTHS) // 12 + RAIN_YEARS[0] <= NORMAL[1]
        )
        p99 = np.percentile(arr[:, normal], P99, axis=1, method="linear")
        spi = spi_like(arr, RAIN_YEARS[0])
        for y in years:
            lo = (y - RAIN_YEARS[0]) * 12
            cols = slice(lo, lo + 12)
            ext = (arr[:, cols] > p99[:, None]).any(axis=1).astype(np.int8)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                low = np.nanmin(spi[:, cols], axis=1)
            parts.append(
                pl.DataFrame(
                    {
                        "cd_ibge": towns,
                        "year": pl.Series([y] * towns.len(), dtype=pl.Int64),
                        "ext": pl.Series(ext, dtype=pl.Int8),
                        "spi12_min": pl.Series(low, dtype=pl.Float64).fill_nan(None),
                    }
                )
            )
    missing = stats.filter(~pl.col("cd_ibge").is_in(complete.implode()))["cd_ibge"]
    # A town with no row left in 2012-2024 (all outside the file's range) counts as missing too.
    all_towns = restrict(rain.select(pl.col("cd_ibge").cast(pl.Utf8)), half)["cd_ibge"].unique()
    seen = set(complete.to_list()) | set(missing.to_list())
    extra = pl.Series("cd_ibge", [t for t in all_towns if t not in seen], dtype=pl.Utf8)
    missing = pl.concat([missing, extra])
    for y in years:
        parts.append(
            pl.DataFrame(
                {
                    "cd_ibge": missing,
                    "year": pl.Series([y] * missing.len(), dtype=pl.Int64),
                    "ext": pl.Series([None] * missing.len(), dtype=pl.Int8),
                    "spi12_min": pl.Series([None] * missing.len(), dtype=pl.Float64),
                }
            )
        )
    return pl.concat(parts).sort("cd_ibge", "year")


def shock_block(shock: pl.DataFrame) -> dict[str, Any]:
    by_year = {
        str(int(y)): (float(s) if s is not None else None)
        for y, s in shock.group_by("year").agg(pl.col("ext").mean()).sort("year").iter_rows()
    }
    never = shock.group_by("cd_ibge").agg(pl.col("ext").is_not_null().any().alias("any"))
    return {
        "rule": SHOCK_RULE,
        "towns": int(shock["cd_ibge"].n_unique()),
        "towns_no_shock": int((~never["any"]).sum()),
        "share_by_year": by_year,
    }


def add_terms(frame: pl.DataFrame, shock: pl.DataFrame, terms: dict[str, int]) -> pl.DataFrame:
    """Join `ext` of year t + offset as the column `name`, for each `name: offset`."""
    for name, offset in terms.items():
        part = shock.select(
            "cd_ibge",
            (pl.col("year") - offset).cast(pl.Int64).alias("year"),
            pl.col("ext").alias(name),
        )
        frame = frame.join(part, on=["cd_ibge", "year"], how="left")
    return frame


# --- Reading


def _check_unique(frame: pl.DataFrame) -> None:
    if frame.select(pl.struct("cd_ibge", "year").is_duplicated().any()).item():
        raise GateError("a town and year repeat in the panel")


def read_test_rows(path: Path, half: frozenset[str]) -> pl.DataFrame:
    """Rows of 2019-2024: keys, `reported`, `population` and `fn_missing`. No amount is loaded."""
    frame = (
        pl.scan_parquet(path)
        .filter(pl.col("year").is_between(*TEST_YEARS))
        .select(
            pl.col("cd_ibge").cast(pl.Utf8),
            "uf",
            pl.col("year").cast(pl.Int64),
            "reported",
            "population",
            pl.any_horizontal(pl.col(FUNCTIONS).is_null()).alias("fn_missing"),
        )
        .collect()
    )
    frame = restrict(frame, half)
    if "total_spending" in frame.columns or any(c in frame.columns for c in FUNCTIONS):
        raise GateError("an amount column was loaded for 2019-2024")
    _check_unique(frame)
    return frame


def read_placebo_rows(path: Path, half: frozenset[str]) -> pl.DataFrame:
    """Rows of 2013-2018 with the five function columns and `fn_missing`."""
    frame = (
        pl.scan_parquet(path)
        .filter(pl.col("year").is_between(*PLACEBO_YEARS))
        .select(
            pl.col("cd_ibge").cast(pl.Utf8),
            "uf",
            pl.col("year").cast(pl.Int64),
            "reported",
            "population",
            *FUNCTIONS,
            pl.any_horizontal(pl.col(FUNCTIONS).is_null()).alias("fn_missing"),
        )
        .collect()
    )
    frame = restrict(frame, half)
    _check_unique(frame)
    return frame


# --- Row rule and counts


def flag_rows(frame: pl.DataFrame, terms: list[str]) -> pl.DataFrame:
    """Add `declared`, `reason` (first reason a row is left out, else null) and `fit`."""
    declared = pl.col("reported").fill_null(False)
    has_pop = (pl.col("population") > 0).fill_null(False)
    fn_ok = ~pl.col("fn_missing").fill_null(True)
    known = pl.all_horizontal([pl.col(t).is_not_null() for t in terms])
    reason = (
        pl.when(~declared)
        .then(pl.lit("not_declared"))
        .when(~has_pop)
        .then(pl.lit("no_population"))
        .when(~fn_ok)
        .then(pl.lit("function_null"))
        .when(~known)
        .then(pl.lit("no_shock"))
        .otherwise(None)
    )
    return frame.with_columns(
        declared.alias("declared"), reason.alias("reason"), known.alias("known")
    ).with_columns(pl.col("reason").is_null().alias("fit"))


def left_out(frame: pl.DataFrame) -> dict[str, int]:
    counts = {str(r): int(n) for r, n in frame.group_by("reason").len().iter_rows() if r}
    return {r: counts.get(r, 0) for r in REASONS}


def coverage_block(test: pl.DataFrame) -> dict[str, Any]:
    """Counts of the 2019-2024 rows (`test` has `ext_t`, `ext_lag` and the flags). No amount."""
    counted = test.filter(pl.col("declared") & pl.col("known"))
    shocked = counted.filter(pl.col("ext_t") == 1)
    fit = test.filter(pl.col("fit"))
    cells = fit.group_by("uf", "year").agg(
        pl.len().alias("n"), pl.col("ext_t").n_unique().alias("k")
    )
    flat = cells.filter(pl.col("k") < 2)
    by_year: dict[str, dict[str, int]] = {}
    for y in range(TEST_YEARS[0], TEST_YEARS[1] + 1):
        in_year = counted.filter(pl.col("year") == y)
        by_year[str(y)] = {
            "rows": int(in_year.height),
            "shocked": int(in_year.filter(pl.col("ext_t") == 1).height),
        }
    return {
        "rows": int(counted.height),
        "shocked_rows": int(shocked.height),
        "fit_rows": int(fit.height),
        "towns": int(counted["cd_ibge"].n_unique()),
        "left_out": left_out(test),
        "by_year": by_year,
        "ext_lag_rows": int(counted.filter(pl.col("ext_lag") == 1).height),
        "cells": int(cells.height),
        "cells_no_variation": int(flat.height),
        "rows_in_those_cells": int(flat["n"].sum()) if flat.height else 0,
    }


def reporting_block(test: pl.DataFrame) -> dict[str, Any]:
    """Share of rows declared, by whether the town had a shock in the year (reported only)."""
    known = test.filter(pl.col("ext_t").is_not_null())
    out: dict[str, Any] = {}
    for name, value in (("shocked", 1), ("not_shocked", 0)):
        part = known.filter(pl.col("ext_t") == value)
        share = part["declared"].cast(pl.Float64).mean() if part.height else None
        out[name] = {
            "rows": int(part.height),
            "declared_share": float(share) if share is not None else None,  # ty: ignore[invalid-argument-type]  # polars
        }
    return out


def placebo_outcome(rows: pl.DataFrame) -> pl.DataFrame:
    """Add `fsum`, `negative` and `y` = ln(1 + max(0, sum of the five functions) / population)."""
    fsum = pl.sum_horizontal([pl.col(f).cast(pl.Float64) for f in FUNCTIONS])
    return rows.with_columns(fsum.alias("fsum")).with_columns(
        (pl.col("fsum") < 0).alias("negative"),
        (pl.col("fsum").clip(lower_bound=0.0) / pl.col("population")).log1p().alias("y"),
    )


# --- Fits


def _feols(rows: pl.DataFrame, cluster: str) -> Any:
    import pyfixest as pf

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return pf.feols("y ~ lead3 + lead2 | cd_ibge + uf_year", data=rows, vcov={"CRV1": cluster})


def _fit_one(rows: pl.DataFrame, cluster: str) -> dict[str, float]:
    """Coefficients of `lead3` and `lead2` with `cluster` standard errors.

    Raises `GateError` if there is no row, a term has no variation, the fit fails or a term is
    dropped. A zero or non-finite standard error gives NaN (and a NaN p-value).
    """
    if rows.height == 0:
        raise GateError("no rows")
    for term in ("lead3", "lead2"):
        if rows[term].n_unique() < 2:
            raise GateError(f"{term} has no variation")
    try:
        model = _feols(rows, cluster)
        names = list(model._coefnames)  # ty: ignore[unresolved-attribute]  # pyfixest private
        coef, se, pval = model.coef(), model.se(), model.pvalue()
    except Exception as exc:  # any failure of the fit is a gate stop, not a crash
        raise GateError(f"the fit failed ({type(exc).__name__})") from exc
    if "lead3" not in names or "lead2" not in names:
        raise GateError("a term was dropped by the fit")

    def clean(name: str) -> tuple[float, float, float]:
        s = float(se[name])
        if not (math.isfinite(s) and s > 0):
            return float(coef[name]), math.nan, math.nan
        return float(coef[name]), s, float(pval[name])

    b3, se3, p3 = clean("lead3")
    b2, se2, _ = clean("lead2")
    return {"b": b3, "se": se3, "p": p3, "b2": b2, "se2": se2}


def validity_rule(b: float, p_town: float) -> int:
    """1 if the placebo is significant and not small: p_town < 0.05 and |b| >= 0.0477."""
    return int(p_town < P_LIMIT and abs(b) >= SIZE_LIMIT)


def placebo_block(rows: pl.DataFrame, flagged: pl.DataFrame) -> dict[str, Any]:
    """The future-rain placebo on the fit rows `rows` (with `y`); `flagged` counts the left out."""
    town = _fit_one(rows, "cd_ibge")
    state = _fit_one(rows, "uf")
    return {
        "b": town["b"],
        "se_town": town["se"],
        "p_town": town["p"],
        "se_state": state["se"],
        "p_state": state["p"],
        "b_lead2": town["b2"],
        "se_lead2_town": town["se2"],
        "n_rows": int(rows.height),
        "n_towns": int(rows["cd_ibge"].n_unique()),
        "shocked_rows": int(rows.filter(pl.col("lead3") == 1).height),
        "negative_sums": int(rows["negative"].sum()),
        "left_out": left_out(flagged),
        "validity_fail": validity_rule(town["b"], town["p"]),
    }


def power_block(placebo: dict[str, Any]) -> dict[str, Any]:
    """MDE of the larger of the two placebo standard errors (decision 0007)."""
    se_town, se_state = placebo["se_town"], placebo["se_state"]
    ok = math.isfinite(se_town) and math.isfinite(se_state)
    se = max(se_town, se_state) if ok else math.nan
    mde = mde_from_se(se) if ok and se > 0 else math.nan
    return {
        "se_town": se_town,
        "se_state": se_state,
        "se": se,
        "mde": mde,
        "limit": GATE_LIMIT,
        "smallest_effect": SMALLEST,
        "margin": mde / SMALLEST,
        "powered": int(math.isfinite(mde) and mde <= GATE_LIMIT),
    }


# --- Results


def _finite(*values: Any) -> bool:
    return all(isinstance(v, (int, float)) and math.isfinite(v) for v in values)


def _clean(value: Any) -> Any:
    """JSON-safe: NaN and infinity become null."""
    if isinstance(value, dict):
        return {str(k): _clean(v) for k, v in value.items()}
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (float, np.floating)):
        return float(value) if math.isfinite(value) else None
    if isinstance(value, np.integer):
        return int(value)
    return value


def build_results(
    shock: pl.DataFrame, test: pl.DataFrame, placebo_rows: pl.DataFrame
) -> dict[str, Any]:
    """Everything the gate reports, from frames already restricted to the exploration half."""
    test = flag_rows(add_terms(test, shock, {"ext_t": 0, "ext_lag": -1}), ["ext_t", "ext_lag"])
    coverage = coverage_block(test)
    reporting = reporting_block(test)

    flagged = flag_rows(
        add_terms(placebo_rows, shock, {"lead3": 3, "lead2": 2}), ["lead3", "lead2"]
    )
    fit = placebo_outcome(flagged.filter(pl.col("fit"))).with_columns(
        pl.col("lead3").cast(pl.Float64),
        pl.col("lead2").cast(pl.Float64),
        (pl.col("uf") + "_" + pl.col("year").cast(pl.Utf8)).alias("uf_year"),
    )
    placebo = placebo_block(fit, flagged)
    power = power_block(placebo)
    finite = _finite(
        *(placebo[k] for k in ("b", "se_town", "p_town", "se_state", "p_state", "b_lead2"))
    ) and _finite(
        placebo["se_lead2_town"],
        *(power[k] for k in ("se_town", "se_state", "se", "mde", "margin")),
        coverage["rows"],
        coverage["shocked_rows"],
    )
    return _clean(
        {
            "years": {"test": list(TEST_YEARS), "placebo": list(PLACEBO_YEARS)},
            "shock": shock_block(shock),
            "coverage": coverage,
            "reporting": reporting,
            "placebo": placebo,
            "power": power,
            "estimates": {"finite": finite},
        }
    )


def run(store: Store, rain_path: str, panel_path: str) -> tuple[str, dict[str, Any]]:
    """Read the two files through `store`, restrict, and return (summary.md, results)."""
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:
        local_rain = Path(tmp) / "rain_monthly.parquet"
        store.download(rain_path, local_rain)
        shock = shocks(pl.read_parquet(local_rain), half)
        local_rain.unlink()
        local_panel = Path(tmp) / "town_year.parquet"
        store.download(panel_path, local_panel)
        test = read_test_rows(local_panel, half)
        placebo_rows = read_placebo_rows(local_panel, half)
        local_panel.unlink()
    results = build_results(shock, test, placebo_rows)
    return summary_md(results, os.environ.get("GITHUB_RUN_ID", "local")), results


# --- Summary


def _fmt(value: float | None, digits: int = 4) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def summary_md(results: dict[str, Any], run_id: str) -> str:
    cov, rep, pl_, pw = (results[k] for k in ("coverage", "reporting", "placebo", "power"))
    shares = ", ".join(f"{y}: {_fmt(s, 3)}" for y, s in results["shock"]["share_by_year"].items())
    lo = cov["left_out"]
    lines = [
        f"# 0046_rebuild_gate, run {run_id}",
        "",
        "Gate of idea 0046 (campaign 0044, s1): national exploration half.",
        "",
        "The gate reads no 2019-2024 amount: the function columns only as null flags. The placebo "
        "uses future rain, which cannot have moved past spending. Nothing on the exploration "
        "half is a finding.",
        "",
        "## Shock",
        "",
        f"- Share of towns with a shock by year: {shares}.",
        f"- {results['shock']['towns']} towns; {results['shock']['towns_no_shock']} without a "
        "shock series.",
        "",
        "## Coverage, 2019-2024",
        "",
        f"- Declared rows with both shock terms (coverage.rows) = {cov['rows']}; shocked "
        f"(coverage.shocked_rows) = {cov['shocked_rows']}; fit rows {cov['fit_rows']}; "
        f"{cov['towns']} towns.",
        f"- Rows left out: not declared {lo['not_declared']}, no population "
        f"{lo['no_population']}, a function null {lo['function_null']}, no shock "
        f"{lo['no_shock']}.",
        f"- State-year cells {cov['cells']}; {cov['cells_no_variation']} without variation "
        f"({cov['rows_in_those_cells']} rows).",
        "",
        "## Reporting",
        "",
        "| Town-year | Rows | Declared share |",
        "|---|---|---|",
        f"| Shocked | {rep['shocked']['rows']} | {_fmt(rep['shocked']['declared_share'])} |",
        f"| Not shocked | {rep['not_shocked']['rows']} | "
        f"{_fmt(rep['not_shocked']['declared_share'])} |",
        "",
        "## Placebo, 2013-2018 (future rain)",
        "",
        f"- b (lead3) = {_fmt(pl_['b'])}; SE town {_fmt(pl_['se_town'])}, p {_fmt(pl_['p_town'])}; "
        f"SE state {_fmt(pl_['se_state'])}, p {_fmt(pl_['p_state'])}; {pl_['n_rows']} rows, "
        f"{pl_['n_towns']} towns; negative sums set to 0: {pl_['negative_sums']}.",
        f"- Validity verdict (placebo.validity_fail) = {pl_['validity_fail']} (1 if p_town < "
        f"{P_LIMIT} and |b| >= {SIZE_LIMIT}).",
        "",
        "## Power",
        "",
        f"- SE town {_fmt(pw['se_town'])}, SE state {_fmt(pw['se_state'])}; MDE (power.mde) "
        f"{_fmt(pw['mde'])} against {GATE_LIMIT} and {SMALLEST}; powered = {pw['powered']}.",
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
    rain_path = _paths("rain_exposure", r"(^|/)rain_monthly\.parquet$")
    panel_path = _paths("function_spending_panel", r"(^|/)town_year\.parquet$")
    summary, results = run(store, rain_path, panel_path)
    write_results(args.out_dir, summary, results)


if __name__ == "__main__":
    main()
