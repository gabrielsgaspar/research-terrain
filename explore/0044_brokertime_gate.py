"""The gate for allied Pix before the deputy runs: coverage, counts, validity, timing placebo, MDE.

Idea 0044 (`research/ideas/0044-allied-pix-before-the-deputy-runs.md`, post hoc), decisions 0007,
0011 and 0017, campaign `research/campaigns/0042-allied-pix-deputy-year/campaign.md`, step s1 (its
run is s2). The national exploration half only: every file is restricted to it right after it is
read, before anything else. The gate script of idea 0038 is loaded as it is, never copied.

Cycles B and C pooled, at the window of campaign 0011's gate record (h = 7.5%). The gate checks that
the timing-window Pix is on rows with a population, counts the design, runs decision 0017's omnibus
validity test, and fits the timing placebo of cycle B (all individual money, January-September 2020
against 2019) with its minimum detectable effect (MDE). It fits no election-year outcome, and reads
no month of cycle C before 2025-01 (those months are idea 0043's outcome window). The idea is post
hoc (R-POSTHOC): nothing on the exploration half is a finding.
"""

from __future__ import annotations

import argparse
import importlib.util
import math
import os
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import polars as pl

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.power import mde_from_se
from terrain.storage import GCSStore

REPO = Path(__file__).resolve().parents[1]


def _load(name: str, file: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, REPO / "explore" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


gate0038 = _load("gate0038", "0038_pixtied_gate.py")

GateError = gate0038.GateError
prepare = gate0038.prepare
sign_draws = gate0038.sign_draws
n_races = gate0038.n_races
in_window = gate0038.in_window
full_fit = gate0038.full_fit
_all_finite = gate0038._all_finite
_clean = gate0038._clean
_paths = gate0038._paths
read_window = gate0038.read_window
validity = gate0038.validity
decision_0008 = gate0038.decision_0008
pre_fail = gate0038.pre_fail
COVARIATES = gate0038.COVARIATES
SIZE_LIMIT = gate0038.SIZE_LIMIT
PRE_P = gate0038.PRE_P
CHECK_PCTS = gate0038.CHECK_PCTS
WINDOW_SOURCE = gate0038.WINDOW_SOURCE
NOTE = gate0038.NOTE
KEYS = gate0038.KEYS

CYCLES = ("B", "C")  # Pix exists from 2020: cycle A is not read
T1 = {"B": 2022, "C": 2026}
MONTHS = {"B": (201901, 202209), "C": (202501, 202609)}
SMALLEST_EFFECT = 0.223  # idea 0044, "Power pre-check"
POWER_LIMIT = 0.178  # 0.8 x 0.223
PANEL_COLUMNS = [
    "cycle",
    "cd_ibge",
    "deputy",
    "margin",
    "win",
    "population_m",
    "fin_female",
    "fin_age",
    "fin_higher_ed",
    "party_held_mayor",
    "share_t0",
]
MONTHLY_COLUMNS = ["cycle", "deputy", "cd_ibge", "ym", "amend_total", "amend_pix"]
FIT_KEYS = ("b", "se", "ri_p", "mean", "n_units", "n_races")
_NAN = float("nan")


# --- Reading


def load_panels(
    read: Callable[[str, list[str]], pl.DataFrame], half: frozenset[str]
) -> pl.DataFrame:
    """Panels B and C, restricted to the exploration half right after each read.

    Only the listed columns are read (no `amend_*` column); `amend_pre_total` is added as a null
    column because `prepare` needs the name.
    """
    parts = []
    for cycle in CYCLES:
        frame = restrict(read(f"panel_{cycle}", PANEL_COLUMNS), half)
        parts.append(
            frame.with_columns(pl.col("cd_ibge").cast(pl.Utf8), pl.col("deputy").cast(pl.Utf8))
        )
    panel = pl.concat(parts, how="vertical_relaxed")
    return panel.with_columns(pl.lit(None, dtype=pl.Float64).alias("amend_pre_total"))


def check_months(frame: pl.DataFrame) -> None:
    """Raise `GateError` if a loaded cycle C row is before 2025-01."""
    early = frame.filter((pl.col("cycle") == "C") & (pl.col("ym") < MONTHS["C"][0]))
    if early.height:
        raise GateError(f"{early.height} cycle C rows are before month {MONTHS['C'][0]}")


def read_monthly(path: Path, cycle: str, half: frozenset[str]) -> pl.DataFrame:
    """One monthly file, only the months of the gate, restricted to the exploration half."""
    low, high = MONTHS[cycle]
    frame = (
        pl.scan_parquet(path)
        .select(MONTHLY_COLUMNS)
        .filter(pl.col("ym").is_between(low, high))
        .collect()
    )
    frame = restrict(frame, half).with_columns(
        pl.col("cd_ibge").cast(pl.Utf8), pl.col("deputy").cast(pl.Utf8)
    )
    check_months(frame)
    return frame


# --- Tables


def window_sums(monthly: pl.DataFrame) -> pl.DataFrame:
    """Per key: `pix_t1`, `pix_prev`; for cycle B also `all_2020` and `all_2019` (else null).

    A key with no month in a window sums to 0.
    """
    ym = pl.col("ym")
    pix = pl.col("amend_pix").cast(pl.Float64).fill_null(0.0)
    total = pl.col("amend_total").cast(pl.Float64).fill_null(0.0)
    t1 = pl.col("cycle").replace_strict(T1, return_dtype=pl.Int64)
    in_t1 = ym.is_between(t1 * 100 + 1, t1 * 100 + 9)
    in_prev = ym.is_between((t1 - 1) * 100 + 1, (t1 - 1) * 100 + 12)
    is_b = pl.col("cycle") == "B"

    def money(column: pl.Expr, where: pl.Expr) -> pl.Expr:
        return pl.when(where).then(column).otherwise(0.0).sum()

    return monthly.group_by(KEYS).agg(
        money(pix, in_t1).alias("pix_t1"),
        money(pix, in_prev).alias("pix_prev"),
        pl.when(is_b.first())
        .then(money(total, ym.is_between(202001, 202009)))
        .otherwise(None)
        .alias("all_2020"),
        pl.when(is_b.first())
        .then(money(total, ym.is_between(201901, 201912)))
        .otherwise(None)
        .alias("all_2019"),
    )


def join_tables(panel: pl.DataFrame, sums: pl.DataFrame) -> pl.DataFrame:
    """Panel rows with their window sums, one to one.

    Raises `GateError` on repeated keys and on a row without a match on either side.
    """
    for name, table in (("panel", panel), ("monthly", sums)):
        if table.select(KEYS).unique().height != table.height:
            raise GateError(f"{name} has repeated (cycle, deputy, cd_ibge) rows")
    lonely_panel = panel.select(KEYS).join(sums.select(KEYS), on=KEYS, how="anti")
    if lonely_panel.height:
        raise GateError(f"{lonely_panel.height} panel rows have no monthly row")
    lonely_monthly = sums.select(KEYS).join(panel.select(KEYS), on=KEYS, how="anti")
    if lonely_monthly.height:
        raise GateError(f"{lonely_monthly.height} monthly keys have no panel row")
    return panel.join(sums, on=KEYS, how="inner")


def add_outcomes(table: pl.DataFrame, h: float) -> tuple[pl.DataFrame, int]:
    """Rows with a population only, with `d_placebo` (B) and `d_time`; the rows inside h left out.

    `d_placebo` = ln(1 + all_2020 / pop) - ln(1 + all_2019 / pop), null in cycle C. The time
    outcome is built only so coverage and counts can see it: no step fits it.
    """
    pop = pl.col("population_m").cast(pl.Float64)
    bad = table.filter(pop.is_null() | (pop <= 0))
    no_population = int(in_window(bad, h).height)

    def lpc(column: str) -> pl.Expr:
        return (1.0 + pl.col(column).cast(pl.Float64) / pop).log()

    kept = table.filter(pop > 0).with_columns(
        (lpc("all_2020") - lpc("all_2019")).alias("d_placebo"),
        (lpc("pix_t1") - lpc("pix_prev")).alias("d_time"),
        pl.col("win").cast(pl.Boolean),
    )
    return kept, no_population


# --- Coverage and counts


def last_month(monthly: pl.DataFrame) -> dict[str, int | None]:
    """Latest `ym` read with `amend_total` above 0 on any row, per cycle (None if there is none)."""
    out: dict[str, int | None] = {}
    for c in CYCLES:
        rows = monthly.filter((pl.col("cycle") == c) & (pl.col("amend_total").cast(pl.Float64) > 0))
        out[c] = int(rows["ym"].max()) if rows.height else None
    return out


def coverage(table: pl.DataFrame, h: float) -> dict[str, float | int]:
    """Share of timing-window Pix reais (and of rows) inside h on rows with a population.

    `table` is the joined table, before rows without a population leave. A share with a zero
    denominator is NaN.
    """
    inside = in_window(table, h)
    pop = inside["population_m"].cast(pl.Float64)
    usable = pop.is_not_null() & (pop > 0)
    money = inside["pix_t1"].cast(pl.Float64).fill_null(0.0) + inside["pix_prev"].cast(
        pl.Float64
    ).fill_null(0.0)
    total = float(money.sum())
    with_pop = float(money.filter(usable).sum())
    rows = int(inside.height)
    return {
        "reais_share": with_pop / total if total > 0 else _NAN,
        "rows_share": int(usable.sum()) / rows if rows else _NAN,
        "no_population": rows - int(usable.sum()),
    }


def _count_cycle(rows: pl.DataFrame, cycle: str) -> dict[str, int]:
    def above(expr: pl.Expr) -> int:
        return int(rows.filter(expr.fill_null(False)).height)

    t1 = pl.col("pix_t1").cast(pl.Float64) > 0
    prev = pl.col("pix_prev").cast(pl.Float64) > 0
    win = rows["win"].cast(pl.Boolean)
    out = {
        "rows": int(rows.height),
        "races": int(rows.select("cycle", "cd_ibge").unique().height),
        "towns": int(rows["cd_ibge"].n_unique()),
        "deputies": int(rows["deputy"].n_unique()),
        "rows_win": int(win.sum()),
        "rows_lose": int((~win).sum()),
        "rows_pix_t1_above_0": above(t1),
        "rows_pix_prev_above_0": above(prev),
        "rows_pix_either_above_0": above(t1 | prev),
        "rows_pix_both_above_0": above(t1 & prev),
    }
    if cycle == "B":
        out["rows_all_above_0"] = above(
            (pl.col("all_2020").cast(pl.Float64) > 0) | (pl.col("all_2019").cast(pl.Float64) > 0)
        )
    return out


def counts(table: pl.DataFrame, h: float) -> dict[str, Any]:
    """Design counts inside h on the rows that enter the fits (a population above 0)."""
    inside = in_window(table, h)
    out: dict[str, Any] = {}
    for c in CYCLES:
        out[c] = _count_cycle(inside.filter(pl.col("cycle") == c), c)
    out["pooled"] = {
        "rows": int(inside.height),
        "races": int(inside.select("cycle", "cd_ibge").unique().height),
    }
    return out


# --- Placebo (decision 0017, point 3) and power (k4)


def _se_mde(se: float) -> float:
    try:
        return float(mde_from_se(se))
    except ValueError:  # a zero or non-finite SE: NaN, so `estimates.finite` is false
        return _NAN


def placebo(b_rows: pl.DataFrame, draws: Any, h: float) -> tuple[dict[str, Any], dict[str, Any]]:
    """The `d_placebo` fit on cycle B rows at h (and 5%, 10%), and the power block from it.

    Every fit uses the pooled draws matrix: its columns are indexed by the race id `prepare` gave.
    """
    fit = full_fit(b_rows, draws, h, "d_placebo")
    pre = {k: fit[k] for k in FIT_KEYS}
    bandwidths: dict[str, Any] = {}
    se_by: dict[str, float] = {}
    for pct in CHECK_PCTS:
        other = full_fit(b_rows, draws, pct / 100.0, "d_placebo")
        bandwidths[str(int(pct))] = {k: other[k] for k in FIT_KEYS}
        se_by[str(int(pct))] = float(other["se"])
    se = float(pre["se"])
    mde = _se_mde(se)
    out_placebo = {
        "pre": pre,
        "size_limit": SIZE_LIMIT,
        "pre_fail": pre_fail(pre["b"], pre["ri_p"]),
        "bandwidths": bandwidths,
    }
    out_power: dict[str, Any] = {
        "se": se if math.isfinite(se) else _NAN,
        "mde": mde,
        "limit": POWER_LIMIT,
        "smallest_effect": SMALLEST_EFFECT,
        "margin": mde / SMALLEST_EFFECT if math.isfinite(mde) else _NAN,
        "powered": int(math.isfinite(mde) and mde <= POWER_LIMIT),
    }
    for key, s in se_by.items():
        out_power[f"se_{key}pct"] = s if math.isfinite(s) else _NAN
        out_power[f"mde_{key}pct"] = _se_mde(s)
    return out_placebo, out_power


# --- Results


def build_results(
    panel: pl.DataFrame,
    monthly: pl.DataFrame,
    h: float,
    source: str = WINDOW_SOURCE,
) -> dict[str, Any]:
    """Everything the step reports, at window `h`. `panel` is from `load_panels`."""
    check_months(monthly)
    joined = join_tables(panel, window_sums(monthly))
    table, _ = add_outcomes(joined, h)
    prepared = prepare(table)
    draws = sign_draws(n_races(prepared))  # one matrix for every fit of this step
    placebo_block, power_block = placebo(prepared.filter(pl.col("cycle") == "B"), draws, h)
    cov = coverage(joined, h)
    results: dict[str, Any] = {
        "window": {"h_pct": round(h * 100, 6), "check_pcts": CHECK_PCTS, "source": source},
        "months": {c: list(MONTHS[c]) for c in CYCLES},
        "counts": counts(table, h),
        "coverage": {**cov, "last_month": last_month(monthly)},
        "validity": validity(prepared, draws, h),
        "decision_0008": decision_0008(prepared, draws),
        "placebo": placebo_block,
        "power": power_block,
    }
    numbers = {
        "coverage": cov,
        "validity": {k: v for k, v in results["validity"].items() if k != "min_p_covariate"},
        "placebo": results["placebo"],
        "power": results["power"],
    }
    results["estimates"] = {"finite": _all_finite(numbers)}
    return _clean(results)


# --- Summary


def _fmt(value: float | None, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def summarize(results: dict[str, Any]) -> str:
    w, c, cov = results["window"], results["counts"], results["coverage"]
    v, p, pw = results["validity"], results["placebo"], results["power"]
    m = results["months"]
    lines = [
        f"Window h = {w['h_pct']:g}%, read from `{w['source']}`; checks at "
        f"{', '.join(f'{x:g}%' for x in w['check_pcts'])}. Cycles B and C, exploration half. "
        f"`estimates.finite` = {results['estimates']['finite']}.",
        "",
        "This idea is post hoc (R-POSTHOC), so nothing on the exploration half is a finding. The "
        "gate fits no election-year outcome: only the cycle B timing placebo and its MDE.",
        "",
        f"Months read: cycle B {m['B'][0]} to {m['B'][1]}; cycle C {m['C'][0]} to {m['C'][1]}. "
        "No cycle C month before 2025-01 was read.",
        "",
        "## Counts inside h (rows with a population)",
        "",
        "| Cycle | Rows | Races | Towns | Deputies | Win | Lose |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for cycle in CYCLES:
        n = c[cycle]
        lines.append(
            f"| {cycle} | {n['rows']} | {n['races']} | {n['towns']} | {n['deputies']} "
            f"| {n['rows_win']} | {n['rows_lose']} |"
        )
    lines += [
        f"| pooled | {c['pooled']['rows']} | {c['pooled']['races']} | | | | |",
        "",
        "The outcome is mostly zeros. Rows with Pix above 0 (both sides together):",
        "",
        "| Cycle | Pix in t1 | Pix in t1 - 1 | Either | Both |",
        "| --- | --- | --- | --- | --- |",
    ]
    for cycle in CYCLES:
        n = c[cycle]
        lines.append(
            f"| {cycle} | {n['rows_pix_t1_above_0']} | {n['rows_pix_prev_above_0']} "
            f"| {n['rows_pix_either_above_0']} | {n['rows_pix_both_above_0']} |"
        )
    lines += [
        "",
        f"Cycle B rows with any individual money in 2020 or 2019: {c['B']['rows_all_above_0']}.",
        "",
        "## Coverage (k1)",
        "",
        f"- Share of timing-window Pix reais on rows with a population: "
        f"{_fmt(cov['reais_share'])}; share of rows: {_fmt(cov['rows_share'])}; rows inside h "
        f"left out for no population: {cov['no_population']}.",
        f"- Latest month with money read: B {cov['last_month']['B']}, C {cov['last_month']['C']}.",
        "",
        "## Validity (k2, decision 0017)",
        "",
        "| Covariate | b | se | randomisation p | units |",
        "| --- | --- | --- | --- | --- |",
    ]
    for name, cv in v["covariates"].items():
        lines.append(
            f"| {name} | {_fmt(cv['b'])} | {_fmt(cv['se'])} | {_fmt(cv['ri_p'])} "
            f"| {cv['n_units']} |"
        )
    lines += [
        "",
        f"Omnibus p = {_fmt(v['omnibus_p'])}; smallest p {_fmt(v['min_p'])} "
        f"({v['min_p_covariate']}).",
        "",
        "## Decision 0008's table (information only, decision 0017)",
        "",
        "| Window | Races | Units | Omnibus p | Smallest p | Covariate |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for label, row in results["decision_0008"].items():
        lines.append(
            f"| {label} | {row['races']} | {row['units']} | {_fmt(row['omnibus_p'])} "
            f"| {_fmt(row['min_p'])} | {row['min_p_covariate']} |"
        )
    pre = p["pre"]
    lines += [
        "",
        "## Placebo (k3): all individual money, January-September 2020 against 2019, cycle B",
        "",
        f"- b {_fmt(pre['b'])} (se {_fmt(pre['se'])}), randomisation p {_fmt(pre['ri_p'])}, "
        f"mean {_fmt(pre['mean'])}, {pre['n_units']} units, {pre['n_races']} races. "
        f"`placebo.pre_fail` = {p['pre_fail']} (1 if |b| > {p['size_limit']} and p < 0.05).",
    ]
    for label, fit in p["bandwidths"].items():
        lines.append(
            f"- At {label}% (reported only): b {_fmt(fit['b'])} (se {_fmt(fit['se'])}), "
            f"randomisation p {_fmt(fit['ri_p'])}, {fit['n_units']} units."
        )
    lines += [
        "",
        "## Power (k4): the placebo's standard error and MDE",
        "",
        f"- SE {_fmt(pw['se'])}, MDE {_fmt(pw['mde'])} against the limit {pw['limit']} and the "
        f"smallest effect worth knowing {pw['smallest_effect']} (margin {_fmt(pw['margin'])}, "
        f"powered = {pw['powered']}).",
        f"- At 5%: SE {_fmt(pw['se_5pct'])}, MDE {_fmt(pw['mde_5pct'])}. At 10%: SE "
        f"{_fmt(pw['se_10pct'])}, MDE {_fmt(pw['mde_10pct'])}.",
        "",
        "## Caveats",
        "",
        "- Post hoc (R-POSTHOC): kill rules k1 to k4 are set after seeing (campaign file).",
        f"- {NOTE}.",
    ]
    return "\n".join(lines)


# --- Entry point


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    h = read_window()
    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:

        def fetch(remote: str) -> Path:
            local = Path(tmp) / Path(remote).name
            store.download(remote, local)
            return local

        def read_panel(name: str, columns: list[str]) -> pl.DataFrame:
            local = fetch(_paths("amendments_panel", rf"{name}\.parquet$")[0])
            frame = pl.read_parquet(local, columns=columns)
            local.unlink()
            return frame

        panel = load_panels(read_panel, half)
        parts = []
        for cycle in CYCLES:
            local = fetch(_paths("amendments_monthly", rf"monthly_{cycle}\.parquet$")[0])
            parts.append(read_monthly(local, cycle, half))
            local.unlink()
        monthly = pl.concat(parts, how="vertical_relaxed")
    results = build_results(panel, monthly, h)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
