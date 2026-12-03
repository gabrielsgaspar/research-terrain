"""Fork f1 of the gate for idea 0019: power from ln(1 + January-June reais) (campaign 0020).

Fork f1 (`research/campaigns/0020-show-timing/forks/f1.md`, type `measure`) of step s2. It computes
the scale, date-alignment, design and count blocks exactly as `explore/0019_timing_gate.py` does
(its functions are loaded, not copied, and that file is not changed). Only the power block's outcome
differs: ln(1 + reais of `vl_net`) in January-June of the non-election neighbour years, with the
minimum detectable effect given as a proportional change, exp(MDE level) - 1. Exploration half only:
both frames are restricted right after reading. No model is fitted and no election-year reais are
summed. Nothing on the exploration half is a finding.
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

_SPEC = importlib.util.spec_from_file_location(
    "timing_gate_parent", REPO / "explore" / "0019_timing_gate.py"
)
assert _SPEC is not None and _SPEC.loader is not None
parent = importlib.util.module_from_spec(_SPEC)
sys.modules["timing_gate_parent"] = parent
_SPEC.loader.exec_module(parent)

COMMITMENT_COLUMNS = parent.COMMITMENT_COLUMNS
TOWN_COLUMNS = parent.TOWN_COLUMNS
WINDOWS = parent.WINDOWS
Z_MDE = parent.Z_MDE
VAR_FACTOR = parent.VAR_FACTOR
MDE_NONE = parent.MDE_NONE
NEIGHBOUR_YEARS = [2015, 2017, 2023, 2025]


# --- Reading


def load(
    read: Callable[[str, list[str]], pl.DataFrame], half: frozenset[str]
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Commitments and towns, both restricted to the exploration half on `cd_ibge`."""
    commitments = restrict(read("commitments", COMMITMENT_COLUMNS), half)
    towns = restrict(read("towns", TOWN_COLUMNS), half)
    return commitments, towns


# --- Power from reais


def power_reais(pay: pl.DataFrame, towns: pl.DataFrame) -> dict[str, float | int | None]:
    """Power from ln(1 + January-June reais) of 2015, 2017, 2023 and 2025 only."""
    codes = sorted(set(towns["cd_ibge"].drop_nulls().to_list()))
    janjun = pay.filter(pl.col("year").is_in(NEIGHBOUR_YEARS) & (pl.col("month") <= 6))
    reais: dict[tuple[str, int], float] = {}
    for code, year, total in (
        janjun.group_by(["cd_ibge", "year"])
        .agg(pl.col("vl_net").cast(pl.Float64).sum())
        .iter_rows()
    ):
        reais[(code, year)] = float(total)
    deltas: dict[int, list[float]] = {w: [] for w in WINDOWS}
    logs: list[float] = []
    level_reais: list[float] = []
    positive = False
    for w in WINDOWS:
        for code in codes:
            r_a = reais.get((code, w - 1), 0.0)
            r_c = reais.get((code, w + 1), 0.0)
            if r_a > 0 or r_c > 0:
                positive = True
            a, c = math.log1p(r_a), math.log1p(r_c)
            deltas[w].append(c - a)
            logs.append((a + c) / 2)
            level_reais.append((r_a + r_c) / 2)
    n_all = len(logs)
    baseline = sum(logs) / n_all if n_all else 0.0
    baseline_reais = sum(level_reais) / n_all if n_all else 0.0
    sd_delta: float | None = None
    se_level: float | None = None
    mde_level: float | None = None
    mde_share: float = MDE_NONE
    if n_all > 2:
        ss = 0.0
        for ds in deltas.values():
            if ds:
                m = sum(ds) / len(ds)
                ss += sum((d - m) ** 2 for d in ds)
        s2 = ss / (n_all - 2)
        sd_delta = math.sqrt(s2)
        se_level = math.sqrt(VAR_FACTOR * s2 / n_all)
        mde_level = Z_MDE * se_level
        if positive:
            mde_share = math.expm1(mde_level)
    return {
        "n_town_windows": n_all,
        "baseline_janjun": baseline,
        "sd_delta": sd_delta,
        "se_level": se_level,
        "mde_level": mde_level,
        "mde_share": mde_share,
        "baseline_reais_janjun": baseline_reais,
    }


def build_results(commitments: pl.DataFrame, towns: pl.DataFrame) -> dict[str, Any]:
    """Nested dicts, as in the parent; only `power` differs."""
    pay = parent.payments(commitments)
    return {
        "k1": parent.k1(pay),
        "power": power_reais(pay, towns),
        "k3": parent.k3(pay),
        "design": parent.design(towns),
        "counts": parent.counts(pay),
    }


# --- Summary


def summarize(results: dict[str, Any]) -> str:
    a, p, c3, d, c = (results[k] for k in ("k1", "power", "k3", "design", "counts"))
    num, pct = parent._num, parent._pct
    years = ", ".join(f"{y}: {n}" for y, n in c["years"].items())
    return "\n".join(
        [
            "Fork f1 of the gate of campaign 0020 (idea 0019) on the exploration half. Counts and "
            "design numbers only: no election-year month is compared and no model is fitted.",
            "",
            "## Scale (k1)",
            "",
            f"- Towns with a payment in 2016: {a['towns_2016']}, in 2020: {a['towns_2020']}, "
            f"in 2024: {a['towns_2024']}.",
            f"- Towns with a payment in both 2016 and 2024: {a['towns_2016_2024']}.",
            "",
            "## Power for the ln(1 + reais) outcome (January-June of 2015, 2017, 2023 and 2025)",
            "",
            "- This power block is for the ln(1 + reais) outcome, in log points, not for the "
            "payment count.",
            f"- Town-windows {p['n_town_windows']}; baseline {num(p['baseline_janjun'])} log "
            f"points per town-window; sd of the change {num(p['sd_delta'])}.",
            f"- Mean January-June reais per town-window (nominal, context only): "
            f"{num(p['baseline_reais_janjun'])}.",
            f"- Standard error of the level {num(p['se_level'])}; minimum detectable effect "
            f"{num(p['mde_level'])} log points, or a proportional change of "
            f"{num(p['mde_share'])} (99 means no information).",
            "- The formula ignores that each town appears in both windows, so it is a little "
            "optimistic.",
            "",
            "## Date alignment (k3, non-election years)",
            "",
            f"- Payments with a show date: {c3['rows_dated']}; share of reais with a date: "
            f"{pct(c3['dated_share'])}.",
            f"- Share of dated reais with the show within 1 month of the commitment month: "
            f"{pct(c3['share_within_1m'])}; same month: {pct(c3['share_same_month'])}; show more "
            f"than 1 month earlier: {pct(c3['share_show_earlier'])}; more than 1 month later: "
            f"{pct(c3['share_show_later'])}.",
            "",
            "## Design (eligibility of the mayor)",
            "",
            f"- Towns {d['towns']}. 2016: eligible {d['eligible_2016']}, term-limited "
            f"{d['term_limited_2016']}, unknown {d['eligible_unknown_2016']}. 2024: eligible "
            f"{d['eligible_2024']}, term-limited {d['term_limited_2024']}, unknown "
            f"{d['eligible_unknown_2024']}.",
            "",
            "## Counts",
            "",
            f"- Payments {c['rows']}, towns with a payment {c['towns']}.",
            f"- Payments per year: {years}.",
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
            remote = parent._paths("tcepr_shows_panel", rf"{name}\.parquet$")[0]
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
