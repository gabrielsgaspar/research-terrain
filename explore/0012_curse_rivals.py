"""Rivals to the curse's reversal: race type, the pandemic cohort, K&T like for like, crowding.

Idea 0012 (`research/ideas/0012-incumbency-curse.md`, section "Rivals and a loose end"),
decisions 0017, 0011 and 0003, campaign `research/campaigns/0017-curse-rivals/campaign.md`, step
s1; step s2 runs it through `explore-run`. The estimator is campaign 0014's, loaded and not
copied: `0012_incumbency_main.py` (which loads `0012_incumbency_gate.py` as `main.gate`).
Design fixed: triangular kernel, h = 0.135 (R3's uniform fit at 0.10), standard errors clustered
by municipality, one sign matrix of 2,000 race re-flips (seed 20261122). The national exploration
half only: every panel file is restricted to it right after it is read. Reads
`mayor_incumbency_panel` only (never `sealed/`) and one number of campaign 0014's run record.

Estimates (nothing else is computed, referee R7): R0 (reproduce H1), R1 race type (declared
estimate 1), R2 the pandemic cohort (declared estimate 2), R3 like for like with Klasnja and
Titiunik (2017), R4 crowding (weak). Every estimate was declared after campaign 0014's main run,
on the same half. Nothing on the exploration half is a finding.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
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


main = _load("incumbency_main_0017", "0012_incumbency_main.py")
gate = main.gate

H = gate.H
KERNEL = gate.KERNEL
SEED = gate.SEED
DRAWS = gate.DRAWS
ELECTIONS = gate.ELECTIONS
PRE = gate.PRE
POST = gate.POST
READ = [*gate.READ_COLUMNS, "party_wins_next", "finalist_wins_next"]
RECORD = _REPO / "research" / "explore-runs" / "0012" / "45252259366.json"
REPRODUCE_TOL = 1e-6
NOTE = main.NOTE
FIELDS = main.DIFF_FIELDS
INTERVAL = main.INTERVAL
R3_ELECTIONS = (2004, 2008)
R3_UNIFORM_H = 0.10
KT_RESULT = (
    "-0.15 (robust 95% CI -0.213 to -0.101; h = 13.55 points; 2,755 treated and 2,547 control "
    "observations; t = 2000, 2004, 2008)"
)
FIGURES = (
    "effect_by_election_and_type.png",
    "effect_by_outcome_election.png",
    "race_types_by_election.png",
)
EVENTS = (
    (2016, "2016: company donations banned"),
    (2020, "2020: first FEFC, pandemic, coalitions ended"),
    (2024, "2024: larger FEFC"),
)
REGIME = (
    ("2012", "2008", "company donations allowed; no public campaign fund"),
    ("2016", "2012", "company donations banned; no public campaign fund"),
    (
        "2020",
        "2016",
        "first municipal election with the public campaign fund (FEFC); pandemic; "
        "council coalitions ended",
    ),
    ("2024", "2020", "a much larger FEFC; no pandemic"),
)
R1_TYPES = ("open", "sitting")
R4_TYPES = ("two", "three_plus")


# --- Reading


def load(read: Any, half: frozenset[str]) -> pl.DataFrame:
    """The five panels with this script's columns, each restricted to the exploration half."""
    return gate.load_panel(read, half, READ)


# --- Race types and classes


def add_cell(table: pl.DataFrame, kind: pl.Expr) -> pl.DataFrame:
    """`type` = `kind` (a per-row expression, the same on both rows of a race), and `cell`.

    `cell` is "<election>_<type>", null where the type is null (the row leaves the fit).
    """
    typed = table.with_columns(kind.alias("type"))
    return typed.with_columns(
        pl.when(pl.col("type").is_null())
        .then(None)
        .otherwise(pl.col("election").cast(pl.Utf8) + "_" + pl.col("type"))
        .alias("cell")
    )


def race_type_expr() -> pl.Expr:
    """sitting-mayor if a row has `finalist_eligible` false, open if all rows are true.

    A race with a null on any row has a null type (the null wins over a false row).
    """
    col = pl.col("finalist_eligible")
    has_null = col.is_null().any().over("race")
    has_false = (~col.fill_null(True)).any().over("race")
    return (
        pl.when(has_null)
        .then(None)
        .when(has_false)
        .then(pl.lit("sitting"))
        .otherwise(pl.lit("open"))
    )


def crowding_expr() -> pl.Expr:
    """`two` (2 candidates), `three_plus` (3 or more); null if a row has 0, 1 or a null count."""
    n = pl.col("n_mayor_cands").cast(pl.Int64)
    bad = (n.is_null() | (n < 2)).any().over("race")
    top = n.max().over("race")
    return (
        pl.when(bad).then(None).when(top == 2).then(pl.lit("two")).otherwise(pl.lit("three_plus"))
    )


def race_frame(table: pl.DataFrame) -> pl.DataFrame:
    """One row per race: `election`, `type` and the smallest |margin| of its rows."""
    return table.group_by("race").agg(
        pl.col("election").first(),
        pl.col("type").first(),
        pl.col("margin").cast(pl.Float64).abs().min().alias("abs_margin"),
    )


def type_counts(
    races: pl.DataFrame, types: Sequence[str], h: float | None = None
) -> dict[str, dict[str, int]]:
    """Races of each type and `null` by election 2004-2020; with `h`, only |margin| < h."""
    if h is not None:
        races = races.filter(pl.col("abs_margin") < h)
    out: dict[str, dict[str, int]] = {}
    for e in ELECTIONS:
        sub = races.filter(pl.col("election") == e)
        row = {t: int(sub.filter(pl.col("type") == t).height) for t in types}
        row["null"] = int(sub.filter(pl.col("type").is_null()).height)
        out[f"e{e}"] = row
    return out


# --- The mix


def shares(
    races: pl.DataFrame, types: Sequence[str], elections: Sequence[int], h: float = H
) -> dict[str, float]:
    """Share of each type among typed races inside |margin| < h in `elections` (pooled)."""
    sub = races.filter(
        pl.col("election").is_in(list(elections))
        & (pl.col("abs_margin") < h)
        & pl.col("type").is_not_null()
    )
    total = sub.height
    return {
        t: (sub.filter(pl.col("type") == t).height / total if total else float("nan"))
        for t in types
    }


def mix_shift(
    share_pre: dict[str, float], share_post: dict[str, float], b_pre: dict[str, float]
) -> float:
    """Sum over types of (share_post - share_pre) x b_pre(type)."""
    return float(sum((share_post[t] - share_pre[t]) * b_pre[t] for t in share_pre))


def share_of_swing(shift: float, total: float) -> float:
    """`shift` / the H1 difference; NaN if that is zero."""
    return shift / total if total != 0 else float("nan")


# --- Estimates by type


def pre_post_groups(types: Sequence[str]) -> list[list[str]]:
    """[pre_a, post_a, pre_b, post_b] as lists of `cell` values."""
    a, b = types
    return [
        [f"{e}_{a}" for e in PRE],
        [f"{e}_{a}" for e in POST],
        [f"{e}_{b}" for e in PRE],
        [f"{e}_{b}" for e in POST],
    ]


def by_type(table: pl.DataFrame, types: Sequence[str], draws: np.ndarray) -> dict[str, Any]:
    """One four-group fit on `cell`: contrasts post - pre of each type and their difference.

    `diff` = (post - pre of the second type) - (post - pre of the first), weights (1, -1, -1, 1).
    """
    a, b = types
    groups = pre_post_groups(types)
    contrasts = {
        "diff": (1.0, -1.0, -1.0, 1.0),
        a: (-1.0, 1.0, 0.0, 0.0),
        b: (0.0, 0.0, -1.0, 1.0),
    }
    out: dict[str, Any] = {}
    fit_b: list[float] = []
    for name, weights in contrasts.items():
        est = main.estimate(table, "party_wins_next", groups, weights, cell="cell", draws=draws)
        out[name] = main._fields(est, FIELDS)
        fit_b = est["bs"]
    out["b"] = dict(zip((f"pre_{a}", f"post_{a}", f"pre_{b}", f"post_{b}"), fit_b, strict=True))
    return out


def by_election_and_type(table: pl.DataFrame, types: Sequence[str]) -> dict[str, Any]:
    """Each election 2004-2020 x type as its own group (no RI), for figure 1."""
    out: dict[str, Any] = {}
    for e in ELECTIONS:
        out[f"e{e}"] = {}
        for t in types:
            est = main.estimate(table, "party_wins_next", [[f"{e}_{t}"]], (1.0,), cell="cell")
            out[f"e{e}"][t] = {**main._fields(est, INTERVAL), "n_units": est["n_units"]}
    return out


def r1_estimates(table: pl.DataFrame, draws: np.ndarray, h1_b: float) -> dict[str, Any]:
    """Race type: the fits, the counts and the mix."""
    typed = add_cell(table, race_type_expr())
    races = race_frame(typed)
    fits = by_type(typed, R1_TYPES, draws)
    pre = shares(races, R1_TYPES, PRE)
    post = shares(races, R1_TYPES, POST)
    b_pre = {t: fits["b"][f"pre_{t}"] for t in R1_TYPES}
    shift = mix_shift(pre, post, b_pre)
    counts = type_counts(races, R1_TYPES)
    return {
        **fits,
        "null_races": int(races.filter(pl.col("type").is_null()).height),
        "counts": counts,
        "counts_h": type_counts(races, R1_TYPES, H),
        "mix": {
            "share_pre": pre,
            "share_post": post,
            "shift": shift,
            "share_of_swing": share_of_swing(shift, h1_b),
        },
        "by_election": by_election_and_type(typed, R1_TYPES),
    }


# --- R2: the pandemic cohort


def r2_outcome(table: pl.DataFrame, y: str, draws: np.ndarray) -> dict[str, Any]:
    groups = [[2008, 2012], [2016], [2020]]
    first = main.estimate(table, y, groups, (-1.0, 1.0, 0.0), draws=draws)
    second = main.estimate(table, y, groups, (0.0, -1.0, 1.0), draws=draws)
    return {
        "d2016_minus_pre": main._fields(first, FIELDS),
        "d2020_minus_2016": main._fields(second, FIELDS),
        "b": dict(zip(("pre_2008_2012", "e2016", "e2020"), first["bs"], strict=True)),
    }


def r2_estimates(table: pl.DataFrame, draws: np.ndarray) -> dict[str, Any]:
    return {
        "party": r2_outcome(table, "party_wins_next", draws),
        "finalist": r2_outcome(main.eligible_rows(table), "finalist_wins_next", draws),
    }


# --- R3: like for like with Klasnja and Titiunik (2017)


def r3_rows(table: pl.DataFrame) -> pl.DataFrame:
    """Elections 2004 and 2008 only."""
    return table.filter(pl.col("election").is_in(list(R3_ELECTIONS)))


def incumbent_party_rows(table: pl.DataFrame) -> pl.DataFrame:
    """Rows of 2004 and 2008 whose party held the mayor's office at e-4."""
    rows = r3_rows(table)
    return rows.filter(pl.col("party_held_mayor_lag").fill_null(False))


def r3_fits(rows: pl.DataFrame, draws: np.ndarray) -> dict[str, Any]:
    out = {}
    for label, h, kernel in (
        ("triangular", H, KERNEL),
        ("uniform_10pct", R3_UNIFORM_H, "uniform"),
    ):
        est = main.estimate(
            rows,
            "party_wins_next",
            [list(R3_ELECTIONS)],
            (1.0,),
            draws=draws,
            h=h,
            kernel=kernel,
        )
        out[label] = main._fields(est, FIELDS)
    return out


def r3_estimates(table: pl.DataFrame, draws: np.ndarray) -> dict[str, Any]:
    rows = r3_rows(table)
    qualifying = pl.col("party_held_mayor_lag").fill_null(False).cast(pl.Int64).sum().over("race")
    per_race = (
        rows.with_columns(qualifying.alias("n_qualifying"))
        .group_by("race")
        .agg(pl.col("n_qualifying").first(), pl.len().alias("n_rows"))
    )
    incumbent = r3_fits(incumbent_party_rows(table), draws)
    incumbent["races_two_rows"] = int(per_race.filter(pl.col("n_qualifying") == 2).height)
    incumbent["races_no_row"] = int(per_race.filter(pl.col("n_qualifying") == 0).height)
    return {"incumbent_party": incumbent, "all_rows": r3_fits(rows, draws)}


# --- R4: crowding (weak)


def r4_estimates(table: pl.DataFrame, draws: np.ndarray) -> dict[str, Any]:
    typed = add_cell(table, crowding_expr())
    races = race_frame(typed)
    out = by_type(typed, R4_TYPES, draws)
    out["null_races"] = int(races.filter(pl.col("type").is_null()).height)
    out["weak"] = True
    return out


# --- Figure 2's fits, Holm, the check


def by_election_fits(table: pl.DataFrame) -> dict[str, Any]:
    """Each election 2004-2020 as its own group, all rows, Y = party_wins_next (no RI)."""
    out = {}
    for e in ELECTIONS:
        est = main.estimate(table, "party_wins_next", [[e]], (1.0,))
        out[f"e{e}"] = {**main._fields(est, INTERVAL), "n_units": est["n_units"]}
    return out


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


def read_record_b(record_path: Path) -> float:
    """`h1.diff.b` of campaign 0014's main run."""
    record = json.loads(Path(record_path).read_text(encoding="utf-8"))
    return float(record["h1"]["diff"]["b"])


def r0_check(h1_b: float, record_b: float) -> dict[str, Any]:
    diff = abs(h1_b - record_b)
    return {
        "h1_reproduced": bool(diff <= REPRODUCE_TOL),
        "h1_b": h1_b,
        "h1_b_record": record_b,
        "h1_abs_diff": diff,
    }


# --- Results


def build_results(
    panel: pl.DataFrame, draws: np.ndarray, record_path: Path = RECORD
) -> tuple[pl.DataFrame, dict[str, Any]]:
    """The prepared table and every estimate. `estimates.finite` is true if all are finite."""
    table = gate.prepare(panel)
    gate._check_draws(table, draws)
    h1 = main.h1_difference(table, "party_wins_next", draws)
    r1 = r1_estimates(table, draws, h1["b"])
    r2 = r2_estimates(table, draws)
    p1 = r1["diff"]["ri_p"]
    p2 = r2["party"]["d2016_minus_pre"]["ri_p"]
    holm_1, holm_2 = holm([p1, p2])
    results: dict[str, Any] = {
        "design": {"h": H, "kernel": KERNEL, "seed": SEED, "draws": int(draws.shape[0])},
        "checks": r0_check(h1["b"], read_record_b(record_path)),
        "r1": r1,
        "r2": r2,
        "r3": r3_estimates(table, draws),
        "r4": r4_estimates(table, draws),
        "by_election": by_election_fits(table),
        "declared": {
            "r1_type_difference": {
                "b": r1["diff"]["b"],
                "ri_p": p1,
                "holm_p": holm_1,
            },
            "r2_2016_minus_pre": {
                "b": r2["party"]["d2016_minus_pre"]["b"],
                "ri_p": p2,
                "holm_p": holm_2,
            },
        },
    }
    results["estimates"] = {"finite": bool(gate._all_finite(results))}
    return table, gate._clean(results)


# --- Figures


def _type_series(results: dict[str, Any]) -> dict[str, list[tuple[Any, Any, Any]]]:
    block = results["r1"]["by_election"]
    keys = [f"e{e}" for e in ELECTIONS]
    return {t: main._triples({k: block[k][t] for k in keys}, keys) for t in R1_TYPES}


def _figure_outcome(results: dict[str, Any], path: Path) -> Path:
    from terrain import style

    plt = style.configure()
    fig, ax = plt.subplots(figsize=style.WIDE)
    xs, bs, lows, highs = [], [], [], []
    for e in ELECTIONS:
        v = results["by_election"][f"e{e}"]
        if all(v[k] is not None for k in INTERVAL):
            xs.append(e + 4)
            bs.append(v["b"])
            lows.append(v["ci_low"])
            highs.append(v["ci_high"])
    if xs:
        b, lo, hi = (np.array(a, dtype=float) for a in (bs, lows, highs))
        ax.errorbar(xs, b, yerr=[b - lo, hi - b], fmt="o", markersize=4, capsize=2)
    ax.axhline(0, color="grey", linewidth=0.7)
    for year, label in EVENTS:
        ax.axvline(year, color="grey", linewidth=0.7, linestyle=":")
        ax.text(
            year,
            1.0,
            label,
            transform=ax.get_xaxis_transform(),
            rotation=90,
            ha="right",
            va="top",
            fontsize=6.5,
        )
    ax.set_xticks([e + 4 for e in ELECTIONS], [str(e + 4) for e in ELECTIONS])
    ax.set_xlabel("outcome year (election + 4)")
    ax.set_ylabel("jump in party_wins_next (b)")
    main._note(fig)
    return style.save_png(fig, path)


def _figure_counts(results: dict[str, Any], path: Path) -> Path:
    from terrain import style

    plt = style.configure()
    fig, ax = plt.subplots(figsize=style.WIDE)
    counts = results["r1"]["counts_h"]
    names = ("open", "sitting", "null")
    labels = ("open", "sitting-mayor", "unclassified")
    for j, (name, label) in enumerate(zip(names, labels, strict=True)):
        heights = [counts[f"e{e}"][name] for e in ELECTIONS]
        ax.bar(np.arange(len(ELECTIONS)) + (j - 1) * 0.27, heights, width=0.27, label=label)
    ax.set_xticks(range(len(ELECTIONS)), [str(e) for e in ELECTIONS])
    ax.set_ylabel("races with |margin| < h")
    ax.legend(frameon=False)
    main._note(fig)
    return style.save_png(fig, path)


def write_figures(results: dict[str, Any], out_dir: Path) -> int:
    """The three PNGs in `out_dir/figures/`; returns how many exist."""
    folder = out_dir / "figures"
    main._figure_intervals(
        folder / FIGURES[0],
        [str(e) for e in ELECTIONS],
        _type_series(results),
        "jump in party_wins_next (b)",
    )
    _figure_outcome(results, folder / FIGURES[1])
    _figure_counts(results, folder / FIGURES[2])
    return sum((folder / name).exists() for name in FIGURES)


# --- Summary


def _f(value: Any, digits: int = 3) -> str:
    return main._f(value, digits)


def _est_row(name: str, v: dict[str, Any]) -> str:
    return (
        f"| {name} | {_f(v['b'])} | {_f(v['se'])} | [{_f(v['ci_low'])}, {_f(v['ci_high'])}] "
        f"| {_f(v['p_cluster'])} | {_f(v['ri_p'])} | {v['n_units']} | {v['n_races']} "
        f"| {v['n_null_y']} |"
    )


EST_HEADER = (
    "| Estimate | b | SE | 95% interval | clustered p | RI p | rows | races | null-Y rows |",
    "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
)


def _table(rows: dict[str, dict[str, Any]]) -> list[str]:
    return [*EST_HEADER, *[_est_row(name, v) for name, v in rows.items()], ""]


def _counts_table(title: str, counts: dict[str, Any], types: Sequence[str]) -> list[str]:
    cols = [*types, "null"]
    lines = [title, "", "| Election | " + " | ".join(cols) + " |"]
    lines.append("| --- | " + " | ".join("---" for _ in cols) + " |")
    for key, row in counts.items():
        lines.append(f"| {key[1:]} | " + " | ".join(str(row[c]) for c in cols) + " |")
    return [*lines, ""]


def summarize(results: dict[str, Any]) -> str:
    d, c = results["design"], results["checks"]
    r1, r2, r3, r4 = results["r1"], results["r2"], results["r3"], results["r4"]
    dec = results["declared"]
    mix = r1["mix"]
    lines = [
        f"Design: h = {d['h']}, {d['kernel']} kernel (R3's uniform fit at {R3_UNIFORM_H}), seed "
        f"{d['seed']}, {d['draws']} re-flips from one sign matrix, standard errors clustered by "
        "municipality (idea 0012, decisions 0017, 0011 and 0003, campaign 0017 step s1). The "
        "estimator is campaign 0014's, loaded from `0012_incumbency_main.py`. **Every estimate "
        "here was declared after campaign 0014's main run, on the same exploration half.** All "
        f"numbers finite: {results['estimates']['finite']}.",
        "",
        "## R0: reproduction of H1",
        "",
        f"H1's difference recomputed: {_f(c['h1_b'], 8)}; in the record of run 45252259366: "
        f"{_f(c['h1_b_record'], 8)}; absolute difference {_f(c['h1_abs_diff'])}. Reproduced "
        f"(difference at most {REPRODUCE_TOL:g}): {c['h1_reproduced']}.",
        "",
        "## Declared estimates (RI p's, Holm over the two)",
        "",
        "| Estimate | b | RI p | Holm p |",
        "| --- | --- | --- | --- |",
        f"| R1 type difference (sitting minus open) | {_f(dec['r1_type_difference']['b'])} "
        f"| {_f(dec['r1_type_difference']['ri_p'])} | {_f(dec['r1_type_difference']['holm_p'])} |",
        f"| R2 2016 cohort minus 2008-2012 | {_f(dec['r2_2016_minus_pre']['b'])} "
        f"| {_f(dec['r2_2016_minus_pre']['ri_p'])} | {_f(dec['r2_2016_minus_pre']['holm_p'])} |",
        "",
        "Everything below these two rows is descriptive.",
        "",
        "## R1: race type (descriptive except `diff`)",
        "",
        "Sitting-mayor race: a row has `finalist_eligible` false. Open race: every row true. "
        f"A race with a null is left out ({r1['null_races']} races).",
        "",
        *_table({k: r1[k] for k in ("diff", *R1_TYPES)}),
        "Group b's: " + ", ".join(f"{k} {_f(v)}" for k, v in r1["b"].items()) + ".",
        "",
        *_counts_table("Races by type, whole half:", r1["counts"], R1_TYPES),
        *_counts_table("Races by type, |margin| < h:", r1["counts_h"], R1_TYPES),
        "The mix (typed races with |margin| < h; pre = 2008-2016 pooled, post = 2020): "
        f"open {_f(mix['share_pre']['open'])} to {_f(mix['share_post']['open'])}, sitting "
        f"{_f(mix['share_pre']['sitting'])} to {_f(mix['share_post']['sitting'])}. Shift "
        f"{_f(mix['shift'])}; share of H1's swing {_f(mix['share_of_swing'])}.",
        "",
        "## R2: the pandemic cohort (descriptive except `party d2016_minus_pre`)",
        "",
        *_table(
            {
                "party: 2016 minus 2008-2012": r2["party"]["d2016_minus_pre"],
                "party: 2020 minus 2016": r2["party"]["d2020_minus_2016"],
                "finalist (eligible rows): 2016 minus 2008-2012": r2["finalist"]["d2016_minus_pre"],
                "finalist (eligible rows): 2020 minus 2016": r2["finalist"]["d2020_minus_2016"],
            }
        ),
        "Group b's, party: "
        + ", ".join(f"{k} {_f(v)}" for k, v in r2["party"]["b"].items())
        + "; finalist: "
        + ", ".join(f"{k} {_f(v)}" for k, v in r2["finalist"]["b"].items())
        + ".",
        "",
        "## Regime by outcome election",
        "",
        "| Outcome | Cohort | What changed |",
        "| --- | --- | --- |",
        *[f"| {a} | {b} | {w} |" for a, b, w in REGIME],
        "",
        "## R3: like for like with Klasnja and Titiunik (2017), descriptive",
        "",
        f"Their headline: {KT_RESULT}, for the incumbent party. Ours: elections 2004 and 2008 "
        "pooled, Y = party_wins_next.",
        "",
        *_table(
            {
                "incumbent party, triangular 0.135": r3["incumbent_party"]["triangular"],
                "incumbent party, uniform 0.10": r3["incumbent_party"]["uniform_10pct"],
                "all rows, triangular 0.135": r3["all_rows"]["triangular"],
                "all rows, uniform 0.10": r3["all_rows"]["uniform_10pct"],
            }
        ),
        f"Races where both rows are the incumbent party: {r3['incumbent_party']['races_two_rows']}"
        f"; where neither is: {r3['incumbent_party']['races_no_row']}.",
        "",
        "Missing from this comparison: the 2000 cohort; the confirmation half; their robust "
        "bias-corrected inference; races where the incumbent party was not one of the top two "
        "at t (the panel keeps the two finalists only).",
        "",
        "## R4: crowding (weak, descriptive)",
        "",
        "A rough look at the end of council coalitions: races with two or with three or more "
        f"mayoral candidates. Races with another count are left out ({r4['null_races']}).",
        "",
        *_table({k: r4[k] for k in ("diff", *R4_TYPES)}),
        "## Figures",
        "",
        *[f"- [{name}](figures/{name})" for name in FIGURES],
        "",
        "## Caveats",
        "",
        "- Nothing on the exploration half is a finding.",
        "- A change over time is not by itself an effect of the campaign fund or of Pix.",
    ]
    return "\n".join(lines)


def run(
    panel: pl.DataFrame, draws: np.ndarray, out_dir: Path, record_path: Path = RECORD
) -> tuple[str, dict[str, Any]]:
    """Estimates, the three figures in `out_dir/figures/`, and the summary text."""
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
