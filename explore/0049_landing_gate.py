"""The gate for when Pix lands: label coverage, Pix towns and placebo power (idea 0049, s5).

Idea 0049 (`research/ideas/0049-when-pix-lands.md`, "Design", "Power (R-POWER)", "What the gate
may read"), campaign `research/campaigns/0047-when-pix-lands/campaign.md`, step s5; its run is
step s6. Decisions 0001, 0007 and 0011: the national exploration half only, every frame with a
`cd_ibge` restricted right after it is read. Data contracts: `data/contracts/pix_landing_panel.md`
and `data/contracts/transferegov_pix_plans.md`.

The script decides which states have a usable procurement-mode label (k1), counts the towns with a
Pix month among their reporting months (k2), computes the power of the landing model on a placebo
outcome built from 2015-2019 commitments (k3) and checks that the gate numbers are finite (k4).
From 2020 on it reads no town's commitment values, only which town-months report. The placebo's
standard error is a design number; no coefficient of the fit is read or written. Nothing here is
a finding.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import tempfile
import warnings
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.power import z_multiplier
from terrain.storage import GCSStore, Store

REPO = Path(__file__).resolve().parents[1]
MANIFESTS = REPO / "data" / "manifests" / "build"

Z = z_multiplier()  # 2.8016 (decision 0007)
LEADS = 3
LAGS = 8
SHIFT = 60  # months: the placebo outcome of month t is the commitments of month t - 60
PLACEBO_MONTHS = (202001, 202412)
FIT_MONTHS = (202001, 202512)
IPCA = 1.33  # 2015-2019 to 2020-2024 prices (ideas 0028, 0041 and 0049)
MDE_FAIL = 99.0  # `power.mde` when the fit cannot be made: k3 then kills
THRESHOLDS = {
    "states_min": 4,
    "wc_share_min": 0.10,
    "w_share_min": 0.01,
    "towns_pix_min": 600,
    "mde_max": 0.08,
}
MDE_BAR = 0.10  # the smallest effect worth knowing (idea 0049); `power.margin` is MDE / this
YEARS = range(2020, 2026)
PLACEBO_YEARS = range(2020, 2025)
LABELS_PER_STATE = 60
ALL_KS = list(range(-LEADS, LAGS + 1))

PAYMENT_COLUMNS = ["cd_ibge", "uf", "ym", "pix", "pix_pc", "tied_pc"]
EARLY_COLUMNS = ["cd_ibge", "ym", "w_pc", "c_pc"]
LATE_COLUMNS = ["cd_ibge", "ym"]  # 2020 on: which town-months report, never a value
TOWN_COLUMNS = ["cd_ibge", "uf", "omega", "omega_from"]
PLAN_COLUMNS = [
    "cd_ibge",
    "plan_year",
    "plan_status",
    "recipient",
    "value",
    "value_current",
    "category",
]


def _name(kind: str, k: int) -> str:
    """`p_m3` ... `p_8` and `t_m3` ... `t_8`: a negative k is written `m<k>`."""
    return f"{kind}_m{-k}" if k < 0 else f"{kind}_{k}"


P_TERMS = [_name("p", k) for k in ALL_KS]
T_TERMS = [_name("t", k) for k in ALL_KS]
P_MAIN = [_name("p", k) for k in range(0, LAGS + 1)]
T_MAIN = [_name("t", k) for k in range(0, LAGS + 1)]
P_LEADS = [_name("p", k) for k in range(-LEADS, 0)]
FORMULA = "ystar ~ " + " + ".join([*P_TERMS, *T_TERMS]) + " | cd_ibge + sm"


class GateError(Exception):
    """A fit that cannot be made; the message names the reason, never a value."""


# --- Reading


def _scan(path: Path, months: tuple[int, int] | None, columns: list[str]) -> pl.DataFrame:
    """Filter on `ym` first, then select, then collect: other columns are never read."""
    lazy = pl.scan_parquet(path)
    if months is not None:
        lazy = lazy.filter(pl.col("ym").is_between(months[0], months[1]))
    return lazy.select(columns).collect()


def _town_keys(frame: pl.DataFrame, half: frozenset[str]) -> pl.DataFrame:
    return restrict(frame.with_columns(pl.col("cd_ibge").cast(pl.Utf8)), half)


def read_payments(path: Path, half: frozenset[str]) -> pl.DataFrame:
    frame = _scan(path, None, PAYMENT_COLUMNS).with_columns(pl.col("ym").cast(pl.Int64))
    return _town_keys(frame, half)


def read_commitments_early(path: Path, half: frozenset[str]) -> pl.DataFrame:
    """2015-2019 rows: `w_pc` and `c_pc` (the placebo outcome's inputs)."""
    frame = _scan(path, (201501, 201912), EARLY_COLUMNS).with_columns(pl.col("ym").cast(pl.Int64))
    return _town_keys(frame, half)


def read_commitments_late(path: Path, half: frozenset[str]) -> pl.DataFrame:
    """2020-2025 rows: `cd_ibge` and `ym` only, i.e. which town-months report."""
    frame = _scan(path, (202001, 202512), LATE_COLUMNS).with_columns(pl.col("ym").cast(pl.Int64))
    return _town_keys(frame, half)


def read_towns(path: Path, half: frozenset[str]) -> pl.DataFrame:
    return _town_keys(_scan(path, None, TOWN_COLUMNS), half)


def read_plans(path: Path, half: frozenset[str]) -> pl.DataFrame:
    return _town_keys(_scan(path, None, PLAN_COLUMNS), half)


# --- Kept states (k1)


def _shares(state_year: pl.DataFrame) -> pl.DataFrame:
    v_w, v_c, v_o = (pl.col(c).cast(pl.Float64) for c in ("v_w", "v_c", "v_o"))
    total = v_w + v_c + v_o
    return state_year.with_columns(
        pl.when(total > 0).then((v_w + v_c) / total).otherwise(None).alias("wc_share"),
        pl.when(total > 0).then(v_w / total).otherwise(None).alias("w_share"),
    )


def kept_states(
    state_year: pl.DataFrame, towns: pl.DataFrame
) -> tuple[list[str], dict[str, Any], list[dict[str, Any]]]:
    """(kept states, `coverage.states`, `coverage.state_year`) by the rule of k1."""
    sy = _shares(state_year)
    with_omega = {
        str(u): int(n)
        for u, n in towns.filter(pl.col("omega").is_not_null())
        .group_by("uf")
        .agg(pl.len())
        .iter_rows()
    }
    states = sorted(set(sy["uf"].to_list()) | set(towns["uf"].to_list()))
    kept: list[str] = []
    detail: dict[str, Any] = {}
    for uf in states:
        rows = sy.filter((pl.col("uf") == uf) & pl.col("year").is_between(2019, 2025))
        wc = rows["wc_share"].to_list()
        w = rows["w_share"].to_list()
        ok_bars = (
            rows.height > 0
            and all(x is not None and x >= THRESHOLDS["wc_share_min"] for x in wc)
            and all(x is not None and x >= THRESHOLDS["w_share_min"] for x in w)
        )
        n_omega = with_omega.get(uf, 0)
        is_kept = bool(ok_bars and n_omega > 0)
        if is_kept:
            kept.append(uf)
        wc_known = [x for x in wc if x is not None]
        w_known = [x for x in w if x is not None]
        detail[uf] = {
            "kept": is_kept,
            "years": int(rows.height),
            "min_wc_share": min(wc_known) if wc_known and len(wc_known) == len(wc) else None,
            "min_w_share": min(w_known) if w_known and len(w_known) == len(w) else None,
            "towns_with_omega": n_omega,
        }
    table = (
        sy.select("uf", "year", "towns", "town_months", "n_w", "n_c", "n_o", "wc_share", "w_share")
        .sort("uf", "year")
        .to_dicts()
    )
    return kept, detail, table


def design_towns(towns: pl.DataFrame, kept: list[str]) -> pl.DataFrame:
    """Towns of kept states with a non-null `omega`."""
    return towns.filter(pl.col("uf").is_in(kept) & pl.col("omega").is_not_null()).select(
        "cd_ibge", "uf", pl.col("omega").cast(pl.Float64)
    )


# --- Payment terms


def month_index(ym: pl.Expr) -> pl.Expr:
    """Year x 12 + month, so that a shift by k months is an addition."""
    return (ym // 100) * 12 + (ym % 100)


def payment_terms(payments: pl.DataFrame) -> pl.DataFrame:
    """Each town-month with `p_k` = `pix_pc` and `t_k` = `tied_pc` of month t - k, k = -3..8."""
    base = payments.with_columns(month_index(pl.col("ym")).alias("mi"))
    out = base.select("cd_ibge", "uf", "ym", "mi", "pix")
    for k in ALL_KS:
        shifted = base.select(
            "cd_ibge",
            (pl.col("mi") + k).alias("mi"),
            pl.col("pix_pc").alias(_name("p", k)),
            pl.col("tied_pc").alias(_name("t", k)),
        )
        out = out.join(shifted, on=["cd_ibge", "mi"], how="left")
    return out


# --- Treatment coverage (k2)


def _by_year(frame: pl.DataFrame, expr: pl.Expr) -> dict[str, int]:
    counts = {
        int(y): int(n)
        for y, n in frame.with_columns((pl.col("ym") // 100).alias("year"))
        .group_by("year")
        .agg(expr)
        .iter_rows()
    }
    return {str(y): counts.get(y, 0) for y in YEARS}


def treatment_coverage(
    payments: pl.DataFrame, design: pl.DataFrame, reporting: pl.DataFrame
) -> dict[str, Any]:
    """`towns_pix` (k2) and the by-year counts, over design towns in `FIT_MONTHS`."""
    rows = (
        payments.join(design.select("cd_ibge"), on="cd_ibge", how="semi")
        .filter(pl.col("ym").is_between(*FIT_MONTHS))
        .join(reporting.select("cd_ibge", "ym"), on=["cd_ibge", "ym"], how="semi")
    )
    pix = rows.filter(pl.col("pix") > 0)
    return {
        "towns_pix": int(pix["cd_ibge"].n_unique()),
        "fit_rows_by_year": _by_year(rows, pl.len()),
        "towns_by_year": _by_year(rows, pl.col("cd_ibge").n_unique()),
        "pix_months_by_year": _by_year(pix, pl.len()),
    }


# --- Placebo rows and outcome (k3)


def placebo_rows(
    terms: pl.DataFrame, design: pl.DataFrame, early: pl.DataFrame, reporting: pl.DataFrame
) -> pl.DataFrame:
    """Rows G: design town-months of `PLACEBO_MONTHS` that report, have `w_pc` and `c_pc` 60
    months earlier, and all 24 payment terms. `ystar` is in the reais of the earlier month."""
    earlier = early.filter(pl.col("w_pc").is_not_null() & pl.col("c_pc").is_not_null()).select(
        "cd_ibge",
        (month_index(pl.col("ym")) + SHIFT).alias("mi"),
        pl.col("w_pc").cast(pl.Float64),
        pl.col("c_pc").cast(pl.Float64),
    )
    rows = (
        terms.filter(pl.col("ym").is_between(*PLACEBO_MONTHS))
        .join(design.select("cd_ibge", "omega"), on="cd_ibge", how="inner")
        .join(reporting.select("cd_ibge", "ym"), on=["cd_ibge", "ym"], how="semi")
        .join(earlier, on=["cd_ibge", "mi"], how="inner")
        .filter(pl.all_horizontal(pl.col(t).is_not_null() for t in [*P_TERMS, *T_TERMS]))
    )
    return rows.with_columns(
        ((1 - pl.col("omega")) * pl.col("w_pc") - pl.col("omega") * pl.col("c_pc")).alias("ystar"),
        (pl.col("uf") + "_" + pl.col("ym").cast(pl.Utf8)).alias("sm"),
    )


def power_cells(g: pl.DataFrame) -> dict[str, Any]:
    """Cell counts of G (note N016), written before the fit."""
    pix = g.filter(pl.col("p_0") > 0)
    by_year = {
        int(y): int(n)
        for y, n in g.with_columns((pl.col("ym") // 100).alias("year"))
        .group_by("year")
        .agg(pl.len())
        .iter_rows()
    }
    return {
        "n": int(g.height),
        "towns": int(g["cd_ibge"].n_unique()),
        "states": int(g["uf"].n_unique()),
        "rows_pix": int(pix.height),
        "towns_pix": int(pix["cd_ibge"].n_unique()),
        "rows_by_year": {str(y): by_year.get(y, 0) for y in PLACEBO_YEARS},
    }


def _feols(rows: pl.DataFrame, formula: str) -> Any:
    import pyfixest as pf

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return pf.feols(formula, data=rows, vcov={"CRV1": "cd_ibge"})


def fit_vcov(g: pl.DataFrame) -> tuple[np.ndarray, list[str], int]:
    """The variance matrix, its coefficient names and the fit's rows. No coefficient is read.

    Raises `GateError` if G is empty, a term of months 0 to 8 has no variation or is dropped, or
    the fit fails. The message holds no value.
    """
    if g.height == 0:
        raise GateError("G is empty")
    for term in P_MAIN:
        if g[term].n_unique() < 2:
            raise GateError("a Pix term has no variation")
    try:
        model = _feols(g, FORMULA)
        names = list(model._coefnames)  # ty: ignore[unresolved-attribute]  # pyfixest private
        v = np.asarray(model._vcov, dtype=float)  # ty: ignore[unresolved-attribute]  # pyfixest private
        n_fit = int(model._N)  # ty: ignore[unresolved-attribute]  # pyfixest private
    except Exception as exc:  # any failure of the fit is a gate stop, not a crash
        raise GateError(f"the fit failed ({type(exc).__name__})") from exc
    if any(t not in names for t in P_MAIN):
        raise GateError("a Pix term was dropped by the fit")
    return v, names, n_fit


def _se_of(v: np.ndarray, names: list[str], plus: list[str], minus: list[str]) -> float | None:
    if any(t not in names for t in [*plus, *minus]):
        return None
    a = np.zeros(len(names))
    for t in plus:
        a[names.index(t)] += 1.0
    for t in minus:
        a[names.index(t)] -= 1.0
    var = float(a @ v @ a)
    if not (math.isfinite(var) and var >= 0):
        return None
    return math.sqrt(var)


def se_from_vcov(v: np.ndarray, names: list[str]) -> dict[str, float | None] | None:
    """SE of the sum of `p_0..p_8` (`se`), of that sum minus the sum of `t_0..t_8` (`se_diff`) and
    of the sum of the three leads (`se_leads`). None if `v` holds a value that is not finite or
    the primary variance is not a finite, non-negative number."""
    v = np.asarray(v, dtype=float)
    if not np.all(np.isfinite(v)):
        return None
    se = _se_of(v, names, P_MAIN, [])
    if se is None:
        return None
    return {
        "se": se,
        "se_diff": _se_of(v, names, P_MAIN, T_MAIN),
        "se_leads": _se_of(v, names, P_LEADS, []),
    }


def _scaled(se: float | None, factor: float) -> float | None:
    return None if se is None else Z * factor * se


def power_block(g: pl.DataFrame) -> dict[str, Any]:
    """The placebo fit: SE of D = sum of `p_0..p_8` and the MDE the rule reads. No coefficient."""
    cells = power_cells(g)
    try:
        v, names, n_fit = fit_vcov(g)
    except GateError as exc:
        return {
            **cells,
            "n_fit": 0,
            "se": MDE_FAIL,
            "mde": MDE_FAIL,
            "mde_nominal": MDE_FAIL,
            "margin": MDE_FAIL / MDE_BAR,
            "mde_diff": None,
            "mde_leads": None,
            "error": str(exc),
        }
    ses = se_from_vcov(v, names)
    if ses is None:
        return {
            **cells,
            "n_fit": n_fit,
            "se": None,
            "mde": None,
            "mde_nominal": None,
            "margin": None,
            "mde_diff": None,
            "mde_leads": None,
            "error": "the variance is not a finite number",
        }
    se = ses["se"]
    mde = _scaled(se, IPCA)
    return {
        **cells,
        "n_fit": n_fit,
        "se": se,
        "mde": mde,
        "mde_nominal": _scaled(se, 1.0),
        "margin": None if mde is None else mde / MDE_BAR,
        "mde_diff": _scaled(ses["se_diff"], IPCA),
        "mde_leads": _scaled(ses["se_leads"], IPCA),
    }


# --- Reported only


def labels_block(
    labels: pl.DataFrame,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """`labels` (top 60 per state by `n_empenhos`), `labels_rest` and `labels_by_class`."""
    top: dict[str, Any] = {}
    rest: dict[str, Any] = {}
    by_class: dict[str, Any] = {}
    for uf in sorted(labels["uf"].unique().to_list()):
        rows = labels.filter(pl.col("uf") == uf).sort(
            ["n_empenhos", "label"], descending=[True, False]
        )
        head, tail = rows.head(LABELS_PER_STATE), rows.slice(LABELS_PER_STATE)
        top[uf] = [
            {
                "label": r["label"],
                "mode_class": r["mode_class"],
                "both_words": bool(r["both_words"]),
                "n_empenhos": int(r["n_empenhos"]),
            }
            for r in head.iter_rows(named=True)
        ]
        rest[uf] = {"labels": int(tail.height), "n_empenhos": int(tail["n_empenhos"].sum())}
        total = int(rows["n_empenhos"].sum())
        by_class[uf] = {
            c: (int(rows.filter(pl.col("mode_class") == c)["n_empenhos"].sum()) / total)
            if total > 0
            else None
            for c in ("W", "C", "O")
        }
    return top, rest, by_class


def timing_block(payments: pl.DataFrame, design: pl.DataFrame) -> dict[str, Any]:
    """Calendar timing of the design towns' Pix reais, months 202001-202512."""
    rows = (
        payments.join(design.select("cd_ibge"), on="cd_ibge", how="semi")
        .filter(pl.col("ym").is_between(*FIT_MONTHS))
        .select(
            (pl.col("ym") // 100).alias("year"),
            (pl.col("ym") % 100).alias("month"),
            "ym",
            pl.col("pix").fill_null(0.0),
        )
    )
    total = float(rows["pix"].sum()) if rows.height else 0.0
    by_month = {
        int(m): float(s) for m, s in rows.group_by("month").agg(pl.col("pix").sum()).iter_rows()
    }
    share = {str(m): (by_month.get(m, 0.0) / total if total > 0 else None) for m in range(1, 13)}
    top: dict[str, float | None] = {}
    for y in YEARS:
        year_rows = rows.filter(pl.col("year") == y)
        year_total = float(year_rows["pix"].sum()) if year_rows.height else 0.0
        monthly = year_rows.group_by("ym").agg(pl.col("pix").sum())["pix"]
        top[str(y)] = float(monthly.max()) / year_total if year_total > 0 else None  # ty: ignore[invalid-argument-type]  # polars
    return {"share_by_calendar_month": share, "top_month_share_by_year": top}


def plans_block(plans: pl.DataFrame, design: pl.DataFrame) -> dict[str, Any]:
    """Accepted plans of design towns, 2020-2025, with a value above 0 (the 70% capital rule)."""
    rows = plans.join(design.select("cd_ibge"), on="cd_ibge", how="semi").filter(
        (pl.col("recipient") == "municipality")
        & (pl.col("plan_status") == "CIENTE")
        & pl.col("plan_year").is_between(2020, 2025)
        & (pl.col("value") > 0)
    )
    n = int(rows.height)
    if n == 0:
        return {
            "n": 0,
            "value_share_by_category": {},
            "value_share_current": None,
            "share_current_30": None,
        }
    total = float(rows["value"].sum())
    by_category = {
        str(c): float(s) / total
        for c, s in rows.group_by(pl.col("category").fill_null("null"))
        .agg(pl.col("value").sum())
        .sort("category")
        .iter_rows()
    }
    ratio = pl.col("value_current") / pl.col("value")
    near = rows.filter(ratio.is_between(0.295, 0.305)).height
    return {
        "n": n,
        "value_share_by_category": by_category,
        "value_share_current": float(rows["value_current"].sum()) / total,
        "share_current_30": near / n,
    }


def omega_block(towns: pl.DataFrame, design: pl.DataFrame) -> dict[str, Any]:
    """Towns by `omega_from` and the 10th, 50th and 90th percentile of `omega` (design towns)."""
    by_from = {
        str(k): int(n)
        for k, n in towns.group_by("omega_from").agg(pl.len()).sort("omega_from").iter_rows()
    }
    values = design["omega"].drop_nulls().to_numpy()
    p10, p50, p90 = (
        (float(x) for x in np.percentile(values, [10, 50, 90])) if values.size else (None,) * 3
    )
    return {
        "towns_by_omega_from": by_from,
        "design_towns": int(design.height),
        "p10": p10,
        "p50": p50,
        "p90": p90,
    }


# --- Results


def finite(numbers: dict[str, Any]) -> bool:
    """k4: every number is a finite number (a null is not)."""
    for value in numbers.values():
        if value is None or isinstance(value, bool):
            return False
        if not isinstance(value, (int, float, np.integer, np.floating)):
            return False
        if not math.isfinite(float(value)):
            return False
    return True


def _clean(value: Any) -> Any:
    """JSON-safe: NaN and infinity become null."""
    if isinstance(value, dict):
        return {str(k): _clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value]
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (float, np.floating)):
        return float(value) if np.isfinite(value) else None
    if isinstance(value, np.integer):
        return int(value)
    return value


def build_results(
    payments: pl.DataFrame,
    early: pl.DataFrame,
    reporting: pl.DataFrame,
    towns: pl.DataFrame,
    labels: pl.DataFrame,
    state_year: pl.DataFrame,
    plans: pl.DataFrame,
) -> dict[str, Any]:
    """Everything the gate reports, from frames already restricted to the exploration half."""
    kept, states, table = kept_states(state_year, towns)
    design = design_towns(towns, kept)
    design_payments = payments.join(design.select("cd_ibge"), on="cd_ibge", how="semi")
    treat = treatment_coverage(payments, design, reporting)
    terms = payment_terms(design_payments)
    g = placebo_rows(terms, design, early, reporting)
    power = power_block(g)
    top, rest, by_class = labels_block(labels)
    coverage = {
        "states_kept": len(kept),
        "states": states,
        "state_year": table,
        "design_towns": int(design.height),
        **treat,
    }
    numbers = {
        "states_kept": coverage["states_kept"],
        "towns_pix": coverage["towns_pix"],
        "se": power["se"],
        "mde": power["mde"],
    }
    return _clean(
        {
            "thresholds": THRESHOLDS,
            "coverage": coverage,
            "power": power,
            "labels": top,
            "labels_rest": rest,
            "labels_by_class": by_class,
            "timing": timing_block(payments, design),
            "plans": plans_block(plans, design),
            "omega": omega_block(towns, design),
            "estimates": {"finite": finite(numbers)},
        }
    )


# --- Entry point


def _paths(manifest: str, pattern: str) -> str:
    data = json.loads((MANIFESTS / f"{manifest}.json").read_text(encoding="utf-8"))
    sealed = {f["path"] for f in data.get("sealed_files", [])}
    hits = sorted(
        f["path"]
        for f in data["files"]
        if re.search(pattern, f["path"])
        and not f["path"].startswith("sealed/")
        and f["path"] not in sealed
    )
    if not hits:
        raise SystemExit(f"{manifest}: no file matches {pattern}")
    return hits[0]


def run(store: Store) -> tuple[str, dict[str, Any]]:
    """Read the files through `store`, restrict, and return (summary.md, results)."""
    half = exploration_municipalities(store, national=True)
    wanted = {
        name: _paths("pix_landing_panel", rf"(^|/){name}\.parquet$")
        for name in ("payments", "commitments", "towns", "labels", "state_year")
    }
    plans_path = _paths("transferegov_pix_plans", r"(^|/)plans\.parquet$")
    with tempfile.TemporaryDirectory() as tmp:
        local: dict[str, Path] = {}
        for name, remote in {**wanted, "plans": plans_path}.items():
            local[name] = Path(tmp) / f"{name}.parquet"
            store.download(remote, local[name])
        payments = read_payments(local["payments"], half)
        early = read_commitments_early(local["commitments"], half)
        reporting = read_commitments_late(local["commitments"], half)
        towns = read_towns(local["towns"], half)
        labels = pl.read_parquet(local["labels"])
        state_year = pl.read_parquet(local["state_year"])
        plans = read_plans(local["plans"], half)
    results = build_results(payments, early, reporting, towns, labels, state_year, plans)
    return summarize(results), results


# --- Summary


def _fmt(value: float | None, digits: int = 4) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def summarize(results: dict[str, Any]) -> str:
    cov, pw, th = results["coverage"], results["power"], results["thresholds"]
    tm, pl_, om = results["timing"], results["plans"], results["omega"]
    lines = [
        "Gate of idea 0049 (campaign 0047, s5): exploration half only, nine states of the "
        "Pix landing panel and the Pix plans.",
        "",
        "No town's commitment values of 2020 or later were read: only which town-months report, "
        "and the state x year totals by class. The placebo's SE is a design number in 2015-2019 "
        f"reais; the MDE the rule reads is that SE times {Z:.4f} and times {IPCA} (2020-2024 "
        "prices), and the fit's coefficients are not written. Nothing here is a finding.",
        "",
        "## Label coverage (k1)",
        "",
        f"- States kept (coverage.states_kept) = {cov['states_kept']} (bar {th['states_min']}).",
    ]
    for uf, d in cov["states"].items():
        mix = results["labels_by_class"].get(uf, {})
        lines.append(
            f"- {uf}: kept {d['kept']}; reporting years {d['years']}; lowest W+C share "
            f"{_fmt(d['min_wc_share'])}; lowest W share {_fmt(d['min_w_share'])}; towns with "
            f"omega {d['towns_with_omega']}; share of commitments by class W "
            f"{_fmt(mix.get('W'))}, C {_fmt(mix.get('C'))}, O {_fmt(mix.get('O'))}; "
            f"{len(results['labels'].get(uf, []))} labels listed, "
            f"{results['labels_rest'].get(uf, {}).get('labels', 0)} more in the rest."
        )
    lines += [
        "",
        "## Pix towns (k2)",
        "",
        f"- Design towns with a Pix month among their reporting months 2020-2025 "
        f"(coverage.towns_pix) = {cov['towns_pix']} (bar {th['towns_pix_min']}); "
        f"{cov['design_towns']} design towns.",
        f"- Reported only: rows by year {cov['fit_rows_by_year']}; towns by year "
        f"{cov['towns_by_year']}; Pix months by year {cov['pix_months_by_year']}.",
        "",
        "## Placebo power (k3)",
        "",
        f"- SE of the sum of the nine Pix terms (power.se) {_fmt(pw['se'])}; MDE (power.mde) "
        f"{_fmt(pw['mde'])} against the bar {th['mde_max']}; margin {_fmt(pw['margin'])}; "
        f"unscaled MDE {_fmt(pw['mde_nominal'])}; MDE of the Pix minus tied sum "
        f"{_fmt(pw['mde_diff'])}; MDE of the leads {_fmt(pw['mde_leads'])}. A value of "
        f"{MDE_FAIL:g} means the fit could not be made"
        + (f" ({pw['error']})." if "error" in pw else "."),
        f"- Rows {pw['n']} ({pw['n_fit']} in the fit), {pw['towns']} towns, {pw['states']} states; "
        f"rows with Pix {pw['rows_pix']} in {pw['towns_pix']} towns; rows by year "
        f"{pw['rows_by_year']}.",
        "",
        "## Reported only",
        "",
        f"- Timing of Pix reais: share by calendar month {tm['share_by_calendar_month']}; "
        f"largest month's share by year {tm['top_month_share_by_year']}.",
        f"- Accepted plans of design towns, 2020-2025: {pl_['n']}; value share by category "
        f"{pl_['value_share_by_category']}; current-expense share "
        f"{_fmt(pl_['value_share_current'])}; "
        f"share of plans at 30% current {_fmt(pl_['share_current_30'])}.",
        f"- Omega: towns by source {om['towns_by_omega_from']}; design-town percentiles 10/50/90: "
        f"{_fmt(om['p10'])}, {_fmt(om['p50'])}, {_fmt(om['p90'])}.",
        "",
        f"All gate numbers finite (estimates.finite): {results['estimates']['finite']}.",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    summary, results = run(store)
    write_results(args.out_dir, summary, results)


if __name__ == "__main__":
    main()
