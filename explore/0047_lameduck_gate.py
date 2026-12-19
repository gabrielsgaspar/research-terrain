"""The lame-duck gate: coverage, the two pre-vote placebo terms and their MDE (idea 0047, s1).

Idea 0047 (`research/ideas/0047-lame-duck-money.md`, "Design", "Power (R-POWER)" and its kill
criteria k1-k3), campaign `research/campaigns/0046-lame-duck-money/campaign.md`, step s1; its run
is step s2. Decisions 0001, 0007 and 0011: the national exploration half only, every frame
restricted right after it is read. Data contract: `data/contracts/deputy_base_panel.md`.

It labels each deputy-term of 2014 and 2018 as won, lost or not_ran at the next election, counts
the design (k1, k2), and fits `y ~ P | pair + town_year` to the pre-vote years t0 + 2 to t0 + 4,
twice: with the placebo lost x (year = t0 + 3) and with lost x (year = t0 + 4). Each fit is
clustered by deputy-term and by town (CRV1); the larger SE gives the MDE (k3) and the validity
rule (k4 of the gate). No payment of t0 + 1 or t0 + 5 is ever loaded. Nothing here is a finding.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import tempfile
import warnings
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.power import mde_from_se
from terrain.storage import GCSStore, Store

REPO = Path(__file__).resolve().parents[1]
MANIFESTS = REPO / "data" / "manifests" / "build"

TERMS = (2014, 2018)
SMALLEST = 0.0424  # 25% of the re-elected base rate 0.1695 (idea 0047)
GATE_LIMIT = 0.0339  # 0.8 x SMALLEST
SIZE_LIMIT = 0.0212  # half the smallest effect worth knowing
P_LIMIT = 0.05
DEPUTY_TERMS_MIN = 600
LOST_TERMS_MIN = 150
PLACEBO_K = (3, 4)
FIT_K = (2, 4)  # years t0 + 2 to t0 + 4
SEATS = 513
BASE_SHARE = 0.05  # a t1 base town: at least 5% of the vote
ELECTED_T0 = (2014, 2018, 2022)
NAN = float("nan")

# The only columns read from each file: no payment of another year, no `*_next` column, no
# mention, speech, rain or vote column.
PAIRS_COLUMNS = ["t0", "deputy_id", "cd_ibge", "elected_t0", "ran_t1", "author_linked", "share_t1"]
PAIR_YEARS_COLUMNS = ["t0", "deputy_id", "cd_ibge", "year", "author_linked", "paid_now_any"]
KEY = ["t0", "deputy_id", "cd_ibge", "year"]
FORMULA = "y ~ P | pair + town_year"


class GateError(Exception):
    """A check of the gate failed. Messages hold counts, never a value or an identifier."""


# --- Reading


def read_pairs(path: Path, half: frozenset[str]) -> pl.DataFrame:
    """`pairs.parquet`, only `PAIRS_COLUMNS`, restricted to the exploration half."""
    frame = pl.read_parquet(path, columns=PAIRS_COLUMNS)
    return restrict(frame, half, "cd_ibge").with_columns(
        pl.col("t0").cast(pl.Int64),
        pl.col("deputy_id").cast(pl.Int64),
        pl.col("cd_ibge").cast(pl.Utf8),
    )


def check_pair_years(frame: pl.DataFrame) -> None:
    """Raise `GateError` on a row outside the years or terms read, or on a repeated key."""
    k = pl.col("year") - pl.col("t0")
    outside = frame.filter(~k.is_between(FIT_K[0], FIT_K[1]) | ~pl.col("t0").is_in(list(TERMS)))
    if outside.height:
        raise GateError(f"{outside.height} pair-year rows are outside t0 in TERMS, year - t0 2..4")
    repeated = frame.group_by(KEY).len().filter(pl.col("len") > 1)
    if repeated.height:
        raise GateError(f"{repeated.height} pair-year keys appear more than once")


def read_pair_years(path: Path, half: frozenset[str]) -> pl.DataFrame:
    """`pair_years.parquet`: six columns, years t0 + 2 to t0 + 4 only (filtered in the scan)."""
    k = pl.col("year") - pl.col("t0")
    frame = (
        pl.scan_parquet(path)
        .select(PAIR_YEARS_COLUMNS)
        .filter(pl.col("t0").is_in(list(TERMS)) & k.is_between(FIT_K[0], FIT_K[1]))
        .collect()
    )
    frame = restrict(frame, half, "cd_ibge").with_columns(
        pl.col("t0").cast(pl.Int64),
        pl.col("deputy_id").cast(pl.Int64),
        pl.col("cd_ibge").cast(pl.Utf8),
        pl.col("year").cast(pl.Int64),
    )
    check_pair_years(frame)
    return frame


# --- Deputy-terms


def _one_value(frame: pl.DataFrame, column: str) -> None:
    bad = frame.filter((pl.col(f"{column}_nulls") > 0) | (pl.col(f"{column}_n") > 1))
    if bad.height:
        raise GateError(f"{bad.height} deputy-terms have a null or two values of {column}")


def classify(pairs: pl.DataFrame) -> pl.DataFrame:
    """One row per (`t0`, `deputy_id`) with `t0` in TERMS: its group at the next election.

    Columns: `t0`, `deputy_id`, `ran_t1`, `author_linked`, `won_t1`, `group` ("won", "lost" or
    "not_ran"), `in_next` (any `pairs` row at t0 + 4) and `t1_base` (the largest `share_t1` over
    the deputy-term's pairs is at least 0.05; false if all are null).
    """
    terms = (
        pairs.filter(pl.col("t0").is_in(list(TERMS)))
        .group_by("t0", "deputy_id")
        .agg(
            pl.col("ran_t1").null_count().alias("ran_t1_nulls"),
            pl.col("ran_t1").n_unique().alias("ran_t1_n"),
            pl.col("ran_t1").first().alias("ran_t1"),
            pl.col("author_linked").null_count().alias("author_linked_nulls"),
            pl.col("author_linked").n_unique().alias("author_linked_n"),
            pl.col("author_linked").first().alias("author_linked"),
            pl.col("share_t1").max().alias("share_max"),
        )
    )
    _one_value(terms, "ran_t1")
    _one_value(terms, "author_linked")
    later = (
        pairs.select(
            (pl.col("t0") - 4).alias("t0"),
            pl.col("deputy_id"),
            pl.col("elected_t0").fill_null(False).alias("elected"),
        )
        .group_by("t0", "deputy_id")
        .agg(pl.lit(True).alias("in_next"), pl.col("elected").any().alias("won_t1"))
    )
    out = terms.join(later, on=["t0", "deputy_id"], how="left").with_columns(
        pl.col("ran_t1").cast(pl.Boolean),
        pl.col("author_linked").cast(pl.Boolean),
        pl.col("in_next").fill_null(False),
        pl.col("won_t1").fill_null(False),
        (pl.col("share_max") >= BASE_SHARE).fill_null(False).alias("t1_base"),
    )
    out = out.with_columns(
        pl.when(~pl.col("ran_t1"))
        .then(pl.lit("not_ran"))
        .when(pl.col("won_t1"))
        .then(pl.lit("won"))
        .otherwise(pl.lit("lost"))
        .alias("group")
    )
    return out.select(
        "t0", "deputy_id", "ran_t1", "author_linked", "won_t1", "group", "in_next", "t1_base"
    ).sort("t0", "deputy_id")


def gate_rows(pair_years: pl.DataFrame, terms: pl.DataFrame) -> pl.DataFrame:
    """The fit rows: linked pair-years with a payment flag, of won and lost deputy-terms.

    Adds `k`, `lost`, `y`, `pair`, `town_year`, `dterm` and `group`. A row whose deputy-term is
    not in `terms` raises `GateError`.
    """
    linked = pair_years.filter(pl.col("author_linked").fill_null(False)).filter(
        pl.col("paid_now_any").is_not_null()
    )
    joined = linked.join(
        terms.select("t0", "deputy_id", "group"), on=["t0", "deputy_id"], how="left"
    )
    missing = joined.filter(pl.col("group").is_null()).height
    if missing:
        raise GateError(f"{missing} pair-year rows have no deputy-term")
    kept = joined.filter(pl.col("group").is_in(["won", "lost"]))

    def text(*columns: str) -> pl.Expr:
        return pl.concat_str([pl.col(c).cast(pl.Utf8) for c in columns], separator="|")

    return kept.with_columns(
        (pl.col("year") - pl.col("t0")).alias("k"),
        (pl.col("group") == "lost").cast(pl.Float64).alias("lost"),
        pl.col("paid_now_any").cast(pl.Float64).alias("y"),
        text("t0", "deputy_id", "cd_ibge").alias("pair"),
        text("cd_ibge", "year").alias("town_year"),
        text("t0", "deputy_id").alias("dterm"),
    )


# --- Coverage and outcome


def _count_terms(rows: pl.DataFrame) -> int:
    return rows.select("t0", "deputy_id").unique().height


def coverage(rows: pl.DataFrame, terms: pl.DataFrame, pairs: pl.DataFrame) -> dict[str, Any]:
    """Every `coverage.*` field: counts only."""
    lost_rows = rows.filter(pl.col("lost") == 1.0)
    by_t0: dict[str, Any] = {}
    for t0 in TERMS:
        sub = rows.filter(pl.col("t0") == t0)
        lost = sub.filter(pl.col("lost") == 1.0)
        by_t0[str(t0)] = {
            "deputy_terms": _count_terms(sub),
            "lost_terms": _count_terms(lost),
            "won_terms": _count_terms(sub) - _count_terms(lost),
            "rows": sub.height,
        }
    in_rows = (
        rows.select("t0", "deputy_id", "group")
        .unique()
        .join(
            terms.select("t0", "deputy_id", "t1_base", "in_next"),
            on=["t0", "deputy_id"],
            how="left",
        )
    )
    lost_terms = in_rows.filter(pl.col("group") == "lost")
    won_terms = in_rows.filter(pl.col("group") == "won")
    linked = terms.filter(pl.col("author_linked"))
    elected = {
        str(t0): int(
            pairs.filter((pl.col("t0") == t0) & pl.col("elected_t0").fill_null(False))[
                "deputy_id"
            ].n_unique()
        )
        for t0 in ELECTED_T0
    }
    cells: dict[str, Any] = {}
    for k in range(FIT_K[0], FIT_K[1] + 1):
        sub = rows.filter(pl.col("k") == k)
        per = sub.group_by("town_year").agg(
            pl.len().alias("n"),
            (pl.col("lost") == 1.0).any().alias("has_lost"),
            (pl.col("lost") == 0.0).any().alias("has_won"),
        )
        both = per.filter(pl.col("has_lost") & pl.col("has_won"))
        cells[str(k)] = {
            "town_years": per.height,
            "town_years_both": both.height,
            "rows_in_both": int(both["n"].sum()) if both.height else 0,
        }
    return {
        "deputy_terms": _count_terms(rows),
        "lost_terms": _count_terms(lost_rows),
        "rows": rows.height,
        "pairs": rows.select("t0", "deputy_id", "cd_ibge").unique().height,
        "towns": int(rows["cd_ibge"].n_unique()),
        "by_t0": by_t0,
        "not_ran_terms": linked.filter(pl.col("group") == "not_ran").height,
        "linked_terms": linked.height,
        "elected_ids": elected,
        "lost_no_t1_base": lost_terms.filter(~pl.col("t1_base")).height,
        "won_no_t1_base": won_terms.filter(~pl.col("t1_base")).height,
        "lost_in_next": lost_terms.filter(pl.col("in_next")).height,
        "cells": cells,
    }


def outcome(rows: pl.DataFrame) -> dict[str, float]:
    """The base rates of `y` (reported, no rule): over won rows and over all rows. Nothing else."""
    won = rows.filter(pl.col("lost") == 0.0)["y"]
    return {
        "base_won": float(won.mean()) if won.len() else NAN,
        "base_all": float(rows["y"].mean()) if rows.height else NAN,
    }


# --- Placebo fits and power


def _normal_p(b: float, se: float) -> float:
    if not (math.isfinite(b) and math.isfinite(se)) or se <= 0:
        return NAN
    return math.erfc(abs(b / se) / math.sqrt(2))


def _feols(rows: pl.DataFrame, formula: str, cluster: str) -> Any:
    import pyfixest as pf

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return pf.feols(formula, data=rows, vcov={"CRV1": cluster})


def validity_rule(b: float, p_deputy: float) -> int:
    """1 if the placebo term fails: p (deputy clusters) below 0.05 and |b| at least 0.0212."""
    if not (math.isfinite(b) and math.isfinite(p_deputy)):
        return 0
    return int(p_deputy < P_LIMIT and abs(b) >= SIZE_LIMIT)


def _se(value: float) -> float:
    return value if math.isfinite(value) and value > 0 else NAN


def placebo_fit(rows: pl.DataFrame, k: int) -> dict[str, Any]:
    """Fit `y ~ P | pair + town_year`, `P` = lost x (k == `k`), clustered by deputy-term and town.

    A fit that cannot be done (no rows, `P` without variation, `P` dropped) raises `GateError`
    with a message that holds no value.
    """
    data = rows.select(
        "y",
        (pl.col("lost") * (pl.col("k") == k).cast(pl.Float64)).alias("P"),
        "pair",
        "town_year",
        "dterm",
        "cd_ibge",
    )
    n_treated = int(data.filter(pl.col("P") == 1.0).height)
    if data.height == 0 or n_treated == 0 or n_treated == data.height:
        raise GateError(f"placebo k={k}: no variation in P ({n_treated} of {data.height} rows)")
    try:
        by_deputy = _feols(data, FORMULA, "dterm")
        by_town = _feols(data, FORMULA, "cd_ibge")
        if "P" not in by_deputy.coef().index:
            raise GateError(f"placebo k={k}: P was dropped")
        b = float(by_deputy.coef()["P"])
        se_deputy = _se(float(by_deputy.se()["P"]))
        se_town = _se(float(by_town.se()["P"]))
        n_fit = int(by_deputy._N)
    except GateError:
        raise
    except Exception as exc:  # the type only, never a value
        raise GateError(f"placebo k={k}: the fit failed ({type(exc).__name__})") from None
    both = math.isfinite(se_deputy) and math.isfinite(se_town)
    se = max(se_deputy, se_town) if both else NAN
    p_deputy = _normal_p(b, se_deputy)
    return {
        "b": b,
        "se_deputy": se_deputy,
        "p_deputy": p_deputy,
        "se_town": se_town,
        "p_town": _normal_p(b, se_town),
        "se": se,
        "mde": mde_from_se(se) if math.isfinite(se) else NAN,
        "n_rows": data.height,
        "n_fit": n_fit,
        "n_treated": n_treated,
        "n_clusters_deputy": int(data["dterm"].n_unique()),
        "n_clusters_town": int(data["cd_ibge"].n_unique()),
        "fail": validity_rule(b, p_deputy),
    }


def placebo_block(rows: pl.DataFrame) -> dict[str, Any]:
    """`k3`, `k4` and `validity_fail` (1 if either placebo term fails)."""
    block: dict[str, Any] = {f"k{k}": placebo_fit(rows, k) for k in PLACEBO_K}
    block["validity_fail"] = int(any(block[f"k{k}"]["fail"] == 1 for k in PLACEBO_K))
    return block


def power_block(placebo: dict[str, Any]) -> dict[str, Any]:
    """The MDE of each placebo fit and the larger one against the bar (k3)."""
    m3, m4 = placebo["k3"]["mde"], placebo["k4"]["mde"]
    mde = max(m3, m4) if math.isfinite(m3) and math.isfinite(m4) else NAN
    return {
        "mde_k3": m3,
        "mde_k4": m4,
        "mde": mde,
        "limit": GATE_LIMIT,
        "smallest_effect": SMALLEST,
        "margin": mde / SMALLEST if math.isfinite(mde) else NAN,
        "powered": int(math.isfinite(mde) and mde <= GATE_LIMIT),
    }


# --- Results


def _numbers(value: Any) -> list[Any]:
    if isinstance(value, dict):
        return [x for v in value.values() for x in _numbers(v)]
    return [value]


def _is_finite(value: Any) -> bool:
    if value is None or isinstance(value, (bool, np.bool_)):
        return False
    return isinstance(value, (int, float, np.integer, np.floating)) and math.isfinite(value)


def _clean(value: Any) -> Any:
    """JSON-safe: NaN and infinity become null; keys become strings."""
    if isinstance(value, dict):
        return {str(k): _clean(v) for k, v in value.items()}
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (float, np.floating)):
        return float(value) if np.isfinite(value) else None
    if isinstance(value, np.integer):
        return int(value)
    return value


def assemble(cov: dict[str, Any], out: dict[str, Any], placebo: dict[str, Any]) -> dict[str, Any]:
    """The `results.json` content from its blocks (so a test can hand in a placebo block)."""
    power = power_block(placebo)
    watched = [*_numbers(placebo), *_numbers(power), cov["deputy_terms"], cov["lost_terms"]]
    return _clean(
        {
            "design": {
                "terms": list(TERMS),
                "fit_years": "t0 + 2 to t0 + 4",
                "placebo_years": "t0 + 3 and t0 + 4, separate fits",
                "thresholds": {
                    "smallest_effect": SMALLEST,
                    "gate_limit": GATE_LIMIT,
                    "size_limit": SIZE_LIMIT,
                    "p_limit": P_LIMIT,
                    "deputy_terms_min": DEPUTY_TERMS_MIN,
                    "lost_terms_min": LOST_TERMS_MIN,
                },
            },
            "coverage": cov,
            "outcome": out,
            "placebo": placebo,
            "power": power,
            "estimates": {"finite": all(_is_finite(x) for x in watched)},
        }
    )


def build_results(pairs: pl.DataFrame, pair_years: pl.DataFrame) -> dict[str, Any]:
    """Everything the gate reports, from frames already restricted to the exploration half."""
    terms = classify(pairs)
    rows = gate_rows(pair_years, terms)
    cov = coverage(rows, terms, pairs)
    return assemble(cov, outcome(rows), placebo_block(rows))


def run(store: Store, paths: dict[str, str]) -> tuple[str, dict[str, Any]]:
    """Read the two files through `store`, restrict, and return (summary.md, results).

    `paths` has `pairs` and `pair_years`.
    """
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:
        local = Path(tmp) / "pairs.parquet"
        store.download(paths["pairs"], local)
        pairs = read_pairs(local, half)
        local.unlink()
        local = Path(tmp) / "pair_years.parquet"
        store.download(paths["pair_years"], local)
        pair_years = read_pair_years(local, half)
        local.unlink()
    results = build_results(pairs, pair_years)
    return summarize(results), results


# --- Summary


def _fmt(value: float | None, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def _placebo_line(label: str, block: dict[str, Any]) -> str:
    return (
        f"- {label}: b {_fmt(block['b'])}, SE by deputy-term {_fmt(block['se_deputy'])}, by town "
        f"{_fmt(block['se_town'])} (larger {_fmt(block['se'])}), p (deputy) "
        f"{_fmt(block['p_deputy'])}, MDE {_fmt(block['mde'])}; fit rows {block['n_fit']} of "
        f"{block['n_rows']}, treated {block['n_treated']}; fail {block['fail']}"
    )


def summarize(results: dict[str, Any], run_id: str | None = None) -> str:
    run_id = run_id or os.environ.get("GITHUB_RUN_ID", "local")
    cov, pl_, pw = results["coverage"], results["placebo"], results["power"]
    out, th = results["outcome"], results["design"]["thresholds"]
    lines = [
        f"# 0047_lameduck_gate, run {run_id}",
        "",
        "Gate of idea 0047 (campaign 0046, s1): national exploration half, `deputy_base_panel`. "
        "Rows are the linked pair-years of t0 = 2014 and 2018, years t0 + 2 to t0 + 4. The gate "
        "reads no payment of t0 + 5 (`paid_next`, `paid_next_any` and `pix_next` are never "
        "loaded). Nothing on the exploration half is a finding.",
        "",
        "## Deputy-terms (k1, k2)",
        "",
        f"- deputy-terms (coverage.deputy_terms): {cov['deputy_terms']} (bar "
        f"{th['deputy_terms_min']}); lost (coverage.lost_terms): {cov['lost_terms']} (bar "
        f"{th['lost_terms_min']})",
        f"- rows {cov['rows']}, pairs {cov['pairs']}, towns {cov['towns']}; linked deputy-terms "
        f"{cov['linked_terms']}, of them did not run at t1: {cov['not_ran_terms']}",
        "",
        "| t0 | deputy-terms | won | lost | rows |",
        "| --- | --- | --- | --- | --- |",
    ]
    for t0, v in cov["by_t0"].items():
        lines.append(
            f"| {t0} | {v['deputy_terms']} | {v['won_terms']} | {v['lost_terms']} | {v['rows']} |"
        )
    ids = cov["elected_ids"]
    lines += [
        "",
        "## Who counts as won",
        "",
        f"- distinct elected deputy ids in `pairs` against {SEATS} seats: "
        + ", ".join(f"{t0}: {n}" for t0, n in ids.items()),
        f"- lost deputy-terms with no t1 base town (coverage.lost_no_t1_base): "
        f"{cov['lost_no_t1_base']}; won: {cov['won_no_t1_base']}",
        f"- lost deputy-terms who sat in the next legislature (coverage.lost_in_next, "
        f"substitutes): {cov['lost_in_next']}",
        "- A re-elected deputy with no exploration-half town where she has 5% of the vote at t1 "
        "is read as lost, which pulls b toward zero.",
        "",
        "## Cells (note N016)",
        "",
        "| k | town-years | with a lost and a won row | rows in those |",
        "| --- | --- | --- | --- |",
    ]
    for k, v in cov["cells"].items():
        lines.append(
            f"| t0 + {k} | {v['town_years']} | {v['town_years_both']} | {v['rows_in_both']} |"
        )
    lines += [
        "",
        f"Base rate of any payment: re-elected rows {_fmt(out['base_won'])}, all rows "
        f"{_fmt(out['base_all'])}.",
        "",
        f"## Placebo fits (k3), `{FORMULA}`",
        "",
        "`P` = lost x (year = t0 + 3) and, in a separate fit, lost x (year = t0 + 4).",
        "",
        _placebo_line("t0 + 3", pl_["k3"]),
        _placebo_line("t0 + 4", pl_["k4"]),
        f"- validity (placebo.validity_fail): {pl_['validity_fail']} (1 if p (deputy) < "
        f"{th['p_limit']} and |b| >= {th['size_limit']} in either fit)",
        "",
        "## Power (k2)",
        "",
        f"- larger MDE (power.mde): {_fmt(pw['mde'])} (t0 + 3 {_fmt(pw['mde_k3'])}, t0 + 4 "
        f"{_fmt(pw['mde_k4'])}) against the bar {th['gate_limit']} and the smallest effect worth "
        f"knowing {th['smallest_effect']}; margin {_fmt(pw['margin'])}; powered {pw['powered']}",
        "",
        f"All gate numbers finite (estimates.finite): {results['estimates']['finite']}.",
        "",
        "## Caveats",
        "",
        "- The thresholds are written for the record; the campaign's kill rules read the results.",
        "- Nothing on the exploration half is a finding.",
    ]
    return "\n".join(lines)


# --- Entry point


def _paths(manifest: str, pattern: str) -> str:
    data = json.loads((MANIFESTS / f"{manifest}.json").read_text(encoding="utf-8"))
    sealed = {f["path"] if isinstance(f, dict) else str(f) for f in data.get("sealed_files") or []}
    hits = sorted(
        f["path"]
        for f in data["files"]
        if re.search(pattern, f["path"])
        and not f["path"].startswith("sealed/")
        and f["path"] not in sealed
    )
    if not hits:
        raise SystemExit(f"{manifest}: no file matches {pattern}")
    return hits[0]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    paths = {
        "pairs": _paths("deputy_base_panel", r"(^|/)pairs\.parquet$"),
        "pair_years": _paths("deputy_base_panel", r"(^|/)pair_years\.parquet$"),
    }
    summary, results = run(store, paths)
    write_results(args.out_dir, summary, results)


if __name__ == "__main__":
    main()
