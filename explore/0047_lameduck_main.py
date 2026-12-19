"""The lame-duck main run: do deputies who lost re-election stop paying their base towns?

Idea 0047 (`research/ideas/0047-lame-duck-money.md`, "Claim", "Prediction", "Design" and the kill
criteria k4-k5), campaign `research/campaigns/0046-lame-duck-money/campaign.md`, step s3; its run is
step s4. Decisions 0001, 0007 and 0011: the national exploration half only, every frame restricted
right after it is read. Data contract: `data/contracts/deputy_base_panel.md`.

On the linked pair-years of deputy-terms t0 = 2014 and 2018 it fits `y ~ D | pair + town_year`, `y`
the chance of a payment in the year and `D` = lost x (year = t0 + 5), on the years t0 + 2 to t0 + 5
(the t0 + 5 row is the t0 + 4 row's `paid_next*`). Each fit is done twice, clustered by deputy-term
and by town (CRV1); the larger SE gives the MDE. The gate's script (`explore/0047_lameduck_gate.py`)
is loaded as it is, never copied. Nothing here is a finding.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.power import mde_from_se
from terrain.storage import GCSStore, Store

REPO = Path(__file__).resolve().parents[1]
RECORDS = REPO / "research" / "explore-runs" / "0047"


def _load(name: str, file: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, REPO / "explore" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


gate0047 = _load("gate0047", "0047_lameduck_gate.py")

GateError = gate0047.GateError
TERMS = gate0047.TERMS
SMALLEST = gate0047.SMALLEST
P_LIMIT = gate0047.P_LIMIT
PAIRS_COLUMNS = gate0047.PAIRS_COLUMNS
_paths = gate0047._paths
_feols = gate0047._feols
_normal_p = gate0047._normal_p
classify = gate0047.classify

# The only columns read from `pair_years.parquet`: no mention, speech, rain or vote column.
PAIR_YEARS_COLUMNS = [
    "t0",
    "deputy_id",
    "cd_ibge",
    "year",
    "author_linked",
    "paid_now_any",
    "paid_now",
    "paid_next_any",
    "paid_next",
    "pix_next",
]
KEYS = ("t0", "deputy_id", "cd_ibge")
Z95 = 1.959964
NAN = float("nan")
GATE_HEADER = "# 0047_lameduck_gate, run "
NOT_RUN = (
    "The deputy's t1 base towns that were not t0 bases are not run: `deputy_base_panel` holds a "
    "deputy's towns only where she had at least 5% at t0, and a deputy who lost at t1 has no pairs "
    "of the next term, so a loser's new t1 bases have no rows."
)
BLOCK_COUNTS = (
    "n_rows",
    "n_fit",
    "n_treated",
    "n_deputy_terms",
    "n_towns",
    "n_clusters_deputy",
    "n_clusters_town",
)
BLOCK_NUMBERS = ("b", "se_deputy", "p_deputy", "se_town", "p_town", "se")


# --- Reading


def read_pairs(path: Path, half: frozenset[str]) -> pl.DataFrame:
    """`pairs.parquet`, only `PAIRS_COLUMNS`, restricted to the exploration half."""
    frame = pl.read_parquet(path, columns=PAIRS_COLUMNS)
    return restrict(frame, half, "cd_ibge").with_columns(
        pl.col("t0").cast(pl.Int64),
        pl.col("deputy_id").cast(pl.Int64),
        pl.col("cd_ibge").cast(pl.Utf8),
    )


def read_pair_years(path: Path, half: frozenset[str]) -> pl.DataFrame:
    """`pair_years.parquet`: the ten columns, `t0` in TERMS, restricted to the exploration half."""
    frame = (
        pl.scan_parquet(path)
        .select(PAIR_YEARS_COLUMNS)
        .filter(pl.col("t0").is_in(list(TERMS)))
        .collect()
    )
    return restrict(frame, half, "cd_ibge").with_columns(
        pl.col("t0").cast(pl.Int64),
        pl.col("deputy_id").cast(pl.Int64),
        pl.col("cd_ibge").cast(pl.Utf8),
        pl.col("year").cast(pl.Int64),
    )


# --- Rows


def _key(*columns: str) -> pl.Expr:
    return pl.concat_str([pl.col(c).cast(pl.Utf8) for c in columns], separator="|")


def _linked_with_group(pair_years: pl.DataFrame, terms: pl.DataFrame) -> pl.DataFrame:
    linked = pair_years.filter(pl.col("author_linked").fill_null(False))
    joined = linked.join(
        terms.select("t0", "deputy_id", "group"), on=["t0", "deputy_id"], how="left"
    )
    missing = joined.filter(pl.col("group").is_null()).height
    if missing:
        raise GateError(f"{missing} pair-year rows have no deputy-term")
    return joined


def main_rows(pair_years: pl.DataFrame, terms: pl.DataFrame) -> tuple[pl.DataFrame, int]:
    """The fit rows (all groups) and the number dropped for a null payment flag.

    Payment years t0 + 2 to t0 + 4 come from `paid_now*` of the row of that year; t0 + 5 comes from
    `paid_next*` of the t0 + 4 row. The t0 + 1 row's `paid_now_any` is never used.
    """
    joined = _linked_with_group(pair_years, terms).with_columns(
        (pl.col("year") - pl.col("t0")).alias("k0")
    )
    keep = [*KEYS, "group"]
    now = joined.filter(pl.col("k0").is_between(2, 4)).select(
        *keep,
        pl.col("year").alias("pay_year"),
        pl.col("paid_now_any").alias("paid_any"),
        pl.col("paid_now").cast(pl.Float64).alias("paid"),
    )
    nxt = joined.filter(pl.col("k0") == 4).select(
        *keep,
        (pl.col("year") + 1).alias("pay_year"),
        pl.col("paid_next_any").alias("paid_any"),
        pl.col("paid_next").cast(pl.Float64).alias("paid"),
    )
    both = pl.concat([now, nxt.select(now.columns)])
    rows = both.filter(pl.col("paid_any").is_not_null())
    dropped = both.height - rows.height
    rows = rows.with_columns(
        (pl.col("pay_year") - pl.col("t0")).alias("k"),
        pl.col("paid_any").cast(pl.Float64).alias("y"),
        _key("t0", "deputy_id", "cd_ibge").alias("pair"),
        _key("cd_ibge", "pay_year").alias("town_year"),
        _key("t0", "deputy_id").alias("dterm"),
    ).with_columns(
        pl.col("paid")
        .map_elements(lambda v: math.log1p(v), return_dtype=pl.Float64, skip_nulls=True)
        .alias("ln_reais"),
        ((pl.col("group") == "lost") & (pl.col("k") == 5)).cast(pl.Float64).alias("D"),
        ((pl.col("group") == "not_ran") & (pl.col("k") == 5)).cast(pl.Float64).alias("N"),
    )
    return rows, dropped


# --- Fits


def _se(value: float) -> float:
    return value if math.isfinite(value) and value > 0 else NAN


def fit_block(rows: pl.DataFrame, dep: str, term: str, *, strict: bool = False) -> dict[str, Any]:
    """Fit `dep ~ term | pair + town_year`, clustered by deputy-term and by town (CRV1).

    The counts are written before the fit (note N016). A fit that cannot be done raises
    `GateError` if `strict`; otherwise the numbers are null and `error` is the exception type.
    """
    data = rows.select(
        pl.col(dep).alias("y"),
        pl.col(term).alias(term),
        "pair",
        "town_year",
        "dterm",
        "cd_ibge",
    )
    n_treated = int(data.filter(pl.col(term) == 1.0).height)
    block: dict[str, Any] = {
        "n_rows": data.height,
        "n_fit": None,
        "n_treated": n_treated,
        "n_deputy_terms": int(data["dterm"].n_unique()),
        "n_towns": int(data["cd_ibge"].n_unique()),
        "n_clusters_deputy": int(data["dterm"].n_unique()),
        "n_clusters_town": int(data["cd_ibge"].n_unique()),
    }
    try:
        if data.height == 0 or n_treated == 0 or n_treated == data.height:
            raise GateError(f"{term}: no variation ({n_treated} of {data.height} rows)")
        formula = f"y ~ {term} | pair + town_year"
        by_deputy = _feols(data, formula, "dterm")
        by_town = _feols(data, formula, "cd_ibge")
        if term not in by_deputy.coef().index:
            raise GateError(f"{term} was dropped")
        b = float(by_deputy.coef()[term])
        se_deputy = _se(float(by_deputy.se()[term]))
        se_town = _se(float(by_town.se()[term]))
        block["n_fit"] = int(by_deputy._N)
    except Exception as exc:  # the type only, never a value
        if strict:
            if isinstance(exc, GateError):
                raise
            raise GateError(f"{term}: the fit failed ({type(exc).__name__})") from None
        block.update({name: None for name in BLOCK_NUMBERS})
        block["error"] = type(exc).__name__
        return block
    both = math.isfinite(se_deputy) and math.isfinite(se_town)
    block.update(
        {
            "b": b,
            "se_deputy": se_deputy,
            "p_deputy": _normal_p(b, se_deputy),
            "se_town": se_town,
            "p_town": _normal_p(b, se_town),
            "se": max(se_deputy, se_town) if both else NAN,
        }
    )
    return block


def _won_lost(rows: pl.DataFrame) -> pl.DataFrame:
    return rows.filter(pl.col("group").is_in(["won", "lost"]))


def contrast_block(rows: pl.DataFrame) -> dict[str, Any]:
    """The declared estimate: `y ~ D | pair + town_year` on won and lost rows."""
    data = _won_lost(rows)
    fit = fit_block(data, "y", "D", strict=True)
    b, se_deputy = fit["b"], fit["se_deputy"]
    ci_low = b - Z95 * se_deputy if math.isfinite(se_deputy) else NAN
    ci_high = b + Z95 * se_deputy if math.isfinite(se_deputy) else NAN
    inside = int(ci_low > -SMALLEST and ci_high < SMALLEST)
    won = data.filter((pl.col("group") == "won") & pl.col("k").is_between(2, 4))["y"]
    base_won = float(won.mean()) if won.len() else NAN
    share = b / base_won if math.isfinite(base_won) and base_won != 0 else NAN
    lost_terms = data.filter(pl.col("group") == "lost")["dterm"].n_unique()
    return {
        "b": b,
        "se_deputy": se_deputy,
        "p": fit["p_deputy"],
        "se_town": fit["se_town"],
        "p_town": fit["p_town"],
        "ci_low": ci_low,
        "ci_high": ci_high,
        "inside_band": inside,
        "base_won": base_won,
        "effect_share": share,
        "n_rows": fit["n_rows"],
        "n_fit": fit["n_fit"],
        "n_treated": fit["n_treated"],
        "n_deputy_terms": fit["n_deputy_terms"],
        "n_lost_terms": int(lost_terms),
        "n_towns": fit["n_towns"],
    }


def power_block(contrast: dict[str, Any]) -> dict[str, Any]:
    """k1: the realised MDE from the larger of the two SEs."""
    se_deputy, se_town = contrast["se_deputy"], contrast["se_town"]
    both = math.isfinite(se_deputy) and math.isfinite(se_town)
    se = max(se_deputy, se_town) if both else NAN
    mde = mde_from_se(se) if math.isfinite(se) and se > 0 else NAN
    return {
        "se_deputy": se_deputy,
        "se_town": se_town,
        "se": se,
        "mde": mde,
        "smallest_effect": SMALLEST,
        "margin": mde / SMALLEST if math.isfinite(mde) else NAN,
    }


def reading(b: float, p: float, inside_band: int) -> str:
    """Idea 0047's fixed reading; the first that holds wins."""
    if math.isfinite(b) and math.isfinite(p):
        if b < 0 and p < P_LIMIT:
            return "consistent"
        if b > 0 and p < P_LIMIT:
            return "opposite"
    if inside_band == 1:
        return "against"
    return "undecided"


# --- Reported lines


def pix_rows(pair_years: pl.DataFrame, terms: pl.DataFrame) -> tuple[pl.DataFrame, dict[str, int]]:
    """Pix rows of t0 = 2018, won and lost, payment years 2020-2023.

    Pix paid in year t is `pix_next` of the same pair's row of year t - 1 (rows 2019-2022). A
    pair without that row, or with a null `pix_next`, is dropped and counted.
    """
    base = _linked_with_group(pair_years, terms).filter(
        (pl.col("t0") == 2018) & pl.col("group").is_in(["won", "lost"])
    )
    pairs = base.select(*KEYS, "group").unique()
    expected = pairs.join(pl.DataFrame({"src": [2019, 2020, 2021, 2022]}), how="cross")
    src = base.filter(pl.col("year").is_between(2019, 2022)).select(
        *KEYS, pl.col("year").alias("src"), "pix_next", pl.lit(True).alias("present")
    )
    merged = expected.join(src, on=[*KEYS, "src"], how="left")
    present = merged.filter(pl.col("present").fill_null(False))
    dropped_missing = merged.height - present.height
    kept = present.filter(pl.col("pix_next").is_not_null()).sort(*KEYS, "src")
    dropped_null = present.height - kept.height
    rows = kept.with_columns(
        (pl.col("src") + 1).alias("pay_year"),
        (pl.col("pix_next") > 0).cast(pl.Float64).alias("pix_any"),
        _key("t0", "deputy_id", "cd_ibge").alias("pair"),
        _key("t0", "deputy_id").alias("dterm"),
    ).with_columns(
        _key("cd_ibge", "pay_year").alias("town_year"),
        ((pl.col("group") == "lost") & (pl.col("pay_year") == 2023)).cast(pl.Float64).alias("D"),
    )
    return rows, {"dropped_missing": dropped_missing, "dropped_null": dropped_null}


def pix_block(pair_years: pl.DataFrame, terms: pl.DataFrame) -> dict[str, Any]:
    rows, dropped = pix_rows(pair_years, terms)
    won = rows.filter((pl.col("group") == "won") & (pl.col("pay_year") <= 2022))["pix_any"]
    block = fit_block(rows, "pix_any", "D")
    block.update(dropped)
    block["base_won"] = float(won.mean()) if won.len() else None
    return block


def reported_block(
    rows: pl.DataFrame, pair_years: pl.DataFrame, terms: pl.DataFrame
) -> dict[str, Any]:
    wl = _won_lost(rows)
    return {
        "not_ran": fit_block(rows.filter(pl.col("group").is_in(["won", "not_ran"])), "y", "N"),
        "reais": fit_block(wl.filter(pl.col("ln_reais").is_finite()), "ln_reais", "D"),
        "pix_2018": pix_block(pair_years, terms),
        "t0_2014": fit_block(wl.filter(pl.col("t0") == 2014), "y", "D"),
    }


# --- The gate's record


def find_gate_record(directory: Path) -> dict[str, Any] | None:
    """The gate's latest record: the `.md` with the gate header and a `.json` beside it.

    "Latest" is the largest numeric run id (the file name). Returns the parsed `.json` or None.
    """
    best: tuple[int, Path] | None = None
    if not directory.is_dir():
        return None
    for md in directory.glob("*.md"):
        if not md.stem.isdigit() or not md.with_suffix(".json").is_file():
            continue
        lines = md.read_text(encoding="utf-8").splitlines()
        if not lines or not lines[0].startswith(GATE_HEADER):
            continue
        if best is None or int(md.stem) > best[0]:
            best = (int(md.stem), md)
    if best is None:
        return None
    return json.loads(best[1].with_suffix(".json").read_text(encoding="utf-8"))


def rows_gap(rows: pl.DataFrame, record: dict[str, Any] | None) -> int | None:
    """|rows of the declared fit with k = 2 to 4 - the gate's `coverage.rows`|; null without it."""
    if record is None:
        return None
    gate_rows = (record.get("coverage") or {}).get("rows")
    if not isinstance(gate_rows, (int, float)):
        return None
    mine = _won_lost(rows).filter(pl.col("k") <= 4).height
    return int(abs(mine - gate_rows))


# --- Results


def _numbers(value: Any) -> list[Any]:
    if isinstance(value, dict):
        return [x for v in value.values() for x in _numbers(v)]
    return [value]


def _is_finite(value: Any) -> bool:
    if value is None or isinstance(value, (bool, np.bool_)):
        return False
    return isinstance(value, (int, float, np.integer, np.floating)) and math.isfinite(value)


def build_results(
    pairs: pl.DataFrame, pair_years: pl.DataFrame, record: dict[str, Any] | None
) -> dict[str, Any]:
    """Everything the run reports, from frames already restricted to the exploration half."""
    terms = classify(pairs)
    rows, dropped = main_rows(pair_years, terms)
    contrast = contrast_block(rows)
    power = power_block(contrast)
    watched = [*_numbers(contrast), *_numbers(power)]
    by_group = {g: int(n) for g, n in rows.group_by("group").len().iter_rows()}
    by_k = {str(k): int(n) for k, n in rows.group_by("k").len().sort("k").iter_rows()}
    results = {
        "design": {
            "terms": list(TERMS),
            "years": "t0 + 2 to t0 + 5",
            "treatment": "lost x (year = t0 + 5)",
        },
        "counts": {
            "rows": rows.height,
            "dropped_null": dropped,
            "by_group": by_group,
            "by_k": by_k,
        },
        "checks": {"gate_rows_gap": rows_gap(rows, record)},
        "contrast": contrast,
        "power": power,
        "smallest_effect": SMALLEST,
        "reading": reading(contrast["b"], contrast["p"], contrast["inside_band"]),
        "reported": reported_block(rows, pair_years, terms),
        "not_run": {"new_t1_bases": NOT_RUN},
        "estimates": {"finite": all(_is_finite(x) for x in watched)},
    }
    return gate0047._clean(results)


def run(
    store: Store, paths: dict[str, str], records: Path = RECORDS, run_id: str | None = None
) -> tuple[str, dict[str, Any]]:
    """Read the two files through `store`, restrict, and return (summary.md, results)."""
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
    results = build_results(pairs, pair_years, find_gate_record(records))
    return summarize(results, run_id), results


# --- Summary


def _fmt(value: float | None, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def _row(label: str, block: dict[str, Any]) -> str:
    err = f" (error: {block['error']})" if block.get("error") else ""
    return (
        f"| {label} | {_fmt(block['b'])} | {_fmt(block['se_deputy'])} | {_fmt(block['se_town'])} | "
        f"{_fmt(block['p_deputy'])} | {block['n_fit'] if block['n_fit'] is not None else 'n/a'} "
        f"of {block['n_rows']} | {block['n_treated']}{err} |"
    )


def summarize(results: dict[str, Any], run_id: str | None = None) -> str:
    run_id = run_id or os.environ.get("GITHUB_RUN_ID", "local")
    c, pw, rep = results["contrast"], results["power"], results["reported"]
    lines = [
        f"# 0047_lameduck_main, run {run_id}",
        "",
        "Main run of idea 0047 (campaign 0046, s3): national exploration half, "
        "`deputy_base_panel`. Rows are the linked pair-years of t0 = 2014 and 2018, payment years "
        "t0 + 2 to t0 + 5; `y` is any payment to the town in the year. Only b is tested.",
        "",
        "## Declared estimate",
        "",
        f"- b (lost x year t0 + 5): {_fmt(c['b'])}, 95% interval {_fmt(c['ci_low'])} to "
        f"{_fmt(c['ci_high'])} (SE by deputy-term {_fmt(c['se_deputy'])}, by town "
        f"{_fmt(c['se_town'])}); p {_fmt(c['p'])}",
        f"- share of the won base rate {_fmt(c['base_won'])}: {_fmt(c['effect_share'])}; interval "
        f"inside the band of +/-{SMALLEST} (contrast.inside_band): {c['inside_band']}",
        f"- MDE (power.mde): {_fmt(pw['mde'])} against the smallest effect worth knowing "
        f"{SMALLEST}; margin {_fmt(pw['margin'])}",
        f"- reading: {results['reading']}; all numbers finite (estimates.finite): "
        f"{results['estimates']['finite']}",
        f"- fit rows {c['n_fit']} of {c['n_rows']}, treated {c['n_treated']}, deputy-terms "
        f"{c['n_deputy_terms']} (lost {c['n_lost_terms']}), towns {c['n_towns']}",
        f"- rows against the gate's record (checks.gate_rows_gap): "
        f"{results['checks']['gate_rows_gap']}",
        "",
        "## Reported, not tested",
        "",
        "| line | b | SE deputy-term | SE town | p (deputy-term) | fit rows | treated |",
        "| --- | --- | --- | --- | --- | --- | --- |",
        _row("not ran vs won", rep["not_ran"]),
        _row("ln(1 + reais)", rep["reais"]),
        _row("Pix, t0 = 2018", rep["pix_2018"]),
        _row("t0 = 2014 only", rep["t0_2014"]),
        "",
        f"Pix: won base rate {_fmt(rep['pix_2018']['base_won'])}; dropped for a missing source "
        f"row {rep['pix_2018']['dropped_missing']}, for a null {rep['pix_2018']['dropped_null']}.",
        "",
        "## Caveats",
        "",
        "- A deputy re-elected at t1 with no exploration-half town where she had 5% of the vote is "
        "read as lost (the gate's counts bound it), which pulls b toward zero.",
        "- A drop could also come from lost pull in the ministries after 1 February of t0 + 5 "
        "rather than from the towns chosen when writing; the Pix line (town fixed when written) "
        "is the closest read of the choice.",
        "- Only b is tested; the other lines are reported.",
        "- Nothing on the exploration half is a finding.",
        f"- Not run: {NOT_RUN}",
    ]
    return "\n".join(lines)


# --- Entry point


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
