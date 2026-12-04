"""Fork f1 of campaign 0022, step s4: the main run with a strict health-claim measure.

Idea 0021 (`research/ideas/0021-brokers-on-the-ballot.md`), campaign
`research/campaigns/0022-brokers-on-the-ballot/campaign.md`, fork file `forks/f1.md`, decision 0015.
It reruns `explore/0021_brokers_main.py` on the exploration half (decisions 0001 and 0011). The one
change: a candidacy is a health claim only when the gate's `health_strict` is true, so a name whose
health word is in `terrain.servicenames.AMBIGUOUS_WORDS` (POSTO, which may be a petrol station) is
neither a health claim nor an other-service claim. Everything else is the parent's, imported.
Only counts and estimates are written. Nothing on the exploration half is a finding.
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
from terrain.servicenames import AMBIGUOUS_WORDS
from terrain.storage import GCSStore

REPO = Path(__file__).resolve().parents[1]


def _load_script(name: str, file: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, REPO / "explore" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


parent = _load_script("brokers_main_strict_f1_parent", "0021_brokers_main.py")
gate = parent.gate

KEY = parent.KEY
VOTE_COLUMNS = parent.VOTE_COLUMNS
COUNCIL = parent.COUNCIL
YEARS = parent.YEARS


# --- Reading


def load_votes(
    read_votes: Callable[[int, list[str]], pl.DataFrame], half: frozenset[str]
) -> pl.DataFrame:
    """Councillor round-1 nominal votes per candidacy key, exploration half, years 2004-2024.

    Each year is restricted right after reading and summed over zones before the next is read.
    """
    parts = []
    for year in YEARS:
        raw = restrict(read_votes(year, VOTE_COLUMNS), half)
        rows = raw.with_columns(pl.col("cd_cargo").cast(pl.Int64, strict=False)).filter(
            (pl.col("cd_cargo") == COUNCIL) & (pl.col("nr_turno") == 1)
        )
        parts.append(
            rows.group_by(KEY).agg(pl.col("qt_votos_nominais").sum().cast(pl.Int64).alias("votes"))
        )
    if not parts:
        return pl.DataFrame(schema={**dict.fromkeys(KEY, pl.Utf8), "votes": pl.Int64})
    return pl.concat(parts, how="vertical_relaxed")


# --- Town-cycle outcomes


def claimed_strict(cands: pl.DataFrame, votes: pl.DataFrame) -> pl.DataFrame:
    """The parent's `claimed`, with `health` = the gate's `health_strict` (no POSTO)."""
    rows = (
        gate.candidacies(cands)
        .filter((pl.col("cd_cargo") == COUNCIL) & pl.col("ano_eleicao").is_in(YEARS))
        .cast({"ano_eleicao": pl.Int64, "cd_eleicao": pl.Int64})
    )
    classified = gate.classify_rows(rows)
    flags = pl.concat(
        [
            rows.select(KEY),
            classified.select(
                "cd_ibge",
                pl.col("health_strict").fill_null(False).alias("health"),
                "other",
            ),
        ],
        how="horizontal",
    )
    joined = flags.join(
        votes.select(*KEY, "votes").cast({"ano_eleicao": pl.Int64, "cd_eleicao": pl.Int64}),
        on=KEY,
        how="left",
    )
    return joined.select(
        "cd_ibge",
        pl.col("ano_eleicao").alias("cycle"),
        "health",
        "other",
        pl.col("votes").fill_null(0).cast(pl.Float64),
    )


# --- Results


def build_results(cands: pl.DataFrame, votes: pl.DataFrame, samu: pl.DataFrame) -> dict[str, Any]:
    """The parent's `build_results` with `claimed_strict`, plus `measure.health_words_excluded`."""
    treat = parent.treatment(samu)
    stacked = parent.stacks(parent.outcomes(claimed_strict(cands, votes)), treat)
    no2012 = treat.filter(pl.col("first") == 2012).select("cd_ibge")
    att_fits = {y: parent.att(stacked, y) for y in parent.OUTCOMES}
    estimates: dict[str, Any] = {
        "att": {y: att_fits[y] for y in parent.OUTCOMES},
        "event": {y: parent.event(stacked, y) for y in parent.EVENT_OUTCOMES},
        "att_no2012": parent.att(stacked.join(no2012, on="cd_ibge", how="anti"), "diff"),
    }
    estimates["finite"] = parent.finite_all(estimates)
    pre = parent._pre(stacked)
    pre_health = pre["share_health"].mean() if pre.height else 0.0
    pre_other = pre["share_other"].mean() if pre.height else 0.0
    baseline = float(pre_health or 0.0)
    towns = treat.filter(~pl.col("early"))
    sample: dict[str, Any] = {
        f"cohort_{g}": towns.filter(pl.col("cohort") == g).height for g in parent.COHORT_OF
    }
    sample["controls_never"] = towns.filter(pl.col("cohort").is_null()).height
    sample["early_left_out"] = treat.filter(pl.col("early")).height
    sample["n_clusters"] = att_fits["diff"]["n_towns"]
    return {
        "estimates": estimates,
        "power": parent.power(baseline, att_fits["diff"]["se"]),
        "sample": sample,
        "cells": parent._cells(stacked),
        "means": {
            "pre": {"share_health": baseline, "share_other": float(pre_other or 0.0)},
        },
        "measure": {"health_words_excluded": sorted(AMBIGUOUS_WORDS)},
    }


# --- Summary


def summarize(results: dict[str, Any]) -> str:
    """The parent's summary plus one line on the strict health measure."""
    text = parent.summarize(results)
    words = ", ".join(results["measure"]["health_words_excluded"])
    line = (
        f"Fork f1: names whose health word is {words} are not counted as health claims "
        "(nor as other-service claims)."
    )
    head, sep, tail = text.partition("\n\n")
    return head + "\n\n" + line + sep + tail


# --- Entry point


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    half = exploration_municipalities(store, national=True)
    files = {
        "candidates": ("tse_candidates", r"candidates\.parquet$"),
        "municipalities": ("municipalities", r"municipalities\.parquet$"),
        "samu_panel": ("samu_panel", r"samu_panel\.parquet$"),
    }
    with tempfile.TemporaryDirectory() as tmp:

        def fetch(manifest: str, pattern: str, columns: list[str]) -> pl.DataFrame:
            remote = gate._paths(manifest, pattern)[0]
            local = Path(tmp) / Path(remote).name
            store.download(remote, local)
            frame = pl.read_parquet(local, columns=columns)
            local.unlink()
            return frame

        def read(name: str, columns: list[str]) -> pl.DataFrame:
            manifest, pattern = files[name]
            return fetch(manifest, pattern, columns)

        def read_votes(year: int, columns: list[str]) -> pl.DataFrame:
            return fetch("tse_results", rf"candidate_votes_{year}\.parquet$", columns)

        cands, samu = gate.load(read, half)
        votes = load_votes(read_votes, half)
    results = build_results(cands, votes, samu)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
