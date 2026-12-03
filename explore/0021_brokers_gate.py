"""Gate for idea 0021: service-claim ballot names, SAMU panel coverage and cohorts (campaign 0022).

Idea 0021 (`research/ideas/0021-brokers-on-the-ballot.md`, "Design"), campaign
`research/campaigns/0022-brokers-on-the-ballot/` step s1 (its run is step s2), decisions 0001 and
0011 (national exploration half). It reads `tse_candidates`, `municipalities` and `samu_panel`,
joins candidacies to `cd_ibge` and restricts candidacies and the SAMU panel to the exploration
half right after reading. The name rule is `terrain.servicenames`, used as it is. It writes counts
only: no name is crossed with SAMU treatment or cohort, no vote is read and no model is fitted.
`results.json` carries the three fields that the kill rules of s2 read
(`k1.min_health_2008_2024`, `k3.coverage_share`, `k4.towns_first_2012_2023`). Nothing on the
exploration half is a finding.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import tempfile
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

import polars as pl

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.servicenames import (
    AMBIGUOUS_WORDS,
    HEALTH,
    HEALTH_WORDS,
    OTHER,
    OTHER_WORDS,
    classify,
)
from terrain.storage import GCSStore

REPO = Path(__file__).resolve().parents[1]
MANIFESTS = REPO / "data" / "manifests" / "build"

CANDIDATE_COLUMNS = [
    "ano_eleicao",
    "cd_eleicao",
    "cd_cargo",
    "sg_ue",
    "sq_candidato",
    "nm_urna_candidato",
]
MUNICIPALITY_COLUMNS = ["cd_ibge", "cd_tse"]
SAMU_COLUMNS = ["cd_ibge", "year", "n_mobile_urgency", "in_cnes"]

CYCLES = tuple(range(2000, 2028, 4))
COUNCIL, MAYOR = 13, 11
KILL_CYCLES = (2008, 2012, 2016, 2020, 2024)  # the cycles of `min_*_2008_2024`
PANEL_YEARS = range(2005, 2025)
EARLY_YEARS = range(2005, 2012)
# First vote after the first treated year: `first` in [lo, hi] votes in `cycle`.
COHORTS = {"cohort_2016": (2012, 2015), "cohort_2020": (2016, 2019), "cohort_2024": (2020, 2023)}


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
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Candidacies with `cd_ibge` and the SAMU panel, both restricted to the exploration half."""
    towns = read("municipalities", MUNICIPALITY_COLUMNS).filter(pl.col("cd_tse").is_not_null())
    joined = read("candidates", CANDIDATE_COLUMNS).join(
        towns, left_on="sg_ue", right_on="cd_tse", how="inner"
    )
    joined = restrict(joined, half)
    samu = restrict(read("samu_panel", SAMU_COLUMNS), half)
    return joined, samu


# --- Candidacies and claims


def candidacies(df: pl.DataFrame) -> pl.DataFrame:
    """Cycles 2000-2024, councillors and mayors, the year's main election, one row per candidacy.

    The main election of a year is the `cd_eleicao` with the most councillor rows (the smallest on
    a tie); rows of any other election of that year are dropped.
    """
    rows = df.with_columns(pl.col("cd_cargo").cast(pl.Int64, strict=False)).filter(
        pl.col("ano_eleicao").is_in(CYCLES) & pl.col("cd_cargo").is_in([COUNCIL, MAYOR])
    )
    main = (
        rows.filter(pl.col("cd_cargo") == COUNCIL)
        .group_by("ano_eleicao", "cd_eleicao")
        .agg(pl.len().alias("n"))
        .sort(["ano_eleicao", "n", "cd_eleicao"], descending=[False, True, False])
        .unique("ano_eleicao", keep="first", maintain_order=True)
        .select("ano_eleicao", "cd_eleicao")
    )
    return rows.join(main, on=["ano_eleicao", "cd_eleicao"], how="inner").unique(
        ["ano_eleicao", "cd_eleicao", "sg_ue", "sq_candidato"], keep="first", maintain_order=True
    )


def classify_rows(df: pl.DataFrame) -> pl.DataFrame:
    """Year, office, town, claim category and word per candidacy. The name stays in memory only."""
    cache: dict[str | None, tuple[str | None, str | None]] = {}
    categories: list[str | None] = []
    words: list[str | None] = []
    for name in df["nm_urna_candidato"].to_list():
        if name not in cache:
            cache[name] = classify(name)
        category, word = cache[name]
        categories.append(category)
        words.append(word)
    out = df.select(
        pl.col("ano_eleicao").alias("year"),
        pl.col("cd_cargo").alias("office"),
        pl.col("cd_ibge"),
    ).with_columns(
        pl.Series("category", categories, dtype=pl.Utf8),
        pl.Series("word", words, dtype=pl.Utf8),
    )
    return out.with_columns(
        (pl.col("category") == HEALTH).fill_null(False).alias("health"),
        ((pl.col("category") == HEALTH) & ~pl.col("word").is_in(sorted(AMBIGUOUS_WORDS))).alias(
            "health_strict"
        ),
        (pl.col("category") == OTHER).fill_null(False).alias("other"),
    ).with_columns((pl.col("health") | pl.col("other")).alias("service"))


def _by_cycle(df: pl.DataFrame, column: str) -> dict[str, int]:
    return {str(c): df.filter((pl.col("year") == c) & pl.col(column)).height for c in CYCLES}


def claims(df: pl.DataFrame) -> dict[str, Any]:
    """k1 and counts blocks from classified candidacies."""
    k1: dict[str, Any] = {
        f"{kind}_by_cycle": _by_cycle(df, kind)
        for kind in ("health", "health_strict", "other", "service")
    }
    k1["min_health_2008_2024"] = min(k1["health_by_cycle"][str(c)] for c in KILL_CYCLES)
    k1["min_service_2008_2024"] = min(k1["service_by_cycle"][str(c)] for c in KILL_CYCLES)
    out: dict[str, Any] = {"k1": k1}
    for key, office in (("council", COUNCIL), ("mayor", MAYOR)):
        sub = df.filter(pl.col("office") == office)
        out[key] = {
            str(c): {
                "candidacies": sub.filter(pl.col("year") == c).height,
                **{
                    kind: sub.filter((pl.col("year") == c) & pl.col(kind)).height
                    for kind in ("health", "health_strict", "other")
                },
            }
            for c in CYCLES
        }
    matched = Counter(w for w in df["word"].to_list() if w is not None)
    out["words"] = {w.replace(" ", "_"): matched.get(w, 0) for w in HEALTH_WORDS + OTHER_WORDS}
    out["towns"] = df["cd_ibge"].n_unique()
    out["towns_with_health"] = {
        str(c): df.filter((pl.col("year") == c) & pl.col("health"))["cd_ibge"].n_unique()
        for c in CYCLES
    }
    return out


# --- SAMU panel


def coverage(samu: pl.DataFrame) -> dict[str, Any]:
    """k3: town-years of the panel (exploration towns x 20) with `in_cnes` true."""
    town_years = samu["cd_ibge"].n_unique() * len(PANEL_YEARS)
    covered = samu.filter(pl.col("year").is_in(PANEL_YEARS) & pl.col("in_cnes").fill_null(False))
    return {
        "town_years": town_years,
        "covered": covered.height,
        "coverage_share": covered.height / town_years if town_years else 0,
    }


def cohorts(samu: pl.DataFrame) -> dict[str, int]:
    """k4: towns by first year with a mobile urgency unit (2012 on, if not early)."""
    towns = samu["cd_ibge"].unique().to_list()
    active = samu.filter(pl.col("year").is_in(PANEL_YEARS) & (pl.col("n_mobile_urgency") > 0))
    years: dict[str, list[int]] = {t: [] for t in towns}
    for town, year in active.select("cd_ibge", "year").iter_rows():
        years[town].append(year)
    early = [t for t, ys in years.items() if any(y in EARLY_YEARS for y in ys)]
    first: dict[str, int | None] = {}
    for town, ys in years.items():
        if town in early:
            continue
        later = [y for y in ys if y >= 2012]
        first[town] = min(later) if later else None
    in_range = [y for y in first.values() if y is not None and y <= 2023]
    out = {
        "towns_early": len(early),
        "towns_first_2012_2023": len(in_range),
        "towns_first_2013_2023": sum(y >= 2013 for y in in_range),
        "towns_first_2024": sum(y == 2024 for y in first.values()),
        "towns_never": sum(y is None for y in first.values()),
    }
    for key, (low, high) in COHORTS.items():
        out[key] = sum(y is not None and low <= y <= high for y in first.values())
    return out


# --- Results


def build_results(cands: pl.DataFrame, samu: pl.DataFrame) -> dict[str, Any]:
    """Nested dicts, so a kill rule's dotted path (`k1.min_health_2008_2024`) resolves."""
    blocks = claims(classify_rows(candidacies(cands)))
    return {
        "k1": blocks["k1"],
        "counts": {
            "council": blocks["council"],
            "mayor": blocks["mayor"],
            "words": blocks["words"],
            "towns": blocks["towns"],
            "towns_with_health": blocks["towns_with_health"],
        },
        "k3": coverage(samu),
        "k4": cohorts(samu),
    }


def _pct(value: float) -> str:
    return f"{value * 100:.1f}%"


def _row(values: dict[str, int]) -> str:
    return ", ".join(f"{y}: {n}" for y, n in values.items())


def summarize(results: dict[str, Any]) -> str:
    k1, c, k3, k4 = (results[k] for k in ("k1", "counts", "k3", "k4"))
    return "\n".join(
        [
            "Gate of campaign 0022 (idea 0021) on the exploration half. Counts only: no name is "
            "compared across treatment or cohort and no model is fitted.",
            "",
            "## Ballot names (k1, candidacies per cycle, councillors and mayors together)",
            "",
            f"- Health claim: {_row(k1['health_by_cycle'])}.",
            f"- Health claim without the word POSTO: {_row(k1['health_strict_by_cycle'])}.",
            f"- Other service claim: {_row(k1['other_by_cycle'])}.",
            f"- Any service claim: {_row(k1['service_by_cycle'])}.",
            f"- Smallest health count over 2008-2024: {k1['min_health_2008_2024']} (the number "
            f"the rule reads); smallest service count: {k1['min_service_2008_2024']}.",
            f"- Towns with at least one candidacy: {c['towns']}. Towns with a health claim: "
            f"{_row(c['towns_with_health'])}.",
            "",
            "## SAMU panel coverage (k3)",
            "",
            f"- Town-years of the panel: {k3['town_years']}; with the unit in CNES: "
            f"{k3['covered']} ({_pct(k3['coverage_share'])}, the number the rule reads).",
            "",
            "## Treatment cohorts (k4)",
            "",
            "SAMU treatment counts from 2012 on, because SAMU vehicles entered CNES in a wave "
            'around 2012 (`data/contracts/samu_panel.md`, "Known limits").',
            "",
            f"- Towns with a unit in 2005-2011: {k4['towns_early']}.",
            f"- First unit 2012-2023: {k4['towns_first_2012_2023']} (the number the rule reads); "
            f"2013-2023: {k4['towns_first_2013_2023']}; in 2024: {k4['towns_first_2024']}; "
            f"never through 2024: {k4['towns_never']}.",
            f"- First vote after the first unit: 2016: {k4['cohort_2016']}, 2020: "
            f"{k4['cohort_2020']}, 2024: {k4['cohort_2024']}.",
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
    files = {
        "candidates": ("tse_candidates", r"candidates\.parquet$"),
        "municipalities": ("municipalities", r"municipalities\.parquet$"),
        "samu_panel": ("samu_panel", r"samu_panel\.parquet$"),
    }
    with tempfile.TemporaryDirectory() as tmp:

        def read(name: str, columns: list[str]) -> pl.DataFrame:
            manifest, pattern = files[name]
            remote = _paths(manifest, pattern)[0]
            local = Path(tmp) / Path(remote).name
            store.download(remote, local)
            frame = pl.read_parquet(local, columns=columns)
            local.unlink()
            return frame

        cands, samu = load(read, half)
    results = build_results(cands, samu)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
