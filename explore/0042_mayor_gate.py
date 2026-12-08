"""The mayor-eligibility gate: coverage and power on the real rows (idea 0042, s1).

Idea 0042 (`research/ideas/0042-money-for-mayors-who-can-run.md`, "Design", "Power (R-POWER)" and
its kill criteria k1 and k2), campaign `research/campaigns/0040-mayors-who-can-run/campaign.md`,
step s1; its run is step s2. Decisions 0001, 0007 and 0011: the national exploration half only,
every frame restricted right after it is read. Data contracts: `data/contracts/deputy_base_panel.md`
and `data/contracts/mayor_incumbency_panel.md`.

The script joins the linked pair-years of 2017-2024 to the winner of each town's mayor term, counts
the treated pair-years and towns (k1, k2), recomputes the power check with the margin on the real
fitted rows (k3) and checks finiteness (k4). `paid_now_any` is read only for its mean and its
residual spread over all fit rows. No payment is compared by eligibility or by year. `COLUMNS`
holds every column taken from each file. Nothing here is a finding.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.power import z_multiplier
from terrain.storage import GCSStore, Store

REPO = Path(__file__).resolve().parents[1]
MANIFESTS = REPO / "data" / "manifests" / "build"

# The only columns read from each file: no `mention`, `mentions`, `speeches_deputy`, `paid_now`,
# `paid_next`, `paid_next_any`, `pix_next`, `amend_after_*`, `margin` or `*_next` column.
PAIR_COLUMNS = ["t0", "deputy_id", "cd_ibge", "year", "author_linked", "paid_now_any"]
MAYOR_COLUMNS = ["cd_ibge", "election", "win", "finalist_eligible"]
MAYOR_TERMS = (2016, 2020)
Z = z_multiplier()  # 2.8016 (decision 0007)
INFLATION = 1.75  # campaign 0038's realised-to-projected SE factor
# The idea's own numbers: for comparison only, never in a rule.
IDEA_BASE = 0.1966
IDEA_SD = 0.2063
IDEA_V = 0.0224
IDEA_MDE_INFLATED = 0.0258
THRESHOLDS = {
    "d_pair_years_min": 5000,
    "d_towns_min": 800,
    "mde_share_max": 0.20,
    "inflation": INFLATION,
}
FIRST_YEAR, LAST_YEAR = 2017, 2024
EYEARS = (2020, 2024)  # municipal election years
PYEARS = (2017, 2021)  # first year of a mayor's term
SENTINEL = 99.0  # mde_share when the design cannot be powered
V_MIN = 1e-12
TOL = 1e-10
MAX_ROUNDS = 10_000
PM = ["t0", "deputy_id", "cd_ibge", "mterm"]
DYEAR = ["deputy_id", "year"]


# --- Fixed effects


def group_codes(df: pl.DataFrame, columns: list[str]) -> np.ndarray:
    """Integer id of each row's group on `columns`."""
    key = pl.concat_str([pl.col(c).cast(pl.Utf8) for c in columns], separator="|")
    return df.select(key.rank("dense").alias("g"))["g"].to_numpy().astype(np.int64) - 1


def demean(cols: np.ndarray, groups: list[np.ndarray]) -> np.ndarray:
    """Remove the means of each grouping in turn (alternating projections); no row is dropped.

    `cols` is n x k. Stops when no value moves by more than TOL, or after MAX_ROUNDS.
    """
    out = np.array(cols, dtype=np.float64, copy=True)
    if out.shape[0] == 0:
        return out
    sizes = [np.bincount(g) for g in groups]
    for _ in range(MAX_ROUNDS):
        moved = 0.0
        for g, size in zip(groups, sizes, strict=True):
            for j in range(out.shape[1]):
                means = np.bincount(g, weights=out[:, j]) / size
                out[:, j] -= means[g]
                moved = max(moved, float(np.max(np.abs(means))))
        if moved <= TOL:
            break
    return out


def r2_fe(x: np.ndarray, groups: list[np.ndarray]) -> float:
    """1 - var(x after removing the group means) / var(x); 1 when x does not vary."""
    x = np.asarray(x, dtype=np.float64)
    total = float(np.var(x)) if x.size else 0.0
    if total == 0.0:
        return 1.0
    rest = demean(x.reshape(-1, 1), groups)[:, 0]
    return 1.0 - float(np.var(rest)) / total


# --- Rows


def winners(df: pl.DataFrame, mterm: int) -> pl.DataFrame:
    """One row per town: `cd_ibge`, `mterm`, `elig`. Raises if a town has two winner rows."""
    won = df.filter(pl.col("win").fill_null(False)).select(
        pl.col("cd_ibge").cast(pl.Utf8), pl.col("finalist_eligible").alias("elig")
    )
    counts = won.group_by("cd_ibge").len()
    many = counts.filter(pl.col("len") > 1)
    if many.height:
        raise ValueError(
            f"election {mterm}: {many.height} towns have more than one winner row "
            f"(most: {many['len'].max()})"
        )
    return won.with_columns(pl.lit(mterm).alias("mterm"))


def fit_rows(
    pair_years: pl.DataFrame, win_frames: dict[int, pl.DataFrame]
) -> tuple[pl.DataFrame, dict[str, int]]:
    """The fit rows F with `elig`, `D`, `P`, and the counters of rows left out."""
    all_winners = pl.concat([winners(df, term) for term, df in win_frames.items()])
    linked = pair_years.filter(
        pl.col("year").is_between(FIRST_YEAR, LAST_YEAR) & pl.col("author_linked").fill_null(False)
    ).with_columns(
        pl.col("cd_ibge").cast(pl.Utf8),
        pl.when(pl.col("year") <= 2020).then(2016).otherwise(2020).alias("mterm"),
    )
    joined = linked.join(all_winners, on=["cd_ibge", "mterm"], how="inner")
    no_winner = linked.height - joined.height
    with_elig = joined.filter(pl.col("elig").is_not_null())
    null_elig = joined.height - with_elig.height
    rows = with_elig.filter(pl.col("paid_now_any").is_not_null())
    null_payment = with_elig.height - rows.height
    rows = rows.with_columns(
        (pl.col("elig") & pl.col("year").is_in(EYEARS)).cast(pl.Float64).alias("D"),
        (pl.col("elig") & pl.col("year").is_in(PYEARS)).cast(pl.Float64).alias("P"),
    )
    counters = {
        "rows_no_winner": no_winner,
        "rows_null_elig": null_elig,
        "rows_null_payment": null_payment,
    }
    return rows, counters


# --- Coverage


def coverage_block(rows: pl.DataFrame, counters: dict[str, int]) -> dict[str, Any]:
    treated = rows.filter(pl.col("D") == 1.0)
    by_year = {
        str(y): rows.filter(pl.col("year") == y).height for y in range(FIRST_YEAR, LAST_YEAR + 1)
    }
    d_by_year = {str(y): treated.filter(pl.col("year") == y).height for y in EYEARS}
    d_towns_by_year = {
        str(y): treated.filter(pl.col("year") == y)["cd_ibge"].n_unique() for y in EYEARS
    }
    elig_share: dict[str, float | None] = {}
    for y in range(FIRST_YEAR, LAST_YEAR + 1):
        sub = rows.filter(pl.col("year") == y)
        elig_share[str(y)] = float(sub["elig"].cast(pl.Float64).mean()) if sub.height else None
    if rows.height:
        town_year = rows.group_by("cd_ibge", "year").len()["len"].to_numpy().astype(np.float64)
        per_town_year = float(np.mean(town_year))
        weighted = float(np.sum(town_year**2) / np.sum(town_year))
        cells = group_codes(rows, PM)
        n_cells = int(cells.max()) + 1
    else:
        per_town_year = weighted = None
        n_cells = 0
    return {
        "d_pair_years": treated.height,
        "d_towns": treated["cd_ibge"].n_unique(),
        "rows_f": rows.height,
        "towns": rows["cd_ibge"].n_unique(),
        "deputies": rows["deputy_id"].n_unique(),
        "cells": n_cells,
        "p_pair_years": rows.filter(pl.col("P") == 1.0).height,
        "d_by_year": d_by_year,
        "d_towns_by_year": d_towns_by_year,
        "rows_by_year": by_year,
        "elig_share_by_year": elig_share,
        **counters,
        "rows_per_town_year": per_town_year,
        "rows_per_town_year_weighted": weighted,
    }


# --- Power


def _power_from(
    n: int, s: float, v: float, r2: float, resid_sd: float | None, base: float | None
) -> dict[str, Any]:
    """The idea's MDE rule; `mde_share` and its inputs are 99 if the design cannot be powered."""
    unpowered = (
        n == 0
        or s <= 0.0
        or s >= 1.0
        or not v > V_MIN
        or base is None
        or base == 0.0
        or resid_sd is None
    )
    if unpowered or base is None or resid_sd is None:
        return {
            "n": n,
            "d_share": s,
            "v": v,
            "r2": r2,
            "se": SENTINEL,
            "mde": SENTINEL,
            "mde_inflated": SENTINEL,
            "mde_share": SENTINEL,
            "mde_share_raw": SENTINEL,
            "margin": SENTINEL,
        }
    se = resid_sd / math.sqrt(n * v)
    mde = Z * se
    inflated = mde * INFLATION
    return {
        "n": n,
        "d_share": s,
        "v": v,
        "r2": r2,
        "se": se,
        "mde": mde,
        "mde_inflated": inflated,
        "mde_share": inflated / base,
        "mde_share_raw": mde / base,
        "margin": inflated / (0.25 * base),
    }


def power_blocks(rows: pl.DataFrame, outcome: dict[str, Any]) -> tuple[dict, dict]:
    """The main power block (V from D on [pm, dyear]) and the strict one (D net of P as well)."""
    n = rows.height
    if n == 0:
        empty = _power_from(0, 0.0, 0.0, 1.0, None, None)
        return empty, dict(empty)
    d = rows["D"].to_numpy()
    p = rows["P"].to_numpy()
    groups = [group_codes(rows, PM), group_codes(rows, DYEAR)]
    both = demean(np.column_stack([d, p]), groups)
    rd, rp = both[:, 0], both[:, 1]
    s = float(np.mean(d))
    total = float(np.var(d))
    v = float(np.var(rd))
    r2 = 1.0 if total == 0.0 else 1.0 - v / total
    var_p = float(np.var(rp))
    beta = float(np.mean(rd * rp) - np.mean(rd) * np.mean(rp)) / var_p if var_p > 0.0 else 0.0
    v_strict = float(np.var(rd - beta * rp))
    r2_strict = 1.0 if total == 0.0 else 1.0 - v_strict / total
    args = (outcome["resid_sd"], outcome["base"])
    return (
        _power_from(n, s, v, r2, *args),
        _power_from(n, s, v_strict, r2_strict, *args),
    )


def outcome_block(rows: pl.DataFrame) -> dict[str, Any]:
    """n, the mean of `paid_now_any` and its residual spread on all of F; nothing else."""
    if rows.height == 0:
        return {"n": 0, "base": None, "resid_sd": None}
    x = rows["paid_now_any"].cast(pl.Float64).to_numpy()
    groups = [group_codes(rows, PM), group_codes(rows, DYEAR)]
    rest = demean(x.reshape(-1, 1), groups)[:, 0]
    return {"n": rows.height, "base": float(np.mean(x)), "resid_sd": float(np.std(rest))}


def idea_block() -> dict[str, Any]:
    """The idea's own constants and the `mde_share` they give (comparison only)."""
    return {
        "base": IDEA_BASE,
        "sd": IDEA_SD,
        "v": IDEA_V,
        "mde_inflated": IDEA_MDE_INFLATED,
        "mde_share": IDEA_MDE_INFLATED / IDEA_BASE,
    }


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


def build_results(pair_years: pl.DataFrame, win_frames: dict[int, pl.DataFrame]) -> dict[str, Any]:
    """Everything the gate reports, from frames already restricted to the exploration half."""
    rows, counters = fit_rows(pair_years, win_frames)
    coverage = coverage_block(rows, counters)
    outcome = outcome_block(rows)
    power, power_strict = power_blocks(rows, outcome)
    finite = all(
        _all_finite(node)
        for node in (outcome, power, coverage["d_pair_years"], coverage["d_towns"])
    )
    return _clean(
        {
            "thresholds": THRESHOLDS,
            "coverage": coverage,
            "outcome": outcome,
            "power": power,
            "power_strict": power_strict,
            "power_idea": idea_block(),
            "estimates": {"finite": finite},
        }
    )


def run(store: Store, paths: dict[str, str]) -> tuple[str, dict[str, Any]]:
    """Read the three files through `store`, restrict, and return (summary.md, results).

    `paths` has `pair_years` and `panel_2016`, `panel_2020`.
    """
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:
        local = Path(tmp) / "pair_years.parquet"
        store.download(paths["pair_years"], local)
        pair_years = restrict(pl.read_parquet(local, columns=PAIR_COLUMNS), half, "cd_ibge")
        local.unlink()
        win_frames: dict[int, pl.DataFrame] = {}
        for term in MAYOR_TERMS:
            local = Path(tmp) / f"panel_{term}.parquet"
            store.download(paths[f"panel_{term}"], local)
            frame = pl.read_parquet(local, columns=MAYOR_COLUMNS)
            win_frames[term] = restrict(frame, half, "cd_ibge")
            local.unlink()
    results = build_results(pair_years, win_frames)
    return summarize(results), results


# --- Summary


def _fmt(value: float | None, digits: int = 4) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def _power_line(label: str, block: dict[str, Any]) -> str:
    return (
        f"- {label}: N = {block['n']}, s = {_fmt(block['d_share'])}, V = {_fmt(block['v'])}, "
        f"R2 = {_fmt(block['r2'])}, SE = {_fmt(block['se'])}, MDE = {_fmt(block['mde'])}, "
        f"inflated MDE = {_fmt(block['mde_inflated'])}, "
        f"MDE share of the base rate = {_fmt(block['mde_share'])}"
    )


def summarize(results: dict[str, Any]) -> str:
    cov, out, pw = results["coverage"], results["outcome"], results["power"]
    th, idea = results["thresholds"], results["power_idea"]
    lines = [
        "Gate of idea 0042 (campaign 0040, s1): national exploration half, "
        "`deputy_base_panel` and `mayor_incumbency_panel`.",
        "",
        "## Coverage (k1, k2)",
        "",
        f"- treated pair-years (coverage.d_pair_years): {cov['d_pair_years']} "
        f"(bar {th['d_pair_years_min']})",
        f"- treated towns (coverage.d_towns): {cov['d_towns']} (bar {th['d_towns_min']})",
        f"- fit rows: {cov['rows_f']}, towns {cov['towns']}, deputies {cov['deputies']}, "
        f"pair-term cells {cov['cells']}, rows with P = 1: {cov['p_pair_years']}",
        f"- treated pair-years by year: {cov['d_by_year']}; towns: {cov['d_towns_by_year']}",
        f"- fit rows by year: {cov['rows_by_year']}",
        f"- eligible share by year: {cov['elig_share_by_year']}",
        f"- left out: no winner row {cov['rows_no_winner']}, null eligibility "
        f"{cov['rows_null_elig']}, null payment {cov['rows_null_payment']}",
        f"- rows per town-year: {_fmt(cov['rows_per_town_year'])}; "
        f"weighted by rows: {_fmt(cov['rows_per_town_year_weighted'])}",
        "",
        "## Power (k3)",
        "",
        f"- outcome moments on all fit rows: base {_fmt(out['base'])}, "
        f"residual spread {_fmt(out['resid_sd'])}",
        _power_line("power", pw),
        f"- margin (inflated MDE over 0.25 x base): {_fmt(pw['margin'])}; k3 reads "
        f"power.mde_share against {th['mde_share_max']}. A value of {SENTINEL:g} means the "
        "design cannot be powered.",
        _power_line("reported only, D net of P as well (power_strict)", results["power_strict"]),
        f"- reported only, the idea's own numbers (power_idea): MDE share "
        f"{_fmt(idea['mde_share'])}",
        "",
        f"Inflation factor {INFLATION} on the SE (campaign 0038's realised-to-projected ratio).",
        "",
        f"All numbers finite (estimates.finite): {results['estimates']['finite']}.",
        "",
        "## Caveats",
        "",
        "- `paid_now_any` is read only for its mean and its residual spread on all of the fit "
        "rows (the idea's k2 inputs).",
        "- No payment is compared by the mayor's eligibility, by election year or by any other "
        "split.",
        "- Nothing here is a finding.",
    ]
    return "\n".join(lines)


# --- Entry point


def _paths(manifest: str, pattern: str) -> str:
    data = json.loads((MANIFESTS / f"{manifest}.json").read_text(encoding="utf-8"))
    hits = sorted(
        f["path"]
        for f in data["files"]
        if re.search(pattern, f["path"]) and not f["path"].startswith("sealed/")
    )
    if not hits:
        raise SystemExit(f"{manifest}: no file matches {pattern}")
    return hits[0]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    paths = {"pair_years": _paths("deputy_base_panel", r"(^|/)pair_years\.parquet$")}
    for term in MAYOR_TERMS:
        paths[f"panel_{term}"] = _paths("mayor_incumbency_panel", rf"(^|/)panel_{term}\.parquet$")
    summary, results = run(store, paths)
    write_results(args.out_dir, summary, results)


if __name__ == "__main__":
    main()
