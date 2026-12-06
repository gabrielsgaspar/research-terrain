"""The RP9 gate: exposures per town, coverage, spread and power of both designs (idea 0033, s1).

Idea 0033 (`research/ideas/0033-rp9-reversal.md`, "Exposures" and "Power pre-check"), campaign
`research/campaigns/0033-rp9-reversal/campaign.md`, step s1 (its run is step s2). Decisions 0001,
0011 and 0017: the national exploration half only, every input restricted to it right after it is
read; the bandwidth is fixed in advance.

Per town, the RP9 money paid to the town government (and, as reported-only exposures, all RP9 paid
and RP9 agreed) is divided by the town's 2020 population and winsorised at the 99th percentile of
its positive values. The script counts the race rows each exposure covers, computes the coefficient
of variation (CV) on the rows of each design, the pure-noise minimum detectable effect (MDE) of the
close-race design and of the national design, and picks the primary design by the rule fixed in the
idea. It reads no re-election outcome: `READ_COLUMNS_MAYOR` and `READ_COLUMNS_RP9` hold the only
columns taken. The jump of an exposure at the cutoff is 0 by construction (both rows of a race carry
the same town exposure) and is not fitted. Nothing here is a finding.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import re
import sys
import tempfile
import warnings
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl
import pyfixest as pf

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.power import mde_from_se
from terrain.storage import GCSStore

REPO = Path(__file__).resolve().parents[1]


def _load(name: str, file: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, REPO / "explore" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses look the module up by name
    spec.loader.exec_module(module)
    return module


# The close-race pieces are loaded, never copied: load_panel, kernel_weights, H, KERNEL, _paths
# and wls_cr1.
ig = _load("rp9_gate_0012", "0012_incumbency_gate.py")
lk = _load("rp9_gate_0014", "0014_link_main.py")

# The only columns read: no *_next column, no outcome.
READ_COLUMNS_MAYOR = ["election", "cd_ibge", "uf", "party", "margin", "win"]
READ_COLUMNS_RP9 = [
    "cd_ibge",
    "year",
    "population",
    "rp9_gov_paid",
    "rp9_gov_paid_jan_sep",
    "rp9_all_paid",
    "rp9_all_paid_jan_sep",
    "rp9_agreed",
    "rp9_agreed_jan_sep",
]

NATIONAL_ELECTIONS = (2008, 2012, 2016, 2020)
H = ig.H
KERNEL = ig.KERNEL
POP_YEAR = 2020
YEARS = (2020, 2021, 2022, 2023, 2024)
CAP_QUANTILE = 0.99
SWING = 0.216
BAR = 0.072  # = SWING / 3
CV_CLOSE_MIN = 1.45
DRAWS = 200
SEED = 20261206
EXPOSURES = ("z_pre", "z_term", "z_nat", "z_pre_all", "z_nat_all", "z_pre_agreed", "z_nat_agreed")
CLOSE_REPORTED = ("z_pre_all", "z_pre_agreed")
NATIONAL_REPORTED = ("z_nat_all", "z_nat_agreed")
CLOSE_ESTIMATE = 6  # column of `win x z_pre_z` in the close-race design


class GateError(Exception):
    """The inputs cannot support the gate."""


# --- Reading


def load_inputs(
    read_mayor: Callable[[str, list[str]], pl.DataFrame],
    read_rp9: Callable[[list[str]], pl.DataFrame],
    half: frozenset[str],
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """The race panel (2008-2020) and the RP9 town-year panel, each restricted on reading.

    Only the listed columns are taken, even if a reader returns more.
    """

    def only(name: str, columns: list[str]) -> pl.DataFrame:
        return read_mayor(name, columns).select(columns)

    panel = ig.load_panel(only, half, list(READ_COLUMNS_MAYOR))
    panel = panel.filter(pl.col("election").is_in(list(NATIONAL_ELECTIONS)))
    columns = list(READ_COLUMNS_RP9)
    rp9 = restrict(read_rp9(columns).select(columns), half)
    return panel, rp9.with_columns(pl.col("cd_ibge").cast(pl.Utf8))


# --- Exposures


def _sum(column: str, years: tuple[int, ...]) -> pl.Expr:
    return pl.col(column).cast(pl.Float64).filter(pl.col("year").is_in(list(years))).sum()


def _winsorise(values: pl.Series) -> tuple[pl.Series, float]:
    """Cap at the 0.99 quantile (linear) of the positive values; zeros and nulls stay."""
    v = values.drop_nulls().to_numpy()
    positive = v[v > 0]
    if positive.size == 0:
        return values, float("nan")
    cap = float(np.quantile(positive, CAP_QUANTILE))
    return values.clip(upper_bound=cap), cap


def exposures(rp9: pl.DataFrame) -> tuple[pl.DataFrame, dict[str, float]]:
    """One row per town with the seven winsorised exposures, and each exposure's cap.

    Exposure = sum of the paid (or agreed) money / the town's 2020 population; a null or 0
    population makes every exposure of the town null.
    """
    pop = pl.col("population").cast(pl.Float64).filter(pl.col("year") == POP_YEAR).max()
    sums = {
        "z_pre": _sum("rp9_gov_paid_jan_sep", (2020,)),
        "z_term": _sum("rp9_gov_paid", (2021, 2022, 2023)) + _sum("rp9_gov_paid_jan_sep", (2024,)),
        "z_nat": _sum("rp9_gov_paid", (2020, 2021, 2022, 2023))
        + _sum("rp9_gov_paid_jan_sep", (2024,)),
        "z_pre_all": _sum("rp9_all_paid_jan_sep", (2020,)),
        "z_nat_all": _sum("rp9_all_paid", (2020, 2021, 2022, 2023))
        + _sum("rp9_all_paid_jan_sep", (2024,)),
        "z_pre_agreed": _sum("rp9_agreed_jan_sep", (2020,)),
        "z_nat_agreed": _sum("rp9_agreed", (2020, 2021, 2022, 2023))
        + _sum("rp9_agreed_jan_sep", (2024,)),
    }
    towns = rp9.group_by("cd_ibge", maintain_order=True).agg(
        pop.alias("population"), *[expr.alias(name) for name, expr in sums.items()]
    )
    usable = pl.col("population").is_not_null() & (pl.col("population") > 0)
    towns = towns.with_columns(
        *[
            pl.when(usable).then(pl.col(name) / pl.col("population")).otherwise(None).alias(name)
            for name in EXPOSURES
        ]
    ).sort("cd_ibge")
    caps: dict[str, float] = {}
    columns = []
    for name in EXPOSURES:
        series, caps[name] = _winsorise(towns.get_column(name))
        columns.append(series.alias(name))
    return towns.with_columns(columns), caps


def exposure_summary(towns: pl.DataFrame, caps: dict[str, float]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for name in EXPOSURES:
        v = towns.get_column(name).drop_nulls().to_numpy()
        out[name] = {
            "cap": caps[name],
            "n_towns": int(v.size),
            "n_positive": int((v > 0).sum()),
            "mean_towns": float(v.mean()) if v.size else float("nan"),
            "sd_towns": float(v.std(ddof=1)) if v.size > 1 else float("nan"),
        }
    return out


# --- Race rows and coverage


def race_rows(panel: pl.DataFrame, towns: pl.DataFrame) -> dict[str, Any]:
    """National rows (the winner of each race), the close rows of 2016 and 2020, and tie counts."""
    keep = ["cd_ibge", *EXPOSURES]
    table = panel.join(towns.select(keep), on="cd_ibge", how="left").with_columns(
        pl.col("win").fill_null(False)
    )
    nat = table.filter(pl.col("win"))
    weight = ig.kernel_weights(ig._col(table, "margin"), H, KERNEL)
    close = table.filter(pl.Series(weight > 0, dtype=pl.Boolean))
    races = panel.select("election", "cd_ibge").unique()
    with_win = nat.select("election", "cd_ibge").unique()
    ties = {
        e: int(races.filter(pl.col("election") == e).height)
        - int(with_win.filter(pl.col("election") == e).height)
        for e in NATIONAL_ELECTIONS
    }
    return {
        "national": nat,
        "close": {e: close.filter(pl.col("election") == e) for e in (2016, 2020)},
        "ties": ties,
    }


def _covered(rows: pl.DataFrame) -> pl.DataFrame:
    return rows.filter(pl.col("z_nat").is_not_null())


def _share(part: int, whole: int) -> float:
    return part / whole if whole else float("nan")


def coverage(rows: dict[str, Any]) -> dict[str, Any]:
    nat, close = rows["national"], rows["close"][2020]
    share_nat = _share(_covered(nat).height, nat.height)
    share_close = _share(_covered(close).height, close.height)
    by_election = {
        str(e): _share(
            _covered(nat.filter(pl.col("election") == e)).height,
            nat.filter(pl.col("election") == e).height,
        )
        for e in NATIONAL_ELECTIONS
    }
    both = [share_nat, share_close]
    return {
        "row_share": min(both) if all(math.isfinite(s) for s in both) else float("nan"),
        "row_share_national": share_nat,
        "row_share_close": share_close,
        "by_election": by_election,
    }


def value_shares(notes: str) -> dict[str, float]:
    """`rp9_value_share_gov` and `rp9_value_share_agreed` from the manifest notes, 2020-2024.

    Parses `paid_<y>: ... value_brl=..., gov_brl=...` and `agreed_<y>: ... value_brl=...,
    matched_brl=...`. Raises `GateError` if a year or a field is missing.
    """
    parts: dict[tuple[str, int], dict[str, float]] = {}
    for kind, year, body in re.findall(r"(?<![A-Za-z0-9_])(paid|agreed)_(\d{4}): ([^;]*)", notes):
        parts[(kind, int(year))] = {
            key: float(value) for key, value in re.findall(r"(\w+)=(-?\d+(?:\.\d+)?)", body)
        }
    totals: dict[str, float] = {}
    for kind, field in (("paid", "gov_brl"), ("agreed", "matched_brl")):
        for key in ("value_brl", field):
            total = 0.0
            for year in YEARS:
                part = parts.get((kind, year))
                if part is None or key not in part:
                    raise GateError(f"the manifest notes have no {kind}_{year} {key}")
                total += part[key]
            totals[f"{kind}.{key}"] = total
    return {
        "rp9_value_share_gov": totals["paid.gov_brl"] / totals["paid.value_brl"],
        "rp9_value_share_agreed": totals["agreed.matched_brl"] / totals["agreed.value_brl"],
    }


# --- CVs


def cv(values: np.ndarray) -> float:
    """SD (ddof 1) / mean; NaN for fewer than 2 values or a mean of 0."""
    v = np.asarray(values, dtype=float)
    if v.size < 2 or not np.isfinite(v).all():
        return float("nan")
    mean = float(v.mean())
    if mean == 0:
        return float("nan")
    return float(v.std(ddof=1)) / mean


def _values(rows: pl.DataFrame, name: str) -> np.ndarray:
    return _covered(rows).get_column(name).to_numpy().astype(float)


def cvs(rows: dict[str, Any]) -> dict[str, Any]:
    nat, close, close16 = rows["national"], rows["close"][2020], rows["close"][2016]
    reported = {name: cv(_values(close, name)) for name in CLOSE_REPORTED}
    reported.update({name: cv(_values(nat, name)) for name in NATIONAL_REPORTED})
    return {
        "cv_close": cv(_values(close, "z_pre")),
        "cv_nat": cv(_values(nat, "z_nat")),
        "cv_close_2016": cv(_values(close16, "z_pre")),
        "cv_term_close": cv(_values(close, "z_term")),
        "cv_reported": reported,
    }


# --- Power with a noise stand-in outcome


def _noise(rng: np.random.Generator, n: int) -> np.ndarray:
    return rng.integers(0, 2, size=n).astype(np.float64)  # Bernoulli(0.5)


def standardise(values: np.ndarray) -> np.ndarray:
    """(v - mean) / SD with ddof 1; all NaN if the SD is 0 or there are fewer than 2 values."""
    v = np.asarray(values, dtype=float)
    sd = float(v.std(ddof=1)) if v.size > 1 else float("nan")
    if not math.isfinite(sd) or sd == 0:
        return np.full(v.shape, np.nan)
    return (v - v.mean()) / sd


def close_design(rows: pl.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """The 8-column design and the kernel weights of the covered 2020 close rows."""
    margin = ig._col(rows, "margin")
    win = rows.get_column("win").cast(pl.Float64).to_numpy()
    z = standardise(rows.get_column("z_pre").to_numpy().astype(float))
    x = np.column_stack(
        [np.ones_like(margin), margin, win, win * margin, z, z * margin, win * z, win * z * margin]
    )
    return x, ig.kernel_weights(margin, H, KERNEL)


def close_power(rows: pl.DataFrame, draws: int = DRAWS, seed: int = SEED) -> float:
    """`se_close`: the mean clustered SE of `win x z_pre_z` over the noise draws."""
    close = _covered(rows)
    if close.height == 0:
        return float("nan")
    x, w = close_design(close)
    cluster = close.get_column("cd_ibge").to_numpy()
    rng = np.random.default_rng(seed)
    ses = []
    for _ in range(draws):
        _, cov = lk.wls_cr1(x, _noise(rng, close.height), w, cluster)
        var = float(cov[CLOSE_ESTIMATE, CLOSE_ESTIMATE])
        ses.append(math.sqrt(var) if math.isfinite(var) and var >= 0 else float("nan"))
    return float(np.mean(ses)) if ses else float("nan")


def _codes(values: pl.Series) -> np.ndarray:
    return np.unique(values.to_numpy(), return_inverse=True)[1].astype(np.int64)


def national_power(rows: pl.DataFrame, draws: int = DRAWS, seed: int = SEED) -> float:
    """`se_national`: the mean clustered SE of `z_nat_z x [e = 2020]` over the noise draws.

    Fixed effects: town, state x election, party x election (the winner's party); 2012 is the base.
    A fresh generator, so the two designs do not share draws.
    """
    data = _covered(rows).filter(pl.col("uf").is_not_null() & pl.col("party").is_not_null())
    if data.height == 0:
        return float("nan")
    z = standardise(data.get_column("z_nat").to_numpy().astype(float))
    election = data.get_column("election").to_numpy()
    frame = pl.DataFrame(
        {
            "z_2008": z * (election == 2008),
            "z_2016": z * (election == 2016),
            "z_2020": z * (election == 2020),
            "town": _codes(data.get_column("cd_ibge")),
            "uf_election": _codes(
                data.get_column("uf") + "_" + data.get_column("election").cast(pl.Utf8)
            ),
            "party_election": _codes(
                data.get_column("party").cast(pl.Utf8)
                + "_"
                + data.get_column("election").cast(pl.Utf8)
            ),
        }
    )
    formula = "y ~ z_2008 + z_2016 + z_2020 | town + uf_election + party_election"
    rng = np.random.default_rng(seed)
    ses = []
    for _ in range(draws):
        draw = frame.with_columns(pl.Series("y", _noise(rng, frame.height)))
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                model = pf.feols(formula, data=draw, vcov={"CRV1": "town"})
            ses.append(float(model.se()["z_2020"]))
        except Exception:  # noqa: BLE001  pyfixest raises many types; a failed fit is NaN
            ses.append(float("nan"))
    return float(np.mean(ses)) if ses else float("nan")


def _mde(se: float) -> float:
    return mde_from_se(se) if math.isfinite(se) and se > 0 else float("nan")


def decide(cv_close: float, cv_nat: float, se_close: float, se_national: float) -> dict[str, Any]:
    """The idea's rule: close if `cv_close` >= 1.45, else national if the MDE is within reach."""
    close_powered = int(math.isfinite(cv_close) and cv_close >= CV_CLOSE_MIN)
    effect_close = BAR * cv_close
    mde_close = _mde(se_close)
    effect_national = BAR * cv_nat
    mde_national = _mde(se_national)
    shortfall_national = mde_national - effect_national
    national_powered = int(math.isfinite(shortfall_national) and shortfall_national <= 0)
    if close_powered:
        primary = "close"
    elif national_powered:
        primary = "national"
    else:
        primary = "none"
    return {
        "effect_close": effect_close,
        "se_close": se_close,
        "mde_close": mde_close,
        "shortfall_close": mde_close - effect_close,
        "effect_national": effect_national,
        "se_national": se_national,
        "mde_national": mde_national,
        "shortfall_national": shortfall_national,
        "close_powered": close_powered,
        "national_powered": national_powered,
        "powered_designs": close_powered + national_powered,
        "primary": primary,
    }


# --- Results


def counts(rows: dict[str, Any], rp9: pl.DataFrame, towns: pl.DataFrame) -> dict[str, Any]:
    nat = rows["national"]
    national = {}
    for e in NATIONAL_ELECTIONS:
        part = nat.filter(pl.col("election") == e)
        national[str(e)] = {
            "all": int(part.height),
            "covered": int(_covered(part).height),
            "ties": int(rows["ties"][e]),
        }
    close = {}
    for e in (2016, 2020):
        part = rows["close"][e]
        covered = _covered(part)
        close[str(e)] = {
            "rows": int(part.height),
            "covered_rows": int(covered.height),
            "races": int(part.select("cd_ibge").n_unique()),
            "covered_races": int(covered.select("cd_ibge").n_unique()),
        }
    return {
        "national_rows": national,
        "close_rows": close,
        "towns": {
            "exploration_half": int(rp9.select("cd_ibge").n_unique()),
            "with_population": int(towns.get_column("z_nat").is_not_null().sum()),
            "above_zero": {
                name: int((towns.get_column(name).fill_null(0) > 0).sum()) for name in EXPOSURES
            },
        },
    }


def build_results(
    panel: pl.DataFrame,
    rp9: pl.DataFrame,
    notes: str,
    draws: int = DRAWS,
    seed: int = SEED,
) -> dict[str, Any]:
    """Everything the gate reports; the five top-level keys the kill rules of s2 read."""
    towns, caps = exposures(rp9)
    rows = race_rows(panel, towns)
    cov = {**coverage(rows), **value_shares(notes)}
    spread = cvs(rows)
    se_close = close_power(rows["close"][2020], draws, seed)
    se_national = national_power(rows["national"], draws, seed)
    decision = decide(spread["cv_close"], spread["cv_nat"], se_close, se_national)
    power = {
        "swing": SWING,
        "bar": BAR,
        "cv_close_min": CV_CLOSE_MIN,
        **spread,
        **decision,
        "noise_draws": draws,
        "noise_seed": seed,
    }
    finite = ig._all_finite(cov) and ig._all_finite(
        {k: v for k, v in power.items() if k != "primary"}
    )
    results = {
        "coverage": cov,
        "exposure": exposure_summary(towns, caps),
        "power": power,
        "counts": counts(rows, rp9, towns),
        "estimates": {"finite": finite},
    }
    return ig._clean(results)


# --- Summary


def _f(value: Any, digits: int = 4) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def summarize(results: dict[str, Any]) -> str:
    cov, power, expo, cnt = (results[k] for k in ("coverage", "power", "exposure", "counts"))
    lines = [
        "RP9 gate (idea 0033, campaign 0033 step s1): exposures per town, coverage, spread and "
        "the power of both designs, on the national exploration half only. "
        f"All numbers finite: {results['estimates']['finite']}. Primary design: "
        f"**{power['primary']}** ({power['powered_designs']} of 2 designs powered).",
        "",
        "## Coverage",
        "",
        f"Rows with a 2020 population above 0: national {_f(cov['row_share_national'])}, "
        f"2020 close {_f(cov['row_share_close'])}; `coverage.row_share` (the smaller) "
        f"{_f(cov['row_share'])}.",
        "",
        "| Election | covered share of national rows |",
        "| --- | --- |",
    ]
    lines += [f"| {e} | {_f(cov['by_election'][str(e)])} |" for e in NATIONAL_ELECTIONS]
    lines += [
        "",
        "From the manifest notes (2020-2024, both halves): RP9 paid to town governments is "
        f"{_f(cov['rp9_value_share_gov'])} of RP9 paid; RP9 agreed that matched a town is "
        f"{_f(cov['rp9_value_share_agreed'])} of RP9 agreed.",
        "",
        "## Exposures (winsorised at the 99th percentile of the positive values)",
        "",
        "| Exposure | cap | towns | positive | mean | SD |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for name in EXPOSURES:
        v = expo[name]
        lines.append(
            f"| {name} | {_f(v['cap'])} | {v['n_towns']} | {v['n_positive']} "
            f"| {_f(v['mean_towns'])} | {_f(v['sd_towns'])} |"
        )
    lines += [
        "",
        "## Power (noise stand-in outcome, Bernoulli(0.5), "
        f"{power['noise_draws']} draws, seed {power['noise_seed']})",
        "",
        f"Effect worth knowing = {power['bar']} x CV (swing {power['swing']} / 3). The close "
        f"design is powered if CV >= {power['cv_close_min']}; the national design if its MDE is "
        "at most its effect worth knowing.",
        "",
        "| Design | CV | effect worth knowing | SE | MDE | shortfall | powered |",
        "| --- | --- | --- | --- | --- | --- | --- |",
        f"| close (z_pre, 2020 close rows) | {_f(power['cv_close'])} "
        f"| {_f(power['effect_close'])} | {_f(power['se_close'])} | {_f(power['mde_close'])} "
        f"| {_f(power['shortfall_close'])} | {power['close_powered']} |",
        f"| national (z_nat, national rows) | {_f(power['cv_nat'])} "
        f"| {_f(power['effect_national'])} | {_f(power['se_national'])} "
        f"| {_f(power['mde_national'])} | {_f(power['shortfall_national'])} "
        f"| {power['national_powered']} |",
        "",
        f"Reported only: CV of z_pre on 2016 close rows {_f(power['cv_close_2016'])}; CV of "
        f"z_term on 2020 close rows {_f(power['cv_term_close'])}; "
        + ", ".join(f"{k} {_f(v)}" for k, v in power["cv_reported"].items())
        + ".",
        "",
        "## Counts",
        "",
        "| Election | national rows | covered | ties |",
        "| --- | --- | --- | --- |",
    ]
    for e in NATIONAL_ELECTIONS:
        n = cnt["national_rows"][str(e)]
        lines.append(f"| {e} | {n['all']} | {n['covered']} | {n['ties']} |")
    lines += [
        "",
        "| Close rows | rows | covered | races | covered races |",
        "| --- | --- | --- | --- | --- |",
    ]
    for e in (2016, 2020):
        c = cnt["close_rows"][str(e)]
        lines.append(
            f"| {e} | {c['rows']} | {c['covered_rows']} | {c['races']} | {c['covered_races']} |"
        )
    t = cnt["towns"]
    lines += [
        "",
        f"Exploration-half towns {t['exploration_half']}; with a 2020 population "
        f"{t['with_population']}.",
        "",
        "## Caveats",
        "",
        "- The script reads no re-election outcome.",
        "- The jump of an exposure at the cutoff is 0 by construction in this design (both rows of "
        "a race carry the same town exposure) and is not fitted.",
        "- RP9 not paid to town governments (about 78% of RP9 paid, mostly through recipients in "
        "the Federal District) is not in the exposures.",
        "- Nothing here is a finding.",
    ]
    return "\n".join(lines)


# --- Entry point


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    half = exploration_municipalities(store, national=True)
    manifest = json.loads((ig.MANIFESTS / "rp9_panel.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as tmp:

        def fetch(manifest_name: str, pattern: str, columns: list[str]) -> pl.DataFrame:
            remote = ig._paths(manifest_name, pattern)[0]
            local = Path(tmp) / Path(remote).name
            store.download(remote, local)
            frame = pl.read_parquet(local, columns=columns)
            local.unlink()
            return frame

        def read_mayor(name: str, columns: list[str]) -> pl.DataFrame:
            return fetch("mayor_incumbency_panel", rf"{name}\.parquet$", columns)

        def read_rp9(columns: list[str]) -> pl.DataFrame:
            return fetch("rp9_panel", r"town_year\.parquet$", columns)

        panel, rp9 = load_inputs(read_mayor, read_rp9, half)
    results = build_results(panel, rp9, manifest["notes"])
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
