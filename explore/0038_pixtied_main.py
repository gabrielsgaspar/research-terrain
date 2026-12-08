"""Main run for Pix minus tied money: the close-race jump, cycles B and C (idea 0038, step s3).

Idea 0038 (`research/ideas/0038-pix-allies-instrument.md`, post hoc), decisions 0007, 0011 and
0017, campaign `research/campaigns/0037-pix-allies-post-hoc/campaign.md`, step s3 (its run is s4).
The national exploration half only: the gate's loaders restrict every file to it right after it is
read. The gate's script is loaded as it is (`explore/0038_pixtied_gate.py`), never copied.

The one declared estimate is `d_post` (ln(1 + Pix reais per inhabitant) minus ln(1 + tied reais per
inhabitant)) at the window of campaign 0011's gate record, cycles B and C pooled. Everything else
is reported, not tested. The idea is post hoc (R-POSTHOC): nothing on the exploration half is a
finding.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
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
from terrain.storage import GCSStore

REPO = Path(__file__).resolve().parents[1]
RUNS = REPO / "research" / "explore-runs" / "0038"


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
load_panels = gate0038.load_panels
load_objects = gate0038.load_objects
join_tables = gate0038.join_tables
sum_gap = gate0038.sum_gap
add_outcomes = gate0038.add_outcomes
WINDOW_SOURCE = gate0038.WINDOW_SOURCE
NOTE = gate0038.NOTE
CYCLES = gate0038.CYCLES
CHECK_PCTS = gate0038.CHECK_PCTS

SMALLEST_EFFECT = 0.223  # idea 0038, "Power pre-check"
Z95 = 1.96  # the 95% interval k1 reads (`full_fit` gives a 97.5% one, which is not used)
READING_P = 0.05
TERMS_TOL = 1e-8
GATE_HEADER = "# 0038_pixtied_gate, run "
FIT_KEYS = ("b", "se", "ci_low", "ci_high", "ri_p", "p_cluster", "mean", "n_units", "n_races")
BIN_WIDTH = 0.5  # percentage points of margin
_NAN = float("nan")


# --- Outcomes


def add_main_outcomes(table: pl.DataFrame) -> pl.DataFrame:
    """The gate's kept rows (population above 0) with the post-window outcomes of this step.

    `ln_pix`, `ln_tied`, `ln_health` = ln(1 + reais / population); `d_health` = `ln_pix` -
    `ln_health`; `d_nonpix` = `ln_pix` - ln(1 + (health + tied) / population); `d_ext` =
    1[pix > 0] - 1[tied > 0]. `d_post` is the gate's and is left as it is.
    """
    pop = pl.col("population_m").cast(pl.Float64)

    def money(kind: str) -> pl.Expr:
        return pl.col(f"obj_post_{kind}").cast(pl.Float64)

    def lpc(reais: pl.Expr) -> pl.Expr:
        return (1.0 + reais / pop).log()

    return table.with_columns(
        lpc(money("pix")).alias("ln_pix"),
        lpc(money("tied")).alias("ln_tied"),
        lpc(money("health")).alias("ln_health"),
        lpc(money("health") + money("tied")).alias("ln_nonpix"),
        (money("pix") > 0).cast(pl.Float64).alias("ext_pix"),
        (money("tied") > 0).cast(pl.Float64).alias("ext_tied"),
    ).with_columns(
        (pl.col("ln_pix") - pl.col("ln_health")).alias("d_health"),
        (pl.col("ln_pix") - pl.col("ln_nonpix")).alias("d_nonpix"),
        (pl.col("ext_pix") - pl.col("ext_tied")).alias("d_ext"),
    )


# --- Fits


def contrast_fit(fit: dict[str, Any]) -> dict[str, Any]:
    """The keys of `full_fit` this step keeps, with a 95% interval and the normal p of b / se.

    `ci_low` and `ci_high` are recomputed as b -/+ 1.96 se: `full_fit`'s own interval is 97.5%
    and is not passed through. `p_cluster` is NaN unless se is positive and finite.
    """
    b, se = float(fit["b"]), float(fit["se"])
    ok = math.isfinite(b) and math.isfinite(se) and se > 0
    return {
        "b": b,
        "se": se,
        "ci_low": b - Z95 * se,
        "ci_high": b + Z95 * se,
        "ri_p": fit["ri_p"],
        "p_cluster": math.erfc(abs(b / se) / math.sqrt(2.0)) if ok else _NAN,
        "mean": fit["mean"],
        "n_units": fit["n_units"],
        "n_races": fit["n_races"],
    }


def fit_at(prepared: pl.DataFrame, draws: np.ndarray, h: float, column: str) -> dict[str, Any]:
    """`contrast_fit` of `column` at window `h` on the rows of `prepared`.

    `draws` is the one pooled matrix of the step. Its columns are indexed by the race id that
    `prepare` gave, so a fit on a subset of rows (a cycle) reads exactly those rows' races with the
    same signs as the pooled fit; a cycle with no rows inside h gives NaN, not an error.
    """
    return contrast_fit(full_fit(prepared, draws, h, column))


def reading(contrast: dict[str, Any]) -> str:
    """Idea 0038's fixed reading: "consistent", else "against", else "undecided".

    "consistent" if b > 0 and the randomisation p is below 0.05; "against" if the 95% upper bound
    is below the smallest effect worth knowing; the first one wins when both hold.
    """
    b, p, high = (_num(contrast[k]) for k in ("b", "ri_p", "ci_high"))
    if b > 0 and p < READING_P:  # a NaN compares false
        return "consistent"
    if high < SMALLEST_EFFECT:
        return "against"
    return "undecided"


def _num(value: float | None) -> float:
    return _NAN if value is None else float(value)


def zero_share(inside: pl.DataFrame) -> float:
    """Share of rows with neither Pix nor tied money in the post window (both sides together)."""
    if inside.height == 0:
        return _NAN
    pix = pl.col("obj_post_pix").cast(pl.Float64).fill_null(0.0)
    tied = pl.col("obj_post_tied").cast(pl.Float64).fill_null(0.0)
    return int(inside.filter((pix <= 0) & (tied <= 0)).height) / inside.height


def reported_fits(prepared: pl.DataFrame, draws: np.ndarray, h: float) -> dict[str, Any]:
    """Every reported line; none of them is tested."""
    inside = in_window(prepared, h)
    pooled = {
        "terms": {
            "pix": fit_at(prepared, draws, h, "ln_pix"),
            "tied": fit_at(prepared, draws, h, "ln_tied"),
            "health": fit_at(prepared, draws, h, "ln_health"),
        },
        "pix_minus_health": fit_at(prepared, draws, h, "d_health"),
        "pix_minus_nonpix": fit_at(prepared, draws, h, "d_nonpix"),
        "extensive": fit_at(prepared, draws, h, "d_ext"),
    }
    by_cycle = {
        c: fit_at(prepared.filter(pl.col("cycle") == c), draws, h, "d_post") for c in CYCLES
    }
    bandwidths = {f"{pct:g}": fit_at(prepared, draws, pct / 100.0, "d_post") for pct in CHECK_PCTS}
    return {
        "by_cycle": by_cycle,
        "bandwidths": bandwidths,
        **pooled,
        "zero_share": {c: zero_share(inside.filter(pl.col("cycle") == c)) for c in CYCLES},
    }


# --- Checks


def terms_gap(prepared: pl.DataFrame, draws: np.ndarray, h: float) -> float:
    """|b(`d_post`) - (b(`ln_pix`) - b(`ln_tied`))| on the same rows (0 up to rounding).

    Raises `GateError` above 1e-8: the model is linear and `d_post` is `ln_pix` - `ln_tied`.
    """
    b = {c: float(full_fit(prepared, draws, h, c)["b"]) for c in ("d_post", "ln_pix", "ln_tied")}
    gap = abs(b["d_post"] - (b["ln_pix"] - b["ln_tied"]))
    if gap > TERMS_TOL:
        raise GateError(f"b(d_post) differs from b(ln_pix) - b(ln_tied) by {gap:.3g}")
    return gap


def find_gate_record(directory: Path) -> Path | None:
    """The newest `<id>.md` in `directory` that is a gate record and has `<id>.json` beside it.

    A gate record's first line starts with `# 0038_pixtied_gate, run `; records of other scripts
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


def gate_se(directory: Path) -> float:
    """`power.se` of the gate's latest record, NaN if there is none."""
    record = find_gate_record(directory)
    if record is None:
        return _NAN
    data = json.loads(record.with_suffix(".json").read_text(encoding="utf-8"))
    value = data.get("power", {}).get("se")
    return _NAN if value is None else float(value)


# --- Results


def build_results(
    joined: pl.DataFrame,
    h: float,
    gap: int = 0,
    source: str = WINDOW_SOURCE,
    record_se: float = _NAN,
) -> dict[str, Any]:
    """Everything the step reports, at window `h`. `joined` is from `join_tables`.

    One `prepare` call and one draws matrix serve every fit.
    """
    table, _ = add_outcomes(joined, h)
    table = add_main_outcomes(table)
    prepared = prepare(table)
    draws = sign_draws(n_races(prepared))
    contrast = fit_at(prepared, draws, h, "d_post")
    reported = reported_fits(prepared, draws, h)
    inside = in_window(prepared, h)
    by_cycle = {}
    for c in CYCLES:
        s = inside.filter(pl.col("cycle") == c)
        by_cycle[c] = {"units": int(s.height), "races": n_races(s) if s.height else 0}
    results: dict[str, Any] = {
        "window": {"h_pct": round(h * 100, 6), "check_pcts": CHECK_PCTS, "source": source},
        "counts": {
            "units_h": int(inside.height),
            "races_h": n_races(inside) if inside.height else 0,
            "by_cycle": by_cycle,
        },
        "checks": {
            "sum_gap": gap,
            "terms_gap": terms_gap(prepared, draws, h),
            "gate_se_gap": abs(contrast["se"] - record_se),
        },
        "contrast": contrast,
        "smallest_effect": SMALLEST_EFFECT,
        "reading": reading(contrast),
        "reported": reported,
    }
    # the gate's SE gap is a report, not a number the estimates depend on
    results["estimates"] = {"finite": _all_finite({"contrast": contrast, "reported": reported})}
    return _clean(results)


# --- Figure


def binned(prepared: pl.DataFrame, h: float) -> dict[str, np.ndarray]:
    """Bin means of `d_post` by margin (percentage points) inside h, and a line per side."""
    inside = in_window(prepared, h).filter(pl.col("d_post").is_not_null())
    x = inside["margin"].cast(pl.Float64).to_numpy() * 100.0
    y = inside["d_post"].cast(pl.Float64).to_numpy()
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
    ax.set_ylabel("Pix minus tied: ln(1 + reais per inhabitant)")
    ax.set_title("Binned means, cycles B and C pooled (0.5-point bins)")
    fig.text(0.01, 0.0, "exploration half, not a finding (post hoc)", fontsize=7, va="top")
    return save_png(fig, out_dir / "figures" / "contrast_binned.png")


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
    rep, chk = results["reported"], results["checks"]
    lines = [
        f"Window h = {w['h_pct']:g}%, read from `{w['source']}`; checks at "
        f"{', '.join(f'{x:g}%' for x in w['check_pcts'])}. Cycles B and C, exploration half. Rows "
        f"at h: {c['units_h']} in {c['races_h']} races (B {c['by_cycle']['B']['units']}, "
        f"C {c['by_cycle']['C']['units']}). `estimates.finite` = {results['estimates']['finite']}.",
        "",
        "This idea is post hoc (R-POSTHOC): its two terms were seen in campaign 0015 "
        "(`research/explore-runs/0013/45061701322.md`), and nothing on the exploration half is a "
        "finding.",
        "",
        "## Declared contrast: Pix minus tied, post window, B and C pooled",
        "",
        f"- b {_fmt(k['b'])} (se {_fmt(k['se'])}), 95% interval {_fmt(k['ci_low'])} to "
        f"{_fmt(k['ci_high'])}, randomisation p {_fmt(k['ri_p'])}, normal p "
        f"{_fmt(k['p_cluster'])}, mean {_fmt(k['mean'])}, {k['n_units']} units, "
        f"{k['n_races']} races.",
        f"- Reading: **{results['reading']}** (consistent if b > 0 and randomisation p < 0.05; "
        f"against if the upper bound is below {results['smallest_effect']}; otherwise undecided).",
        "",
        "## Reported, not tested",
        "",
        "Only the pooled contrast is powered, so the cycle lines are descriptive.",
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
    lines.append(_row("Pix minus health", rep["pix_minus_health"]))
    lines.append(_row("Pix minus non-Pix", rep["pix_minus_nonpix"]))
    lines.append(_row("extensive margin", rep["extensive"]))
    zs = rep["zero_share"]
    lines += [
        "",
        "The outcome is mostly zeros: the extensive-margin line shows how much of the contrast is "
        "whether a town gets each instrument at all. Share of rows inside h with neither Pix nor "
        f"tied money: B {_fmt(zs['B'])}, C {_fmt(zs['C'])}.",
        "",
        "## Checks",
        "",
        f"- `checks.terms_gap` = {_fmt(chk['terms_gap'])} (raises above 1e-8); "
        f"`checks.gate_se_gap` = {_fmt(chk['gate_se_gap'])} against the gate's SE (reported); "
        f"sum gap rows: {chk['sum_gap']}.",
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

        def reader(manifest: str) -> Callable[[str, list[str]], pl.DataFrame]:
            def read(name: str, columns: list[str]) -> pl.DataFrame:
                local = fetch(_paths(manifest, rf"{name}\.parquet$")[0])
                frame = pl.read_parquet(local, columns=columns)
                local.unlink()
                return frame

            return read

        # the gate's loaders restrict as they read; this second `restrict` changes nothing and
        # states the rule in this script
        panel = restrict(load_panels(reader("amendments_panel"), half), half)
        objects = restrict(load_objects(reader("amendments_objects"), half), half)
    joined = join_tables(panel, objects)
    gap = sum_gap(joined)
    results = build_results(joined, h, gap, record_se=gate_se(RUNS))
    table, _ = add_outcomes(joined, h)
    prepared = prepare(add_main_outcomes(table))
    write_figure(prepared, h, args.out_dir)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
