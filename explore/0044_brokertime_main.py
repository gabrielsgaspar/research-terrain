"""Main run for allied Pix before the deputy runs: the close-race jump in timing, cycles B and C.

Idea 0044 (`research/ideas/0044-allied-pix-before-the-deputy-runs.md`, post hoc), decisions 0007,
0011 and 0017, campaign `research/campaigns/0042-allied-pix-deputy-year/campaign.md`, step s3 (its
run is s4). The national exploration half only: the gate's readers restrict every file to it right
after it is read. The gate's script (`explore/0044_brokertime_gate.py`) and the main run of idea
0038 are loaded as they are, never copied.

The one declared estimate is `d_time` (ln(1 + Pix reais per inhabitant) in January-September of
the election year minus the same in the year before) at the window of campaign 0011's gate record,
cycles B and C pooled. Everything else is reported, not tested. The idea is post hoc (R-POSTHOC):
nothing on the exploration half is a finding.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.power import mde_from_se
from terrain.storage import GCSStore

REPO = Path(__file__).resolve().parents[1]
RUNS = REPO / "research" / "explore-runs" / "0044"


def _load(name: str, file: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, REPO / "explore" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


gate0044 = _load("gate0044", "0044_brokertime_gate.py")
# `main0038` loads the 0038 gate again under its own name: its `GateError` is not used here
main0038 = _load("main0038", "0038_pixtied_main.py")

GateError = gate0044.GateError
prepare = gate0044.prepare
sign_draws = gate0044.sign_draws
n_races = gate0044.n_races
in_window = gate0044.in_window
full_fit = gate0044.full_fit
_all_finite = gate0044._all_finite
_clean = gate0044._clean
_paths = gate0044._paths
read_window = gate0044.read_window
load_panels = gate0044.load_panels
read_monthly = gate0044.read_monthly
window_sums = gate0044.window_sums
join_tables = gate0044.join_tables
check_months = gate0044.check_months
WINDOW_SOURCE = gate0044.WINDOW_SOURCE
NOTE = gate0044.NOTE
KEYS = gate0044.KEYS
CHECK_PCTS = gate0044.CHECK_PCTS
CYCLES = gate0044.CYCLES
MONTHS = gate0044.MONTHS
T1 = gate0044.T1
contrast_fit = main0038.contrast_fit
fit_at = main0038.fit_at
FIT_KEYS = main0038.FIT_KEYS

SMALLEST_EFFECT = 0.223  # idea 0044, "Power pre-check"
READING_P = 0.05
TERMS_TOL = 1e-8
GATE_HEADER = "# 0044_brokertime_gate, run "
AJ_MIN_ROWS = 30  # April-June lines are fitted only with at least this many rows in each window
BIN_WIDTH = 0.5  # percentage points of margin
_NAN = float("nan")


# --- Window sums and outcomes


def main_sums(monthly: pl.DataFrame) -> pl.DataFrame:
    """The gate's window sums plus the sums this step adds, one row per key.

    `all_*` is `amend_total`, `np_*` is `amend_total - amend_pix` by month, `*_aj_*` is April-June
    (months 4 to 6). "t1" is January-September of the election year, "prev" January-December of the
    year before. Nulls are 0, and a key with no month in a window sums to 0.
    """
    ym = pl.col("ym")
    pix = pl.col("amend_pix").cast(pl.Float64).fill_null(0.0)
    total = pl.col("amend_total").cast(pl.Float64).fill_null(0.0)
    t1 = pl.col("cycle").replace_strict(T1, return_dtype=pl.Int64)
    windows = {
        "t1": ym.is_between(t1 * 100 + 1, t1 * 100 + 9),
        "prev": ym.is_between((t1 - 1) * 100 + 1, (t1 - 1) * 100 + 12),
        "aj_t1": ym.is_between(t1 * 100 + 4, t1 * 100 + 6),
        "aj_prev": ym.is_between((t1 - 1) * 100 + 4, (t1 - 1) * 100 + 6),
    }

    def money(column: pl.Expr, where: pl.Expr) -> pl.Expr:
        return pl.when(where).then(column).otherwise(0.0).sum()

    extra = monthly.group_by(KEYS).agg(
        money(total, windows["t1"]).alias("all_t1"),
        money(total, windows["prev"]).alias("all_prev"),
        money(total - pix, windows["t1"]).alias("np_t1"),
        money(total - pix, windows["prev"]).alias("np_prev"),
        money(pix, windows["aj_t1"]).alias("pix_aj_t1"),
        money(pix, windows["aj_prev"]).alias("pix_aj_prev"),
        money(total, windows["aj_t1"]).alias("all_aj_t1"),
        money(total, windows["aj_prev"]).alias("all_aj_prev"),
    )
    return window_sums(monthly).join(extra, on=KEYS, how="inner")


def add_main_outcomes(table: pl.DataFrame) -> pl.DataFrame:
    """Rows with a population above 0, with the outcomes of this step.

    lpc(x) = ln(1 + x / population). `d_time` = lpc(`pix_t1`) - lpc(`pix_prev`); `ln_pix_t1` and
    `ln_pix_prev` are its two terms; `d_all`, `d_nonpix`, `d_aj_pix` and `d_aj_all` are the same
    difference for all money, non-Pix money and the April-June sums; `d_ext` = 1[`pix_t1` > 0] -
    1[`pix_prev` > 0].
    """
    pop = pl.col("population_m").cast(pl.Float64)

    def lpc(column: str) -> pl.Expr:
        return (1.0 + pl.col(column).cast(pl.Float64) / pop).log()

    def positive(column: str) -> pl.Expr:
        return (pl.col(column).cast(pl.Float64) > 0).cast(pl.Float64)

    return table.filter(pop > 0).with_columns(
        pl.col("win").cast(pl.Boolean),
        (lpc("pix_t1") - lpc("pix_prev")).alias("d_time"),
        lpc("pix_t1").alias("ln_pix_t1"),
        lpc("pix_prev").alias("ln_pix_prev"),
        (lpc("all_t1") - lpc("all_prev")).alias("d_all"),
        (lpc("np_t1") - lpc("np_prev")).alias("d_nonpix"),
        (positive("pix_t1") - positive("pix_prev")).alias("d_ext"),
        (lpc("pix_aj_t1") - lpc("pix_aj_prev")).alias("d_aj_pix"),
        (lpc("all_aj_t1") - lpc("all_aj_prev")).alias("d_aj_all"),
    )


# --- Reading, power, checks


def reading(contrast: dict[str, Any]) -> str:
    """Idea 0044's fixed reading: "consistent", else "against", else "undecided".

    "consistent" if b > 0 and the randomisation p is below 0.05; "against" if the 95% upper bound
    is below the smallest effect worth knowing; the first one that holds wins.
    """
    b, p, high = (_num(contrast[k]) for k in ("b", "ri_p", "ci_high"))
    if b > 0 and p < READING_P:  # a NaN compares false
        return "consistent"
    if high < SMALLEST_EFFECT:
        return "against"
    return "undecided"


def _num(value: float | None) -> float:
    return _NAN if value is None else float(value)


def power_block(contrast: dict[str, Any]) -> dict[str, float]:
    """`se`, `mde` (NaN if the SE is zero or not finite), `smallest_effect` and `margin`."""
    se = float(contrast["se"])
    mde = _NAN
    if math.isfinite(se) and se > 0:
        try:
            mde = float(mde_from_se(se))
        except ValueError:
            mde = _NAN
    return {
        "se": se,
        "mde": mde,
        "smallest_effect": SMALLEST_EFFECT,
        "margin": mde / SMALLEST_EFFECT if math.isfinite(mde) else _NAN,
    }


def terms_gap(prepared: pl.DataFrame, draws: np.ndarray, h: float) -> float:
    """|b(`d_time`) - (b(`ln_pix_t1`) - b(`ln_pix_prev`))| on the same rows (0 up to rounding).

    Raises `GateError` above 1e-8: the model is linear and `d_time` is the difference of the terms.
    """
    b = {
        c: float(full_fit(prepared, draws, h, c)["b"])
        for c in ("d_time", "ln_pix_t1", "ln_pix_prev")
    }
    gap = abs(b["d_time"] - (b["ln_pix_t1"] - b["ln_pix_prev"]))
    if gap > TERMS_TOL:
        raise GateError(f"b(d_time) differs from b(ln_pix_t1) - b(ln_pix_prev) by {gap:.3g}")
    return gap


def find_gate_record(directory: Path) -> Path | None:
    """The newest `<id>.md` in `directory` that is a gate record and has `<id>.json` beside it.

    A gate record's first line starts with `# 0044_brokertime_gate, run `; records of other scripts
    (forks) have other headers. Ids are run numbers, so the largest is the newest. None if there
    is none.
    """
    found: list[tuple[int, Path]] = []
    for md in Path(directory).glob("*.md"):
        if not md.stem.isdigit() or not md.with_suffix(".json").is_file():
            continue
        first = md.read_text(encoding="utf-8").split("\n", 1)[0]
        if first.startswith(GATE_HEADER):
            found.append((int(md.stem), md))
    return max(found)[1] if found else None


def gate_rows(directory: Path) -> int | None:
    """`counts.pooled.rows` of the gate's latest record, None if there is no record."""
    record = find_gate_record(directory)
    if record is None:
        return None
    data = json.loads(record.with_suffix(".json").read_text(encoding="utf-8"))
    value = data.get("counts", {}).get("pooled", {}).get("rows")
    return None if value is None else int(value)


# --- Reported lines


def zero_share(inside: pl.DataFrame) -> float:
    """Share of rows with no Pix in either window (both sides together); NaN with no rows."""
    if inside.height == 0:
        return _NAN
    pix_t1 = pl.col("pix_t1").cast(pl.Float64).fill_null(0.0)
    pix_prev = pl.col("pix_prev").cast(pl.Float64).fill_null(0.0)
    return int(inside.filter((pix_t1 <= 0) & (pix_prev <= 0)).height) / inside.height


def reported_fits(prepared: pl.DataFrame, draws: np.ndarray, h: float) -> dict[str, Any]:
    """Every reported line; none of them is tested."""
    inside = in_window(prepared, h)
    return {
        "by_cycle": {
            c: fit_at(prepared.filter(pl.col("cycle") == c), draws, h, "d_time") for c in CYCLES
        },
        "bandwidths": {
            f"{pct:g}": fit_at(prepared, draws, pct / 100.0, "d_time") for pct in CHECK_PCTS
        },
        "terms": {
            "pix_t1": fit_at(prepared, draws, h, "ln_pix_t1"),
            "pix_prev": fit_at(prepared, draws, h, "ln_pix_prev"),
        },
        "all_money": fit_at(prepared, draws, h, "d_all"),
        "nonpix": fit_at(prepared, draws, h, "d_nonpix"),
        "extensive": fit_at(prepared, draws, h, "d_ext"),
        "zero_share": {c: zero_share(inside.filter(pl.col("cycle") == c)) for c in CYCLES},
    }


def april_june(prepared: pl.DataFrame, draws: np.ndarray, h: float) -> dict[str, Any]:
    """The April-June lines, fitted only if both windows have `AJ_MIN_ROWS` rows with money.

    `rows_t1` and `rows_prev` count rows inside h (B and C pooled, both sides together) with
    money above 0 in that window. Below the guard the fit keys are null and `fitted` is false.
    """
    inside = in_window(prepared, h)
    out: dict[str, Any] = {}
    for name, stem, outcome in (("pix", "pix", "d_aj_pix"), ("all", "all", "d_aj_all")):
        rows_t1 = int(inside.filter(pl.col(f"{stem}_aj_t1").cast(pl.Float64) > 0).height)
        rows_prev = int(inside.filter(pl.col(f"{stem}_aj_prev").cast(pl.Float64) > 0).height)
        fitted = rows_t1 >= AJ_MIN_ROWS and rows_prev >= AJ_MIN_ROWS
        fit = fit_at(prepared, draws, h, outcome) if fitted else dict.fromkeys(FIT_KEYS)
        out[name] = {"rows_t1": rows_t1, "rows_prev": rows_prev, "fitted": fitted, **fit}
    return out


# --- Results


def build_results(
    panel: pl.DataFrame,
    monthly: pl.DataFrame,
    h: float,
    source: str = WINDOW_SOURCE,
    gate_pooled_rows: int | None = None,
) -> dict[str, Any]:
    """Everything the step reports, at window `h`. `panel` is from `load_panels`.

    One `prepare` call and one draws matrix serve every fit.
    """
    check_months(monthly)
    joined = join_tables(panel, main_sums(monthly))
    table = add_main_outcomes(joined)
    prepared = prepare(table)
    draws = sign_draws(n_races(prepared))
    contrast = fit_at(prepared, draws, h, "d_time")
    power = power_block(contrast)
    reported = reported_fits(prepared, draws, h)
    inside = in_window(prepared, h)
    by_cycle = {}
    for c in CYCLES:
        s = inside.filter(pl.col("cycle") == c)
        by_cycle[c] = {"units": int(s.height), "races": n_races(s) if s.height else 0}
    results: dict[str, Any] = {
        "window": {"h_pct": round(h * 100, 6), "check_pcts": CHECK_PCTS, "source": source},
        "months": {c: list(MONTHS[c]) for c in CYCLES},
        "counts": {
            "units_h": int(inside.height),
            "races_h": n_races(inside) if inside.height else 0,
            "by_cycle": by_cycle,
        },
        "checks": {
            "terms_gap": terms_gap(prepared, draws, h),
            "gate_rows_gap": (
                None if gate_pooled_rows is None else abs(contrast["n_units"] - gate_pooled_rows)
            ),
        },
        "contrast": contrast,
        "power": power,
        "smallest_effect": SMALLEST_EFFECT,
        "reading": reading(contrast),
        "reported": reported,
        "april_june": april_june(prepared, draws, h),
    }
    # the April-June lines and the gate gap are reports: the estimates do not depend on them
    results["estimates"] = {
        "finite": _all_finite({"contrast": contrast, "power": power, "reported": reported})
    }
    return _clean(results)


# --- Figure


def binned(prepared: pl.DataFrame, h: float) -> dict[str, np.ndarray]:
    """Bin means of `d_time` by margin (percentage points) inside h, and a line per side."""
    inside = in_window(prepared, h).filter(pl.col("d_time").is_not_null())
    x = inside["margin"].cast(pl.Float64).to_numpy() * 100.0
    y = inside["d_time"].cast(pl.Float64).to_numpy()
    keep = np.isfinite(x) & np.isfinite(y)
    x, y = x[keep], y[keep]
    edge = np.floor(x / BIN_WIDTH) * BIN_WIDTH
    centres = np.unique(edge)
    means = np.array([y[edge == c].mean() for c in centres])
    out = {"x": centres + BIN_WIDTH / 2, "y": means}
    for name, side in (("lose", x < 0), ("win", x >= 0)):
        if side.sum() >= 2 and np.ptp(x[side]) > 0:
            slope, intercept = np.polyfit(x[side], y[side], 1)
            span = np.linspace(x[side].min(), x[side].max(), 2)
            out[name] = np.column_stack([span, intercept + slope * span])
        else:
            out[name] = np.empty((0, 2))
    return out


def write_figure(prepared: pl.DataFrame, h: float, out_dir: Path) -> Path:
    from terrain.style import configure, save_png

    plt = configure()
    data = binned(prepared, h)
    fig, ax = plt.subplots(figsize=(6.5, 3.6))
    ax.scatter(data["x"], data["y"], s=10)
    for name in ("lose", "win"):
        if data[name].size:
            ax.plot(data[name][:, 0], data[name][:, 1], linewidth=1.2)
    ax.axvline(0.0, color="grey", linewidth=0.8, linestyle="--")
    ax.set_xlabel("Margin of the deputy's party (points)")
    ax.set_ylabel("Pix, election year minus year before: ln(1 + reais per inhabitant)")
    ax.set_title("Binned means, cycles B and C pooled (0.5-point bins)")
    fig.text(0.01, 0.0, "exploration half, not a finding (post hoc)", fontsize=7, va="top")
    return save_png(fig, out_dir / "figures" / "timing_binned.png")


# --- Summary


def _fmt(value: float | None, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def _row(name: str, v: dict[str, Any]) -> str:
    return (
        f"| {name} | {_fmt(v['b'])} | {_fmt(v['se'])} | {_fmt(v['ci_low'])} "
        f"to {_fmt(v['ci_high'])} | {_fmt(v['ri_p'])} | {_fmt(v['mean'])} | {v['n_units']} |"
    )


def summarize(results: dict[str, Any]) -> str:
    w, c, k = results["window"], results["counts"], results["contrast"]
    pw, rep, chk, aj = (
        results["power"],
        results["reported"],
        results["checks"],
        results["april_june"],
    )
    lines = [
        f"Window h = {w['h_pct']:g}%, read from `{w['source']}`; checks at "
        f"{', '.join(f'{x:g}%' for x in w['check_pcts'])}. Cycles B and C, exploration half. Rows "
        f"at h: {c['units_h']} in {c['races_h']} races (B {c['by_cycle']['B']['units']}, "
        f"C {c['by_cycle']['C']['units']}). `estimates.finite` = {results['estimates']['finite']}.",
        "",
        "This idea is post hoc (R-POSTHOC). Campaign 0037 read the window sums on these rows and "
        "campaign 0013 recorded month-by-month jumps "
        "(`research/explore-runs/0010/45036043356.md`), so nothing on the exploration half is a "
        "finding.",
        "",
        "## Declared jump: Pix in January-September of the election year minus the year before",
        "",
        f"- b {_fmt(k['b'])} (se {_fmt(k['se'])}), 95% interval {_fmt(k['ci_low'])} to "
        f"{_fmt(k['ci_high'])}, randomisation p {_fmt(k['ri_p'])}, normal p "
        f"{_fmt(k['p_cluster'])}, mean {_fmt(k['mean'])}, {k['n_units']} units, "
        f"{k['n_races']} races.",
        f"- Realised MDE {_fmt(pw['mde'])} (SE {_fmt(pw['se'])}), margin {_fmt(pw['margin'])} "
        f"against the smallest effect worth knowing {pw['smallest_effect']}.",
        f"- Reading: **{results['reading']}** (consistent if b > 0 and randomisation p < 0.05; "
        f"against if the upper bound is below {results['smallest_effect']}; otherwise undecided).",
        "",
        "## Reported, not tested",
        "",
        "Only the pooled jump is tested, so the cycle lines are descriptive.",
        "",
        "| Line | b | se | 95% interval | randomisation p | mean | units |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for cycle, v in rep["by_cycle"].items():
        lines.append(_row(f"cycle {cycle}", v))
    for pct, v in rep["bandwidths"].items():
        lines.append(_row(f"h = {pct}%", v))
    for term, v in rep["terms"].items():
        lines.append(_row(f"term: {term}", v))
    lines.append(_row("all individual money", rep["all_money"]))
    lines.append(_row("non-Pix money", rep["nonpix"]))
    lines.append(_row("extensive margin", rep["extensive"]))
    zs = rep["zero_share"]
    lines += [
        "",
        "Pix is paid in few months of each year and the outcome is mostly zeros, so the "
        "extensive-margin line shows how much of the jump is whether a town gets Pix in each year "
        "at all. Share of rows inside h with no Pix in either window: "
        f"B {_fmt(zs['B'])}, C {_fmt(zs['C'])}.",
        "",
        f"## April-June lines (fitted only with at least {AJ_MIN_ROWS} rows with money in each "
        "window)",
        "",
        "| Line | Rows t1 | Rows t1 - 1 | Fitted | b | se | 95% interval | randomisation p |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for name, v in aj.items():
        lines.append(
            f"| {name} | {v['rows_t1']} | {v['rows_prev']} | {v['fitted']} | {_fmt(v['b'])} "
            f"| {_fmt(v['se'])} | {_fmt(v['ci_low'])} to {_fmt(v['ci_high'])} "
            f"| {_fmt(v['ri_p'])} |"
        )
    lines += [
        "",
        "## Checks",
        "",
        f"- `checks.terms_gap` = {_fmt(chk['terms_gap'])} (raises above 1e-8); "
        f"`checks.gate_rows_gap` = {_fmt(chk['gate_rows_gap'])} against the gate's pooled rows "
        "(reported).",
        "",
        "## Caveats",
        "",
        "- Post hoc (R-POSTHOC): numbers here go to the confirmation list only.",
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

        panel = restrict(load_panels(read_panel, half), half)
        parts = []
        for cycle in CYCLES:
            local = fetch(_paths("amendments_monthly", rf"monthly_{cycle}\.parquet$")[0])
            parts.append(read_monthly(local, cycle, half))
            local.unlink()
        monthly = pl.concat(parts, how="vertical_relaxed")
    results = build_results(panel, monthly, h, gate_pooled_rows=gate_rows(RUNS))
    prepared = prepare(add_main_outcomes(join_tables(panel, main_sums(monthly))))
    write_figure(prepared, h, args.out_dir)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
