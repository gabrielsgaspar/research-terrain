"""Main run for allied Pix before the re-run: the close-race jump of January 2023 to September 2024.

Idea 0043 (`research/ideas/0043-allied-pix-before-the-rerun.md`, post hoc), decisions 0007, 0011
and 0017, campaign `research/campaigns/0045-allied-pix-rerun/campaign.md`, step s3 (its run is
s4). The national exploration half only: the gate's loaders restrict every file to it right after
it is read. The gate script (`explore/0043_rerunpix_gate.py`) and the main script of idea 0038
(`explore/0038_pixtied_main.py`) are loaded as they are, never copied.

Cycle B only, at the window of campaign 0011's gate record. The one declared estimate is `y_late`
(ln(1 + late-window Pix reais per inhabitant), January 2023 to September 2024). Everything else is
reported, not tested. The idea is post hoc (R-POSTHOC): nothing on the exploration half is a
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
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.power import mde_from_se
from terrain.storage import GCSStore

REPO = Path(__file__).resolve().parents[1]
RUNS = REPO / "research" / "explore-runs" / "0043"


def _load(name: str, file: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, REPO / "explore" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


gate0043 = _load("gate0043", "0043_rerunpix_gate.py")
main0038 = _load("main0038", "0038_pixtied_main.py")

GateError = gate0043.GateError
prepare = gate0043.prepare
sign_draws = gate0043.sign_draws
n_races = gate0043.n_races
in_window = gate0043.in_window
full_fit = gate0043.full_fit
_all_finite = gate0043._all_finite
_clean = gate0043._clean
_paths = gate0043._paths
read_window = gate0043.read_window
read_panel = gate0043.read_panel
read_monthly = gate0043.read_monthly
check_months = gate0043.check_months
check_grid = gate0043.check_grid
join_tables = gate0043.join_tables
WINDOW_SOURCE = gate0043.WINDOW_SOURCE
NOTE = gate0043.NOTE
CHECK_PCTS = gate0043.CHECK_PCTS
READ_MONTHS = gate0043.READ_MONTHS
LATE_MONTHS = gate0043.LATE_MONTHS
contrast_fit = main0038.contrast_fit
fit_at = main0038.fit_at
FIT_KEYS = main0038.FIT_KEYS

SMALLEST_EFFECT = 0.223  # idea 0043, "Power pre-check"
READING_P = 0.05
TERMS_TOL = 1e-8
GATE_HEADER = "# 0043_rerunpix_gate, run "
BIN_WIDTH = 0.5  # percentage points of margin
_NAN = float("nan")


# --- Outcomes


def add_main_outcomes(joined: pl.DataFrame) -> pl.DataFrame:
    """Rows with a population above 0 only, with the outcomes of this step.

    lpc(x) = ln(1 + x / `population_m`). `y_late`, `y_all_late`, `y_new`, `y_2023`, `y_2024` are the
    lpc of `pix_late`, `all_late`, `pix_new`, `pix_2023`, `pix_2024`; `ext_*` are 1[money > 0];
    `y_early` is the lpc of `amend_post_pix` (2021-01 to 2022-09) and `d_late_early` = `y_late` -
    `y_early`.
    """
    pop = pl.col("population_m").cast(pl.Float64)

    def money(column: str) -> pl.Expr:
        return pl.col(column).cast(pl.Float64)

    def lpc(column: str) -> pl.Expr:
        return (1.0 + money(column) / pop).log()

    return (
        joined.filter(pop > 0)
        .with_columns(
            lpc("pix_late").alias("y_late"),
            lpc("all_late").alias("y_all_late"),
            lpc("pix_new").alias("y_new"),
            lpc("pix_2023").alias("y_2023"),
            lpc("pix_2024").alias("y_2024"),
            lpc("amend_post_pix").alias("y_early"),
            (money("pix_late") > 0).cast(pl.Float64).alias("ext_late"),
            (money("pix_2023") > 0).cast(pl.Float64).alias("ext_2023"),
            (money("pix_2024") > 0).cast(pl.Float64).alias("ext_2024"),
            pl.col("win").cast(pl.Boolean),
            pl.col("in_office").fill_null(False),
        )
        .with_columns((pl.col("y_late") - pl.col("y_early")).alias("d_late_early"))
    )


def prepare_rows(panel: pl.DataFrame, monthly: pl.DataFrame) -> tuple[pl.DataFrame, np.ndarray]:
    """The checked, joined, prepared rows and the one draws matrix every fit of the step uses."""
    check_months(monthly)
    check_grid(monthly)
    table = add_main_outcomes(join_tables(panel, monthly))
    prepared = prepare(table)
    return prepared, sign_draws(n_races(prepared))


# --- Reading of the declared estimate


def _num(value: float | None) -> float:
    return _NAN if value is None else float(value)


def reading(contrast: dict[str, Any]) -> str:
    """Idea 0043's fixed reading: "consistent", else "against", else "undecided".

    "consistent" if b > 0 and the randomisation p is below 0.05; "against" if the 95% upper bound
    is below the smallest effect worth knowing; the first one that holds wins.
    """
    b, p, high = (_num(contrast[k]) for k in ("b", "ri_p", "ci_high"))
    if b > 0 and p < READING_P:  # a NaN compares false
        return "consistent"
    if high < SMALLEST_EFFECT:
        return "against"
    return "undecided"


def power_block(contrast: dict[str, Any]) -> dict[str, Any]:
    """`se`, `mde` (NaN if the SE is zero or not finite), the smallest effect and their ratio."""
    se = float(contrast["se"])
    mde = float(mde_from_se(se)) if math.isfinite(se) and se > 0 else _NAN
    return {
        "se": se,
        "mde": mde,
        "smallest_effect": SMALLEST_EFFECT,
        "margin": mde / SMALLEST_EFFECT,
    }


# --- Reported lines


def zero_share(inside: pl.DataFrame) -> float:
    """Share of rows inside h with `pix_late` of 0 (both sides together)."""
    if inside.height == 0:
        return _NAN
    late = pl.col("pix_late").cast(pl.Float64).fill_null(0.0)
    return int(inside.filter(late <= 0).height) / inside.height


def office_block(prepared: pl.DataFrame, draws: np.ndarray, h: float, flag: bool) -> dict[str, Any]:
    """`y_late` on the rows whose deputy's `in_office` is `flag`: counts inside h, then the fit."""
    rows = prepared.filter(pl.col("in_office") == flag)
    inside = in_window(rows, h)
    counts = {
        "rows": int(inside.height),
        "deputies": int(inside["deputy"].n_unique()),
        "races": n_races(inside) if inside.height else 0,
    }
    return {**counts, **fit_at(rows, draws, h, "y_late")}


def reported_fits(prepared: pl.DataFrame, draws: np.ndarray, h: float) -> dict[str, Any]:
    """Every reported line; none of them is tested."""
    inside = in_window(prepared, h)
    return {
        "bandwidths": {
            f"{pct:g}": fit_at(prepared, draws, pct / 100.0, "y_late") for pct in CHECK_PCTS
        },
        "all_money": fit_at(prepared, draws, h, "y_all_late"),
        "new_money": fit_at(prepared, draws, h, "y_new"),
        "by_year": {
            "2023": fit_at(prepared, draws, h, "y_2023"),
            "2024": fit_at(prepared, draws, h, "y_2024"),
        },
        "extensive": {
            "late": fit_at(prepared, draws, h, "ext_late"),
            "2023": fit_at(prepared, draws, h, "ext_2023"),
            "2024": fit_at(prepared, draws, h, "ext_2024"),
        },
        "late_minus_early": fit_at(prepared, draws, h, "d_late_early"),
        "early": fit_at(prepared, draws, h, "y_early"),
        "in_office": {
            "in_office": office_block(prepared, draws, h, True),
            "not_in_office": office_block(prepared, draws, h, False),
        },
        "zero_share": zero_share(inside),
    }


# --- Checks


def terms_gap(prepared: pl.DataFrame, draws: np.ndarray, h: float) -> float:
    """|b(`d_late_early`) - (b(`y_late`) - b(`y_early`))| on the same rows (0 up to rounding).

    Raises `GateError` above 1e-8: the model is linear and `d_late_early` is `y_late` - `y_early`.
    """
    b = {
        c: float(full_fit(prepared, draws, h, c)["b"])
        for c in ("d_late_early", "y_late", "y_early")
    }
    gap = abs(b["d_late_early"] - (b["y_late"] - b["y_early"]))
    if gap > TERMS_TOL:
        raise GateError(f"b(d_late_early) differs from b(y_late) - b(y_early) by {gap:.3g}")
    return gap


def find_gate_record(directory: Path) -> Path | None:
    """The newest `<id>.md` in `directory` that is a gate record and has `<id>.json` beside it.

    A gate record's first line starts with `# 0043_rerunpix_gate, run `; records of other scripts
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
    """`counts.h.rows` of the gate's latest record, None if there is no record or no such count."""
    record = find_gate_record(directory)
    if record is None:
        return None
    data = json.loads(record.with_suffix(".json").read_text(encoding="utf-8"))
    value = data.get("counts", {}).get("h", {}).get("rows")
    return None if value is None else int(value)


# --- Results


def build_results(
    prepared: pl.DataFrame,
    draws: np.ndarray,
    h: float,
    source: str = WINDOW_SOURCE,
    record_rows: int | None = None,
) -> dict[str, Any]:
    """Everything the step reports, at window `h`. `prepared` is from `prepare_rows`."""
    contrast = fit_at(prepared, draws, h, "y_late")
    power = power_block(contrast)
    reported = reported_fits(prepared, draws, h)
    inside = in_window(prepared, h)
    results: dict[str, Any] = {
        "window": {"h_pct": round(h * 100, 6), "check_pcts": CHECK_PCTS, "source": source},
        "months": {"read": list(READ_MONTHS), "late": list(LATE_MONTHS)},
        "counts": {
            "units_h": int(inside.height),
            "races_h": n_races(inside) if inside.height else 0,
            "deputies_h": int(inside["deputy"].n_unique()),
        },
        "checks": {
            "terms_gap": terms_gap(prepared, draws, h),
            # a report, not a number the estimates depend on
            "gate_rows_gap": (
                None if record_rows is None else abs(int(contrast["n_units"]) - record_rows)
            ),
        },
        "contrast": contrast,
        "power": power,
        "smallest_effect": SMALLEST_EFFECT,
        "reading": reading(contrast),
        "reported": reported,
    }
    results["estimates"] = {
        "finite": _all_finite({"contrast": contrast, "power": power, "reported": reported})
    }
    return _clean(results)


# --- Figure


def binned(prepared: pl.DataFrame, h: float) -> dict[str, np.ndarray]:
    """Bin means of `y_late` by margin (percentage points) inside h, and a line per side."""
    inside = in_window(prepared, h).filter(pl.col("y_late").is_not_null())
    x = inside["margin"].cast(pl.Float64).to_numpy() * 100.0
    y = inside["y_late"].cast(pl.Float64).to_numpy()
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
    ax.set_ylabel("Pix, Jan 2023 to Sep 2024: ln(1 + reais per inhabitant)")
    ax.set_title("Binned means, cycle B (0.5-point bins)")
    fig.text(0.01, 0.0, "exploration half, not a finding (post hoc)", fontsize=7, va="top")
    return save_png(fig, out_dir / "figures" / "late_binned.png")


# --- Summary


def _fmt(value: float | None, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def _row(name: str, v: dict[str, Any]) -> str:
    return (
        f"| {name} | {_fmt(v['b'])} | {_fmt(v['se'])} | {_fmt(v['ci_low'])} "
        f"to {_fmt(v['ci_high'])} | {_fmt(v['ri_p'])} | {_fmt(v['mean'])} | {v['n_units']} |"
    )


def summarize(results: dict[str, Any], run_id: str | None = None) -> str:
    run_id = run_id or os.environ.get("GITHUB_RUN_ID", "local")
    w, c, k = results["window"], results["counts"], results["contrast"]
    pw, rep, chk = results["power"], results["reported"], results["checks"]
    lines = [
        f"# 0043_rerunpix_main, run {run_id}",
        "",
        f"Window h = {w['h_pct']:g}%, read from `{w['source']}`; checks at "
        f"{', '.join(f'{x:g}%' for x in w['check_pcts'])}. Cycle B, exploration half. Rows at "
        f"h: {c['units_h']} in {c['races_h']} races, {c['deputies_h']} deputies. "
        f"`estimates.finite` = {results['estimates']['finite']}.",
        "",
        "This idea is post hoc (R-POSTHOC). Campaigns 0037 and 0042 read allied Pix jumps of "
        "2021-2022 on these rows, so nothing on the exploration half is a finding. Only the "
        "declared jump is tested, so the year, budget-year, extensive-margin and in-office lines "
        "are descriptive.",
        "",
        "## Declared jump: Pix per inhabitant, January 2023 to September 2024",
        "",
        f"- b {_fmt(k['b'])} (se {_fmt(k['se'])}), 95% interval {_fmt(k['ci_low'])} to "
        f"{_fmt(k['ci_high'])}, randomisation p {_fmt(k['ri_p'])}, normal p "
        f"{_fmt(k['p_cluster'])}, mean {_fmt(k['mean'])}, {k['n_units']} units, "
        f"{k['n_races']} races.",
        f"- MDE {_fmt(pw['mde'])} (SE {_fmt(pw['se'])}) against the smallest effect worth "
        f"knowing {pw['smallest_effect']} (margin {_fmt(pw['margin'])}).",
        f"- Reading: **{results['reading']}** (consistent if b > 0 and randomisation p < 0.05; "
        f"against if the upper bound is below {results['smallest_effect']}; otherwise undecided).",
        "",
        "## Reported, not tested",
        "",
        "| Line | b | se | 95% interval | randomisation p | mean | units |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for pct, v in rep["bandwidths"].items():
        lines.append(_row(f"h = {pct}%", v))
    lines.append(_row("all individual money", rep["all_money"]))
    lines.append(_row("new money (budget years 2023-2024)", rep["new_money"]))
    for year, v in rep["by_year"].items():
        lines.append(_row(f"Pix {year}" + (" (Jan-Sep)" if year == "2024" else ""), v))
    for name, v in rep["extensive"].items():
        lines.append(_row(f"extensive: {name}", v))
    lines.append(_row("late minus early (2021-01 to 2022-09)", rep["late_minus_early"]))
    lines.append(_row("early Pix (2021-01 to 2022-09)", rep["early"]))
    for name, v in rep["in_office"].items():
        lines.append(_row(f"{name} (y_late)", v))
    lines += [
        "",
        "## Deputies seen in office in 2023-2024 (inside h)",
        "",
        "| Group | Rows | Deputies | Races |",
        "| --- | --- | --- | --- |",
    ]
    for name, v in rep["in_office"].items():
        lines.append(f"| {name} | {v['rows']} | {v['deputies']} | {v['races']} |")
    lines += [
        "",
        "The in-office split uses a proxy (a budget-year 2024 payment on one of the deputy's "
        "exploration rows) that misses some re-elected deputies.",
        "",
        "The outcome is mostly zeros: the share of rows inside h with no Pix in the late window "
        f"(both sides together) is {_fmt(rep['zero_share'])}.",
        "",
        "## Checks",
        "",
        f"- `checks.terms_gap` = {_fmt(chk['terms_gap'])} (raises above 1e-8); "
        f"`checks.gate_rows_gap` = {_fmt(chk['gate_rows_gap'])} against the gate's rows inside h "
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

        def read(name: str, columns: list[str]) -> pl.DataFrame:
            local = fetch(_paths("amendments_panel", rf"{name}\.parquet$")[0])
            frame = pl.read_parquet(local, columns=columns)
            local.unlink()
            return frame

        # the gate's readers restrict as they read; this second `restrict` changes nothing and
        # states the rule in this script
        panel = restrict(read_panel(read, half), half)
        local = fetch(_paths("amendments_monthly_2024", r"monthly_B\.parquet$")[0])
        monthly = restrict(read_monthly(local, half), half)
        local.unlink()
    prepared, draws = prepare_rows(panel, monthly)
    results = build_results(prepared, draws, h, record_rows=gate_rows(RUNS))
    write_figure(prepared, h, args.out_dir)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
