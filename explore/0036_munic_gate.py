"""The MUNIC adaptation gate: known and exposed towns, persistence, power (idea 0036, s1).

Idea 0036 (`research/ideas/0036-munic-adaptation-after-rain.md`, "Design", "Power", kill criteria
k1 and k2), campaign `research/campaigns/0035-munic-adaptation/campaign.md`, step s1; its run is
step s2. Decisions 0001, 0007 and 0011: the national exploration half only, every frame restricted
right after it is read. Data contract: `data/contracts/munic_risk_panel.md`.

Per pair of MUNIC editions the script counts the towns whose outcome and shock are both known and
the towns exposed to extreme rain, computes how persistent exposure is across the pairs (r), and
the minimum detectable effect (MDE) of the idea's power rule. It reads no outcome value:
`GATE_COLUMNS` holds the only columns taken from `munic_risk_changes.parquet`, and "outcome known"
is read from `items_valid`, never from `any_new`. Step s3 loads this script and reuses
`known_rows`. Every rule of idea 0036 is "set after seeing" (R-POSTHOC, R-RULES), so this gate
cannot count as passing a test. Nothing here is a finding.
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

import numpy as np
import polars as pl

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.storage import GCSStore

REPO = Path(__file__).resolve().parents[1]
MANIFESTS = REPO / "data" / "manifests" / "build"

# The only columns read: no `any_new`, `n_new`, `n_lost`, `held_prev` or `held_now`.
GATE_COLUMNS = [
    "cd_ibge",
    "edition",
    "prev_edition",
    "items_valid",
    "window_start",
    "window_end",
    "window_months",
    "months_above_p99",
    "max_ratio",
    "exposed",
]
# pair key -> edition, prev_edition, window_start, window_end, window_months (fixed)
PAIRS: dict[str, dict[str, Any]] = {
    "2013_2017": {
        "edition": 2017,
        "prev_edition": 2013,
        "window_start": "2014-01",
        "window_end": "2016-12",
        "window_months": 36,
    },
    "2017_2020": {
        "edition": 2020,
        "prev_edition": 2017,
        "window_start": "2018-01",
        "window_end": "2019-12",
        "window_months": 24,
    },
    "2020_2025": {
        "edition": 2025,
        "prev_edition": 2020,
        "window_start": "2021-01",
        "window_end": "2024-12",
        "window_months": 48,
    },
}
PAIR_OF_PAIRS = (
    ("2013_2017", "2017_2020"),
    ("2013_2017", "2020_2025"),
    ("2017_2020", "2020_2025"),
)
BAR_PP = 5  # the smallest effect worth knowing (idea 0036)
COVERAGE_MIN = 0.90
MDE_K = 2.8  # as k1 writes it
SD_MAX = 0.5  # the largest standard deviation of a binary outcome
RULE = "2.8 x 0.5 x sqrt(1 + 2 r) / sqrt(sum n p (1 - p))"
NAN = float("nan")


# --- Reading


def check_pairs(frame: pl.DataFrame) -> None:
    """Stop if a pair is missing, or its prev_edition, window or window_months differ."""
    for key, spec in PAIRS.items():
        rows = frame.filter(pl.col("edition") == spec["edition"])
        if rows.height == 0:
            raise ValueError(f"pair {key}: edition {spec['edition']} is not in the file")
        for column in ("prev_edition", "window_start", "window_end", "window_months"):
            bad = rows.filter(~pl.col(column).eq_missing(pl.lit(spec[column])))
            if bad.height:
                raise ValueError(
                    f"pair {key}: {bad.height} rows have a {column} other than {spec[column]!r}"
                )
        if rows["cd_ibge"].n_unique() != rows.height:
            raise ValueError(f"pair {key}: a town appears more than once")


def known_rows(frame: pl.DataFrame) -> pl.DataFrame:
    """Rows with `items_valid` > 0 (null counts as 0) and a non-null `exposed`."""
    return frame.filter((pl.col("items_valid").fill_null(0) > 0) & pl.col("exposed").is_not_null())


def load_changes(
    read: Callable[[str, list[str]], pl.DataFrame], half: frozenset[str]
) -> pl.DataFrame:
    """The changes file, restricted to the exploration half right after it is read."""
    return restrict(read("munic_risk_changes", list(GATE_COLUMNS)), half)


# --- Numbers


def _num(value: Any) -> float:
    return NAN if value is None else float(value)


def _opt(value: Any) -> float | None:
    return None if value is None else float(value)


def _share(num: int, den: int) -> float:
    return num / den if den else NAN


def _pearson(x: np.ndarray, y: np.ndarray) -> float:
    """Pearson correlation; NaN with fewer than 2 points or no variation on either side."""
    if x.size < 2 or float(np.std(x)) == 0.0 or float(np.std(y)) == 0.0:
        return NAN
    return float(np.corrcoef(x, y)[0, 1])


def _npq(n: int, share: float) -> float:
    return n * share * (1 - share) if n else 0.0


def _mde_pp(s: float, r_used: float) -> float:
    if not (math.isfinite(r_used) and s > 0):
        return NAN
    return 100 * MDE_K * SD_MAX * math.sqrt(1 + 2 * r_used) / math.sqrt(s)


def _exposure(rows: pl.DataFrame, known: pl.DataFrame, spec: dict[str, Any]) -> dict[str, Any]:
    n_known = known.height
    n_exposed = int(known["exposed"].sum()) if n_known else 0
    exposed = known.filter(pl.col("exposed"))
    mean_months = exposed["months_above_p99"].drop_nulls().mean() if exposed.height else None
    median_ratio = known["max_ratio"].drop_nulls().median() if n_known else None
    return {
        "n_towns": rows.height,
        "n_known": n_known,
        "n_exposed": n_exposed,
        "share_exposed": _share(n_exposed, n_known),
        "n_no_items": int((rows["items_valid"].fill_null(0) == 0).sum()),
        "n_no_rain": int(rows["exposed"].is_null().sum()),
        "mean_months_above_p99_exposed": _opt(mean_months),
        "median_max_ratio": _opt(median_ratio),
        "window_start": spec["window_start"],
        "window_end": spec["window_end"],
        "window_months": spec["window_months"],
    }


def _within(knowns: dict[str, pl.DataFrame]) -> tuple[float, int, int]:
    """S_within, cells with no variation, and the rows in them (state x pair cells)."""
    s_within, cells, rows_in = 0.0, 0, 0
    for known in knowns.values():
        if known.height == 0:
            continue
        by_state = (
            known.with_columns(pl.col("cd_ibge").str.slice(0, 2).alias("state"))
            .group_by("state")
            .agg(pl.len().alias("n"), pl.col("exposed").cast(pl.Int64).sum().alias("k"))
        )
        for n, k in by_state.select("n", "k").iter_rows():
            s_within += _npq(n, k / n)
            if k in (0, n):
                cells += 1
                rows_in += n
    return s_within, cells, rows_in


def _all_finite(value: Any) -> bool:
    if isinstance(value, dict):
        return all(_all_finite(v) for v in value.values())
    if value is None:
        return False
    if isinstance(value, (float, np.floating)):
        return bool(np.isfinite(value))
    return True


def _clean(value: Any) -> Any:
    """JSON-safe: NaN and infinity become null."""
    if isinstance(value, dict):
        return {str(k): _clean(v) for k, v in value.items()}
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (float, np.floating)):
        return float(value) if np.isfinite(value) else None
    if isinstance(value, np.integer):
        return int(value)
    return value


def build_results(frame: pl.DataFrame, half: frozenset[str]) -> dict[str, Any]:
    """Everything the gate reports. Selects `GATE_COLUMNS` first; stops on a wrong pair."""
    frame = restrict(frame.select(GATE_COLUMNS), half)
    check_pairs(frame)
    n_half = len(half)

    rows, knowns, exposure = {}, {}, {}
    for key, spec in PAIRS.items():
        rows[key] = frame.filter(pl.col("edition") == spec["edition"])
        knowns[key] = known_rows(rows[key])
        exposure[key] = _exposure(rows[key], knowns[key], spec)

    share_known = {key: _share(exposure[key]["n_known"], n_half) for key in PAIRS}
    coverage = {
        "min_share": min(share_known.values())
        if all(map(math.isfinite, share_known.values()))
        else NAN,
        "n_half": n_half,
        "share_known": share_known,
    }

    r_pairs, n_both = {}, {}
    for a, b in PAIR_OF_PAIRS:
        both = (
            knowns[a]
            .select("cd_ibge", pl.col("exposed").alias("a"))
            .join(
                knowns[b].select("cd_ibge", pl.col("exposed").alias("b")), on="cd_ibge", how="inner"
            )
        )
        label = f"{a}_vs_{b}"
        n_both[label] = both.height
        r_pairs[label] = _pearson(
            both["a"].cast(pl.Float64).to_numpy(), both["b"].cast(pl.Float64).to_numpy()
        )
    values = list(r_pairs.values())
    r = float(np.mean(values)) if all(math.isfinite(v) for v in values) else NAN
    r_used = max(r, 0.0) if math.isfinite(r) else NAN
    persistence = {"r_pairs": r_pairs, "r": r, "r_used": r_used, "n_towns_pairs": n_both}

    s_sum = sum(_npq(e["n_known"], _num(e["share_exposed"])) for e in exposure.values())
    se_pair = {}
    for key, e in exposure.items():
        v = _npq(e["n_known"], _num(e["share_exposed"]))
        se_pair[key] = SD_MAX / math.sqrt(v) if v > 0 else float("inf")
    s_within, cells_nv, rows_nv = _within(knowns)
    power = {
        "bar_pp": BAR_PP,
        "mde_pp": _mde_pp(s_sum, r_used),
        "mde_pp_within": _mde_pp(s_within, r_used),
        "se_pair": se_pair,
        "s_sum": s_sum,
        "s_within": s_within,
        "cells_no_variation": cells_nv,
        "rows_in_cells_no_variation": rows_nv,
        "rule": RULE,
    }
    power_numbers = {k: v for k, v in power.items() if k != "rule"}
    finite = all(_all_finite(node) for node in (coverage, persistence, power_numbers))
    return _clean(
        {
            "coverage": coverage,
            "exposure": exposure,
            "persistence": persistence,
            "power": power,
            "estimates": {"finite": finite},
        }
    )


# --- Summary


def _fmt(value: float | None, digits: int = 4) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def summarize(results: dict[str, Any]) -> str:
    cov, per, pers, pw = (
        results["coverage"],
        results["exposure"],
        results["persistence"],
        results["power"],
    )
    lines = [
        "Gate of idea 0036 (campaign 0035, s1): national exploration half, three MUNIC edition "
        "pairs.",
        "",
        "## Towns per pair",
        "",
        "| Pair | towns | known | exposed | share exposed | no items | no rain | share known |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for key, e in per.items():
        lines.append(
            f"| {key} | {e['n_towns']} | {e['n_known']} | {e['n_exposed']} "
            f"| {_fmt(e['share_exposed'])} | {e['n_no_items']} | {e['n_no_rain']} "
            f"| {_fmt(cov['share_known'][key])} |"
        )
    lines += [
        "",
        f"Towns in the exploration half: {cov['n_half']}. Smallest share known "
        f"(coverage.min_share): {_fmt(cov['min_share'])} (bar {COVERAGE_MIN}).",
        "",
        "## Persistence of exposure",
        "",
    ]
    for label, value in pers["r_pairs"].items():
        lines.append(
            f"- {label}: r = {_fmt(value)} over {pers['n_towns_pairs'][label]} towns known in both"
        )
    lines += [
        "",
        f"r (mean of the three) = {_fmt(pers['r'])}; r_used = max(r, 0) = {_fmt(pers['r_used'])}.",
        "",
        "## Power",
        "",
        f"Rule: {pw['rule']}. MDE (power.mde_pp) = {_fmt(pw['mde_pp'])} pp against the bar of "
        f"{pw['bar_pp']} pp. Reported only: the MDE within state-by-pair cells "
        f"(power.mde_pp_within) = {_fmt(pw['mde_pp_within'])} pp; "
        f"{pw['cells_no_variation']} cells with no variation hold "
        f"{pw['rows_in_cells_no_variation']} rows. No kill rule reads the within-cell figures.",
        "",
        f"All numbers finite (estimates.finite): {results['estimates']['finite']}.",
        "",
        "## Caveats",
        "",
        "- The script reads no outcome column: `any_new` known is read from `items_valid`.",
        '- Every rule of idea 0036 is "set after seeing", so this gate cannot count as passing '
        "a test.",
        "- Nothing here is a finding.",
    ]
    return "\n".join(lines)


# --- Entry point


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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:

        def read(name: str, columns: list[str]) -> pl.DataFrame:
            remote = _paths("munic_risk_panel", rf"{name}\.parquet$")[0]
            local = Path(tmp) / Path(remote).name
            store.download(remote, local)
            frame = pl.read_parquet(local, columns=columns)
            local.unlink()
            return frame

        changes = load_changes(read, half)
    results = build_results(changes, half)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
