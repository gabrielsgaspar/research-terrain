"""The weather-and-the-mayor's-party gate: coverage, placebo validity and power (idea 0045, s1).

Idea 0045 (`research/ideas/0045-weather-and-the-mayors-party.md`, "Design", "Power pre-check" and
its kill criteria k1-k3 and k6), campaign `research/campaigns/0043-weather-mayors/campaign.md`,
step s1; its run is step s2. Decisions 0001, 0007 and 0011: the national exploration half only,
every frame restricted right after it is read. Data contracts: `data/contracts/rain_exposure.md`
and `data/contracts/mayor_incumbency_panel.md`.

For each town it computes the rain and drought shocks of the 12 months before the elections
2008-2024 with the rules of `terrain.builds.rain_exposure` (imported, not rewritten; only the
drought cut-off is local), builds the main run's rows F (the winner of each cohort's election),
counts them (k1, k2), and fits the planned model to the placebo `party_held_mayor_lag`, which was
decided at the cohort's own election before the shock, for its minimum detectable effect (k3) and
its validity (k4). `party_wins_next` is read only for whether it is null. Nothing here is a
finding.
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
# `finalist_*`, `amend_after_*` or any other column.
RAIN_COLUMNS = ["cd_ibge", "year", "month", "precip_mm"]
PANEL_COLUMNS = ["election", "cd_ibge", "uf", "win", "party_held_mayor_lag", "party_wins_next"]
COHORTS = (2004, 2008, 2012, 2016, 2020)
Z = z_multiplier()  # 2.8016 (decision 0007)
ELECTIONS = (2008, 2012, 2016, 2020, 2024)  # e; cohorts c = e - 4
DROUGHT_Z = -2.0  # local: the build's own cut-off (-1.5) is not used
THRESHOLDS = {
    "rows_min": 12000,
    "shock_rows_min": 2500,
    "mde_max": 0.04,
    "validity_p": 0.05,
    "validity_abs": 0.025,
    "smallest_effect": 0.05,
}
FORMULA = "plac ~ anyshock | cd_ibge + uf_e"
SHOCK_COLUMNS = ["n_ext", "spi_min", "ext", "dr", "anyshock"]


# --- Rain and shocks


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
    """Restrict to the exploration half, then keep only whether `party_wins_next` is null."""
    frame = restrict(frame, half, "cd_ibge")
    return frame.with_columns(
        pl.col("cd_ibge").cast(pl.Utf8), pl.col("party_wins_next").is_not_null().alias("next_known")
    ).drop("party_wins_next")


def winner_rows(panels: list[pl.DataFrame]) -> pl.DataFrame:
    """The rows with `win` true of each panel, with `e` = `election` + 4.

    A `cd_ibge` with two such rows in one panel raises `ValueError` naming the count.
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
                pl.col("next_known").cast(pl.Boolean),
            )
        )
    if not parts:
        raise ValueError("no panels")
    return pl.concat(parts)


def build_f(winners: pl.DataFrame, shocks: pl.DataFrame) -> tuple[pl.DataFrame, dict[str, int]]:
    """Rows F: shock not null, `next_known` true and `party_held_mayor_lag` not null.

    Adds `uf_e` and `plac`. The counters are each counted on the winner rows.
    """
    joined = winners.join(shocks, on=["cd_ibge", "e"], how="left")
    keep = (
        pl.col("anyshock").is_not_null()
        & pl.col("next_known")
        & pl.col("party_held_mayor_lag").is_not_null()
    )
    counters = {
        "rows_no_shock": int(joined["anyshock"].is_null().sum()),
        "rows_next_null": int((~joined["next_known"]).sum()),
        "rows_placebo_null": int(joined["party_held_mayor_lag"].is_null().sum()),
    }
    f = joined.filter(keep).with_columns(
        pl.concat_str([pl.col("uf"), pl.col("e").cast(pl.Utf8)], separator="_").alias("uf_e"),
        pl.col("party_held_mayor_lag").cast(pl.Float64).alias("plac"),
    )
    return f, counters


# --- Coverage


def coverage(
    winners: pl.DataFrame, f: pl.DataFrame, counters: dict[str, int], towns_no_rain: int
) -> dict[str, Any]:
    """Every `coverage.*` field."""
    shock = pl.col("anyshock") == 1
    by_election: dict[str, dict[str, int]] = {}
    for e in ELECTIONS:
        sub = f.filter(pl.col("e") == e)
        by_election[str(e)] = {
            "rows": sub.height,
            "shock_rows": sub.filter(shock).height,
            "ext_rows": sub.filter(pl.col("ext")).height,
            "dr_rows": sub.filter(pl.col("dr")).height,
        }
    cells = f.group_by("uf_e").agg(
        pl.len().alias("n"),
        pl.col("anyshock").min().alias("lo"),
        pl.col("anyshock").max().alias("hi"),
    )
    n_ext = f["n_ext"].clip(0, 3)
    per_town = f.group_by("cd_ibge").len()
    return {
        "rows": f.height,
        "shock_rows": f.filter(shock).height,
        "towns": int(f["cd_ibge"].n_unique()),
        "winner_rows": winners.height,
        **counters,
        "towns_no_rain": towns_no_rain,
        "ext_rows": f.filter(pl.col("ext")).height,
        "dr_rows": f.filter(pl.col("dr")).height,
        "by_election": by_election,
        "cells": cells.height,
        "cells_no_variation": cells.filter(pl.col("lo") == pl.col("hi")).height,
        "min_cell_rows": int(cells["n"].min()) if cells.height else None,
        "single_row_towns": per_town.filter(pl.col("len") == 1).height,
        "n_ext_counts": {str(k): int((n_ext == k).sum()) for k in range(4)},
    }


# --- Placebo fit, power and validity


def _num(value: Any) -> float | None:
    """A finite float, or None."""
    try:
        x = float(value)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _fit(f: pl.DataFrame, cluster: str) -> dict[str, Any]:
    """`feols(FORMULA)` with `CRV1` clusters on `cluster`: b, se, p and the rows the fit used."""
    import pyfixest as pf

    data = f.select("plac", "anyshock", "cd_ibge", "uf", "uf_e").with_columns(
        pl.col("anyshock").cast(pl.Float64)
    )
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model = pf.feols(FORMULA, data=data, vcov={"CRV1": cluster})
    coef = model.coef()
    if "anyshock" not in coef.index:
        raise ValueError("anyshock was dropped")
    return {
        "b": _num(coef["anyshock"]),
        "se": _num(model.se()["anyshock"]),
        "p": _num(model.pvalue()["anyshock"]),
        "n": int(model._N),
    }


def placebo_blocks(f: pl.DataFrame) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """The `placebo`, `power` and `validity` blocks from the two placebo fits on F."""
    placebo: dict[str, Any] = {
        "b": None,
        "se_town": None,
        "p": None,
        "n_fit": None,
        "base": None,
        "se_state": None,
        "error": None,
    }
    power: dict[str, Any] = {"mde": None, "se": None, "margin": None, "mde_state": None}
    validity: dict[str, Any] = {"fail": None}
    if f.height == 0:
        placebo["error"] = "F is empty"
        return placebo, power, validity
    placebo["base"] = _num(f["plac"].mean())
    if f["anyshock"].n_unique() < 2:
        placebo["error"] = "anyshock does not vary on F"
        return placebo, power, validity
    try:
        town = _fit(f, "cd_ibge")
        placebo.update({"b": town["b"], "se_town": town["se"], "p": town["p"], "n_fit": town["n"]})
    except Exception as exc:  # a failed fit writes nulls; the type only, never a value
        placebo["error"] = type(exc).__name__
        return placebo, power, validity
    try:
        placebo["se_state"] = _fit(f, "uf")["se"]
    except Exception:  # reported only: the town fit stands
        placebo["se_state"] = None
    se = placebo["se_town"]
    power["se"] = se
    power["mde"] = Z * se if se is not None else None
    power["margin"] = (
        power["mde"] / THRESHOLDS["smallest_effect"] if power["mde"] is not None else None
    )
    power["mde_state"] = Z * placebo["se_state"] if placebo["se_state"] is not None else None
    b, p = placebo["b"], placebo["p"]
    if b is not None and p is not None:
        failed = p < THRESHOLDS["validity_p"] and abs(b) >= THRESHOLDS["validity_abs"]
        validity["fail"] = int(failed)
    return placebo, power, validity


# --- Results


def _is_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float, np.integer, np.floating))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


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


def build_results(rain: pl.DataFrame, panels: list[pl.DataFrame]) -> dict[str, Any]:
    """Everything the gate reports. `rain` and `panels` are restricted and prepared already."""
    shocks, towns_no_rain = town_shocks(rain)
    winners = winner_rows(panels)
    f, counters = build_f(winners, shocks)
    cov = coverage(winners, f, counters, towns_no_rain)
    placebo, power, validity = placebo_blocks(f)
    finite = all(
        _is_number(x)
        for x in (
            cov["rows"],
            cov["shock_rows"],
            placebo["b"],
            placebo["se_town"],
            placebo["p"],
            power["mde"],
            validity["fail"],
        )
    )
    return _clean(
        {
            "thresholds": THRESHOLDS,
            "coverage": cov,
            "placebo": placebo,
            "power": power,
            "validity": validity,
            "estimates": {"finite": finite},
        }
    )


def run(store: Store, paths: dict[str, str]) -> tuple[str, dict[str, Any]]:
    """Read the files through `store`, restrict, and return (summary.md, results).

    `paths` has `rain` and `panel_<c>` for each cohort c.
    """
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:
        local = Path(tmp) / "rain.parquet"
        store.download(paths["rain"], local)
        rain = restrict(pl.read_parquet(local, columns=RAIN_COLUMNS), half, "cd_ibge")
        local.unlink()
        panels = []
        for c in COHORTS:
            local = Path(tmp) / f"panel_{c}.parquet"
            store.download(paths[f"panel_{c}"], local)
            panels.append(prepare_panel(pl.read_parquet(local, columns=PANEL_COLUMNS), half))
            local.unlink()
    results = build_results(rain, panels)
    return summarize(results), results


# --- Summary


def _fmt(value: float | None, digits: int = 4) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def summarize(results: dict[str, Any]) -> str:
    cov, pl_, pw = results["coverage"], results["placebo"], results["power"]
    val, th = results["validity"], results["thresholds"]
    lines = [
        "Gate of idea 0045 (campaign 0043, s1): national exploration half, `rain_exposure` and "
        "`mayor_incumbency_panel`. The shocks are the 12 months from October of e - 1 to "
        f"September of e, for e in {', '.join(str(e) for e in ELECTIONS)}; drought is the "
        f"12-month anomaly at or below {DROUGHT_Z}.",
        "",
        "## Coverage (k1, k2)",
        "",
        f"- rows F (coverage.rows): {cov['rows']} (bar {th['rows_min']}); with a shock "
        f"(coverage.shock_rows): {cov['shock_rows']} (bar {th['shock_rows_min']})",
        f"- winner rows before the filters: {cov['winner_rows']}; left out (each counted on the "
        f"winner rows): no shock {cov['rows_no_shock']}, `party_wins_next` null "
        f"{cov['rows_next_null']}, placebo null {cov['rows_placebo_null']}",
        f"- towns in F: {cov['towns']}; towns without rain data: {cov['towns_no_rain']}; "
        f"towns with one row: {cov['single_row_towns']}",
        f"- rows with an extreme month: {cov['ext_rows']}; with drought: {cov['dr_rows']}",
        f"- rows by `n_ext` (capped at 3): {cov['n_ext_counts']}",
        f"- by election: {cov['by_election']}",
        f"- state x election cells: {cov['cells']}, without variation in the shock: "
        f"{cov['cells_no_variation']}, fewest rows in a cell: {cov['min_cell_rows']}",
        "",
        "## Placebo fit (k3, k4)",
        "",
        f"`{FORMULA}`, clustered by town. The placebo `party_held_mayor_lag` was decided at the "
        "cohort's own election, before the shock.",
        "",
        f"- b {_fmt(pl_['b'])}, SE (town) {_fmt(pl_['se_town'])}, p {_fmt(pl_['p'])}, "
        f"{pl_['n_fit']} rows fitted, mean of the placebo {_fmt(pl_['base'])}; "
        f"SE (state, reported only) {_fmt(pl_['se_state'])}",
        f"- error: {pl_['error']}",
        f"- MDE (k3) = {Z:.4f} x SE (town) = {_fmt(pw['mde'])} (bar {th['mde_max']}); "
        f"margin over the smallest effect worth knowing ({th['smallest_effect']}): "
        f"{_fmt(pw['margin'])}; MDE with the state SE (reported only): {_fmt(pw['mde_state'])}",
        f"- validity.fail (k4): {val['fail']} (1 if p < {th['validity_p']} and |b| >= "
        f"{th['validity_abs']})",
        "",
        f"All gate numbers finite (estimates.finite): {results['estimates']['finite']}.",
        "",
        "## Caveats",
        "",
        "- `party_wins_next` was read only for whether it is null; no value of it enters a number.",
        "- The thresholds are written for the record; the campaign's kill rules read the results.",
        "- Nothing here is a finding.",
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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    paths = {"rain": _paths("rain_exposure", r"(^|/)rain_monthly\.parquet$")}
    for c in COHORTS:
        paths[f"panel_{c}"] = _paths("mayor_incumbency_panel", rf"(^|/)panel_{c}\.parquet$")
    summary, results = run(store, paths)
    write_results(args.out_dir, summary, results)


if __name__ == "__main__":
    main()
