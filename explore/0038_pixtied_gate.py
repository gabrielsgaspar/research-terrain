"""The gate for Pix minus tied money: coverage, counts, validity, pre-window placebo, realised MDE.

Idea 0038 (`research/ideas/0038-pix-allies-instrument.md`, post hoc), decisions 0007, 0011, 0017 and
0018, campaign `research/campaigns/0037-pix-allies-post-hoc/campaign.md`, step s1. The national
exploration half only: every file is restricted to it right after it is read, before anything else.

Cycles B and C pooled, at the window of campaign 0011's gate record (h = 7.5%). The contrast is
ln(1 + Pix reais per inhabitant) - ln(1 + tied reais per inhabitant). The gate checks that the
money is on rows with a population, counts the design, runs decision 0017's omnibus validity test,
fits the pre-window placebo of the contrast, and computes the realised minimum detectable effect
(MDE) of the post-window contrast from its standard error. It never writes the post-window
estimate, interval or p-value. The idea is post hoc (R-POSTHOC): nothing on the exploration half
is a finding.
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

import numpy as np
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


gate0013 = _load("gate0013", "0013_objects_gate.py")
main0010 = gate0013.main0010  # one module, so one GateError class
g9 = main0010.gate.g9

GateError = main0010.GateError
prepare = main0010.prepare
sign_draws = main0010.sign_draws
n_races = main0010.n_races
in_window = main0010.in_window
full_fit = main0010.full_fit
Sample = main0010.Sample
fe_fit = main0010.fe_fit
_col = main0010._col
_all_finite = main0010._all_finite
_clean = main0010._clean
_paths = main0010._paths
read_window = gate0013.read_window
WINDOW_SOURCE = gate0013.WINDOW_SOURCE
NOTE = gate0013.NOTE
KEYS = gate0013.KEYS
ri_b = g9.ri_b
balance = g9.balance
GRID = g9.GRID
DRAWS = g9.DRAWS
SEED = g9.SEED
PTOL = g9.PTOL

CYCLES = ("B", "C")  # Pix exists from 2020: cycle A is not read
CHECK_PCTS = [5.0, 10.0]
SUM_LIMIT = 1.0  # reais
SIZE_LIMIT = 0.1115  # k3: the pre-window |b| that fails the placebo
PRE_P = 0.05
SMALLEST_EFFECT = 0.223  # idea 0038, "Power pre-check"
BOUNDS = {"independent": 0.133, "worst": 0.183}
COVARIATES = (
    "fin_female",
    "fin_higher_ed",
    "party_held_mayor",
    "fin_age",
    "ln_population",
    "share_t0",
)
PANEL_COLUMNS = [
    "cycle",
    "cd_ibge",
    "deputy",
    "margin",
    "win",
    "population_m",
    "amend_pre_total",
    "amend_post_total",
    "fin_female",
    "fin_age",
    "fin_higher_ed",
    "party_held_mayor",
    "share_t0",
]
OBJECT_COLUMNS = [
    "cycle",
    "deputy",
    "cd_ibge",
    *(f"obj_{w}_{k}" for w in ("pre", "post") for k in ("pix", "health", "tied")),
]
_NAN = float("nan")


# --- Reading


def _load_cycles(
    read: Callable[[str, list[str]], pl.DataFrame],
    prefix: str,
    columns: list[str],
    half: frozenset[str],
) -> pl.DataFrame:
    parts = []
    for cycle in CYCLES:
        frame = restrict(read(f"{prefix}_{cycle}", columns), half)
        parts.append(
            frame.with_columns(pl.col("cd_ibge").cast(pl.Utf8), pl.col("deputy").cast(pl.Utf8))
        )
    return pl.concat(parts, how="vertical_relaxed")


def load_panels(
    read: Callable[[str, list[str]], pl.DataFrame], half: frozenset[str]
) -> pl.DataFrame:
    """Panels B and C, each restricted to the exploration half right after it is read."""
    return _load_cycles(read, "panel", PANEL_COLUMNS, half)


def load_objects(
    read: Callable[[str, list[str]], pl.DataFrame], half: frozenset[str]
) -> pl.DataFrame:
    """Objects tables B and C, each restricted to the exploration half right after it is read."""
    return _load_cycles(read, "objects", OBJECT_COLUMNS, half)


# --- Tables


def join_tables(panel: pl.DataFrame, objects: pl.DataFrame) -> pl.DataFrame:
    """Panel rows with their objects columns.

    Raises `GateError` on repeated keys and on a row without a match on either side.
    """
    for name, table in (("panel", panel), ("objects", objects)):
        if table.select(KEYS).unique().height != table.height:
            raise GateError(f"{name} has repeated (cycle, deputy, cd_ibge) rows")
    lonely_panel = panel.select(KEYS).join(objects.select(KEYS), on=KEYS, how="anti")
    if lonely_panel.height:
        raise GateError(f"{lonely_panel.height} panel rows have no objects row")
    lonely_objects = objects.select(KEYS).join(panel.select(KEYS), on=KEYS, how="anti")
    if lonely_objects.height:
        raise GateError(f"{lonely_objects.height} objects rows have no panel row")
    return panel.join(objects, on=KEYS, how="inner")


def sum_gap(joined: pl.DataFrame) -> int:
    """Rows where pix + health + tied differs from `amend_<w>_total` by > R$1, in either window.

    Raises `GateError` if there is any; otherwise returns 0 (the count `checks.sum_gap` writes).
    """
    gap_rows = 0
    for w in ("pre", "post"):
        parts = sum(pl.col(f"obj_{w}_{k}").cast(pl.Float64) for k in ("pix", "health", "tied"))
        differs = (parts - pl.col(f"amend_{w}_total").cast(pl.Float64)).abs() > SUM_LIMIT
        gap_rows += int(joined.filter(differs.fill_null(False)).height)
    if gap_rows:
        raise GateError(f"{gap_rows} rows where pix + health + tied differ from the total by > R$1")
    return gap_rows


def add_outcomes(table: pl.DataFrame, h: float) -> tuple[pl.DataFrame, int]:
    """Rows with a population only, with `d_pre` and `d_post`; and the rows inside h left out.

    `d_<w>` = ln(1 + Pix reais / population) - ln(1 + tied reais / population).
    """
    pop = pl.col("population_m").cast(pl.Float64)
    bad = table.filter(pop.is_null() | (pop <= 0))
    no_population = int(in_window(bad, h).height)

    def lpc(column: str) -> pl.Expr:
        return (1.0 + pl.col(column).cast(pl.Float64) / pop).log()

    kept = table.filter(pop > 0).with_columns(
        (lpc("obj_pre_pix") - lpc("obj_pre_tied")).alias("d_pre"),
        (lpc("obj_post_pix") - lpc("obj_post_tied")).alias("d_post"),
        pl.col("win").cast(pl.Boolean),
    )
    return kept, no_population


# --- Coverage and counts


def coverage(table: pl.DataFrame, h: float) -> dict[str, float | int]:
    """Share of post-window Pix + tied reais (and of rows) inside h on rows with a population.

    `table` is the joined table, before rows without a population leave. A share with a zero
    denominator is NaN.
    """
    inside = in_window(table, h)
    pop = inside["population_m"].cast(pl.Float64)
    usable = pop.is_not_null() & (pop > 0)
    money = inside["obj_post_pix"].cast(pl.Float64).fill_null(0.0) + inside["obj_post_tied"].cast(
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


def _count_cycle(rows: pl.DataFrame) -> dict[str, int]:
    def above(column: str) -> int:
        return int(rows.filter(pl.col(column).cast(pl.Float64) > 0).height)

    win = rows["win"].cast(pl.Boolean)
    return {
        "rows": int(rows.height),
        "races": int(rows.select("cycle", "cd_ibge").unique().height),
        "towns": int(rows["cd_ibge"].n_unique()),
        "deputies": int(rows["deputy"].n_unique()),
        "rows_win": int(win.sum()),
        "rows_lose": int((~win).sum()),
        "rows_post_pix_above_0": above("obj_post_pix"),
        "rows_post_tied_above_0": above("obj_post_tied"),
        "rows_pre_pix_above_0": above("obj_pre_pix"),
        "rows_pre_tied_above_0": above("obj_pre_tied"),
    }


def counts(table: pl.DataFrame, h: float) -> dict[str, Any]:
    """Design counts inside h on the rows that enter the fits (a population above 0)."""
    inside = in_window(table, h)
    out: dict[str, Any] = {}
    for c in CYCLES:
        out[c] = _count_cycle(inside.filter(pl.col("cycle") == c))
    out["pooled"] = {
        "rows": int(inside.height),
        "races": int(inside.select("cycle", "cd_ibge").unique().height),
    }
    return out


# --- Validity (decision 0017, point 2)


def omnibus_p(b_obs: np.ndarray, b_draws: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    """Raw p per covariate, per-draw p per covariate, and the omnibus p.

    `b_obs` has one coefficient per covariate; `b_draws` is (draws, covariates). Raw p_c =
    (1 + #{|b_draw| >= |b_c|}) / (draws + 1). Per draw d, p_{d,c} = #{e: |b_e,c| >= |b_d,c|} /
    (draws + 1); a non-finite draw gets infinity. Omnibus = (1 + #{d: min_c p_{d,c} <= min_c p_c}) /
    (draws + 1). The omnibus is NaN if no covariate has a finite coefficient.
    """
    b_obs = np.asarray(b_obs, dtype=float)
    b_draws = np.asarray(b_draws, dtype=float)
    n_draws, k = b_draws.shape
    abs_draw = np.abs(b_draws)
    p_obs = np.full(k, np.nan)
    p_draw = np.full((n_draws, k), np.inf)
    for j in range(k):
        if not np.isfinite(b_obs[j]):
            continue
        with np.errstate(invalid="ignore"):
            hits = int(np.sum(abs_draw[:, j] >= abs(b_obs[j]) - PTOL))
        p_obs[j] = (1 + hits) / (n_draws + 1)
        finite = np.isfinite(abs_draw[:, j])
        ordered = np.sort(abs_draw[finite, j])
        at_least = ordered.size - np.searchsorted(ordered, abs_draw[finite, j], side="left")
        p_draw[finite, j] = at_least / (n_draws + 1)
    if not np.isfinite(p_obs).any():
        return p_obs, p_draw, _NAN
    smallest = float(np.nanmin(p_obs))
    omnibus = (1 + int(np.sum(p_draw.min(axis=1) <= smallest + PTOL))) / (n_draws + 1)
    return p_obs, p_draw, float(omnibus)


def _covariate_sample(inside: pl.DataFrame, covariate: str) -> tuple[Sample, int] | None:
    """`Sample` as `estimate` in 0009's gate builds it, with the covariate as the outcome."""
    sub = inside.filter(
        pl.col(covariate).is_not_null() & pl.col(covariate).cast(pl.Float64).is_finite()
    )
    if sub.height == 0:
        return None
    sample = Sample(
        _col(sub, covariate),
        _col(sub, "margin"),
        sub["race"].to_numpy(),
        sub["deputy"].to_numpy(),
        sub["cd_ibge"].to_numpy(),
    )
    return sample, int(sub.height)


def validity(prepared: pl.DataFrame, draws: np.ndarray, h: float) -> dict[str, Any]:
    """Each covariate as an outcome of `win` at h, and the omnibus randomisation p."""
    table = prepared.with_columns(pl.col("party_held_mayor").cast(pl.Float64))
    inside = in_window(table, h)
    n_draws = draws.shape[0]
    b_obs = np.full(len(COVARIATES), np.nan)
    b_draws = np.full((n_draws, len(COVARIATES)), np.nan)
    fits: dict[str, dict[str, float | int]] = {}
    for j, c in enumerate(COVARIATES):
        built = _covariate_sample(inside, c)
        if built is None:
            fits[c] = {"b": _NAN, "se": _NAN, "n_units": 0}
            continue
        sample, n_units = built
        fit = fe_fit(sample)
        b_obs[j] = fit["b"]
        b_draws[:, j] = ri_b(sample, draws)
        fits[c] = {"b": fit["b"], "se": fit["se"], "n_units": n_units}
    p_obs, _, omnibus = omnibus_p(b_obs, b_draws)
    covariates = {c: {**fits[c], "ri_p": float(p_obs[j])} for j, c in enumerate(COVARIATES)}
    out: dict[str, Any] = {
        "covariates": covariates,
        "min_p": _NAN,
        "min_p_covariate": None,
        "omnibus_p": omnibus,
    }
    if np.isfinite(p_obs).any():
        j = int(np.nanargmin(p_obs))
        out["min_p"] = float(p_obs[j])
        out["min_p_covariate"] = COVARIATES[j]
    return out


def decision_0008(prepared: pl.DataFrame, draws: np.ndarray) -> dict[str, Any]:
    """Decision 0008's balance table at each window of the grid up to 10%. Reported only."""
    out = {}
    for label, w in GRID.items():
        if w > 0.10 + 1e-12:
            continue
        b = balance(prepared, draws, w)
        out[label] = {k: b[k] for k in ("races", "units", "omnibus_p", "min_p", "min_p_covariate")}
    return out


# --- Placebo (decision 0017, point 3)


def pre_fail(b: float, ri_p: float) -> int:
    """1 if the pooled pre-window |b| is above the size limit and its randomisation p below 0.05."""
    if not (math.isfinite(b) and math.isfinite(ri_p)):
        return 0
    return int(abs(b) > SIZE_LIMIT and ri_p < PRE_P)


_PLACEBO_KEYS = ("b", "se", "ri_p", "mean", "n_units", "n_races")


def placebo(prepared: pl.DataFrame, draws: np.ndarray, h: float) -> dict[str, Any]:
    """`d_pre` at h, pooled and by cycle.

    Every fit uses the pooled draws matrix: its columns are indexed by the race id `prepare` gave,
    so a cycle's fit reads exactly that cycle's races, with the same signs as the pooled fit.
    """
    pooled = full_fit(prepared, draws, h, "d_pre")
    by_cycle = {}
    for c in CYCLES:
        fit = full_fit(prepared.filter(pl.col("cycle") == c), draws, h, "d_pre")
        by_cycle[c] = {k: fit[k] for k in _PLACEBO_KEYS}
    pre = {k: pooled[k] for k in _PLACEBO_KEYS}
    return {
        "pre": pre,
        "by_cycle": by_cycle,
        "size_limit": SIZE_LIMIT,
        "pre_fail": pre_fail(pre["b"], pre["ri_p"]),
    }


# --- Power (k4): the standard error of the post-window contrast, and nothing else of its fit


def _se_mde(prepared: pl.DataFrame, draws: np.ndarray, h: float) -> tuple[float, float]:
    """Only the SE of the `d_post` fit and its MDE; the rest of the fit is dropped here."""
    se = float(full_fit(prepared, draws, h, "d_post")["se"])
    try:
        return se, float(mde_from_se(se))
    except ValueError:  # a zero or non-finite SE: NaN, so `estimates.finite` is false
        return se if math.isfinite(se) else _NAN, _NAN


def power(prepared: pl.DataFrame, draws: np.ndarray, h: float) -> dict[str, Any]:
    se, mde = _se_mde(prepared, draws, h)
    out: dict[str, Any] = {
        "se": se,
        "mde": mde,
        "smallest_effect": SMALLEST_EFFECT,
        "powered": int(math.isfinite(mde) and mde <= SMALLEST_EFFECT),
        "bounds": dict(BOUNDS),
    }
    for pct in CHECK_PCTS:
        s, m = _se_mde(prepared, draws, pct / 100.0)
        out[f"se_{int(pct)}pct"], out[f"mde_{int(pct)}pct"] = s, m
    out["by_cycle"] = {}
    for c in CYCLES:
        s, m = _se_mde(prepared.filter(pl.col("cycle") == c), draws, h)
        out["by_cycle"][c] = {"se": s, "mde": m}
    return out


# --- Results


def build_results(
    joined: pl.DataFrame, h: float, gap: int = 0, source: str = WINDOW_SOURCE
) -> dict[str, Any]:
    """Everything the step reports, at window `h`. `joined` is from `join_tables`."""
    table, _ = add_outcomes(joined, h)
    prepared = prepare(table)
    draws = sign_draws(n_races(prepared))  # one matrix for every fit of this step
    results: dict[str, Any] = {
        "window": {"h_pct": round(h * 100, 6), "check_pcts": CHECK_PCTS, "source": source},
        "counts": counts(table, h),
        "checks": {"sum_gap": gap},
        "coverage": coverage(joined, h),
        "validity": validity(prepared, draws, h),
        "decision_0008": decision_0008(prepared, draws),
        "placebo": placebo(prepared, draws, h),
        "power": power(prepared, draws, h),
    }
    numbers = {
        "coverage": results["coverage"],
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
    lines = [
        f"Window h = {w['h_pct']:g}%, read from `{w['source']}`; checks at "
        f"{', '.join(f'{x:g}%' for x in w['check_pcts'])}. Cycles B and C, exploration half. "
        f"`estimates.finite` = {results['estimates']['finite']}.",
        "",
        "This idea is post hoc (R-POSTHOC), so nothing on the exploration half is a finding. The "
        "gate writes no post-window estimate of the contrast: only its standard error and MDE.",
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
        "The outcome is mostly zeros. Rows with money above 0 (both sides together):",
        "",
        "| Cycle | Pix post | Tied post | Pix pre | Tied pre |",
        "| --- | --- | --- | --- | --- |",
    ]
    for cycle in CYCLES:
        n = c[cycle]
        lines.append(
            f"| {cycle} | {n['rows_post_pix_above_0']} | {n['rows_post_tied_above_0']} "
            f"| {n['rows_pre_pix_above_0']} | {n['rows_pre_tied_above_0']} |"
        )
    lines += [
        "",
        "## Coverage (k1)",
        "",
        f"- Share of post-window Pix + tied reais on rows with a population: "
        f"{_fmt(cov['reais_share'])}; share of rows: {_fmt(cov['rows_share'])}; rows inside h "
        f"left out for no population: {cov['no_population']}. Sum gap rows: "
        f"{results['checks']['sum_gap']}.",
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
        "## Placebo (k3): Pix minus tied in the pre window, B and C pooled",
        "",
        f"- b {_fmt(pre['b'])} (se {_fmt(pre['se'])}), randomisation p {_fmt(pre['ri_p'])}, "
        f"mean {_fmt(pre['mean'])}, {pre['n_units']} units, {pre['n_races']} races. "
        f"`placebo.pre_fail` = {p['pre_fail']} (1 if |b| > {p['size_limit']} and p < 0.05).",
    ]
    for cycle, fit in p["by_cycle"].items():
        lines.append(
            f"- Cycle {cycle} (reported only): b {_fmt(fit['b'])} (se {_fmt(fit['se'])}), "
            f"randomisation p {_fmt(fit['ri_p'])}, {fit['n_units']} units."
        )
    b = pw["bounds"]
    lines += [
        "",
        "## Power (k4): the post-window contrast's standard error and MDE only",
        "",
        f"- SE {_fmt(pw['se'])}, MDE {_fmt(pw['mde'])} against the smallest effect worth "
        f"knowing {pw['smallest_effect']} (powered = {pw['powered']}). Idea 0038's bounds: "
        f"{b['independent']} (independent) and {b['worst']} (worst).",
        f"- At 5%: SE {_fmt(pw['se_5pct'])}, MDE {_fmt(pw['mde_5pct'])}. At 10%: SE "
        f"{_fmt(pw['se_10pct'])}, MDE {_fmt(pw['mde_10pct'])}.",
        f"- By cycle: B SE {_fmt(pw['by_cycle']['B']['se'])}, "
        f"MDE {_fmt(pw['by_cycle']['B']['mde'])}; "
        f"C SE {_fmt(pw['by_cycle']['C']['se'])}, MDE {_fmt(pw['by_cycle']['C']['mde'])}.",
        "",
        "## Caveats",
        "",
        "- Post hoc (R-POSTHOC): kill rules k1 to k3 are set after seeing (campaign file).",
        "- Declared use of the money is not measured here; only Pix and tied totals are read.",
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

        def reader(manifest: str) -> Callable[[str, list[str]], pl.DataFrame]:
            def read(name: str, columns: list[str]) -> pl.DataFrame:
                local = fetch(_paths(manifest, rf"{name}\.parquet$")[0])
                frame = pl.read_parquet(local, columns=columns)
                local.unlink()
                return frame

            return read

        panel = load_panels(reader("amendments_panel"), half)
        objects = load_objects(reader("amendments_objects"), half)
    joined = join_tables(panel, objects)
    gap = sum_gap(joined)
    results = build_results(joined, h, gap)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
