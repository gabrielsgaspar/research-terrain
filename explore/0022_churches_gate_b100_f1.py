"""Fork f1 of the churches gate: design B's close pairs within 1.00% of valid votes (idea 0022).

Campaign 0023, fork f1 of step s2 (the gate is `explore/0022_churches_gate.py`, step s1). The parent
gate is loaded, not rewritten: every loader, design A, the pre-period stand-in, the covariates, the
model, the seed, the draws and the way the two designs are combined are the parent's, called from
the parent module. The one change is design B's close-pair window: |margin| <= 1.00% of valid votes
(0.010) instead of 0.50%. Decisions 0017, 0011, 0003 and 0015 (forks).

Exploration half only: every input is restricted to it right after it is read. `town_year` rows of
2020 or later are dropped as they are read (the parent's loader). Only counts and estimates are
written, never a name.
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

import polars as pl

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.storage import GCSStore
from terrain.strongholds import (
    candidacy_votes,
    main_election,
    margins,
    valid_votes,
    within_list_pairs,
)

REPO = Path(__file__).resolve().parents[1]


def _load(name: str, file: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, REPO / "explore" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses look the module up by name
    spec.loader.exec_module(module)
    return module


# The parent gate (not rewritten). Its own import of the 0012 model comes with it.
parent = _load("churches_gate_parent_b100_f1", "0022_churches_gate.py")

WINDOW = 0.010  # 1.00% of valid votes; the parent's is 0.005
Read = parent.Read


def close_pairs_year_window(
    cv: pl.DataFrame, turnout: pl.DataFrame, year: int, window: float = WINDOW
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Non-inverted pairs within `window` of one year, and the (`sg_ue`, `cd_ibge`) crosswalk.

    The parent's `close_pairs_year`, with `window` in place of its 0.50%.
    """
    main = main_election(cv)
    paired = margins(within_list_pairs(candidacy_votes(cv, year, main)), valid_votes(turnout, main))
    close = paired.filter(~pl.col("inverted") & (pl.col("margin").abs() <= window + parent.EDGE))
    pairs = close.select(
        pl.col("cd_ibge").cast(pl.Utf8),
        pl.col("sg_ue").cast(pl.Utf8),
        pl.col("cd_eleicao").cast(pl.Int64),
        pl.lit(year).cast(pl.Int64).alias("election"),
        pl.col("margin").cast(pl.Float64),
        pl.col("elected_sq").cast(pl.Utf8).alias("sq_elected"),
        pl.col("other_sq").cast(pl.Utf8).alias("sq_other"),
    )
    crosswalk = cv.select(pl.col("sg_ue").cast(pl.Utf8), pl.col("cd_ibge").cast(pl.Utf8)).unique()
    return pairs, crosswalk


def load_close_pairs_window(
    read: Read, half: frozenset[str], window: float = WINDOW
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Close pairs of 2008-2020, from candidate votes and turnout restricted as they are read."""
    pairs, walk = [], []
    for year in parent.ELECTIONS:
        cv = restrict(
            read("tse_results", rf"candidate_votes_{year}\.parquet$", list(parent.VOTES_COLUMNS)),
            half,
        )
        turnout = restrict(
            read("tse_results", rf"turnout_{year}\.parquet$", list(parent.TURNOUT_COLUMNS)), half
        )
        one, crosswalk = close_pairs_year_window(cv, turnout, year, window)
        pairs.append(one)
        walk.append(crosswalk)
    return pl.concat(pairs, how="vertical_relaxed"), pl.concat(walk).unique()


def build(read: Read, half: frozenset[str], n_draws: int = parent.DRAWS) -> dict[str, Any]:
    """The parent's `build`, with the close pairs taken at `WINDOW`."""
    town_year = parent.load_town_year(read, half)
    pre = parent.pre_period(town_year)
    del town_year
    town = parent.load_town(read, half)
    panel = parent.load_mayor(read, half)
    a = parent.run_design_a(panel, pre, n_draws)
    del panel
    pairs, crosswalk = load_close_pairs_window(read, half, WINDOW)
    cands = parent.load_candidates(read, half, crosswalk)
    table = parent.design_b_pairs(pairs, cands, pre)
    b = parent.run_design_b(table, n_draws)
    results = parent.combine(a, b, parent.k2a_block(town), parent.coverage_block(town))
    results["b"]["counts"]["window"] = WINDOW
    return results


def summarize(results: dict[str, Any]) -> str:
    """The parent's summary, with the window stated and the incumbent-lean caveat added."""
    lines = parent.summarize(results).split("\n")
    lines[0] = (
        "Fork f1 of step s2 (campaign 0023, idea 0022): design B uses a 1.00% window "
        "(a fork of step s2). Exploration half only; counts and estimates, no names."
    )
    text = "\n".join(lines).replace("(0.50% of valid votes)", "(1.00% of valid votes)")
    caveat = (
        "- Wider windows may lean towards incumbents (the window lessons of idea 0001 in "
        "`research/lessons.md`): read the 1.00% window with that in mind."
    )
    return text + "\n" + caveat


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:

        def read(manifest: str, pattern: str, columns: list[str]) -> pl.DataFrame:
            remote = parent._paths(manifest, pattern)[0]
            local = Path(tmp) / Path(remote).name
            store.download(remote, local)
            frame = pl.read_parquet(local, columns=columns)
            local.unlink()
            return frame

        results = build(read, half)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
