"""The audit-memory main run: do towns CGU drew for an audit get less of their money as Pix?

Idea 0052 (`research/ideas/0052-audit-memory.md`, "Design"). Decisions 0001, 0007 and 0011: the
national exploration half only, every frame with a `cd_ibge` restricted right after it is read.
Data contracts: `data/contracts/audit_lottery_towns.md` (who was drawn in CGU's draws 001-040),
`data/contracts/town_individual_amendments.md` (the payments) and, for the 2019 population only,
`data/contracts/function_spending_panel.md`. Only files under `data/derived/` are read.

The two gate scripts are loaded as they are, never copied: the eligibility rule and its constants
come from `explore/0052_lottery_gate.py`, the Pix share and the population classes from
`explore/0052_pixshare_gate.py`.

Sample: eligible towns (the gate's rule, an ASSUMPTION) with individual-amendment money paid to
the town government in 2020-2024. Outcome: the town's Pix share. Treatment: `drawn` = 1 if the
town appears in any draw 001-040.

DECLARED ESTIMATE, the only one tested: b on `drawn` in OLS of the share on `drawn` with fixed
effects for state x 2019 population class, HC1 standard errors (pyfixest: the factor is
N / (N - k), k = 1 + the number of cells; a test checks it by hand), a normal 95% interval and
p. A cell with only drawn or only never-drawn towns contributes nothing: its towns are dropped
and counted.

The bar is 0.04 in absolute value, set before the run; the sign is not predicted here. Reading
(R-READ): "supports" if the whole interval is outside [-0.04, 0.04] on one side, "against" if
the whole interval is inside (-0.04, 0.04), "undecided" otherwise. The realised MDE (2.8016 x
SE, decision 0007) is reported only. Every other line is reported, not tested. Nothing here is a
finding.
"""

from __future__ import annotations

import argparse
import importlib.util
import math
import os
import sys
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


def _load(name: str, file: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, REPO / "explore" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


lottery = _load("lottery0052", "0052_lottery_gate.py")
pixshare = _load("pixshare0052", "0052_pixshare_gate.py")

# The eligibility rule and the treatment, from part 1 of the gate (never restated here).
ELIGIBLE = lottery.ELIGIBLE
ELIGIBLE_POP_MAX = lottery.ELIGIBLE_POP_MAX
ELIGIBLE_EXCLUDES_CAPITALS = lottery.ELIGIBLE_EXCLUDES_CAPITALS
DRAWS = lottery.DRAWS
POP_YEAR = lottery.POP_YEAR
TOWN_COLUMNS = lottery.TOWN_COLUMNS
with_eligibility = lottery.with_eligibility
split_counts = lottery.split_counts
check_derived = lottery.check_derived
_paths = lottery._paths
_clean = lottery._clean
# The outcome and the population classes, from part 2 of the gate.
YEARS = pixshare.YEARS
town_sums = pixshare.town_sums
pop_class = pixshare.pop_class
PANEL_COLUMNS = pixshare.PANEL_COLUMNS

BAR = lottery.BAR  # 0.04: the smallest effect worth knowing, in share points (idea 0052)
PRE_YEARS = range(2015, 2020)  # before Pix existed
EARLY_MAX = 20  # draws 001-020 are "early", 021-040 "late"
RI_PERMUTATIONS = 2000
RI_SEED = 52
Z95 = 1.959964
NAN = float("nan")
CELL = "cell"  # state x population class
STATE = "uf"
FIT_NUMBERS = ("b", "se", "p")


class MainError(Exception):
    """The declared fit cannot be done. The message holds counts only."""


# --- Reading (each frame restricted to the exploration half before anything else)


def read_towns(path: Path, half: frozenset[str]) -> pl.DataFrame:
    """`audit_lottery_towns`' towns.parquet (`TOWN_COLUMNS`), exploration half only."""
    frame = pl.read_parquet(path, columns=TOWN_COLUMNS).with_columns(
        pl.col("cd_ibge").cast(pl.Utf8), pl.col("uf").cast(pl.Utf8)
    )
    return restrict(frame, half).sort("cd_ibge")


def read_panel(path: Path, half: frozenset[str]) -> pl.DataFrame:
    """`town_individual_amendments`' town x year rows (`PANEL_COLUMNS`), exploration half only."""
    frame = pl.read_parquet(path, columns=PANEL_COLUMNS).with_columns(
        pl.col("cd_ibge").cast(pl.Utf8), pl.col("year").cast(pl.Int64)
    )
    return restrict(frame, half)


def read_population(path: Path, half: frozenset[str]) -> pl.DataFrame:
    """The towns' population of `POP_YEAR` (no spending column is read), exploration half only."""
    frame = (
        pl.scan_parquet(path)
        .select(lottery.POPULATION_COLUMNS)
        .filter(pl.col("year").cast(pl.Int64) == POP_YEAR)
        .collect()
        .select(pl.col("cd_ibge").cast(pl.Utf8).str.zfill(7), pl.col("population").cast(pl.Int64))
    )
    return restrict(frame, half).unique(subset="cd_ibge", keep="first")


# --- The town table


def _ln1p(name: str) -> pl.Expr:
    return (pl.col(name) / pl.col("population")).log1p()


def town_table(towns: pl.DataFrame, population: pl.DataFrame, panel: pl.DataFrame) -> pl.DataFrame:
    """One row per ELIGIBLE exploration town, sorted by `cd_ibge`, with everything a fit reads.

    `share` (town government) and `share_all` (every recipient in the town) are the gate's
    `town_sums`, null where the town has no money in 2020-2024. `share_<year>` is the same share
    from the payments of one year. Reais per inhabitant use the `POP_YEAR` population.
    """
    eligible = with_eligibility(towns, population).filter(pl.col("eligible")).sort("cd_ibge")
    keys = eligible.select("cd_ibge")
    gov = town_sums(panel, keys, "gov").select("cd_ibge", "share", "pix", "other")
    everyone = town_sums(panel, keys, "all").select("cd_ibge", pl.col("share").alias("share_all"))
    pre = (
        panel.filter(pl.col("year").is_between(PRE_YEARS[0], PRE_YEARS[-1]))
        .group_by("cd_ibge")
        .agg((pl.col("gov_pix") + pl.col("gov_other")).sum().alias("pre"))
    )
    table = (
        eligible.join(gov, on="cd_ibge", how="left")
        .join(everyone, on="cd_ibge", how="left")
        .join(pre, on="cd_ibge", how="left")
        .with_columns(pl.col("pre").fill_null(0.0).clip(lower_bound=0.0))
    )
    for year in YEARS:
        one = town_sums(panel.filter(pl.col("year") == year), keys, "gov")
        table = table.join(
            one.select("cd_ibge", pl.col("share").alias(f"share_{year}")), on="cd_ibge", how="left"
        )
    if table.height != eligible.height or table["cd_ibge"].n_unique() != table.height:
        raise MainError(f"{table.height} rows for {eligible['cd_ibge'].n_unique()} eligible towns")
    classes = [pop_class(p) for p in table["population"].to_list()]
    first = pl.col("first_draw")
    return (
        table.with_columns(
            pl.Series("pop_class", classes, dtype=pl.Utf8),
            pl.col("drawn").cast(pl.Float64).alias("d"),
            (pl.col("n_draws") == 1).cast(pl.Float64).alias("once"),
            (pl.col("n_draws") >= 2).cast(pl.Float64).alias("twice_plus"),
            (pl.col("drawn") & (first <= EARLY_MAX))
            .fill_null(False)
            .cast(pl.Float64)
            .alias("early"),
            (pl.col("drawn") & (first > EARLY_MAX)).fill_null(False).cast(pl.Float64).alias("late"),
            pl.col("share").is_not_null().cast(pl.Float64).alias("has_share"),
            pl.col("population").cast(pl.Float64).log().alias("ln_pop"),
            _ln1p("pre").alias("ln_pre_pc"),
            _ln1p("pix").alias("ln_pix_pc"),
            _ln1p("other").alias("ln_other_pc"),
        )
        .with_columns(pl.concat_str(["uf", "pop_class"], separator="|").alias(CELL))
        .sort("cd_ibge")
    )


# --- Fits


def _normal_p(b: float, se: float) -> float:
    if not (math.isfinite(b) and math.isfinite(se)) or se <= 0:
        return NAN
    return math.erfc(abs(b / se) / math.sqrt(2))


def _feols(rows: pl.DataFrame, formula: str) -> Any:
    import pyfixest as pf

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return pf.feols(formula, data=rows, vcov="HC1")


def two_kind(rows: pl.DataFrame, cell: str) -> tuple[pl.DataFrame, int, int]:
    """Keep the cells with both a drawn and a never-drawn town.

    Returns the rows kept, the towns dropped and the cells dropped.
    """
    n_drawn = pl.col("d").sum().over(cell)
    n_all = pl.len().over(cell)
    kept = rows.filter((n_drawn > 0) & (n_drawn < n_all))
    cells = rows[cell].n_unique() - kept[cell].n_unique() if rows.height else 0
    return kept, rows.height - kept.height, int(cells)


def fit_block(
    table: pl.DataFrame,
    dep: str,
    terms: tuple[str, ...] = ("d",),
    cell: str = CELL,
    *,
    strict: bool = False,
) -> dict[str, Any]:
    """Fit `dep ~ terms | cell` with HC1 errors on the towns where `dep` is known.

    Single-kind cells are dropped first and counted. The counts are written before the fit. One
    term gives `b`, `se`, `p`; several give `terms: {name: {b, se, p, n}}` (`n` = towns with the
    dummy on). A fit that cannot be done raises `MainError` if `strict`; otherwise the numbers
    are null and `error` holds the exception type.
    """
    known = table.filter(pl.col(dep).is_not_null() & pl.col(dep).is_finite())
    rows, dropped, cells_dropped = two_kind(known, cell)
    rows = rows.select(pl.col(dep).alias("y"), *terms, pl.col(cell).alias("fe"))
    n_drawn = int((rows[terms[0]] == 1.0).sum()) if len(terms) == 1 else None
    block: dict[str, Any] = {
        "n_known": known.height,
        "n_fit": rows.height,
        "n_cells": int(rows["fe"].n_unique()) if rows.height else 0,
        "dropped_single_kind": dropped,
        "cells_dropped": cells_dropped,
    }
    if n_drawn is not None:
        block |= {"n_drawn": n_drawn, "n_never": rows.height - n_drawn}
    numbers: dict[str, dict[str, Any]] = {}
    try:
        if rows.height == 0:
            raise MainError(f"{dep}: no cell holds both kinds ({known.height} towns)")
        fit = _feols(rows, f"y ~ {' + '.join(terms)} | fe")
        if int(fit._N) != rows.height:
            raise MainError(f"{dep}: the fit used {int(fit._N)} of {rows.height} towns")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            coef, ses = fit.coef(), fit.se()
        for term in terms:
            if term not in coef.index:
                raise MainError(f"{dep}: {term} was dropped")
            b, se = float(coef[term]), float(ses[term])
            se = se if math.isfinite(se) and se > 0 else NAN
            numbers[term] = {"b": b, "se": se, "p": _normal_p(b, se)}
    except Exception as exc:  # the type only, never a value
        if strict:
            if isinstance(exc, MainError):
                raise
            raise MainError(f"{dep}: the fit failed ({type(exc).__name__})") from None
        numbers = {term: dict.fromkeys(FIT_NUMBERS) for term in terms}
        block["error"] = type(exc).__name__
    if len(terms) == 1:
        return block | numbers[terms[0]]
    for term in terms:
        numbers[term]["n"] = int((rows[term] == 1.0).sum())
    return block | {"terms": numbers}


def reading(ci_low: float, ci_high: float, bar: float = BAR) -> str:
    """R-READ, two-sided: the whole 95% interval against the band of +/- `bar`."""
    if not (math.isfinite(ci_low) and math.isfinite(ci_high)):
        return "undecided"
    if ci_low > bar or ci_high < -bar:
        return "supports"
    if ci_low > -bar and ci_high < bar:
        return "against"
    return "undecided"


def contrast_block(sample: pl.DataFrame) -> dict[str, Any]:
    """The declared estimate: `share ~ drawn | state x population class`, HC1."""
    fit = fit_block(sample, "share", strict=True)
    b, se = fit["b"], fit["se"]
    ci_low = b - Z95 * se if math.isfinite(se) else NAN
    ci_high = b + Z95 * se if math.isfinite(se) else NAN
    kept, _, _ = two_kind(sample, CELL)
    never = kept.filter(pl.col("d") == 0.0)["share"]
    base = float(never.mean()) if never.len() else NAN
    side = None
    if math.isfinite(ci_low) and math.isfinite(ci_high):
        side = "negative" if ci_high < 0 else "positive" if ci_low > 0 else "spans_zero"
    return {
        **fit,
        "ci_low": ci_low,
        "ci_high": ci_high,
        "side": side,
        "mean_never": base,
        "effect_share": b / base if math.isfinite(base) and base != 0 else NAN,
    }


def power_block(se: float) -> dict[str, Any]:
    """Reported only (R-READ: no kill rule on power in a main run)."""
    mde = mde_from_se(se) if math.isfinite(se) and se > 0 else NAN
    return {"se": se, "mde": mde, "bar": BAR, "margin": mde / BAR if math.isfinite(mde) else NAN}


def randomisation_p(
    sample: pl.DataFrame, permutations: int = RI_PERMUTATIONS, seed: int = RI_SEED
) -> dict[str, Any]:
    """Randomisation-inference p of b: `drawn` permuted within state x population class cells.

    The statistic is the same b (the within-cell slope). p = (1 + permuted |b| at least the
    real |b|) / (1 + permutations). Rows are sorted by cell and town first, so the same towns
    always give the same p.
    """
    kept, _, _ = two_kind(sample.filter(pl.col("share").is_not_null()), CELL)
    rows = kept.sort(CELL, "cd_ibge")
    out: dict[str, Any] = {"permutations": permutations, "seed": seed, "n": rows.height}
    out |= {"b": None, "p": None, "n_extreme": None}
    if rows.height == 0:
        return out
    codes = rows[CELL].rle_id().to_numpy().astype(np.int64)
    y = rows["share"].to_numpy().astype(float)
    d = rows["d"].to_numpy().astype(float)
    counts = np.bincount(codes)

    def within(v: np.ndarray) -> np.ndarray:
        return v - (np.bincount(codes, weights=v) / counts)[codes]

    y_w, d_w = within(y), within(d)
    denom = float(d_w @ d_w)  # the same in every permutation: cell counts of drawn are kept
    if denom <= 0:
        return out
    real = float(d_w @ y_w) / denom
    rng = np.random.default_rng(seed)
    extreme = 0
    for _ in range(permutations):
        order = np.lexsort((rng.random(d.size), codes))  # a random order inside each cell
        permuted = float(d[order] @ y_w) / denom  # y_w has mean 0 by cell: d needs no demeaning
        extreme += abs(permuted) >= abs(real) - 1e-12
    return out | {"b": real, "p": (1 + extreme) / (1 + permutations), "n_extreme": int(extreme)}


def reported_block(table: pl.DataFrame, sample: pl.DataFrame) -> dict[str, Any]:
    """Every line that is reported and not tested."""
    return {
        "ln_population": fit_block(sample, "ln_pop", cell=STATE),
        "ln_population_all_eligible": fit_block(table, "ln_pop", cell=STATE),
        "has_share": fit_block(table, "has_share"),
        "pre_pix_reais_pc": fit_block(sample, "ln_pre_pc"),
        "share_all_recipients": fit_block(table, "share_all"),
        "pix_reais_pc": fit_block(sample, "ln_pix_pc"),
        "other_reais_pc": fit_block(sample, "ln_other_pc"),
        "dose": fit_block(sample, "share", ("once", "twice_plus")),
        "timing": fit_block(sample, "share", ("early", "late")),
        "by_year": {str(y): fit_block(table, f"share_{y}") for y in YEARS},
        "no_other_edition": fit_block(sample.filter(~pl.col("in_other_edition")), "share"),
        "randomisation": randomisation_p(sample),
    }


# --- Results


def _is_finite(value: Any) -> bool:
    if value is None or isinstance(value, (bool, np.bool_)):
        return False
    return isinstance(value, (int, float, np.integer, np.floating)) and math.isfinite(value)


def rows_check(
    towns: pl.DataFrame, population: pl.DataFrame, sample: pl.DataFrame, contrast: dict[str, Any]
) -> dict[str, int]:
    """The towns of the declared fit against part 1's count, restricted to towns with a share.

    The count is made again with the gate's own functions (`coverage.drawn` + `coverage.never`
    over the eligible towns that have a share). `rows_gap` = |fit towns + towns dropped in
    single-kind cells - that count|: 0 when they agree.
    """
    with_share = sample.select("cd_ibge")
    eligible = with_eligibility(towns, population).filter(pl.col("eligible"))
    counts = split_counts(eligible.join(with_share, on="cd_ibge", how="semi"))
    gate_count = counts["drawn"] + counts["never"]
    gap = abs(contrast["n_fit"] + contrast["dropped_single_kind"] - gate_count)
    return {"rows_gap": int(gap), "rows_consistent": int(gap == 0), "gate_count": int(gate_count)}


def build_results(
    towns: pl.DataFrame, population: pl.DataFrame, panel: pl.DataFrame
) -> dict[str, Any]:
    """Everything the run reports, from frames already restricted to the exploration half."""
    table = town_table(towns, population, panel)
    sample = table.filter(pl.col("share").is_not_null())
    contrast = contrast_block(sample)
    power = power_block(contrast["se"])
    watched = [contrast[k] for k in ("b", "se", "p", "ci_low", "ci_high")]
    watched += [power["mde"], power["margin"]]
    eligible, shared = split_counts(table), split_counts(sample)
    counts = {
        "towns": towns.height,
        "eligible": table.height,
        "eligible_drawn": eligible["drawn"],
        "eligible_never": eligible["never"],
        "with_share": sample.height,
        "with_share_drawn": shared["drawn"],
        "with_share_never": shared["never"],
        "no_share_drawn": eligible["drawn"] - shared["drawn"],
        "no_share_never": eligible["never"] - shared["never"],
        "fit": contrast["n_fit"],
        "dropped_single_kind": contrast["dropped_single_kind"],
        "drawn_in_other_edition": int(sample.filter(pl.col("drawn"))["in_other_edition"].sum()),
        "never_in_other_edition": int(sample.filter(~pl.col("drawn"))["in_other_edition"].sum()),
    }
    results = {
        "design": {
            "draws": list(DRAWS),
            "treatment": "drawn at least once in CGU's draws 001-040",
            "outcome": "Pix share of individual-amendment reais paid to the town government",
            "years": [YEARS[0], YEARS[-1]],
            "fixed_effects": "state x population class",
            "population_year": POP_YEAR,
            "errors": "HC1",
            "two_sided": True,
            "eligibility": ELIGIBLE,
            "eligibility_is_assumption": True,
        },
        "counts": counts,
        "checks": rows_check(towns, population, sample, contrast),
        "contrast": contrast,
        "power": power,
        "bar": BAR,
        "reading": reading(contrast["ci_low"], contrast["ci_high"]),
        "reported": reported_block(table, sample),
        "estimates": {"finite": all(_is_finite(x) for x in watched)},
    }
    return _clean(results)


def run(store: Store, paths: dict[str, str], run_id: str | None = None) -> tuple[str, dict]:
    """Read the three files through `store`, restrict, and return (summary.md, results)."""
    check_derived(paths)
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:
        local = Path(tmp) / "towns.parquet"
        store.download(paths["towns"], local)
        towns = read_towns(local, half)
        local = Path(tmp) / "town_year.parquet"
        store.download(paths["town_individual_amendments"], local)
        panel = read_panel(local, half)
        local = Path(tmp) / "population.parquet"
        store.download(paths["population"], local)
        population = read_population(local, half)
    results = build_results(towns, population, panel)
    return summarize(results, run_id), results


# --- Summary


def _fmt(value: float | None, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def _row(label: str, block: dict[str, Any], n: int | None = None) -> str:
    err = f" (error: {block['error']})" if block.get("error") else ""
    shown = n if n is not None else block.get("n_drawn", "n/a")
    return (
        f"| {label} | {_fmt(block['b'])} | {_fmt(block['se'])} | {_fmt(block['p'])} | "
        f"{block['n_fit']} | {shown} | {block['dropped_single_kind']}{err} |"
    )


def _term_rows(labels: dict[str, str], block: dict[str, Any]) -> list[str]:
    return [
        _row(label, block | block["terms"][term], block["terms"][term]["n"])
        for term, label in labels.items()
    ]


def summarize(results: dict[str, Any], run_id: str | None = None) -> str:
    run_id = run_id or os.environ.get("GITHUB_RUN_ID", "local")
    c, pw, rep, n = (results[k] for k in ("contrast", "power", "reported", "counts"))
    ri, chk = rep["randomisation"], results["checks"]
    lines = [
        f"# 0052_audit_main, run {run_id}",
        "",
        "Main run of idea 0052: national exploration half. Read from derived files only: "
        "audit_lottery_towns, town_individual_amendments and, for the 2019 population, "
        "function_spending_panel. Nothing under data/raw/ was read.",
        "",
        "Towns are the eligible towns with individual-amendment money paid to the town "
        "government in 2020-2024. The outcome is the town's Pix share of that money. `drawn` is "
        "1 if CGU drew the town in any draw 001-040. Only b is tested.",
        "",
        f"ASSUMPTION, not verified: a town is eligible if it is {ELIGIBLE}.",
        "",
        "## Declared estimate",
        "",
        f"- b (drawn, fixed effects for state x population class): {_fmt(c['b'])}, 95% interval "
        f"{_fmt(c['ci_low'])} to {_fmt(c['ci_high'])} (HC1 SE {_fmt(c['se'])}); p {_fmt(c['p'])}",
        f"- bar: {BAR} in absolute value, set before the run, two-sided. Reading (R-READ): "
        f"{results['reading']}",
        f"- mean share of never-drawn towns {_fmt(c['mean_never'])}; b as a share of it "
        f"{_fmt(c['effect_share'])}",
        f"- MDE (power.mde) {_fmt(pw['mde'])} = 2.8016 x SE; against the bar {BAR} that is "
        f"{_fmt(pw['margin'])} (power.margin). Reported only: no rule reads it.",
        f"- towns in the fit {c['n_fit']} (drawn {c['n_drawn']}, never drawn {c['n_never']}) in "
        f"{c['n_cells']} cells; dropped in cells with one kind only "
        f"(counts.dropped_single_kind) {c['dropped_single_kind']}, in {c['cells_dropped']} cells",
        f"- eligible towns {n['eligible']} (drawn {n['eligible_drawn']}, never "
        f"{n['eligible_never']}); with no money, so no share: drawn {n['no_share_drawn']}, "
        f"never {n['no_share_never']}",
        f"- towns against part 1 of the gate, counted again here (checks.rows_gap): "
        f"{chk['rows_gap']}; consistent (checks.rows_consistent): {chk['rows_consistent']}",
        f"- all numbers finite (estimates.finite): {results['estimates']['finite']}",
        "",
        "## Reported, not tested",
        "",
        "| line | b | SE | p | towns | drawn (or with the dummy) | dropped, one kind |",
        "| --- | --- | --- | --- | --- | --- | --- |",
        _row("placebo: ln population 2019, state fixed effects", rep["ln_population"]),
        _row(
            "the same, all eligible towns (with or without money)",
            rep["ln_population_all_eligible"],
        ),
        _row("any money 2020-2024 (0/1), all eligible towns", rep["has_share"]),
        _row("ln(1 + reais per inhabitant), 2015-2019, before Pix", rep["pre_pix_reais_pc"]),
        _row("share over every recipient in the town", rep["share_all_recipients"]),
        _row("ln(1 + Pix reais per inhabitant), 2020-2024", rep["pix_reais_pc"]),
        _row("ln(1 + other reais per inhabitant), 2020-2024", rep["other_reais_pc"]),
        *_term_rows({"once": "drawn once", "twice_plus": "drawn twice or more"}, rep["dose"]),
        *_term_rows(
            {"early": "first drawn in 001-020", "late": "first drawn in 021-040"}, rep["timing"]
        ),
        *(_row(f"share of {year}", block) for year, block in rep["by_year"].items()),
        _row("without towns named in a non-random edition", rep["no_other_edition"]),
        "",
        f"Randomisation inference for b: p {_fmt(ri['p'])} ({ri['permutations']} permutations "
        f"of drawn within state x population class, seed {ri['seed']}; {ri['n_extreme']} at "
        "least as large).",
        "",
        "## Caveats",
        "",
        "- The eligibility rule is an assumption. CGU's real rules changed by draw.",
        "- Draw 036 is incomplete in CGU's file, so some drawn towns may be read as never drawn.",
        "- Senators' individual amendments are mixed in with deputies': no author is read.",
        "- The audits are 5 to 21 years older than the money, and mayors changed.",
        "- Deputies and senators choose the instrument, not towns.",
        "- The 2015-2019 money comes after the audits, so it is an outcome too. It only tells "
        "whether drawn towns attract more or less amendment money.",
        "- The interval and p use the normal distribution. The permutations assume that every "
        "town of a cell had the same chance of being drawn.",
        "- Only b is tested; the other lines are reported.",
        "- Nothing on the exploration half is a finding.",
    ]
    return "\n".join(lines)


# --- Entry point


def input_paths() -> dict[str, str]:
    return {
        "towns": _paths("audit_lottery_towns", r"(^|/)towns\.parquet$"),
        "town_individual_amendments": _paths(
            "town_individual_amendments", r"(^|/)town_year\.parquet$"
        ),
        "population": _paths("function_spending_panel", r"(^|/)town_year\.parquet$"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    summary, results = run(store, input_paths())
    write_results(args.out_dir, summary, results)


if __name__ == "__main__":
    main()
