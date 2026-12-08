"""The base gate: power of the attention design, deputy link, rain coverage (idea 0035, s3).

Idea 0035 (`research/ideas/0035-disasters-in-the-base.md`, "Design", "Power pre-check"), campaign
`research/campaigns/0036-disasters-in-the-base/campaign.md`, step s3; its run is step s4. Decisions
0001, 0007 (Z = 2.8) and 0011: the national exploration half only, every town-level frame
restricted right after it is read. Data contract: `data/contracts/deputy_base_panel.md`.

It recomputes the idea's power gate g1 on the real deputy x base-town x year rows (k1: the
2011-2014 base rate, spread and intra-town-year correlation, and the shock's spread after
pair and deputy-year effects), checks the deputy link (k2), rain coverage (k3) and finiteness
(k4), and computes, for the report only, the power pre-checks of the money and vote outcomes.
`INPUT_COLUMNS` holds the only columns read. No mention of 2015-2024, no money paid after the
shock year and no vote after the term is read, and no shocked row is compared with an
unshocked one. Nothing here is a finding.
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

# The only columns read: no `mention`/`mentions` of pair_years, `paid_next`, `paid_next_any`,
# `pix_next`, `paid_now`, `votes_t1`, `valid_t1`, `share_t1` or `d_share`.
INPUT_COLUMNS: dict[str, list[str]] = {
    "pair_years": [
        "t0",
        "deputy_id",
        "cd_ibge",
        "year",
        "spoke",
        "shock",
        "drought",
        "author_linked",
        "paid_now_any",
    ],
    "pairs": ["t0", "deputy_id", "cd_ibge", "share_t0", "ran_t1", "shock_term"],
    "link": ["t0", "speech_share", "money_share"],
    "pre_pair_years": ["deputy_id", "cd_ibge", "year", "spoke", "mention"],
}
# Frames with a town column are restricted; `link` holds per-term counts only.
TOWN_FRAMES = ("pair_years", "pairs", "pre_pair_years")

Z = 2.8  # decision 0007
THRESHOLDS = {
    "mde_max": 0.25,
    "link_min": 0.90,
    "shock_known_min": 0.95,
    "money_mde_max": 0.25,
    "vote_mde_max_pp": 1.0,
}
# Idea 0035's 2003-2010 probe numbers, for comparison only; no rule reads them.
IDEA_BASE = 0.0452
IDEA_SD = 0.1646
IDEA_ICC = 0.036
IDEA_MDE_SHARE = 0.167
BIG = 99.0
TOL = 1e-10
MAX_ROUNDS = 10_000
NAN = float("nan")

PAIR = ["t0", "deputy_id", "cd_ibge"]
DYEAR = ["deputy_id", "year"]
DTERM = ["t0", "deputy_id"]
PAIR_PRE = ["deputy_id", "cd_ibge"]
TOWN_YEAR = ["cd_ibge", "year"]


# --- Reading


def load_inputs(
    read: Callable[[str, list[str]], pl.DataFrame], half: frozenset[str]
) -> dict[str, pl.DataFrame]:
    """Read each file with exactly its listed columns; restrict town-level frames at once."""
    frames: dict[str, pl.DataFrame] = {}
    for name, columns in INPUT_COLUMNS.items():
        frame = read(name, list(columns))
        frames[name] = restrict(frame, half) if name in TOWN_FRAMES else frame
    return frames


# --- Fixed effects


def _codes(frame: pl.DataFrame, columns: list[str]) -> np.ndarray:
    """Integer id of each row's group (the combination of `columns`)."""
    if frame.height == 0:
        return np.zeros(0, dtype=np.int64)
    keys = frame.select(
        pl.concat_str([pl.col(c).cast(pl.Utf8) for c in columns], separator="|")
    ).to_series()
    return np.unique(keys.to_numpy(), return_inverse=True)[1].astype(np.int64)


def demean(x: np.ndarray, codes: list[np.ndarray]) -> np.ndarray:
    """Remove the means of each grouping by alternating projections; no row is dropped."""
    out = np.asarray(x, dtype=float).copy()
    if out.size == 0:
        return out
    counts = [np.bincount(c) for c in codes]
    for _ in range(MAX_ROUNDS):
        moved = 0.0
        for c, n in zip(codes, counts, strict=True):
            means = np.bincount(c, weights=out) / n
            out -= means[c]
            moved = max(moved, float(np.abs(means).max()))
        if moved <= TOL:
            break
    return out


def r2_fe(x: np.ndarray, codes: list[np.ndarray]) -> float:
    """1 - var(x after the group means) / var(x); NaN with no rows or no variance in x."""
    x = np.asarray(x, dtype=float)
    if x.size == 0 or float(np.var(x)) == 0.0:
        return NAN
    return 1.0 - float(np.var(demean(x, codes))) / float(np.var(x))


def resid_sd(x: np.ndarray, codes: list[np.ndarray]) -> float:
    """Standard deviation (ddof 0) of x after the group means; NaN with no rows."""
    x = np.asarray(x, dtype=float)
    if x.size == 0:
        return NAN
    return float(np.std(demean(x, codes)))


def anova_icc(resid: np.ndarray, groups: np.ndarray) -> float:
    """One-way ANOVA intra-cluster correlation, floored at 0; 0 if k < 2 or N = k."""
    n = resid.size
    k = int(groups.max()) + 1 if n else 0
    if k < 2 or n == k:
        return 0.0
    sizes = np.bincount(groups).astype(float)
    means = np.bincount(groups, weights=resid) / sizes
    grand = float(resid.mean())
    msb = float((sizes * (means - grand) ** 2).sum()) / (k - 1)
    msw = float(((resid - means[groups]) ** 2).sum()) / (n - k)
    m0 = (n - float((sizes**2).sum()) / n) / (k - 1)
    denom = msb + (m0 - 1) * msw
    if denom == 0.0:
        return 0.0
    return max(0.0, (msb - msw) / denom)


# --- Blocks


def _flo(frame: pl.DataFrame, column: str) -> np.ndarray:
    return frame[column].cast(pl.Float64).to_numpy()


def _r2_is_one(r2: float) -> bool:
    return r2 >= 1.0 - 1e-12  # a shock fixed by the effects leaves a residual of rounding size


def pre_block(pre_rows: pl.DataFrame) -> dict[str, Any]:
    """Pre-period spread (inputs of k1): rows of `pre_pair_years` with `spoke` true."""
    rows = pre_rows.filter(pl.col("spoke"))
    block: dict[str, Any] = {"n": rows.height, "base": NAN, "sd": NAN, "icc": NAN}
    if rows.height:
        mention = _flo(rows, "mention")
        codes = [_codes(rows, PAIR_PRE), _codes(rows, DYEAR)]
        resid = demean(mention, codes)
        block["base"] = float(mention.mean())
        block["sd"] = float(np.std(resid))
        block["icc"] = anova_icc(resid, _codes(rows, TOWN_YEAR))
    block |= {"idea_base": IDEA_BASE, "idea_sd": IDEA_SD, "idea_icc": IDEA_ICC}
    return block


def _shock_design(rows: pl.DataFrame, column: str, groups: list[list[str]]) -> dict[str, float]:
    """N, share s, R² of the shock on the effects, and F = 1 / sqrt(1 - R²)."""
    n = rows.height
    out = {"n": n, "shock_share": NAN, "r2": NAN, "f": NAN}
    if n == 0:
        return out
    shock = _flo(rows, column)
    s = float(shock.mean())
    out["shock_share"] = s
    if 0.0 < s < 1.0:
        r2 = r2_fe(shock, [_codes(rows, g) for g in groups])
        out["r2"] = r2
        out["f"] = math.inf if _r2_is_one(r2) else 1.0 / math.sqrt(1.0 - r2)
    return out


def _clustering(rows: pl.DataFrame, icc: float) -> tuple[float, float]:
    """m = mean rows per town-year, deff = 1 + (m - 1) x icc."""
    if rows.height == 0:
        return NAN, NAN
    m = rows.height / (int(_codes(rows, TOWN_YEAR).max()) + 1)
    return m, 1.0 + (m - 1.0) * icc


def _mde(design: dict[str, float], sd: float, deff: float) -> float:
    n, s, f = design["n"], design["shock_share"], design["f"]
    if n == 0 or not (0.0 < s < 1.0):
        return NAN
    return Z * sd * f * math.sqrt(deff) / math.sqrt(n * s * (1.0 - s))


def power_block(rows: pl.DataFrame, pre: dict[str, Any]) -> dict[str, Any]:
    """Power of the attention design on `rows` (pair-years with `shock` not null)."""
    design = _shock_design(rows, "shock", [PAIR, DYEAR])
    m, deff = _clustering(rows, pre["icc"])
    mde = _mde(design, pre["sd"], deff)
    base = pre["base"]
    s = design["shock_share"]
    degenerate = (
        design["n"] == 0
        or not (0.0 < s < 1.0)
        or _r2_is_one(design["r2"])
        or math.isnan(base)
        or base == 0.0
    )
    share = BIG if degenerate else mde / base
    return {
        "n": design["n"],
        "shock_share": s,
        "r2": design["r2"],
        "f": design["f"],
        "m": m,
        "deff": deff,
        "mde": mde,
        "mde_share": share,
    }


def link_block(link: pl.DataFrame) -> dict[str, Any]:
    """The smallest speech share of the terms; NaN if a term is missing or null."""
    by_term = link.sort("t0")
    speech = {str(t): v for t, v in zip(by_term["t0"], by_term["speech_share"], strict=True)}
    money = {str(t): v for t, v in zip(by_term["t0"], by_term["money_share"], strict=True)}
    values = list(speech.values())
    low = NAN if not values or any(v is None for v in values) else float(min(values))
    return {"speech_share_min": low, "speech_share": speech, "money_share": money}


def coverage_block(pair_years: pl.DataFrame, pairs: pl.DataFrame) -> dict[str, Any]:
    """Rain coverage (k3) and treatment-side shares only."""
    spoke = pair_years.filter(pl.col("spoke"))
    known = spoke.filter(pl.col("shock").is_not_null())
    n_deputy_terms = pairs.select(DTERM).unique().height
    by_term = pairs.group_by("t0").len().sort("t0")
    by_year = known.group_by("year").agg(pl.col("shock").cast(pl.Float64).mean().alias("s"))
    return {
        "shock_known_share": known.height / spoke.height if spoke.height else 0.0,
        "pairs": {str(t): int(n) for t, n in by_term.iter_rows()},
        "pair_years": pair_years.height,
        "pair_years_spoke": spoke.height,
        "base_towns_per_deputy": pairs.height / n_deputy_terms if n_deputy_terms else NAN,
        "shock_share_by_year": {str(y): s for y, s in by_year.sort("year").iter_rows()},
        "drought_share": float(_flo(known, "drought").mean()) if known.height else NAN,
    }


def money_block(pair_years: pl.DataFrame, pre: dict[str, Any]) -> dict[str, Any]:
    """Money pre-check: the spread of the shock year's own payments, never split by shock."""
    rows = pair_years.filter(pl.col("author_linked") & pl.col("shock").is_not_null())
    design = _shock_design(rows, "shock", [PAIR, DYEAR])
    m, deff = _clustering(rows, pre["icc"])
    base, sd = NAN, NAN
    if rows.height:
        paid = _flo(rows, "paid_now_any")
        base = float(paid.mean())
        sd = resid_sd(paid, [_codes(rows, PAIR), _codes(rows, DYEAR)])
    s = design["shock_share"]
    degenerate = (
        design["n"] == 0 or not (0.0 < s < 1.0) or _r2_is_one(design["r2"]) or not base > 0.0
    )
    share = BIG if degenerate else _mde(design, sd, deff) / base
    return {
        "n": design["n"],
        "base": base,
        "sd": sd,
        "shock_share": s,
        "r2": design["r2"],
        "f": design["f"],
        "m": m,
        "deff": deff,
        "mde_share": share,
        "powered": 1 if share <= THRESHOLDS["money_mde_max"] else 0,
    }


def votes_block(pairs: pl.DataFrame) -> dict[str, Any]:
    """Vote pre-check: the election before the term only (`share_t0`), design effect 1."""
    rows = pairs.filter(pl.col("ran_t1") & pl.col("shock_term").is_not_null())
    design = _shock_design(rows, "shock_term", [DTERM])
    sd = NAN
    if rows.height:
        sd = math.sqrt(2.0) * resid_sd(_flo(rows, "share_t0"), [_codes(rows, DTERM)])
    s = design["shock_share"]
    if design["n"] == 0 or not (0.0 < s < 1.0) or _r2_is_one(design["r2"]):
        mde_pp = BIG
    else:
        mde_pp = 100.0 * Z * sd * design["f"] / math.sqrt(design["n"] * s * (1.0 - s))
    return {
        "n": design["n"],
        "sd": sd,
        "shock_share": s,
        "r2": design["r2"],
        "f": design["f"],
        "mde_pp": mde_pp,
        "powered": 1 if mde_pp <= THRESHOLDS["vote_mde_max_pp"] else 0,
    }


# --- Results


def _all_finite(value: Any) -> bool:
    if isinstance(value, dict):
        return all(_all_finite(v) for v in value.values())
    if value is None:
        return False
    if isinstance(value, (float, np.floating)):
        return bool(np.isfinite(value))
    return True


def _clean(value: Any) -> Any:
    """JSON-safe: string keys, NaN and infinity become null."""
    if isinstance(value, dict):
        return {str(k): _clean(v) for k, v in value.items()}
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (float, np.floating)):
        return float(value) if np.isfinite(value) else None
    if isinstance(value, np.integer):
        return int(value)
    return value


def build_results(frames: dict[str, pl.DataFrame]) -> dict[str, Any]:
    """Everything the gate reports. Selects `INPUT_COLUMNS` first, so no other column is read."""
    f = {name: frames[name].select(columns) for name, columns in INPUT_COLUMNS.items()}
    pair_years, pairs = f["pair_years"], f["pairs"]
    pre = pre_block(f["pre_pair_years"])
    known = pair_years.filter(pl.col("shock").is_not_null())
    power = power_block(known.filter(pl.col("spoke")), pre) | {"idea_mde_share": IDEA_MDE_SHARE}
    link = link_block(f["link"])
    coverage = coverage_block(pair_years, pairs)
    finite = all(
        _all_finite(node)
        for node in (pre, power, link["speech_share_min"], coverage["shock_known_share"])
    )
    return _clean(
        {
            "thresholds": THRESHOLDS,
            "pre": pre,
            "power": power,
            "power_all": power_block(known, pre),
            "link": link,
            "coverage": coverage,
            "money": money_block(pair_years, pre),
            "votes": votes_block(pairs),
            "estimates": {"finite": finite},
        }
    )


# --- Summary


def _fmt(value: float | None, digits: int = 4) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def summarize(results: dict[str, Any]) -> str:
    pre, pw, pa = results["pre"], results["power"], results["power_all"]
    link, cov, money, votes = (results[k] for k in ("link", "coverage", "money", "votes"))
    th = results["thresholds"]
    speech = ", ".join(f"{t}: {_fmt(v)}" for t, v in link["speech_share"].items())
    lines = [
        "Gate of idea 0035 (campaign 0036, s3): national exploration half, deputies and their "
        "base towns.",
        "",
        "## Power of the attention design (k1)",
        "",
        "k1 uses the 2011-2014 base rate, spread and intra-town-year correlation (legislature "
        "54 deputies with their 2014 bases; no 2015-2024 mention is read), with the idea's "
        f"2003-2010 numbers beside them (base {pre['idea_base']}, residual SD {pre['idea_sd']}, "
        f"ICC {pre['idea_icc']}).",
        "",
        f"- Pre-period rows with a speech year: {pre['n']}; base rate (pre.base) "
        f"{_fmt(pre['base'])}; residual SD (pre.sd) {_fmt(pre['sd'])}; ICC (pre.icc) "
        f"{_fmt(pre['icc'])}.",
        f"- Pair-years with speech and a known shock: {pw['n']}; shock share "
        f"{_fmt(pw['shock_share'])}; R² of the shock on pair and deputy-year effects "
        f"{_fmt(pw['r2'])}; F {_fmt(pw['f'])}; rows per town-year {_fmt(pw['m'])}; design "
        f"effect {_fmt(pw['deff'])}.",
        f"- MDE {_fmt(pw['mde'])} mentions; as a share of the base rate (power.mde_share) "
        f"{_fmt(pw['mde_share'])} against {th['mde_max']} (the idea's projection "
        f"{pw['idea_mde_share']}).",
        f"- Reported only, speech ignored (power_all): N {pa['n']}, MDE share "
        f"{_fmt(pa['mde_share'])}.",
        "",
        "## Deputy link (k2)",
        "",
        f"Smallest speech share of the three terms (link.speech_share_min) "
        f"{_fmt(link['speech_share_min'])} against {th['link_min']}. By term: {speech}.",
        "",
        "## Rain coverage (k3)",
        "",
        f"Share of pair-years with speech and a known shock (coverage.shock_known_share) "
        f"{_fmt(cov['shock_known_share'])} against {th['shock_known_min']}. Pair-years "
        f"{cov['pair_years']}, with speech {cov['pair_years_spoke']}; base towns per deputy "
        f"{_fmt(cov['base_towns_per_deputy'])}; drought share {_fmt(cov['drought_share'])}.",
        "",
        "## Money pre-check (reported only)",
        "",
        "Reads the spread of the shock year's own payments, with no shock attached. "
        f"N {money['n']}, base {_fmt(money['base'])}, MDE share {_fmt(money['mde_share'])} "
        f"against {th['money_mde_max']}; powered: {money['powered']}.",
        "",
        "## Vote pre-check (reported only)",
        "",
        "Reads only the election before the term (`share_t0`), design effect 1. "
        f"N {votes['n']}, MDE {_fmt(votes['mde_pp'])} pp against {th['vote_mde_max_pp']} pp; "
        f"powered: {votes['powered']}.",
        "",
        f"All numbers the rules read are finite (estimates.finite): "
        f"{results['estimates']['finite']}.",
        "",
        "## Caveats",
        "",
        "- No outcome after the shock year is read, and no shocked row is compared with an "
        "unshocked one.",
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
            # `(^|/)` keeps `pair_years` from matching `pre_pair_years.parquet`
            remote = _paths("deputy_base_panel", rf"(^|/){name}\.parquet$")[0]
            local = Path(tmp) / Path(remote).name
            store.download(remote, local)
            frame = pl.read_parquet(local, columns=columns)
            local.unlink()
            return frame

        frames = load_inputs(read, half)
    results = build_results(frames)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
