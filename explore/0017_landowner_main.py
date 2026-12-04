"""The landowner-mayors main run: H1, H2, Northeast cut, CMS and robustness (idea 0017, s3).

Idea 0017 (`research/ideas/0017-landowner-mayors.md`), decisions 0017, 0003 and 0011, campaign
`research/campaigns/0019-landowner-mayors/campaign.md`, step s3; step s4 runs it through
`explore-run`. The design is fixed by the gate (`0017_landowner_gate.py`, loaded, not copied):
triangular kernel, h = 0.135, standard errors clustered by municipality, 2,000 race re-flips
(seed 20261203). The gate's `load_panel`, `prepare`, `sign_draws`, `fit`, `ri_draws` and `ri_p`
are used unchanged. The national exploration half only: every panel file is restricted to it
right after it is read. Reads `landowner_mayor_panel` only (never `sealed/`, never
`agreement_year`).

Estimates (nothing else is computed, referee R7): H1 (log ITR per hectare of the term), the
per-capita check, H2 (the town signs the ITR agreement in the term), the Northeast cut, the CMS
measure, three robustness fits and the 2008 line. Nothing on the exploration half is a finding.
"""

from __future__ import annotations

import argparse
import importlib.util
import math
import os
import sys
import tempfile
from collections.abc import Callable, Sequence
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


gate = _load("landowner_gate_s3", "0017_landowner_gate.py")

H = gate.H
KERNEL = gate.KERNEL
SEED = gate.SEED
DRAWS = gate.DRAWS
MAIN = gate.MAIN
OUTCOMES = ("itr_post", "ln_itr_ha_post", "ln_itr_pc_post", "agree_in_term")
MAIN_COLUMNS = [*gate.READ_COLUMNS, *OUTCOMES]
Z = 1.96
NOTE = "exploration half, not a finding"
FIGURES = ("fig1_h1.png", "fig2_h2.png")
H_LOW, H_HIGH = 0.10, 0.20
BLOCK_KEYS = ("b", "se", "ci_low", "ci_high", "ri_p", "n_races", "n_units", "n_null_y")
SHORT_KEYS = ("b", "se", "ri_p", "n_races")
NE_CELLS = ("1", "0")  # Northeast, then the rest


# --- Reading


def load(read: Callable[[str, list[str]], pl.DataFrame], half: frozenset[str]) -> pl.DataFrame:
    """The five panels with the main run's columns, each restricted to the exploration half."""
    return gate.load_panel(read, half, MAIN_COLUMNS)


# --- One estimate


def block(
    table: pl.DataFrame,
    y: str,
    h: float,
    groups: Sequence[Sequence[Any]],
    draws: np.ndarray | None,
    control: str | None = None,
    cell: str = "election",
) -> dict[str, Any]:
    """b, se, 95% interval, RI p and the counts of the first group of one fit."""
    result = gate.fit(table, y, h, groups, KERNEL, cell, control)
    b, se = float(result["b"][0]), float(result["se"][0])
    out: dict[str, Any] = {
        "b": b,
        "se": se,
        "ci_low": b - Z * se,
        "ci_high": b + Z * se,
        "ri_p": float("nan"),
        "n_races": int(result["n_races"]),
        "n_units": int(result["n_units"]),
        "n_null_y": int(result["n_null_y"]),
    }
    if draws is not None:
        b_draws = gate.ri_draws(table, y, h, groups, draws, (1.0,), KERNEL, cell, control)
        out["ri_p"] = gate.ri_p(b, b_draws)
    return out


def _pick(est: dict[str, Any], keys: Sequence[str]) -> dict[str, Any]:
    return {k: est[k] for k in keys}


def h1_block(table: pl.DataFrame, draws: np.ndarray | None, h: float = H) -> dict[str, Any]:
    """H1: Y = `ln_itr_ha_post`, one control slope per election, one group of 2012-2020."""
    return block(table, "ln_itr_ha_post", h, [list(MAIN)], draws, control="ln_itr_ha_pre")


def pc_block(table: pl.DataFrame, draws: np.ndarray | None) -> dict[str, Any]:
    return block(table, "ln_itr_pc_post", H, [list(MAIN)], draws, control="ln_itr_pc_pre")


# --- H2


def h2_table(table: pl.DataFrame) -> pl.DataFrame:
    """Rows at risk with a known `agree_in_term`, which becomes 0/1 (a float)."""
    rows = table.filter(
        pl.col("at_risk").cast(pl.Boolean).fill_null(False) & pl.col("agree_in_term").is_not_null()
    )
    return rows.with_columns(pl.col("agree_in_term").cast(pl.Float64))


def h2_block(table: pl.DataFrame, draws: np.ndarray | None) -> dict[str, Any]:
    """H2 with no control, and `mean_left`: the unweighted mean of Y over -h < margin < 0."""
    rows = h2_table(table)
    out = block(rows, "agree_in_term", H, [list(MAIN)], draws)
    margin = gate._col(rows, "margin")
    y = gate._col(rows, "agree_in_term")
    left = (margin > -H) & (margin < 0) & np.isfinite(y)
    out["mean_left"] = float(y[left].mean()) if left.any() else float("nan")
    return out


# --- Northeast cut


def northeast_table(table: pl.DataFrame) -> pl.DataFrame:
    """Adds `ne_cell` = "<election>_<northeast 0|1>"; null where `northeast` is null."""
    flag = pl.col("northeast").cast(pl.Float64).cast(pl.Int64).cast(pl.Utf8)
    return table.with_columns(
        pl.when(pl.col("northeast").is_null())
        .then(None)
        .otherwise(pl.col("election").cast(pl.Utf8) + "_" + flag)
        .alias("ne_cell")
    )


def northeast_groups() -> list[list[str]]:
    return [[f"{e}_{flag}" for e in MAIN] for flag in NE_CELLS]


def northeast_draws(table: pl.DataFrame, draws: np.ndarray) -> np.ndarray:
    """The draws of b_ne - b_rest: the model refitted under every re-flip."""
    rows = northeast_table(table)
    return gate.ri_draws(
        rows,
        "ln_itr_ha_post",
        H,
        northeast_groups(),
        draws,
        (1.0, -1.0),
        KERNEL,
        "ne_cell",
        "ln_itr_ha_pre",
    )


def northeast_cut(table: pl.DataFrame, draws: np.ndarray | None) -> dict[str, Any]:
    """H1's model with the Northeast cells and the others as two groups."""
    rows = northeast_table(table)
    result = gate.fit(
        rows, "ln_itr_ha_post", H, northeast_groups(), KERNEL, "ne_cell", "ln_itr_ha_pre"
    )
    b_ne, b_rest = (float(v) for v in result["b"])
    cov = np.asarray(result["cov"], dtype=float)
    var = float(cov[0, 0] + cov[1, 1] - 2 * cov[0, 1])
    diff = b_ne - b_rest
    out: dict[str, Any] = {
        "b_ne": {"b": b_ne, "se": float(result["se"][0])},
        "b_rest": {"b": b_rest, "se": float(result["se"][1])},
        "diff": diff,
        "diff_se": math.sqrt(var) if math.isfinite(var) and var >= 0 else float("nan"),
        "diff_ri_p": float("nan"),
        "n_races": int(result["n_races"]),
        "n_units": int(result["n_units"]),
        "n_null_y": int(result["n_null_y"]),
    }
    if draws is not None:
        out["diff_ri_p"] = gate.ri_p(diff, northeast_draws(table, draws))
    return out


# --- Results


def _finite_inputs(results: dict[str, Any]) -> list[Any]:
    """Every b, se and p of the run, the values `estimates.finite` reads."""
    values: list[Any] = []
    for name in ("h1", "pc", "h2", "cms"):
        est = results[name]
        values += [est["b"], est["se"], est["ri_p"], est["ci_low"], est["ci_high"]]
    ne = results["northeast"]
    values += [ne["b_ne"]["b"], ne["b_ne"]["se"], ne["b_rest"]["b"], ne["b_rest"]["se"]]
    values += [ne["diff"], ne["diff_se"], ne["diff_ri_p"]]
    for est in results["robust"].values():
        values += [est["b"], est["se"], est["ri_p"]]
    values += [results["descriptive"]["e2008"]["b"], results["descriptive"]["e2008"]["se"]]
    return values


def _is_finite(value: Any) -> bool:
    return value is not None and bool(np.isfinite(value))


def build_results(
    panel: pl.DataFrame, draws: np.ndarray
) -> tuple[pl.DataFrame, pl.DataFrame, dict[str, Any]]:
    """The prepared table, the H2 table and every estimate."""
    table = gate.prepare(panel)
    gate._check_draws(table, draws)
    cms = gate.prepare(panel, margin="margin_cms", n_col="n_cms")
    cms_draws = gate.sign_draws(gate.n_races(cms), draws.shape[0], SEED)
    e2008 = gate.prepare(panel, elections=(2008,))
    results: dict[str, Any] = {
        "design": {"h": H, "kernel": KERNEL, "seed": SEED, "draws": int(draws.shape[0])},
        "h1": h1_block(table, draws),
        "pc": pc_block(table, draws),
        "h2": h2_block(table, draws),
        "northeast": northeast_cut(table, draws),
        "cms": h1_block(cms, cms_draws),
        "robust": {
            "h0_10": _pick(h1_block(table, draws, H_LOW), SHORT_KEYS),
            "h0_20": _pick(h1_block(table, draws, H_HIGH), SHORT_KEYS),
            "no_control": _pick(block(table, "ln_itr_ha_post", H, [list(MAIN)], draws), SHORT_KEYS),
        },
        "descriptive": {
            "e2008": _pick(
                block(e2008, "ln_itr_ha_post", H, [[2008]], None, control="ln_itr_ha_pre"),
                ("b", "se", "n_races"),
            )
        },
    }
    results["estimates"] = {"finite": all(_is_finite(v) for v in _finite_inputs(results))}
    return table, h2_table(table), gate._clean(results)


# --- Figures


def binned_means(
    table: pl.DataFrame, y: str, h: float = H
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Centres of the bins h/10 wide inside +-h, the mean of `y` per bin, and the rows per bin."""
    margin = gate._col(table, "margin")
    values = gate._col(table, y)
    keep = np.isfinite(values) & (np.abs(margin) < h)
    edges = np.linspace(-h, h, 21)
    which = np.clip(np.digitize(margin[keep], edges) - 1, 0, 19)
    centres, means, counts = [], [], []
    for i in range(20):
        sel = which == i
        if sel.any():
            centres.append(float((edges[i] + edges[i + 1]) / 2))
            means.append(float(values[keep][sel].mean()))
            counts.append(int(sel.sum()))
    return np.array(centres), np.array(means), np.array(counts)


def side_line(
    table: pl.DataFrame, y: str, side: int, h: float = H
) -> tuple[np.ndarray, np.ndarray] | None:
    """The weighted local linear line of one side of 0 (pooled, no control), or None."""
    margin = gate._col(table, "margin")
    values = gate._col(table, y)
    weight = gate.kernel_weights(margin, h, KERNEL)
    keep = np.isfinite(values) & (weight > 0) & (margin * side > 0)
    if int(keep.sum()) < 3:
        return None
    slope, intercept = np.polyfit(margin[keep], values[keep], 1, w=np.sqrt(weight[keep]))
    xs = np.linspace(0, side * h, 20)
    return xs, intercept + slope * xs


def _figure(table: pl.DataFrame, y: str, label: str, path: Path) -> Path:
    from terrain import style

    plt = style.configure()
    fig, ax = plt.subplots(figsize=style.WIDE)
    x, m, _ = binned_means(table, y)
    ax.plot(x, m, "o", markersize=3, color=style.TEXT)
    for side in (-1, 1):
        line = side_line(table, y, side)
        if line is not None:
            ax.plot(*line, color=style.TEXT, linewidth=1.0)
    ax.axvline(0, color="grey", linewidth=0.7)
    ax.set_xlabel("margin of the landholder finalist")
    ax.set_ylabel(label)
    fig.text(0.99, 0.005, NOTE, ha="right", va="bottom", fontsize=7, style="italic")
    return style.save_png(fig, path)


def write_figures(table: pl.DataFrame, rows_h2: pl.DataFrame, out_dir: Path) -> int:
    """The two PNGs in `out_dir/figures/`; returns how many were written."""
    folder = out_dir / "figures"
    _figure(table, "ln_itr_ha_post", "mean ln ITR per hectare, term", folder / FIGURES[0])
    _figure(rows_h2, "agree_in_term", "share signing the agreement", folder / FIGURES[1])
    return sum((folder / name).exists() for name in FIGURES)


# --- Summary


def _f(value: Any, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def _row(label: str, v: dict[str, Any]) -> str:
    return (
        f"| {label} | {_f(v['b'])} | {_f(v['se'])} | [{_f(v['ci_low'])}, {_f(v['ci_high'])}] "
        f"| {_f(v['ri_p'])} | {v['n_units']} | {v['n_races']} | {v['n_null_y']} |"
    )


def _table(rows: list[tuple[str, dict[str, Any]]]) -> list[str]:
    head = [
        "| Estimate | b | SE | 95% interval | RI p | rows | races | null-Y rows |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    return head + [_row(label, v) for label, v in rows]


def summarize(results: dict[str, Any]) -> str:
    d, ne = results["design"], results["northeast"]
    rob, e08 = results["robust"], results["descriptive"]["e2008"]
    lines = [
        "## Design",
        "",
        f"h = {d['h']}, {d['kernel']} kernel, seed {d['seed']}, {d['draws']} re-flips, standard "
        "errors clustered by municipality (idea 0017, decision 0017; the design of "
        "`0017_landowner_gate.py`). Sample: close mayoral races of 2012, 2016 and 2020 with "
        "exactly one rural finalist (`n_rural` 1), one row per race, national exploration half. "
        f"All numbers finite: {results['estimates']['finite']}.",
        "",
        "## H1 (primary, alpha 0.05)",
        "",
        "Y = log ITR per hectare, mean of e+1 to e+4, control: the same log of year e-1 (one "
        "slope per election). The prediction is b < 0; the test is the two-sided RI p below 0.05.",
        "",
        *_table([("H1", results["h1"])]),
        "",
        "## Per-capita check",
        "",
        *_table([("log ITR per head", results["pc"])]),
        "",
        "## H2: the town signs the ITR agreement in the term",
        "",
        "Y = `agree_in_term` (0/1) on towns at risk, no control. Mean of Y among rows with "
        f"-h < margin < 0: {_f(results['h2']['mean_left'])}.",
        "",
        *_table([("H2", results["h2"])]),
        "",
        "## Northeast cut (the only heterogeneity cut)",
        "",
        "| Group | b | SE |",
        "| --- | --- | --- |",
        f"| Northeast | {_f(ne['b_ne']['b'])} | {_f(ne['b_ne']['se'])} |",
        f"| Others | {_f(ne['b_rest']['b'])} | {_f(ne['b_rest']['se'])} |",
        "",
        f"Difference (Northeast minus others): {_f(ne['diff'])}, SE {_f(ne['diff_se'])}, RI p "
        f"{_f(ne['diff_ri_p'])}; {ne['n_units']} rows, {ne['n_races']} races, "
        f"{ne['n_null_y']} null-Y rows.",
        "",
        "## CMS measure (declared alternative)",
        "",
        "H1 on races with `n_cms` 1, margin = `margin_cms`, its own re-flips.",
        "",
        *_table([("CMS", results["cms"])]),
        "",
        "## Robustness (all reported, none chosen)",
        "",
        "| Fit | b | SE | RI p | races |",
        "| --- | --- | --- | --- | --- |",
    ]
    labels = {"h0_10": "h = 0.10", "h0_20": "h = 0.20", "no_control": "no control, h = 0.135"}
    for key, label in labels.items():
        v = rob[key]
        lines.append(
            f"| {label} | {_f(v['b'])} | {_f(v['se'])} | {_f(v['ri_p'])} | {v['n_races']} |"
        )
    lines += [
        "",
        "## 2008 (descriptive, never pooled)",
        "",
        f"H1's model on the 2008 rows alone: b {_f(e08['b'])}, SE {_f(e08['se'])}, "
        f"{e08['n_races']} races. 2024 has no `itr_post` and is not estimated.",
        "",
        "## Figures",
        "",
        *[f"- [{name}](figures/{name})" for name in FIGURES],
        "",
        "## Caveats",
        "",
        "- Nothing on the exploration half is a finding.",
        "- The 2020 term mean lacks 2022 (an unknown year for every town).",
        "- ITR is reported to the Receita by owners at their own declared land values, so the "
        "outcome is revenue the town receives, not effort alone.",
        "- `agree_in_term` is inferred from the transfer series by a fixed rule.",
    ]
    return "\n".join(lines)


def run(panel: pl.DataFrame, draws: np.ndarray, out_dir: Path) -> tuple[str, dict[str, Any]]:
    """Estimates, the two figures in `out_dir/figures/`, and the summary text."""
    table, rows_h2, results = build_results(panel, draws)
    results["figures"] = {"count": write_figures(table, rows_h2, out_dir)}
    return summarize(results), results


# --- Entry point


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:

        def read(name: str, columns: list[str]) -> pl.DataFrame:
            remote = gate._paths("landowner_mayor_panel", rf"{name}\.parquet$")[0]
            local = Path(tmp) / Path(remote).name
            store.download(remote, local)
            frame = restrict(pl.read_parquet(local, columns=columns), half)
            local.unlink()
            return frame

        panel = load(read, half)
    draws = gate.sign_draws(gate.n_races(gate.prepare(panel)))
    summary, results = run(panel, draws, args.out_dir)
    write_results(args.out_dir, summary, results)


if __name__ == "__main__":
    main()
