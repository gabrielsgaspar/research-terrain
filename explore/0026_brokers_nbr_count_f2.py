"""Fork f2 of campaign 0027 step s4: idea 0026's main run, with power read from the health count.

Idea 0026 (`research/ideas/0026-brokers-neighbours.md`), campaign
`research/campaigns/0027-brokers-neighbours/campaign.md`, fork file
`research/campaigns/0027-brokers-neighbours/forks/f2.md`, decisions 0001, 0015 and 0021. A measure
fork: the parent `explore/0026_brokers_nbr_main.py` is loaded, not copied, and its `build_results`
runs unchanged (panel, neighbour drop, stacks, every fit, cells). Only the `power` block differs.
It is computed from the Poisson fit on the health-claim count (`estimates.count.health`), whose
coefficient is already a proportional change, so it needs no division by a baseline share. Only
counts and estimates are written. Nothing here is a finding.
"""

from __future__ import annotations

import argparse
import importlib.util
import math
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

import polars as pl

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.storage import GCSStore

REPO = Path(__file__).resolve().parents[1]


def _load_script(name: str, file: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, REPO / "explore" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


parent = _load_script("brokers_nbr_count_f2_parent", "0026_brokers_nbr_main.py")
nbr = parent.nbr
gate = parent.gate
main_run = parent.main_run

Z_MDE = main_run.Z_MDE
MDE_NONE = main_run.MDE_NONE
_finite = main_run._finite
NEIGHBOUR_COLUMNS = parent.NEIGHBOUR_COLUMNS

_f = parent._f
_line = parent._line


# --- Power from the health count


def count_power(
    se_count_health: float | None,
    baseline_share: float,
    baseline_n: float,
    se_diff: float | None,
) -> dict[str, Any]:
    """Power block from the se of the health count coefficient.

    `mde_log` = 2.8 x se; `mde_level` = exp(`mde_log`) - 1, the proportional detectable change;
    `mde_share` = `mde_level`. A se that is missing or not finite, or an overflow, gives
    `mde_share` = 99 (no information) and null `mde_log` and `mde_level`.
    """
    se = _finite(se_count_health)
    mde_log: float | None = None
    mde_level: float | None = None
    if se is not None:
        try:
            mde_log = Z_MDE * se
            mde_level = math.exp(mde_log) - 1
        except OverflowError:
            mde_log, mde_level = None, None
        if mde_level is not None and not math.isfinite(mde_level):
            mde_log, mde_level = None, None
    return {
        "se_count_health": se,
        "mde_log": mde_log,
        "mde_level": mde_level,
        "mde_share": MDE_NONE if mde_level is None else mde_level,
        "baseline_share_health": baseline_share,
        "baseline_n_health": baseline_n,
        "se_diff": se_diff,
    }


def build_results(
    cands: pl.DataFrame,
    samu: pl.DataFrame,
    nbrs: pl.DataFrame,
    half: frozenset[str],
) -> dict[str, Any]:
    """The parent's results (it restricts again, harmlessly), with only `power` replaced."""
    results = parent.build_results(restrict(cands, half), restrict(samu, half), nbrs, half)
    old = results["power"]
    results["power"] = count_power(
        results["estimates"]["count"]["health"]["se"],
        old["baseline_share_health"],
        old["baseline_n_health"],
        old["se_diff"],
    )
    return results


# --- Summary


def summarize(results: dict[str, Any]) -> str:
    est, pw, sm, means = (results[k] for k in ("estimates", "power", "sample", "means"))
    att, cnt, paths = est["att"], est["count"], results["count_fit"]
    lines = [
        "Fork f2 of campaign 0027 step s4 (idea 0026): the parent main run, with power read from "
        "the Poisson count of health-claim candidacies, on the exploration half only. This is a "
        "measure fork of s4, one of the forks tried there. Only the power block differs from the "
        "parent. Counts and estimates only: no ballot name is written.",
        "",
        "## Power measure: the health count (Poisson, `terrain.poisson.fepois`)",
        "",
        _line("health count ATT (`treat_post`)", cnt["health"])
        + f", n_obs {cnt['health']['n_obs']}, "
        f"fitted by `{paths['health']}`",
        f"- Standard error of the health count: {_f(pw['se_count_health'])}; 2.8 times it "
        f"(`mde_log`): {_f(pw['mde_log'])}.",
        f"- Detectable proportional change, exp(2.8 x se) - 1: {_f(pw['mde_level'])}. This is a "
        f"proportional change of the count, not a level. Share key `mde_share`: "
        f"{_f(pw['mde_share'])} (99 means no information).",
        f"- Reported, not used: baseline share of health claims in kept treated towns at e = -4 "
        f"{_f(pw['baseline_share_health'])} (mean count {_f(pw['baseline_n_health'])}); standard "
        f"error of the share difference {_f(pw['se_diff'])}.",
        "",
        "## Main estimate (ATT on `diff` = share health minus share other)",
        "",
        _line("`diff`", att["diff"]) + f", n_obs {att['diff']['n_obs']}, "
        f"towns {att['diff']['n_towns']}",
        "",
        "## Separate ATTs (shares of candidacies)",
        "",
        _line("`share_health`", att["share_health"]),
        _line("`share_other`", att["share_other"]),
        "",
        "## Other count fits (Poisson)",
        "",
        _line("other count", cnt["other"]) + f", n_obs {cnt['other']['n_obs']}, "
        f"fitted by `{paths['other']}`",
        _line("triple difference (`treat_post_h`)", cnt["ddd"]) + f", n_obs {cnt['ddd']['n_obs']}, "
        f"fitted by `{paths['ddd']}`",
        "",
        "## Check without the towns first treated in 2012",
        "",
        _line("`diff`", est["att_no2012"]["diff"])
        + f", n_obs {est['att_no2012']['diff']['n_obs']}, "
        f"towns {est['att_no2012']['diff']['n_towns']}",
        "",
        "## Sample",
        "",
        f"- Kept treated towns: cohort 2016 {sm['cohort_2016']}, 2020 {sm['cohort_2020']}, 2024 "
        f"{sm['cohort_2024']}; clusters in the main fit {sm['n_clusters']}.",
        f"- Mean share at e = -4, treated towns: health {_f(means['pre']['share_health'])}, "
        f"other {_f(means['pre']['share_other'])}.",
        f"- All estimates finite: {est['finite']}.",
        "",
        "## Limits",
        "",
        "- Only the first ring of neighbours is dropped.",
        "- The kept towns are not all towns.",
        "- There are three pre-period points.",
        "- A ballot name is a public claim, not the practice.",
        "",
        "Nothing here is a finding.",
    ]
    return "\n".join(lines)


# --- Entry point


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    half = exploration_municipalities(store, national=True)
    files = {
        "candidates": ("tse_candidates", r"candidates\.parquet$"),
        "municipalities": ("municipalities", r"municipalities\.parquet$"),
        "samu_panel": ("samu_panel", r"samu_panel\.parquet$"),
        "neighbours": ("municipal_neighbours", r"neighbours\.parquet$"),
    }
    with tempfile.TemporaryDirectory() as tmp:

        def read(name: str, columns: list[str]) -> pl.DataFrame:
            manifest, pattern = files[name]
            remote = gate._paths(manifest, pattern)[0]
            local = Path(tmp) / Path(remote).name
            store.download(remote, local)
            frame = pl.read_parquet(local, columns=columns)
            local.unlink()
            return frame

        cands, samu = nbr.load_all(read, half)
        nbrs = read("neighbours", NEIGHBOUR_COLUMNS)
    results = build_results(cands, samu, nbrs, half)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
