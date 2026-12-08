"""The RP9 claiming main run: do deputies name the base towns whose town hall got RP9 money?

Idea 0040 (`research/ideas/0040-claiming-the-secret-budget.md`), campaign
`research/campaigns/0039-claiming-the-secret-budget/campaign.md`, step s5; its run is step s6.
Decisions 0001, 0007 and 0011: the national exploration half only, every frame restricted right
after it is read. Data contract: `data/contracts/deputy_base_rp9.md`.

On the deputy x 2018 base town x year rows of `deputy_base_rp9` it fits
`mention ~ rp9_gov_any + rp9_gov_next_any + rp9_gov_prev_any + own_any + shock | pair + dyear`
(linear probability, pyfixest), each fit twice: clustered by deputy and region-year, and by deputy
and town. `se_used` is the larger SE. Seven reported blocks follow. No vote column is read, and no
name or identifier is written to any output. Nothing here is a finding.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import tempfile
import warnings
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.power import z_multiplier
from terrain.storage import GCSStore, Store

REPO = Path(__file__).resolve().parents[1]
MANIFESTS = REPO / "data" / "manifests"

# The only columns read: no vote column, no reais column.
COLUMNS = [
    "deputy_id",
    "cd_ibge",
    "year",
    "rgint",
    "spoke",
    "mention",
    "mentions",
    "shock",
    "author_linked",
    "paid_now_any",
    "rp9_gov_any",
    "rp9_gov_pc",
    "rp9_gov_next_any",
    "rp9_gov_next_pc",
    "rp9_gov_prev_any",
    "rp9_gov_prev_pc",
    "rp9_all_any",
    "rp9_all_pc",
    "rp9_all_next_any",
    "rp9_all_next_pc",
    "rp9_all_prev_any",
    "rp9_all_prev_pc",
]
Z = z_multiplier()  # 2.8016 (decision 0007)
Z95 = 1.959964
WORTH_KNOWING = 0.25  # the smallest effect worth knowing, as a share of the base rate
YEARS = (2019, 2023)
NAN = float("nan")
FINITE_FIELDS = (
    ("main", "b_rp9"),
    ("main", "b_lead"),
    ("main", "b_rp9_se_region"),
    ("main", "b_rp9_se_town"),
    ("main", "b_lead_se_used"),
    ("main", "b_rp9_p"),
    ("power", "mde_share"),
    ("main", "ci_high_share"),
    ("main", "rp9_minus_lead"),
)
MAIN_NAMES = {
    "rp9": "rp9_gov_any",
    "lead": "rp9_gov_next_any",
    "lag": "rp9_gov_prev_any",
    "own": "own_any",
    "shock": "shock",
}
PC_NAMES = {**MAIN_NAMES, "rp9": "rp9_gov_pc", "lead": "rp9_gov_next_pc", "lag": "rp9_gov_prev_pc"}
ALL_NAMES = {
    **MAIN_NAMES,
    "rp9": "rp9_all_any",
    "lead": "rp9_all_next_any",
    "lag": "rp9_all_prev_any",
}
PC_COLUMNS = ["rp9_gov_pc", "rp9_gov_next_pc", "rp9_gov_prev_pc"]
CLUSTER_REGION = "deputy_id+rgint_year"
CLUSTER_TOWN = "deputy_id+cd_ibge"


# --- Rows


def prepare(df: pl.DataFrame) -> pl.DataFrame:
    """`own_any`, floats for the 0/1 columns, reais in thousands, and the ids."""
    flags = [
        c
        for c in df.columns
        if c in ("mention", "shock") or (c.startswith("rp9_") and c.endswith("_any"))
    ]
    pcs = [c for c in df.columns if c.startswith("rp9_") and c.endswith("_pc")]
    year = pl.col("year").cast(pl.Utf8)
    return df.with_columns(
        pl.col("paid_now_any").fill_null(False).cast(pl.Float64).alias("own_any"),
        *[pl.col(c).cast(pl.Float64) for c in flags],
        *[(pl.col(c).cast(pl.Float64) / 1000.0) for c in pcs],
        pl.concat_str(
            [pl.col("deputy_id").cast(pl.Utf8), pl.col("cd_ibge").cast(pl.Utf8)], separator="|"
        ).alias("pair"),
        pl.concat_str([pl.col("deputy_id").cast(pl.Utf8), year], separator="|").alias("dyear"),
        pl.concat_str([pl.col("rgint").cast(pl.Utf8).fill_null("NA"), year], separator="|").alias(
            "rgint_year"
        ),
    )


def primary_rows(df: pl.DataFrame) -> pl.DataFrame:
    """Rows P: year 2019-2023, `spoke` true, `shock` known. No row dropped for the link or lag."""
    return df.filter(
        pl.col("year").is_between(YEARS[0], YEARS[1])
        & pl.col("spoke").fill_null(False)
        & pl.col("shock").is_not_null()
    )


# --- Fits


def _normal_p(b: float, se: float) -> float:
    if not (math.isfinite(b) and math.isfinite(se)) or se <= 0:
        return NAN
    return math.erfc(abs(b / se) / math.sqrt(2))


def cells(rows: pl.DataFrame, treat: str) -> dict[str, Any]:
    """Rows, pairs, deputies, RP9 rows and clusters a fit uses (note N016)."""
    if rows.height == 0:
        return {
            "n": 0,
            "n_pairs": 0,
            "n_deputies": 0,
            "n_rp9": 0,
            "n_clusters_region": 0,
            "n_clusters_town": 0,
        }
    return {
        "n": rows.height,
        "n_pairs": rows["pair"].n_unique(),
        "n_deputies": rows["deputy_id"].n_unique(),
        "n_rp9": int(rows.filter(pl.col(treat) > 0).height),
        "n_clusters_region": rows["rgint_year"].n_unique(),
        "n_clusters_town": rows["cd_ibge"].n_unique(),
    }


def _feols(rows: pl.DataFrame, formula: str, cluster: str) -> Any:
    import pyfixest as pf

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return pf.feols(formula, data=rows, vcov={"CRV1": cluster})


def fit(rows: pl.DataFrame, y: str, names: dict[str, str]) -> tuple[dict[str, Any], Any]:
    """Fit `y ~ <names values> | pair + dyear` twice (two-way clustering).

    Returns the output block and the model clustered by deputy and region-year (None on failure).
    `n` is the rows passed in (after dropping nulls), not what pyfixest keeps after singletons.
    For each name: `b_<name>`, `_se_region`, `_se_town`, `_se_used` (the larger) and `_p`. The cells
    are computed before the fit. A failed fit gives NaN; `error` holds the exception type only.
    """
    rows = rows.drop_nulls([y, *names.values()])
    out: dict[str, Any] = {**cells(rows, names["rp9"]), "error": None}
    for name in names:
        for suffix in ("", "_se_region", "_se_town", "_se_used", "_p"):
            out[f"b_{name}{suffix}"] = NAN
    model_region = None
    try:
        formula = f"{y} ~ {' + '.join(names.values())} | pair + dyear"
        model_region = _feols(rows, formula, CLUSTER_REGION)
        model_town = _feols(rows, formula, CLUSTER_TOWN)
        for name, column in names.items():
            if column not in model_region.coef().index:
                continue
            b = float(model_region.coef()[column])
            se_region = float(model_region.se()[column])
            se_town = float(model_town.se()[column])
            ses = [s for s in (se_region, se_town) if math.isfinite(s)]
            se_used = max(ses) if len(ses) == 2 else NAN
            out.update(
                {
                    f"b_{name}": b,
                    f"b_{name}_se_region": se_region,
                    f"b_{name}_se_town": se_town,
                    f"b_{name}_se_used": se_used,
                    f"b_{name}_p": _normal_p(b, se_used),
                }
            )
    except Exception as exc:  # a failed fit writes nulls; the type only, never a value
        out["error"] = type(exc).__name__
        model_region = None
    return out, model_region


def _div(a: float, b: float) -> float:
    return a / b if math.isfinite(a) and math.isfinite(b) and b != 0 else NAN


def shares(block: dict[str, Any], base: float) -> dict[str, float]:
    """The idea's shares of the base rate from a fitted block (null if the base is 0)."""
    b, se = block["b_rp9"], block["b_rp9_se_used"]
    return {
        "effect_share": _div(b, base),
        "ci_low_share": _div(b - Z95 * se, base),
        "ci_high_share": _div(b + Z95 * se, base),
        "lead_share": _div(block["b_lead"], base),
        "lag_share": _div(block["b_lag"], base),
    }


def difference(out: dict[str, Any], model: Any, first: str, second: str) -> tuple[float, float]:
    """`b_<first>` - `b_<second>` and its SE from the covariance (v_ii + v_jj - 2 v_ij)."""
    if model is None:
        return NAN, NAN
    coef = list(model._coefnames)  # ty: ignore[unresolved-attribute]  # pyfixest private
    a, b = MAIN_NAMES[first], MAIN_NAMES[second]
    if a not in coef or b not in coef:
        return NAN, NAN
    i, j = coef.index(a), coef.index(b)
    v = np.asarray(model._vcov)  # ty: ignore[unresolved-attribute]  # pyfixest private
    var = v[i, i] + v[j, j] - 2 * v[i, j]
    return out[f"b_{first}"] - out[f"b_{second}"], (math.sqrt(var) if var >= 0 else NAN)


# --- Results


def _failed(error: str) -> dict[str, Any]:
    return {"error": error}


def _with_change(out: dict[str, Any], main: dict[str, Any], base: float) -> dict[str, Any]:
    out["rp9_share_change"] = _div(out["b_rp9"] - main["b_rp9"], base)
    return out


def by_year(prim: pl.DataFrame) -> dict[str, Any]:
    """Rows of P and rows with `rp9_gov_any` true, by year; no outcome."""
    out: dict[str, Any] = {}
    for year in range(YEARS[0], YEARS[1] + 1):
        sub = prim.filter(pl.col("year") == year)
        out[str(year)] = {
            "n": sub.height,
            "n_rp9": int(sub.filter(pl.col("rp9_gov_any") > 0).height),
        }
    return out


def build_results(pair_years: pl.DataFrame) -> dict[str, Any]:
    """Everything the run reports, from a frame already restricted to the exploration half."""
    prepared = prepare(pair_years)
    prim = primary_rows(prepared)
    mean = prim["mention"].mean() if prim.height else None
    base = float(mean) if isinstance(mean, (int, float)) else NAN

    main, _ = fit(prim, "mention", MAIN_NAMES)
    main["base"] = base
    main.update(shares(main, base))
    main["rp9_minus_lead"] = main["b_rp9"] - main["b_lead"]
    power = {"mde_share": _div(Z * main["b_rp9_se_used"], base), "z": Z}

    results: dict[str, Any] = {"main": main, "power": power}

    def block(name: str, make: Any) -> None:
        try:
            results[name] = make()
        except Exception as exc:  # reported-only: a failure writes the type, never a value
            results[name] = _failed(type(exc).__name__)

    block("count", lambda: fit(prim, "mentions", MAIN_NAMES)[0])
    block(
        "per_capita",
        lambda: fit(prim.drop_nulls(PC_COLUMNS), "mention", PC_NAMES)[0],
    )
    block("all_recipients", lambda: fit(prim, "mention", ALL_NAMES)[0])
    block(
        "no_own",
        lambda: fit(prim, "mention", {k: v for k, v in MAIN_NAMES.items() if k != "own"})[0],
    )
    block(
        "no_2023",
        lambda: _with_change(
            fit(prim.filter(pl.col("year") <= YEARS[1] - 1), "mention", MAIN_NAMES)[0], main, base
        ),
    )

    linked_model: list[Any] = [None]

    def linked() -> dict[str, Any]:
        out, model = fit(
            prim.filter(pl.col("author_linked").fill_null(False)), "mention", MAIN_NAMES
        )
        linked_model[0] = model
        return _with_change(out, main, base)

    block("linked_only", linked)

    def secret() -> dict[str, Any]:
        src = results["linked_only"]
        if src.get("error"):
            return _failed(src["error"])
        diff, diff_se = difference(src, linked_model[0], "rp9", "own")
        return {
            "b_rp9": src["b_rp9"],
            "b_own": src["b_own"],
            "b_rp9_minus_own": diff,
            "b_rp9_minus_own_se": diff_se,
            "n": src["n"],
        }

    block("secret_public", secret)
    block("by_year", lambda: by_year(prim))

    finite = all(_is_finite(results.get(a, {}).get(b)) for a, b in FINITE_FIELDS)
    results["estimates"] = {"finite": finite}
    return _clean(results)


def _is_finite(value: Any) -> bool:
    return isinstance(value, (int, float, np.floating)) and bool(np.isfinite(value))


def _clean(value: Any) -> Any:
    """JSON-safe: NaN and infinity become null."""
    if isinstance(value, dict):
        return {str(k): _clean(v) for k, v in value.items()}
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (float, np.floating)):
        return float(value) if np.isfinite(value) else None
    if isinstance(value, np.integer):
        return int(value)
    return value


# --- Reading


def load(store: Store, path: str) -> pl.DataFrame:
    """Read `COLUMNS` of the pair-years file and restrict to the exploration half."""
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:
        local = Path(tmp) / "pair_years.parquet"
        store.download(path, local)
        frame = pl.read_parquet(local, columns=COLUMNS)
        local.unlink()
    return restrict(frame, half, "cd_ibge")


def run(store: Store, path: str) -> tuple[str, dict[str, Any]]:
    """Read the file through `store`, restrict, and return (summary.md, results)."""
    results = build_results(load(store, path))
    return summarize(results), results


# --- Summary


def _fmt(value: float | None, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def _row(label: str, block: dict[str, Any], key: str = "rp9") -> str:
    if block.get("error"):
        return f"- {label}: failed ({block['error']})"
    b, region = _fmt(block.get(f"b_{key}")), _fmt(block.get(f"b_{key}_se_region"))
    town, used = _fmt(block.get(f"b_{key}_se_town")), _fmt(block.get(f"b_{key}_se_used"))
    return (
        f"- {label}: b = {b}, SE region = {region}, SE town = {town}, SE used = {used}, "
        f"n = {block.get('n')}"
    )


def _change(label: str, block: dict[str, Any]) -> str:
    row = _row(label, block)
    if block.get("error"):
        return row
    return f"{row}; RP9 term change = {_fmt(block.get('rp9_share_change'))} of the base rate"


def summarize(results: dict[str, Any]) -> str:
    main, power = results["main"], results["power"]
    share = main.get("effect_share")
    if share is None:
        verdict = "The RP9 share of the base rate could not be computed."
    else:
        side = "reaches" if share >= WORTH_KNOWING else "is below"
        verdict = (
            f"The RP9 term is {_fmt(share)} of the base rate "
            f"(95% interval {_fmt(main['ci_low_share'])} to {_fmt(main['ci_high_share'])}); "
            f"this {side} the {WORTH_KNOWING:.0%} worth knowing."
        )
    lines = [
        "Main run of idea 0040 (campaign 0039, s5): national exploration half, `deputy_base_rp9`.",
        "",
        "## RP9 year",
        "",
        verdict,
        "",
        f"- base rate of `mention` over P = {_fmt(main.get('base'))}; "
        f"MDE share of the base rate (power.mde_share) = {_fmt(power.get('mde_share'))}",
        _row("main.b_rp9", main, "rp9"),
        "",
        "## Lead and lag",
        "",
        "A claim comes with or after the money; a request comes before it.",
        "",
        _row("main.b_lead (money next year)", main, "lead"),
        _row("main.b_lag (money last year)", main, "lag"),
        f"- main.rp9_minus_lead = {_fmt(main.get('rp9_minus_lead'))}; "
        f"lead share = {_fmt(main.get('lead_share'))}, lag share = {_fmt(main.get('lag_share'))}",
        "",
        "## Reported only",
        "",
        _row("count (`mentions`)", results["count"]),
        _row("per capita (thousand reais per inhabitant)", results["per_capita"]),
        _row("RP9 to any recipient", results["all_recipients"]),
        _row("without own payments", results["no_own"]),
        _change("without 2023", results["no_2023"]),
        _change("linked deputies only", results["linked_only"]),
    ]
    sp = results["secret_public"]
    if sp.get("error"):
        lines.append(f"- secret against public: failed ({sp['error']})")
    else:
        lines.append(
            f"- secret against public (linked only, descriptive): b_rp9 = {_fmt(sp.get('b_rp9'))}, "
            f"b_own = {_fmt(sp.get('b_own'))}, difference = {_fmt(sp.get('b_rp9_minus_own'))} "
            f"(SE {_fmt(sp.get('b_rp9_minus_own_se'))}, deputy and region-year clustering), "
            f"n = {sp.get('n')}"
        )
    years = results["by_year"]
    if not years.get("error"):
        lines.append(
            "- rows of P with RP9 by year: "
            + ", ".join(f"{y} {v['n_rp9']} of {v['n']}" for y, v in years.items())
        )
    lines += [
        "",
        f"All numbers the kill rules read are finite (estimates.finite): "
        f"{results['estimates']['finite']}.",
        "",
        "## Caveats",
        "",
        "- Exploration half only. This is not a finding until the confirmation half.",
        "- The RP9 treatment is the town's, shared by its base deputies (about three per "
        "town-year), so the term is an average over sponsors and non-sponsors.",
        "- The secret-against-public row is descriptive, not powered.",
    ]
    if main.get("error"):
        lines.append(f"- The primary fit failed ({main['error']}).")
    return "\n".join(lines)


# --- Entry point


def _path(manifest: str, pattern: str) -> str:
    data = json.loads((MANIFESTS / "build" / f"{manifest}.json").read_text(encoding="utf-8"))
    hits = sorted(
        f["path"]
        for f in data["files"]
        if re.search(pattern, f["path"]) and not f["path"].startswith("sealed/")
    )
    if not hits:
        raise SystemExit(f"{manifest}: no file matches {pattern}")
    return hits[0]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    summary, results = run(store, _path("deputy_base_rp9", r"(^|/)pair_years\.parquet$"))
    write_results(args.out_dir, summary, results)


if __name__ == "__main__":
    main()
