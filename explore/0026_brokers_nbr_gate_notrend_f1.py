"""Fork f1 of campaign 0027's gate: the pre-period placebo without the treated-group trend.

Idea 0026 (`research/ideas/0026-brokers-neighbours.md`, "Design"), campaign
`research/campaigns/0027-brokers-neighbours/campaign.md` step s2 (parent run
`research/explore-runs/0026/47395777638.md`), fork f1 (decision 0015), decisions 0001, 0003 and
0011 (national exploration half). On the exploration half only, it fits the gate's placebo of the
triple difference with `placebo_post` as the only regressor: the linear trend for the treated towns
is left out. Everything else is the parent's, loaded from `explore/0026_brokers_nbr_gate.py` and
reused through its functions: the panel, the treatment, the neighbour drop, the pre-period stacks,
the power and the placebo rule. No cycle at or after a stack's G is read. Only counts and
estimates are written. This is one fork tried at s2. Nothing here is a finding.
"""

from __future__ import annotations

import argparse
import importlib.util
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


parent = _load_script("brokers_nbr_gate_notrend_f1_parent", "0026_brokers_nbr_gate.py")
main_run = parent.main_run
gate = parent.gate

COHORT_OF = parent.COHORT_OF
PLACEBO = parent.PLACEBO


# --- Results


def build_results(
    cands: pl.DataFrame,
    samu: pl.DataFrame,
    nbrs: pl.DataFrame,
    half: frozenset[str],
) -> dict[str, Any]:
    """The parent's results, with the placebo fitted on `placebo_post` alone (no trend key)."""
    treat = restrict(main_run.treatment(samu), half)
    nbrs_half = restrict(nbrs, half)  # the neighbour side is not restricted: SAMU only
    members = parent.membership(treat, parent.neighbour_first(samu, nbrs_half))
    stacked = parent.pre_stacks(parent.claims_panel(cands), members)

    placebo_fit = main_run.fit(stacked, "diff", [PLACEBO])[PLACEBO]
    estimates: dict[str, Any] = {"placebo": {"diff": placebo_fit}}
    estimates["finite"] = main_run.finite_all(estimates)

    at_m4 = stacked.filter((pl.col("treated") == 1) & (pl.col("e") == -4))
    baseline = float(at_m4["share_health"].mean() or 0.0) if at_m4.height else 0.0
    pw = parent.power(baseline, placebo_fit["se"])

    by_cohort: dict[str, Any] = {}
    controls: dict[str, Any] = {}
    for g in COHORT_OF:
        sub = members.filter(pl.col("stack") == g)
        t, c = sub.filter(pl.col("treated") == 1), sub.filter(pl.col("treated") == 0)
        by_cohort[str(g)] = {"all": t.height, "kept": t.filter(pl.col("kept")).height}
        controls[str(g)] = {"all": c.height, "kept": c.filter(pl.col("kept")).height}
    k1 = {
        "towns_treated_clean": sum(v["kept"] for v in by_cohort.values()),
        "towns_treated_all": sum(v["all"] for v in by_cohort.values()),
        "by_cohort": by_cohort,
    }
    sample = {
        "controls": controls,
        "no_neighbour": treat.join(nbrs_half.select("cd_ibge").unique(), on="cd_ibge", how="anti")
        .select("cd_ibge")
        .n_unique(),
        "n_clusters": placebo_fit["n_towns"],
        "n_obs": placebo_fit["n_obs"],
    }
    return {
        "k1": k1,
        "sample": sample,
        "cells": parent._cells(stacked),
        "estimates": estimates,
        "power": pw,
        "placebo": parent.placebo_rule(placebo_fit, pw["mde_level"]),
        "spec": {"treated_trend": False},
    }


# --- Summary


def summarize(results: dict[str, Any]) -> str:
    f = parent._f
    k1, sm, est, pw, pl_ = (results[k] for k in ("k1", "sample", "estimates", "power", "placebo"))
    fit_ = est["placebo"]["diff"]
    lines = [
        "Fork f1 of the gate of campaign 0027 (idea 0026) on the exploration half only. The "
        "placebo fit has no treated trend: `placebo_post` is its only regressor. It reads only "
        "pre-period cycles (2004-2020, each stack up to e = -4), the SAMU panel 2005-2024 and the "
        "neighbour list. This is one fork tried at s2. Nothing here is a finding. Counts and "
        "estimates only: no ballot name is written.",
        "",
        "## Treated towns before and after the neighbour drop",
        "",
        f"- Treated towns kept: {k1['towns_treated_clean']} of {k1['towns_treated_all']}.",
    ]
    for g in COHORT_OF:
        b, c = k1["by_cohort"][str(g)], sm["controls"][str(g)]
        lines.append(
            f"- Stack {g}: treated {b['kept']} of {b['all']}; controls {c['kept']} of {c['all']}."
        )
    lines += [
        f"- Exploration towns with no neighbour row: {sm['no_neighbour']}.",
        "",
        "## Placebo (false treatment at e = -4), no treated trend",
        "",
        f"- `placebo_post`: coef {f(fit_['coef'])}, se {f(fit_['se'])}, p {f(fit_['p'])}; "
        f"n_obs {sm['n_obs']}, towns {sm['n_clusters']}.",
        f"- Placebo fail: {pl_['fail']} (1 when |coef| exceeds the minimum detectable effect and "
        "p < 0.05).",
        f"- All estimates finite: {est['finite']}.",
        "",
        "## Power",
        "",
        f"- Baseline share of health claims in kept treated towns at e = -4: "
        f"{f(pw['baseline_share_health'])}.",
        f"- Standard error of the placebo: {f(pw['se_placebo'])}; minimum detectable effect "
        f"{f(pw['mde_level'])} (level), {f(pw['mde_share'])} (share of the baseline; 99 means "
        "no information).",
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

        cands, samu = parent.load_all(read, half)
        nbrs = read("neighbours", parent.NEIGHBOUR_COLUMNS)
    results = build_results(cands, samu, nbrs, half)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
