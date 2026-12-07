"""Main run of idea 0036: new disaster-risk instruments after extreme rain (campaign 0035, s3).

Idea 0036 (`research/ideas/0036-munic-adaptation-after-rain.md`, "Prediction", "Design", kill
criterion k3), campaign `research/campaigns/0035-munic-adaptation/campaign.md`, step s3; its run is
step s4. Decisions 0001 and 0011: the national exploration half only, every frame restricted
right after it is read. Data contracts: `data/contracts/munic_risk_panel.md` and
`data/contracts/mayor_incumbency_panel.md`.

The gate (`0036_munic_gate.py`) and `0012_incumbency_gate.py` are loaded, not copied. The gate's run
record gives the number of known rows per pair; the script stops if its own count differs. Every
rule of idea 0036 was set after seeing a related outcome (R-POSTHOC, R-RULES): this run is not a
test, nothing here is a finding, and the idea may never be registered for confirmation.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import sys
import tempfile
import warnings
from collections.abc import Callable
from pathlib import Path
from typing import Any

import polars as pl

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.storage import GCSStore

_REPO = Path(__file__).resolve().parents[1]
RECORDS = _REPO / "research" / "explore-runs" / "0036"
RECORD_HEAD = "# 0036_munic_gate, run"


def _load(name: str, file: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, _REPO / "explore" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


gate = _load("munic_main_gate", "0036_munic_gate.py")
gate12 = _load("munic_main_gate12", "0012_incumbency_gate.py")

PAIRS = gate.PAIRS
known_rows = gate.known_rows
check_pairs = gate.check_pairs
_paths = gate12._paths

# The only columns read. No `n_lost` or `held_now`; no `*_next` column of the mayor panel.
CHANGES_COLUMNS = [
    "cd_ibge",
    "edition",
    "prev_edition",
    "items_valid",
    "window_start",
    "window_end",
    "window_months",
    "months_above_p99",
    "max_ratio",
    "exposed",
    "held_prev",
    "n_new",
    "any_new",
]
MAYOR_COLUMNS = ["election", "cd_ibge", "win", "finalist_eligible"]
MAYOR_ELECTIONS = {2012: "2013_2017", 2016: "2017_2020", 2020: "2020_2025"}
ELECTION_WINDOW = {"2013_2017": 1, "2017_2020": 0, "2020_2025": 1}
Z = 1.959964
ALPHA = 0.05
BAR_PP = 5.0
NAN = float("nan")
MAIN_FORMULA = "any_new ~ exposed + held_prev | state_pair"


class MainError(ValueError):
    """The gate's record is missing or wrong, or the data no longer match it."""


# --- The gate's record


def _finite_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def gate_record(directory: Path) -> dict[str, Any]:
    """`run_id` and `n_known` per pair key of the largest `0036_munic_gate` run record.

    Takes the `<id>.md` files whose first line starts with the gate's heading and that have
    `<id>.json` beside them. Raises if there is none, or a value is missing or not finite.
    """
    found: dict[int, Path] = {}
    for md in Path(directory).glob("*.md"):
        if not md.stem.isdigit() or not md.with_suffix(".json").exists():
            continue
        lines = md.read_text(encoding="utf-8").splitlines()
        if lines and lines[0].startswith(RECORD_HEAD):
            found[int(md.stem)] = md.with_suffix(".json")
    if not found:
        raise MainError("there is no 0036_munic_gate run record with a json beside it")
    run_id = max(found)
    data = json.loads(found[run_id].read_text(encoding="utf-8"))
    exposure = data.get("exposure") or {}
    n_known: dict[str, int] = {}
    for key in PAIRS:
        value = (exposure.get(key) or {}).get("n_known")
        if not _finite_number(value):
            raise MainError(f"run {run_id}: exposure.{key}.n_known is missing or not finite")
        n_known[key] = int(value)
    return {"run_id": run_id, "n_known": n_known}


# --- Reading and preparing the data


def load(
    read: Callable[[str, list[str]], pl.DataFrame], half: frozenset[str]
) -> tuple[pl.DataFrame, dict[int, pl.DataFrame]]:
    """The changes file and the three mayor panels, each restricted right after it is read."""
    changes = restrict(read("munic_risk_changes", list(CHANGES_COLUMNS)), half)
    panels = {e: restrict(read(f"panel_{e}", list(MAYOR_COLUMNS)), half) for e in MAYOR_ELECTIONS}
    return changes, panels


def _pair_of(edition: int) -> str:
    for key, spec in PAIRS.items():
        if spec["edition"] == edition:
            return key
    raise MainError(f"edition {edition} is in no pair")


def prepare(changes: pl.DataFrame, record: dict[str, Any]) -> pl.DataFrame:
    """Known rows of the three pairs, checked against the gate's record, with the fit columns."""
    check_pairs(changes)
    parts = []
    for key, spec in PAIRS.items():
        known = known_rows(changes.filter(pl.col("edition") == spec["edition"]))
        if known.height != record["n_known"][key]:
            raise MainError(
                f"pair {key}: {known.height} known rows, but the gate's run {record['run_id']} "
                f"has {record['n_known'][key]} (the data or the code changed since the gate)"
            )
        parts.append(known.with_columns(pl.lit(key).alias("pair")))
    rows = pl.concat(parts)
    for column in ("any_new", "held_prev"):
        nulls = int(rows[column].is_null().sum())
        if nulls:
            raise MainError(f"{nulls} known rows have a null {column}")
    return rows.with_columns(
        pl.col("any_new").cast(pl.Float64),
        pl.col("exposed").cast(pl.Float64),
        pl.col("held_prev").cast(pl.Float64),
        pl.col("cd_ibge").cast(pl.Utf8).str.slice(0, 2).alias("state"),
    ).with_columns(
        (pl.col("state") + "_" + pl.col("pair")).alias("state_pair"),
        pl.col("pair").replace_strict(ELECTION_WINDOW, return_dtype=pl.Float64).alias("election"),
    )


# --- One fit


def _p(b: float, se: float) -> float:
    """Two-sided p from the normal."""
    if not (math.isfinite(b) and math.isfinite(se) and se > 0):
        return NAN
    return math.erfc(abs(b / se) / math.sqrt(2))


def fit(rows: pl.DataFrame, formula: str, terms: list[str]) -> dict[str, Any]:
    """`pyfixest.feols` clustered by `cd_ibge`: b, se and normal p of each term, and the rows.

    A fit that fails, or a term that is dropped, gives NaN.
    """
    out: dict[str, Any] = {"n_rows": rows.height, **{t: (NAN, NAN) for t in terms}}
    try:
        import pyfixest as pf

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            model = pf.feols(formula, data=rows, vcov={"CRV1": "cd_ibge"})
        coef, se = model.coef(), model.se()
        for t in terms:
            if t in coef.index:
                out[t] = (float(coef[t]), float(se[t]))
    except Exception:  # noqa: BLE001  pyfixest raises many types; a failed fit is NaN
        pass
    return out


def _pp(est: dict[str, Any], term: str, scale: float = 100.0) -> dict[str, float]:
    b, se = est[term]
    return {"b_pp": b * scale, "se_pp": se * scale, "p": _p(b, se)}


def _raw(est: dict[str, Any], term: str) -> dict[str, float]:
    b, se = est[term]
    return {"b": b, "se": se, "p": _p(b, se)}


# --- The reading


def reading(b_pp: float, p: float, ci_high_pp: float) -> dict[str, Any]:
    """`supports` (b > 0, p < 0.05), `against` (ci_high_pp < 5), the verdict; never a test."""
    supports = int(math.isfinite(b_pp) and math.isfinite(p) and b_pp > 0 and p < ALPHA)
    against = int(math.isfinite(ci_high_pp) and ci_high_pp < BAR_PP)
    if supports and not against:
        verdict = "supports"
    elif against and not supports:
        verdict = "against"
    else:
        verdict = "undecided"
    return {"supports": supports, "against": against, "verdict": verdict, "not_a_test": True}


# --- The mayor split


def mayor_match(rows: pl.DataFrame, panels: dict[int, pl.DataFrame]) -> tuple[pl.DataFrame, int]:
    """`can_run` on each known row from the winner of the election before its window.

    The winner is the panel's row with `win` true (2012 for 2013_2017, 2016 for 2017_2020, 2020
    for 2020_2025); `can_run` = `finalist_eligible` as 0/1. Rows whose town has no winner row or
    a null `finalist_eligible` are left out. Returns the matched rows and the count left out.
    """
    winners = []
    for election, key in MAYOR_ELECTIONS.items():
        panel = panels[election].with_columns(pl.col("cd_ibge").cast(pl.Utf8))
        won = panel.filter(pl.col("win").fill_null(False))
        dup = int((won.group_by("cd_ibge").len()["len"] > 1).sum())
        if dup:
            raise MainError(f"election {election}: {dup} towns have more than one winner row")
        winners.append(
            won.select(
                "cd_ibge",
                pl.lit(key).alias("pair"),
                pl.col("finalist_eligible").cast(pl.Float64).alias("can_run"),
            )
        )
    joined = rows.join(pl.concat(winners), on=["cd_ibge", "pair"], how="left")
    matched = joined.filter(pl.col("can_run").is_not_null())
    return matched, joined.height - matched.height


# --- Every number


def build_results(
    changes: pl.DataFrame, panels: dict[int, pl.DataFrame], record: dict[str, Any]
) -> dict[str, Any]:
    rows = prepare(changes, record)

    est = fit(rows, MAIN_FORMULA, ["exposed"])
    b, se = est["exposed"]
    b_pp, se_pp = b * 100, se * 100
    ok = math.isfinite(b_pp) and math.isfinite(se_pp)
    main = {
        "b_pp": b_pp,
        "se_pp": se_pp,
        "ci_low_pp": b_pp - Z * se_pp if ok else NAN,
        "ci_high_pp": b_pp + Z * se_pp if ok else NAN,
        "p": _p(b, se),
        "mde_pp_realised": 100 * 2.8 * se,
        "n_rows": rows.height,
        "n_towns": rows["cd_ibge"].n_unique(),
        "n_rows_by_pair": {k: int((rows["pair"] == k).sum()) for k in PAIRS},
        "n_exposed_by_pair": {
            k: int(rows.filter(pl.col("pair") == k)["exposed"].sum()) for k in PAIRS
        },
    }

    n_new = fit(rows, "n_new ~ exposed + held_prev | state_pair", ["exposed"])
    secondary: dict[str, Any] = {"n_new": _raw(n_new, "exposed")}
    for name in ("max_ratio", "months_above_p99"):
        sub = rows.filter(pl.col(name).is_not_null()).with_columns(pl.col(name).cast(pl.Float64))
        f = fit(sub, f"any_new ~ {name} + held_prev | state_pair", [name])
        secondary[name] = {**_pp(f, name), "n_rows": f["n_rows"]}
    f = fit(rows, "any_new ~ exposed + held_prev | cd_ibge + state_pair", ["exposed"])
    secondary["town_fe"] = {**_pp(f, "exposed"), "n_rows": f["n_rows"]}

    by_election = rows.with_columns((pl.col("exposed") * pl.col("election")).alias("exposed_x_el"))
    f = fit(
        by_election,
        "any_new ~ exposed + exposed_x_el + held_prev | state_pair",
        ["exposed", "exposed_x_el"],
    )
    split_election = {
        "exposed": _pp(f, "exposed"),
        "exposed_x_election": _pp(f, "exposed_x_el"),
        "n_rows": f["n_rows"],
    }

    matched, left_out = mayor_match(rows, panels)
    matched = matched.with_columns((pl.col("exposed") * pl.col("can_run")).alias("exposed_x_can"))
    f = fit(
        matched,
        "any_new ~ exposed + can_run + exposed_x_can + held_prev | state_pair",
        ["exposed", "can_run", "exposed_x_can"],
    )
    split_mayor = {
        "exposed": _pp(f, "exposed"),
        "can_run": _pp(f, "can_run"),
        "exposed_x_can_run": _pp(f, "exposed_x_can"),
        "n_rows": f["n_rows"],
        "n_rows_left_out": left_out,
    }

    finite = gate._all_finite({"m": main, "s": secondary, "e": split_election, "y": split_mayor})
    return gate._clean(
        {
            "gate": {"run_id": record["run_id"], "n_known": record["n_known"]},
            "main": main,
            "reading": reading(b_pp, main["p"], main["ci_high_pp"]),
            "secondary": secondary,
            "split_election": split_election,
            "split_mayor": split_mayor,
            "estimates": {"finite": finite},
        }
    )


# --- Summary


def _f(value: Any, digits: int = 4) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def _row(name: str, v: dict[str, Any], n_rows: Any = "") -> str:
    b, se = (v["b_pp"], v["se_pp"]) if "b_pp" in v else (v["b"], v["se"])
    return f"| {name} | {_f(b)} | {_f(se)} | {_f(v['p'])} | {n_rows} |"


def summarize(results: dict[str, Any]) -> str:
    g, m, rd, sec = results["gate"], results["main"], results["reading"], results["secondary"]
    se_, sm = results["split_election"], results["split_mayor"]
    head = ["| Estimate | b | SE | p | rows |", "| --- | --- | --- | --- | --- |"]
    lines = [
        "Main run of idea 0036 (campaign 0035, s3): national exploration half, three MUNIC "
        "edition pairs. Outcome `any_new`: the town reports at least one disaster-risk "
        "instrument it did not report at the earlier edition.",
        "",
        f"## The gate's counts (run {g['run_id']})",
        "",
        *[
            f"- {k}: {g['n_known'][k]} known rows, {m['n_rows_by_pair'][k]} used, "
            f"{m['n_exposed_by_pair'][k]} exposed"
            for k in PAIRS
        ],
        "",
        "## Main estimate (k3)",
        "",
        "`any_new ~ exposed + held_prev | state_pair`, standard errors clustered by town. "
        f"Effect of exposure: {_f(m['b_pp'])} pp (SE {_f(m['se_pp'])}), 95% interval "
        f"[{_f(m['ci_low_pp'])}, {_f(m['ci_high_pp'])}] pp against the bar of {BAR_PP:g} pp "
        f"(main.ci_high_pp), p = {_f(m['p'])}. {m['n_rows']} rows, {m['n_towns']} towns. "
        f"Realised MDE: {_f(m['mde_pp_realised'])} pp.",
        "",
        f"Reading: supports {rd['supports']}, against {rd['against']}: verdict "
        f"**{rd['verdict']}**. not_a_test is {str(rd['not_a_test']).lower()}.",
        "",
        "## Reported variants (b and SE in pp, except n_new in instruments)",
        "",
        *head,
        _row("n_new (instruments)", sec["n_new"], m["n_rows"]),
        _row("max_ratio", sec["max_ratio"], sec["max_ratio"]["n_rows"]),
        _row("months_above_p99", sec["months_above_p99"], sec["months_above_p99"]["n_rows"]),
        _row("town fixed effects", sec["town_fe"], sec["town_fe"]["n_rows"]),
        "",
        "## Descriptive splits",
        "",
        *head,
        _row("exposed, no election in window", se_["exposed"], se_["n_rows"]),
        _row("exposed x election window", se_["exposed_x_election"], se_["n_rows"]),
        _row("exposed, mayor cannot run", sm["exposed"], sm["n_rows"]),
        _row("can_run", sm["can_run"], sm["n_rows"]),
        _row("exposed x can_run", sm["exposed_x_can_run"], sm["n_rows"]),
        "",
        f"Mayor split: {sm['n_rows_left_out']} rows left out (no winner row or a null "
        "`finalist_eligible`). The splits are descriptive: the interaction's MDE is about "
        "8.5 pp and no claim rests on it.",
        "",
        f"All numbers finite (estimates.finite): {results['estimates']['finite']}.",
        "",
        "## Caveats",
        "",
        "- Exposure is not random: wet regions get more extreme months, and state-by-pair fixed "
        "effects compare towns within a state.",
        "- The 2017-2020 change of survey format is common to all towns and absorbed by the pair "
        "effects.",
        "- Every rule of idea 0036 was set after a related outcome was seen on both halves, so "
        "this run is not a test, nothing here is a finding, and the idea may never be "
        "registered for confirmation.",
    ]
    return "\n".join(lines)


# --- Entry point


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    record = gate_record(RECORDS)
    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:

        def read(name: str, columns: list[str]) -> pl.DataFrame:
            if name.startswith("panel_"):
                manifest = "mayor_incumbency_panel"
            else:
                manifest = "munic_risk_panel"
            remote = _paths(manifest, rf"{name}\.parquet$")[0]
            local = Path(tmp) / Path(remote).name
            store.download(remote, local)
            frame = restrict(pl.read_parquet(local, columns=columns), half)
            local.unlink()
            return frame

        changes, panels = load(read, half)
    results = build_results(changes, panels, record)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
