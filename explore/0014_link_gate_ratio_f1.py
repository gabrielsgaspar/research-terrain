"""Fork fK of campaign 0016: the budget-power link gate with high defined by R = S / P (idea 0014).

Idea 0014 (`research/ideas/0014-seat-holders-and-incumbency.md`), decisions 0015 (forks), 0017
(validity by the estimator) and 0001 (split sample), campaign `research/campaigns/0016-budget-power-
link/campaign.md`, fork f1 at step s2 (parent run 46432676397). The national exploration half only:
every panel file is restricted to it right after it is read, before anything else.

It repeats `explore/0014_link_gate.py` with one change: a joined row is high when R = S / P is at
or above the median of R over joined rows inside h (2016 and 2020 pooled), not when S is at or
above the median of S. R = 0 where P is 0 or null. The parent is loaded with importlib and every
function and constant (h, kernel, seed, draws, covariates, placebos, power formula) is the parent's.

It reads no column measured at e+4 and no post-window money: the parent's `MAYOR_COLUMNS` and
`AMEND_COLUMNS` are the only columns taken. A fork result is never a finding (decision 0015).
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.storage import GCSStore

_REPO = Path(__file__).resolve().parents[1]


def _load(name: str, file: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, _REPO / "explore" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


link = _load("link_gate_ratio_parent", "0014_link_gate.py")
gate12 = link.gate12

H = link.H
KERNEL = link.KERNEL
SEED = link.SEED
DRAWS = link.DRAWS
ELECTIONS = link.ELECTIONS
MAYOR_COLUMNS = link.MAYOR_COLUMNS
AMEND_COLUMNS = link.AMEND_COLUMNS
FORK = "fK"
PARENT_RUN = "46432676397"
# The parent's ten bins, plus one open bin for R above 1 (eleven in all).
R_BIN_EDGES = [*link.BIN_EDGES, float("inf")]
REQUIRED = (*link.REQUIRED, "measure.median_r", "measure.tercile_cuts_r")


# --- The measure R


def add_r(table: pl.DataFrame) -> tuple[pl.DataFrame, dict[str, int]]:
    """Adds `R` = S / P on joined rows (0 where P is null or 0, or S is null); null elsewhere.

    Also returns, per election, the joined rows where R was set to 0 for that reason.
    """
    s, p = pl.col("S").cast(pl.Float64), pl.col("P").cast(pl.Float64)
    usable = s.is_not_null() & p.is_not_null() & (p > 0)
    ratio = pl.when(pl.col("joined")).then(pl.when(usable).then(s / p).otherwise(0.0))
    out = table.with_columns(ratio.otherwise(None).alias("R"))
    zero = out.filter(pl.col("joined") & ~usable)
    counts = {f"e{e}": int(zero.filter(pl.col("election") == e).height) for e in ELECTIONS}
    return out, counts


def r_cuts(table: pl.DataFrame) -> tuple[float, list[float]]:
    """The median and the 1/3 and 2/3 quantiles of R over joined rows inside h, years pooled."""
    r = gate12._col(link.joined_inside(table), "R")
    if r.size == 0:
        raise gate12.GateError("no joined row inside the bandwidth: no median of R")
    return float(np.median(r)), [float(q) for q in np.quantile(r, [1 / 3, 2 / 3])]


def add_cells_r(table: pl.DataFrame, median_r: float) -> pl.DataFrame:
    """`high` (1 if R >= `median_r`) and `cell`, by the parent's `add_cells` with R as S.

    The parent's function runs on a copy where column S holds R; only `high` and `cell` are
    taken back, so the real S is untouched.
    """
    swapped = link.add_cells(table.with_columns(pl.col("R").alias("S")), median_r)
    return table.with_columns(swapped["high"], swapped["cell"])


def r_bins(values: np.ndarray) -> list[int]:
    """Counts in the parent's ten bins (left-closed, the tenth closed at 1) and R above 1."""
    edges = link.BIN_EDGES
    out = []
    for i in range(len(edges) - 1):
        last = i == len(edges) - 2
        upper = values <= edges[i + 1] if last else values < edges[i + 1]
        out.append(int(np.sum((values >= edges[i]) & upper)))
    out.append(int(np.sum(values > edges[-1])))
    return out


def _corr(a: np.ndarray, b: np.ndarray) -> float:
    ok = np.isfinite(a) & np.isfinite(b)
    a, b = a[ok], b[ok]
    if a.size < 2 or np.std(a) == 0 or np.std(b) == 0:
        return float("nan")
    return float(np.corrcoef(a, b)[0, 1])


def measure_r(
    table: pl.DataFrame,
    median_r: float,
    cuts_r: list[float],
    r_p_zero: dict[str, int],
) -> dict[str, Any]:
    """The R keys of `measure`: the cuts, the zero-P counts, means, bins and correlations."""
    rows = link.joined_inside(table)
    out: dict[str, Any] = {
        "median_r": median_r,
        "tercile_cuts_r": cuts_r,
        "r_p_zero": dict(r_p_zero),
        "r_bins_edges": R_BIN_EDGES[:-1] + ["inf"],
        "r_mean": {},
        "r_bins": {},
        "corr_rs": {},
        "corr_rp": {},
    }
    for e in ELECTIONS:
        sub = rows.filter(pl.col("election") == e)
        r, s, p = (gate12._col(sub, c) for c in ("R", "S", "P"))
        out["r_mean"][f"e{e}"] = float(r.mean()) if r.size else float("nan")
        out["r_bins"][f"e{e}"] = r_bins(r)
        out["corr_rs"][f"e{e}"] = _corr(r, s)
        out["corr_rp"][f"e{e}"] = _corr(r, p)
    return out


# --- Results


def build_results(
    mayor: pl.DataFrame, amend: pl.DataFrame, draws: np.ndarray | None = None
) -> tuple[pl.DataFrame, dict[str, Any]]:
    """The prepared table and every number, with high defined by R. Raises `GateError`."""
    table, join_counts = link.join(mayor, link.party_cells(amend))
    table = gate12.prepare(table)
    if draws is None:
        draws = gate12.sign_draws(gate12.n_races(table))
    gate12._check_draws(table, draws)
    table, r_p_zero = add_r(table)
    median_s, cuts_s = link.measure_cuts(table)
    median_r, cuts_r = r_cuts(table)
    table = link.with_pre_money_pc(add_cells_r(table, median_r))
    placebo, stand_in_draws = link.placebo_at(table, draws)
    measure = link.measure_at(table, median_s, cuts_s)
    measure.update(measure_r(table, median_r, cuts_r, r_p_zero))
    results: dict[str, Any] = {
        "design": {
            "h": H,
            "kernel": KERNEL,
            "seed": SEED,
            "draws": int(draws.shape[0]),
            "estimator": link.ESTIMATOR,
        },
        "counts": {
            **join_counts,
            **link.cell_counts(table),
            **link.election_counts(table),
        },
        "measure": measure,
        "balance": link.balance_at(table, draws),
        "placebo": placebo,
        "power": link.power_at(table, stand_in_draws),
    }
    finite = all(gate12._all_finite(results[k]) for k in ("measure", "balance", "placebo", "power"))
    results["estimates"] = {"finite": finite}
    results["fork"] = FORK
    results["parent_run"] = PARENT_RUN
    results = gate12._clean(results)
    for field in REQUIRED:
        value = gate12._get(results, field)
        if value is None or (isinstance(value, list) and None in value):
            raise gate12.GateError(f"kill-rule field {field} is not a finite number")
    return table, results


# --- Summary


def summarize(results: dict[str, Any]) -> str:
    f = link._f
    m, c = results["measure"], results["counts"]
    lines = [
        f"Fork {FORK} of campaign 0016: high is defined by S / P, not S",
        "",
        f"Parent run {results['parent_run']} (step s2). Only the measure that defines high and low "
        "differs; the data, join, h, kernel, seed, draws, covariates, placebos and power formula "
        "are the parent's.",
        "",
        "## The measure R = S / P, joined rows inside h",
        "",
        f"Median of R (2016 and 2020 pooled): {f(m['median_r'], 4)}. Terciles cut at "
        f"{f(m['tercile_cuts_r'][0], 4)} and {f(m['tercile_cuts_r'][1], 4)}. High means R at or "
        "above the median. R = 0 where P is 0 or null.",
        "",
        f"Bins (left-closed, the tenth closed at 1, the eleventh above 1): edges "
        f"{m['bin_edges']} and one open bin above 1.",
        "",
        "| Election | R = 0 for P 0 or null | mean of R | counts in the eleven bins | "
        "corr(R, S) | corr(R, P) |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for e in ELECTIONS:
        k = f"e{e}"
        lines.append(
            f"| {e} | {m['r_p_zero'][k]} | {f(m['r_mean'][k])} | {m['r_bins'][k]} "
            f"| {f(m['corr_rs'][k])} | {f(m['corr_rp'][k])} |"
        )
    lines += [
        "",
        f"For reference, the parent's S: median {f(m['median_s'], 4)}, terciles "
        f"{f(m['tercile_cuts'][0], 4)} and {f(m['tercile_cuts'][1], 4)}.",
        "",
        "| Election | variable | counts in the ten bins | mean |",
        "| --- | --- | --- | --- |",
    ]
    for e in ELECTIONS:
        k = f"e{e}"
        lines.append(f"| {e} | S | {m['s_bins'][k]} | {f(m['s_mean'][k])} |")
        lines.append(f"| {e} | P | {m['p_bins'][k]} | {f(m['p_mean'][k])} |")
    lines += [
        "",
        "## The join",
        "",
        f"Party cells of the amendment panel found in the incumbency panel: {c['join_found']} of "
        f"{c['join_cells']} (rate {f(c['join_rate'])}).",
        "",
        "## Races and rows per cell inside h (cells defined by R)",
        "",
        "| Cell | races | rows |",
        "| --- | --- | --- |",
    ]
    for name in link.CELL_NAMES.values():
        lines.append(f"| {name} | {c['cell_races'][name]} | {c['cell_rows'][name]} |")
    bal, plc, pw = results["balance"], results["placebo"], results["power"]
    lines += [
        "",
        f"Smallest cell: {c['min_cell_races']} races.",
        "",
        "## Balance (L1 contrast, high minus low)",
        "",
        "| Covariate | b | SE | randomisation p | rows | races |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for name, v in bal["covariates"].items():
        lines.append(
            f"| {name} | {f(v['b'])} | {f(v['se'])} | {f(v['ri_p'])} "
            f"| {v['n_units']} | {v['n_races']} |"
        )
    lines += [
        "",
        f"Omnibus p {f(bal['omnibus_p'])}; smallest p {f(bal['min_p'])} "
        f"({bal['min_p_covariate']}).",
        "",
        "## Placebos",
        "",
        "| Variable | b | SE | randomisation p | SD | bound (0.25 SD) | fail | rows | races |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for name in link.PLACEBOS:
        v = plc[name]
        lines.append(
            f"| {name} | {f(v['b'])} | {f(v['se'])} | {f(v['ri_p'])} | {f(v['sd'])} "
            f"| {f(v['bound'])} | {v['fail_one']} | {v['n_units']} | {v['n_races']} |"
        )
    lines += [
        "",
        f"placebo.fail = {plc['fail']}.",
        "",
        "## Power",
        "",
        f"SD of the contrast over the re-flip draws {f(pw['sd_link'])}; MDE = 2.80 x SD x "
        f"sqrt(0.25 / p(1 - p)) = {f(pw['mde_link'])}. The MDE uses `party_held_mayor_lag` as a "
        f"stand-in (mean {f(pw['mean_stand_in'])}), scaled to any 0/1 outcome; the real "
        "outcome is not read here.",
        "",
        "## Caveats",
        "",
        "- R is not randomised.",
        "- The idea was formed after campaign 0014's main run, on the same exploration half.",
        "- A balance test that passes is not proof of balance.",
        "- A fork result is never a finding (decision 0015).",
        "- Nothing on the exploration half is a finding.",
        f"- All numbers finite: {results['estimates']['finite']}.",
    ]
    return "\n".join(lines)


# --- Entry point


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:

        def reader(manifest: str) -> Callable[[str, list[str]], pl.DataFrame]:
            def read(name: str, columns: list[str]) -> pl.DataFrame:
                remote = gate12._paths(manifest, rf"{name}\.parquet$")[0]
                local = Path(tmp) / Path(remote).name
                store.download(remote, local)
                frame = restrict(pl.read_parquet(local, columns=columns), half)
                local.unlink()
                return frame

            return read

        mayor = link.load_mayor(reader("mayor_incumbency_panel"), half)
        amend = link.load_amendments(reader("amendments_panel"), half)
    _, results = build_results(mayor, amend)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
