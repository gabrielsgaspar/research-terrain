"""Gate for idea 0027: power of the January-April term and date alignment (campaign 0028, step s1).

Idea 0027 (`research/ideas/0027-show-early-rise.md`), campaign
`research/campaigns/0028-show-early-rise/campaign.md` (its run is step s2), following idea 0019 and
campaign 0020. Decisions 0001 and 0011: exploration half only (Paraná is in the non-Amazon list).
It reuses campaign 0020's gate (`explore/0019_timing_gate.py`) through `importlib` and leaves that
file unchanged. Power comes from the non-election years 2015, 2017, 2023 and 2025 only; no
election-year month is compared with anything and no model is fitted. The kill rules of s2 read
`power.mde_share` and `k2.share_within_1m`. Nothing on the exploration half is a finding.
"""

from __future__ import annotations

import argparse
import importlib.util
import math
import os
import sys
import tempfile
from collections.abc import Callable, Iterable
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


gate = _load_script("early_gate_parent_timing_gate", "0019_timing_gate.py")

load = gate.load
payments = gate.payments
k3 = gate.k3
design = gate.design
counts = gate.counts
_paths = gate._paths
Z_MDE = gate.Z_MDE
VAR_FACTOR = gate.VAR_FACTOR
MDE_NONE = gate.MDE_NONE

WINDOWS = (2016, 2024)
NON_ELECTION_YEARS = [2015, 2017, 2023, 2025]
JAN_APR = (1, 2, 3, 4)
CARNIVAL_MONTHS = (2, 3)
JAN_APR_OTHER = (1, 4)
# Month of Carnival Tuesday, written as constants.
CARNIVAL = {"2015": 2, "2016": 2, "2017": 2, "2023": 2, "2024": 2, "2025": 3}


def load_half(
    read: Callable[[str, list[str]], pl.DataFrame], half: frozenset[str]
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Commitments and towns, both restricted to the exploration half on `cd_ibge`."""
    commitments, towns = load(read, half)
    return restrict(commitments, half), restrict(towns, half)


def power_months(
    pay: pl.DataFrame, towns: pl.DataFrame, months: Iterable[int]
) -> dict[str, float | int | None]:
    """Power of the payments in `months`, from 2015, 2017, 2023 and 2025 counts only."""
    codes = sorted(set(towns["cd_ibge"].drop_nulls().to_list()))
    sel = pay.filter(pl.col("year").is_in(NON_ELECTION_YEARS) & pl.col("month").is_in(list(months)))
    counted: dict[tuple[str, int], int] = {}
    for code, year, n in sel.group_by(["cd_ibge", "year"]).len().iter_rows():
        counted[(code, year)] = n
    deltas: dict[int, list[int]] = {w: [] for w in WINDOWS}
    levels: list[float] = []
    for w in WINDOWS:
        for code in codes:
            a = counted.get((code, w - 1), 0)
            c = counted.get((code, w + 1), 0)
            deltas[w].append(c - a)
            levels.append((a + c) / 2)
    n_all = len(levels)
    baseline = sum(levels) / n_all if n_all else 0.0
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
        if baseline > 0:
            mde_share = mde_level / baseline
    return {
        "n_town_windows": n_all,
        "baseline": baseline,
        "sd_delta": sd_delta,
        "se_level": se_level,
        "mde_level": mde_level,
        "mde_share": mde_share,
    }


def build_results(commitments: pl.DataFrame, towns: pl.DataFrame) -> dict[str, Any]:
    """Nested dicts, so a kill rule's dotted path (`power.mde_share`) resolves."""
    pay = payments(commitments)
    return {
        "power": power_months(pay, towns, JAN_APR),
        "power_carn": power_months(pay, towns, CARNIVAL_MONTHS),
        "power_jan_apr_other": power_months(pay, towns, JAN_APR_OTHER),
        "k2": k3(pay),
        "k2_jan_apr": k3(pay.filter(pl.col("month").is_in(list(JAN_APR)))),
        "design": design(towns),
        "counts": counts(pay),
        "carnival": dict(CARNIVAL),
    }


# --- Summary


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.1f}%"


def _num(value: float | None, digits: int = 4) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def _power_lines(label: str, p: dict[str, Any]) -> list[str]:
    return [
        f"- {label}: town-windows {p['n_town_windows']}; baseline {_num(p['baseline'])} "
        f"payments per town-window; sd of the change {_num(p['sd_delta'])}; standard error of "
        f"the level {_num(p['se_level'])}; minimum detectable effect {_num(p['mde_level'])} "
        f"payments, or {_num(p['mde_share'])} of the baseline (99 means no information).",
    ]


def _alignment_line(label: str, k: dict[str, Any]) -> str:
    return (
        f"- {label}: payments with a show date {k['rows_dated']}; share of reais with a date "
        f"{_pct(k['dated_share'])}; share of dated reais with the show within 1 month of the "
        f"commitment month {_pct(k['share_within_1m'])}; same month "
        f"{_pct(k['share_same_month'])}; show more than 1 month earlier "
        f"{_pct(k['share_show_earlier'])}; more than 1 month later "
        f"{_pct(k['share_show_later'])}."
    )


def summarize(results: dict[str, Any]) -> str:
    d, c = results["design"], results["counts"]
    years = ", ".join(f"{y}: {n}" for y, n in c["years"].items())
    return "\n".join(
        [
            "Gate of campaign 0028 (idea 0027) on the exploration half. Only non-election years "
            "(2015, 2017, 2023, 2025) enter power and alignment. No election-year month is "
            "compared and no model is fitted.",
            "",
            "## Power (non-election years 2015, 2017, 2023 and 2025)",
            "",
            *_power_lines("January-April (the number the rule reads: mde share)", results["power"]),
            *_power_lines("February-March (Carnival)", results["power_carn"]),
            *_power_lines("January and April", results["power_jan_apr_other"]),
            "- The formula ignores that each town appears in both windows, so it is a little "
            "optimistic. The main run checks the realised precision.",
            "",
            "## Date alignment (non-election years)",
            "",
            _alignment_line(
                "All months (k2; share within 1 month is read by the rule)", results["k2"]
            ),
            _alignment_line("January-April only", results["k2_jan_apr"]),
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
