"""The credit-claiming main run: do deputies name the base towns their amendment money reaches?

Idea 0039 (`research/ideas/0039-credit-claiming-floor.md`), campaign
`research/campaigns/0038-credit-claiming/campaign.md`, step s3; its run is step s4. Decisions
0001, 0007 and 0011: the national exploration half only, every frame restricted right after it is
read. Data contract: `data/contracts/deputy_base_panel.md`.

On the deputy x base-town x year rows of `deputy_base_panel`, it fits
`mention ~ paid_now_any + paid_next_any + paid_prev_any + shock | pair + dyear` (linear
probability, pyfixest), each fit twice: clustered by deputy and mesoregion-year, and by deputy and
town. `se_used` is the larger SE. Five reported-only blocks follow. No vote column is read, and no
author code or name is written to any output. Nothing here is a finding.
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

from terrain.builds.amendments_panel import match_recipients, parse_payments, read_cgu, with_norm
from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.power import z_multiplier
from terrain.storage import GCSStore, Store

REPO = Path(__file__).resolve().parents[1]
MANIFESTS = REPO / "data" / "manifests"

# The only columns read from each file; no vote column.
COLUMNS = {
    "pair_years": [
        "t0",
        "deputy_id",
        "cd_ibge",
        "year",
        "rgint",
        "spoke",
        "mention",
        "mentions",
        "shock",
        "author_linked",
        "paid_now",
        "paid_now_any",
        "paid_next",
        "paid_next_any",
        "pix_next",
    ],
    "pairs": ["t0", "deputy_id", "cd_ibge", "valid_t0"],
}
MUNI_COLUMNS = ["cd_ibge", "uf", "name_ibge"]
Z = z_multiplier()  # 2.8016 (decision 0007)
Z95 = 1.959964
WORTH_KNOWING = 0.25  # the smallest effect worth knowing, as a share of the base rate
YEARS = tuple(range(2016, 2025))
PAIR = ["t0", "deputy_id", "cd_ibge"]
NAN = float("nan")
BLOCKS = ("count", "reais", "all_years", "other_actors", "pix")
FINITE_FIELDS = (
    ("main", "b_pay"),
    ("main", "b_lead"),
    ("main", "b_pay_se_region"),
    ("main", "b_pay_se_town"),
    ("main", "b_lead_se_used"),
    ("main", "b_pay_p"),
    ("power", "mde_share"),
    ("main", "ci_high_share"),
    ("main", "pay_minus_lead"),
)
MAIN_NAMES = {
    "pay": "paid_now_any",
    "lead": "paid_next_any",
    "lag": "paid_prev_any",
    "shock": "shock",
}
MAIN_FORMULA = "mention ~ paid_now_any + paid_next_any + paid_prev_any + shock | pair + dyear"
CLUSTER_REGION = "deputy_id+rgint_year"
CLUSTER_TOWN = "deputy_id+cd_ibge"


# --- Rows


def add_prev(df: pl.DataFrame) -> pl.DataFrame:
    """Join the same pair's row of the year before: `paid_prev_any`, `paid_prev`, `pix_now`.

    `pix_now` is the earlier row's `pix_next` (the Pix part of this year's payments). All three
    are null where that row is not in the file.
    """
    prev = df.select(
        *PAIR,
        (pl.col("year") + 1).alias("year"),
        pl.col("paid_now_any").alias("paid_prev_any"),
        pl.col("paid_now").alias("paid_prev"),
        pl.col("pix_next").alias("pix_now"),
    )
    return df.join(prev, on=[*PAIR, "year"], how="left")


def _true(name: str) -> pl.Expr:
    return pl.col(name).fill_null(False)


def base_rows(df: pl.DataFrame) -> pl.DataFrame:
    """Year 2016-2024, author_linked, spoke, shock known (the lag not required)."""
    return df.filter(
        pl.col("year").is_between(YEARS[0], YEARS[-1])
        & _true("author_linked")
        & _true("spoke")
        & pl.col("shock").is_not_null()
    )


def primary_rows(df: pl.DataFrame) -> pl.DataFrame:
    """Rows P: base rows with a lag."""
    return base_rows(df).filter(pl.col("paid_prev_any").is_not_null())


def prepare(df: pl.DataFrame) -> pl.DataFrame:
    """Floats for the 0/1 columns, and the fixed-effect and cluster ids."""
    flags = ["mention", "paid_now_any", "paid_next_any", "paid_prev_any", "shock"]
    cast = [pl.col(c).cast(pl.Float64) for c in flags if c in df.columns]
    year = pl.col("year").cast(pl.Utf8)
    return df.with_columns(
        *cast,
        pl.concat_str(
            [pl.col(c).cast(pl.Utf8) for c in PAIR], separator="|", ignore_nulls=True
        ).alias("pair"),
        pl.concat_str([pl.col("deputy_id").cast(pl.Utf8), year], separator="|").alias("dyear"),
        pl.concat_str([pl.col("rgint").cast(pl.Utf8).fill_null("NA"), year], separator="|").alias(
            "rgint_year"
        ),
    )


# --- Fits


def _normal_p(b: float, se: float) -> float:
    if not (math.isfinite(b) and math.isfinite(se)) or se <= 0:
        return NAN
    return math.erfc(abs(b / se) / math.sqrt(2))


def cells(rows: pl.DataFrame, n_paid: int) -> dict[str, Any]:
    """Rows, pairs, deputies, paid rows and clusters a fit uses (note N016)."""
    if rows.height == 0:
        return {
            "n": 0,
            "n_pairs": 0,
            "n_deputies": 0,
            "n_paid": 0,
            "n_clusters_region": 0,
            "n_clusters_town": 0,
        }
    return {
        "n": rows.height,
        "n_pairs": rows["pair"].n_unique(),
        "n_deputies": rows["deputy_id"].n_unique(),
        "n_paid": n_paid,
        "n_clusters_region": rows["rgint_year"].n_unique(),
        "n_clusters_town": rows["cd_ibge"].n_unique(),
    }


def _feols(rows: pl.DataFrame, formula: str, cluster: str) -> Any:
    import pyfixest as pf

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return pf.feols(formula, data=rows, vcov={"CRV1": cluster})


def fit(
    rows: pl.DataFrame,
    y: str,
    names: dict[str, str],
    extra_fe: str = "pair + dyear",
    paid: str = "paid_now_any",
) -> tuple[dict[str, Any], Any]:
    """Fit `y ~ <names values> | pair + dyear` twice (two-way clustering).

    Returns the output block and the model clustered by deputy and region-year (None on failure).
    For each name: `b_<name>`, `_se_region`, `_se_town`, `_se_used` (the larger) and `_p`
    (normal, from `se_used`). The cells are computed before the fit. A fit that fails, or a term
    that is dropped, gives NaN; `error` holds the exception type only.
    """
    columns = [y, *names.values()]
    rows = rows.drop_nulls(columns)
    n_paid = int(rows.filter(pl.col(paid) > 0).height) if rows.height else 0
    out: dict[str, Any] = {**cells(rows, n_paid), "error": None}
    for name in names:
        for suffix in ("", "_se_region", "_se_town", "_se_used", "_p"):
            out[f"b_{name}{suffix}"] = NAN
    model_region = None
    try:
        formula = f"{y} ~ {' + '.join(names.values())} | {extra_fe}"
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
    b, se = block["b_pay"], block["b_pay_se_used"]
    return {
        "effect_share": _div(b, base),
        "ci_low_share": _div(b - Z95 * se, base),
        "ci_high_share": _div(b + Z95 * se, base),
        "lead_share": _div(block["b_lead"], base),
        "lag_share": _div(block["b_lag"], base),
    }


# --- Other actors


def other_authors(paid: pl.DataFrame, rows: pl.DataFrame) -> pl.DataFrame:
    """Add `other_authors` to the pair-year `rows`.

    The number of distinct authors (`code` with nulls as "", and the normalised `author`) with a
    payment row matched to the town in the calendar year (`ym` // 100), less 1 where the
    deputy's own `paid_now_any` is true, floored at 0. Authors stay in memory.
    """
    named = (
        paid.filter(pl.col("cd_ibge").is_not_null())
        .pipe(with_norm, "author", "author_norm")
        .with_columns(
            pl.col("code").cast(pl.Utf8).fill_null("").alias("code_key"),
            (pl.col("ym") // 100).cast(pl.Int64).alias("year"),
            pl.col("cd_ibge").cast(pl.Utf8),
        )
    )
    counts = (
        named.group_by("cd_ibge", "year")
        .agg(pl.struct("code_key", "author_norm").n_unique().alias("n_authors"))
        .with_columns(pl.col("year").cast(rows.schema["year"]))
    )
    own = pl.col("paid_now_any").fill_null(False).cast(pl.Int64)
    return (
        rows.join(counts, on=["cd_ibge", "year"], how="left")
        .with_columns(
            pl.max_horizontal(pl.col("n_authors").fill_null(0).cast(pl.Int64) - own, 0)
            .cast(pl.Float64)
            .alias("other_authors")
        )
        .drop("n_authors")
    )


# --- Blocks


def _pix_block(rows: pl.DataFrame) -> dict[str, Any]:
    """Pix and tied payments in the year, from 2020 on: both terms and their difference."""
    sub = rows.filter((pl.col("year") >= 2020) & pl.col("pix_now").is_not_null()).with_columns(
        (pl.col("pix_now") > 0).cast(pl.Float64).alias("pix_now_any"),
        ((pl.col("paid_now") - pl.col("pix_now")) > 0).cast(pl.Float64).alias("tied_now_any"),
    )
    names = {
        "pix": "pix_now_any",
        "tied": "tied_now_any",
        "lead": "paid_next_any",
        "lag": "paid_prev_any",
        "shock": "shock",
    }
    out, model = fit(sub, "mention", names, paid="pix_now_any")
    diff, diff_se = NAN, NAN
    if model is not None:
        coef = list(model._coefnames)  # ty: ignore[unresolved-attribute]  # pyfixest private
        if "pix_now_any" in coef and "tied_now_any" in coef:
            i, j = coef.index("pix_now_any"), coef.index("tied_now_any")
            v = np.asarray(model._vcov)  # ty: ignore[unresolved-attribute]  # pyfixest private
            diff = out["b_pix"] - out["b_tied"]
            var = v[i, i] + v[j, j] - 2 * v[i, j]
            diff_se = math.sqrt(var) if var >= 0 else NAN
    out["b_pix_minus_tied"] = diff
    out["b_pix_minus_tied_se"] = diff_se
    return out


def _failed(error: str) -> dict[str, Any]:
    return {"error": error}


def build_results(
    pair_years: pl.DataFrame,
    pairs: pl.DataFrame,
    paid: pl.DataFrame | None = None,
    paid_error: str | None = None,
) -> dict[str, Any]:
    """Everything the run reports, from frames already restricted to the exploration half."""
    df = add_prev(pair_years)
    base_df = prepare(base_rows(df))
    prim = prepare(primary_rows(df))
    mean = prim["mention"].mean() if prim.height else None
    base = float(mean) if isinstance(mean, (int, float)) else NAN

    main, _ = fit(prim, "mention", MAIN_NAMES)
    main["base"] = base
    main.update(shares(main, base))
    main["pay_minus_lead"] = main["b_pay"] - main["b_lead"]
    power = {"mde_share": _div(Z * main["b_pay_se_used"], base), "z": Z}

    results: dict[str, Any] = {"main": main, "power": power}

    def block(name: str, make: Any) -> None:
        try:
            results[name] = make()
        except Exception as exc:  # reported-only: a failure writes the type, never a value
            results[name] = _failed(type(exc).__name__)

    block("count", lambda: fit(prim, "mentions", MAIN_NAMES)[0])

    def reais() -> dict[str, Any]:
        size = pairs.select(*PAIR, "valid_t0").unique(subset=PAIR)
        sub = prim.join(size, on=PAIR, how="left").filter(pl.col("valid_t0") > 0)
        sub = sub.with_columns(
            (pl.col("paid_now") / pl.col("valid_t0")).alias("reais_now"),
            (pl.col("paid_next") / pl.col("valid_t0")).alias("reais_next"),
            (pl.col("paid_prev") / pl.col("valid_t0")).alias("reais_prev"),
        )
        names = {**MAIN_NAMES, "pay": "reais_now", "lead": "reais_next", "lag": "reais_prev"}
        return fit(sub, "mention", names, paid="reais_now")[0]

    block("reais", reais)
    block(
        "all_years",
        lambda: fit(base_df, "mention", {k: v for k, v in MAIN_NAMES.items() if k != "lag"})[0],
    )

    def actors() -> dict[str, Any]:
        if paid is None:
            return _failed(paid_error or "NoPayments")
        sub = other_authors(paid, prim)
        out, _ = fit(sub, "mention", {**MAIN_NAMES, "other": "other_authors"})
        out["pay_share_change"] = _div(out["b_pay"] - main["b_pay"], base)
        return out

    block("other_actors", actors)
    block("pix", lambda: _pix_block(prim))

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


def load_payments(store: Store, paths: dict[str, str], half: frozenset[str]) -> pl.DataFrame:
    """Individual-amendment payments matched to towns, restricted to the exploration half."""
    with tempfile.TemporaryDirectory() as tmp:
        zip_path = Path(tmp) / "cgu.zip"
        store.download(paths["cgu_amendments"], zip_path)
        raw = read_cgu(zip_path)
        zip_path.unlink()
        muni_path = Path(tmp) / "municipalities.parquet"
        store.download(paths["municipalities"], muni_path)
        munis = pl.read_parquet(muni_path, columns=MUNI_COLUMNS)
    individual, _ = parse_payments(raw)
    matched, _ = match_recipients(individual, munis)
    return restrict(matched.select("code", "author", "ym", "cd_ibge"), half, "cd_ibge")


def run(store: Store, paths: dict[str, str]) -> tuple[str, dict[str, Any]]:
    """Read the files through `store`, restrict, and return (summary.md, results)."""
    half = exploration_municipalities(store, national=True)
    frames: dict[str, pl.DataFrame] = {}
    with tempfile.TemporaryDirectory() as tmp:
        for name, columns in COLUMNS.items():
            local = Path(tmp) / f"{name}.parquet"
            store.download(paths[name], local)
            frames[name] = pl.read_parquet(local, columns=columns)
            local.unlink()
    pair_years = restrict(frames["pair_years"], half, "cd_ibge")
    pairs = restrict(frames["pairs"], half, "cd_ibge")
    paid, paid_error = None, None
    try:
        paid = load_payments(store, paths, half)
    except Exception as exc:  # other_actors is reported only: keep the type, never a value
        paid_error = type(exc).__name__
    results = build_results(pair_years, pairs, paid, paid_error)
    return summarize(results), results


# --- Summary


def _fmt(value: float | None, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def _row(label: str, block: dict[str, Any], key: str = "pay") -> str:
    if block.get("error"):
        return f"- {label}: failed ({block['error']})"
    b, region = _fmt(block.get(f"b_{key}")), _fmt(block.get(f"b_{key}_se_region"))
    town, used = _fmt(block.get(f"b_{key}_se_town")), _fmt(block.get(f"b_{key}_se_used"))
    n = block.get("n")
    return f"- {label}: b = {b}, SE region = {region}, SE town = {town}, SE used = {used}, n = {n}"


def summarize(results: dict[str, Any]) -> str:
    main, power = results["main"], results["power"]
    ok = main.get("error") is None
    share = main.get("effect_share")
    if share is None:
        verdict = "The payment-year share of the base rate could not be computed."
    else:
        side = "reaches" if share >= WORTH_KNOWING else "is below"
        verdict = (
            f"The payment-year term is {_fmt(share)} of the base rate "
            f"(95% interval {_fmt(main['ci_low_share'])} to {_fmt(main['ci_high_share'])}); "
            f"this {side} the {WORTH_KNOWING:.0%} worth knowing."
        )
    lines = [
        "Main run of idea 0039 (campaign 0038, s3): national exploration half, "
        "`deputy_base_panel`.",
        "",
        "## Payment year",
        "",
        verdict,
        "",
        f"- base rate of `mention` over P = {_fmt(main.get('base'))}; "
        f"MDE share of the base rate (power.mde_share) = {_fmt(power.get('mde_share'))}",
        _row("main.b_pay", main, "pay"),
        "",
        "## Lead and lag",
        "",
        "A claim comes with or after the money; a request comes before it.",
        "",
        _row("main.b_lead (money next year)", main, "lead"),
        _row("main.b_lag (money last year)", main, "lag"),
        f"- main.pay_minus_lead = {_fmt(main.get('pay_minus_lead'))}; "
        f"lead share = {_fmt(main.get('lead_share'))}, lag share = {_fmt(main.get('lag_share'))}",
        "",
        "## Reported only",
        "",
        _row("count (`mentions`)", results["count"]),
        _row("reais per valid vote at t0", results["reais"]),
        _row("all years, no lag", results["all_years"]),
        _row("other actors, payment term", results["other_actors"]),
    ]
    other = results["other_actors"]
    if not other.get("error"):
        lines.append(
            f"- other actors: b_other = {_fmt(other.get('b_other'))}, payment-term change = "
            f"{_fmt(other.get('pay_share_change'))} of the base rate"
        )
    pix = results["pix"]
    lines.append(_row("Pix in the year, from 2020", pix, "pix"))
    if not pix.get("error"):
        lines += [
            _row("tied payments in the year, from 2020", pix, "tied"),
            f"- Pix minus tied = {_fmt(pix.get('b_pix_minus_tied'))} "
            f"(SE {_fmt(pix.get('b_pix_minus_tied_se'))}, deputy and region-year clustering)",
        ]
    lines += [
        "",
        f"All numbers the kill rules read are finite (estimates.finite): "
        f"{results['estimates']['finite']}.",
        "",
        "## Caveats",
        "",
        "- Exploration half only. This is not a finding until the confirmation half.",
        "- The Pix split is descriptive, not powered.",
        "- Other actors are counted from payment rows; no author code or name is written here.",
    ]
    if not ok:
        lines.append(f"- The primary fit failed ({main['error']}).")
    return "\n".join(lines)


# --- Entry point


def _paths(stage: str, manifest: str, pattern: str) -> str:
    data = json.loads((MANIFESTS / stage / f"{manifest}.json").read_text(encoding="utf-8"))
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
    paths = {
        name: _paths("build", "deputy_base_panel", rf"(^|/){name}\.parquet$") for name in COLUMNS
    }
    paths["cgu_amendments"] = _paths("acquire", "cgu_amendments", r"EmendasParlamentares\.zip$")
    paths["municipalities"] = _paths("build", "municipalities", r"(^|/)municipalities\.parquet$")
    summary, results = run(store, paths)
    write_results(args.out_dir, summary, results)


if __name__ == "__main__":
    main()
