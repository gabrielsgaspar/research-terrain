"""The RP9 main run: R2 (close races) and R1 (national design) and the declared readings (0033, s3).

Idea 0033 (`research/ideas/0033-rp9-reversal.md`), campaign
`research/campaigns/0033-rp9-reversal/campaign.md`, step s3; step s4 runs it through
`explore-run`. Decisions 0001, 0011 and 0017: the national exploration half only, every input
restricted to it right after it is read. The readers, exposures, race rows and CV function come
from the gate (`0033_rp9_gate.py`), the kernel, the re-flips and `ri_p` from
`0012_incumbency_gate.py`, `wls_cr1` and `holm` from `0014_link_main.py`; all are loaded, never
copied. The primary design and the two CVs are read from the gate's run record.

Does the incumbency effect of the 2020 cohort (re-run in 2024) grow with the RP9 money the town
government got? R2: the close-race interaction `win x z_pre_z`. R1: the national design
`z_nat_z x [e = 2020]`. Nothing on the exploration half is a finding.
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
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl
import pyfixest as pf

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.storage import GCSStore

REPO = Path(__file__).resolve().parents[1]
RECORDS = REPO / "research" / "explore-runs" / "0033"
RECORD_HEAD = "# 0033_rp9_gate, run "


def _load(name: str, file: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, REPO / "explore" / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses look the module up by name
    spec.loader.exec_module(module)
    return module


gate = _load("rp9_main_gate", "0033_rp9_gate.py")
ig = _load("rp9_main_0012", "0012_incumbency_gate.py")
lk = _load("rp9_main_0014", "0014_link_main.py")

H = ig.H
KERNEL = ig.KERNEL
DRAWS = ig.DRAWS  # 2,000, not the gate's 200
SEED = ig.SEED  # 20261122, not the gate's
GateError = ig.GateError
SWING = gate.SWING
BAR = gate.BAR
Z = 1.96
ALPHA = 0.05
LEAD_BOUND_SHARE = 0.036  # half of the effect worth knowing, per unit of CV
EFFECT_CLOSE_INDEX = 6  # `win x z_pre_z` in the close-race design
READ_COLUMNS_MAYOR = [*gate.READ_COLUMNS_MAYOR, "party_wins_next", "ln_pop"]
READ_COLUMNS_RP9 = gate.READ_COLUMNS_RP9
NATIONAL_ELECTIONS = gate.NATIONAL_ELECTIONS
YEARS_STUDY = (2008, 2016, 2020)
CLOSE_REPORTED = {"all_paid": "z_pre_all", "agreed": "z_pre_agreed"}
NATIONAL_REPORTED = {"all_paid": "z_nat_all", "agreed": "z_nat_agreed"}
RESULT_KEYS = (
    "gate",
    "r2",
    "r1",
    "r2_robust",
    "r2b",
    "r2c",
    "event_study",
    "holm",
    "placebo",
    "reported_exposures",
    "share_of_swing",
    "reading",
    "estimates",
)
FINITE_BLOCKS = (
    "r2",
    "r1",
    "r2_robust",
    "r2b",
    "r2c",
    "event_study",
    "holm",
    "placebo",
    "reported_exposures",
)
NAN = float("nan")


# --- Small helpers


def _finite(value: Any) -> bool:
    return (
        isinstance(value, (int, float, np.integer, np.floating))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _normal_p(b: float, se: float) -> float:
    if not (_finite(b) and _finite(se)) or se <= 0:
        return NAN
    return math.erfc(abs(b / se) / math.sqrt(2.0))


def _est(b: float, se: float) -> dict[str, float]:
    """b, se, 95% interval and the normal clustered p."""
    ok = _finite(b) and _finite(se)
    return {
        "b": b,
        "se": se,
        "ci_low": b - Z * se if ok else NAN,
        "ci_high": b + Z * se if ok else NAN,
        "p_cluster": _normal_p(b, se),
    }


def _brief(est: dict[str, Any], keys: Sequence[str] = ("b", "se", "p_cluster")) -> dict[str, Any]:
    return {k: est[k] for k in keys}


# --- The gate's record


def gate_record(directory: Path) -> dict[str, Any]:
    """The primary design, the two flags and the two CVs of the largest `0033_rp9_gate` run.

    Takes the `<id>.md` files whose first line starts with the gate's heading and that have
    `<id>.json` beside them. Raises if there is none, if a value is missing or not finite, or if
    `primary` is "none".
    """
    found: dict[int, Path] = {}
    for md in Path(directory).glob("*.md"):
        if not md.stem.isdigit() or not md.with_suffix(".json").exists():
            continue
        lines = md.read_text(encoding="utf-8").splitlines()
        if lines and lines[0].startswith(RECORD_HEAD):
            found[int(md.stem)] = md.with_suffix(".json")
    if not found:
        raise GateError("there is no 0033_rp9_gate run record with a json beside it")
    run_id = max(found)
    power = json.loads(found[run_id].read_text(encoding="utf-8")).get("power") or {}
    primary = power.get("primary")
    if primary == "none":
        raise GateError(f"run {run_id}: power.primary is none; no design is powered")
    if primary not in ("close", "national"):
        raise GateError(f"run {run_id}: power.primary is missing or not close or national")
    out: dict[str, Any] = {"run_id": run_id, "primary": primary}
    for key in ("close_powered", "national_powered", "cv_close", "cv_nat"):
        if not _finite(power.get(key)):
            raise GateError(f"run {run_id}: power.{key} is missing or not finite")
        out[key] = float(power[key])
    for key in ("close_powered", "national_powered"):
        if out[key] not in (0.0, 1.0):
            raise GateError(f"run {run_id}: power.{key} is not 0 or 1")
        out[key] = int(out[key])
    return out


def check_cvs(rows: dict[str, Any], record: dict[str, Any]) -> dict[str, float]:
    """Recompute the two CVs with the gate's functions; raise if the record no longer holds."""
    spread = gate.cvs(rows)
    for key in ("cv_close", "cv_nat"):
        now, then = spread[key], record[key]
        if not abs(now - then) <= 1e-9 * max(1.0, abs(then)):
            raise GateError(
                f"{key} is {now!r} now and {then!r} in the gate's record (run "
                f"{record.get('run_id')}): the data or the code changed since the gate"
            )
    return {"cv_close": float(spread["cv_close"]), "cv_nat": float(spread["cv_nat"])}


# --- Reading


def load_inputs(
    read_mayor: Callable[[str, list[str]], pl.DataFrame],
    read_rp9: Callable[[list[str]], pl.DataFrame],
    half: frozenset[str],
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """The race panel (2008-2020, with `party_wins_next` and `ln_pop`) and the RP9 town-years.

    Each is restricted to the exploration half right after reading; only the listed columns are
    taken, even if a reader returns more.
    """

    def only(name: str, columns: list[str]) -> pl.DataFrame:
        return read_mayor(name, columns).select(columns)

    panel = ig.load_panel(only, half, list(READ_COLUMNS_MAYOR))
    panel = panel.filter(pl.col("election").is_in(list(NATIONAL_ELECTIONS)))
    columns = list(READ_COLUMNS_RP9)
    rp9 = restrict(read_rp9(columns).select(columns), half)
    return panel, rp9.with_columns(pl.col("cd_ibge").cast(pl.Utf8))


# --- R2: close races


def _codes(values: pl.Series) -> np.ndarray:
    return np.unique(values.to_numpy(), return_inverse=True)[1].astype(np.int64)


def close_design(
    margin: np.ndarray, win: np.ndarray, z: np.ndarray, ln_z: np.ndarray | None = None
) -> np.ndarray:
    """Intercept, margin, win, win x margin, z, z x margin, win x z, win x z x margin.

    With `ln_z`, two columns are added: `ln_pop_z` and `win x ln_pop_z`.
    """
    cols = [np.ones_like(margin), margin, win, win * margin, z, z * margin, win * z]
    cols.append(win * z * margin)
    if ln_z is not None:
        cols += [ln_z, win * ln_z]
    return np.column_stack(cols)


def _nan_est() -> dict[str, float]:
    return _est(NAN, NAN)


def r2_fit(
    rows: pl.DataFrame,
    exposure: str,
    draws: int = DRAWS,
    seed: int = SEED,
    with_ri: bool = True,
    with_pop: bool = False,
) -> dict[str, Any]:
    """`win x <exposure>_z` on the close rows of one election (both rows of each race inside h).

    Rows need a non-null exposure and a non-null `party_wins_next`; the exposure is standardised
    (ddof 1) over them. RI re-flips the races of this election only; the exposure stays as it is.
    With `with_pop`, `ln_pop_z` and `win x ln_pop_z` enter and rows with a null `ln_pop` leave.
    """
    data = rows.filter(pl.col(exposure).is_not_null())
    has_y = data.get_column("party_wins_next").is_not_null()
    n_null_y = int(data.height - has_y.sum())
    data = data.filter(has_y)
    if with_pop:
        data = data.filter(pl.col("ln_pop").is_not_null())
    margin = ig._col(data, "margin")
    win = data.get_column("win").fill_null(False).cast(pl.Float64).to_numpy()
    y = ig._col(data, "party_wins_next")
    z = gate.standardise(ig._col(data, exposure))
    ln_z = gate.standardise(ig._col(data, "ln_pop")) if with_pop else None
    w = ig.kernel_weights(margin, H, KERNEL)
    cluster = data.get_column("cd_ibge").to_numpy()
    x = close_design(margin, win, z, ln_z)
    beta, cov = lk.wls_cr1(x, y, w, cluster)
    var = float(cov[EFFECT_CLOSE_INDEX, EFFECT_CLOSE_INDEX]) if cov.size else NAN
    se = math.sqrt(var) if math.isfinite(var) and var >= 0 else NAN
    b = float(beta[EFFECT_CLOSE_INDEX]) if beta.size else NAN
    out: dict[str, Any] = {
        **_est(b, se),
        "n_rows": int(data.height),
        "n_towns": int(data.select("cd_ibge").n_unique()),
        "n_null_y": n_null_y,
    }
    if with_ri:
        out["ri_p"] = _ri_p(out["b"], margin, data, z, w, y, draws, seed)
    return out


def _ri_p(
    b: float,
    margin: np.ndarray,
    data: pl.DataFrame,
    z: np.ndarray,
    w: np.ndarray,
    y: np.ndarray,
    draws: int,
    seed: int,
) -> float:
    """Randomisation p of `win x z_z` under `draws` re-flips of the races of this sample."""
    if not _finite(b) or not np.isfinite(z).all() or margin.size <= EFFECT_CLOSE_INDEX + 2:
        return NAN
    race = _codes(data.get_column("cd_ibge"))
    signs = ig.sign_draws(int(race.max()) + 1 if race.size else 0, draws, seed)
    wy = w * y
    out = np.full(draws, np.nan)
    for i in range(draws):
        flipped, win = ig.flip(margin, race, signs[i])
        x = close_design(flipped, win.astype(float), z)
        beta = ig._solve(x.T @ (x * w[:, None]), x.T @ wy)
        if beta is not None:
            out[i] = float(beta[EFFECT_CLOSE_INDEX])
    return float(ig.ri_p(b, out))


# --- R1: national design


def r1_fit(rows: pl.DataFrame, exposure: str) -> dict[str, Any]:
    """`z_z x [e = 2008, 2016, 2020]` on the winner's row of each race (2012 is the base).

    Rows need a non-null exposure and `party_wins_next`; the exposure is standardised (ddof 1)
    over them. Fixed effects: town, state x election, party x election. CRV1 by town. Rows with a
    null state or party leave the fit (they have no fixed effect).
    """
    data = rows.filter(pl.col(exposure).is_not_null())
    has_y = data.get_column("party_wins_next").is_not_null()
    n_null_y = int(data.height - has_y.sum())
    data = data.filter(has_y)
    z = gate.standardise(ig._col(data, exposure))
    data = data.with_columns(pl.Series("z", z, dtype=pl.Float64))
    data = data.filter(pl.col("uf").is_not_null() & pl.col("party").is_not_null())
    out: dict[str, Any] = {
        "terms": {str(e): _nan_est() for e in YEARS_STUDY},
        "n_rows": int(data.height),
        "n_towns": int(data.select("cd_ibge").n_unique()),
        "n_null_y": n_null_y,
    }
    if data.height == 0 or not np.isfinite(data.get_column("z").to_numpy()).all():
        return out
    election = data.get_column("election")
    frame = pl.DataFrame(
        {
            "y": data.get_column("party_wins_next").cast(pl.Float64),
            **{
                f"z_{e}": data.get_column("z") * (election == e).cast(pl.Float64)
                for e in YEARS_STUDY
            },
            "town": _codes(data.get_column("cd_ibge")),
            "uf_election": _codes(data.get_column("uf") + "_" + election.cast(pl.Utf8)),
            "party_election": _codes(
                data.get_column("party").cast(pl.Utf8) + "_" + election.cast(pl.Utf8)
            ),
        }
    )
    formula = "y ~ z_2008 + z_2016 + z_2020 | town + uf_election + party_election"
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            model = pf.feols(formula, data=frame, vcov={"CRV1": "town"})
        coef, se = model.coef(), model.se()
        for e in YEARS_STUDY:
            out["terms"][str(e)] = _est(float(coef[f"z_{e}"]), float(se[f"z_{e}"]))
    except Exception:  # noqa: BLE001  pyfixest raises many types; a failed fit is NaN
        pass
    return out


def r1_block(fit: dict[str, Any]) -> dict[str, Any]:
    term = fit["terms"]["2020"]
    return {
        **term,
        "n_rows": fit["n_rows"],
        "n_towns": fit["n_towns"],
        "n_null_y": fit["n_null_y"],
    }


# --- Effects, Holm, placebo, share, readings


def effects(cv_close: float, cv_nat: float) -> dict[str, float]:
    """The effects worth knowing: 0.072 x CV of each design's exposure."""
    return {"effect_close": BAR * cv_close, "effect_national": BAR * cv_nat}


def holm_block(
    r2_ri_p: float, r1_p: float, close_powered: int, national_powered: int
) -> dict[str, Any]:
    """Holm over R2's randomisation p and R1's clustered p if both designs are powered."""
    if close_powered == 1 and national_powered == 1:
        adjusted = lk.holm([r2_ri_p, r1_p])
        return {"applied": True, "r2": adjusted[0], "r1": adjusted[1]}
    return {"applied": False, "r2": r2_ri_p, "r1": r1_p}


def lead_fail(lead_b: float, lead_p: float, bound: float, primary: str) -> tuple[int, int]:
    """(`lead_fail_any`, `lead_fail`): |lead b| > bound and lead p < 0.05; the second needs R1."""
    ok = _finite(lead_b) and _finite(lead_p) and _finite(bound)
    fail_any = int(ok and abs(lead_b) > bound and lead_p < ALPHA)
    return fail_any, fail_any if primary == "national" else 0


def placebo_block(
    event_study: dict[str, dict[str, float]], cv_nat: float, primary: str
) -> dict[str, Any]:
    lead = event_study["2008"]
    bound = LEAD_BOUND_SHARE * cv_nat
    fail_any, fail = lead_fail(lead["b"], lead["p"], bound, primary)
    return {
        "lead_b": lead["b"],
        "lead_se": lead["se"],
        "lead_p": lead["p"],
        "bound": bound,
        "lead_fail_any": fail_any,
        "lead_fail": fail,
    }


def share_of_swing(est: dict[str, Any], cv: float) -> dict[str, float]:
    """b and its interval ends over 0.216 x CV of the primary exposure (descriptive)."""
    scale = SWING * cv
    if not (_finite(scale) and scale > 0):
        return {"b": NAN, "ci_low": NAN, "ci_high": NAN}
    return {k: est[k] / scale if _finite(est[k]) else NAN for k in ("b", "ci_low", "ci_high")}


def _one_reading(d: dict[str, float], lead_ok: bool) -> dict[str, int]:
    """`supports`: b > 0, p < 0.05 (and no lead failure for R1); `against`: ci_high < effect."""
    supports = int(
        _finite(d["b"]) and _finite(d["p"]) and d["b"] > 0 and d["p"] < ALPHA and lead_ok
    )
    against = int(_finite(d["ci_high"]) and _finite(d["effect"]) and d["ci_high"] < d["effect"])
    return {"supports": supports, "against": against}


def readings(
    primary: str,
    close: dict[str, float],
    national: dict[str, float],
    lead_fail_any: int,
) -> dict[str, Any]:
    """The declared reading (idea 0033).

    `close` and `national` hold b, p (Holm p if applied), ci_high, effect and powered (0 or 1).
    `verdict` is the primary's: supports if only `supports` holds, against if only `against`.
    The other design's reading is reported under `secondary` only if it is powered.
    """
    designs = {"close": (close, True), "national": (national, lead_fail_any == 0)}
    own = _one_reading(designs[primary][0], designs[primary][1])
    other = "national" if primary == "close" else "close"
    secondary = None
    if designs[other][0]["powered"] == 1:
        secondary = _one_reading(designs[other][0], designs[other][1])
    if own["supports"] and not own["against"]:
        verdict = "supports"
    elif own["against"] and not own["supports"]:
        verdict = "against"
    else:
        verdict = "undecided"
    return {"primary": primary, **own, "verdict": verdict, "secondary": secondary}


# --- Results


def build_results(
    panel: pl.DataFrame,
    rp9: pl.DataFrame,
    record: dict[str, Any],
    draws: int = DRAWS,
    seed: int = SEED,
) -> dict[str, Any]:
    """Every number. Raises `GateError` if a recomputed CV differs from the gate's record."""
    towns, _ = gate.exposures(rp9)
    rows = gate.race_rows(panel, towns)
    cv = check_cvs(rows, record)  # before any outcome filter
    primary = record["primary"]
    eff = effects(cv["cv_close"], cv["cv_nat"])
    close20, close16, national = rows["close"][2020], rows["close"][2016], rows["national"]

    r2 = r2_fit(close20, "z_pre", draws, seed)
    r2_robust = r2_fit(close20, "z_pre", with_ri=False, with_pop=True)
    r2b = r2_fit(close20, "z_term", draws, seed)
    r2c = r2_fit(close16, "z_pre", draws, seed)
    r1_full = r1_fit(national, "z_nat")
    r1 = r1_block(r1_full)
    event_study = {
        e: {"b": t["b"], "se": t["se"], "p": t["p_cluster"]} for e, t in r1_full["terms"].items()
    }

    holm = holm_block(
        r2["ri_p"], r1["p_cluster"], record["close_powered"], record["national_powered"]
    )
    placebo = placebo_block(event_study, cv["cv_nat"], primary)
    if primary == "close":
        reported = {k: r2_fit(close20, name, with_ri=False) for k, name in CLOSE_REPORTED.items()}
        swing = share_of_swing(r2, cv["cv_close"])
    else:
        reported = {k: r1_block(r1_fit(national, name)) for k, name in NATIONAL_REPORTED.items()}
        swing = share_of_swing(r1, cv["cv_nat"])
    reading = readings(
        primary,
        {
            "b": r2["b"],
            "p": holm["r2"],
            "ci_high": r2["ci_high"],
            "effect": eff["effect_close"],
            "powered": record["close_powered"],
        },
        {
            "b": r1["b"],
            "p": holm["r1"],
            "ci_high": r1["ci_high"],
            "effect": eff["effect_national"],
            "powered": record["national_powered"],
        },
        placebo["lead_fail_any"],
    )
    results: dict[str, Any] = {
        "gate": {
            "run_id": record["run_id"],
            "primary": primary,
            "cv_close": cv["cv_close"],
            "cv_nat": cv["cv_nat"],
            "close_powered": record["close_powered"],
            "national_powered": record["national_powered"],
            **eff,
        },
        "r2": r2,
        "r1": r1,
        "r2_robust": _brief(r2_robust),
        "r2b": _brief(r2b, ("b", "se", "p_cluster", "ri_p")),
        "r2c": _brief(r2c, ("b", "se", "p_cluster", "ri_p")),
        "event_study": event_study,
        "holm": holm,
        "placebo": placebo,
        "reported_exposures": {k: _brief(v) for k, v in reported.items()},
        "share_of_swing": swing,
        "reading": reading,
    }
    finite = all(ig._all_finite(results[k]) for k in FINITE_BLOCKS)
    results["estimates"] = {"finite": bool(finite)}
    return ig._clean(results)


# --- Figure


def write_figure(results: dict[str, Any], path: Path) -> Path:
    """The event-study terms (2008, 2016, 2020, and 0 at 2012) with 95% intervals."""
    from terrain import style

    plt = style.configure()
    fig, ax = plt.subplots(figsize=style.WIDE)
    years = [2008, 2012, 2016, 2020]
    for i, year in enumerate(years):
        if year == 2012:
            ax.plot([i], [0.0], "o", color="grey")
            continue
        t = results["event_study"][str(year)]
        if t["b"] is None or t["se"] is None:
            continue
        ax.errorbar([i], [t["b"]], yerr=[Z * t["se"]], fmt="o", capsize=3, color="black")
    ax.axhline(0, color="grey", linewidth=0.7)
    ax.set_xticks(range(len(years)), [str(y) for y in years])
    ax.set_xlabel("election (2012 is the base)")
    ax.set_ylabel("z_nat_z x election: effect on party_wins_next")
    path.parent.mkdir(parents=True, exist_ok=True)
    return style.save_png(fig, path)


# --- Summary


def _f(value: Any, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def _row(name: str, v: dict[str, Any]) -> str:
    interval = f"[{_f(v['ci_low'])}, {_f(v['ci_high'])}]" if "ci_low" in v else ""
    cells = [name, _f(v["b"]), _f(v["se"]), interval, _f(v.get("p_cluster", v.get("p")))]
    cells += [_f(v.get("ri_p")), str(v.get("n_rows", "")), str(v.get("n_towns", ""))]
    cells.append(str(v.get("n_null_y", "")))
    return "| " + " | ".join(cells) + " |"


HEADER = [
    "| Estimate | b | SE | 95% interval | clustered p | RI p | rows | towns | null-Y rows |",
    "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
]


def summarize(results: dict[str, Any]) -> str:
    g, h, pl_, rd = results["gate"], results["holm"], results["placebo"], results["reading"]
    holm_text = (
        f"Holm p (over R2's randomisation p and R1's clustered p): R2 {_f(h['r2'])}, "
        f"R1 {_f(h['r1'])}."
        if h["applied"]
        else "Holm is not applied (not both designs are powered); each p is kept as it is."
    )
    lines = [
        "RP9 main run (idea 0033, campaign 0033 step s3): is the 2020 cohort's incumbency "
        "jump larger where the town hall got more RP9 money? On the national exploration half "
        f"only. All numbers finite: {results['estimates']['finite']}.",
        "",
        f"Gate record, run {g['run_id']}: primary design **{g['primary']}**; CV of z_pre on "
        f"2020 close rows {_f(g['cv_close'], 4)}, CV of z_nat on national rows "
        f"{_f(g['cv_nat'], 4)}; effects worth knowing {_f(g['effect_close'])} (close) and "
        f"{_f(g['effect_national'])} (national).",
        "",
        "## R2 and R1",
        "",
        *HEADER,
        _row("R2 close races: win x z_pre_z", results["r2"]),
        _row("R1 national: z_nat_z x [e = 2020]", results["r1"]),
        "",
        holm_text,
        "",
        "## Lead (2008) and event study",
        "",
        f"Lead b {_f(pl_['lead_b'])}, SE {_f(pl_['lead_se'])}, p {_f(pl_['lead_p'])}; bound "
        f"{_f(pl_['bound'])}. lead_fail_any = {pl_['lead_fail_any']}, lead_fail = "
        f"{pl_['lead_fail']} (only a national primary can fail).",
        "",
        "| Term (z_nat_z x election) | b | SE | p |",
        "| --- | --- | --- | --- |",
    ]
    for e in ("2008", "2016", "2020"):
        t = results["event_study"][e]
        lines.append(f"| {e} | {_f(t['b'])} | {_f(t['se'])} | {_f(t['p'])} |")
    r2b, r2c, rob = results["r2b"], results["r2c"], results["r2_robust"]
    lines += [
        "",
        "## Secondary fits (reported, not tested)",
        "",
        "| Fit | b | SE | clustered p | RI p |",
        "| --- | --- | --- | --- | --- |",
        f"| R2b: z_term in place of z_pre | {_f(r2b['b'])} | {_f(r2b['se'])} "
        f"| {_f(r2b['p_cluster'])} | {_f(r2b['ri_p'])} |",
        f"| R2c: 2016 races | {_f(r2c['b'])} | {_f(r2c['se'])} | {_f(r2c['p_cluster'])} "
        f"| {_f(r2c['ri_p'])} |",
        f"| R2 with ln_pop_z and win x ln_pop_z | {_f(rob['b'])} | {_f(rob['se'])} "
        f"| {_f(rob['p_cluster'])} | |",
    ]
    lines += [
        "",
        "R2b uses z_term, RP9 paid after the 2020 election, which may be caused by who won, so "
        "R2b is not a moderator test.",
        "",
        "## Reported exposures for the primary (no Holm, no reading)",
        "",
        "| Exposure | b | SE | clustered p |",
        "| --- | --- | --- | --- |",
    ]
    for name, v in results["reported_exposures"].items():
        lines.append(f"| {name} | {_f(v['b'])} | {_f(v['se'])} | {_f(v['p_cluster'])} |")
    s = results["share_of_swing"]
    lines += [
        "",
        f"Share of the swing (b / (0.216 x CV of the primary exposure)): {_f(s['b'])} "
        f"[{_f(s['ci_low'])}, {_f(s['ci_high'])}] under a linear dose; descriptive.",
        "",
        "## The reading (declared in idea 0033 before any run)",
        "",
        f"Primary {rd['primary']}: supports {rd['supports']}, against {rd['against']}: verdict "
        f"**{rd['verdict']}**. Secondary design: "
        + (
            "not powered, not reported."
            if rd["secondary"] is None
            else f"supports {rd['secondary']['supports']}, against {rd['secondary']['against']}."
        ),
        "",
        "## Caveats",
        "",
        "- Z_pre is not random (RP9 went to allies and to small towns), so a positive R2 says "
        "the incumbency effect is larger in RP9 towns, not that RP9 caused it.",
        "- R1 credits to RP9 anything else that changed in 2024 with RP9 exposure, above all "
        "alignment with the president's coalition, so it is exploratory.",
        "- RP9 not paid to town governments (about 78% of RP9 paid) is not in the exposures.",
        "- Nothing here is a finding.",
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

        def fetch(manifest_name: str, pattern: str, columns: list[str]) -> pl.DataFrame:
            remote = ig._paths(manifest_name, pattern)[0]
            local = Path(tmp) / Path(remote).name
            store.download(remote, local)
            frame = pl.read_parquet(local, columns=columns)
            local.unlink()
            return frame

        def read_mayor(name: str, columns: list[str]) -> pl.DataFrame:
            return fetch("mayor_incumbency_panel", rf"{name}\.parquet$", columns)

        def read_rp9(columns: list[str]) -> pl.DataFrame:
            return fetch("rp9_panel", r"town_year\.parquet$", columns)

        panel, rp9 = load_inputs(read_mayor, read_rp9, half)
    results = build_results(panel, rp9, record)
    write_figure(results, args.out_dir / "figures" / "event_study.png")
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
