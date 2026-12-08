"""The mayor-eligibility main run: do deputies pay base towns more when the mayor can run again?

Idea 0042 (`research/ideas/0042-money-for-mayors-who-can-run.md`, "Claim", "Prediction", "Design"
and the kill criteria k3 to k5), campaign `research/campaigns/0040-mayors-who-can-run/campaign.md`,
step s3; its run is step s4. Decisions 0001, 0007 and 0011: the national exploration half only,
every frame restricted right after it is read. Data contracts: `data/contracts/deputy_base_panel.md`
and `data/contracts/mayor_incumbency_panel.md`.

On the linked pair-years of 2017-2024 it fits `paid_now_any ~ D + P | pm + dyear` (linear
probability, pyfixest): `D` is an eligible mayor in a municipal election year, `P` an eligible mayor
in the first year of the term (the placebo). Each fit is done twice, clustered by deputy and by town
(CRV1); `se_used` is the larger SE. The gate's script (`explore/0042_mayor_gate.py`) is loaded as it
is, never copied, so the fit rows, `D` and `P` are the gate's. Nothing here is a finding.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import re
import sys
import tempfile
import warnings
from pathlib import Path
from typing import Any

import polars as pl

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.power import z_multiplier
from terrain.storage import GCSStore, Store

REPO = Path(__file__).resolve().parents[1]
MANIFESTS = REPO / "data" / "manifests" / "build"


def _load(name: str, file: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, REPO / "explore" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


gate0042 = _load("gate0042", "0042_mayor_gate.py")

winners = gate0042.winners
fit_rows = gate0042.fit_rows
_clean = gate0042._clean
MAYOR_TERMS = gate0042.MAYOR_TERMS

# The only columns read from each file; no `amend_after_*`, `*_next` (of the mayor files), `margin`,
# mention, speech or vote column.
PAIR_COLUMNS = [
    "t0",
    "deputy_id",
    "cd_ibge",
    "year",
    "author_linked",
    "paid_now_any",
    "paid_now",
    "pix_next",
]
MAYOR_COLUMNS = ["cd_ibge", "election", "win", "finalist_eligible", "population_e"]
Z = z_multiplier()  # 2.8016 (decision 0007)
Z95 = 1.959964
WORTH_KNOWING = 0.25  # the smallest effect worth knowing, as a share of the base rate
PLACEBO_SHARE = 0.25  # idea 0042's k4: a positive placebo share at least this large ...
PLACEBO_P = 0.05  # ... with a two-sided p below this fails
GENERAL_YEARS = (2018, 2022)  # the deputy's own election
PIX_FIRST_YEAR = 2020  # special transfers were first paid in 2020
TIED_LAST_YEAR = 2022
NAN = float("nan")
PAIR = ["t0", "deputy_id", "cd_ibge"]
PM = ["t0", "deputy_id", "cd_ibge", "mterm"]
CELL = ["deputy_id", "cd_ibge", "mterm"]
FINITE_FIELDS = (
    ("main", "b_d"),
    ("main", "b_p"),
    ("main", "b_d_se_deputy"),
    ("main", "b_d_se_town"),
    ("main", "b_d_p"),
    ("main", "b_p_se_deputy"),
    ("main", "b_p_se_town"),
    ("main", "b_p_p"),
    ("power", "mde_share"),
    ("main", "ci_high_share"),
    ("placebo", "fail"),
)
MAIN_TERMS = {"d": "D", "p": "P"}


# --- Rows


def mayor_population(win_frames: dict[int, pl.DataFrame]) -> pl.DataFrame:
    """`cd_ibge`, `mterm`, `population_e` of each town's winner row (one row per town and term)."""
    parts = [
        df.filter(pl.col("win").fill_null(False)).select(
            pl.col("cd_ibge").cast(pl.Utf8),
            pl.lit(term).alias("mterm"),
            pl.col("population_e").cast(pl.Float64),
        )
        for term, df in win_frames.items()
    ]
    return pl.concat(parts)


def _key(columns: list[str]) -> pl.Expr:
    return pl.concat_str([pl.col(c).cast(pl.Utf8) for c in columns], separator="|")


def prepare(rows: pl.DataFrame, population: pl.DataFrame) -> pl.DataFrame:
    """Add `y`, the fixed-effect ids, the split treatment terms and `population_e` to F."""
    year = pl.col("year")
    elig = pl.col("elig")
    return rows.join(population, on=["cd_ibge", "mterm"], how="left").with_columns(
        pl.col("paid_now_any").cast(pl.Float64).alias("y"),
        _key(PM).alias("pm"),
        _key(CELL).alias("cell"),
        _key(["deputy_id", "year"]).alias("dyear"),
        (elig & (year == 2020)).cast(pl.Float64).alias("D2020"),
        (elig & (year == 2024)).cast(pl.Float64).alias("D2024"),
        (elig & year.is_in(GENERAL_YEARS)).cast(pl.Float64).alias("G"),
    )


def pix_rows(rows: pl.DataFrame) -> tuple[pl.DataFrame, int, int]:
    """The `pix_tied` rows: F in 2017-2022 with `pix_now`, `tied_now` and the three outcomes.

    `pix_now` is 0 for 2017-2019 and, for 2020-2022, the `pix_next` of the same pair's row of the
    year before (in F). Rows with `pix_now` or `paid_now` null are dropped and counted.
    Returns (rows, rows before the drop, rows dropped).
    """
    prev = rows.select(*PAIR, (pl.col("year") + 1).alias("year"), pl.col("pix_next").alias("pix_p"))
    sub = rows.filter(pl.col("year").is_between(2017, TIED_LAST_YEAR)).join(
        prev, on=[*PAIR, "year"], how="left"
    )
    sub = sub.with_columns(
        pl.when(pl.col("year") < PIX_FIRST_YEAR)
        .then(0.0)
        .otherwise(pl.col("pix_p").cast(pl.Float64))
        .alias("pix_now")
    )
    total = sub.height
    kept = sub.filter(pl.col("pix_now").is_not_null() & pl.col("paid_now").is_not_null())
    kept = kept.with_columns(
        (pl.col("paid_now").cast(pl.Float64) - pl.col("pix_now")).alias("tied_now")
    ).with_columns(
        (pl.col("pix_now") > 0).cast(pl.Float64).alias("pix_any"),
        (pl.col("tied_now") > 0).cast(pl.Float64).alias("tied_any"),
    )
    kept = kept.with_columns((pl.col("pix_any") - pl.col("tied_any")).alias("diff_any"))
    return kept, total, total - kept.height


# --- Fits


def _normal_p(b: float, se: float) -> float:
    if not (math.isfinite(b) and math.isfinite(se)) or se <= 0:
        return NAN
    return math.erfc(abs(b / se) / math.sqrt(2))


def _div(a: float, b: float) -> float:
    return a / b if math.isfinite(a) and math.isfinite(b) and b != 0 else NAN


def _feols(rows: pl.DataFrame, formula: str, cluster: str) -> Any:
    import pyfixest as pf

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return pf.feols(formula, data=rows, vcov={"CRV1": cluster})


def counts(rows: pl.DataFrame, terms: dict[str, str], cells: str) -> dict[str, Any]:
    """Rows, cells, deputies, towns, rows per treatment term and clusters of a fit (note N016)."""
    out: dict[str, Any] = {
        "n": rows.height,
        "n_cells": rows[cells].n_unique() if rows.height else 0,
        "n_deputies": rows["deputy_id"].n_unique() if rows.height else 0,
        "n_towns": rows["cd_ibge"].n_unique() if rows.height else 0,
    }
    for name, column in terms.items():
        out[f"n_{name}"] = int(rows.filter(pl.col(column) == 1.0).height)
    out["n_clusters_deputy"] = out["n_deputies"]
    out["n_clusters_town"] = out["n_towns"]
    return out


def fit_twice(
    rows: pl.DataFrame, y: str, terms: dict[str, str], cells: str = "pm"
) -> dict[str, Any]:
    """Fit `y ~ <terms> | <cells> + dyear` clustered by deputy and by town; the larger SE is used.

    For each name: `b_<name>`, `_se_deputy`, `_se_town`, `_se_used` (the larger) and `_p` (normal,
    from `se_used`). The counts are written before the fit. A fit that fails, or a term it drops,
    gives NaN; `error` holds the exception type only.
    """
    rows = rows.drop_nulls([y, *terms.values()])
    out: dict[str, Any] = {**counts(rows, terms, cells), "n_fit": None, "error": None}
    for name in terms:
        for suffix in ("", "_se_deputy", "_se_town", "_se_used", "_p"):
            out[f"b_{name}{suffix}"] = NAN
    try:
        formula = f"{y} ~ {' + '.join(terms.values())} | {cells} + dyear"
        by_deputy = _feols(rows, formula, "deputy_id")
        by_town = _feols(rows, formula, "cd_ibge")
        out["n_fit"] = int(by_deputy._N)
        for name, column in terms.items():
            if column not in by_deputy.coef().index:
                continue
            b = float(by_deputy.coef()[column])
            se_deputy = float(by_deputy.se()[column])
            se_town = float(by_town.se()[column])
            both = math.isfinite(se_deputy) and math.isfinite(se_town)
            se_used = max(se_deputy, se_town) if both else NAN
            out.update(
                {
                    f"b_{name}": b,
                    f"b_{name}_se_deputy": se_deputy,
                    f"b_{name}_se_town": se_town,
                    f"b_{name}_se_used": se_used,
                    f"b_{name}_p": _normal_p(b, se_used),
                }
            )
    except Exception as exc:  # a failed fit writes nulls; the type only, never a value
        out["error"] = type(exc).__name__
    return out


# --- Blocks


def main_blocks(rows: pl.DataFrame) -> tuple[dict, dict, dict]:
    """The `main`, `power` and `placebo` blocks from the primary fit on F."""
    main = fit_twice(rows, "y", MAIN_TERMS)
    base = float(rows["y"].mean()) if rows.height else NAN
    main["base"] = base
    main["n_rows_f"] = rows.height
    b_d, se_d = main["b_d"], main["b_d_se_used"]
    main["effect_share"] = _div(b_d, base)
    main["ci_low_share"] = _div(b_d - Z95 * se_d, base)
    main["ci_high_share"] = _div(b_d + Z95 * se_d, base)
    power = {"z": Z, "mde_share": _div(Z * se_d, base), "worth_knowing": WORTH_KNOWING}
    share = _div(main["b_p"], base)
    p = main["b_p_p"]
    if math.isfinite(share) and math.isfinite(p):
        fail: int | None = int(share >= PLACEBO_SHARE and p < PLACEBO_P)
    else:
        fail = None
    placebo = {
        "b": main["b_p"],
        "se_used": main["b_p_se_used"],
        "p": p,
        "share": share,
        "fail": fail,
    }
    return main, power, placebo


def by_election_block(rows: pl.DataFrame) -> dict[str, Any]:
    return fit_twice(rows, "y", {"d2020": "D2020", "d2024": "D2024", "p": "P"})


def pix_tied_block(rows: pl.DataFrame) -> dict[str, Any]:
    sub, total, dropped = pix_rows(rows)
    return {
        "rows_2017_2022": total,
        "rows_dropped": dropped,
        "pix": fit_twice(sub, "pix_any", MAIN_TERMS),
        "tied": fit_twice(sub, "tied_any", MAIN_TERMS),
        "diff": fit_twice(sub, "diff_any", MAIN_TERMS),
    }


def per_capita_block(rows: pl.DataFrame) -> dict[str, Any]:
    sub = rows.filter(pl.col("population_e") > 0).with_columns(
        (pl.col("paid_now").cast(pl.Float64) / pl.col("population_e")).alias("pc")
    )
    out = fit_twice(sub, "pc", MAIN_TERMS)
    valid = sub["pc"].drop_nulls()
    out["mean_y"] = float(valid.mean()) if valid.len() else NAN
    return out


def general_election_block(rows: pl.DataFrame) -> dict[str, Any]:
    out = fit_twice(rows, "y", {"d": "D", "p": "P", "g": "G"}, cells="cell")
    if rows.height:
        # Rows of F in a (deputy, town, term) cell that spans two t0 values (a four-year cell).
        spans = rows.with_columns(pl.col("t0").n_unique().over("cell").alias("k"))
        out["rows_four_year_cells"] = int(spans.filter(pl.col("k") > 1).height)
    else:
        out["rows_four_year_cells"] = 0
    return out


def by_year_block(rows: pl.DataFrame) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for year in range(2017, 2025):
        sub = rows.filter(pl.col("year") == year)
        out[str(year)] = {
            "rows": sub.height,
            "n_d": int(sub.filter(pl.col("D") == 1.0).height),
            "n_p": int(sub.filter(pl.col("P") == 1.0).height),
        }
    return out


def _finite(value: Any) -> bool:
    if value is None or isinstance(value, bool):
        return False
    return isinstance(value, (int, float)) and math.isfinite(value)


def build_results(pair_years: pl.DataFrame, win_frames: dict[int, pl.DataFrame]) -> dict[str, Any]:
    """Everything the step reports, from frames already restricted to the exploration half."""
    rows, _ = fit_rows(pair_years, win_frames)
    rows = prepare(rows, mayor_population(win_frames))
    main, power, placebo = main_blocks(rows)
    results: dict[str, Any] = {
        "main": main,
        "power": power,
        "placebo": placebo,
        "by_election": by_election_block(rows),
        "pix_tied": pix_tied_block(rows),
        "per_capita": per_capita_block(rows),
        "general_election": general_election_block(rows),
        "by_year": by_year_block(rows),
    }
    results["estimates"] = {
        "finite": all(_finite(results[block][field]) for block, field in FINITE_FIELDS)
    }
    return _clean(results)


def run(store: Store, paths: dict[str, str]) -> tuple[str, dict[str, Any]]:
    """Read the three files through `store`, restrict, and return (summary.md, results).

    `paths` has `pair_years`, `panel_2016` and `panel_2020`.
    """
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:
        local = Path(tmp) / "pair_years.parquet"
        store.download(paths["pair_years"], local)
        pair_years = restrict(pl.read_parquet(local, columns=PAIR_COLUMNS), half, "cd_ibge")
        local.unlink()
        win_frames: dict[int, pl.DataFrame] = {}
        for term in MAYOR_TERMS:
            local = Path(tmp) / f"panel_{term}.parquet"
            store.download(paths[f"panel_{term}"], local)
            frame = pl.read_parquet(local, columns=MAYOR_COLUMNS)
            win_frames[term] = restrict(frame, half, "cd_ibge")
            local.unlink()
    results = build_results(pair_years, win_frames)
    return summarize(results), results


# --- Summary


def _fmt(value: float | None, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def _line(label: str, block: dict[str, Any], name: str) -> str:
    return (
        f"- {label}: b {_fmt(block[f'b_{name}'])} (se by deputy "
        f"{_fmt(block[f'b_{name}_se_deputy'])}, by town {_fmt(block[f'b_{name}_se_town'])}, "
        f"used {_fmt(block[f'b_{name}_se_used'])}), p {_fmt(block[f'b_{name}_p'])}; "
        f"n {block['n']}, cells {block['n_cells']}"
        + (f", error {block['error']}" if block.get("error") else "")
    )


def summarize(results: dict[str, Any]) -> str:
    m, pw, pl_, est = results["main"], results["power"], results["placebo"], results["estimates"]
    pix = results["pix_tied"]
    gen = results["general_election"]
    lines = [
        "Main run of idea 0042 (campaign 0040, s3): national exploration half, `deputy_base_panel` "
        "and `mayor_incumbency_panel`. Exploration half only; not a finding until the "
        "confirmation half.",
        "",
        "## Election-year term (eligible mayor x municipal election year)",
        "",
        f"- base rate of `paid_now_any` over {m['n']} fit rows: {_fmt(m['base'])}",
        _line("D", m, "d"),
        f"- as a share of the base rate: effect {_fmt(m['effect_share'])}, 95% interval "
        f"{_fmt(m['ci_low_share'])} to {_fmt(m['ci_high_share'])}; the smallest effect worth "
        f"knowing is {WORTH_KNOWING:.0%} of it",
        f"- MDE share (power.mde_share): {_fmt(pw['mde_share'])}",
        f"- cells {m['n_cells']}, deputies {m['n_deputies']}, towns {m['n_towns']}, "
        f"rows with D = 1: {m['n_d']}, with P = 1: {m['n_p']}",
        "",
        "## Placebo (eligible mayor x first year of the term, one-sided)",
        "",
        _line("P", m, "p"),
        f"- share of the base rate {_fmt(pl_['share'])}; fail (share >= {PLACEBO_SHARE} and "
        f"p < {PLACEBO_P}): {pl_['fail']}. A negative term gives 0: it is reported, not a kill.",
        "",
        "## Reported only (no rule reads them)",
        "",
        "By election:",
        _line("D 2020 (pandemic)", results["by_election"], "d2020"),
        _line("D 2024", results["by_election"], "d2024"),
        "",
        f"Pix and tied money in the year, 2017-2022 ({pix['rows_dropped']} of "
        f"{pix['rows_2017_2022']} rows dropped for a missing Pix amount):",
        _line("D, Pix", pix["pix"], "d"),
        _line("D, tied", pix["tied"], "d"),
        _line("D, Pix minus tied", pix["diff"], "d"),
        "",
        "Reais per inhabitant:",
        _line("D", results["per_capita"], "d"),
        f"- mean per inhabitant over these rows: {_fmt(results['per_capita']['mean_y'])}",
        "",
        f"General-election years (four-year cells: {gen['rows_four_year_cells']}):",
        _line("D", gen, "d"),
        _line("P", gen, "p"),
        _line("G", gen, "g"),
        "",
        "Rows by year:",
        "",
        "| year | rows | D = 1 | P = 1 |",
        "| --- | --- | --- | --- |",
    ]
    for year, v in results["by_year"].items():
        lines.append(f"| {year} | {v['rows']} | {v['n_d']} | {v['n_p']} |")
    lines += [
        "",
        f"All primary numbers finite (estimates.finite): {est['finite']}.",
        "",
        "## Caveats",
        "",
        "- Exploration half only: not a finding until the confirmation half.",
        "- The estimate is an equilibrium flow. A first-term mayor may ask for more in the "
        "election year, so it cannot say whose initiative the money is.",
        "- In the primary model the placebo year is read against the general-election year of its "
        "two-year cell (2018 or 2022). The `general_election` rows show whether a placebo term "
        "reflects the first year or the deputy's own election.",
        "- The co-partisan split is declared in the idea and not run here.",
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
    paths = {"pair_years": _paths("deputy_base_panel", r"(^|/)pair_years\.parquet$")}
    for term in MAYOR_TERMS:
        paths[f"panel_{term}"] = _paths("mayor_incumbency_panel", rf"(^|/)panel_{term}\.parquet$")
    summary, results = run(store, paths)
    write_results(args.out_dir, summary, results)


if __name__ == "__main__":
    main()
