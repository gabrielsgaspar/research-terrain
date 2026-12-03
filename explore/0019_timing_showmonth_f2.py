"""Fork f2 of campaign 0020, step s7: the main run with payments dated by the show's month.

Idea 0019 (`research/ideas/0019-show-timing.md`), campaign
`research/campaigns/0020-show-timing/campaign.md`, fork file `forks/f2.md` (a `measure` fork of
step s4), decisions 0001 and 0011 (exploration half; Paraná is in the non-Amazon list) and 0015
(forks). It is `explore/0019_timing_main.py` with one change: a payment counts in the month of its
`show_date`, not in its commitment month `ym`, and a payment with no show date is left out. Art. 75
of Lei 9.504/1997 applies on the date of the show. It reads `tcepr_shows_panel`
(`commitments.parquet` and `towns.parquet`) and restricts both to the exploration half right after
reading. Everything else is the parent's rule. Nothing on the exploration half is a finding.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import tempfile
import warnings
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import polars as pl

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.poisson import fepois
from terrain.storage import GCSStore

REPO = Path(__file__).resolve().parents[1]
MANIFESTS = REPO / "data" / "manifests" / "build"

COMMITMENT_COLUMNS = ["cd_ibge", "ym", "vl_net", "fully_reversed", "verdict", "show_date"]
TOWN_COLUMNS = ["cd_ibge", "year", "eligible"]

MAIN = (2016, 2024)
CHECK = 2020
ONE_SHOW = "one_show"
Z_MDE = 2.8  # 1.96 + 0.84: 5% two-sided, 80% power
MDE_NONE = 99.0

# Months of the election year E (inclusive ranges). `year` is every month.
PERIODS: dict[int, dict[str, tuple[int, int]]] = {
    2016: {"early": (1, 4), "bunch": (5, 6), "disp": (7, 9), "after": (10, 12), "pre": (1, 6)},
    2024: {"early": (1, 4), "bunch": (5, 6), "disp": (7, 9), "after": (10, 12), "pre": (1, 6)},
    2020: {"early": (1, 5), "bunch": (6, 7), "disp": (8, 10), "after": (11, 12), "pre": (1, 7)},
}
ALL_PERIODS = ("year", "early", "bunch", "disp", "after", "pre")
MODELS: dict[str, list[str]] = {
    "total": ["year"],
    "cutoff": ["pre", "disp", "after"],
    "four": ["early", "bunch", "disp", "after"],
}
CONTRAST_MODELS = ("total", "cutoff")
FE = ["town_w", "cm_w"]
FE_CONTRAST = ["town_w", "cm_w_elig"]


# --- Reading (copied from explore/0019_timing_gate.py)


def _paths(manifest: str, pattern: str) -> list[str]:
    data = json.loads((MANIFESTS / f"{manifest}.json").read_text(encoding="utf-8"))
    hits = sorted(
        f["path"]
        for f in data["files"]
        if re.search(pattern, f["path"]) and not f["path"].startswith("sealed/")
    )
    if not hits:
        raise SystemExit(f"{manifest}: no file matches {pattern}")
    return hits


def load(
    read: Callable[[str, list[str]], pl.DataFrame], half: frozenset[str]
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Commitments and towns, both restricted to the exploration half on `cd_ibge`."""
    commitments = restrict(read("commitments", COMMITMENT_COLUMNS), half)
    towns = restrict(read("towns", TOWN_COLUMNS), half)
    return commitments, towns


# --- Payments and panel


def _year_expr() -> pl.Expr:
    return pl.col("ym") // 100


def show_date(df: pl.DataFrame) -> pl.Expr:
    """`show_date` as a date, parsed as `explore/0019_timing_gate.py` does."""
    show = pl.col("show_date")
    if df.schema["show_date"] == pl.Utf8:
        return show.str.to_date(strict=False)
    return show.cast(pl.Date, strict=False)


def show_month(df: pl.DataFrame) -> pl.DataFrame:
    """The fork's one change: `ym` is year x 100 + month of `show_date`; no show date, no row."""
    dated = df.with_columns(show_date(df).alias("_show")).filter(pl.col("_show").is_not_null())
    return dated.with_columns(
        (pl.col("_show").dt.year() * 100 + pl.col("_show").dt.month()).cast(pl.Int64).alias("ym")
    ).drop("_show")


def payments(df: pl.DataFrame, one_show: bool = False) -> pl.DataFrame:
    """Not fully reversed, `vl_net` > 0. Adds `year`, `month`. `one_show`: single-show rows only."""
    out = df.filter(
        ~pl.col("fully_reversed").fill_null(False)
        & (pl.col("vl_net") > 0)
        & pl.col("ym").is_not_null()
    )
    if one_show:
        out = out.filter(pl.col("verdict") == ONE_SHOW)
    return out.select(
        pl.col("cd_ibge").cast(pl.Utf8),
        _year_expr().cast(pl.Int64).alias("year"),
        (pl.col("ym") % 100).cast(pl.Int64).alias("month"),
        pl.col("vl_net").cast(pl.Float64),
    )


def dropped_reversed(df: pl.DataFrame, years: Sequence[int]) -> int:
    """Rows of the given years that `payments` drops: fully reversed, or `vl_net` <= 0."""
    bad = pl.col("fully_reversed").fill_null(False) | (pl.col("vl_net") <= 0).fill_null(False)
    return df.filter(pl.col("ym").is_not_null() & _year_expr().is_in(list(years)) & bad).height


def undated(df: pl.DataFrame, years: Sequence[int]) -> tuple[int, float]:
    """Payments of the given commitment years with no show date: their count and `vl_net` sum."""
    pay = df.filter(
        ~pl.col("fully_reversed").fill_null(False)
        & (pl.col("vl_net") > 0)
        & pl.col("ym").is_not_null()
        & _year_expr().is_in(list(years))
    )
    gone = pay.filter(show_date(df).is_null())
    return gone.height, float(gone["vl_net"].sum())


def window_years(e: int) -> list[int]:
    return [e - 1, e, e + 1]


def panel(pay: pl.DataFrame, towns: pl.DataFrame, windows: Sequence[int]) -> pl.DataFrame:
    """Town x year x month rows for each window, stacked, with outcomes, FE keys, trends, dummies.

    Rows come from `towns.parquet` (every town and year of the window, months 1-12). A trend
    column `tr_<E>` exists for every window in `windows` (0 outside its own window).
    """
    months = pl.DataFrame({"month": list(range(1, 13))}, schema={"month": pl.Int64})
    counted = pay.group_by(["cd_ibge", "year", "month"]).agg(
        pl.len().cast(pl.Int64).alias("count"), pl.col("vl_net").sum().alias("reais")
    )
    frames = []
    for e in windows:
        rows = (
            towns.select(pl.col("cd_ibge").cast(pl.Utf8), pl.col("year").cast(pl.Int64))
            .unique()
            .filter(pl.col("year").is_in(window_years(e)))
        )
        elig = (
            towns.filter(pl.col("year") == e)
            .select(
                pl.col("cd_ibge").cast(pl.Utf8),
                pl.when(pl.col("eligible"))
                .then(1)
                .when(~pl.col("eligible"))
                .then(0)
                .otherwise(None)
                .cast(pl.Int64)
                .alias("elig"),
            )
            .unique(subset="cd_ibge", keep="first")
        )
        frame = (
            rows.join(months, how="cross")
            .join(counted, on=["cd_ibge", "year", "month"], how="left")
            .join(elig, on="cd_ibge", how="left")
            .with_columns(
                pl.col("count").fill_null(0), pl.col("reais").fill_null(0.0), pl.lit(e).alias("E")
            )
            .with_columns(
                (1 + pl.col("reais")).log().alias("y_reais"),
                (pl.col("cd_ibge") + "|" + pl.col("E").cast(pl.Utf8)).alias("town_w"),
                (pl.col("month").cast(pl.Utf8) + "|" + pl.col("E").cast(pl.Utf8)).alias("cm_w"),
            )
        )
        in_year = pl.col("year") == e
        dummies = [in_year.cast(pl.Int64).alias("year_term")]
        for name, (lo, hi) in PERIODS[e].items():
            dummies.append(
                (in_year & pl.col("month").is_between(lo, hi)).cast(pl.Int64).alias(name)
            )
        frames.append(frame.with_columns(dummies))
    if not frames:
        return pl.DataFrame()
    stacked = pl.concat(frames, how="vertical_relaxed")
    # `year` is the calendar year column, so the "year" term lives in `year_term`; rename after
    # stacking so every term column carries its model name.
    stacked = stacked.rename({"year": "cal_year"}).rename({"year_term": "year"})
    return stacked.with_columns(
        [
            pl.when(pl.col("E") == e)
            .then(pl.col("cal_year") - e)
            .otherwise(0)
            .cast(pl.Int64)
            .alias(f"tr_{e}")
            for e in windows
        ]
    )


# --- Fits


def _finite(value: float | None) -> float | None:
    if value is None:
        return None
    value = float(value)
    return value if math.isfinite(value) else None


def _empty_fit() -> dict[str, Any]:
    return {"b": None, "se": None, "p": None, "path": "none", "n_obs": 0}


def fit_count(frame: pl.DataFrame, regs: list[str], coefs: list[str], fe: list[str]) -> dict:
    """One `terrain.poisson.fepois` call per coefficient; a failed fit is all nulls."""
    out: dict[str, dict[str, Any]] = {}
    for coef in coefs:
        fit = _empty_fit()
        try:
            res = fepois(frame, y="count", x=regs, fe=fe, coef=coef, cluster="cd_ibge")
            fit = {
                "b": _finite(res.b),
                "se": _finite(res.se),
                "p": _finite(res.p),
                "path": res.path,
                "n_obs": int(res.n_obs),
            }
        except Exception:  # noqa: BLE001  an empty or collinear cell is a null, not an error
            pass
        out[coef] = fit
    return out


def fit_ols(
    frame: pl.DataFrame, outcome: str, regs: list[str], coefs: list[str], fe: list[str]
) -> dict[str, dict[str, Any]]:
    """`pyfixest.feols`, clustered by `cd_ibge`; a dropped coefficient is all nulls."""
    out: dict[str, dict[str, Any]] = {c: {"b": None, "se": None, "p": None} for c in coefs}
    if frame.height == 0:
        return out
    try:
        import pyfixest as pf

        formula = f"{outcome} ~ {' + '.join(regs)} | {' + '.join(fe)}"
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            model = pf.feols(formula, data=frame, vcov={"CRV1": "cd_ibge"})
        coef, se, pvalue = model.coef(), model.se(), model.pvalue()
        for c in coefs:
            if c in coef.index:
                out[c] = {
                    "b": _finite(coef[c]),
                    "se": _finite(se[c]),
                    "p": _finite(pvalue[c]),
                }
    except Exception:  # noqa: BLE001  pyfixest raises many types; a failed fit is nulls
        pass
    return out


def _trends(windows: Sequence[int]) -> list[str]:
    return [f"tr_{e}" for e in windows]


def models_count(frame: pl.DataFrame, windows: Sequence[int], models: Sequence[str]) -> dict:
    return {m: fit_count(frame, MODELS[m] + _trends(windows), MODELS[m], FE) for m in models}


def models_ols(
    frame: pl.DataFrame, outcome: str, windows: Sequence[int], models: Sequence[str]
) -> dict:
    return {m: fit_ols(frame, outcome, MODELS[m] + _trends(windows), MODELS[m], FE) for m in models}


def contrast_frame(frame: pl.DataFrame, windows: Sequence[int]) -> pl.DataFrame:
    """Town-windows with a known `elig`; adds `<term>_elig`, `tr_<E>_elig` and `cm_w_elig`."""
    known = frame.filter(pl.col("elig").is_not_null())
    return known.with_columns(
        [(pl.col(t) * pl.col("elig")).alias(f"{t}_elig") for t in ALL_PERIODS]
        + [(pl.col(t) * pl.col("elig")).alias(f"{t}_elig") for t in _trends(windows)]
        + [(pl.col("cm_w") + "|" + pl.col("elig").cast(pl.Utf8)).alias("cm_w_elig")]
    )


def contrast(frame: pl.DataFrame, windows: Sequence[int]) -> dict[str, Any]:
    cf = contrast_frame(frame, windows)
    trends = _trends(windows)
    out: dict[str, Any] = {"count": {}, "reais": {}}
    for m in CONTRAST_MODELS:
        terms = MODELS[m]
        regs = terms + [f"{t}_elig" for t in terms] + trends + [f"{t}_elig" for t in trends]
        coefs = [f"{t}_elig" for t in terms]
        counts = fit_count(cf, regs, coefs, FE_CONTRAST)
        reais = fit_ols(cf, "y_reais", regs, coefs, FE_CONTRAST)
        out["count"][m] = {t: _bsp(counts[f"{t}_elig"]) for t in terms}
        out["reais"][m] = {t: _bsp(reais[f"{t}_elig"]) for t in terms}
    towns = cf.select("town_w", "elig").unique()
    out["town_windows_eligible"] = towns.filter(pl.col("elig") == 1).height
    out["town_windows_term_limited"] = towns.filter(pl.col("elig") == 0).height
    return out


def _bsp(fit: dict[str, Any]) -> dict[str, Any]:
    return {"b": fit["b"], "se": fit["se"], "p": fit["p"]}


def _all_finite(blocks: Sequence[dict]) -> bool:
    for block in blocks:
        for model in block.values():
            for fit in model.values():
                if any(fit[k] is None for k in ("b", "se", "p")):
                    return False
    return True


def power(estimates: dict[str, Any]) -> dict[str, Any]:
    se_pre = estimates["count"]["cutoff"]["pre"]["se"]
    mde = MDE_NONE
    if se_pre is not None:
        try:
            mde = math.exp(Z_MDE * se_pre) - 1
        except OverflowError:
            mde = MDE_NONE
    return {"se_pre": se_pre, "mde_share": mde}


# --- Results


def build_results(commitments: pl.DataFrame, towns: pl.DataFrame) -> dict[str, Any]:
    """Nested dicts, so a kill rule's dotted path (`power.mde_share`) resolves."""
    all_windows = [*MAIN, CHECK]
    years = sorted({y for e in all_windows for y in window_years(e)})
    main_years = sorted({y for e in MAIN for y in window_years(e)})
    # Undated payments are counted by commitment year, the only year they have.
    n_undated, reais_undated = undated(commitments, main_years)
    reais_pool = float(
        commitments.filter(
            ~pl.col("fully_reversed").fill_null(False)
            & (pl.col("vl_net") > 0)
            & pl.col("ym").is_not_null()
            & _year_expr().is_in(main_years)
        )["vl_net"].sum()
    )
    # The fork's one change: from here on `ym` is the show month.
    by_show = show_month(commitments)
    in_years = by_show.filter(_year_expr().is_in(years))
    pay = payments(in_years)
    pay_one = payments(in_years, one_show=True)

    main = panel(pay, towns, MAIN)
    main_one = panel(pay_one, towns, MAIN)
    y2020 = panel(pay, towns, [CHECK])

    est_count = models_count(main, MAIN, MODELS)
    est_reais = models_ols(main, "y_reais", MAIN, MODELS)
    est_count_out = {m: {t: dict(f) for t, f in fits.items()} for m, fits in est_count.items()}
    est_reais_out = {m: {t: _bsp(f) for t, f in fits.items()} for m, fits in est_reais.items()}
    estimates = {
        "count": est_count_out,
        "reais": est_reais_out,
        "finite": _all_finite([est_count_out, est_reais_out]),
    }
    levels_fit = models_ols(main, "count", MAIN, ("total", "four"))
    levels = {
        m: {t: {"b": f["b"], "se": f["se"]} for t, f in fits.items()}
        for m, fits in levels_fit.items()
    }
    one_show = models_count(main_one, MAIN, MODELS)
    checks = {
        "one_show": {"count": {m: {t: _bsp(f) for t, f in v.items()} for m, v in one_show.items()}},
        "y2020": {
            "count": {
                m: {t: _bsp(f) for t, f in v.items()}
                for m, v in models_count(y2020, [CHECK], MODELS).items()
            },
            "reais": {
                m: {t: _bsp(f) for t, f in v.items()}
                for m, v in models_ols(y2020, "y_reais", [CHECK], MODELS).items()
            },
        },
    }
    sums = main.group_by("town_w").agg(pl.col("count").sum().alias("n"))
    sample = {
        "towns": main["cd_ibge"].n_unique() if main.height else 0,
        "town_months": main.height,
        "payments": pay.filter(pl.col("year").is_in(main_years)).height,
        "payments_one_show": pay_one.filter(pl.col("year").is_in(main_years)).height,
        "dropped_reversed": dropped_reversed(by_show, main_years),
        "zero_town_windows": sums.filter(pl.col("n") == 0).height,
        "payments_undated": n_undated,
        "share_reais_dated": (1.0 - reais_undated / reais_pool) if reais_pool > 0 else None,
    }
    return {
        "estimates": estimates,
        "power": power(estimates),
        "levels": levels,
        "contrast": contrast(main, MAIN),
        "checks": checks,
        "sample": sample,
    }


# --- Summary


def _f(value: float | None, digits: int = 4) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def _block(title: str, sign: dict[str, str], block: dict[str, dict[str, Any]]) -> list[str]:
    lines = [f"**{title}**", ""]
    for term, fit in block.items():
        note = f" (declared sign: {sign[term]})" if term in sign else ""
        p = f", p {_f(fit['p'])}" if "p" in fit else ""
        lines.append(f"- `{term}`: b {_f(fit['b'])}, se {_f(fit['se'])}{p}{note}")
    lines.append("")
    return lines


def summarize(results: dict[str, Any]) -> str:
    sign = {
        "bunch": "positive",
        "pre": "positive",
        "disp": "negative",
        "year": "positive if the rule adds spending, near 0 if it only moves it",
    }
    contrast_sign = {t: "positive" for t in ALL_PERIODS}
    est, pw, lv = results["estimates"], results["power"], results["levels"]
    ct, ck, sm = results["contrast"], results["checks"], results["sample"]
    lines = [
        "Fork f2 of campaign 0020 (idea 0019) on the exploration half only. Payments are dated "
        "by the month of the show, not of the commitment; payments with no show date are left "
        "out. Per town and month, show payments of 2016 and 2024 against the neighbouring "
        "years. The result is not a finding.",
        "",
        "## Estimates (count: Poisson coefficient; reais: ln(1 + reais), OLS)",
        "",
    ]
    for outcome in ("count", "reais"):
        for model in MODELS:
            lines += _block(f"{outcome}, model {model}", sign, est[outcome][model])
    lines += [
        f"- All estimates finite: {est['finite']}.",
        "",
        "## Power",
        "",
        f"- Standard error of `pre` (count, cutoff model): {_f(pw['se_pre'])}.",
        f"- Realised minimum detectable effect share: {_f(pw['mde_share'])} "
        "(99 means no information).",
        "",
        "## Levels (payments per town and month, descriptive)",
        "",
    ]
    for model in ("total", "four"):
        lines += _block(f"levels, model {model}", sign, lv[model])
    lines += [
        "## Contrast (eligible minus term-limited)",
        "",
        f"- Town-windows: eligible {ct['town_windows_eligible']}, term-limited "
        f"{ct['town_windows_term_limited']}.",
        "",
    ]
    for outcome in ("count", "reais"):
        for model in CONTRAST_MODELS:
            lines += _block(f"contrast {outcome}, model {model}", contrast_sign, ct[outcome][model])
    lines += ["## Checks", ""]
    for model in MODELS:
        lines += _block(
            f"single-show payments, count, model {model}", sign, ck["one_show"]["count"][model]
        )
    for outcome in ("count", "reais"):
        for model in MODELS:
            lines += _block(
                f"2020 alone, {outcome}, model {model}", sign, ck["y2020"][outcome][model]
            )
    lines += [
        "## Sample",
        "",
        f"- Towns {sm['towns']}, town-months {sm['town_months']}, payments {sm['payments']} "
        f"(single-show {sm['payments_one_show']}), dropped as reversed or not positive "
        f"{sm['dropped_reversed']}, town-windows with no payment {sm['zero_town_windows']} "
        "(the Poisson fit drops them).",
        f"- Payments dated by show month. Payments with no show date, left out: "
        f"{sm['payments_undated']}. Share of reais with a show date: "
        f"{_f(sm['share_reais_dated'])}.",
        "",
        "## Reading",
        "",
        "- This is the exploration half only. Nothing here is a finding.",
        "- 2020 is a check inside the COVID months; it is fitted alone and never pooled.",
        "- The later neighbour year (2017 and 2025) is a new mayor's first year.",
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

        commitments, towns = load(read, half)
    results = build_results(commitments, towns)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
