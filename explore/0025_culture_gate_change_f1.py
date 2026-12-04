"""Fork f1 of the culture gate: power measured on the change form (idea 0025, campaign 0026, s5).

The parent gate `explore/0025_culture_gate.py` is loaded and reused as it is (races, model, h,
seed, counts, validity, placebo, coverage). One thing differs: the outcome that stands in for the
term outcome in the power check. It is `pre_change`, the culture share of years e-2 to e-1 minus
the share of year e-3, and the MDE is still scaled by the SD of the level share `pre_share`.
No spending of a term is read, and no row of 2020 or later. Decisions 0015, 0017, 0011, 0003.
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.storage import GCSStore

REPO = Path(__file__).resolve().parents[1]


def _load(name: str, file: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, REPO / "explore" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses look the module up by name
    spec.loader.exec_module(module)
    return module


# The parent gate (not rewritten). Its own import of the 0012 model comes with it.
parent = _load("culture_gate_parent_change_f1", "0025_culture_gate.py")

Read = parent.Read
GateError = parent.GateError


def pre_change(spend: pl.DataFrame, elections: Any = parent.ELECTIONS) -> pl.DataFrame:
    """Per town and election e: share of years e-2..e-1 minus share of year e-3.

    A year counts as in the parent: `reported` true, `total_spending` above 0, `culture` not
    null. Null unless all three years count. Only years up to `MAX_YEAR` are read.
    """
    sp = spend.select(
        pl.col("cd_ibge").cast(pl.Utf8),
        pl.col("year").cast(pl.Int64),
        pl.col("culture").cast(pl.Float64),
        pl.col("total_spending").cast(pl.Float64).alias("total"),
        (
            pl.col("reported").fill_null(False)
            & (pl.col("total_spending") > 0)
            & pl.col("culture").is_not_null()
        )
        .fill_null(False)
        .alias("ok"),
    ).filter(pl.col("year") <= parent.MAX_YEAR)
    frames = []
    for e in elections:
        late = (
            sp.filter(pl.col("year").is_between(e - 2, e - 1))
            .group_by("cd_ibge")
            .agg(
                pl.col("ok").sum().alias("_n"),
                pl.col("culture").sum().alias("_c"),
                pl.col("total").sum().alias("_t"),
            )
            .filter(pl.col("_n") == 2)
            .select("cd_ibge", (pl.col("_c") / pl.col("_t")).alias("_late"))
        )
        early = sp.filter((pl.col("year") == e - 3) & pl.col("ok")).select(
            "cd_ibge", (pl.col("culture") / pl.col("total")).alias("_early")
        )
        both = late.join(early, on="cd_ibge", how="inner")
        frames.append(
            both.select(
                "cd_ibge",
                (pl.col("_late") - pl.col("_early")).cast(pl.Float64).alias("pre_change"),
                pl.lit(e).cast(pl.Int64).alias("election"),
            )
        )
    out = pl.concat(frames, how="vertical_relaxed")
    base = parent.pre_period(spend, elections)
    return base.join(out, on=["cd_ibge", "election"], how="left").sort("cd_ibge", "election")


def counts(table: pl.DataFrame) -> dict[str, Any]:
    """The parent's counts, with `with_pre_change` in place of `with_pre_share`."""
    got = parent.counts(table)
    inside = parent._inside(table)
    del got["with_pre_share"]
    got["with_pre_change"] = int(inside.filter(pl.col("pre_change").is_not_null()).height)
    return got


def power_block(table: pl.DataFrame, draws: np.ndarray) -> dict[str, Any]:
    """Power on Y = `pre_change`, scaled by the SD of the level share `pre_share`."""
    e = parent._estimate(table, "pre_change", draws)
    sd_b = parent._sd(e["draws"][np.isfinite(e["draws"])])
    inside = parent._inside(table)
    finite = inside.filter(pl.col("pre_change").is_finite() & pl.col("pre_share").is_finite())
    sd_y = parent._sd(finite.get_column("pre_share").to_numpy().astype(float))
    change = finite.get_column("pre_change").to_numpy().astype(float)
    return {
        "sd_b": sd_b,
        "mde": parent.MDE_K * sd_b,
        "sd_y": sd_y,
        "mde_sd": parent.mde_sd(sd_b, sd_y),
        "sd_change": parent._sd(change),
        "mean_y": float(change.mean()) if change.size else float("nan"),
        "n_units": e["n_units"],
    }


def compute(
    panel: pl.DataFrame, spend: pl.DataFrame, n_draws: int = parent.DRAWS, seed: int = parent.SEED
) -> dict[str, Any]:
    """Everything the fork reports. Raises `GateError` if a rule field is not a number."""
    table = parent.race_table(panel, pre_change(spend))
    draws = parent.ig.sign_draws(parent.ig.n_races(table), n_draws, seed)
    results: dict[str, Any] = {
        "counts": counts(table),
        "validity": parent.validity(table, draws),
        "placebo": parent.placebo_block(table, draws),
        "power": power_block(table, draws),
        "coverage": parent.coverage(spend),
    }
    finite = all(parent.ig._all_finite(results[k]) for k in ("validity", "placebo", "power"))
    results["estimates"] = {"finite": bool(finite)}
    results = parent.ig._clean(results)
    for field in parent.RULE_FIELDS:
        if parent._get(results, field) is None:
            raise GateError(f"kill-rule field {field} is not a finite number")
    return results


def build(read: Read, half: frozenset[str], n_draws: int = parent.DRAWS) -> dict[str, Any]:
    """Read every input (restricted as it is read, and again here), then compute."""
    spend = restrict(parent.load_spending(read, half), half)
    panel = restrict(parent.load_mayor(read, half), half)
    return compute(panel, spend, n_draws)


def summarize(results: dict[str, Any]) -> str:
    c, pw = results["counts"], results["power"]
    # the parent's text reads `with_pre_share`; fill it so it runs, then replace that line
    shim = {**results, "counts": {**c, "with_pre_share": c["with_pre_change"]}}
    text = parent.summarize(shim).replace(
        "Gate of campaign 0026, step s1 (idea 0025).",
        "Gate of campaign 0026, fork f1 of step s1 (idea 0025), step s5.",
    )
    lines = []
    skip = False
    for line in text.split("\n"):
        if line.startswith("Races inside h:"):
            line = (
                f"Races inside h: {c['races_h']} (all races {c['races_all']}); with `share_lag` "
                f"{c['with_share_lag']}, with `pre_change` {c['with_pre_change']}."
            )
        if line == "## Power":
            lines += [line, ""]
            lines.append(
                "`pre_change` (culture share of years e-2 to e-1 minus the share of year e-3, "
                "the change form of the main outcome inside the pre-period) stands in for the "
                "term outcome and is scaled by the SD of the level share `pre_share`; no "
                f"spending of a term is read. SD of the re-flip draws {parent._fmt(pw['sd_b'])}; "
                f"MDE = 2.80 x SD = {parent._fmt(pw['mde'])}; SD of `pre_share` "
                f"{parent._fmt(pw['sd_y'])}; MDE in SD {parent._fmt(pw['mde_sd'])}; SD of "
                f"`pre_change` {parent._fmt(pw['sd_change'])}; mean {parent._fmt(pw['mean_y'])}."
            )
            skip = True
            continue
        if skip:
            if line.startswith("## "):
                skip = False
                lines += ["", line]
            continue
        lines.append(line)
    lines.append("- This is a fork result, not a finding.")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:

        def read(manifest: str, pattern: str, columns: list[str]) -> pl.DataFrame:
            remote = parent._paths(manifest, pattern)[0]
            local = Path(tmp) / Path(remote).name
            store.download(remote, local)
            frame = pl.read_parquet(local, columns=columns)
            local.unlink()
            return frame

        results = build(read, half)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
