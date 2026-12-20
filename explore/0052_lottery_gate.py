"""The gate for audit memory, part 1: how many towns were drawn, and how many never (idea 0052).

Idea 0052 (`research/ideas/0052-audit-memory.md`, "The gate", part 1, and the first kill
criterion). Decisions 0001, 0007 and 0011: the national exploration half only, every frame with
a `cd_ibge` restricted right after it is read. Data contracts:
`data/contracts/audit_lottery_towns.md` (who was drawn in CGU's draws 001-040) and, for the 2019
population only, `data/contracts/function_spending_panel.md`.

Only files under `data/derived/` are read: no exploration account can read `data/raw/`
(decision 0011), so the list of drawn towns comes from the build `audit_lottery_towns`, which
writes exploration-half towns only. The frames are restricted here again all the same.

Counts only. No outcome is read: no payment, no Pix share, no file of
`town_individual_amendments`. No contrast is computed. The one comparison is a balance check on
a covariate fixed before the money (ln of the 2019 population), which is not an outcome.

ASSUMPTION, stated and not verified: a town is eligible if it is not a state capital and its
2019 population is at most 500,000 (`ELIGIBLE`). CGU's real rules changed by draw (lower caps
in the first draws) and no record here holds them. The counts with no rule are reported next
to the counts under the rule. Nothing here is a finding.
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
DERIVED = "data/derived/"  # the only root this script may read
DRAWS = (1, 40)  # CGU's random lotteries, 2003 to February 2015
POP_YEAR = 2019  # the last year before the money window of the idea
# The eligibility rule, an ASSUMPTION (press reports of 2009 and the J-PAL summary, as the idea
# file cites them; the real rules changed by draw and are not verified).
ELIGIBLE_POP_MAX = 500_000
ELIGIBLE_EXCLUDES_CAPITALS = True
ELIGIBLE = (
    f"not a state capital and {POP_YEAR} population at most {ELIGIBLE_POP_MAX:,} "
    "(a town with no population on file is not eligible)"
)
# The bars of the idea's first kill criterion, set 2026-12-19 from no data.
BAR_DRAWN = 900
BAR_NEVER = 1600
THRESHOLDS = {"drawn_min": BAR_DRAWN, "never_min": BAR_NEVER}
BAR = 0.04  # the smallest effect worth knowing, in share points (idea 0052)
MARGIN = 0.8  # R-POWER with margin: the MDE may be at most 0.8 x the bar
SD_ASSUMED = 0.287  # the SD bar of part 2 of the gate; an input here, not a number read here

TOWN_COLUMNS = [
    "cd_ibge",
    "uf",
    "n_draws",
    "first_draw",
    "last_draw",
    "drawn",
    "in_other_edition",
    "is_capital",
]
DRAW_COLUMNS = ["edition", "cd_ibge"]
POPULATION_COLUMNS = ["cd_ibge", "year", "population"]


# --- Eligibility and counts


def with_eligibility(towns: pl.DataFrame, population: pl.DataFrame) -> pl.DataFrame:
    """Add `population` (of `POP_YEAR`, null if none) and `eligible` (the rule `ELIGIBLE`)."""
    joined = towns.join(population.select("cd_ibge", "population"), on="cd_ibge", how="left")
    known = pl.col("population").is_not_null() & (pl.col("population") > 0)
    eligible = known & (pl.col("population") <= ELIGIBLE_POP_MAX)
    if ELIGIBLE_EXCLUDES_CAPITALS:
        eligible = eligible & ~pl.col("is_capital")
    return joined.with_columns(eligible.fill_null(False).alias("eligible"))


def split_counts(towns: pl.DataFrame) -> dict[str, int]:
    """Towns drawn at least once in draws 001-040, and never drawn."""
    drawn = int(towns["drawn"].sum())
    return {"drawn": drawn, "never": int(towns.height - drawn)}


def by_n_draws(towns: pl.DataFrame) -> dict[str, int]:
    """The drawn towns by the number of draws that name them: 1, 2, 3 or more."""
    n = towns.filter(pl.col("drawn"))["n_draws"]
    return {"1": int((n == 1).sum()), "2": int((n == 2).sum()), "3_plus": int((n >= 3).sum())}


def by_edition(draws: pl.DataFrame, towns: pl.DataFrame) -> dict[str, dict[str, int]]:
    """Per draw 001-040: the exploration towns drawn, all and eligible."""
    eligible = towns.filter(pl.col("eligible"))["cd_ibge"].to_list()
    counts = (
        draws.unique(["edition", "cd_ibge"])
        .group_by("edition")
        .agg(pl.len().alias("all"), pl.col("cd_ibge").is_in(eligible).sum().alias("eligible"))
    )
    found = {int(e): (int(a), int(k)) for e, a, k in counts.iter_rows()}
    return {
        f"{e:03d}": dict(zip(("all", "eligible"), found.get(e, (0, 0)), strict=True))
        for e in range(DRAWS[0], DRAWS[1] + 1)
    }


def by_state(towns: pl.DataFrame) -> dict[str, dict[str, int]]:
    """Per state, over the eligible towns: drawn and never drawn."""
    counts = (
        towns.filter(pl.col("eligible"))
        .group_by("uf")
        .agg(pl.col("drawn").sum().alias("drawn"), (~pl.col("drawn")).sum().alias("never"))
        .sort("uf")
    )
    return {uf: {"drawn": int(d), "never": int(n)} for uf, d, n in counts.iter_rows()}


def _ln_pop(towns: pl.DataFrame) -> np.ndarray:
    return np.log(towns["population"].to_numpy().astype(float))


def balance_block(towns: pl.DataFrame) -> dict[str, Any]:
    """ln of the `POP_YEAR` population, eligible drawn against eligible never drawn: the two
    means, their difference and its SE (unequal variances). A covariate, not an outcome."""
    eligible = towns.filter(pl.col("eligible"))
    drawn = _ln_pop(eligible.filter(pl.col("drawn")))
    never = _ln_pop(eligible.filter(~pl.col("drawn")))
    out: dict[str, Any] = {
        "variable": f"ln population {POP_YEAR}",
        "n_drawn": int(drawn.size),
        "n_never": int(never.size),
        "mean_drawn": float(drawn.mean()) if drawn.size else None,
        "mean_never": float(never.mean()) if never.size else None,
        "diff": None,
        "se": None,
        "t": None,
    }
    if drawn.size < 2 or never.size < 2:
        return out
    out["diff"] = out["mean_drawn"] - out["mean_never"]
    se = math.sqrt(drawn.var(ddof=1) / drawn.size + never.var(ddof=1) / never.size)
    out["se"] = se
    out["t"] = out["diff"] / se if se > 0 else None
    return out


def power_block(n_drawn: int, n_never: int) -> dict[str, Any]:
    """The MDE of a difference in means at the counted design and the assumed SD, and the
    largest SD at which the MDE still is `MARGIN` x `BAR`. No outcome is read."""
    out: dict[str, Any] = {
        "n_drawn": n_drawn,
        "n_never": n_never,
        "sd_assumed": SD_ASSUMED,
        "bar": BAR,
        "margin_max": MARGIN,
        "mde_at_sd_0287": None,
        "margin_at_sd_0287": None,
        "sd_max_for_margin": None,
    }
    if n_drawn <= 0 or n_never <= 0:
        return out
    out["mde_at_sd_0287"] = Z * se_diff_means(SD_ASSUMED, n_drawn, n_never)
    out["margin_at_sd_0287"] = out["mde_at_sd_0287"] / BAR
    out["sd_max_for_margin"] = MARGIN * BAR / (Z * math.sqrt(1 / n_drawn + 1 / n_never))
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
    towns: pl.DataFrame, draws: pl.DataFrame, population: pl.DataFrame
) -> dict[str, Any]:
    """Everything the gate reports, from frames already restricted to the exploration half.

    `towns`: one row per exploration town (`TOWN_COLUMNS`). `draws`: `edition`, `cd_ibge`.
    `population`: `cd_ibge`, `population` of `POP_YEAR`.
    """
    table = with_eligibility(towns, population)
    eligible = table.filter(pl.col("eligible"))
    counts = split_counts(eligible)
    unknown = pl.col("population").is_null() | (pl.col("population") <= 0)
    coverage = {
        "towns": int(table.height),
        "eligible": int(eligible.height),
        **counts,
        "drawn_in_other_edition": int(
            eligible.filter(pl.col("drawn") & pl.col("in_other_edition")).height
        ),
        "never_in_other_edition": int(
            eligible.filter(~pl.col("drawn") & pl.col("in_other_edition")).height
        ),
    }
    not_eligible = table.filter(~pl.col("eligible"))
    eligibility = {
        "rule": ELIGIBLE,
        "is_assumption": True,
        "population_max": ELIGIBLE_POP_MAX,
        "capitals_excluded": ELIGIBLE_EXCLUDES_CAPITALS,
        "population_year": POP_YEAR,
        "not_eligible": int(not_eligible.height),
        "capitals": int(table["is_capital"].sum()),
        "above_population_max": int(table.filter(pl.col("population") > ELIGIBLE_POP_MAX).height),
        "population_unknown": int(table.filter(unknown).height),
        "drawn_not_eligible": int(not_eligible["drawn"].sum()),
    }
    power = power_block(counts["drawn"], counts["never"])
    numbers = {
        "drawn": coverage["drawn"],
        "never": coverage["never"],
        "mde_at_sd_0287": power["mde_at_sd_0287"],
        "sd_max_for_margin": power["sd_max_for_margin"],
    }
    return _clean(
        {
            "thresholds": THRESHOLDS,
            "design": {
                "draws": list(DRAWS),
                "treatment": "drawn at least once in CGU's draws 001-040",
                "drawn_from": "audit_lottery_towns",
                "population_from": "function_spending_panel",
                "population_year": POP_YEAR,
                "outcome_read": False,
                "contrast_computed": False,
                "assumption": f"eligible = {ELIGIBLE}; the real rules changed by draw and are "
                "not verified",
            },
            "eligibility": eligibility,
            "coverage": coverage,
            "no_rule": {"towns": int(table.height), **split_counts(table)},
            "by_n_draws": {"eligible": by_n_draws(eligible), "no_rule": by_n_draws(table)},
            "by_edition": by_edition(draws, table),
            "by_state": by_state(table),
            "balance": balance_block(table),
            "power": power,
            "estimates": {"finite": finite(numbers)},
        }
    )


# --- Reading


def read_towns(path: Path, half: frozenset[str]) -> pl.DataFrame:
    """The rows of `audit_lottery_towns`' towns.parquet, restricted to the exploration half.

    The build writes exploration-half towns only; the frame is restricted again here, before
    anything is counted.
    """
    frame = pl.read_parquet(path, columns=TOWN_COLUMNS).with_columns(
        pl.col("cd_ibge").cast(pl.Utf8), pl.col("uf").cast(pl.Utf8)
    )
    return restrict(frame, half).sort("cd_ibge")


def read_draws(path: Path, half: frozenset[str]) -> pl.DataFrame:
    """The (draw, town) rows of `audit_lottery_towns`, restricted to the exploration half."""
    frame = pl.read_parquet(path, columns=DRAW_COLUMNS).with_columns(
        pl.col("cd_ibge").cast(pl.Utf8), pl.col("edition").cast(pl.Int64)
    )
    return restrict(frame, half).filter(pl.col("edition").is_between(*DRAWS))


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
        towns_path = Path(tmp) / "towns.parquet"
        store.download(paths["towns"], towns_path)
        towns = read_towns(towns_path, half)
        draws_path = Path(tmp) / "draws.parquet"
        store.download(paths["draws"], draws_path)
        draws = read_draws(draws_path, half)
        pop_path = Path(tmp) / "population.parquet"
        store.download(paths["population"], pop_path)
        population = read_population(pop_path, half)
    results = build_results(towns, draws, population)
    return summarize(results), results


# --- Summary


def _fmt(value: float | None, digits: int = 4) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def summarize(results: dict[str, Any]) -> str:
    cov, el, th, pw = (results[k] for k in ("coverage", "eligibility", "thresholds", "power"))
    free, bal, nd = results["no_rule"], results["balance"], results["by_n_draws"]
    editions = results["by_edition"]
    lines = [
        "Gate of idea 0052, part 1 (counts of towns drawn and never drawn in CGU's audit "
        "lotteries, draws 001-040): exploration half only, all states.",
        "",
        "Read from derived files only: the build audit_lottery_towns (who was drawn; "
        "exploration-half towns only) and, for the 2019 population, function_spending_panel. "
        "Nothing under data/raw/ was read.",
        "",
        "Counts only. No outcome was read (no payment, no Pix share) and no contrast was "
        "computed. Nothing here is a finding.",
        "",
        f"ASSUMPTION, not verified: a town is eligible if it is {el['rule']}. CGU's real rules "
        "changed by draw.",
        "",
        "## Counts under the assumed rule",
        "",
        f"- Drawn at least once (coverage.drawn) = {cov['drawn']}, bar at least "
        f"{th['drawn_min']}. Never drawn (coverage.never) = {cov['never']}, bar at least "
        f"{th['never_min']}.",
        f"- Exploration-half towns {cov['towns']}; eligible {cov['eligible']}; not eligible "
        f"{el['not_eligible']} (capitals {el['capitals']}, above the population cap "
        f"{el['above_population_max']}, no population on file {el['population_unknown']}), of "
        f"which drawn {el['drawn_not_eligible']}.",
        f"- Drawn once {nd['eligible']['1']}, twice {nd['eligible']['2']}, three times or more "
        f"{nd['eligible']['3_plus']}.",
        f"- Also named in an edition that is not a random draw ('000', V, E, GM): drawn "
        f"{cov['drawn_in_other_edition']}, never drawn {cov['never_in_other_edition']} "
        "(reported only; they stay in their group).",
        "",
        "## Counts with no eligibility rule",
        "",
        f"- Drawn {free['drawn']}, never drawn {free['never']}, of {free['towns']} towns. Drawn "
        f"once {nd['no_rule']['1']}, twice {nd['no_rule']['2']}, three times or more "
        f"{nd['no_rule']['3_plus']}.",
        "",
        "## Balance on a covariate (not an outcome)",
        "",
        f"- ln population {el['population_year']}, eligible towns: drawn mean "
        f"{_fmt(bal['mean_drawn'])}, never drawn mean {_fmt(bal['mean_never'])}, difference "
        f"{_fmt(bal['diff'])} (SE {_fmt(bal['se'])}, t {_fmt(bal['t'])}). The draws were made "
        "within states, so a raw difference is not a test of the lottery.",
        "",
        "## Power from the counts (R-POWER; no outcome read)",
        "",
        f"- MDE at SD {pw['sd_assumed']} (power.mde_at_sd_0287) {_fmt(pw['mde_at_sd_0287'])} = "
        f"{Z:.4f} x {pw['sd_assumed']} x sqrt(1/{pw['n_drawn']} + 1/{pw['n_never']}); against "
        f"the bar {pw['bar']} that is {_fmt(pw['margin_at_sd_0287'])} (to pass at most "
        f"{pw['margin_max']}).",
        f"- The largest SD at which the MDE is {pw['margin_max']} x {pw['bar']} "
        f"(power.sd_max_for_margin) = {_fmt(pw['sd_max_for_margin'])}.",
        "",
        "## Drawn towns per draw (all / eligible)",
        "",
        "- " + ", ".join(f"{e}: {d['all']}/{d['eligible']}" for e, d in editions.items()) + ".",
        "",
        "## Eligible towns by state (drawn / never drawn)",
        "",
        "- "
        + (
            ", ".join(f"{uf}: {d['drawn']}/{d['never']}" for uf, d in results["by_state"].items())
            or "none"
        )
        + ".",
        "",
        f"All gate numbers finite (estimates.finite): {results['estimates']['finite']}.",
    ]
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
        "towns": _paths("audit_lottery_towns", r"(^|/)towns\.parquet$"),
        "draws": _paths("audit_lottery_towns", r"(^|/)draws\.parquet$"),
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
