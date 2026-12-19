"""Main run for rebuilding after rain: town spending on five functions in the year of extreme rain.

Idea 0046 (`research/ideas/0046-rebuilding-after-rain.md`, "Prediction", "Design" and its kill
criteria), decisions 0001, 0007 and 0011, campaign
`research/campaigns/0044-rebuilding-after-rain/campaign.md`, step s3 (its run is s4). The national
exploration half only: every frame is restricted right after it is read. The gate's script
(`explore/0046_rebuild_gate.py`) is loaded as it is, never copied.

The one declared estimate is b, the `ext_t` term of `y ~ ext_t + ext_lag | cd_ibge + uf_year` on
2019-2024, with its realised MDE and its reading. Everything else is reported, not tested. Nothing
on the exploration half is a finding.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import sys
import tempfile
import warnings
from pathlib import Path
from typing import Any

import polars as pl

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.power import mde_from_se
from terrain.storage import GCSStore

REPO = Path(__file__).resolve().parents[1]
RUNS = REPO / "research" / "explore-runs" / "0046"


def _load(name: str, file: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, REPO / "explore" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


gate0046 = _load("gate0046", "0046_rebuild_gate.py")

GateError = gate0046.GateError
FUNCTIONS = gate0046.FUNCTIONS
SMALLEST = gate0046.SMALLEST
shocks = gate0046.shocks
add_terms = gate0046.add_terms
flag_rows = gate0046.flag_rows
_clean = gate0046._clean
_paths = gate0046._paths

YEARS = (2019, 2024)
ELECTION_YEARS = (2020, 2024)
DRY = -2.0  # spi12_min at or below this is a dry year
Z95 = 1.959964
READING_P = 0.05
GATE_HEADER = "# 0046_rebuild_gate, run "
DECLARED = "y ~ ext_t + ext_lag | cd_ibge + uf_year"
SUFFIXES = ["06", "15", "16", "17", "26"]
_NAN = math.nan


# --- Reading


def check_years(frame: pl.DataFrame) -> None:
    if frame.height and not frame["year"].is_between(*YEARS).all():
        raise GateError("a loaded year is outside 2019-2024")
    if frame.select(pl.struct("cd_ibge", "year").is_duplicated().any()).item():
        raise GateError("a town and year repeat in the panel")


def read_rows(path: Path, half: frozenset[str]) -> pl.DataFrame:
    """2019-2024 rows of `town_year.parquet`, restricted to the half right after the read."""
    frame = (
        pl.scan_parquet(path)
        .filter(pl.col("year").is_between(*YEARS))
        .select(
            pl.col("cd_ibge").cast(pl.Utf8),
            "uf",
            pl.col("year").cast(pl.Int64),
            "reported",
            "population",
            "total_spending",
            *FUNCTIONS,
        )
        .collect()
    )
    frame = restrict(frame, half)
    check_years(frame)
    return frame


# --- Rows and outcomes


def lpc(amount: pl.Expr) -> pl.Expr:
    """ln(1 + max(0, amount) / population)."""
    return (amount.cast(pl.Float64).clip(lower_bound=0.0) / pl.col("population")).log1p()


def prepare(panel: pl.DataFrame, shock: pl.DataFrame) -> pl.DataFrame:
    """Fit rows with the shock terms and every outcome (see the issue's "Outcomes")."""
    check_years(panel)
    frame = panel.with_columns(pl.any_horizontal(pl.col(FUNCTIONS).is_null()).alias("fn_missing"))
    frame = flag_rows(add_terms(frame, shock, {"ext_t": 0, "ext_lag": -1}), ["ext_t", "ext_lag"])
    rows = frame.filter(pl.col("fit"))
    spi = shock.select("cd_ibge", "year", "spi12_min")
    rows = rows.join(spi, on=["cd_ibge", "year"], how="left")
    fsum = pl.sum_horizontal([pl.col(f).cast(pl.Float64) for f in FUNCTIONS])
    total = pl.col("total_spending").cast(pl.Float64)
    elec = pl.col("year").is_in(list(ELECTION_YEARS)).cast(pl.Float64)
    rows = rows.with_columns(fsum.alias("fsum")).with_columns(
        (pl.col("uf") + "_" + pl.col("year").cast(pl.Utf8)).alias("uf_year"),
        pl.col("ext_t").cast(pl.Float64),
        pl.col("ext_lag").cast(pl.Float64),
        pl.when(pl.col("spi12_min").is_null())
        .then(None)
        .otherwise((pl.col("spi12_min") <= DRY).cast(pl.Float64))
        .alias("dry_t"),
        elec.alias("elec"),
        (pl.col("fsum") < 0).alias("negative"),
        lpc(pl.col("fsum")).alias("y"),
        *(lpc(pl.col(f"fn_{s}")).alias(f"y_{s}") for s in SUFFIXES),
        pl.when(total.is_not_null()).then(lpc(total)).otherwise(None).alias("ln_total"),
        pl.when(total > 0).then(pl.col("fsum") / total).otherwise(None).alias("share"),
        (pl.col("fsum").clip(lower_bound=0.0) / pl.col("population")).alias("level"),
    )
    return rows.with_columns((pl.col("ext_t") * pl.col("elec")).alias("ext_x_elec"))


# --- Fits


def _feols(rows: pl.DataFrame, formula: str, cluster: str) -> Any:
    import pyfixest as pf

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return pf.feols(formula, data=rows, vcov={"CRV1": cluster})


def fit_terms(
    rows: pl.DataFrame, formula: str, cluster: str, terms: list[str]
) -> dict[str, dict[str, float]]:
    """{term: {b, se, p}} for `terms`; the outcome is the formula's left side.

    Rows with a null in any column the formula uses are dropped first. Raises `GateError` if no row
    is left, a term has no variation, the fit fails or a term is dropped. A zero or non-finite
    standard error gives NaN (and a NaN p-value).
    """
    lhs, rhs = formula.split("~", 1)
    used = [lhs.strip(), *(t.strip() for t in rhs.split("|")[0].split("+"))]
    rows = rows.drop_nulls([c for c in used if c in rows.columns])
    if rows.height == 0:
        raise GateError("no rows")
    for term in terms:
        if rows[term].n_unique() < 2:
            raise GateError(f"{term} has no variation")
    try:
        model = _feols(rows, formula, cluster)
        names = list(model._coefnames)  # ty: ignore[unresolved-attribute]  # pyfixest private
        coef, se, pval = model.coef(), model.se(), model.pvalue()
    except Exception as exc:  # any failure of the fit is a stop, not a crash
        raise GateError(f"the fit failed ({type(exc).__name__})") from exc
    out: dict[str, dict[str, float]] = {}
    for term in terms:
        if term not in names:
            raise GateError("a term was dropped by the fit")
        s = float(se[term])
        if math.isfinite(s) and s > 0:
            out[term] = {"b": float(coef[term]), "se": s, "p": float(pval[term])}
        else:
            out[term] = {"b": float(coef[term]), "se": _NAN, "p": _NAN}
    out["_n"] = {"b": float(rows.height), "se": _NAN, "p": _NAN}
    return out


def _line(fit: dict[str, dict[str, float]], term: str) -> dict[str, float]:
    t = fit[term]
    return {"b": t["b"], "se": t["se"], "p": t["p"], "n_rows": int(fit["_n"]["b"])}


def _nan_line() -> dict[str, float]:
    return {"b": _NAN, "se": _NAN, "p": _NAN, "n_rows": 0}


def _try_line(rows: pl.DataFrame, formula: str, term: str) -> dict[str, float]:
    """A reported line: a fit that cannot be made gives NaNs (so `estimates.finite` is false)."""
    try:
        return _line(fit_terms(rows, formula, "cd_ibge", [term]), term)
    except GateError:
        return _nan_line()


def cumulative_line(rows: pl.DataFrame) -> dict[str, float]:
    """b + b_lag of the declared fit, with its SE and p.

    The model is refitted on the sum and the difference of the two terms, which spans the same
    column space: the coefficient on the sum is (b + b_lag) / 2, so b + b_lag, its SE and p come
    from the same clustered variance matrix of the declared fit, rotated.
    """
    both = rows.with_columns(
        (pl.col("ext_t") + pl.col("ext_lag")).alias("ext_sum"),
        (pl.col("ext_t") - pl.col("ext_lag")).alias("ext_diff"),
    )
    try:
        fit = fit_terms(both, "y ~ ext_sum + ext_diff | cd_ibge + uf_year", "cd_ibge", ["ext_sum"])
    except GateError:
        return _nan_line()
    half = fit["ext_sum"]
    return {"b": 2 * half["b"], "se": 2 * half["se"], "p": half["p"], "n_rows": int(fit["_n"]["b"])}


# --- Reading, power, checks


def inside_band(ci_low: float, ci_high: float) -> int:
    """1 if the 95% interval lies strictly inside +-0.0953, else 0 (NaN gives 0)."""
    return int(ci_low > -SMALLEST and ci_high < SMALLEST)


def reading(b: float, p: float, inside: int) -> str:
    """Idea 0046's fixed reading; the first that holds wins."""
    if b > 0 and p < READING_P:  # a NaN compares false
        return "consistent"
    if b < 0 and p < READING_P:
        return "opposite"
    if inside == 1:
        return "against"
    return "undecided"


def power_block(se_town: float, se_state: float) -> dict[str, float]:
    ok = math.isfinite(se_town) and math.isfinite(se_state)
    se = max(se_town, se_state) if ok else _NAN
    mde = _NAN
    if ok and se > 0:
        try:
            mde = float(mde_from_se(se))
        except ValueError:
            mde = _NAN
    return {
        "se_town": se_town,
        "se_state": se_state,
        "se": se,
        "mde": mde,
        "smallest_effect": SMALLEST,
        "margin": mde / SMALLEST,
    }


def find_gate_record(directory: Path) -> Path | None:
    """The newest `<id>.md` in `directory` that is a gate record and has `<id>.json` beside it.

    A gate record's first line starts with `# 0046_rebuild_gate, run `. Ids are run numbers, so the
    largest is the newest. None if there is none.
    """
    found: list[tuple[int, Path]] = []
    for md in Path(directory).glob("*.md"):
        if not md.stem.isdigit() or not md.with_suffix(".json").is_file():
            continue
        first = md.read_text(encoding="utf-8").split("\n", 1)[0]
        if first.startswith(GATE_HEADER):
            found.append((int(md.stem), md))
    return max(found)[1] if found else None


def gate_fit_rows(directory: Path) -> int | None:
    """`coverage.fit_rows` of the gate's latest record, None if there is no record."""
    record = find_gate_record(directory)
    if record is None:
        return None
    data = json.loads(record.with_suffix(".json").read_text(encoding="utf-8"))
    value = data.get("coverage", {}).get("fit_rows")
    return None if value is None else int(value)


# --- Results


def _all_finite(value: Any) -> bool:
    if isinstance(value, dict):
        return all(_all_finite(v) for v in value.values())
    if isinstance(value, bool):
        return True
    return isinstance(value, (int, float)) and math.isfinite(value)


def build_results(
    panel: pl.DataFrame, shock: pl.DataFrame, gate_rows: int | None = None
) -> tuple[dict[str, Any], pl.DataFrame]:
    """Everything the run reports, from frames already restricted to the exploration half."""
    rows = prepare(panel, shock)
    terms = ["ext_t", "ext_lag"]
    town = fit_terms(rows, DECLARED, "cd_ibge", terms)
    state = fit_terms(rows, DECLARED, "uf", terms)
    b, se, p = town["ext_t"]["b"], town["ext_t"]["se"], town["ext_t"]["p"]
    low, high = b - Z95 * se, b + Z95 * se
    inside = inside_band(low, high)
    n_rows = int(rows.height)
    contrast = {
        "b": b,
        "se": se,
        "ci_low": low,
        "ci_high": high,
        "p": p,
        "se_state": state["ext_t"]["se"],
        "p_state": state["ext_t"]["p"],
        "inside_band": inside,
        "mean_level": float(rows["level"].mean()),  # ty: ignore[invalid-argument-type]  # polars
        "n_rows": n_rows,
        "n_towns": int(rows["cd_ibge"].n_unique()),
        "shocked_rows": int(rows.filter(pl.col("ext_t") == 1).height),
    }
    power = power_block(se, state["ext_t"]["se"])

    reported = {
        "cumulative": cumulative_line(rows),
        "by_function": {
            s: _try_line(rows, f"y_{s} ~ ext_t + ext_lag | cd_ibge + uf_year", "ext_t")
            for s in SUFFIXES
        },
        "share": _try_line(rows, "share ~ ext_t + ext_lag | cd_ibge + uf_year", "ext_t"),
        "ln_total": _try_line(rows, "ln_total ~ ext_t + ext_lag | cd_ibge + uf_year", "ext_t"),
        "drought": _try_line(rows, "y ~ ext_t + ext_lag + dry_t | cd_ibge + uf_year", "dry_t"),
        "election": _try_line(
            rows, "y ~ ext_t + ext_lag + ext_x_elec | cd_ibge + uf_year", "ext_x_elec"
        ),
    }
    by_year = {
        str(y): {
            "rows": int(rows.filter(pl.col("year") == y).height),
            "shocked": int(rows.filter((pl.col("year") == y) & (pl.col("ext_t") == 1)).height),
        }
        for y in range(YEARS[0], YEARS[1] + 1)
    }
    counts = {
        "rows": n_rows,
        "towns": contrast["n_towns"],
        "shocked_rows": contrast["shocked_rows"],
        "ext_lag_rows": int(rows.filter(pl.col("ext_lag") == 1).height),
        "negative_sums": int(rows["negative"].sum()),
        "share_rows": int(rows["share"].is_not_null().sum()),
        "by_year": by_year,
    }
    gap = None if gate_rows is None else abs(n_rows - gate_rows)
    finite = _all_finite(contrast) and _all_finite(power) and _all_finite(reported)
    results = _clean(
        {
            "years": list(YEARS),
            "counts": counts,
            "checks": {"gate_rows_gap": gap},
            "contrast": contrast,
            "power": power,
            "smallest_effect": SMALLEST,
            "reading": reading(b, p, inside),
            "reported": reported,
            "estimates": {"finite": finite},
        }
    )
    return results, rows


# --- Figure


def write_figure(results: dict[str, Any], out_dir: Path) -> Path:
    from terrain.style import configure, save_png

    plt = configure()
    labels = ["b (five functions)", *(f"fn_{s}" for s in SUFFIXES)]
    lines = [results["contrast"], *(results["reported"]["by_function"][s] for s in SUFFIXES)]
    fig, ax = plt.subplots(figsize=(6.5, 3.6))
    for i, line in enumerate(lines):
        b, se = line.get("b"), line.get("se")
        if b is None:
            continue
        half = Z95 * se if se is not None else 0.0
        ax.errorbar(b, i, xerr=half, fmt="o", markersize=4, capsize=2)
    ax.axvline(0.0, color="grey", linewidth=0.8, linestyle="--")
    for x in (-SMALLEST, SMALLEST):
        ax.axvline(x, color="grey", linewidth=0.8, linestyle=":")
    ax.set_yticks(range(len(labels)), labels)
    ax.invert_yaxis()
    ax.set_xlabel("Term on ext_t, ln(1 + reais per inhabitant), 95% interval")
    ax.set_title("Extreme rain in year t, 2019-2024")
    fig.text(0.01, 0.0, "exploration half, not a finding", fontsize=7, va="top")
    return save_png(fig, out_dir / "figures" / "coefficients.png")


# --- Summary


def _fmt(value: float | None, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def summarize(results: dict[str, Any], run_id: str) -> str:
    c, pw, rep, n = (results[k] for k in ("contrast", "power", "reported", "counts"))
    rows = [("Cumulative (b + b_lag)", rep["cumulative"])]
    rows += [(f"Function {s}", rep["by_function"][s]) for s in SUFFIXES]
    rows += [
        ("Share of total spending", rep["share"]),
        ("ln(1 + total per inhabitant)", rep["ln_total"]),
        ("Dry year (dry_t)", rep["drought"]),
        ("ext_t x election year", rep["election"]),
    ]
    table = [
        "| Line | b | SE | p | Rows |",
        "|---|---|---|---|---|",
        *(
            f"| {name} | {_fmt(v['b'])} | {_fmt(v['se'])} | {_fmt(v['p'])} | {v['n_rows']} |"
            for name, v in rows
        ),
    ]
    return "\n".join(
        [
            f"# 0046_rebuild_main, run {run_id}",
            "",
            "Main run of idea 0046 (campaign 0044, s3): national exploration half, 2019-2024.",
            "",
            "## Declared estimate",
            "",
            f"- b (contrast.b, the `ext_t` term) = {_fmt(c['b'])}; 95% interval "
            f"[{_fmt(c['ci_low'])}, {_fmt(c['ci_high'])}]; SE town {_fmt(c['se'])}, p "
            f"{_fmt(c['p'])}; SE state {_fmt(c['se_state'])}, p {_fmt(c['p_state'])}.",
            f"- MDE (power.mde) = {_fmt(pw['mde'])} against the smallest effect {SMALLEST}; "
            f"margin {_fmt(pw['margin'])}.",
            f"- Inside the band (contrast.inside_band) = {c['inside_band']}.",
            f"- Reading: {results['reading']}.",
            f"- {c['n_rows']} rows, {c['n_towns']} towns, {c['shocked_rows']} shocked rows; mean "
            f"level {_fmt(c['mean_level'])} reais per inhabitant; negative sums set to 0: "
            f"{n['negative_sums']}.",
            f"- Rows against the gate's record (checks.gate_rows_gap): "
            f"{results['checks']['gate_rows_gap']}.",
            "",
            "## Reported, not tested",
            "",
            *table,
            "",
            "The shock is a month above the town's own 1981-2010 99th percentile, which is not "
            "always a disaster, so b is biased toward zero. Only b is tested; the other lines are "
            "reported. Nothing on the exploration half is a finding.",
            "",
            f"All numbers finite (estimates.finite): {results['estimates']['finite']}.",
        ]
    )


# --- Entry point


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    half = exploration_municipalities(store, national=True)
    rain_path = _paths("rain_exposure", r"(^|/)rain_monthly\.parquet$")
    panel_path = _paths("function_spending_panel", r"(^|/)town_year\.parquet$")
    with tempfile.TemporaryDirectory() as tmp:
        local_rain = Path(tmp) / "rain_monthly.parquet"
        store.download(rain_path, local_rain)
        shock = shocks(pl.read_parquet(local_rain), half)
        local_rain.unlink()
        local_panel = Path(tmp) / "town_year.parquet"
        store.download(panel_path, local_panel)
        panel = read_rows(local_panel, half)
        local_panel.unlink()
    results, _ = build_results(panel, shock, gate_fit_rows(RUNS))
    write_figure(results, args.out_dir)
    summary = summarize(results, os.environ.get("GITHUB_RUN_ID", "local"))
    write_results(args.out_dir, summary, results)


if __name__ == "__main__":
    main()
