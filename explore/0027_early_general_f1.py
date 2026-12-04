"""Fork f1 of campaign 0028's main run: placebo windows in the 2018 and 2022 general-election years.

Fork file `research/campaigns/0028-show-early-rise/forks/f1.md`, idea 0027
(`research/ideas/0027-show-early-rise.md`), decisions 0001, 0011 and 0015 (exploration half only;
Paraná is in the non-Amazon list). It loads a private copy of `explore/0027_early_main.py` (and
through it `explore/0019_timing_main.py`) with `importlib` and calls its functions unchanged. On
that private copy only, it sets three things: `WINDOWS` and `TRENDS` (2018 and 2022 in place of
2016 and 2024) and, on the copy's 0019 module, `PERIODS[2018]` and `PERIODS[2022]` (copies of
`PERIODS[2016]`, because 0019's `panel` reads `PERIODS[e]`). The 0019 and 0027 files are not
edited. The windows are 2017-2019 and 2021-2023. No mayor faces a vote in 2018 or 2022, so both
readings of the idea predict no January-April excess. Nothing here is a finding.
"""

from __future__ import annotations

import argparse
import importlib.util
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


# A private instance of the parent's script, under a name only this fork uses.
base = _load_script("early_general_f1_parent_early_main", "0027_early_main.py")

WINDOWS = [2018, 2022]
TRENDS = [f"tr_{e}" for e in WINDOWS]
base.WINDOWS = WINDOWS
base.TRENDS = TRENDS
for _e in WINDOWS:
    base.parent.PERIODS[_e] = dict(base.parent.PERIODS[2016])

_f = base._f
_line = base._line
MONTH_NAMES = base.MONTH_NAMES
_paths = base._paths
add_terms = base.add_terms
panel = base.panel
payments = base.payments
power = base.power
build_results = base.build_results


def load_half(
    read: Callable[[str, list[str]], pl.DataFrame], half: frozenset[str]
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Commitments and towns, both restricted to the exploration half on `cd_ibge`."""
    commitments, towns = base.load(read, half)
    return restrict(commitments, half), restrict(towns, half)


def summarize(results: dict[str, Any]) -> str:
    est, pw, sm = results["estimates"], results["power"], results["sample"]
    ct = est["contrast"]
    lines = [
        "Fork f1 of campaign 0028 (idea 0027) on the exploration half only. These are placebo "
        "windows: 2018 and 2022 are general-election years, no mayor faces a vote, and both "
        "readings of the idea predict no January-April excess here. Windows 2017-2019 and "
        "2021-2023; nothing here is a finding.",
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
        f"{ct['town_windows_term_limited']} (eligibility for the next municipal vote).",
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
        "- Carnival: the excess sits in February-March; no mayor is up for a vote in 2018 or "
        "2022, so `carn` is predicted near 0 here.",
        "- Front-loading: the excess is spread over January-April; with no vote, `early` is "
        "predicted near 0 here too.",
        "",
        "## Sample",
        "",
        f"- Towns {sm['towns']}, town-months {sm['town_months']}, payments {sm['payments']} "
        f"in the six window years, town-windows with no payment {sm['zero_town_windows']} "
        "(the Poisson fit drops them).",
        "",
        "## Limits",
        "",
        "- Forking paths: this fork follows a result seen on the same half, so these numbers "
        "are not a test.",
        "- Exploration half only. 2019 and 2023 are not a new mayor's first year: that is 2017 "
        "and 2025, outside these windows.",
        "- 2021-2023: COVID in 2021, and the Carnivals cancelled in 2022 in many towns, so "
        "February-March of 2022 is not a normal Carnival.",
        "- Commitment months, not show dates; no creditor or artist field is read.",
        "- Paraná only; counts only (no reais outcome).",
    ]
    return "\n".join(lines)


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
