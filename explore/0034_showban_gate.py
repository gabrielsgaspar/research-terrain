"""Gate for idea 0034: covered election windows, power from odd years, the Paraná measure check and
date alignment of show payments (campaign 0034, step s3).

Idea 0034 (`research/ideas/0034-show-ban-eight-states.md`, "Design" and "Power pre-check"),
campaign `research/campaigns/0034-show-ban-eight-states/campaign.md` (its run is step s4),
decisions 0001 and 0011 (exploration half, both lists). It reads `mides_shows_panel` (`windows`,
`town_month`, `payments`) and `tcepr_shows_panel` (`commitments`) and restricts every frame to the
exploration half right after reading. It writes counts and design numbers only: no election-year
month is compared with anything and no model is fitted. `results.json` carries the fields that the
kill rules of s4 read (`coverage.town_windows_municipal`, `power.mde_share`, `measure.pr_outside`,
`dating.share_within_1m`, `estimates.finite`). Nothing on the exploration half is a finding.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import polars as pl

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.storage import GCSStore

REPO = Path(__file__).resolve().parents[1]
MANIFESTS = REPO / "data" / "manifests" / "build"

FRESH = ("MG", "SP", "RS", "CE", "PB", "PE", "RJ")
GENERAL_STATES = (*FRESH, "SC")
MUNICIPAL_E = (2004, 2008, 2012, 2016, 2024)
GENERAL_E = (2006, 2010, 2014, 2018, 2022)
ARMS = {"municipal": (FRESH, MUNICIPAL_E), "general": (GENERAL_STATES, GENERAL_E)}
MIN_CELL = 30
PR_YEARS = (2015, 2016, 2017, 2023, 2024, 2025)
RATIO_LOW, RATIO_HIGH = 0.80, 1.25

THRESHOLDS = {
    "k1_min": 1500,
    "mde_max": 0.10,
    "ratio_low": RATIO_LOW,
    "ratio_high": RATIO_HIGH,
    "within_1m_min": 0.70,
}

# 2.8 = 1.96 + 0.84: 5% two-sided, 80% power. 0.75: see the summary and the idea's Design.
Z_MDE = 2.8
VAR_FACTOR = 0.75
MDE_NONE = 99.0

WINDOW_COLUMNS = [
    "sigla_uf",
    "cd_ibge",
    "election",
    "arm",
    "months_reported",
    "covered",
    "in_design",
]
TOWN_MONTH_COLUMNS = ["sigla_uf", "cd_ibge", "year", "month", "reported", "payments"]
PAYMENT_COLUMNS = [
    "sigla_uf",
    "cd_ibge",
    "ano",
    "ym",
    "vl_net",
    "show_date",
    "payment",
    "element_rule",
    "element_from",
]
COMMITMENT_COLUMNS = ["cd_ibge", "ym", "vl_net", "fully_reversed"]

# Which build each frame comes from.
SOURCE = {
    "windows": "mides_shows_panel",
    "town_month": "mides_shows_panel",
    "payments": "mides_shows_panel",
    "commitments": "tcepr_shows_panel",
}


# --- Reading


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
) -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    """Windows, town-months, payments and commitments, each restricted to the exploration half."""
    windows = restrict(read("windows", WINDOW_COLUMNS), half)
    town_month = restrict(read("town_month", TOWN_MONTH_COLUMNS), half)
    payments = restrict(read("payments", PAYMENT_COLUMNS), half)
    commitments = restrict(read("commitments", COMMITMENT_COLUMNS), half)
    return windows, town_month, payments, commitments


# --- Coverage (k1)


def coverage(windows: pl.DataFrame) -> tuple[dict[str, Any], pl.DataFrame]:
    """Design town-windows by window, state and arm; the cell rule. Also the kept rows."""
    states_seen = set(windows["sigla_uf"].drop_nulls().unique().to_list())
    measured = [s for s in GENERAL_STATES if s in states_seen]
    unmeasured = [s for s in GENERAL_STATES if s not in states_seen]

    parts = []
    for arm, (states, elections) in ARMS.items():
        parts.append(
            windows.filter(
                pl.col("in_design").fill_null(False)
                & (pl.col("arm") == arm)
                & pl.col("sigla_uf").is_in(list(states))
                & pl.col("election").is_in(list(elections))
            ).select("sigla_uf", "cd_ibge", "election", "arm")
        )
    design = pl.concat(parts)

    by_window: dict[str, int] = {}
    by_state_window: dict[str, int] = {}
    by_state_arm: dict[str, int] = {}
    for arm, (states, elections) in ARMS.items():
        rows = design.filter(pl.col("arm") == arm)
        for e in elections:
            by_window[f"{arm}_{e}"] = rows.filter(pl.col("election") == e).height
        for s in states:
            if s not in measured:
                continue
            of_state = rows.filter(pl.col("sigla_uf") == s)
            by_state_arm[f"{s}_{arm}"] = of_state.height
            for e in elections:
                by_state_window[f"{s}_{e}"] = of_state.filter(pl.col("election") == e).height

    dropped = sorted(k for k, n in by_state_arm.items() if n < MIN_CELL)
    keep = [k for k in by_state_arm if k not in dropped]
    kept_parts = [
        design.filter((pl.col("sigla_uf") == k.split("_")[0]) & (pl.col("arm") == k.split("_")[1]))
        for k in keep
    ]
    kept = pl.concat(kept_parts) if kept_parts else design.clear()

    out = {
        "town_windows_municipal": design.filter(pl.col("arm") == "municipal").height,
        "town_windows_general": design.filter(pl.col("arm") == "general").height,
        "town_windows_municipal_kept": kept.filter(pl.col("arm") == "municipal").height,
        "town_windows_general_kept": kept.filter(pl.col("arm") == "general").height,
        "by_window": by_window,
        "by_state_window": by_state_window,
        "by_state_arm": by_state_arm,
        "cells_dropped": dropped,
        "measured": measured,
        "unmeasured": unmeasured,
    }
    return out, kept


# --- Power (k2), from odd years only


def power(
    kept: pl.DataFrame, town_month: pl.DataFrame, elections: tuple[int, ...]
) -> dict[str, float | int | None]:
    """Power of the pre-cutoff contrast, from January-June of E-1 and E+1 (odd years) only."""
    rows = kept.filter(pl.col("election").is_in(list(elections)))
    election_years = set(elections)
    odd_janjun = town_month.filter(
        pl.col("year").is_in([e + k for e in election_years for k in (-1, 1)])
        & (pl.col("month") <= 6)
    )
    counted: dict[tuple[str, int], int] = {}
    for code, year, n in (
        odd_janjun.group_by(["cd_ibge", "year"]).agg(pl.col("payments").sum()).iter_rows()
    ):
        counted[(code, year)] = int(n or 0)

    deltas: dict[int, list[int]] = {}
    levels: list[float] = []
    for code, e in rows.select("cd_ibge", "election").iter_rows():
        a = counted.get((code, e - 1), 0)
        c = counted.get((code, e + 1), 0)
        deltas.setdefault(e, []).append(c - a)
        levels.append((a + c) / 2)
    n_all = len(levels)
    n_elections = len(deltas)
    baseline = sum(levels) / n_all if n_all else None
    sd_delta: float | None = None
    se_level: float | None = None
    mde_level: float | None = None
    mde_share: float = MDE_NONE
    if n_all > n_elections:
        ss = 0.0
        for ds in deltas.values():
            m = sum(ds) / len(ds)
            ss += sum((d - m) ** 2 for d in ds)
        s2 = ss / (n_all - n_elections)
        sd_delta = math.sqrt(s2)
        se_level = math.sqrt(VAR_FACTOR * s2 / n_all)
        mde_level = Z_MDE * se_level
        if baseline is not None and baseline > 0:
            mde_share = mde_level / baseline
    return {
        "n_town_windows": n_all,
        "baseline_janjun": baseline,
        "sd_delta": sd_delta,
        "se_level": se_level,
        "mde_level": mde_level,
        "mde_share": mde_share,
    }


# --- Measure (k3), Paraná only


def _ratio(num: int, den: int) -> float | None:
    return num / den if den > 0 else None


def measure(
    town_month: pl.DataFrame, payments: pl.DataFrame, commitments: pl.DataFrame
) -> dict[str, Any]:
    """MiDES payment rows against TCE-PR commitments in Paraná town-years fully reported."""
    pr = town_month.filter(
        (pl.col("sigla_uf") == "PR")
        & pl.col("year").is_in(list(PR_YEARS))
        & pl.col("reported").fill_null(False)
    )
    full = (
        pr.group_by(["cd_ibge", "year"])
        .agg(pl.col("month").n_unique().alias("months"))
        .filter(pl.col("months") == 12)
        .select("cd_ibge", "year")
    )
    mides = (
        payments.filter((pl.col("sigla_uf") == "PR") & pl.col("payment").fill_null(False))
        .rename({"ano": "year"})
        .join(full, on=["cd_ibge", "year"], how="inner")
    )
    tcepr = (
        commitments.filter(~pl.col("fully_reversed").fill_null(False) & (pl.col("vl_net") > 0))
        .with_columns((pl.col("ym") // 100).alias("year"))
        .join(full, on=["cd_ibge", "year"], how="inner")
    )
    ratio = _ratio(mides.height, tcepr.height)
    by_year: dict[str, float | None] = {}
    for y in PR_YEARS:
        by_year[str(y)] = _ratio(
            mides.filter(pl.col("year") == y).height, tcepr.filter(pl.col("year") == y).height
        )

    by_state: dict[str, dict[str, int]] = {}
    for state in sorted(payments["sigla_uf"].drop_nulls().unique().to_list()):
        of = payments.filter(pl.col("sigla_uf") == state)
        by_state[state] = {
            "rows": of.height,
            "payments": of.filter(pl.col("payment").fill_null(False)).height,
            "element_rule": of.filter(pl.col("element_rule") == "code").height,
            "from_code": of.filter(pl.col("element_from") == "code").height,
            "from_name": of.filter(pl.col("element_from") == "name").height,
            "from_none": of.filter(pl.col("element_from") == "none").height,
        }
    return {
        "pr_town_years": full.height,
        "pr_mides": mides.height,
        "pr_tcepr": tcepr.height,
        "pr_ratio": ratio,
        "pr_outside": 1 if ratio is None or ratio < RATIO_LOW or ratio > RATIO_HIGH else 0,
        "pr_ratio_by_year": by_year,
        "by_state": by_state,
    }


# --- Dating (k4)


def _share(part: float, whole: float) -> float | None:
    return part / whole if whole > 0 else None


def dating(payments: pl.DataFrame) -> dict[str, float | int | None]:
    """Distance in months between the show date and the commitment month, odd years only."""
    show = pl.col("show_date")
    if payments.schema["show_date"] == pl.Utf8:
        show = show.str.to_date(strict=False)
    else:
        show = show.cast(pl.Date, strict=False)
    odd = payments.filter(
        pl.col("sigla_uf").is_in(list(FRESH))
        & pl.col("payment").fill_null(False)
        & (pl.col("ano") % 2 == 1)
        & pl.col("ano").is_between(2003, 2025)
    ).with_columns(show.alias("show"))
    dated = odd.filter(pl.col("show").is_not_null()).with_columns(
        (
            (pl.col("show").dt.year() * 12 + pl.col("show").dt.month())
            - ((pl.col("ym") // 100) * 12 + (pl.col("ym") % 100))
        ).alias("d")
    )

    def reais(frame: pl.DataFrame) -> float:
        return float(frame["vl_net"].cast(pl.Float64).sum() or 0.0)

    total = reais(dated)
    return {
        "rows_dated": dated.height,
        "dated_share": _share(total, reais(odd)),
        "share_within_1m": _share(reais(dated.filter(pl.col("d").abs() <= 1)), total),
        "share_same_month": _share(reais(dated.filter(pl.col("d") == 0)), total),
        "share_show_earlier": _share(reais(dated.filter(pl.col("d") < -1)), total),
        "share_show_later": _share(reais(dated.filter(pl.col("d") > 1)), total),
    }


# --- Finite (k5)


def _numbers(value: Any) -> list[Any]:
    if isinstance(value, dict):
        return [x for v in value.values() for x in _numbers(v)]
    return [value]


def finite(results: dict[str, Any]) -> bool:
    """True only if every number the rules read is a finite number (a null is not)."""
    watched = [
        results["power"],
        results["power_general"],
        results["power_difference"],
        results["measure"]["pr_ratio"],
        results["dating"]["share_within_1m"],
    ]
    for item in watched:
        for x in _numbers(item):
            if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
                return False
    return True


# --- Counts and results


def counts(windows: pl.DataFrame, payments: pl.DataFrame) -> dict[str, dict[str, int]]:
    """Towns in `windows` and payments (all years pooled) by state."""
    towns = {
        s: n
        for s, n in windows.group_by("sigla_uf").agg(pl.col("cd_ibge").n_unique()).iter_rows()
        if s is not None
    }
    pays = {
        s: n
        for s, n in payments.filter(pl.col("payment").fill_null(False))
        .group_by("sigla_uf")
        .len()
        .iter_rows()
        if s is not None
    }
    return {
        "towns_by_state": dict(sorted(towns.items())),
        "payments_by_state": dict(sorted(pays.items())),
    }


def build_results(
    windows: pl.DataFrame,
    town_month: pl.DataFrame,
    payments: pl.DataFrame,
    commitments: pl.DataFrame,
) -> dict[str, Any]:
    """Nested dicts, so a kill rule's dotted path resolves."""
    cov, kept = coverage(windows)
    p_mun = power(kept.filter(pl.col("arm") == "municipal"), town_month, MUNICIPAL_E)
    p_gen = power(kept.filter(pl.col("arm") == "general"), town_month, GENERAL_E)
    results: dict[str, Any] = {
        "thresholds": dict(THRESHOLDS),
        "coverage": cov,
        "power": p_mun,
        "power_general": p_gen,
        "power_difference": {
            "mde_share": math.hypot(
                float(p_mun["mde_share"] or MDE_NONE), float(p_gen["mde_share"] or MDE_NONE)
            )
        },
        "measure": measure(town_month, payments, commitments),
        "dating": dating(payments),
        "counts": counts(windows, payments),
    }
    results["estimates"] = {"finite": finite(results)}
    return results


# --- Summary


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.1f}%"


def _num(value: float | None, digits: int = 4) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def summarize(results: dict[str, Any]) -> str:
    c, p, g, pd_, m, d, e = (
        results[k]
        for k in (
            "coverage",
            "power",
            "power_general",
            "power_difference",
            "measure",
            "dating",
            "estimates",
        )
    )
    unmeasured = ", ".join(c["unmeasured"]) or "none"
    dropped = ", ".join(c["cells_dropped"]) or "none"
    return "\n".join(
        [
            "Gate of campaign 0034 (idea 0034) on the exploration half. Counts and design "
            "numbers only: no election-year month is compared and no model is fitted.",
            "",
            "## Coverage (k1)",
            "",
            f"- Design town-windows, municipal arm in the fresh states: "
            f"{c['town_windows_municipal']} (the number the rule reads); general arm: "
            f"{c['town_windows_general']}.",
            f"- After the cell rule (fewer than {MIN_CELL} town-windows leaves a state-arm out): "
            f"municipal {c['town_windows_municipal_kept']}, "
            f"general {c['town_windows_general_kept']}.",
            f"- Unmeasured states (no rows in the panel): {unmeasured}.",
            f"- Dropped state-arm cells: {dropped}.",
            "",
            "## Power (k2, January-June of the odd years around each election)",
            "",
            f"- Municipal: town-windows {p['n_town_windows']}; "
            f"baseline {_num(p['baseline_janjun'])} "
            f"payments per town-window; sd of the change {_num(p['sd_delta'])}.",
            f"- Standard error of the level {_num(p['se_level'])}; minimum detectable effect "
            f"{_num(p['mde_level'])} payments, or {_num(p['mde_share'])} of the baseline "
            "(99 means no information). The share is the number the rule reads.",
            f"- General arm (reported only): town-windows {g['n_town_windows']}; minimum "
            f"detectable share {_num(g['mde_share'])}. Difference between the arms: "
            f"{_num(pd_['mde_share'])}.",
            "- The formula ignores that windows share odd years across arms, so it is a little "
            "optimistic. The main run checks the realised precision.",
            "",
            "## Measure (k3, Paraná only)",
            "",
            f"- Fully reported Paraná town-years: {m['pr_town_years']}; MiDES payment rows "
            f"{m['pr_mides']}; TCE-PR commitments {m['pr_tcepr']}; ratio {_num(m['pr_ratio'])}; "
            f"outside the band {m['pr_outside']} (1 means outside).",
            "- Paraná enters only this check, not any arm.",
            "",
            "## Date alignment (k4, odd years, fresh states)",
            "",
            f"- Payments with a show date: {d['rows_dated']}; share of reais with a date: "
            f"{_pct(d['dated_share'])}.",
            f"- Share of dated reais with the show within 1 month of the commitment month: "
            f"{_pct(d['share_within_1m'])} (the number the rule reads); same month: "
            f"{_pct(d['share_same_month'])}; show more than 1 month earlier: "
            f"{_pct(d['share_show_earlier'])}; more than 1 month later: "
            f"{_pct(d['share_show_later'])}.",
            "",
            "## Finite (k5)",
            "",
            f"- Every number the rules read is finite: {'yes' if e['finite'] else 'no'}.",
            "",
            "Nothing on the exploration half is a finding.",
        ]
    )


# --- Entry point


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:

        def read(name: str, columns: list[str]) -> pl.DataFrame:
            remote = _paths(SOURCE[name], rf"{name}\.parquet$")[0]
            local = Path(tmp) / f"{name}.parquet"
            store.download(remote, local)
            frame = pl.read_parquet(local, columns=columns)
            local.unlink()
            return frame

        windows, town_month, payments, commitments = load(read, half)
    results = build_results(windows, town_month, payments, commitments)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
