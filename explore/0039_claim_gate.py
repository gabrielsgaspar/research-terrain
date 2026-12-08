"""The credit-claiming gate: power on the real rows and the author link (idea 0039, s1).

Idea 0039 (`research/ideas/0039-credit-claiming-floor.md`, "Design", "Power pre-check" and its
kill criteria), campaign `research/campaigns/0038-credit-claiming/campaign.md`, step s1; its run
is step s2. Decisions 0001, 0007 and 0011: the national exploration half only, every frame
restricted right after it is read. Data contract: `data/contracts/deputy_base_panel.md`.

On the deputy x base-town x year rows of `deputy_base_panel` the script recomputes the idea's
power gate g1 (k1) and reads the author-link shares g2 (k2, k3) and finiteness (k4). It reads only
the payment columns, `spoke`, `shock` and the link counts: `COLUMNS` holds every column taken
from each file, and no mention, mention count or vote is read. k1 uses the idea's fallback
pre-period inputs (2003-2010), because the 2010 bases are not built. Nothing here is a finding.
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
from terrain.power import z_multiplier
from terrain.storage import GCSStore, Store

REPO = Path(__file__).resolve().parents[1]
MANIFESTS = REPO / "data" / "manifests" / "build"

# The only columns read from each file: no `mention`, `mentions`, `speeches_deputy`, `pix_next`,
# `paid_next` or vote column.
COLUMNS = {
    "pair_years": [
        "t0",
        "deputy_id",
        "cd_ibge",
        "year",
        "spoke",
        "shock",
        "author_linked",
        "paid_now",
        "paid_now_any",
        "paid_next_any",
    ],
    "pairs": ["t0", "deputy_id", "cd_ibge", "author_linked"],
    "link": ["t0", "money_share", "authors", "authors_linked"],
}
Z = z_multiplier()  # 2.8016 (decision 0007)
# The idea's fallback pre-period inputs (idea 0035's 2003-2010 values).
BASE_RATE = 0.0452
SD = 0.1646
DEFF = 1.067
IDEA_MDE_SHARE = 0.170
THRESHOLDS = {"mde_max": 0.25, "deputy_link_min": 0.80, "money_link_min": 0.85}
TERMS = (2014, 2018, 2022)
YEARS = tuple(range(2016, 2025))
SENTINEL = 99.0  # mde_share (and F) when the design cannot be powered
TOL = 1e-10
MAX_ROUNDS = 10_000
PAIR = ["t0", "deputy_id", "cd_ibge"]
DYEAR = ["deputy_id", "year"]


# --- Fixed effects


def group_codes(df: pl.DataFrame, columns: list[str]) -> np.ndarray:
    """Integer id of each row's group on `columns`."""
    key = pl.concat_str([pl.col(c).cast(pl.Utf8) for c in columns], separator="|")
    return df.select(key.rank("dense").alias("g"))["g"].to_numpy().astype(np.int64) - 1


def demean(cols: np.ndarray, groups: list[np.ndarray]) -> np.ndarray:
    """Remove the means of each grouping in turn (alternating projections); no row is dropped.

    `cols` is n x k. Stops when no value moves by more than TOL, or after MAX_ROUNDS.
    """
    out = np.array(cols, dtype=np.float64, copy=True)
    if out.shape[0] == 0:
        return out
    sizes = [np.bincount(g) for g in groups]
    for _ in range(MAX_ROUNDS):
        moved = 0.0
        for g, size in zip(groups, sizes, strict=True):
            for j in range(out.shape[1]):
                means = np.bincount(g, weights=out[:, j]) / size
                out[:, j] -= means[g]
                moved = max(moved, float(np.max(np.abs(means))))
        if moved <= TOL:
            break
    return out


def r2_fe(x: np.ndarray, groups: list[np.ndarray]) -> float:
    """1 - var(x after removing the group means) / var(x); 1 when x does not vary."""
    x = np.asarray(x, dtype=np.float64)
    total = float(np.var(x)) if x.size else 0.0
    if total == 0.0:
        return 1.0
    rest = demean(x.reshape(-1, 1), groups)[:, 0]
    return 1.0 - float(np.var(rest)) / total


# --- Rows


def add_lag(df: pl.DataFrame) -> pl.DataFrame:
    """`paid_prev_any`: `paid_now_any` of the same pair the year before; null if no such row."""
    prev = df.select(
        *PAIR, (pl.col("year") + 1).alias("year"), pl.col("paid_now_any").alias("paid_prev_any")
    )
    return df.join(prev, on=[*PAIR, "year"], how="left")


def _true(name: str) -> pl.Expr:
    return pl.col(name).fill_null(False)


def base_rows(df: pl.DataFrame) -> pl.DataFrame:
    """Year 2016-2024, author_linked, spoke, shock known (the lag not required)."""
    return df.filter(
        pl.col("year").is_between(YEARS[0], YEARS[-1])
        & _true("author_linked")
        & _true("spoke")
        & pl.col("shock").is_not_null()
    )


def primary_rows(df: pl.DataFrame) -> pl.DataFrame:
    """The main run's rows P: base rows with a lag."""
    return base_rows(df).filter(pl.col("paid_prev_any").is_not_null())


# --- Power


def _f(r2: float) -> float:
    return SENTINEL if r2 >= 1.0 else 1.0 / math.sqrt(1.0 - r2)


def power_block(rows: pl.DataFrame, strict: bool = False) -> dict[str, Any]:
    """N, s, R2, F and the MDE of the idea's rule on `rows`; `mde_share` is 99 if not powered.

    With `strict`, R2 comes from the payment on the two fixed effects plus `paid_next_any`,
    `paid_prev_any` and `shock` (rows with a null `paid_next_any` are left out).
    """
    if strict:
        rows = rows.filter(pl.col("paid_next_any").is_not_null())
    n = rows.height
    if n == 0:
        return {
            "n": 0,
            "pay_share": 0.0,
            "r2": 0.0,
            "f": SENTINEL,
            "mde": SENTINEL * BASE_RATE,
            "mde_share": SENTINEL,
        }
    x = rows["paid_now_any"].cast(pl.Float64).to_numpy()
    s = float(np.mean(x))
    groups = [group_codes(rows, PAIR), group_codes(rows, DYEAR)]
    if not strict:
        r2 = r2_fe(x, groups)
    else:
        others = np.column_stack(
            [
                rows[c].cast(pl.Float64).to_numpy()
                for c in ("paid_next_any", "paid_prev_any", "shock")
            ]
        )
        both = demean(np.column_stack([x, others]), groups)
        beta, *_ = np.linalg.lstsq(both[:, 1:], both[:, 0], rcond=None)
        resid = both[:, 0] - both[:, 1:] @ beta
        total = float(np.var(x))
        r2 = 1.0 if total == 0.0 else 1.0 - float(np.var(resid)) / total
    f = _f(r2)
    if s <= 0.0 or s >= 1.0 or r2 >= 1.0:
        mde_share = SENTINEL
        mde = SENTINEL * BASE_RATE
    else:
        mde = Z * SD * f * math.sqrt(DEFF) / math.sqrt(n * s * (1.0 - s))
        mde_share = mde / BASE_RATE
    return {"n": n, "pay_share": s, "r2": r2, "f": f, "mde": mde, "mde_share": mde_share}


# --- Link


def _min_or_none(values: list[float | None]) -> float | None:
    return None if any(v is None for v in values) else min(v for v in values if v is not None)


def link_block(pairs: pl.DataFrame, link: pl.DataFrame) -> dict[str, Any]:
    """Deputy share per term (restricted pairs) and money share per term (link.parquet)."""
    per_deputy = pairs.group_by("t0", "deputy_id").agg(_true("author_linked").any().alias("lk"))
    deputy_share: dict[str, float | None] = {}
    for t0 in TERMS:
        sub = per_deputy.filter(pl.col("t0") == t0)
        deputy_share[str(t0)] = float(sub["lk"].sum()) / sub.height if sub.height else None
    money_share: dict[str, float | None] = {}
    authors: dict[str, int | None] = {}
    authors_linked: dict[str, int | None] = {}
    for t0 in TERMS:
        sub = link.filter(pl.col("t0") == t0)
        if sub.height > 1:
            raise ValueError(f"link.parquet has {sub.height} rows for term {t0}")
        key = str(t0)
        if sub.height == 0:
            money_share[key] = authors[key] = authors_linked[key] = None
            continue
        value = sub["money_share"][0]
        money_share[key] = None if value is None else float(value)
        authors[key] = sub["authors"][0]
        authors_linked[key] = sub["authors_linked"][0]
    return {
        "deputy_share": deputy_share,
        "deputy_share_min": _min_or_none(list(deputy_share.values())),
        "money_share": money_share,
        "money_share_min": _min_or_none(list(money_share.values())),
        "authors": authors,
        "authors_linked": authors_linked,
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


def _by_year(rows: pl.DataFrame, expr: pl.Expr) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for year in YEARS:
        sub = rows.filter(pl.col("year") == year)
        out[str(year)] = sub.select(expr).item() if sub.height else None
    return out


def build_results(
    pair_years: pl.DataFrame, pairs: pl.DataFrame, link: pl.DataFrame
) -> dict[str, Any]:
    """Everything the gate reports, from frames already restricted to the exploration half."""
    pair_years = add_lag(pair_years)
    base = base_rows(pair_years)
    primary = primary_rows(pair_years)
    power = {**power_block(primary), "idea_mde_share": IDEA_MDE_SHARE}
    link_res = link_block(pairs, link)
    coverage = {
        "pair_years": pair_years.height,
        "linked_pair_years": pair_years.filter(_true("author_linked")).height,
        "primary_rows": {str(y): primary.filter(pl.col("year") == y).height for y in YEARS},
        "shock_known_share": _linked_spoke_known(pair_years),
        "pay_share_by_year": _by_year(primary, pl.col("paid_now_any").cast(pl.Float64).mean()),
        "paid_reais_by_year": _by_year(primary, pl.col("paid_now").sum().cast(pl.Float64)),
    }
    finite = all(
        _all_finite(node)
        for node in (power, link_res["deputy_share_min"], link_res["money_share_min"])
    )
    return _clean(
        {
            "thresholds": THRESHOLDS,
            "power": power,
            "power_strict": power_block(primary, strict=True),
            "power_all": power_block(base),
            "link": link_res,
            "coverage": coverage,
            "estimates": {"finite": finite},
        }
    )


def _linked_spoke_known(pair_years: pl.DataFrame) -> float:
    rows = pair_years.filter(
        pl.col("year").is_between(YEARS[0], YEARS[-1]) & _true("author_linked") & _true("spoke")
    )
    return float(rows["shock"].is_not_null().sum()) / rows.height if rows.height else float("nan")


def run(store: Store, paths: dict[str, str]) -> tuple[str, dict[str, Any]]:
    """Read the three files through `store`, restrict, and return (summary.md, results)."""
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:
        frames: dict[str, pl.DataFrame] = {}
        for name, columns in COLUMNS.items():
            local = Path(tmp) / f"{name}.parquet"
            store.download(paths[name], local)
            frames[name] = pl.read_parquet(local, columns=columns)
            local.unlink()
    pair_years = restrict(frames["pair_years"], half, "cd_ibge")
    pairs = restrict(frames["pairs"], half, "cd_ibge")
    # link.parquet has no `cd_ibge` (contract): it holds term-level counts, and k3 is read over
    # all towns (campaign 0038, s2 k3). It is read as it is, without `restrict`.
    link = frames["link"]
    results = build_results(pair_years, pairs, link)
    return summarize(results), results


# --- Summary


def _fmt(value: float | None, digits: int = 4) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def _power_line(label: str, block: dict[str, Any]) -> str:
    return (
        f"- {label}: N = {block['n']}, s = {_fmt(block['pay_share'])}, R2 = {_fmt(block['r2'])}, "
        f"F = {_fmt(block['f'])}, MDE = {_fmt(block['mde'])}, "
        f"MDE share of the base rate = {_fmt(block['mde_share'])}"
    )


def summarize(results: dict[str, Any]) -> str:
    pw, lk, cov = results["power"], results["link"], results["coverage"]
    th = results["thresholds"]
    lines = [
        "Gate of idea 0039 (campaign 0038, s1): national exploration half, `deputy_base_panel`.",
        "",
        "## Power (k1)",
        "",
        _power_line("primary rows (power)", pw),
        f"- Idea's own projection (power.idea_mde_share) = {_fmt(pw['idea_mde_share'])}; "
        f"k1 reads power.mde_share against {th['mde_max']}. A value of {SENTINEL:g} means the "
        "design cannot be powered.",
        _power_line(
            "reported only, other regressors in R2 (power_strict)", results["power_strict"]
        ),
        _power_line("reported only, lag not required (power_all)", results["power_all"]),
        "",
        f"k1 uses the idea's fallback base rate {BASE_RATE}, spread {SD} and design effect "
        f"{DEFF} (2003-2010; the 2010 bases are not built).",
        "",
        "## Author link (k2, k3)",
        "",
    ]
    for t0 in TERMS:
        k = str(t0)
        lines.append(
            f"- {k}: deputy share {_fmt(lk['deputy_share'][k])}, money share "
            f"{_fmt(lk['money_share'][k])}, authors {lk['authors'][k]}, "
            f"linked {lk['authors_linked'][k]}"
        )
    lines += [
        "",
        f"Smallest deputy share (link.deputy_share_min) = {_fmt(lk['deputy_share_min'])} "
        f"(bar {th['deputy_link_min']}); smallest money share (link.money_share_min) = "
        f"{_fmt(lk['money_share_min'])} (bar {th['money_link_min']}).",
        "",
        "## Coverage (reported only)",
        "",
        f"- pair-years: {cov['pair_years']}, with a linked author: {cov['linked_pair_years']}",
        f"- primary rows by year: {cov['primary_rows']}",
        f"- share of linked, speaking rows with a known shock: {_fmt(cov['shock_known_share'])}",
        "",
        f"All numbers finite (estimates.finite): {results['estimates']['finite']}.",
        "",
        "## Caveats",
        "",
        "- No mention of any year is read: only payment, `spoke`, `shock` and link columns.",
        "- `link.parquet` has no town column, so it is not restricted; it holds term totals.",
        "- Nothing here is a finding.",
    ]
    return "\n".join(lines)


# --- Entry point


def _paths(manifest: str, pattern: str) -> str:
    data = json.loads((MANIFESTS / f"{manifest}.json").read_text(encoding="utf-8"))
    hits = sorted(
        f["path"]
        for f in data["files"]
        if re.search(pattern, f["path"]) and not f["path"].startswith("sealed/")
    )
    if not hits:
        raise SystemExit(f"{manifest}: no file matches {pattern}")
    return hits[0]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    paths = {name: _paths("deputy_base_panel", rf"(^|/){name}\.parquet$") for name in COLUMNS}
    summary, results = run(store, paths)
    write_results(args.out_dir, summary, results)


if __name__ == "__main__":
    main()
