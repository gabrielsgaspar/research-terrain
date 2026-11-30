"""The public campaign fund four years later: more FEFC money in the 2020 cohort than in 2016?

Idea 0012 (`research/ideas/0012-incumbency-curse.md`, section "Rivals and a loose end"),
decisions 0017, 0011 and 0003, campaign `research/campaigns/0017-curse-rivals/campaign.md`, step
s5; step s6 runs it through `explore-run`. The estimator is campaign 0014's, loaded and not
copied: `0012_incumbency_main.py` (which loads `0012_incumbency_gate.py` as `main.gate`).
Design fixed: triangular kernel, h = 0.135, standard errors clustered by municipality, one sign
matrix of 2,000 race re-flips (seed 20261122), built over the races of 2016 and 2020 read here.
The national exploration half only: every panel file is restricted to it right after it is read.
Reads `mayor_incumbency_panel` and `mayor_finance_panel` (derived files, never `sealed/`).

Estimates (nothing else is computed, referee R7): F1 (party FEFC money per head, declared
estimate 1), F2 (finalist FEFC money per head, declared estimate 2), F3 (total receipts,
descriptive), the selected versions and two placebos, each as 2020 cohort minus 2016 cohort. Every
estimate was declared after campaign 0014's main run, on the same half. Nothing on the
exploration half is a finding.
"""

from __future__ import annotations

import argparse
import importlib.util
import math
import os
import sys
import tempfile
from collections.abc import Sequence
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


main = _load("incumbency_main_0017_fund", "0012_incumbency_main.py")
gate = main.gate

H = gate.H
KERNEL = gate.KERNEL
SEED = gate.SEED
DRAWS = gate.DRAWS
NOTE = main.NOTE
FIELDS = main.DIFF_FIELDS
INTERVAL = main.INTERVAL

COHORTS = (2016, 2020)
KEYS = ["election", "cd_ibge", "party"]
INCUMBENCY_COLUMNS = [*gate.READ_COLUMNS, "population_e"]
FINANCE_COLUMNS = [
    *KEYS,
    "party_total_next",
    "party_fefc_next",
    "party_has_accounts_next",
    "fin_total_next",
    "fin_fefc_next",
    "fin_has_accounts_next",
]
COVERAGE_COLUMNS = ["year", "candidacies", "with_accounts", "share"]
FIGURES = ("binned_public_fund.png", "fund_jumps.png")
BRIEF = (
    "if winning brings clearly more public campaign money four years later in the 2020 cohort "
    "than in the 2016 cohort, the campaign fund is a live rival to amendments and the paper must "
    "say so; if not, it is weakened but not ruled out, because party money can help incumbents in "
    "ways the accounts do not show."
)
# outcome -> (money column, selected name)
OUTCOMES = {
    "y_fefc_party": "party_fefc_next",
    "y_total_party": "party_total_next",
    "y_fefc_fin": "fin_fefc_next",
    "y_total_fin": "fin_total_next",
}
SELECTED = {
    "sel_fefc_party": "party_fefc_next",
    "sel_fefc_fin": "fin_fefc_next",
}


# --- Reading and joining


def load(read: Any, half: frozenset[str]) -> tuple[pl.DataFrame, int]:
    """The joined panels of 2016 and 2020 and the number of rows that did not join.

    `read(manifest, name, columns)` returns one parquet file. Every file is restricted to the
    exploration half right after it is read, so rows outside it never reach the join. Rows of one
    panel with no partner in the other are counted (both sides) and leave the table.
    """
    parts = []
    unjoined = 0
    for election in COHORTS:
        inc = restrict(
            read("mayor_incumbency_panel", f"panel_{election}", list(INCUMBENCY_COLUMNS)), half
        )
        fin = restrict(
            read("mayor_finance_panel", f"panel_{election}", list(FINANCE_COLUMNS)), half
        )
        cast = [pl.col("cd_ibge").cast(pl.Utf8), pl.col("election").cast(pl.Int64)]
        inc, fin = inc.with_columns(*cast), fin.with_columns(*cast)
        if fin.select(KEYS).unique().height != fin.height:
            raise ValueError(f"mayor_finance_panel {election}: a race row is not unique")
        joined = inc.join(fin.with_columns(pl.lit(True).alias("_joined")), on=KEYS, how="left")
        unjoined += int(joined.get_column("_joined").is_null().sum())
        unjoined += fin.join(inc.select(KEYS), on=KEYS, how="anti").height
        parts.append(joined.filter(pl.col("_joined").is_not_null()).drop("_joined"))
    return pl.concat(parts, how="vertical_relaxed"), unjoined


def coverage_fields(frame: pl.DataFrame) -> dict[str, float]:
    """`coverage` (the smaller `share` of 2020 and 2024), `coverage_2020`, `coverage_2024`."""
    shares = {}
    for year in (2020, 2024):
        rows = frame.filter(pl.col("year") == year)
        if rows.height != 1:
            raise ValueError(f"coverage.parquet needs exactly one row for {year}")
        shares[year] = float(rows["share"][0])
    return {
        "coverage": min(shares.values()),
        "coverage_2020": shares[2020],
        "coverage_2024": shares[2024],
    }


# --- Outcomes


def _per_head(money: str, valid: pl.Expr, fill: bool) -> pl.Expr:
    """ln(1 + money / P); null where P is null or 0, and (if not `fill`) where money is null."""
    col = pl.col(money).cast(pl.Float64)
    col = col.fill_null(0.0) if fill else col
    return pl.when(valid).then((col / pl.col("population_e").cast(pl.Float64)).log1p())


def add_outcomes(table: pl.DataFrame) -> pl.DataFrame:
    """The four main outcomes (0 where the money is null), the two selected ones, the placebo."""
    pop = pl.col("population_e")
    valid = pop.is_not_null() & (pop != 0)
    exprs = [_per_head(m, valid, True).alias(y) for y, m in OUTCOMES.items()]
    exprs += [_per_head(m, valid, False).alias(y) for y, m in SELECTED.items()]
    exprs.append(pl.col("party_held_mayor_lag").cast(pl.Float64).alias("placebo_lag"))
    return table.with_columns(exprs)


# --- Estimates


def holm(p_values: Sequence[float]) -> list[float]:
    """Holm-adjusted p's: the smallest x m, the next x (m - 1), ..., each capped at 1, never down.

    Any non-finite p makes every adjusted p NaN.
    """
    if not all(math.isfinite(p) for p in p_values):
        return [float("nan")] * len(p_values)
    m = len(p_values)
    order = sorted(range(m), key=lambda i: p_values[i])
    adjusted = [0.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * p_values[i]))
        adjusted[i] = running
    return adjusted


def contrast(table: pl.DataFrame, y: str, draws: np.ndarray) -> dict[str, Any]:
    """2020 minus 2016 for `y`: the fields, and the two cohort b's."""
    est = main.estimate(table, y, [[2016], [2020]], (-1.0, 1.0), draws=draws)
    return {
        **main._fields(est, FIELDS),
        "b_2016": est["bs"][0],
        "b_2020": est["bs"][1],
    }


def cohort_intervals(table: pl.DataFrame, y: str) -> dict[str, Any]:
    """Each cohort's own b with its interval, from the same one fit (for figure 2)."""
    out = {}
    for e, weights in zip(COHORTS, ((1.0, 0.0), (0.0, 1.0)), strict=True):
        est = main.estimate(table, y, [[2016], [2020]], weights)
        out[f"e{e}"] = main._fields(est, INTERVAL)
    return out


def _count_block(table: pl.DataFrame, election: int) -> dict[str, int]:
    rows = table.filter(pl.col("election") == election)
    rows = rows.filter(pl.Series(np.abs(gate._col(rows, "margin")) < H))

    def n(expr: pl.Expr) -> int:
        return int(rows.select(expr.fill_null(False).sum()).item())

    return {
        "rows_h": int(rows.height),
        "party_ran": n(pl.col("party_total_next").is_not_null()),
        "finalist_ran": n(pl.col("fin_total_next").is_not_null()),
        "party_accounts": n(pl.col("party_has_accounts_next")),
        "finalist_accounts": n(pl.col("fin_has_accounts_next")),
    }


def build_results(
    table: pl.DataFrame,
    coverage: pl.DataFrame,
    rows_unjoined: int,
    draws: np.ndarray,
) -> tuple[pl.DataFrame, dict[str, Any]]:
    """The prepared table and every estimate. `estimates.finite` is true if all are finite."""
    table = add_outcomes(gate.prepare(table))
    gate._check_draws(table, draws)
    eligible = main.eligible_rows(table)
    f1 = contrast(table, "y_fefc_party", draws)
    f2 = contrast(eligible, "y_fefc_fin", draws)
    holm_1, holm_2 = holm([f1["ri_p"], f2["ri_p"]])
    results: dict[str, Any] = {
        "design": {"h": H, "kernel": KERNEL, "seed": SEED, "draws": int(draws.shape[0])},
        "finance": coverage_fields(coverage),
        "f1": f1,
        "f2": f2,
        "f3": {
            "party": contrast(table, "y_total_party", draws),
            "finalist": contrast(eligible, "y_total_fin", draws),
        },
        "selected": {
            "f1": contrast(table, "sel_fefc_party", draws),
            "f2": contrast(eligible, "sel_fefc_fin", draws),
        },
        "placebo": {
            "ln_pop": contrast(table, "ln_pop", draws),
            "party_held_mayor_lag": contrast(table, "placebo_lag", draws),
        },
        "declared": {
            "f1": {"b": f1["b"], "ri_p": f1["ri_p"], "holm_p": holm_1},
            "f2": {"b": f2["b"], "ri_p": f2["ri_p"], "holm_p": holm_2},
        },
        "reading": {"clearly_more": bool(f1["b"] > 0 and holm_1 < 0.05)},
        "counts": {
            "rows_unjoined": int(rows_unjoined),
            "null_population": int(
                table.select(
                    (pl.col("population_e").is_null() | (pl.col("population_e") == 0)).sum()
                ).item()
            ),
            **{f"e{e}": _count_block(table, e) for e in COHORTS},
        },
        "cohorts": {
            "f1": cohort_intervals(table, "y_fefc_party"),
            "f2": cohort_intervals(eligible, "y_fefc_fin"),
            "f3_party": cohort_intervals(table, "y_total_party"),
            "f3_finalist": cohort_intervals(eligible, "y_total_fin"),
        },
    }
    results["estimates"] = {"finite": bool(gate._all_finite(results))}
    return table, gate._clean(results)


# --- Figures


def binned_means(
    table: pl.DataFrame, election: int, y: str = "y_fefc_party", h: float = H
) -> tuple[np.ndarray, np.ndarray]:
    """Centres of the bins h/10 wide inside +-h, and the mean of `y` in each bin."""
    rows = table.filter(pl.col("election") == election)
    margin = gate._col(rows, "margin")
    values = gate._col(rows, y)
    keep = np.isfinite(values) & (np.abs(margin) < h)
    edges = np.linspace(-h, h, 21)
    which = np.clip(np.digitize(margin[keep], edges) - 1, 0, 19)
    centres, means = [], []
    for i in range(20):
        sel = which == i
        if sel.any():
            centres.append(float((edges[i] + edges[i + 1]) / 2))
            means.append(float(values[keep][sel].mean()))
    return np.array(centres), np.array(means)


def _figure_binned(table: pl.DataFrame, path: Path) -> Path:
    from terrain import style

    plt = style.configure()
    fig, axes = plt.subplots(1, 2, figsize=(style.WIDE[0], 3.0), sharey=True)
    for ax, e in zip(axes, COHORTS, strict=True):
        x, m = binned_means(table, e)
        ax.plot(x, m, "o", markersize=3, color=style.TEXT)
        ax.axvline(0, color="grey", linewidth=0.7)
        ax.set_title(f"{e} cohort (money in {e + 4})")
        ax.set_xlabel("margin")
    axes[0].set_ylabel("mean ln(1 + party FEFC per head)")
    main._note(fig)
    return style.save_png(fig, path)


def write_figures(table: pl.DataFrame, results: dict[str, Any], out_dir: Path) -> int:
    """The two PNGs in `out_dir/figures/`; returns how many exist."""
    folder = out_dir / "figures"
    _figure_binned(table, folder / FIGURES[0])
    names = ["f1", "f2", "f3_party", "f3_finalist"]
    series = {
        str(e): main._triples({k: results["cohorts"][k][f"e{e}"] for k in names}, names)
        for e in COHORTS
    }
    main._figure_intervals(
        folder / FIGURES[1],
        ["F1 party FEFC", "F2 finalist FEFC", "F3 party total", "F3 finalist total"],
        series,
        "jump in ln(1 + money per head) (b)",
    )
    return sum((folder / name).exists() for name in FIGURES)


# --- Summary


def _f(value: Any, digits: int = 3) -> str:
    return main._f(value, digits)


def _row(name: str, v: dict[str, Any]) -> str:
    return (
        f"| {name} | {_f(v['b'])} | {_f(v['se'])} | [{_f(v['ci_low'])}, {_f(v['ci_high'])}] "
        f"| {_f(v['p_cluster'])} | {_f(v['ri_p'])} | {_f(v['b_2016'])} | {_f(v['b_2020'])} "
        f"| {v['n_units']} | {v['n_races']} | {v['n_null_y']} |"
    )


HEADER = (
    "| Estimate | b (2020 - 2016) | SE | 95% interval | clustered p | RI p | b 2016 | b 2020 "
    "| rows | races | null-Y rows |",
    "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
)


def _table(rows: dict[str, dict[str, Any]]) -> list[str]:
    return [*HEADER, *[_row(name, v) for name, v in rows.items()], ""]


def summarize(results: dict[str, Any]) -> str:
    d, fin, dec = results["design"], results["finance"], results["declared"]
    c = results["counts"]
    held = results["reading"]["clearly_more"]
    reading = (
        "CLEARLY MORE: F1's b is above 0 and its Holm p is below 0.05, so on the exploration half "
        "the campaign fund is a live rival to amendments and the paper must say so."
        if held
        else "NOT CLEARLY MORE: F1's b is not above 0 with a Holm p below 0.05, so the campaign "
        "fund is weakened as a rival but not ruled out."
    )
    lines = [
        f"Design: h = {d['h']}, {d['kernel']} kernel, seed {d['seed']}, {d['draws']} re-flips "
        "from one sign matrix over the races of 2016 and 2020, standard errors clustered by "
        "municipality (idea 0012, decisions 0017, 0011 and 0003, campaign 0017 step s5). The "
        "estimator is campaign 0014's, loaded from `0012_incumbency_main.py`. **Every estimate "
        "here was declared after campaign 0014's main run "
        "(`research/explore-runs/0012/45252259366.md`), on the same exploration half.** The "
        f"outcome is ln(1 + money per head) at e+4 (2020 and 2024). All numbers finite: "
        f"{results['estimates']['finite']}.",
        "",
        "## Coverage of the accounts",
        "",
        f"Share of candidacies with accounts: 2020 {_f(fin['coverage_2020'], 4)}, 2024 "
        f"{_f(fin['coverage_2024'], 4)}; the smaller, {_f(fin['coverage'], 4)}, is "
        "`finance.coverage`.",
        "",
        "## Declared estimates (RI p's, Holm over the two)",
        "",
        "| Estimate | b | RI p | Holm p |",
        "| --- | --- | --- | --- |",
        f"| F1 party FEFC money | {_f(dec['f1']['b'])} | {_f(dec['f1']['ri_p'])} "
        f"| {_f(dec['f1']['holm_p'])} |",
        f"| F2 finalist FEFC money (eligible rows) | {_f(dec['f2']['b'])} "
        f"| {_f(dec['f2']['ri_p'])} | {_f(dec['f2']['holm_p'])} |",
        "",
        "Everything below these two rows is descriptive.",
        "",
        "## Reading (declared before the run)",
        "",
        f'Gabriel\'s brief: "{BRIEF}"',
        "",
        "Applied: 'clearly more' means F1's b is above 0 and its Holm p is below 0.05. "
        f"{reading} Nothing else changes.",
        "",
        "## F1 and F2",
        "",
        *_table(
            {"F1 party FEFC": results["f1"], "F2 finalist FEFC (eligible rows)": results["f2"]}
        ),
        "## F3: total receipts (descriptive)",
        "",
        *_table(
            {
                "party total": results["f3"]["party"],
                "finalist total (eligible rows)": results["f3"]["finalist"],
            }
        ),
        "## Selected: only those who ran at e+4 (descriptive)",
        "",
        "Conditioning on running at e+4 is not randomised, so these are descriptive.",
        "",
        *_table(
            {
                "F1 selected": results["selected"]["f1"],
                "F2 selected (eligible rows)": results["selected"]["f2"],
            }
        ),
        "## Placebos (descriptive)",
        "",
        *_table({k: v for k, v in results["placebo"].items()}),
        "## Counts",
        "",
        f"Rows that did not join: {c['rows_unjoined']} (they leave every fit). Rows with null or "
        f"zero population: {c['null_population']} (their Y is null and counted as null-Y rows).",
        "",
        "| Cohort | rows within h of 0 | party ran | finalist ran | party accounts "
        "| finalist accounts |",
        "| --- | --- | --- | --- | --- | --- |",
        *[
            f"| {e} | {c[f'e{e}']['rows_h']} | {c[f'e{e}']['party_ran']} "
            f"| {c[f'e{e}']['finalist_ran']} | {c[f'e{e}']['party_accounts']} "
            f"| {c[f'e{e}']['finalist_accounts']} |"
            for e in COHORTS
        ],
        "",
        "## Figures",
        "",
        *[f"- [{name}](figures/{name})" for name in FIGURES],
        "",
        f'Binned means and estimates only; each figure carries the note "{NOTE}".',
        "",
        "## Caveats",
        "",
        "- Money is in nominal reais, not deflated.",
        "- FEFC money reaches a candidacy through the party, so the accounts show only part of "
        "what a party can do for a candidate.",
        "- The 2016 cohort's outcome (2020) was the pandemic election and the first with the "
        "fund; the 2020 cohort's (2024) had a much larger one.",
        "- Federations of 2024 count as one party.",
        "- Nothing on the exploration half is a finding.",
    ]
    return "\n".join(lines)


def run(
    table: pl.DataFrame,
    coverage: pl.DataFrame,
    rows_unjoined: int,
    draws: np.ndarray,
    out_dir: Path,
) -> tuple[str, dict[str, Any]]:
    """Estimates, the two figures in `out_dir/figures/`, and the summary text."""
    prepared, results = build_results(table, coverage, rows_unjoined, draws)
    results["figures"] = {"count": write_figures(prepared, results, out_dir)}
    return summarize(results), results


# --- Entry point


def entry() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:

        def read(manifest: str, name: str, columns: list[str]) -> pl.DataFrame:
            remote = gate._paths(manifest, rf"{name}\.parquet$")[0]
            local = Path(tmp) / f"{manifest}_{Path(remote).name}"
            store.download(remote, local)
            frame = pl.read_parquet(local, columns=columns)
            local.unlink()
            return frame

        table, rows_unjoined = load(read, half)
        coverage = read("mayor_finance_panel", "coverage", COVERAGE_COLUMNS)
    draws = gate.sign_draws(gate.n_races(table))
    summary, results = run(table, coverage, rows_unjoined, draws, args.out_dir)
    write_results(args.out_dir, summary, results)


if __name__ == "__main__":
    entry()
