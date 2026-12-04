"""Gate for idea 0023: green platforms per race, the smoke's spread and power (campaign 0024, s1).

Idea 0023 (`research/ideas/0023-smoke-green-platforms.md`, "Design"), campaign
`research/campaigns/0024-smoke-green-platforms/` step s1 (its run is step s2), decisions 0001 and
0011 (national exploration half). It reads `platform_segments`, `smoke_exposure` and the 2020
mayoral votes of `tse_results`, and restricts every table to the exploration half right after
reading. The green rule is `terrain.greenwords`, used as it is. It reads no 2024 vote and fits no
model. `results.json` carries the three fields that the kill rules of s2 read
(`k1.races_one_green`, `k2.tercile_gap`, `k3.mde_pp`). Counts and the listed numbers only: no
segment text, name or identifier is written. Nothing on the exploration half is a finding.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.greenwords import cutoff, green_share, is_green, is_green_platform
from terrain.storage import GCSStore, Store

REPO = Path(__file__).resolve().parents[1]
MANIFESTS = REPO / "data" / "manifests" / "build"

CANDIDACY_COLUMNS = ["year", "cd_ibge", "sq_candidato", "status"]
SEGMENT_COLUMNS = ["cd_ibge", "sq_candidato", "text"]
SMOKE_COLUMNS = ["cd_ibge", "aod_diff", "aod_diff_base", "local_fire"]
VOTE_COLUMNS = [
    "cd_tipo_eleicao",
    "cd_cargo",
    "nr_turno",
    "cd_ibge",
    "sq_candidato",
    "qt_votos_nominais_validos",
]
STATUSES = ("text", "no_text", "unreadable", "no_pdf")
YEARS = (2020, 2024)
ORDINARY, MAYOR, ROUND_ONE = 2, "11", 1
MDE_FACTOR = 2.8  # 80% power, 5% two-sided
MDE_KILLS = 100.0

# Which file of which manifest each table comes from (the pattern is on the path).
FILES = {
    "candidacies": ("platform_segments", r"candidacies\.parquet$"),
    "segments_2020": ("platform_segments", r"segments_2020\.parquet$"),
    "segments_2024": ("platform_segments", r"segments_2024\.parquet$"),
    "smoke": ("smoke_exposure", r"smoke_exposure\.parquet$"),
    "votes_2020": ("tse_results", r"candidate_votes_2020\.parquet$"),
}
COLUMNS = {
    "candidacies": CANDIDACY_COLUMNS,
    "segments_2020": SEGMENT_COLUMNS,
    "segments_2024": SEGMENT_COLUMNS,
    "smoke": SMOKE_COLUMNS,
    "votes_2020": VOTE_COLUMNS,
}


# --- Reading


def _paths(manifest: str, pattern: str, manifests: Path = MANIFESTS) -> list[str]:
    data = json.loads((manifests / f"{manifest}.json").read_text(encoding="utf-8"))
    hits = sorted(
        f["path"]
        for f in data["files"]
        if re.search(pattern, f["path"]) and not f["path"].startswith("sealed/")
    )
    if not hits:
        raise SystemExit(f"{manifest}: no file matches {pattern}")
    return hits


def load(store: Store, workdir: Path, manifests: Path = MANIFESTS) -> dict[str, pl.DataFrame]:
    """Every table, each restricted to the exploration half right after it is read."""
    half = exploration_municipalities(store, national=True)
    tables: dict[str, pl.DataFrame] = {}
    for name, (manifest, pattern) in FILES.items():
        remote = _paths(manifest, pattern, manifests)[0]
        local = workdir / f"{name}.parquet"
        store.download(remote, local)
        frame = pl.read_parquet(local, columns=COLUMNS[name])
        local.unlink()
        tables[name] = restrict(frame, half)
    return tables


# --- Green platforms


def green_shares(candidacies: pl.DataFrame, segments: pl.DataFrame) -> dict[tuple[str, str], Any]:
    """(town, candidacy) -> (green share or None, has a green segment), one year's candidacies."""
    texts: dict[tuple[str, str], list[str]] = {}
    for town, sq, text in segments.select("cd_ibge", "sq_candidato", "text").iter_rows():
        if text is not None:
            texts.setdefault((town, sq), []).append(text)
    out: dict[tuple[str, str], Any] = {}
    for town, sq in candidacies.select("cd_ibge", "sq_candidato").iter_rows():
        segs = texts.get((town, sq), [])
        out[(town, sq)] = (green_share(segs), any(is_green(s) for s in segs))
    return out


def _quantile(values: list[float], q: float) -> float:
    return float(np.quantile(np.asarray(values, dtype=float), q, method="linear"))


# --- Results


def _year_counts(cands: pl.DataFrame, shares: dict[int, dict], cut: float) -> dict[str, Any]:
    by_status: dict[str, dict[str, int]] = {}
    green_share_n: dict[str, int] = {}
    green_any_n: dict[str, int] = {}
    for year in YEARS:
        sub = cands.filter(pl.col("year") == year)
        counts = {s: sub.filter(pl.col("status") == s).height for s in STATUSES}
        for status in sub["status"].unique().to_list():
            counts.setdefault(status, sub.filter(pl.col("status") == status).height)
        by_status[str(year)] = counts
        values = shares[year].values()
        green_share_n[str(year)] = sum(is_green_platform(s, cut) for s, _ in values)
        green_any_n[str(year)] = sum(a for _, a in values)
    return {"candidacies": by_status, "green_share": green_share_n, "green_any": green_any_n}


def _races_2024(cands: pl.DataFrame, towns: set[str]) -> dict[str, list[tuple[str, str]]]:
    """Analysis towns with at least two 2024 candidacies: town -> its candidacy keys."""
    races: dict[str, list[tuple[str, str]]] = {}
    for town, sq in (
        cands.filter(pl.col("year") == 2024).select("cd_ibge", "sq_candidato").iter_rows()
    ):
        if town in towns:
            races.setdefault(town, []).append((town, sq))
    return {t: keys for t, keys in races.items() if len(keys) >= 2}


def _gap(towns: pl.DataFrame, column: str) -> dict[str, Any]:
    """Terciles of `column` over the rows given (non-null only): q1, q2, means and the gap."""
    values = [v for v in towns[column].to_list() if v is not None]
    if not values:
        return {"q1": 0.0, "q2": 0.0, "mean_bottom": 0.0, "mean_top": 0.0, "gap": 0.0, "n": 0}
    q1, q2 = _quantile(values, 1 / 3), _quantile(values, 2 / 3)
    bottom = [v for v in values if v <= q1]
    top = [v for v in values if v > q2]
    mean_bottom = float(np.mean(bottom)) if bottom else 0.0
    mean_top = float(np.mean(top)) if top else 0.0
    return {
        "q1": q1,
        "q2": q2,
        "mean_bottom": mean_bottom,
        "mean_top": mean_top,
        "gap": mean_top - mean_bottom,
        "n": len(values),
        "n_bottom": len(bottom),
        "n_top": len(top),
        "n_middle": len(values) - len(bottom) - len(top),
    }


def _race_spread(votes: pl.DataFrame, green: set[tuple[str, str]]) -> list[float]:
    """`d` of each 2020 race with exactly one green candidacy (shares in percentage points)."""
    rows = (
        votes.filter(
            (pl.col("cd_tipo_eleicao") == ORDINARY)
            & (pl.col("cd_cargo") == MAYOR)
            & (pl.col("nr_turno") == ROUND_ONE)
        )
        .group_by("cd_ibge", "sq_candidato")
        .agg(pl.col("qt_votos_nominais_validos").sum().alias("votes"))
    )
    races: dict[str, list[tuple[str, int]]] = {}
    for town, sq, n in rows.iter_rows():
        races.setdefault(town, []).append((sq, int(n or 0)))
    spread: list[float] = []
    for town, cands in races.items():
        if len(cands) < 2 or any(n <= 0 for _, n in cands):
            continue
        total = sum(n for _, n in cands)
        shares = {sq: 100 * n / total for sq, n in cands}
        ones = [sq for sq in shares if (town, sq) in green]
        if len(ones) != 1:
            continue
        others = [s for sq, s in shares.items() if sq != ones[0]]
        spread.append(shares[ones[0]] - sum(others) / len(others))
    return spread


def build_results(tables: dict[str, pl.DataFrame]) -> dict[str, Any]:
    """Nested dicts, so a kill rule's dotted path (`k3.mde_pp`) resolves."""
    cands = tables["candidacies"]
    shares = {
        year: green_shares(cands.filter(pl.col("year") == year), tables[f"segments_{year}"])
        for year in YEARS
    }
    cut = (
        cutoff([s for s, _ in shares[2020].values() if s is not None])
        if any(s is not None for s, _ in shares[2020].values())
        else 0.0
    )
    counts = _year_counts(cands, shares, cut)

    smoke = tables["smoke"].with_columns(pl.col("local_fire").fill_null(False))
    analysis = smoke.filter(~pl.col("local_fire") & pl.col("aod_diff").is_not_null())
    counts |= {
        "cutoff": cut,
        "towns_exploration": smoke.height,
        "towns_local_fire": smoke.filter(pl.col("local_fire")).height,
        "towns_no_aod": smoke.filter(pl.col("aod_diff").is_null()).height,
        "towns_analysis": analysis.height,
    }

    races = _races_2024(cands, set(analysis["cd_ibge"].to_list()))
    by_green = {"0": 0, "1": 0, "2plus": 0}
    one_green_any = 0
    one_green_towns: list[str] = []
    for town, keys in races.items():
        n = sum(is_green_platform(shares[2024][k][0], cut) for k in keys)
        by_green["0" if n == 0 else "1" if n == 1 else "2plus"] += 1
        if n == 1:
            one_green_towns.append(town)
        one_green_any += sum(shares[2024][k][1] for k in keys) == 1
    k1 = {
        "races": len(races),
        "races_one_green": by_green["1"],
        "races_one_green_any": int(one_green_any),
        "races_by_green": by_green,
    }

    main = _gap(analysis, "aod_diff")
    base = _gap(analysis.filter(pl.col("aod_diff_base").is_not_null()), "aod_diff_base")
    k2 = {
        "q1": main["q1"],
        "q2": main["q2"],
        "mean_bottom": main["mean_bottom"],
        "mean_top": main["mean_top"],
        "tercile_gap": main["gap"],
        "towns_by_tercile": {
            "bottom": main.get("n_bottom", 0),
            "middle": main.get("n_middle", 0),
            "top": main.get("n_top", 0),
        },
        "tercile_gap_base": base["gap"],
    }

    aod = dict(analysis.select("cd_ibge", "aod_diff").iter_rows())
    n_top = sum(aod[t] > k2["q2"] for t in one_green_towns)
    n_bottom = sum(aod[t] <= k2["q1"] for t in one_green_towns)
    green_2020 = {k for k, (s, _) in shares[2020].items() if is_green_platform(s, cut)}
    spread = _race_spread(tables["votes_2020"], green_2020)
    sd_d = float(np.std(spread, ddof=1)) if len(spread) >= 2 else 0.0
    if len(spread) < 2 or n_top < 2 or n_bottom < 2:
        mde = MDE_KILLS
    else:
        mde = MDE_FACTOR * sd_d * math.sqrt(1 / n_top + 1 / n_bottom)
    k3 = {
        "races_2020": len(spread),
        "sd_d_2020": sd_d,
        "n_top": int(n_top),
        "n_bottom": int(n_bottom),
        "mde_pp": mde,
    }
    return {"k1": k1, "counts": counts, "k2": k2, "k3": k3}


def _row(values: dict[str, int]) -> str:
    return ", ".join(f"{k}: {n}" for k, n in values.items())


def summarize(results: dict[str, Any]) -> str:
    k1, c, k2, k3 = (results[k] for k in ("k1", "counts", "k2", "k3"))
    return "\n".join(
        [
            "Gate of campaign 0024 (idea 0023) on the exploration half. Counts only: no 2024 vote "
            "is read and no model is fitted. The gate counts registered 2024 candidacies (the "
            "candidate file carries no registration status).",
            "",
            "## Green platforms (k1)",
            "",
            f"- 2024 races (analysis towns with at least 2 candidacies): {k1['races']}.",
            f"- Races with exactly one green candidacy, rule share: {k1['races_one_green']} (the "
            f"number the rule reads); rule any: {k1['races_one_green_any']}.",
            f"- Races by number of green candidacies (rule share): {_row(k1['races_by_green'])}.",
            f"- Cutoff (75th percentile of 2020 shares): {c['cutoff']:.4f}.",
            f"- Green candidacies, rule share: {_row(c['green_share'])}; rule any: "
            f"{_row(c['green_any'])}.",
            *(
                f"- Candidacies {year} by status: {_row(by_status)}."
                for year, by_status in c["candidacies"].items()
            ),
            "",
            "## Smoke spread (k2)",
            "",
            f"- Exploration towns: {c['towns_exploration']}; with local fire: "
            f"{c['towns_local_fire']}; without AOD: {c['towns_no_aod']}; analysis sample: "
            f"{c['towns_analysis']}.",
            f"- Terciles of AOD difference: q1 {k2['q1']:.4f}, q2 {k2['q2']:.4f}; towns "
            f"{_row(k2['towns_by_tercile'])}.",
            f"- Mean AOD difference, bottom {k2['mean_bottom']:.4f}, top {k2['mean_top']:.4f}; "
            f"gap {k2['tercile_gap']:.4f} (AOD, the number the rule reads); gap on the base "
            f"measure {k2['tercile_gap_base']:.4f}.",
            "",
            "## Power (k3)",
            "",
            f"- 2020 races with exactly one green candidacy: {k3['races_2020']}; spread of the "
            f"green candidate's lead: {k3['sd_d_2020']:.3f} percentage points.",
            f"- 2024 one-green races in the top tercile: {k3['n_top']}; bottom: {k3['n_bottom']}.",
            f"- Minimum detectable effect: {k3['mde_pp']:.3f} percentage points (the number the "
            "rule reads; 100.0 if a group has fewer than 2 races).",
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
    with tempfile.TemporaryDirectory() as tmp:
        tables = load(store, Path(tmp))
    results = build_results(tables)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
