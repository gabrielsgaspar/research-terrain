"""Idea 0012's registered analysis, `0012_incumbency_curse`.

Plan: confirm/pap/0012-incumbency-curse.md.

The design is run 45252259366's (`explore/0012_incumbency_main.py`, campaign 0014, step
s4), ported unchanged through `frozen.py`: close mayoral races, triangular kernel, h =
0.135, a local linear fit per election (intercept, slope, slope change) with one `win`
coefficient per group of elections, weighted least squares, standard errors clustered by
municipality (CR1), and randomisation inference by re-flipping races (2,000 draws, seed
20261122).

- H1, primary and the only confirmatory estimate: Y = `party_wins_next` (the party of the
  finalist wins the mayoralty at e+4), the effect for the 2020 cohort minus the effect for
  2008-2016 pooled. Alpha 0.05; predicted sign positive.
- Secondary, never confirmatory: S1 (each election 2004-2020, and 2004-2012 pooled), S2
  (`finalist_wins_next`, eligible finalists), S3 (party and finalist run again), S4
  (connected parties), S5 (town money), and the run's six robustness fits (their p values
  are clustered, not randomisation, p values).
- Added with the plan, through `frozen_checks.py`: R2 (the 2016 cohort and 2020 minus 2016)
  and R3 (like for like with Klasnja and Titiunik) from run 46453391050
  (`explore/0012_curse_rivals.py`); the gate's balance and lagged-outcome placebo (run
  45246860634, `explore/0012_incumbency_gate.py`); and the H1 contrast with the lagged
  outcome as Y (`placebo_lag_diff`). The plan's four declared secondary estimates
  (`DECLARED`) are Holm-adjusted together; the adjusted p's are the values `holm_<row>`.

Treatment. Idea 0012 is national (decision 0011): the analysis is registered with
`national=True`, so the runner gives it both confirmation halves. The confirmation half's
rows of `mayor_incumbency_panel`, margins included, live only under `sealed/outcomes/`
(decision 0003). So the treatment is taken through `RunContext.assign` before any file is
read: one row per (election, municipality of the half) with `sign` = 1. In `confirm-run`
the runner negates `sign` for the races its coin flips swap; in `unblind` it comes back as
it is. After the panel is read, every row's margin is multiplied by its race's sign and
`win` = margin > 0. A swapped race is a race whose winner and loser change sides, the
same re-flip the randomisation inference uses. The flips depend only on the key and the
specification's hash, so assigning every (election, municipality) pair, with or without a
race, gives each race the flip it would get on its own.

Determinism: fixed input files (each checked against its SHA-256 in the build manifest),
a fixed re-flip seed, and a shuffle seed fixed by the specification's hash.
"""

from __future__ import annotations

import hashlib
import json
import re
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from terrain import confirm
from terrain.registered.r0012 import frozen as fz
from terrain.registered.r0012 import frozen_checks as fc

REPO = Path(__file__).resolve().parents[4]
MANIFESTS = REPO / "data" / "manifests" / "build"
ANALYSIS = "0012_incumbency_curse"
DATASET = "mayor_incumbency_panel"
ALPHA = 0.05
SPEC_FIELDS: dict[tuple[str, ...], Any] = {
    ("predicted_sign",): "positive",
    ("outcome", "dataset"): DATASET,
    ("outcome", "variable"): "party_wins_next",
    ("outcome", "window"): "term_years",
    ("treatment", "design"): "close_pair_swap",
    ("exposure",): "party_won_race",
    ("fixed_effects",): ["election"],
    ("inference", "method"): "randomisation",
    ("inference", "cluster"): "municipality",
    ("params",): {"h": fz.H, "kernel": fz.KERNEL, "ri_seed": fz.SEED, "alpha": ALPHA},
}
MIN_DRAWS = 100
# The plan's declared secondary estimates, Holm-adjusted together (section 6).
DECLARED = ("s2_diff", "r2_2016_minus_pre", "r2_2020_minus_2016", "r3_incumbent_triangular")


@dataclass(frozen=True)
class Settings:
    draws: int


# --- Reading


def panel_paths(key: str, manifests: Path | None = None) -> list[tuple[str, str]]:
    """(path, sha256) of `panel_<election>.parquet` for every election, in election order.

    `key` is the manifest's `files` (exploration half) or `sealed_files` (confirmation half).
    """
    folder = MANIFESTS if manifests is None else manifests
    data = json.loads((folder / f"{DATASET}.json").read_text(encoding="utf-8"))
    out = []
    for e in fz.ELECTIONS:
        hits = [
            (f["path"], f["sha256"])
            for f in data.get(key, [])
            if re.search(rf"/panel_{e}\.parquet$", f["path"])
        ]
        if len(hits) != 1:
            raise confirm.ConfirmError(f"{DATASET}: {len(hits)} {key} entries for panel_{e}")
        out.append(hits[0])
    return out


def read_panel(
    download: Callable[[str, Path], None],
    restrict: Callable[[pl.DataFrame], pl.DataFrame],
    paths: list[tuple[str, str]],
    tmp: Path,
) -> tuple[pl.DataFrame, int]:
    """The five panels with the main run's columns, each restricted to the half.

    Each file must match the SHA-256 its manifest records. Returns the panel and the number
    of rows the restriction dropped (0 when the files hold only the half).
    """
    parts, dropped = [], 0
    for remote, sha in paths:
        local = tmp / Path(remote).name
        download(remote, local)
        if hashlib.sha256(local.read_bytes()).hexdigest() != sha:
            local.unlink()
            raise confirm.ConfirmError(f"{remote} does not match its manifest's SHA-256")
        frame = pl.read_parquet(local, columns=fz.MAIN_COLUMNS)
        local.unlink()
        kept = restrict(frame)
        dropped += frame.height - kept.height
        parts.append(
            kept.with_columns(pl.col("cd_ibge").cast(pl.Utf8), pl.col("election").cast(pl.Int64))
        )
    return pl.concat(parts, how="vertical_relaxed"), dropped


# --- The treatment


def assignment_table(municipalities: frozenset[str]) -> pl.DataFrame:
    """One row per (election, municipality of the half), `sign` = 1.0."""
    codes = sorted(municipalities)
    return pl.DataFrame(
        {
            "election": [e for e in fz.ELECTIONS for _ in codes],
            "cd_ibge": [c for _ in fz.ELECTIONS for c in codes],
            "sign": [1.0] * (len(codes) * len(fz.ELECTIONS)),
        },
        schema={"election": pl.Int64, "cd_ibge": pl.Utf8, "sign": pl.Float64},
    )


def apply_signs(panel: pl.DataFrame, signs: pl.DataFrame) -> tuple[pl.DataFrame, int]:
    """Margins times their race's sign, and `win` = margin > 0. Returns the panel and the
    number of races whose sides were swapped. A row without a sign stops the run."""
    out = panel.join(signs, on=["election", "cd_ibge"], how="left")
    if out["sign"].null_count():
        raise confirm.ConfirmError("a panel race has no assigned treatment")
    swapped = out.filter(pl.col("sign") < 0).select("election", "cd_ibge").unique().height
    out = out.with_columns((pl.col("margin").cast(pl.Float64) * pl.col("sign")).alias("margin"))
    out = out.with_columns((pl.col("margin") > 0).alias("win")).drop("sign")
    return out, swapped


# --- The analysis


def analyse_panel(panel: pl.DataFrame, draws: int) -> dict[str, Any]:
    """Run 45252259366's estimates on `panel`, with `draws` re-flips (seed 20261122)."""
    signs = fz.sign_draws(fz.n_races(panel), draws, fz.SEED)
    table, results = fz.build_results(panel, signs)
    inside = table.filter(
        pl.Series(fz.kernel_weights(fz._col(table, "margin"), fz.H, fz.KERNEL) > 0)
    )
    results["races_h"] = {
        f"e{e}": int(inside.filter(pl.col("election") == e)["race"].n_unique())
        for e in fz.ELECTIONS
    }
    results["panel"] = {"rows": int(table.height), "races": int(fz.n_races(table))}
    results["r2"] = fz._clean(fc.r2_outcome(table, "party_wins_next", signs))
    results["r3"] = fz._clean(fc.r3_estimates(table, signs))
    results["balance"] = fz._clean(fc.balance_at(table, signs, fz.H, fz.KERNEL))
    results["placebo"] = fz._clean(fc.placebo_at(table, signs, fz.H))
    lag = fz.h1_difference(table, fc.STAND_IN, signs)
    results["placebo_lag_diff"] = fz._clean(
        {**fz._fields(lag, fz.DIFF_FIELDS), "b_pre": lag["b_pre"], "b_post": lag["b_post"]}
    )
    return results


# --- The ledger's numbers


def _num(value: Any) -> float | None:
    if value is None:
        return None
    value = float(value)
    return value if np.isfinite(value) else None


def _row(
    name: str,
    est: dict[str, Any],
    p: str | None = "ri_p",
    mean: bool = False,
    confirmatory: bool = False,
) -> dict[str, Any]:
    row = {
        "name": name,
        "estimate": _num(est.get("b")),
        "p_value": _num(est.get(p)) if p else None,
        "confirmatory": confirmatory,
        "clustered_se": _num(est.get("se")),
    }
    if mean:
        row["mean_y"] = _num(est.get("mean_y"))
    return row


def _elections(prefix: str, block: dict[str, Any]) -> list[dict[str, Any]]:
    rows = [_row(f"{prefix}_diff", block["diff"])]
    rows += [_row(f"{prefix}_{k}", v, mean=True) for k, v in block["by_election"].items()]
    return rows


def ledger_results(results: dict[str, Any]) -> dict[str, Any]:
    """The results as `terrain.confirm.validate_results` takes them: numbers and names only.

    `h1_diff` is the only confirmatory estimate. Every other row is secondary.
    """
    h1 = results["h1"]
    est: list[dict[str, Any]] = [
        _row("h1_diff", h1["diff"], confirmatory=True),
        {"name": "h1_b_pre", "estimate": _num(h1["b_pre"]), "p_value": None, "confirmatory": False},
        {
            "name": "h1_b_post",
            "estimate": _num(h1["b_post"]),
            "p_value": None,
            "confirmatory": False,
        },
    ]
    s1 = results["s1"]
    est += [_row(f"s1_{k}", v, mean=True) for k, v in s1["by_election"].items()]
    est.append(_row("s1_pooled_2004_2012", s1["pooled_2004_2012"]))
    est += _elections("s2", results["s2"])
    est += _elections("s3_party_runs", results["s3"]["party_runs"])
    est += _elections("s3_finalist_runs", results["s3"]["finalist_runs"])
    s4 = results["s4"]
    est.append(_row("s4_diff", s4["diff"]))
    est += [
        {"name": f"s4_{g}", "estimate": _num(b), "p_value": None, "confirmatory": False}
        for g, b in s4["b"].items()
    ]
    for e, states in s4["cells"].items():
        est += [_row(f"s4_{e}_{state}", v, p=None) for state, v in states.items()]
    s5 = results["s5"]
    est += [
        _row(f"s5_{k}", s5[k]) for k in ("e2016_total", "e2020_total", "e2020_pix", "diff_total")
    ]
    est += [_row(f"rob_{k}", v, p="p_cluster") for k, v in results["robustness"].items()]
    r2, r3 = results["r2"], results["r3"]
    est.append(_row("r2_2016_minus_pre", r2["d2016_minus_pre"]))
    est.append(_row("r2_2020_minus_2016", r2["d2020_minus_2016"]))
    est += [
        {"name": f"r2_b_{k}", "estimate": _num(b), "p_value": None, "confirmatory": False}
        for k, b in r2["b"].items()
    ]
    for sample, short in (("incumbent_party", "incumbent"), ("all_rows", "all")):
        est += [_row(f"r3_{short}_{k}", r3[sample][k]) for k in ("triangular", "uniform_10pct")]
    est.append(_row("placebo_lag_diff", results["placebo_lag_diff"]))
    placebo = results["placebo"]
    est.append(_row("placebo_lag_pooled", placebo))
    est += [
        {
            "name": f"placebo_lag_{e}",
            "estimate": _num(v["b"]),
            "p_value": None,
            "confirmatory": False,
            "clustered_se": _num(v["se"]),
        }
        for e, v in placebo["by_election"].items()
    ]
    balance = results["balance"]
    est += [_row(f"balance_{k}", v) for k, v in balance["covariates"].items()]

    counts: dict[str, int] = {
        "panel_rows": results["panel"]["rows"],
        "panel_races": results["panel"]["races"],
        "h1_rows": h1["n_units"],
        "h1_races": h1["n_races"],
        "h1_null_y": h1["n_null_y"],
        "s2_rows": results["s2"]["diff"]["n_units"],
        "s2_races": results["s2"]["diff"]["n_races"],
        "s4_rows": s4["n_units"],
        "s5_races_dropped_bench": s5["n_races_dropped_bench"],
        "s5_null_y": s5["n_null_y"],
        "rob_controls_null": results["robustness"]["controls_fe"]["n_null_controls"],
        "federation_rows_2020": results["counts"]["federation_rows_2020"],
        "estimates_finite": int(bool(results["estimates"]["finite"])),
        "r2_rows": r2["d2016_minus_pre"]["n_units"],
        "r2_races": r2["d2016_minus_pre"]["n_races"],
        "r3_incumbent_rows": r3["incumbent_party"]["triangular"]["n_units"],
        "r3_incumbent_races_no_row": r3["incumbent_party"]["races_no_row"],
        "r3_incumbent_races_two_rows": r3["incumbent_party"]["races_two_rows"],
        "r3_all_rows": r3["all_rows"]["triangular"]["n_units"],
        "placebo_lag_diff_rows": results["placebo_lag_diff"]["n_units"],
        "placebo_lag_pooled_rows": placebo["n_units"],
        "checks_finite": int(
            all(
                fz._all_finite(results[k])
                for k in ("r2", "r3", "balance", "placebo", "placebo_lag_diff")
            )
        ),
    }
    if placebo["fail"] is not None:
        counts["placebo_fail"] = int(placebo["fail"])
    counts.update(
        {f"balance_{k}_rows": int(v["n_units"]) for k, v in balance["covariates"].items()}
    )
    counts.update({f"races_h_{k}": n for k, n in results["races_h"].items()})
    for key in ("rows_outside_half", "races_swapped", "draws"):
        if key in results:
            counts[key] = int(results[key])
    values: dict[str, float | None] = {"h": fz.H, "alpha": ALPHA, "ri_seed": float(fz.SEED)}
    values["balance_omnibus_p"] = _num(balance["omnibus_p"])
    values.update(holm_values(est))
    return {"estimates": est, "counts": counts, "values": values}


def holm_values(estimates: list[dict[str, Any]]) -> dict[str, float | None]:
    """`holm_<row>`: the Holm-adjusted p of each declared secondary estimate (`DECLARED`).

    The adjustment is the rivals script's `holm`; if any of the four p's is missing, every
    adjusted p is None.
    """
    by_name = {e["name"]: e["p_value"] for e in estimates}
    p = [by_name[name] for name in DECLARED]
    adjusted = fc.holm([float("nan") if v is None else v for v in p])
    return {f"holm_{name}": _num(v) for name, v in zip(DECLARED, adjusted, strict=True)}


def check_spec(spec: dict[str, Any]) -> Settings:
    """The specification's fields must describe what this analysis does."""
    for path, wanted in SPEC_FIELDS.items():
        value: Any = spec
        for key in path:
            value = value.get(key) if isinstance(value, dict) else None
        if value != wanted:
            raise confirm.ConfirmError(
                f"{'.'.join(path)} must be {wanted!r} for {ANALYSIS}, not {value!r}"
            )
    draws = spec["inference"].get("draws")
    if not isinstance(draws, int) or isinstance(draws, bool) or draws < MIN_DRAWS:
        raise confirm.ConfirmError(
            f"inference.draws must be a whole number of at least {MIN_DRAWS}"
        )
    return Settings(draws=draws)


@confirm.register(ANALYSIS, national=True)
def analyse(ctx: confirm.RunContext) -> dict[str, Any]:
    """The registered entry point: both confirmation halves, through `ctx`."""
    settings = check_spec(dict(ctx.spec))
    if not ctx.national:
        raise confirm.ConfirmError(f"{ANALYSIS} runs on the national confirmation half only")
    signs = ctx.assign(
        assignment_table(ctx.municipalities),
        key=("election", "cd_ibge"),
        side_columns=(),
        negate=("sign",),
    )
    with tempfile.TemporaryDirectory() as tmp:
        panel, dropped = read_panel(
            ctx.download, ctx.restrict, panel_paths("sealed_files"), Path(tmp)
        )
    panel, swapped = apply_signs(panel, signs)
    results = analyse_panel(panel, settings.draws)
    results.update(rows_outside_half=dropped, races_swapped=swapped, draws=settings.draws)
    return ledger_results(results)
