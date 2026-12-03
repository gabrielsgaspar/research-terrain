"""Gate for idea 0015: measurement, scale, geography and power of the shows panel (campaign 0018).

Idea 0015 (`research/ideas/0015-same-show-different-price.md`, "Declared before any data" and
"Design"), campaign `research/campaigns/0018-same-show-different-price/` step s1 (its run is step
s2), decisions 0001 and 0011 (exploration half; Paraná is in the non-Amazon list). It reads
`tcepr_shows_panel` (`commitments.parquet`, `towns.parquet` and `coverage.parquet`) and restricts
the commitments and the towns to the exploration half right after reading. It writes counts and
shares only: no fee is compared across buyers, no fee is transformed and no model is fitted.
`results.json` carries the four fields that the kill rules of s2 read (`k1.share_single`,
`k2.artists_5_in_12`, `k3.matched_share`, `power.mde_sigma_1283`). Nothing on the exploration half
is a finding.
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

COMMITMENT_COLUMNS = [
    "cd_ibge",
    "verdict",
    "vl_empenho",
    "dt_empenho",
    "artist_key",
    "ym",
    "fully_reversed",
    "covid",
    "pre_election",
    "eligible",
]
TOWN_COLUMNS = ["cd_ibge", "year"]
COVERAGE_COLUMNS = ["year", "reais_unmatched"]

# k1: the single-show attempts that make the denominator of `share_single`.
SINGLE_VERDICTS = ("one_show", "no_artist", "multi_artist", "no_show_item")
# k2: a window of 12 calendar months, both ends included, holds at least 5 rows.
WINDOW_MONTHS = 12
MIN_SHOWS = 5
# k4: 3.53 = 2.69 (two-sided, alpha 0.05/7) + 0.84 (80% power); 99 stands for "no information".
Z_MDE = 3.53
MDE_NONE = 99.0
SIGMAS = {"mde_sigma_1283": 1.283, "mde_sigma_0_3": 0.3, "mde_sigma_0_5": 0.5, "mde_sigma_0_7": 0.7}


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
) -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    """Commitments and towns (both restricted to the exploration half on `cd_ibge`), and coverage.

    Coverage has no `cd_ibge`: its unmatched reais belong to rows whose half is unknown.
    """
    commitments = restrict(read("commitments", COMMITMENT_COLUMNS), half)
    towns = restrict(read("towns", TOWN_COLUMNS), half)
    coverage = read("coverage", COVERAGE_COLUMNS)
    return commitments, towns, coverage


# --- Blocks


def _reais(df: pl.DataFrame) -> float:
    return float(df["vl_empenho"].cast(pl.Float64).sum() or 0.0)


def _share(part: float, whole: float) -> float | None:
    return part / whole if whole > 0 else None


def measurement(df: pl.DataFrame) -> dict[str, float | None]:
    """k1: shares of reais. A null `vl_empenho` adds nothing."""
    total = _reais(df)
    one = _reais(df.filter(pl.col("verdict") == "one_show"))
    single = _reais(df.filter(pl.col("verdict").is_in(SINGLE_VERDICTS)))
    literal = _reais(
        df.filter(
            pl.col("artist_key").is_not_null()
            & pl.col("dt_empenho").is_not_null()
            & pl.col("vl_empenho").is_not_null()
        )
    )
    bundle = _reais(df.filter(pl.col("verdict") == "bundle"))
    return {
        "share_single": _share(one, single),
        "share_literal": _share(literal, total),
        "share_strict": _share(one, total),
        "bundle_share": _share(bundle, total),
    }


def _month_index(ym: int) -> int:
    return ym // 100 * 12 + ym % 100 - 1


def has_dense_window(months: list[int]) -> bool:
    """True if some window of 12 calendar months (both ends in) holds at least 5 of `months`."""
    ordered = sorted(months)
    k = MIN_SHOWS - 1
    return any(ordered[i + k] - ordered[i] <= WINDOW_MONTHS - 1 for i in range(len(ordered) - k))


def scale(df: pl.DataFrame) -> dict[str, int]:
    """k2: artist keys with at least 5 `one_show` rows within 12 consecutive months."""
    one = df.filter(pl.col("verdict") == "one_show")
    dated = one.filter(pl.col("artist_key").is_not_null() & pl.col("ym").is_not_null())
    by_artist = dated.group_by("artist_key").agg(pl.col("ym"))
    dense = sum(
        has_dense_window([_month_index(int(y)) for y in yms]) for yms in by_artist["ym"].to_list()
    )
    return {
        "artists_5_in_12": dense,
        "keys": one["artist_key"].drop_nulls().n_unique(),
        "one_show_rows": one.height,
    }


def geography(df: pl.DataFrame, coverage: pl.DataFrame) -> dict[str, float | None]:
    """k3: reais of exploration-half rows over those plus the reais of rows with no municipality."""
    matched = _reais(df)
    unmatched = float(coverage["reais_unmatched"].cast(pl.Float64).sum() or 0.0)
    return {"matched_share": _share(matched, matched + unmatched)}


def mde(s_pre: float, s_out: float, sigma: float) -> float:
    """Minimum detectable effect of D1 for a given sigma; 99 if either information is 0."""
    if s_pre <= 0 or s_out <= 0:
        return MDE_NONE
    return Z_MDE * sigma * math.sqrt(1 / s_pre + 1 / s_out)


def power(df: pl.DataFrame) -> dict[str, float | int | None]:
    """k4: information of the cells (artist key x month), from counts of buyers only.

    Rows: `one_show`, artist key, month and `eligible` present, not fully reversed, not COVID.
    """
    rows = df.filter(
        (pl.col("verdict") == "one_show")
        & pl.col("artist_key").is_not_null()
        & pl.col("ym").is_not_null()
        & pl.col("eligible").is_not_null()
        & ~pl.col("fully_reversed")
        & ~pl.col("covid")
    )
    cells = rows.group_by(["artist_key", "ym"]).agg(
        pl.col("cd_ibge").filter(pl.col("eligible")).n_unique().alias("n_e"),
        pl.col("cd_ibge").filter(~pl.col("eligible")).n_unique().alias("n_t"),
        pl.col("pre_election").fill_null(False).any().alias("pre"),
    )
    s_pre = s_out = 0.0
    both_pre = both_out = 0
    total_n = 0
    for cell in cells.iter_rows(named=True):
        n_e, n_t = cell["n_e"], cell["n_t"]
        n = n_e + n_t
        total_n += n
        info = n_e * n_t / n
        both = n_e >= 1 and n_t >= 1
        if cell["pre"]:
            s_pre += info
            both_pre += both
        else:
            s_out += info
            both_out += both
    out: dict[str, float | int | None] = {
        "s_pre": s_pre,
        "s_out": s_out,
        "cells_pre_both": both_pre,
        "cells_out_both": both_out,
        "buyers_per_cell_mean": total_n / cells.height if cells.height else None,
    }
    for key, sigma in SIGMAS.items():
        out[key] = mde(s_pre, s_out, sigma)
    return out


def counts(df: pl.DataFrame, towns: pl.DataFrame) -> dict[str, Any]:
    """Rows, `one_show` rows, buyers with a commitment, town-year rows, rows per year of `ym`."""
    per_year = (
        df.filter(pl.col("ym").is_not_null())
        .group_by((pl.col("ym") // 100).alias("year"))
        .agg(pl.len().alias("n"))
        .sort("year")
    )
    return {
        "rows": df.height,
        "one_show": df.filter(pl.col("verdict") == "one_show").height,
        "towns": df["cd_ibge"].drop_nulls().n_unique(),
        "town_rows": towns.height,
        "years": {str(y): n for y, n in per_year.iter_rows()},
    }


def build_results(df: pl.DataFrame, towns: pl.DataFrame, coverage: pl.DataFrame) -> dict[str, Any]:
    """Nested dicts, so a kill rule's dotted path (`k1.share_single`) resolves; no key has a dot."""
    return {
        "k1": measurement(df),
        "k2": scale(df),
        "k3": geography(df, coverage),
        "power": power(df),
        "counts": counts(df, towns),
    }


# --- Summary


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.1f}%"


def _num(value: float | None, digits: int = 4) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def summarize(results: dict[str, Any]) -> str:
    k1, k2, k3, p, c = (results[k] for k in ("k1", "k2", "k3", "power", "counts"))
    years = ", ".join(f"{y}: {n}" for y, n in c["years"].items())
    return "\n".join(
        [
            "Gate of campaign 0018 (idea 0015) on the exploration half. Counts and shares only: "
            "no fee is compared and no model is fitted.",
            "",
            "## Measurement (k1, shares of reais)",
            "",
            f"- One-show reais over single-show attempts (one_show, no_artist, multi_artist, "
            f"no_show_item): {_pct(k1['share_single'])}. This is the number the rule reads.",
            f"- Rows with artist, date and fee over all rows (literal reading): "
            f"{_pct(k1['share_literal'])}.",
            f"- One-show reais over all reais (strict reading): {_pct(k1['share_strict'])}.",
            f"- Bundles over all reais (descriptive): {_pct(k1['bundle_share'])}.",
            "",
            "## Scale (k2)",
            "",
            f"- Artist keys with at least 5 one-show commitments within 12 consecutive months: "
            f"{k2['artists_5_in_12']} (of {k2['keys']} keys and {k2['one_show_rows']} one-show "
            "rows).",
            "",
            "## Geography (k3)",
            "",
            f"- Reais matched to an exploration-half municipality over those plus the reais of "
            f"commitments that matched no municipality: {_pct(k3['matched_share'])}.",
            "",
            "## Power (k4)",
            "",
            f"- Information S_pre {_num(p['s_pre'])}, S_out {_num(p['s_out'])}; cells with both "
            f"kinds of buyer: {p['cells_pre_both']} before elections, {p['cells_out_both']} "
            f"otherwise; mean buyers per cell {_num(p['buyers_per_cell_mean'])}.",
            f"- Minimum detectable effect of D1 (ln points): {_num(p['mde_sigma_1283'])} at "
            f"sigma 1.283 (the number the rule reads), {_num(p['mde_sigma_0_3'])} at 0.3, "
            f"{_num(p['mde_sigma_0_5'])} at 0.5, {_num(p['mde_sigma_0_7'])} at 0.7. 99 means no "
            "information.",
            "- The formula ignores clustering by buyer, so it is optimistic: the main run's real "
            "precision is lower.",
            "- Sigma 1.283 is cited from Best, Hjort and Szakonyi (October 2019 working paper, "
            "section 4.3); the spread within one artist and month is probably smaller.",
            "",
            "## Counts",
            "",
            f"- Rows {c['rows']}, one-show rows {c['one_show']}, buyers {c['towns']}, "
            f"town-year rows {c['town_rows']}.",
            f"- Rows per year: {years}.",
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

        commitments, towns, coverage = load(read, half)
    results = build_results(commitments, towns, coverage)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
