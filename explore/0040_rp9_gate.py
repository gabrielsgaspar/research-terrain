"""The RP9 claiming gate: power on the real rows and RP9 coverage (idea 0040, campaign 0039, s3).

Idea 0040 (`research/ideas/0040-claiming-the-secret-budget.md`, "Design", "Power pre-check" and
its kill criteria), campaign `research/campaigns/0039-claiming-the-secret-budget/campaign.md`,
step s3; its run is step s4. Decisions 0001, 0007 and 0011: the national exploration half only,
every frame restricted right after it is read. Data contracts: `data/contracts/deputy_base_rp9.md`
and `data/contracts/deputy_base_panel.md`.

On the deputy x 2018 base town x year rows of `deputy_base_rp9` the script recomputes the idea's
power gate g1 (k1) and reads its coverage gate g2 (k2, k3) and finiteness (k4). The base rate,
spread and ICC of k1 come from the 2015-2018 mentions of the 2014 bases (before any RP9), scaled by
the town-tag ratio; the idea's 2003-2010 recipe is written beside it. No mention of 2019-2023 is
read: `COLUMNS` holds every column taken from each file, and the RP9 file gives no mention column.
Nothing here is a finding.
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

# The only columns read from each file: no `mention`, `mentions` or `speeches_deputy` of the RP9
# file; the panel's `mention` is kept only for 2014 bases in 2015-2018 (see `run`).
COLUMNS = {
    "deputy_base_rp9": [
        "deputy_id",
        "cd_ibge",
        "year",
        "spoke",
        "shock",
        "author_linked",
        "paid_now_any",
        "rp9_gov",
        "rp9_gov_any",
        "rp9_gov_next_any",
        "rp9_gov_prev_any",
    ],
    "deputy_base_panel": ["t0", "deputy_id", "cd_ibge", "year", "spoke", "mention"],
}
Z = z_multiplier()  # 2.8016 (decision 0007)
# Yearly share of speeches with a town and state tag (`camara_speech_towns` manifest notes).
TAG = {
    2015: 0.1351,
    2016: 0.1372,
    2017: 0.1734,
    2018: 0.1713,
    2019: 0.1488,
    2020: 0.0614,
    2021: 0.0727,
    2022: 0.1065,
    2023: 0.1717,
}
# The idea's 2003-2010 inputs and projection: for comparison only, never in a rule.
FALLBACK_BASE = 0.0452
FALLBACK_SD = 0.1646
FALLBACK_DEFF = 1.067
FALLBACK_TAG = 0.136
IDEA_MDE_SHARE = 0.201
THRESHOLDS = {"mde_max": 0.25, "rp9_pair_years_min": 1000, "rp9_towns_min": 300}
SENTINEL = 99.0  # mde_share when the design cannot be powered
TOL = 1e-10
MAX_ROUNDS = 10_000
PRE_T0 = 2014
PRE_YEARS = (2015, 2018)
D_YEARS = (2020, 2023)
ALL_YEARS = (2019, 2023)
PAIR = ["deputy_id", "cd_ibge"]
DYEAR = ["deputy_id", "year"]
TOWN_YEAR = ["cd_ibge", "year"]
STRICT_EXTRA = ["rp9_gov_next_any", "rp9_gov_prev_any", "own_any", "shock"]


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


def resid_sd(x: np.ndarray, groups: list[np.ndarray]) -> float:
    """Standard deviation (ddof 0) of x after the group means; NaN with no rows."""
    x = np.asarray(x, dtype=np.float64)
    if x.size == 0:
        return float("nan")
    return float(np.std(demean(x.reshape(-1, 1), groups)[:, 0]))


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


# --- Rows


def _true(name: str) -> pl.Expr:
    return pl.col(name).fill_null(False)


def _flo(frame: pl.DataFrame, column: str) -> np.ndarray:
    return frame[column].cast(pl.Float64).to_numpy()


def _years(lo_hi: tuple[int, int]) -> pl.Expr:
    return pl.col("year").is_between(lo_hi[0], lo_hi[1])


def pre_rows(panel: pl.DataFrame) -> pl.DataFrame:
    """Only 2014 bases in 2015-2018: every other row is dropped before any computation."""
    return panel.filter((pl.col("t0") == PRE_T0) & _years(PRE_YEARS))


def with_own(rp9: pl.DataFrame) -> pl.DataFrame:
    """`own_any`: `paid_now_any` with null filled by false (the deputy-year effects absorb it)."""
    return rp9.with_columns(_true("paid_now_any").alias("own_any"))


def rows_d(rp9: pl.DataFrame, years: tuple[int, int] = D_YEARS) -> pl.DataFrame:
    """Rows D: `year` in the window, `spoke` true, `shock` not null."""
    return rp9.filter(_years(years) & _true("spoke") & pl.col("shock").is_not_null())


# --- Pre-period spread


def pre_block(panel: pl.DataFrame) -> dict[str, Any]:
    """Inputs of k1 from the rows Q: kept panel rows with `spoke` true."""
    rows = pre_rows(panel).filter(_true("spoke") & pl.col("mention").is_not_null())
    nan = float("nan")
    block: dict[str, Any] = {"n": rows.height, "base": nan, "sd": nan, "icc": nan, "tag": nan}
    if not rows.height:
        return block
    mention = _flo(rows, "mention")
    groups = [group_codes(rows, PAIR), group_codes(rows, DYEAR)]
    resid = demean(mention.reshape(-1, 1), groups)[:, 0]
    block["base"] = float(mention.mean())
    block["sd"] = float(np.std(resid))
    block["icc"] = anova_icc(resid, group_codes(rows, TOWN_YEAR))
    block["tag"] = float(np.mean([TAG[int(y)] for y in rows["year"].to_list()]))
    return block


# --- Power


def _f(r2: float) -> float:
    return SENTINEL if r2 >= 1.0 - 1e-12 else 1.0 / math.sqrt(1.0 - r2)


def _strict_r2(
    rows: pl.DataFrame, x: np.ndarray, groups: list[np.ndarray], extra: list[str]
) -> float:
    others = np.column_stack([_flo(rows, c) for c in extra])
    both = demean(np.column_stack([x, others]), groups)
    beta, *_ = np.linalg.lstsq(both[:, 1:], both[:, 0], rcond=None)
    resid = both[:, 0] - both[:, 1:] @ beta
    total = float(np.var(x))
    return 1.0 if total == 0.0 else 1.0 - float(np.var(resid)) / total


def power_block(
    rows: pl.DataFrame, pre: dict[str, Any], extra: list[str] | None = None
) -> dict[str, Any]:
    """N, s, R2, F, m, deff, tag ratio and the MDE of the idea's rule on `rows` (D or similar).

    `pre` holds `base`, `sd`, `tag` and either `icc` (deff = 1 + (m - 1) x icc) or `deff`
    (taken directly). With `extra`, R2 comes from `rp9_gov_any` on the two fixed effects plus
    those columns (rows with a null in them are left out). `mde_share` is 99 if not powered.
    """
    nan = float("nan")
    if extra:
        rows = rows.filter(pl.all_horizontal([pl.col(c).is_not_null() for c in extra]))
    n = rows.height
    base = pre["base"]
    base_ok = base is not None and math.isfinite(base) and base != 0.0
    out: dict[str, Any] = {
        "n": n,
        "rp9_share": 0.0,
        "r2": 0.0,
        "f": SENTINEL,
        "m": 0.0,
        "deff": nan,
        "tag_ratio": nan,
        "mde": SENTINEL,
        "mde_share": SENTINEL,
        "mde_share_unscaled": SENTINEL,
        "idea_mde_share": IDEA_MDE_SHARE,
    }
    if n == 0:
        return out
    x = _flo(rows, "rp9_gov_any")
    s = float(np.mean(x))
    groups = [group_codes(rows, PAIR), group_codes(rows, DYEAR)]
    r2 = _strict_r2(rows, x, groups, extra) if extra else r2_fe(x, groups)
    f = _f(r2)
    m = n / rows.select(pl.struct(TOWN_YEAR).n_unique()).item()
    deff = pre["deff"] if "deff" in pre else 1.0 + (m - 1.0) * pre["icc"]
    tags = float(np.mean([TAG[int(y)] for y in rows["year"].to_list()]))
    tag_ratio = tags / pre["tag"] if pre["tag"] else nan
    out |= {"rp9_share": s, "r2": r2, "f": f, "m": m, "deff": deff, "tag_ratio": tag_ratio}
    if s <= 0.0 or s >= 1.0 or r2 >= 1.0 - 1e-12 or not base_ok:
        return out
    mde = Z * pre["sd"] * f * math.sqrt(deff) / math.sqrt(n * s * (1.0 - s))
    out |= {
        "mde": mde,
        "mde_share": mde / (base * math.sqrt(tag_ratio)),
        "mde_share_unscaled": mde / base,
    }
    return out


# --- Coverage


def _by_year(rows: pl.DataFrame, expr: pl.Expr, empty: Any = None) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for year in range(ALL_YEARS[0], ALL_YEARS[1] + 1):
        sub = rows.filter(pl.col("year") == year)
        out[str(year)] = sub.select(expr).item() if sub.height else empty
    return out


def coverage_block(rp9: pl.DataFrame, d: pl.DataFrame) -> dict[str, Any]:
    """The idea's g2 on D, plus treatment-side numbers that no rule reads."""
    hit = d.filter(_true("rp9_gov_any"))
    window = rp9.filter(_years(ALL_YEARS) & _true("spoke"))
    known = window.filter(pl.col("shock").is_not_null()).height
    town_years = d.unique(subset=TOWN_YEAR, keep="first", maintain_order=True)
    return {
        "rp9_pair_years": hit.height,
        "rp9_towns": hit["cd_ibge"].n_unique(),
        "pairs": rp9.select(pl.struct(PAIR).n_unique()).item(),
        "deputies": rp9["deputy_id"].n_unique(),
        "pair_years": _by_year(rp9, pl.len(), 0),
        "rows_d": _by_year(d, pl.len(), 0),
        "rp9_share_by_year": _by_year(d, _true("rp9_gov_any").cast(pl.Float64).mean()),
        "rp9_reais_by_year": _by_year(town_years, pl.col("rp9_gov").sum().cast(pl.Float64)),
        "shock_known_share": known / window.height if window.height else None,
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


def build_results(rp9: pl.DataFrame, panel: pl.DataFrame) -> dict[str, Any]:
    """Everything the gate reports, from frames already restricted to the exploration half."""
    rp9 = with_own(rp9)
    pre = pre_block(panel)
    d = rows_d(rp9)
    fallback = {
        "base": FALLBACK_BASE,
        "sd": FALLBACK_SD,
        "deff": FALLBACK_DEFF,
        "tag": FALLBACK_TAG,
    }
    power = power_block(d, pre)
    coverage = coverage_block(rp9, d)
    finite = all(
        _all_finite(node)
        for node in (pre, power, coverage["rp9_pair_years"], coverage["rp9_towns"])
    )
    return _clean(
        {
            "thresholds": THRESHOLDS,
            "pre": pre,
            "power": power,
            "power_strict": power_block(d, pre, STRICT_EXTRA),
            "power_all": power_block(rows_d(rp9, ALL_YEARS), pre),
            "power_fallback": power_block(d, fallback),
            "coverage": coverage,
            "estimates": {"finite": finite},
        }
    )


def run(store: Store, paths: dict[str, str]) -> tuple[str, dict[str, Any]]:
    """Read the two files through `store`, restrict, and return (summary.md, results)."""
    half = exploration_municipalities(store, national=True)
    frames: dict[str, pl.DataFrame] = {}
    with tempfile.TemporaryDirectory() as tmp:
        for name, columns in COLUMNS.items():
            local = Path(tmp) / f"{name}.parquet"
            store.download(paths[name], local)
            frame = pl.read_parquet(local, columns=columns)
            local.unlink()
            frames[name] = restrict(frame, half, "cd_ibge")
    panel = pre_rows(frames["deputy_base_panel"])
    results = build_results(frames["deputy_base_rp9"], panel)
    return summarize(results), results


# --- Summary


def _fmt(value: float | None, digits: int = 4) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def _power_line(label: str, block: dict[str, Any]) -> str:
    return (
        f"- {label}: N = {block['n']}, s = {_fmt(block['rp9_share'])}, R2 = {_fmt(block['r2'])}, "
        f"F = {_fmt(block['f'])}, m = {_fmt(block['m'])}, deff = {_fmt(block['deff'])}, "
        f"tag ratio = {_fmt(block['tag_ratio'])}, MDE = {_fmt(block['mde'])}, "
        f"MDE share of the base rate = {_fmt(block['mde_share'])} "
        f"(unscaled {_fmt(block['mde_share_unscaled'])})"
    )


def summarize(results: dict[str, Any]) -> str:
    pre, pw, cov = results["pre"], results["power"], results["coverage"]
    th = results["thresholds"]
    lines = [
        "Gate of idea 0040 (campaign 0039, s3): national exploration half, `deputy_base_rp9`.",
        "",
        "## Power (k1)",
        "",
        f"- Pre-period (2014 bases, 2015-2018, `spoke` true): N = {pre['n']}, base rate "
        f"(pre.base) = {_fmt(pre['base'])}, spread (pre.sd) = {_fmt(pre['sd'])}, ICC "
        f"(pre.icc) = {_fmt(pre['icc'])}, town-tag share (pre.tag) = {_fmt(pre['tag'])}",
        _power_line("rows D, 2020-2023 (power)", pw),
        f"- k1 reads power.mde_share against {th['mde_max']}. A value of {SENTINEL:g} means the "
        f"design cannot be powered. The idea's own projection is {_fmt(pw['idea_mde_share'])}.",
        _power_line(
            "reported only, other regressors in R2 (power_strict)", results["power_strict"]
        ),
        _power_line("reported only, 2019-2023 (power_all)", results["power_all"]),
        _power_line(
            "reported only, the idea's 2003-2010 recipe (power_fallback)", results["power_fallback"]
        ),
        "",
        "k1 uses the 2015-2018 base rate, spread and ICC of the 2014 bases (before any RP9), "
        "scaled by the town-tag ratio; the idea's 2003-2010 recipe is beside it.",
        "",
        "## Coverage (k2, k3)",
        "",
        f"- RP9 pair-years on D (coverage.rp9_pair_years) = {cov['rp9_pair_years']} "
        f"(bar {th['rp9_pair_years_min']}); towns (coverage.rp9_towns) = {cov['rp9_towns']} "
        f"(bar {th['rp9_towns_min']}).",
        f"- Reported only: pairs {cov['pairs']}, deputies {cov['deputies']}; rows by year "
        f"{cov['pair_years']}; rows of D by year {cov['rows_d']}; RP9 share by year "
        f"{cov['rp9_share_by_year']}; RP9 reais by year {cov['rp9_reais_by_year']}; share of "
        f"speaking rows with a known shock {_fmt(cov['shock_known_share'])}.",
        "",
        f"All numbers finite (estimates.finite): {results['estimates']['finite']}.",
        "",
        "## Caveats",
        "",
        "- No mention of 2019-2023 is read: the RP9 file gives no mention column, and the panel "
        "is cut to 2014 bases in 2015-2018 before any computation.",
        "- power_strict leaves out rows with a null lead or lag.",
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
    paths = {name: _paths(name, r"(^|/)pair_years\.parquet$") for name in COLUMNS}
    summary, results = run(store, paths)
    write_results(args.out_dir, summary, results)


if __name__ == "__main__":
    main()
