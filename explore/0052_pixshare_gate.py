"""The gate for audit memory, part 2: the spread of the town's Pix share (idea 0052).

Idea 0052 (`research/ideas/0052-audit-memory.md`, "Power (R-POWER)" and "The gate"), candidate C4
of `research/papers/idea-candidates-2026-12-19.md`. Decisions 0001, 0007 and 0011: the national
exploration half only, every frame with a `cd_ibge` restricted right after it is read. Data
contracts: `data/contracts/town_individual_amendments.md` (the payment rules, applied by that
build), `data/contracts/municipalities.md` and, for the 2019 population only,
`data/contracts/function_spending_panel.md`.

Only files under `data/derived/` are read: no exploration account can read `data/raw/`
(decision 0011), so the CGU payments come from the build `town_individual_amendments`, which
writes exploration-half towns only. The frames are restricted here again all the same.

For every exploration-half town it sums the individual-amendment reais paid to the town
government in 2020-2024, Pix (transferências especiais) and the rest apart, and takes the town's
Pix share = Pix / (Pix + rest). It reports how many towns have any such money, the mean, SD and
percentiles of the share, and the MDE of a difference in means at the design counts the screen
assumed. There is no audit list here, no treatment and no contrast: the SD is pooled over all
exploration towns, before any list of drawn towns exists in the repository. Nothing here is a
finding.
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
from terrain.power import se_diff_means, z_multiplier
from terrain.storage import GCSStore, Store

REPO = Path(__file__).resolve().parents[1]
MANIFESTS = REPO / "data" / "manifests"

Z = z_multiplier()  # 2.8016 (decision 0007)
WINDOW = (202001, 202412)  # payment months: Pix exists from January 2020 (EC 105/2019)
YEARS = range(2020, 2025)  # the same window, in the payment years of the derived table
DERIVED = "data/derived/"  # the only root this script may read
# Assumptions of the screen (candidate C4, "Counts"), not counts: exploration-half towns ever
# drawn in CGU's draws 1-40 and towns eligible in every draw and never drawn. Part 1 of the
# gate replaces them once the list of drawn towns is acquired.
N_DRAWN_ASSUMED = 975
N_NEVER_ASSUMED = 1785
BAR = 0.04  # the smallest effect worth knowing, in share points (idea 0052)
EFFECT_SHARE = 0.08  # Avis, Ferraz and Finan (2018): the bar is 8% of the mean share
THRESHOLDS = {"sd_max": 0.287, "margin_max": 0.8}
POP_YEAR = 2019  # the last year before the money window
POP_CLASSES = (
    ("to_5k", 5_000),
    ("5k_10k", 10_000),
    ("10k_20k", 20_000),
    ("20k_50k", 50_000),
    ("50k_100k", 100_000),
    ("100k_500k", 500_000),
)
POP_TOP, POP_UNKNOWN = "above_500k", "unknown"
PERCENTILES = (10, 25, 50, 75, 90)

MUNI_COLUMNS = ["cd_ibge", "uf"]
POPULATION_COLUMNS = ["cd_ibge", "year", "population"]
KINDS = ("gov_pix", "gov_other", "all_pix", "all_other")
PANEL_COLUMNS = ["cd_ibge", "year", *KINDS, *(f"n_{k}" for k in KINDS)]
SCOPES = ("gov", "all")  # recipients: the town government only (primary), or every recipient


# --- Town sums and shares


def in_window(panel: pl.DataFrame) -> pl.DataFrame:
    return panel.filter(pl.col("year").is_between(YEARS[0], YEARS[-1]))


def town_sums(panel: pl.DataFrame, towns: pl.DataFrame, scope: str) -> pl.DataFrame:
    """One row per town of `towns`: `pix`, `other`, `total` (reais, 2020-2024) and `share`.

    `panel` holds the town x year rows of `town_individual_amendments` for exploration-half
    towns (`PANEL_COLUMNS`). Scope "gov" takes the reais paid to the town government; "all"
    those paid to every recipient located in the town. Refunds are already summed with the
    rest in the table, unfloored; a town sum below 0 is set to 0 (`pix_floored`,
    `other_floored`). `share` is null where the town has no money (`total` = 0).
    """
    sums = (
        in_window(panel)
        .group_by("cd_ibge")
        .agg(
            pl.col(f"{scope}_pix").sum().alias("pix_raw"),
            pl.col(f"{scope}_other").sum().alias("other_raw"),
            (pl.col(f"n_{scope}_pix") + pl.col(f"n_{scope}_other")).sum().alias("n_pay"),
        )
    )
    table = (
        towns.join(sums, on="cd_ibge", how="left")
        .with_columns(
            pl.col("pix_raw").fill_null(0.0),
            pl.col("other_raw").fill_null(0.0),
            pl.col("n_pay").fill_null(0).cast(pl.Int64),
        )
        .with_columns(
            (pl.col("pix_raw") < 0).alias("pix_floored"),
            (pl.col("other_raw") < 0).alias("other_floored"),
            pl.col("pix_raw").clip(lower_bound=0.0).alias("pix"),
            pl.col("other_raw").clip(lower_bound=0.0).alias("other"),
        )
        .with_columns((pl.col("pix") + pl.col("other")).alias("total"))
    )
    share = pl.when(pl.col("total") > 0).then(pl.col("pix") / pl.col("total")).otherwise(None)
    return table.with_columns(share.alias("share")).drop("pix_raw", "other_raw").sort("cd_ibge")


def share_stats(shares: np.ndarray) -> dict[str, Any]:
    """Mean, SD (n - 1), percentiles and the mass at exactly 0 and 1 of the towns' shares."""
    n = int(shares.size)
    out: dict[str, Any] = {"n": n, "mean": None, "sd": None, "share_zero": None, "share_one": None}
    out |= {f"p{q}": None for q in PERCENTILES}
    if n == 0:
        return out
    out["mean"] = float(shares.mean())
    out["sd"] = float(shares.std(ddof=1)) if n > 1 else None
    out |= {f"p{q}": float(np.percentile(shares, q)) for q in PERCENTILES}
    out["share_zero"] = float((shares == 0.0).mean())
    out["share_one"] = float((shares == 1.0).mean())
    return out


def _shares(table: pl.DataFrame) -> np.ndarray:
    return table["share"].drop_nulls().to_numpy().astype(float)


def scope_block(table: pl.DataFrame) -> dict[str, Any]:
    """Counts and share statistics of one recipient scope. Towns with no money have no share."""
    with_money = table.filter(pl.col("total") > 0)
    pix, total = float(with_money["pix"].sum()), float(with_money["total"].sum())
    return {
        "towns": int(table.height),
        "towns_with_money": int(with_money.height),
        "towns_no_money": int(table.height - with_money.height),
        "towns_pix_any": int(table.filter(pl.col("pix") > 0).height),
        "towns_other_any": int(table.filter(pl.col("other") > 0).height),
        "payment_rows": int(table["n_pay"].sum()),
        "pix_floored": int(table["pix_floored"].sum()),
        "other_floored": int(table["other_floored"].sum()),
        "pooled_share": pix / total if total > 0 else None,
        **share_stats(_shares(table)),
    }


def pop_class(population: int | None) -> str:
    if population is None or population <= 0:
        return POP_UNKNOWN
    for name, top in POP_CLASSES:
        if population <= top:
            return name
    return POP_TOP


def with_class(table: pl.DataFrame, population: pl.DataFrame | None) -> pl.DataFrame:
    """Add `pop_class` from the town's population of `POP_YEAR` ("unknown" where it has none)."""
    if population is None:
        return table.with_columns(pl.lit(POP_UNKNOWN).alias("pop_class"))
    joined = table.join(population.select("cd_ibge", "population"), on="cd_ibge", how="left")
    classes = [pop_class(p) for p in joined["population"].to_list()]
    return joined.with_columns(pl.Series("pop_class", classes, dtype=pl.Utf8)).drop("population")


def by_class_block(table: pl.DataFrame) -> dict[str, Any]:
    """Reported only: the share's statistics per population class, classes in size order."""
    out: dict[str, Any] = {}
    for name in [*(n for n, _ in POP_CLASSES), POP_TOP, POP_UNKNOWN]:
        part = table.filter(pl.col("pop_class") == name)
        if part.height == 0:
            continue
        stats = share_stats(_shares(part))
        out[name] = {
            "towns": int(part.height),
            "towns_with_money": stats["n"],
            **{k: stats[k] for k in ("mean", "sd", "p50", "share_zero", "share_one")},
        }
    return out


def sd_within(table: pl.DataFrame, cells: list[str]) -> float | None:
    """Reported only: the SD of the share around its cell means (state, population class).

    sqrt(sum of squared deviations / (towns - cells)); null if that divisor is not positive.
    """
    rows = table.filter(pl.col("share").is_not_null())
    n, k = rows.height, rows.select(pl.struct(cells).n_unique()).item() if rows.height else 0
    if n - k <= 0:
        return None
    dev = rows.select(((pl.col("share") - pl.col("share").mean().over(cells)) ** 2).sum()).item()
    return math.sqrt(float(dev) / (n - k))


def by_year_block(panel: pl.DataFrame) -> dict[str, Any]:
    """Reported only, town-government rows: per payment year, the towns paid (with at least
    one payment row) and the pooled Pix share of the year's reais (sums as they are, refunds
    included)."""
    out: dict[str, Any] = {}
    for year in YEARS:
        part = panel.filter(pl.col("year") == year)
        pix = float(part["gov_pix"].sum())
        total = pix + float(part["gov_other"].sum())
        paid = part.filter(pl.col("n_gov_pix") + pl.col("n_gov_other") > 0)
        out[str(year)] = {
            "towns_paid": int(paid["cd_ibge"].n_unique()),
            "pooled_share": pix / total if total > 0 else None,
        }
    return out


def power_block(stats: dict[str, Any]) -> dict[str, Any]:
    """The MDE of a difference in means at the assumed design counts, from the pooled SD."""
    sd, mean = stats["sd"], stats["mean"]
    out: dict[str, Any] = {
        "sd_share": sd,
        "mean_share": mean,
        "n_drawn_assumed": N_DRAWN_ASSUMED,
        "n_never_assumed": N_NEVER_ASSUMED,
        "se_at_design": None,
        "mde_at_design": None,
        "bar": BAR,
        "margin": None,
        "bar_restated": None,
        "margin_restated": None,
    }
    if mean is not None and math.isfinite(mean) and mean > 0:
        out["bar_restated"] = EFFECT_SHARE * mean
    if sd is None or not math.isfinite(sd) or sd <= 0:
        return out
    se = se_diff_means(sd, N_DRAWN_ASSUMED, N_NEVER_ASSUMED)
    out["se_at_design"] = se
    out["mde_at_design"] = Z * se
    out["margin"] = out["mde_at_design"] / BAR
    if out["bar_restated"]:
        out["margin_restated"] = out["mde_at_design"] / out["bar_restated"]
    return out


def finite(numbers: dict[str, Any]) -> bool:
    """Every number is a finite number (a null is not)."""
    for value in numbers.values():
        if value is None or isinstance(value, bool):
            return False
        if not isinstance(value, (int, float, np.integer, np.floating)):
            return False
        if not math.isfinite(float(value)):
            return False
    return True


def _clean(value: Any) -> Any:
    """JSON-safe: NaN and infinity become null."""
    if isinstance(value, dict):
        return {str(k): _clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value]
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (float, np.floating)):
        return float(value) if np.isfinite(value) else None
    if isinstance(value, np.integer):
        return int(value)
    return value


def build_results(
    panel: pl.DataFrame,
    towns: pl.DataFrame,
    population: pl.DataFrame | None,
    population_error: str | None = None,
) -> dict[str, Any]:
    """Everything the gate reports, from frames already restricted to the exploration half.

    `panel`: town x year rows (`PANEL_COLUMNS`). `towns`: `cd_ibge`, `uf`. `population`:
    `cd_ibge`, `population` of `POP_YEAR`, or None.
    """
    tables = {scope: town_sums(panel, towns, scope) for scope in SCOPES}
    gov = scope_block(tables["gov"])
    classed = with_class(tables["gov"], population)
    power = power_block(gov)
    power["sd_within_state"] = sd_within(classed, ["uf"])
    power["sd_within_state_class"] = sd_within(classed, ["uf", "pop_class"])
    window = in_window(panel)
    rows_all = int(window.select(pl.sum_horizontal("n_all_pix", "n_all_other").sum()).item() or 0)
    rows_gov = int(window.select(pl.sum_horizontal("n_gov_pix", "n_gov_other").sum()).item() or 0)
    coverage = {
        "towns": gov["towns"],
        "towns_with_money": gov["towns_with_money"],
        "towns_no_money": gov["towns_no_money"],
        "towns_pix_any": gov["towns_pix_any"],
        "towns_other_any": gov["towns_other_any"],
        "payment_rows": gov["payment_rows"],
        "payment_rows_not_gov": rows_all - rows_gov,
        "pix_floored": gov["pix_floored"],
        "other_floored": gov["other_floored"],
    }
    share_keys = ("n", "mean", "sd", *(f"p{q}" for q in PERCENTILES), "share_zero", "share_one")
    numbers = {
        "towns_with_money": coverage["towns_with_money"],
        "mean": gov["mean"],
        "sd_share": power["sd_share"],
        "mde_at_design": power["mde_at_design"],
        "margin": power["margin"],
    }
    return _clean(
        {
            "thresholds": THRESHOLDS,
            "design": {
                "window": list(WINDOW),
                "recipients": "town government",
                "amendments": "individual, every author",
                "population_year": POP_YEAR,
                "payments_from": "town_individual_amendments",
                "population_from": "function_spending_panel",
                "counts_are_assumptions": True,
            },
            "coverage": coverage,
            "share": {**{k: gov[k] for k in share_keys}, "pooled_share": gov["pooled_share"]},
            "share_all_recipients": scope_block(tables["all"]),
            "by_population_class": by_class_block(classed),
            "by_year": by_year_block(panel),
            "power": power,
            "population_error": population_error,
            "estimates": {"finite": finite(numbers)},
        }
    )


# --- Reading


def read_towns(path: Path, half: frozenset[str]) -> pl.DataFrame:
    """The exploration-half towns (`cd_ibge`, `uf`)."""
    munis = pl.read_parquet(path, columns=MUNI_COLUMNS).with_columns(
        pl.col("cd_ibge").cast(pl.Utf8), pl.col("uf").cast(pl.Utf8)
    )
    return restrict(munis, half).sort("cd_ibge")


def read_panel(path: Path, half: frozenset[str]) -> pl.DataFrame:
    """The town x year rows of `town_individual_amendments`, restricted to the exploration half.

    The build writes exploration-half towns only; the frame is restricted again here, before
    anything is counted. The table holds sums and row counts per town and year: no author, no
    recipient name or code.
    """
    frame = pl.read_parquet(path, columns=PANEL_COLUMNS).with_columns(
        pl.col("cd_ibge").cast(pl.Utf8), pl.col("year").cast(pl.Int64)
    )
    return restrict(frame, half)


def read_population(path: Path, half: frozenset[str]) -> pl.DataFrame:
    """The towns' population of `POP_YEAR`, from the derived `function_spending_panel` (its
    `population` column is IBGE's estimate for the year). No spending column is read."""
    frame = (
        pl.scan_parquet(path)
        .select(POPULATION_COLUMNS)
        .filter(pl.col("year").cast(pl.Int64) == POP_YEAR)
        .collect()
        .select(
            pl.col("cd_ibge").cast(pl.Utf8).str.zfill(7),
            pl.col("population").cast(pl.Int64),
        )
    )
    return restrict(frame, half).unique(subset="cd_ibge", keep="first")


def check_derived(paths: dict[str, str]) -> None:
    """Stop before any read if a path is outside `data/derived/` (decision 0011)."""
    outside = sorted(name for name, path in paths.items() if not path.startswith(DERIVED))
    if outside:
        raise SystemExit(f"not under {DERIVED}: {', '.join(outside)}")


def run(store: Store, paths: dict[str, str]) -> tuple[str, dict[str, Any]]:
    """Read the files through `store`, restrict, and return (summary.md, results)."""
    check_derived(paths)
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:
        muni_path = Path(tmp) / "municipalities.parquet"
        store.download(paths["municipalities"], muni_path)
        towns = read_towns(muni_path, half)
        panel_path = Path(tmp) / "town_year.parquet"
        store.download(paths["town_individual_amendments"], panel_path)
        panel = read_panel(panel_path, half)
        population, population_error = None, None
        try:  # the population classes are reported only: keep the type, never a value
            pop_path = Path(tmp) / "population.parquet"
            store.download(paths["population"], pop_path)
            population = read_population(pop_path, half)
        except Exception as exc:
            population_error = type(exc).__name__
    results = build_results(panel, towns, population, population_error)
    return summarize(results), results


# --- Summary


def _fmt(value: float | None, digits: int = 4) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def summarize(results: dict[str, Any]) -> str:
    cov, sh, pw, th = results["coverage"], results["share"], results["power"], results["thresholds"]
    al = results["share_all_recipients"]
    lines = [
        "Gate of idea 0052, part 2 (the spread of the town's Pix share): exploration half only, "
        "all states.",
        "",
        "Read from derived files only: the build town_individual_amendments (CGU payments per "
        "town and year, exploration-half towns only), municipalities and, for the 2019 "
        "population, function_spending_panel. Nothing under data/raw/ was read.",
        "",
        "No audit list was read: there is none in the repository. No treatment, no contrast. "
        "The SD is pooled over every exploration-half town with individual-amendment money paid "
        "to its town government in 2020-2024. The design counts "
        f"({pw['n_drawn_assumed']} drawn, {pw['n_never_assumed']} never drawn) are the screen's "
        "assumptions, not counts. Individual amendments of every author (deputies and senators) "
        "are in: no author field was read. Nothing here is a finding.",
        "",
        "## Towns",
        "",
        f"- Exploration-half towns (coverage.towns) = {cov['towns']}; with money "
        f"(coverage.towns_with_money) = {cov['towns_with_money']}; with none, so no share "
        f"(coverage.towns_no_money) = {cov['towns_no_money']}.",
        f"- Towns with any Pix {cov['towns_pix_any']}; with any other individual-amendment money "
        f"{cov['towns_other_any']}. Payment rows to town governments {cov['payment_rows']}; to "
        f"other recipients in these towns {cov['payment_rows_not_gov']} (left out of the share). "
        f"Town sums set to 0 after refunds: Pix {cov['pix_floored']}, other "
        f"{cov['other_floored']}.",
        "",
        "## The Pix share (Pix reais / all individual-amendment reais paid, 2020-2024)",
        "",
        f"- Mean (share.mean) {_fmt(sh['mean'])}; SD (share.sd) {_fmt(sh['sd'])}, bar at most "
        f"{th['sd_max']}; towns {sh['n']}.",
        f"- Percentiles 10/25/50/75/90: {_fmt(sh['p10'])}, {_fmt(sh['p25'])}, {_fmt(sh['p50'])}, "
        f"{_fmt(sh['p75'])}, {_fmt(sh['p90'])}. Towns at exactly 0: {_fmt(sh['share_zero'])}; at "
        f"exactly 1: {_fmt(sh['share_one'])}. Share of all reais that is Pix "
        f"{_fmt(sh['pooled_share'])}.",
        "",
        "## Power at the assumed design (R-POWER)",
        "",
        f"- SE {_fmt(pw['se_at_design'])}; MDE (power.mde_at_design) {_fmt(pw['mde_at_design'])} "
        f"= {Z:.4f} x SD x sqrt(1/{pw['n_drawn_assumed']} + 1/{pw['n_never_assumed']}); bar "
        f"(power.bar) {pw['bar']}; margin (power.margin) {_fmt(pw['margin'])}, to pass at most "
        f"{th['margin_max']}.",
        f"- Reported only: 8% of the mean share is {_fmt(pw['bar_restated'])} "
        f"(margin against it {_fmt(pw['margin_restated'])}); SD within state "
        f"{_fmt(pw['sd_within_state'])}; SD within state and population class "
        f"{_fmt(pw['sd_within_state_class'])}.",
        "",
        "## Reported only",
        "",
        f"- Every recipient located in the town (not only its government): towns with money "
        f"{al['towns_with_money']}, mean {_fmt(al['mean'])}, SD {_fmt(al['sd'])}, at 0 "
        f"{_fmt(al['share_zero'])}, at 1 {_fmt(al['share_one'])}.",
    ]
    for name, d in results["by_population_class"].items():
        lines.append(
            f"- Population {results['design']['population_year']} {name}: towns {d['towns']}, "
            f"with money {d['towns_with_money']}, mean {_fmt(d['mean'])}, SD {_fmt(d['sd'])}, "
            f"median {_fmt(d['p50'])}, at 0 {_fmt(d['share_zero'])}, at 1 {_fmt(d['share_one'])}."
        )
    if results["population_error"]:
        lines.append(f"- The population file could not be read ({results['population_error']}).")
    for year, d in results["by_year"].items():
        lines.append(
            f"- {year}: towns paid {d['towns_paid']}, Pix share of the year's reais "
            f"{_fmt(d['pooled_share'])}."
        )
    lines += ["", f"All gate numbers finite (estimates.finite): {results['estimates']['finite']}."]
    return "\n".join(lines)


# --- Entry point


def _paths(manifest: str, pattern: str) -> str:
    """The derived file of a build's newest manifest on main; never a raw or sealed path."""
    source = MANIFESTS / "build" / f"{manifest}.json"
    if not source.exists():
        raise SystemExit(
            f"{manifest} has no build manifest on main: run the data pipeline "
            f"(stage=build target={manifest}) first"
        )
    data = json.loads(source.read_text(encoding="utf-8"))
    sealed = {f["path"] for f in data.get("sealed_files", [])}
    hits = sorted(
        f["path"]
        for f in data["files"]
        if re.search(pattern, f["path"])
        and f["path"].startswith(DERIVED)
        and f["path"] not in sealed
    )
    if not hits:
        raise SystemExit(f"{manifest}: no file under {DERIVED} matches {pattern}")
    return hits[0]


def input_paths() -> dict[str, str]:
    return {
        "town_individual_amendments": _paths(
            "town_individual_amendments", r"(^|/)town_year\.parquet$"
        ),
        "municipalities": _paths("municipalities", r"(^|/)municipalities\.parquet$"),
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
