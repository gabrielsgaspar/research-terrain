"""The base main run: attention, money and votes of deputies in rain-shocked base towns (idea 0035).

Idea 0035 (`research/ideas/0035-disasters-in-the-base.md`), campaign
`research/campaigns/0036-disasters-in-the-base/campaign.md`, step s5; its run is step s6.
Decisions 0001, 0007 (Z = 2.8) and 0011: the national exploration half only, every town-level
frame restricted right after it is read. Data contract: `data/contracts/deputy_base_panel.md`.

Three outcomes, in the idea's order, each comparing the same deputy's shocked and unshocked base
towns: attention (`mention ~ shock | pair + dyear`, the primary and the only fit the kill rules
read), money (`paid_next_any`) and votes (`d_share`). Every fit is done twice, clustered two ways
by deputy and region and by deputy and town; `se_used` is the larger. The power pre-checks of the
gate (s3) are copied here, not imported. Exploration half only; nothing here is a finding until
the confirmation half.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import tempfile
import warnings
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl
import pyfixest as pf

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.storage import GCSStore

REPO = Path(__file__).resolve().parents[1]
MANIFESTS = REPO / "data" / "manifests" / "build"

INPUT_COLUMNS: dict[str, list[str]] = {
    "pair_years": [
        "t0",
        "deputy_id",
        "cd_ibge",
        "year",
        "rgint",
        "spoke",
        "mentions",
        "mention",
        "shock",
        "months_above_p99",
        "drought",
        "author_linked",
        "paid_now_any",
        "paid_next",
        "paid_next_any",
        "pix_next",
    ],
    "pairs": [
        "t0",
        "deputy_id",
        "cd_ibge",
        "rgint",
        "share_t0",
        "top_t0",
        "ran_t1",
        "share_t1",
        "d_share",
        "shock_term",
    ],
    # Used only for the pre-period intra-town-year correlation of the gate's money pre-check.
    "pre_pair_years": ["deputy_id", "cd_ibge", "year", "spoke", "mention"],
}
TOWN_FRAMES = ("pair_years", "pairs", "pre_pair_years")

Z = 2.8  # decision 0007
Z95 = 1.959964
WORTH_KNOWING = 0.25  # share of the base rate (idea 0035)
MONEY_MDE_MAX = 0.25
VOTE_MDE_MAX_PP = 1.0
LAST_MONEY_YEAR = 2024
BIG = 99.0
TOL = 1e-10
MAX_ROUNDS = 10_000
NAN = float("nan")

PAIR = ["t0", "deputy_id", "cd_ibge"]
DYEAR = ["deputy_id", "year"]
DTERM = ["t0", "deputy_id"]
PAIR_PRE = ["deputy_id", "cd_ibge"]
TOWN_YEAR = ["cd_ibge", "year"]

DECLARED_KEYS = ("attention", "main", "power", "attention_extra", "money", "votes", "estimates")


# --- Reading


def load_inputs(
    read: Callable[[str, list[str]], pl.DataFrame], half: frozenset[str]
) -> dict[str, pl.DataFrame]:
    """Read each file with exactly its listed columns; restrict each at once."""
    frames: dict[str, pl.DataFrame] = {}
    for name, columns in INPUT_COLUMNS.items():
        frame = read(name, list(columns))
        frames[name] = restrict(frame, half) if name in TOWN_FRAMES else frame
    return frames


# --- Fixed effects and the gate's pre-checks (copied from explore/0035_base_gate.py)


def _codes(frame: pl.DataFrame, columns: list[str]) -> np.ndarray:
    """Integer id of each row's group (the combination of `columns`)."""
    if frame.height == 0:
        return np.zeros(0, dtype=np.int64)
    keys = frame.select(
        pl.concat_str([pl.col(c).cast(pl.Utf8).fill_null("") for c in columns], separator="|")
    ).to_series()
    return np.unique(keys.to_numpy(), return_inverse=True)[1].astype(np.int64)


def demean(x: np.ndarray, codes: list[np.ndarray]) -> np.ndarray:
    """Remove the means of each grouping by alternating projections; no row is dropped."""
    out = np.asarray(x, dtype=float).copy()
    if out.size == 0:
        return out
    counts = [np.bincount(c) for c in codes]
    for _ in range(MAX_ROUNDS):
        moved = 0.0
        for c, n in zip(codes, counts, strict=True):
            means = np.bincount(c, weights=out) / n
            out -= means[c]
            moved = max(moved, float(np.abs(means).max()))
        if moved <= TOL:
            break
    return out


def r2_fe(x: np.ndarray, codes: list[np.ndarray]) -> float:
    """1 - var(x after the group means) / var(x); NaN with no rows or no variance in x."""
    x = np.asarray(x, dtype=float)
    if x.size == 0 or float(np.var(x)) == 0.0:
        return NAN
    return 1.0 - float(np.var(demean(x, codes))) / float(np.var(x))


def resid_sd(x: np.ndarray, codes: list[np.ndarray]) -> float:
    """Standard deviation (ddof 0) of x after the group means; NaN with no rows."""
    x = np.asarray(x, dtype=float)
    if x.size == 0:
        return NAN
    return float(np.std(demean(x, codes)))


def anova_icc(resid: np.ndarray, groups: np.ndarray) -> float:
    """One-way ANOVA intra-cluster correlation, floored at 0; 0 if k < 2 or N = k."""
    n = resid.size
    k = int(groups.max()) + 1 if n else 0
    if k < 2 or n == k:
        return 0.0
    sizes = np.bincount(groups).astype(float)
    means = np.bincount(groups, weights=resid) / sizes
    grand = float(resid.mean())
    msb = float((sizes * (means - grand) ** 2).sum()) / (k - 1)
    msw = float(((resid - means[groups]) ** 2).sum()) / (n - k)
    m0 = (n - float((sizes**2).sum()) / n) / (k - 1)
    denom = msb + (m0 - 1) * msw
    if denom == 0.0:
        return 0.0
    return max(0.0, (msb - msw) / denom)


def _flo(frame: pl.DataFrame, column: str) -> np.ndarray:
    return frame[column].cast(pl.Float64).to_numpy()


def _r2_is_one(r2: float) -> bool:
    return r2 >= 1.0 - 1e-12


def pre_block(pre_rows: pl.DataFrame) -> dict[str, Any]:
    """Pre-period base rate, spread and intra-town-year correlation (rows with a speech year)."""
    rows = pre_rows.filter(pl.col("spoke"))
    block: dict[str, Any] = {"n": rows.height, "base": NAN, "sd": NAN, "icc": NAN}
    if rows.height:
        mention = _flo(rows, "mention")
        codes = [_codes(rows, PAIR_PRE), _codes(rows, DYEAR)]
        resid = demean(mention, codes)
        block["base"] = float(mention.mean())
        block["sd"] = float(np.std(resid))
        block["icc"] = anova_icc(resid, _codes(rows, TOWN_YEAR))
    return block


def _shock_design(rows: pl.DataFrame, column: str, groups: list[list[str]]) -> dict[str, float]:
    """N, share s, R² of the shock on the effects, and F = 1 / sqrt(1 - R²)."""
    n = rows.height
    out = {"n": n, "shock_share": NAN, "r2": NAN, "f": NAN}
    if n == 0:
        return out
    shock = _flo(rows, column)
    s = float(shock.mean())
    out["shock_share"] = s
    if 0.0 < s < 1.0:
        r2 = r2_fe(shock, [_codes(rows, g) for g in groups])
        out["r2"] = r2
        out["f"] = math.inf if _r2_is_one(r2) else 1.0 / math.sqrt(1.0 - r2)
    return out


def _clustering(rows: pl.DataFrame, icc: float) -> tuple[float, float]:
    """m = mean rows per town-year, deff = 1 + (m - 1) x icc."""
    if rows.height == 0:
        return NAN, NAN
    m = rows.height / (int(_codes(rows, TOWN_YEAR).max()) + 1)
    return m, 1.0 + (m - 1.0) * icc


def _mde(design: dict[str, float], sd: float, deff: float) -> float:
    n, s, f = design["n"], design["shock_share"], design["f"]
    if n == 0 or not (0.0 < s < 1.0):
        return NAN
    return Z * sd * f * math.sqrt(deff) / math.sqrt(n * s * (1.0 - s))


def money_pre_check(pair_years: pl.DataFrame, pre: dict[str, Any]) -> dict[str, Any]:
    """The gate's money pre-check: spread of the shock year's own payments, never split by shock."""
    rows = pair_years.filter(pl.col("author_linked") & pl.col("shock").is_not_null())
    design = _shock_design(rows, "shock", [PAIR, DYEAR])
    _, deff = _clustering(rows, pre["icc"])
    base, sd = NAN, NAN
    if rows.height:
        paid = _flo(rows, "paid_now_any")
        base = float(paid.mean())
        sd = resid_sd(paid, [_codes(rows, PAIR), _codes(rows, DYEAR)])
    s = design["shock_share"]
    degenerate = (
        design["n"] == 0 or not (0.0 < s < 1.0) or _r2_is_one(design["r2"]) or not base > 0.0
    )
    share = BIG if degenerate else _mde(design, sd, deff) / base
    return {"mde_share_pre": share, "powered": 1 if share <= MONEY_MDE_MAX else 0}


def votes_pre_check(pairs: pl.DataFrame) -> dict[str, Any]:
    """The gate's vote pre-check: the election before the term only, design effect 1."""
    rows = pairs.filter(pl.col("ran_t1") & pl.col("shock_term").is_not_null())
    design = _shock_design(rows, "shock_term", [DTERM])
    sd = NAN
    if rows.height:
        sd = math.sqrt(2.0) * resid_sd(_flo(rows, "share_t0"), [_codes(rows, DTERM)])
    s = design["shock_share"]
    if design["n"] == 0 or not (0.0 < s < 1.0) or _r2_is_one(design["r2"]):
        mde_pp = BIG
    else:
        mde_pp = 100.0 * Z * sd * design["f"] / math.sqrt(design["n"] * s * (1.0 - s))
    return {"mde_pp_pre": mde_pp, "powered": 1 if mde_pp <= VOTE_MDE_MAX_PP else 0}


# --- Estimation


def _normal_p(b: float, se: float) -> float:
    if not (math.isfinite(b) and math.isfinite(se)) or se <= 0.0:
        return NAN
    return math.erfc(abs(b / se) / math.sqrt(2.0))


def _est(b: float, se_region: float, se_town: float) -> dict[str, float]:
    both = math.isfinite(se_region) and math.isfinite(se_town)
    se_used = max(se_region, se_town) if both else NAN
    return {
        "b": b,
        "se_region": se_region,
        "se_town": se_town,
        "se_used": se_used,
        "p": _normal_p(b, se_used),
    }


def _cells(rows: pl.DataFrame) -> dict[str, int]:
    """Rows, pairs, deputies and clusters a fit uses, counted before it runs (note N016)."""
    if rows.height == 0:
        return {"n": 0, "n_pairs": 0, "n_deputies": 0, "n_clusters_region": 0, "n_clusters_town": 0}
    return {
        "n": rows.height,
        "n_pairs": int(rows["pair"].n_unique()),
        "n_deputies": int(rows["deputy_id"].n_unique()),
        "n_clusters_region": int(rows["region_cluster"].n_unique()),
        "n_clusters_town": int(rows["town"].n_unique()),
    }


def fit(rows: pl.DataFrame, formula: str, terms: list[str]) -> dict[str, Any]:
    """`feols` twice (deputy x region, deputy x town clusters); the larger SE is `se_used`.

    `rows` carries `deputy_id`, `town` and `region_cluster` (`rgint_year` or `rgint`). A failed
    fit gives nulls and the reason in `error`.
    """
    out: dict[str, Any] = _cells(rows)
    out["terms"] = {t: _est(NAN, NAN, NAN) for t in terms}
    out["error"] = None
    if rows.height == 0:
        out["error"] = "no rows"
        return out
    needed = set(re.findall(r"\w+", formula)) | {"deputy_id", "town", "region_cluster"}
    data = rows.select([c for c in rows.columns if c in needed])
    try:
        got: dict[str, dict[str, float]] = {t: {} for t in terms}
        for key, other in (("se_region", "region_cluster"), ("se_town", "town")):
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                model = pf.feols(formula, data=data, vcov={"CRV1": f"deputy_id+{other}"})
            coef, se = model.coef(), model.se()
            for t in terms:
                got[t]["b"] = float(coef[t])
                got[t][key] = float(se[t])
            out["n_fit"] = int(model._N)  # ty: ignore[unresolved-attribute]  # pyfixest's row count
        out["terms"] = {t: _est(g["b"], g["se_region"], g["se_town"]) for t, g in got.items()}
    except Exception as exc:  # noqa: BLE001  pyfixest raises many types; a failed fit is null
        out["error"] = f"{type(exc).__name__}: {str(exc)[:120]}"
    return out


def _flat(result: dict[str, Any], term: str) -> dict[str, Any]:
    """The fit's cells and error beside one term's estimate."""
    keep = {k: v for k, v in result.items() if k != "terms"}
    return {**keep, **result["terms"][term]}


def _multi(result: dict[str, Any]) -> dict[str, Any]:
    keep = {k: v for k, v in result.items() if k != "terms"}
    return {**keep, "terms": result["terms"]}


def _share(value: float, base: float) -> float:
    """`value` as a share of the base rate; NaN if the base is 0 or not a number."""
    if not (math.isfinite(base) and base != 0.0 and math.isfinite(value)):
        return NAN
    return value / base


# --- Preparation


def prepare(frames: dict[str, pl.DataFrame]) -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    """Add ids, `shock_lead`, `ran_t1`, `top_t0` and `responded`; numeric columns for the fits."""
    py = frames["pair_years"].select(INPUT_COLUMNS["pair_years"])
    pr = frames["pairs"].select(INPUT_COLUMNS["pairs"])
    pre = frames["pre_pair_years"].select(INPUT_COLUMNS["pre_pair_years"])

    lead = (
        py.filter(pl.col("shock").is_not_null())
        .group_by(["cd_ibge", "year"])
        .agg(pl.col("shock").cast(pl.Float64).max().alias("shock_lead"))
        .with_columns((pl.col("year") - 1).alias("year"))
    )
    resp = py.group_by(PAIR).agg(
        (
            pl.col("mention").fill_null(False).any() | pl.col("paid_now_any").fill_null(False).any()
        ).alias("responded")
    )
    pair_attrs = pr.select(PAIR + ["ran_t1", "top_t0"]).rename(
        {"ran_t1": "ran_t1_pair", "top_t0": "top_t0_pair"}
    )
    py = py.join(lead, on=["cd_ibge", "year"], how="left").join(pair_attrs, on=PAIR, how="left")
    py = py.with_columns(
        pair=pl.Series(_codes(py, PAIR)),
        dyear=pl.Series(_codes(py, DYEAR)),
        town=pl.Series(_codes(py, ["cd_ibge"])),
        region_cluster=pl.Series(_codes(py, ["rgint", "year"])),
        shock_f=pl.col("shock").cast(pl.Float64),
        drought_f=pl.col("drought").cast(pl.Float64),
        mention_f=pl.col("mention").cast(pl.Float64),
        mentions_f=pl.col("mentions").cast(pl.Float64),
        months_f=pl.col("months_above_p99").cast(pl.Float64),
        paid_any_f=pl.col("paid_next_any").cast(pl.Float64),
        pix_any_f=(pl.col("pix_next") > 0).cast(pl.Float64),
        log_paid=(pl.col("paid_next").cast(pl.Float64) + 1.0).log(),
        ran_f=pl.col("ran_t1_pair").cast(pl.Float64),
        top_f=pl.col("top_t0_pair").cast(pl.Float64),
    ).with_columns(
        shock_x_ran=pl.col("shock_f") * pl.col("ran_f"),
        shock_x_top=pl.col("shock_f") * pl.col("top_f"),
    )

    pr = pr.join(resp, on=PAIR, how="left")
    pr = pr.with_columns(
        pair=pl.Series(_codes(pr, PAIR)),
        dterm=pl.Series(_codes(pr, DTERM)),
        town=pl.Series(_codes(pr, ["cd_ibge"])),
        region_cluster=pl.Series(_codes(pr, ["rgint"])),
        shock_term_f=pl.col("shock_term").cast(pl.Float64),
        responded_f=pl.col("responded").fill_null(False).cast(pl.Float64),
        d_share_f=pl.col("d_share").cast(pl.Float64),
    ).with_columns(shock_x_resp=pl.col("shock_term_f") * pl.col("responded_f"))
    return py, pr, pre


# --- Blocks


def attention_block(py: pl.DataFrame) -> tuple[dict, dict, dict, dict]:
    """Rows D: speech year and known shock. Returns attention, main, power, attention_extra."""
    rows = py.filter(pl.col("spoke") & pl.col("shock").is_not_null())
    base = float(rows["mention_f"].mean()) if rows.height else NAN  # ty: ignore[invalid-argument-type]
    result = fit(rows, "mention_f ~ shock_f | pair + dyear", ["shock_f"])
    attention = _flat(result, "shock_f") | {"base": base}
    b, se = attention["b"], attention["se_used"]
    z = Z95 * se
    main = {
        "effect_share": _share(b, base),
        "ci_low_share": _share(b - z, base),
        "ci_high_share": _share(b + z, base),
    }
    power = {"mde_share": _share(Z * se, base)}

    extra: dict[str, Any] = {}
    extra["count"] = _flat(fit(rows, "mentions_f ~ shock_f | pair + dyear", ["shock_f"]), "shock_f")
    extra["intensity"] = _flat(
        fit(rows, "mention_f ~ months_f | pair + dyear", ["months_f"]), "months_f"
    )
    drought_rows = py.filter(pl.col("spoke") & pl.col("drought").is_not_null())
    extra["drought"] = _flat(
        fit(drought_rows, "mention_f ~ drought_f | pair + dyear", ["drought_f"]), "drought_f"
    )
    lead_rows = rows.filter(pl.col("shock_lead").is_not_null())
    extra["lead_placebo"] = _multi(
        fit(lead_rows, "mention_f ~ shock_f + shock_lead | pair + dyear", ["shock_f", "shock_lead"])
    )
    for name, column in (("x_ran_t1", "shock_x_ran"), ("x_top_t0", "shock_x_top")):
        split_rows = rows.filter(pl.col(column).is_not_null())
        extra[name] = _multi(
            fit(
                split_rows,
                f"mention_f ~ shock_f + {column} | pair + dyear",
                ["shock_f", column],
            )
        )
    return attention, main, power, extra


def money_block(py: pl.DataFrame, pairs: pl.DataFrame, pre: dict[str, Any]) -> dict[str, Any]:
    """Rows M: linked deputy, known shock, year up to 2024. Secondary."""
    rows = py.filter(
        pl.col("author_linked")
        & pl.col("shock").is_not_null()
        & (pl.col("year") <= LAST_MONEY_YEAR)
        & pl.col("paid_any_f").is_not_null()
    )
    base = float(rows["paid_any_f"].mean()) if rows.height else NAN  # ty: ignore[invalid-argument-type]
    result = fit(rows, "paid_any_f ~ shock_f | pair + dyear", ["shock_f"])
    block = _flat(result, "shock_f") | {"base": base}
    block["effect_share"] = _share(block["b"], base)
    block["ci_high_share"] = _share(block["b"] + Z95 * block["se_used"], base)
    block["log_paid"] = _flat(
        fit(
            rows.filter(pl.col("log_paid").is_not_null()),
            "log_paid ~ shock_f | pair + dyear",
            ["shock_f"],
        ),
        "shock_f",
    )
    block["pix_any"] = _flat(
        fit(
            rows.filter(pl.col("pix_any_f").is_not_null()),
            "pix_any_f ~ shock_f | pair + dyear",
            ["shock_f"],
        ),
        "shock_f",
    )
    block |= money_pre_check(py.select(INPUT_COLUMNS["pair_years"]), pre)
    return block


def votes_block(pr: pl.DataFrame) -> dict[str, Any]:
    """Rows V: pairs whose deputy ran again, with a known term shock. Secondary."""
    rows = pr.filter(
        pl.col("ran_t1") & pl.col("shock_term").is_not_null() & pl.col("d_share_f").is_not_null()
    )
    result = fit(rows, "d_share_f ~ shock_term_f | dterm", ["shock_term_f"])
    flat = _flat(result, "shock_term_f")
    block = {k: v for k, v in flat.items() if k not in ("b", "se_used")}
    block["b_pp"] = 100.0 * flat["b"]
    block["se_used_pp"] = 100.0 * flat["se_used"]
    block["se_region_pp"] = 100.0 * flat["se_region"]
    block["se_town_pp"] = 100.0 * flat["se_town"]
    block["by_response"] = _multi(
        fit(
            rows,
            "d_share_f ~ shock_term_f + shock_x_resp | dterm",
            ["shock_term_f", "shock_x_resp"],
        )
    )
    block |= votes_pre_check(pr.select(INPUT_COLUMNS["pairs"]))
    return block


# --- Results


def _clean(value: Any) -> Any:
    """JSON-safe: string keys, NaN and infinity become null."""
    if isinstance(value, dict):
        return {str(k): _clean(v) for k, v in value.items()}
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (float, np.floating)):
        return float(value) if np.isfinite(value) else None
    if isinstance(value, np.integer):
        return int(value)
    return value


def _finite(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def build_results(frames: dict[str, pl.DataFrame]) -> dict[str, Any]:
    py, pr, pre_rows = prepare(frames)
    pre = pre_block(pre_rows)
    attention, main, power, extra = attention_block(py)
    money = money_block(py, pr, pre)
    votes = votes_block(pr)
    results = _clean(
        {
            "attention": attention,
            "main": main,
            "power": power,
            "attention_extra": extra,
            "money": money,
            "votes": votes,
            "estimates": {},
        }
    )
    a = results["attention"]
    finite = all(
        _finite(v)
        for v in (
            a["b"],
            a["se_region"],
            a["se_town"],
            a["p"],
            results["power"]["mde_share"],
            results["main"]["ci_high_share"],
        )
    )
    results["estimates"] = {"finite": finite}
    return results


# --- Summary


def _fmt(value: float | None, digits: int = 4) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def _label(block: dict[str, Any]) -> str:
    return "test" if block["powered"] == 1 else "underpowered, reported only"


def summarize(results: dict[str, Any]) -> str:
    a, m, pw = results["attention"], results["main"], results["power"]
    money, votes = results["money"], results["votes"]
    lines = [
        "Main run of idea 0035 (campaign 0036, s5): national exploration half, deputies and "
        "their base towns.",
        "",
        "## Attention (primary)",
        "",
        f"A shock year changes the chance that the deputy mentions the town by "
        f"{_fmt(a['b'])} (attention.b; SE by deputy and region {_fmt(a['se_region'])}, by deputy "
        f"and town {_fmt(a['se_town'])}, larger {_fmt(a['se_used'])}; p {_fmt(a['p'])}) on a base "
        f"rate of {_fmt(a['base'])}. N {a['n']} pair-years, {a['n_pairs']} pairs, "
        f"{a['n_deputies']} deputies.",
        "",
        f"- As a share of the base rate: effect {_fmt(m['effect_share'])}, 95% interval "
        f"{_fmt(m['ci_low_share'])} to {_fmt(m['ci_high_share'])} (main.ci_high_share), "
        f"against {WORTH_KNOWING} worth knowing.",
        f"- Minimum detectable effect at 80% power, as a share of the base rate "
        f"(power.mde_share): {_fmt(pw['mde_share'])}.",
        f"- All numbers the rules read are finite (estimates.finite): "
        f"{results['estimates']['finite']}.",
        "",
        "## Money (secondary)",
        "",
        f"Label: {_label(money)}. Payments in the next year, linked deputies, years up to "
        f"{LAST_MONEY_YEAR}: b {_fmt(money['b'])} (SE used {_fmt(money['se_used'])}), base "
        f"{_fmt(money['base'])}, N {money['n']}. Pre-check MDE share "
        f"{_fmt(money['mde_share_pre'])} against {MONEY_MDE_MAX}.",
        "",
        "## Votes (secondary)",
        "",
        f"Label: {_label(votes)}. Deputies who ran again: change in vote share after a shocked "
        f"term {_fmt(votes['b_pp'])} pp (SE used {_fmt(votes['se_used_pp'])} pp), N {votes['n']}. "
        f"Pre-check MDE {_fmt(votes['mde_pp_pre'])} pp against {VOTE_MDE_MAX_PP} pp.",
        "",
        "## Caveats",
        "",
        "- Exploration half only. Not a finding until the confirmation half.",
        "- The vote split by response is descriptive: the split is made after the shock.",
        "- Drought, intensity, the count form, the lead placebo and the two splits are reported "
        "only, in `attention_extra`.",
    ]
    return "\n".join(lines)


# --- Entry point


def _paths(manifest: str, pattern: str) -> list[str]:
    data = json.loads((MANIFESTS / f"{manifest}.json").read_text(encoding="utf-8"))
    hits = sorted(
        f["path"]
        for f in data["files"]
        if re.search(pattern, f["path"]) and not f["path"].startswith("sealed/")
    )
    if not hits:
        raise SystemExit(f"{manifest}: no file matches {pattern}")
    return hits


def main_cli() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:

        def read(name: str, columns: list[str]) -> pl.DataFrame:
            remote = _paths("deputy_base_panel", rf"(^|/){name}\.parquet$")[0]
            local = Path(tmp) / Path(remote).name
            store.download(remote, local)
            frame = pl.read_parquet(local, columns=columns)
            local.unlink()
            return frame

        frames = load_inputs(read, half)
    results = build_results(frames)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main_cli()
