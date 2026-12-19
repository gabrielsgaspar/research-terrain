"""The gate for allied Pix before the re-run: coverage, counts, validity, lagged outcome, MDEs.

Idea 0043 (`research/ideas/0043-allied-pix-before-the-rerun.md`, post hoc), decisions 0007, 0011
and 0017, campaign `research/campaigns/0045-allied-pix-rerun/campaign.md`, step s1 (its run is
s2). The national exploration half only: every file is restricted to it right after it is read.
The gate script of idea 0038 is loaded as it is, never copied.

Cycle B only, at the window of campaign 0011's gate record (h = 7.5%). The gate counts the rows
with any Pix from the row's deputy in January 2023 to September 2024 (both sides of the cutoff
pooled), counts the design, runs decision 0017's omnibus validity test, and fits the lagged
outcome (all individual money, January 2019 to September 2020) with its minimum detectable effect
(MDE). A second MDE comes from the standard error of 2021-2022 Pix. It fits no late-window
outcome: late-window money enters only counts of rows above 0. The idea is post hoc (R-POSTHOC):
nothing on the exploration half is a finding.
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

READ_MONTHS = (202301, 202410)
LATE_MONTHS = (202301, 202409)
N_MONTHS = 22  # 2023-01 to 2024-10
FLOOR = 150  # k1: rows with late-window Pix
SMALLEST_EFFECT = 0.223  # idea 0043, "Power pre-check"
POWER_LIMIT = 0.178  # 0.8 x 0.223
PANEL_COLUMNS = [
    "cycle",
    "cd_ibge",
    "deputy",
    "margin",
    "win",
    "population_m",
    "amend_pre_total",
    "amend_post_pix",
    "fin_female",
    "fin_age",
    "fin_higher_ed",
    "party_held_mayor",
    "share_t0",
]
MONTHLY_COLUMNS = [
    "cycle",
    "deputy",
    "cd_ibge",
    "ym",
    "budget_year",
    "amend_total",
    "amend_pix",
    "n_pay",
]
SUM_COLUMNS = ("pix_late", "pix_2023", "pix_2024", "pix_new", "pix_unknown_year", "all_late")
FIT_KEYS = ("b", "se", "ri_p", "mean", "n_units", "n_races")
_NAN = float("nan")


# --- Reading


def read_panel(
    read: Callable[[str, list[str]], pl.DataFrame], half: frozenset[str]
) -> pl.DataFrame:
    """`panel_B` with the listed columns only, restricted to the exploration half right away."""
    frame = restrict(read("panel_B", PANEL_COLUMNS), half)
    return frame.with_columns(pl.col("cd_ibge").cast(pl.Utf8), pl.col("deputy").cast(pl.Utf8))


def check_months(frame: pl.DataFrame) -> None:
    """Raise `GateError` if a loaded row has a month outside 202301 to 202410."""
    low, high = READ_MONTHS
    outside = frame.filter(~pl.col("ym").is_between(low, high))
    if outside.height:
        raise GateError(f"{outside.height} monthly rows are outside months {low} to {high}")


def read_monthly(path: Path, half: frozenset[str]) -> pl.DataFrame:
    """`monthly_B`, only months 202301 to 202410 (filtered before collecting), restricted."""
    low, high = READ_MONTHS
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


def check_grid(monthly: pl.DataFrame) -> None:
    """Raise `GateError` unless every key has a row in each of the 22 months read."""
    per_key = monthly.group_by(KEYS).agg(pl.col("ym").n_unique().alias("months"))
    short = per_key.filter(pl.col("months") != N_MONTHS)
    if short.height:
        raise GateError(
            f"{short.height} of {per_key.height} monthly keys miss some of {N_MONTHS} months"
        )


# --- Tables


def key_sums(monthly: pl.DataFrame) -> pl.DataFrame:
    """Per key: the six late-window sums, over budget years. A key with no money sums to 0."""
    ym = pl.col("ym")
    pix = pl.col("amend_pix").cast(pl.Float64).fill_null(0.0)
    total = pl.col("amend_total").cast(pl.Float64).fill_null(0.0)
    year = pl.col("budget_year")
    late = ym.is_between(*LATE_MONTHS)

    def money(column: pl.Expr, where: pl.Expr) -> pl.Expr:
        return pl.when(where).then(column).otherwise(0.0).sum()

    return monthly.group_by(KEYS).agg(
        money(pix, late).alias("pix_late"),
        money(pix, ym.is_between(202301, 202312)).alias("pix_2023"),
        money(pix, ym.is_between(202401, 202409)).alias("pix_2024"),
        money(pix, late & year.is_in([2023, 2024]).fill_null(False)).alias("pix_new"),
        money(pix, late & year.is_null() & (pl.col("n_pay").cast(pl.Int64).fill_null(0) > 0)).alias(
            "pix_unknown_year"
        ),
        money(total, late).alias("all_late"),
    )


def office_flags(monthly: pl.DataFrame) -> pl.DataFrame:
    """Per deputy: `in_office`, true with a budget-year 2024 payment on any key, any month read."""
    paid_2024 = (pl.col("budget_year") == 2024).fill_null(False) & (
        pl.col("n_pay").cast(pl.Int64).fill_null(0) > 0
    )
    return monthly.group_by("deputy").agg(paid_2024.any().alias("in_office"))


def join_tables(panel: pl.DataFrame, monthly: pl.DataFrame) -> pl.DataFrame:
    """Panel rows with their key sums and `in_office`, one to one on `KEYS`.

    Raises `GateError` on repeated keys and on a row without a match on either side.
    """
    sums = key_sums(monthly)
    if panel.select(KEYS).unique().height != panel.height:
        raise GateError("panel has repeated (cycle, deputy, cd_ibge) rows")
    lonely_panel = panel.select(KEYS).join(sums.select(KEYS), on=KEYS, how="anti")
    if lonely_panel.height:
        raise GateError(f"{lonely_panel.height} panel rows have no monthly row")
    lonely_monthly = sums.select(KEYS).join(panel.select(KEYS), on=KEYS, how="anti")
    if lonely_monthly.height:
        raise GateError(f"{lonely_monthly.height} monthly keys have no panel row")
    joined = panel.join(sums, on=KEYS, how="inner")
    return joined.join(office_flags(monthly), on="deputy", how="left").with_columns(
        pl.col("in_office").fill_null(False)
    )


def add_outcomes(table: pl.DataFrame, h: float) -> tuple[pl.DataFrame, int]:
    """Rows with a population only, with `y_lag` and `y_post_pix`; the rows inside h left out."""
    pop = pl.col("population_m").cast(pl.Float64)
    bad = table.filter(pop.is_null() | (pop <= 0))
    no_population = int(in_window(bad, h).height)

    def lpc(column: str) -> pl.Expr:
        return (1.0 + pl.col(column).cast(pl.Float64) / pop).log()

    kept = table.filter(pop > 0).with_columns(
        lpc("amend_pre_total").alias("y_lag"),
        lpc("amend_post_pix").alias("y_post_pix"),
        pl.col("win").cast(pl.Boolean),
    )
    return kept, no_population


# --- Coverage and counts


def last_month(monthly: pl.DataFrame) -> int | None:
    """Latest `ym` read with `amend_total` above 0 on any row (None if there is none)."""
    rows = monthly.filter(pl.col("amend_total").cast(pl.Float64) > 0)
    return int(rows["ym"].max()) if rows.height else None


def _above(rows: pl.DataFrame, expr: pl.Expr) -> int:
    return int(rows.filter(expr.fill_null(False)).height)


def _pos(column: str) -> pl.Expr:
    return pl.col(column).cast(pl.Float64) > 0


def coverage(
    table: pl.DataFrame, monthly: pl.DataFrame, no_population: int, h: float
) -> dict[str, Any]:
    """k1: rows inside h with any Pix in the late window (both sides together)."""
    return {
        "rows_late_pix": _above(in_window(table, h), _pos("pix_late")),
        "floor": FLOOR,
        "no_population": no_population,
        "last_month": last_month(monthly),
    }


def _bandwidth_counts(inside: pl.DataFrame) -> dict[str, int]:
    return {
        "rows": int(inside.height),
        "races": int(inside.select("cycle", "cd_ibge").unique().height),
        "rows_pix_late": _above(inside, _pos("pix_late")),
    }


def _design_counts(rows: pl.DataFrame) -> dict[str, int]:
    return {
        "rows": int(rows.height),
        "deputies": int(rows["deputy"].n_unique()),
        "races": int(rows.select("cycle", "cd_ibge").unique().height),
        "rows_pix_late": _above(rows, _pos("pix_late")),
    }


def counts(table: pl.DataFrame, h: float) -> dict[str, Any]:
    """Design counts inside h on rows with a population. Money is only ever tested above 0."""
    inside = in_window(table, h)
    win = inside["win"].cast(pl.Boolean)
    at_h = {
        "rows": int(inside.height),
        "races": int(inside.select("cycle", "cd_ibge").unique().height),
        "towns": int(inside["cd_ibge"].n_unique()),
        "deputies": int(inside["deputy"].n_unique()),
        "rows_win": int(win.sum()),
        "rows_lose": int((~win).sum()),
        **{f"rows_{c}": _above(inside, _pos(c)) for c in SUM_COLUMNS},
        "rows_amend_post_pix": _above(inside, _pos("amend_post_pix")),
        "rows_pix_late_and_amend_post_pix": _above(
            inside, _pos("pix_late") & _pos("amend_post_pix")
        ),
        "rows_amend_pre_total": _above(inside, _pos("amend_pre_total")),
    }
    flag = pl.col("in_office").fill_null(False)
    return {
        "h": at_h,
        "in_office": _design_counts(inside.filter(flag)),
        "not_in_office": _design_counts(inside.filter(~flag)),
        "bandwidths": {
            str(int(pct)): _bandwidth_counts(in_window(table, pct / 100.0)) for pct in CHECK_PCTS
        },
    }


# --- Lagged outcome (decision 0017, point 3) and power (k4, k5)


def _se_mde(se: float) -> float:
    try:
        return float(mde_from_se(se))
    except ValueError:  # a zero or non-finite SE: NaN, so `estimates.finite` is false
        return _NAN


def _se_only(prepared: pl.DataFrame, draws: Any, h: float, column: str) -> float:
    """Only the SE of the `column` fit; the coefficient, interval and p-value are dropped here."""
    se = float(full_fit(prepared, draws, h, column)["se"])
    return se if math.isfinite(se) and se > 0 else _NAN


def lagged_and_power(
    prepared: pl.DataFrame, draws: Any, h: float
) -> tuple[dict[str, Any], dict[str, Any]]:
    """The `y_lag` fit at h (and 5%, 10%), and the power block with both MDEs."""
    fit = full_fit(prepared, draws, h, "y_lag")
    pre = {k: fit[k] for k in FIT_KEYS}
    bandwidths: dict[str, Any] = {}
    se_by: dict[str, float] = {}
    for pct in CHECK_PCTS:
        other = full_fit(prepared, draws, pct / 100.0, "y_lag")
        bandwidths[str(int(pct))] = {k: other[k] for k in FIT_KEYS}
        se_by[str(int(pct))] = float(other["se"])
    lagged = {
        "pre": pre,
        "size_limit": SIZE_LIMIT,
        "pre_fail": pre_fail(pre["b"], pre["ri_p"]),
        "bandwidths": bandwidths,
    }
    se = float(pre["se"])
    mde = _se_mde(se)
    se_post = _se_only(prepared, draws, h, "y_post_pix")
    mde_post = _se_mde(se_post)
    power: dict[str, Any] = {
        "se": se if math.isfinite(se) else _NAN,
        "mde": mde,
        "limit": POWER_LIMIT,
        "smallest_effect": SMALLEST_EFFECT,
        "margin": mde / SMALLEST_EFFECT if math.isfinite(mde) else _NAN,
        "se_post_pix": se_post,
        "mde_post_pix": mde_post,
        "margin_post_pix": mde_post / SMALLEST_EFFECT if math.isfinite(mde_post) else _NAN,
        "powered": int(
            math.isfinite(mde)
            and math.isfinite(mde_post)
            and mde <= POWER_LIMIT
            and mde_post <= POWER_LIMIT
        ),
    }
    for key, s in se_by.items():
        power[f"se_{key}pct"] = s if math.isfinite(s) else _NAN
        power[f"mde_{key}pct"] = _se_mde(s)
    return lagged, power


# --- Results


def build_results(
    panel: pl.DataFrame,
    monthly: pl.DataFrame,
    h: float,
    source: str = WINDOW_SOURCE,
) -> dict[str, Any]:
    """Everything the step reports, at window `h`. `panel` is from `read_panel`."""
    check_months(monthly)
    check_grid(monthly)
    joined = join_tables(panel, monthly)
    table, no_population = add_outcomes(joined, h)
    prepared = prepare(table)
    draws = sign_draws(n_races(prepared))  # one matrix for every fit of this step
    lagged, power = lagged_and_power(prepared, draws, h)
    cov = coverage(table, monthly, no_population, h)
    results: dict[str, Any] = {
        "window": {"h_pct": round(h * 100, 6), "check_pcts": CHECK_PCTS, "source": source},
        "months": {"read": list(READ_MONTHS), "late": list(LATE_MONTHS)},
        "counts": counts(table, h),
        "coverage": cov,
        "validity": validity(prepared, draws, h),
        "decision_0008": decision_0008(prepared, draws),
        "lagged": lagged,
        "power": power,
    }
    numbers = {
        "coverage": {k: v for k, v in cov.items() if k != "last_month"},
        "validity": {k: v for k, v in results["validity"].items() if k != "min_p_covariate"},
        "lagged": lagged,
        "power": power,
    }
    results["estimates"] = {"finite": _all_finite(numbers)}
    return _clean(results)


# --- Summary


def _fmt(value: float | None, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def summarize(results: dict[str, Any], run_id: str | None = None) -> str:
    run_id = run_id or os.environ.get("GITHUB_RUN_ID", "local")
    w, c, cov = results["window"], results["counts"], results["coverage"]
    v, lg, pw = results["validity"], results["lagged"], results["power"]
    m = results["months"]
    h = c["h"]
    lines = [
        f"# 0043_rerunpix_gate, run {run_id}",
        "",
        f"Window h ={w['h_pct']:g}%, read from `{w['source']}`; checks at "
        f"{', '.join(f'{x:g}%' for x in w['check_pcts'])}. Cycle B, exploration half. "
        f"`estimates.finite` = {results['estimates']['finite']}.",
        "",
        "This idea is post hoc (R-POSTHOC), so nothing on the exploration half is a finding. The "
        "gate fits no late-window outcome, and late-window money enters only counts of rows above "
        "0, both sides together.",
        "",
        f"Months read: {m['read'][0]} to {m['read'][1]}; late window {m['late'][0]} to "
        f"{m['late'][1]}.",
        "",
        "## Counts inside h (rows with a population)",
        "",
        "| Rows | Races | Towns | Deputies | Win | Lose |",
        "| --- | --- | --- | --- | --- | --- |",
        f"| {h['rows']} | {h['races']} | {h['towns']} | {h['deputies']} | {h['rows_win']} "
        f"| {h['rows_lose']} |",
        "",
        "The outcome is mostly zeros. Rows with money above 0 (both sides together):",
        "",
        "| Count | Rows |",
        "| --- | --- |",
    ]
    for key in (*SUM_COLUMNS, "amend_post_pix", "pix_late_and_amend_post_pix", "amend_pre_total"):
        lines.append(f"| {key} above 0 | {h[f'rows_{key}']} |")
    lines += [
        "",
        "## Coverage (k1)",
        "",
        f"- Rows with any Pix in the late window: {cov['rows_late_pix']} against the floor of "
        f"{cov['floor']}; rows inside h left out for no population: {cov['no_population']}.",
        f"- Latest month with money read: {cov['last_month']}.",
        "",
        "## Deputies seen in office in 2023-2024",
        "",
        "| Group | Rows | Deputies | Races | Rows with late Pix |",
        "| --- | --- | --- | --- | --- |",
    ]
    for label in ("in_office", "not_in_office"):
        n = c[label]
        lines.append(
            f"| {label} | {n['rows']} | {n['deputies']} | {n['races']} | {n['rows_pix_late']} |"
        )
    lines += [
        "",
        "Rows with late Pix by bandwidth:",
        "",
        "| Bandwidth | Rows | Races | With late Pix |",
    ]
    lines.append("| --- | --- | --- | --- |")
    for label, n in c["bandwidths"].items():
        lines.append(f"| {label}% | {n['rows']} | {n['races']} | {n['rows_pix_late']} |")
    lines += [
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
    pre = lg["pre"]
    lines += [
        "",
        "## Lagged outcome (k3): all individual money, January 2019 to September 2020",
        "",
        f"- b {_fmt(pre['b'])} (se {_fmt(pre['se'])}), randomisation p {_fmt(pre['ri_p'])}, "
        f"mean {_fmt(pre['mean'])}, {pre['n_units']} units, {pre['n_races']} races. "
        f"`lagged.pre_fail` = {lg['pre_fail']} (1 if |b| > {lg['size_limit']} and p < 0.05).",
    ]
    for label, fit in lg["bandwidths"].items():
        lines.append(
            f"- At {label}% (reported only): b {_fmt(fit['b'])} (se {_fmt(fit['se'])}), "
            f"randomisation p {_fmt(fit['ri_p'])}, {fit['n_units']} units."
        )
    lines += [
        "",
        "## Power (k4, k5): two standard errors and MDEs",
        "",
        f"- Lagged outcome: SE {_fmt(pw['se'])}, MDE {_fmt(pw['mde'])} against the limit "
        f"{pw['limit']} and the smallest effect worth knowing {pw['smallest_effect']} (margin "
        f"{_fmt(pw['margin'])}).",
        f"- 2021-2022 Pix: SE {_fmt(pw['se_post_pix'])}, MDE {_fmt(pw['mde_post_pix'])} against "
        f"the same limit (margin {_fmt(pw['margin_post_pix'])}). Only its SE is kept.",
        f"- powered = {pw['powered']} (1 if both MDEs are at most {pw['limit']}).",
        f"- At 5%: SE {_fmt(pw['se_5pct'])}, MDE {_fmt(pw['mde_5pct'])}. At 10%: SE "
        f"{_fmt(pw['se_10pct'])}, MDE {_fmt(pw['mde_10pct'])} (lagged outcome).",
        "",
        "## Caveats",
        "",
        "- Post hoc (R-POSTHOC): kill rules are set after seeing (campaign file).",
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

        def read(name: str, columns: list[str]) -> pl.DataFrame:
            local = fetch(_paths("amendments_panel", rf"{name}\.parquet$")[0])
            frame = pl.read_parquet(local, columns=columns)
            local.unlink()
            return frame

        panel = read_panel(read, half)
        local = fetch(_paths("amendments_monthly_2024", r"monthly_B\.parquet$")[0])
        monthly = read_monthly(local, half)
        local.unlink()
    results = build_results(panel, monthly, h)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
