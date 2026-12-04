"""Main run for idea 0027: the January-April rise in election-year show payments (campaign 0028).

Idea 0027 (`research/ideas/0027-show-early-rise.md`, "Design"), campaign
`research/campaigns/0028-show-early-rise/campaign.md` (its run is step s4), decisions 0001 and 0011
(exploration half only; Paraná is in the non-Amazon list). It reuses campaign 0020's main script
(`explore/0019_timing_main.py`) through `importlib` and leaves that file unchanged. On the windows
2015-2017 and 2023-2025 it asks where in January-April the election-year excess sits: in the
Carnival months (February-March) or in January and April, and under re-election-eligible or
term-limited mayors. The kill rules of s4 read `power.mde_share` and `estimates.finite`. The idea
was formed after campaign 0020 saw the rise on this half, so nothing here is a finding.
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

import polars as pl

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.storage import GCSStore

REPO = Path(__file__).resolve().parents[1]


def _load_script(name: str, file: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, REPO / "explore" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


parent = _load_script("early_main_parent_timing_main", "0019_timing_main.py")

load = parent.load
payments = parent.payments
panel = parent.panel
fit_count = parent.fit_count
window_years = parent.window_years
_paths = parent._paths
Z_MDE = parent.Z_MDE
MDE_NONE = parent.MDE_NONE

WINDOWS = [2016, 2024]
TRENDS = [f"tr_{e}" for e in WINDOWS]
FE = ["town_w", "cm_w"]
FE_CONTRAST = ["town_w", "cm_w_elig"]
MONTH_TERMS = [f"m{k}" for k in range(1, 13)]
MODELS: dict[str, list[str]] = {
    "four": ["early", "bunch", "disp", "after"],
    "carnival": ["early", "carn", "bunch", "disp", "after"],
    "monthly": MONTH_TERMS,
}
CONTRAST_MODELS = ("four", "carnival")
# The coefficients reported from each contrast model.
CONTRAST_COEFS = {
    "four": ["early", "early_elig"],
    "carnival": ["carn", "carn_elig", "early_elig"],
}
MONTH_NAMES = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]


def load_half(
    read: Callable[[str, list[str]], pl.DataFrame], half: frozenset[str]
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Commitments and towns, both restricted to the exploration half on `cd_ibge`."""
    commitments, towns = load(read, half)
    return restrict(commitments, half), restrict(towns, half)


# --- Terms


def add_terms(frame: pl.DataFrame) -> pl.DataFrame:
    """Adds `carn` (February-March of E) and `m1` to `m12` (that month of E); 0 elsewhere."""
    in_year = pl.col("cal_year") == pl.col("E")
    month = pl.col("month")
    terms = [(in_year & month.is_in([2, 3])).cast(pl.Int64).alias("carn")]
    terms += [(in_year & (month == k)).cast(pl.Int64).alias(f"m{k}") for k in range(1, 13)]
    return frame.with_columns(terms)


def contrast_frame(frame: pl.DataFrame) -> pl.DataFrame:
    """Town-windows with a known `elig`; adds `<term>_elig` per term and trend, and `cm_w_elig`."""
    known = frame.filter(pl.col("elig").is_not_null())
    names = [*MODELS["carnival"], *TRENDS]
    return known.with_columns(
        [(pl.col(t) * pl.col("elig")).alias(f"{t}_elig") for t in names]
        + [(pl.col("cm_w") + "|" + pl.col("elig").cast(pl.Utf8)).alias("cm_w_elig")]
    )


# --- Fits


def _bsp(fit: dict[str, Any]) -> dict[str, Any]:
    return {"b": fit["b"], "se": fit["se"], "p": fit["p"]}


def fit_models(frame: pl.DataFrame) -> dict[str, dict[str, Any]]:
    return {m: fit_count(frame, terms + TRENDS, terms, FE) for m, terms in MODELS.items()}


def contrast(frame: pl.DataFrame) -> dict[str, Any]:
    cf = contrast_frame(frame)
    out: dict[str, Any] = {}
    for m in CONTRAST_MODELS:
        terms = MODELS[m]
        regs = terms + [f"{t}_elig" for t in terms] + TRENDS + [f"{t}_elig" for t in TRENDS]
        fits = fit_count(cf, regs, CONTRAST_COEFS[m], FE_CONTRAST)
        out[m] = {c: _bsp(fits[c]) for c in CONTRAST_COEFS[m]}
    towns = cf.select("town_w", "elig").unique()
    out["town_windows_eligible"] = towns.filter(pl.col("elig") == 1).height
    out["town_windows_term_limited"] = towns.filter(pl.col("elig") == 0).height
    return out


def _is_finite(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def all_finite(node: Any) -> bool:
    """True when every `b`, `se` and `p` found anywhere under `node` is a finite number."""
    if not isinstance(node, dict):
        return True
    if "b" in node and "se" in node:
        return all(_is_finite(node.get(k)) for k in ("b", "se", "p"))
    return all(all_finite(v) for v in node.values())


def power(estimates: dict[str, Any]) -> dict[str, Any]:
    se = estimates["four"]["early"]["se"]
    mde = MDE_NONE
    if se is not None and math.isfinite(se):
        try:
            mde = math.exp(Z_MDE * se) - 1
        except OverflowError:
            mde = MDE_NONE
    return {"se_early": se, "mde_share": mde}


# --- Results


def build_results(commitments: pl.DataFrame, towns: pl.DataFrame) -> dict[str, Any]:
    """Nested dicts, so a kill rule's dotted path (`power.mde_share`) resolves."""
    pay = payments(commitments)
    main = add_terms(panel(pay, towns, WINDOWS))
    fits = fit_models(main)
    estimates: dict[str, Any] = {m: {t: dict(f) for t, f in fs.items()} for m, fs in fits.items()}
    estimates["contrast"] = contrast(main)
    estimates["finite"] = all_finite(estimates)
    years = sorted({y for e in WINDOWS for y in window_years(e)})
    sums = main.group_by("town_w").agg(pl.col("count").sum().alias("n"))
    sample = {
        "towns": main["cd_ibge"].n_unique() if main.height else 0,
        "town_months": main.height,
        "payments": pay.filter(pl.col("year").is_in(years)).height,
        "zero_town_windows": sums.filter(pl.col("n") == 0).height,
    }
    return {"estimates": estimates, "power": power(estimates), "sample": sample}


# --- Summary


def _f(value: float | None, digits: int = 4) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def _line(label: str, fit: dict[str, Any]) -> str:
    return f"- {label}: b {_f(fit['b'])}, se {_f(fit['se'])}, p {_f(fit['p'])}"


def summarize(results: dict[str, Any]) -> str:
    est, pw, sm = results["estimates"], results["power"], results["sample"]
    ct = est["contrast"]
    lines = [
        "Main run of campaign 0028 (idea 0027) on the exploration half only. The idea was "
        "formed after campaign 0020 saw the January-April rise on this half, so nothing here "
        "is a test or a finding. Windows 2015-2017 and 2023-2025; 2020 is not used.",
        "",
        "## Main estimate: `early` (January-April of the election year, four-period model)",
        "",
        _line("`early`", est["four"]["early"]),
        f"- Standard error of `early`: {_f(pw['se_early'])}; realised minimum detectable "
        f"change {_f(pw['mde_share'])} (99 means no information).",
        f"- All estimates finite: {est['finite']}.",
        "",
        "## Carnival against January and April (`carn`, February-March)",
        "",
        _line("`carn`", est["carnival"]["carn"]),
        _line("`early` (January and April)", est["carnival"]["early"]),
        "",
        "## Monthly profile (Poisson coefficient, election-year month against neighbours)",
        "",
        "| Month | b | se | p |",
        "| --- | --- | --- | --- |",
    ]
    for k, name in enumerate(MONTH_NAMES, start=1):
        fit = est["monthly"][f"m{k}"]
        lines.append(f"| {name} | {_f(fit['b'])} | {_f(fit['se'])} | {_f(fit['p'])} |")
    lines += [
        "",
        "## Eligible against term-limited mayors",
        "",
        f"- Town-windows: eligible {ct['town_windows_eligible']}, term-limited "
        f"{ct['town_windows_term_limited']}.",
        _line("`early`, term-limited towns (four-period model)", ct["four"]["early"]),
        _line("`early`, eligible minus term-limited", ct["four"]["early_elig"]),
        _line("`carn`, term-limited towns (Carnival model)", ct["carnival"]["carn"]),
        _line("`carn`, eligible minus term-limited", ct["carnival"]["carn_elig"]),
        _line(
            "`early`, eligible minus term-limited (Carnival model)", ct["carnival"]["early_elig"]
        ),
        "",
        "## Two readings of the idea file",
        "",
        "- Carnival: the excess sits in February-March (`carn` positive) and is larger under "
        "eligible mayors (the `_elig` terms positive).",
        "- Front-loading: the excess is spread over January-April (`carn` near 0) and is as "
        "large under term-limited mayors (the `_elig` terms near 0).",
        "",
        "## Sample",
        "",
        f"- Towns {sm['towns']}, town-months {sm['town_months']}, payments {sm['payments']} "
        f"in the six window years, town-windows with no payment {sm['zero_town_windows']} "
        "(the Poisson fit drops them).",
        "",
        "## Limits",
        "",
        "- Forking paths: the idea followed what campaign 0020 saw on this half, so these "
        "numbers are not a test.",
        "- Exploration half only. The later neighbour year (2017 and 2025) is a new mayor's "
        "first year.",
        "- Carnival months move: Carnival Tuesday fell in February in 2015, 2016, 2017, 2023 and "
        "2024, and on 4 March in 2025, and payments may be committed the month before. "
        "February-March is the brief's definition; the monthly profile shows the rest.",
        "- Commitment months, not show dates; no creditor or artist field is read.",
        "- Paraná only; counts only (no reais outcome).",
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

        def read(name: str, columns: list[str]) -> pl.DataFrame:
            remote = _paths("tcepr_shows_panel", rf"{name}\.parquet$")[0]
            local = Path(tmp) / Path(remote).name
            store.download(remote, local)
            frame = pl.read_parquet(local, columns=columns)
            local.unlink()
            return frame

        commitments, towns = load_half(read, half)
    results = build_results(commitments, towns)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
