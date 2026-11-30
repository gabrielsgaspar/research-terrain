"""Fork f1 of campaign 0017 (step s7): race type (R1) with the finalist's own win at e+4.

Idea 0012 (`research/ideas/0012-incumbency-curse.md`), decisions 0015 and 0017, campaign
`research/campaigns/0017-curse-rivals/campaign.md`, fork `forks/f1.md`. It re-runs the parent's R1
(`0012_curse_rivals.py`, loaded and not copied) with one change: Y = `finalist_wins_next` on the
rows with `finalist_eligible` true, instead of `party_wins_next` on all rows. R0 (the reproduction
of H1, under `checks`) is the parent's, unchanged. Race type is set on all rows before the
eligible filter. Same design: triangular kernel, h = 0.135, clustering by municipality, one sign
matrix of 2,000 race re-flips (seed 20261122). National exploration half only: each panel file is
restricted right after it is read. Reads `mayor_incumbency_panel` only (never `sealed/`) and one
number of campaign 0014's run record. Declared after campaign 0014's main run and after step
s2's run, on the same half: further analysis of data already seen, not a finding.
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import sys
import tempfile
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


rivals = _load("curse_rivals_0017_f1", "0012_curse_rivals.py")
main = rivals.main
gate = rivals.gate

H = rivals.H
KERNEL = rivals.KERNEL
SEED = rivals.SEED
DRAWS = rivals.DRAWS
PRE = rivals.PRE
POST = rivals.POST
ELECTIONS = rivals.ELECTIONS
RECORD = rivals.RECORD
R1_TYPES = rivals.R1_TYPES
FIELDS = rivals.FIELDS
INTERVAL = rivals.INTERVAL
Y = "finalist_wins_next"
FIGURE = "finalist_effect_by_election_and_type.png"
WEIGHTS = {
    "diff": (1.0, -1.0, -1.0, 1.0),
    "open": (-1.0, 1.0, 0.0, 0.0),
    "sitting": (0.0, 0.0, -1.0, 1.0),
}

# The parent's R1 (party outcome), from the record of run 46453391050
# (`research/explore-runs/0012/46453391050.json`, keys `r1.*`); a test checks these against it.
PARENT_RUN = "46453391050"
PARENT_R1 = {
    "diff": {
        "b": -0.07623881728521882,
        "se": 0.08696762630886098,
        "ri_p": 0.4002998500749625,
    },
    "open": {
        "b": 0.25347236502198783,
        "se": 0.056239382385766035,
        "ri_p": 0.0004997501249375312,
    },
    "sitting": {
        "b": 0.17723354773676903,
        "se": 0.06533170857301492,
        "ri_p": 0.00849575212393803,
    },
    "share_of_swing": -0.005050236436568489,
}


# --- Reading


def load(read: Any, half: frozenset[str]) -> pl.DataFrame:
    """The five panels with the parent's columns, each restricted to the exploration half."""
    return rivals.load(read, half)


# --- R1f


def typed_rows(table: pl.DataFrame) -> tuple[pl.DataFrame, pl.DataFrame]:
    """`(typed, rows)`: race type and cell on all rows, then only the eligible rows.

    The type is set before the filter, so a sitting-mayor race keeps its type with one row left.
    """
    typed = rivals.add_cell(table, rivals.race_type_expr())
    return typed, main.eligible_rows(typed)


def fit_types(rows: pl.DataFrame, draws: np.ndarray) -> dict[str, Any]:
    """One four-group fit on `cell`, Y = `finalist_wins_next`: `diff`, `open`, `sitting`, b's."""
    groups = rivals.pre_post_groups(R1_TYPES)
    out: dict[str, Any] = {}
    fit_b: list[float] = []
    for name, weights in WEIGHTS.items():
        est = main.estimate(rows, Y, groups, weights, cell="cell", draws=draws)
        out[name] = main._fields(est, FIELDS)
        fit_b = est["bs"]
    names = [f"{k}_{t}" for t in R1_TYPES for k in ("pre", "post")]
    out["b"] = dict(zip(names, fit_b, strict=True))
    return out


def row_counts(rows: pl.DataFrame, h: float | None = None) -> dict[str, dict[str, int]]:
    """Eligible rows of each type and `null` by election; with `h`, only |margin| < h."""
    if h is not None:
        rows = rows.filter(pl.col("margin").cast(pl.Float64).abs() < h)
    out: dict[str, dict[str, int]] = {}
    for e in ELECTIONS:
        sub = rows.filter(pl.col("election") == e)
        row = {t: int(sub.filter(pl.col("type") == t).height) for t in R1_TYPES}
        row["null"] = int(sub.filter(pl.col("type").is_null()).height)
        out[f"e{e}"] = row
    return out


def by_election_and_type(rows: pl.DataFrame) -> dict[str, Any]:
    """Each election 2004-2020 x type as its own group (no RI), for the figure."""
    out: dict[str, Any] = {}
    for e in ELECTIONS:
        out[f"e{e}"] = {}
        for t in R1_TYPES:
            est = main.estimate(rows, Y, [[f"{e}_{t}"]], (1.0,), cell="cell")
            out[f"e{e}"][t] = {**main._fields(est, INTERVAL), "n_units": est["n_units"]}
    return out


def r1f_estimates(table: pl.DataFrame, draws: np.ndarray) -> dict[str, Any]:
    """The fit, the counts and the mix."""
    typed, rows = typed_rows(table)
    all_races = rivals.race_frame(typed)
    eligible_races = rivals.race_frame(rows)
    fits = fit_types(rows, draws)
    pre = rivals.shares(all_races, R1_TYPES, PRE)
    post = rivals.shares(all_races, R1_TYPES, POST)
    b_pre = {t: fits["b"][f"pre_{t}"] for t in R1_TYPES}
    shift = rivals.mix_shift(pre, post, b_pre)
    swing_b = main.h1_difference(rows, Y, draws)["b"]
    return {
        **fits,
        "null_races": int(all_races.filter(pl.col("type").is_null()).height),
        "counts": {
            "races": rivals.type_counts(eligible_races, R1_TYPES),
            "rows": row_counts(rows),
        },
        "counts_h": {
            "races": rivals.type_counts(eligible_races, R1_TYPES, H),
            "rows": row_counts(rows, H),
        },
        "mix": {
            "share_pre": pre,
            "share_post": post,
            "shift": shift,
            "swing_b": swing_b,
            "share_of_swing": rivals.share_of_swing(shift, swing_b),
        },
        "by_election": by_election_and_type(rows),
    }


# --- Results


def build_results(
    panel: pl.DataFrame, draws: np.ndarray, record_path: Path = RECORD
) -> tuple[pl.DataFrame, dict[str, Any]]:
    """The prepared table and every estimate. `estimates.finite` is true if all are finite."""
    table = gate.prepare(panel)
    gate._check_draws(table, draws)
    h1 = main.h1_difference(table, "party_wins_next", draws)
    results: dict[str, Any] = {
        "design": {"h": H, "kernel": KERNEL, "seed": SEED, "draws": int(draws.shape[0])},
        "checks": rivals.r0_check(h1["b"], rivals.read_record_b(record_path)),
        "r1f": r1f_estimates(table, draws),
    }
    results["estimates"] = {"finite": bool(gate._all_finite(results))}
    return table, gate._clean(results)


# --- Figure


def write_figures(results: dict[str, Any], out_dir: Path) -> int:
    """The one PNG in `out_dir/figures/`; returns how many exist."""
    folder = out_dir / "figures"
    block = results["r1f"]["by_election"]
    keys = [f"e{e}" for e in ELECTIONS]
    series = {t: main._triples({k: block[k][t] for k in keys}, keys) for t in R1_TYPES}
    main._figure_intervals(
        folder / FIGURE, [str(e) for e in ELECTIONS], series, "jump in finalist_wins_next (b)"
    )
    return int((folder / FIGURE).exists())


# --- Summary


def _f(value: Any, digits: int = 3) -> str:
    return main._f(value, digits)


def summarize(results: dict[str, Any]) -> str:
    d, c, r = results["design"], results["checks"], results["r1f"]
    mix = r["mix"]
    parent = PARENT_R1
    lines = [
        f"Fork f1 of campaign 0017 (step s7): R1, race type, with the finalist's own win at e+4 "
        f"(`finalist_wins_next`) on the rows with `finalist_eligible` true. Design: h = {d['h']}, "
        f"{d['kernel']} kernel, seed {d['seed']}, {d['draws']} re-flips from one sign matrix, "
        "standard errors clustered by municipality. **This is a fork: further analysis of data "
        "already seen, declared after campaign 0014's main run and after step s2's run, on the "
        "same exploration half. It is not a finding.** "
        f"All numbers finite: {results['estimates']['finite']}.",
        "",
        "## R0: reproduction of H1 (the parent's, unchanged)",
        "",
        f"H1's difference recomputed: {_f(c['h1_b'], 8)}; in the record of run 45252259366: "
        f"{_f(c['h1_b_record'], 8)}; absolute difference {_f(c['h1_abs_diff'])}. Reproduced "
        f"(difference at most {rivals.REPRODUCE_TOL:g}): {c['h1_reproduced']}.",
        "",
        "## R1f: race type, Y = finalist_wins_next (one declared estimate: `diff`)",
        "",
        "Sitting-mayor race: a row has `finalist_eligible` false. Open race: every row true. The "
        "type is set on all rows before the eligible filter. A race with a null is left out "
        f"({r['null_races']} races). In sitting-mayor races only the non-sitting finalist's row "
        "is eligible, so that type rests on one row per race.",
        "",
        *rivals._table({k: r[k] for k in ("diff", *R1_TYPES)}),
        "Group b's: " + ", ".join(f"{k} {_f(v)}" for k, v in r["b"].items()) + ".",
        "",
        *rivals._counts_table(
            "Eligible races by type, whole half:", r["counts"]["races"], R1_TYPES
        ),
        *rivals._counts_table(
            "Eligible races by type, |margin| < h:", r["counts_h"]["races"], R1_TYPES
        ),
        *rivals._counts_table("Eligible rows by type, whole half:", r["counts"]["rows"], R1_TYPES),
        *rivals._counts_table(
            "Eligible rows by type, |margin| < h:", r["counts_h"]["rows"], R1_TYPES
        ),
        "The mix (typed races with |margin| < h; pre = 2008-2016 pooled, post = 2020): "
        f"open {_f(mix['share_pre']['open'])} to {_f(mix['share_post']['open'])}, sitting "
        f"{_f(mix['share_pre']['sitting'])} to {_f(mix['share_post']['sitting'])}. Shift "
        f"{_f(mix['shift'])}; H1 difference on the finalist outcome {_f(mix['swing_b'])}; share "
        f"of that swing {_f(mix['share_of_swing'])}.",
        "",
        f"## The parent's R1 on the party outcome (run {PARENT_RUN}), for comparison",
        "",
        "| Estimate | b | SE | RI p |",
        "| --- | --- | --- | --- |",
        *[
            f"| {k} | {_f(parent[k]['b'])} | {_f(parent[k]['se'])} | {_f(parent[k]['ri_p'])} |"
            for k in ("diff", *R1_TYPES)
        ],
        "",
        f"Share of H1's swing, party outcome: {_f(parent['share_of_swing'])}.",
        "",
        "## Figure",
        "",
        f"- [{FIGURE}](figures/{FIGURE})",
        "",
        "## Caveats",
        "",
        '- Exploration half, not a finding. A fork\'s result is "survived (fork)" or "killed '
        '(fork)", never a finding.',
        "- In sitting-mayor races only one row per race is eligible, so its standard errors are "
        "larger.",
    ]
    return "\n".join(lines)


def run(
    panel: pl.DataFrame, draws: np.ndarray, out_dir: Path, record_path: Path = RECORD
) -> tuple[str, dict[str, Any]]:
    """Estimates, the figure in `out_dir/figures/`, and the summary text."""
    _, results = build_results(panel, draws, record_path)
    results["figures"] = {"count": write_figures(results, out_dir)}
    return summarize(results), results


# --- Entry point


def entry() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:

        def read(name: str, columns: list[str]) -> pl.DataFrame:
            remote = gate._paths("mayor_incumbency_panel", rf"{name}\.parquet$")[0]
            local = Path(tmp) / Path(remote).name
            store.download(remote, local)
            frame = restrict(pl.read_parquet(local, columns=columns), half)
            local.unlink()
            return frame

        panel = load(read, half)
    draws = gate.sign_draws(gate.n_races(panel))
    summary, results = run(panel, draws, args.out_dir)
    write_results(args.out_dir, summary, results)


if __name__ == "__main__":
    entry()
