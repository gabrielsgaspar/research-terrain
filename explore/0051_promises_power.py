"""Pre-check for idea 0051 (promises and budgets): is the planned test powered, and does
the word list measure anything? Exploration half only. No outcome after an election is read.

The idea: in close mayoral races, does the winner's extra emphasis on a budget area (against
the loser's) move that area's budget share? This script does not test that. It answers the
two questions the idea file sets before any test (its kill rules):

1. **Power.** Fit the planned model on the PLACEBO outcome, the change in budget shares
   BEFORE the election, and read 2.8 x the standard error of b. The limit is 0.08
   (0.8 x the smallest effect worth knowing, 0.10; R-POWER with margin).
2. **Validity.** Platform emphasis on a function against the town's own budget share of
   that function in the election year: rank correlation within function of at least 0.10.

Rules, all fixed on 2026-12-20 before the script ran on data:

- **Word list (no labels).** By code from `data/reference/budget_functions_portaria42.json`.
  A word of a function's own name belongs to that function (dropped if two function names
  share it). A word of a subfunction name in force belongs to its function if it appears
  under that function only and in no function name. Words are tokenised like
  `terrain.aitext` (lower case, no accents, three letters or more).
- **Emphasis.** The share of a platform's word-list hits that fall on each function, over
  all 28. Platforms with fewer than 20 hits are left out.
- **Functions.** Those with a mean budget share of at least 1% over 2013-2016.
- **Races.** Ordinary mayoral elections of 2016 and 2020, towns with no second round, top
  two by round-1 valid votes, both with platform text. Candidate A is the one with the
  smaller SHA-256 of the candidacy number. W = A won. m = A's minus B's share of the
  town's votes. D = A's minus B's emphasis on the function.
- **Model.** `y ~ D + W:D + m:D + W:m:D | function`, races with |m| <= 0.10 (0.05 and 0.20
  shown), errors clustered by town. b is the coefficient on W:D.
- **Placebo outcome.** Races of 2020: mean share over 2017-2020 minus mean over 2013-2016
  (the planned outcome moved back one term). The accounts start in 2013, so races of 2016
  have no such outcome; for them a short one (2015-2016 minus 2013-2014) is fitted and
  shown, and it is not used for power. A window needs two declared years.
- **Reading.** The test will use both years. Its MDE is projected as the 2020 MDE times
  the square root of (races of 2020 / races of both years). Powered if that is at most
  0.08. The 2020-only MDE is shown beside it.
- **Deviation from the idea file.** The validity check uses every platform, not only the
  sitting mayor's: the candidate files mark re-election only up to 2016.

No platform is labelled by a person or a model (decision 0022). No text, name or candidacy
number is written out.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl
import pyfixest as pf

from terrain import aitext
from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.storage import GCSStore, Store

_SPEC = importlib.util.spec_from_file_location(
    "aitext_gate_0050", Path(__file__).resolve().parent / "0050_aitext_gate.py"
)
gate = importlib.util.module_from_spec(_SPEC)  # type: ignore[arg-type]
sys.modules["aitext_gate_0050"] = gate
_SPEC.loader.exec_module(gate)  # type: ignore[union-attr]

FUNCTIONS_FILE = gate.REPO / "data" / "reference" / "budget_functions_portaria42.json"
YEARS = (2016, 2020)
POWER_YEAR = 2020
CODES = tuple(f"{i:02d}" for i in range(1, 29))
STOP = frozenset(
    {
        "das",
        "dos",
        "para",
        "com",
        "por",
        "nao",
        "uma",
        "aos",
        "nas",
        "nos",
        "outras",
        "outros",
        "demais",
    }  # fmt: skip
)
MIN_HITS = 20
MIN_SHARE = 0.01
SHARE_YEARS = (2013, 2014, 2015, 2016)
BANDWIDTH = 0.10
OTHER_BANDWIDTHS = (0.05, 0.20)
MIN_WINDOW_YEARS = 2
SMALLEST = 0.10  # smallest b worth knowing (idea 0051)
MARGIN = 0.8  # R-POWER with margin
MDE_FACTOR = 2.8
VALIDITY_MIN = 0.10
Z95 = 1.959964
PLACEBO_WINDOWS = {2020: ((2017, 2018, 2019, 2020), (2013, 2014, 2015, 2016))}
SHORT_WINDOWS = {2016: ((2015, 2016), (2013, 2014))}
VOTE_COLUMNS = [
    "cd_ibge",
    "sq_candidato",
    "cd_cargo",
    "cd_tipo_eleicao",
    "nr_turno",
    "nm_tipo_destinacao_votos",
    "qt_votos_nominais",
    "qt_votos_nominais_validos",
]
VALID = "Válido"


class PowerError(RuntimeError):
    """A stop whose message names no value of the data."""


# --- Word list


def dictionary(functions: list[dict[str, Any]]) -> dict[str, str]:
    """Word -> function code, by the rule in the module text."""
    in_names: dict[str, set[str]] = {}
    in_subs: dict[str, set[str]] = {}
    for f in functions:
        for w in aitext.tokens(f["name"]):
            in_names.setdefault(w, set()).add(f["code"])
        for s in f["subfunctions"]:
            if s.get("note", "").startswith("excluded"):
                continue
            for w in aitext.tokens(s["name"]):
                in_subs.setdefault(w, set()).add(f["code"])
    out = {w: next(iter(c)) for w, c in in_names.items() if len(c) == 1 and w not in STOP}
    for w, c in in_subs.items():
        if w not in in_names and len(c) == 1 and w not in STOP:
            out[w] = next(iter(c))
    return out


def load_functions(path: Path = FUNCTIONS_FILE) -> list[dict[str, Any]]:
    functions = json.loads(path.read_text(encoding="utf-8"))["functions"]
    if tuple(f["code"] for f in functions) != CODES:
        raise PowerError("the function list is not the 28 codes in order")
    return functions


def emphasis(docs: pl.DataFrame, words: dict[str, str]) -> pl.DataFrame:
    """One row per platform with at least `MIN_HITS` hits: `e_NN`, its share of hits on
    function NN, and `hits`."""
    index = {c: i for i, c in enumerate(CODES)}
    rows = []
    for town, sq, text in docs.select("cd_ibge", "sq_candidato", "text").iter_rows():
        counts = np.zeros(len(CODES))
        for t in aitext.tokens(text or ""):
            code = words.get(t)
            if code is not None:
                counts[index[code]] += 1
        total = counts.sum()
        if total >= MIN_HITS:
            rows.append((town, str(sq), int(total), *(counts / total)))
    schema = ["cd_ibge", "sq_candidato", "hits", *(f"e_{c}" for c in CODES)]
    if not rows:
        raise PowerError("no platform reaches the minimum number of hits")
    return pl.DataFrame(rows, schema=schema, orient="row")


# --- Reading


def read_races(store: Store, path: str, half: frozenset[str]) -> pl.DataFrame:
    """One row per exploration town with no second round and two candidacies with votes:
    the top two (`sq_1` won) and their shares of the town's round-1 votes."""
    with tempfile.TemporaryDirectory() as tmp:
        local = Path(tmp) / "votes.parquet"
        store.download(path, local)
        df = pl.read_parquet(local, columns=VOTE_COLUMNS)
    df = restrict(df, half)
    destination = pl.col("nm_tipo_destinacao_votos")
    votes = pl.coalesce(
        pl.col("qt_votos_nominais_validos").cast(pl.Float64),
        pl.col("qt_votos_nominais").cast(pl.Float64),
    )
    mayor = df.filter(
        (pl.col("cd_cargo").cast(pl.Int64, strict=False) == 11)
        & (pl.col("cd_tipo_eleicao").cast(pl.Int64, strict=False) == 2)
    ).with_columns(pl.col("nr_turno").cast(pl.Int64, strict=False))
    second = mayor.filter(pl.col("nr_turno") == 2)["cd_ibge"].unique()
    per = (
        mayor.filter(
            (pl.col("nr_turno") == 1)
            & ~pl.col("cd_ibge").is_in(second.to_list())
            & (destination.is_null() | (destination == VALID))
        )
        .group_by("cd_ibge", "sq_candidato")
        .agg(votes.sum().alias("votes"))
        .filter(pl.col("votes") > 0)
        .with_columns(
            pl.col("votes").sum().over("cd_ibge").alias("town_votes"),
            pl.col("sq_candidato").cast(pl.Utf8),
        )
        .sort("cd_ibge", "votes", "sq_candidato", descending=[False, True, False])
        .with_columns(pl.int_range(pl.len()).over("cd_ibge").alias("rank"))
    )
    top = per.filter(pl.col("rank") < 2).with_columns(
        (pl.col("votes") / pl.col("town_votes")).alias("share")
    )
    first = top.filter(pl.col("rank") == 0).select(
        "cd_ibge", pl.col("sq_candidato").alias("sq_1"), pl.col("share").alias("share_1")
    )
    runner = top.filter(pl.col("rank") == 1).select(
        "cd_ibge", pl.col("sq_candidato").alias("sq_2"), pl.col("share").alias("share_2")
    )
    out = first.join(runner, on="cd_ibge", how="inner")
    return out.filter(pl.col("share_1") > pl.col("share_2"))  # an exact tie has no winner


def read_shares(store: Store, path: str, half: frozenset[str]) -> pl.DataFrame:
    """Budget shares per exploration town and year, long: `cd_ibge`, `year`, `fn`,
    `share`. Only declared years with a positive total."""
    columns = ["cd_ibge", "year", "reported", "total_spending", *(f"fn_{c}" for c in CODES)]
    with tempfile.TemporaryDirectory() as tmp:
        local = Path(tmp) / "panel.parquet"
        store.download(path, local)
        df = pl.read_parquet(local, columns=columns)
    df = restrict(df, half).filter(pl.col("reported") & (pl.col("total_spending") > 0))
    wide = df.select(
        "cd_ibge",
        pl.col("year").cast(pl.Int64),
        *((pl.col(f"fn_{c}") / pl.col("total_spending")).alias(c) for c in CODES),
    )
    return wide.unpivot(
        index=["cd_ibge", "year"], variable_name="fn", value_name="share"
    ).drop_nulls("share")


# --- Design


def is_a(sq: str, other: str) -> bool:
    def h(s: str) -> str:
        return hashlib.sha256(s.encode()).hexdigest()

    return h(sq) < h(other)


def race_rows(races: pl.DataFrame, emph: pl.DataFrame, functions: list[str]) -> pl.DataFrame:
    """Race x function rows for races whose top two both have emphasis: `D`, `W`, `m`."""

    def side(k: int) -> pl.DataFrame:
        names = {c: f"{c}_{k}" for c in emph.columns if c not in ("cd_ibge", "sq_candidato")}
        return emph.rename({**names, "sq_candidato": f"sq_{k}"})

    e1, e2 = side(1), side(2)
    both = races.join(e1, on=["cd_ibge", "sq_1"], how="inner").join(
        e2, on=["cd_ibge", "sq_2"], how="inner"
    )
    rows = []
    for r in both.iter_rows(named=True):
        w = 1.0 if is_a(r["sq_1"], r["sq_2"]) else 0.0  # A is the winner
        sign = 1.0 if w else -1.0
        m = sign * (r["share_1"] - r["share_2"])
        for c in functions:
            rows.append((r["cd_ibge"], c, w, m, sign * (r[f"e_{c}_1"] - r[f"e_{c}_2"])))
    return pl.DataFrame(
        rows,
        schema={
            "cd_ibge": pl.Utf8,
            "fn": pl.Utf8,
            "W": pl.Float64,
            "m": pl.Float64,
            "D": pl.Float64,
        },  # fmt: skip
        orient="row",
    )


def window_change(
    shares: pl.DataFrame, late: tuple[int, ...], early: tuple[int, ...]
) -> pl.DataFrame:
    """Per town and function: mean share over `late` minus mean over `early`."""

    def mean(years: tuple[int, ...], name: str) -> pl.DataFrame:
        return (
            shares.filter(pl.col("year").is_in(list(years)))
            .group_by("cd_ibge", "fn")
            .agg(pl.col("share").mean().alias(name), pl.len().alias(f"n_{name}"))
            .filter(pl.col(f"n_{name}") >= min(MIN_WINDOW_YEARS, len(years)))
        )

    both = mean(late, "late").join(mean(early, "early"), on=["cd_ibge", "fn"], how="inner")
    return both.select("cd_ibge", "fn", (pl.col("late") - pl.col("early")).alias("y"))


def fit(rows: pl.DataFrame, bandwidth: float) -> dict[str, Any]:
    data = (
        rows.filter(pl.col("m").abs() <= bandwidth)
        .sort("cd_ibge", "fn")
        .with_columns(
            (pl.col("W") * pl.col("D")).alias("WD"),
            (pl.col("m") * pl.col("D")).alias("mD"),
            (pl.col("W") * pl.col("m") * pl.col("D")).alias("WmD"),
        )
    )
    out: dict[str, Any] = {
        "bandwidth": bandwidth,
        "races": data["cd_ibge"].n_unique(),
        "rows": data.height,
        "sd_D": float(data["D"].std()) if data.height > 1 else math.nan,
        "sd_y": float(data["y"].std()) if data.height > 1 else math.nan,
    }
    try:
        model = pf.feols("y ~ D + WD + mD + WmD | fn", data=data.to_pandas(),
                         vcov={"CRV1": "cd_ibge"})  # fmt: skip
        b, se = float(model.coef()["WD"]), float(model.se()["WD"])
    except Exception as exc:  # too few rows or a dropped term: reported as not finite
        b = se = math.nan
        out["error"] = type(exc).__name__
    if not (math.isfinite(b) and math.isfinite(se) and se > 0):
        b = se = math.nan
    out.update(b=b, se=se, lo=b - Z95 * se, hi=b + Z95 * se, mde=MDE_FACTOR * se)
    return out


def validity(emph: dict[int, pl.DataFrame], shares: pl.DataFrame, functions: list[str]):
    """Rank correlation, within function and year, of platform emphasis with the town's
    budget share that year: pooled, and per function."""
    parts = []
    for year, e in emph.items():
        long = e.select("cd_ibge", *(pl.col(f"e_{c}").alias(c) for c in functions)).unpivot(
            index="cd_ibge", variable_name="fn", value_name="emphasis"
        )
        parts.append(
            long.join(shares.filter(pl.col("year") == year), on=["cd_ibge", "fn"]).with_columns(
                pl.lit(year).alias("cohort")
            )
        )
    data = pl.concat(parts).with_columns(
        pl.col("emphasis").rank().over("fn", "cohort").alias("re"),
        pl.col("share").rank().over("fn", "cohort").alias("rs"),
    )
    centred = data.with_columns(
        (pl.col("re") - pl.col("re").mean().over("fn", "cohort")).alias("re"),
        (pl.col("rs") - pl.col("rs").mean().over("fn", "cohort")).alias("rs"),
    )

    def corr(d: pl.DataFrame) -> float:
        if d.height < 3:
            return math.nan
        value = d.select(pl.corr("re", "rs")).item()
        return float(value) if value is not None else math.nan

    by_fn = {c: corr(centred.filter(pl.col("fn") == c)) for c in functions}
    return {"pooled": corr(centred), "by_function": by_fn, "rows": centred.height}


# --- Results


def build_results(
    docs: dict[int, pl.DataFrame],
    races: dict[int, pl.DataFrame],
    shares: pl.DataFrame,
    functions_list: list[dict[str, Any]],
) -> dict[str, Any]:
    words = dictionary(functions_list)
    level = (
        shares.filter(pl.col("year").is_in(list(SHARE_YEARS)))
        .group_by("fn")
        .agg(pl.col("share").mean())
        .sort("fn")
    )
    functions = level.filter(pl.col("share") >= MIN_SHARE)["fn"].to_list()
    if len(functions) < 2:
        raise PowerError("fewer than two functions reach the minimum budget share")
    emph = {y: emphasis(docs[y], words) for y in YEARS}
    rows = {y: race_rows(races[y], emph[y], functions) for y in YEARS}
    in_band = {
        y: rows[y].filter(pl.col("m").abs() <= BANDWIDTH)["cd_ibge"].n_unique() for y in YEARS
    }

    late, early = PLACEBO_WINDOWS[POWER_YEAR]
    placebo_rows = rows[POWER_YEAR].join(
        window_change(shares, late, early), on=["cd_ibge", "fn"], how="inner"
    )
    main = fit(placebo_rows, BANDWIDTH)
    total = sum(in_band.values())
    scale = math.sqrt(main["races"] / total) if total and main["races"] else math.nan
    projected = main["mde"] * scale
    limit = MARGIN * SMALLEST
    short = {}
    for y, (s_late, s_early) in SHORT_WINDOWS.items():
        short[str(y)] = fit(
            rows[y].join(window_change(shares, s_late, s_early), on=["cd_ibge", "fn"]),
            BANDWIDTH,
        )
    valid = validity(emph, shares, functions)
    names = {f["code"]: f["name"] for f in functions_list}
    per_function = words_per_function(words)
    powered = math.isfinite(projected) and projected <= limit
    placebo_ok = math.isfinite(main["b"]) and main["lo"] <= 0.0 <= main["hi"]
    valid_ok = math.isfinite(valid["pooled"]) and valid["pooled"] >= VALIDITY_MIN
    return {
        "idea": "0051",
        "words": {"n": len(words), "per_function": per_function},
        "functions": [
            {"code": c, "name": names[c], "mean_share": float(s)}
            for c, s in level.iter_rows()
            if s >= MIN_SHARE
        ],
        "platforms": {
            str(y): {
                "with_text": docs[y].height,
                "with_hits": emph[y].height,
                "median_hits": float(emph[y]["hits"].median()),
            }  # fmt: skip
            for y in YEARS
        },
        "races": {
            str(y): {
                "top_two": races[y].height,
                "both_measured": rows[y]["cd_ibge"].n_unique(),
                "in_bandwidth": in_band[y],
            }  # fmt: skip
            for y in YEARS
        },
        "placebo": main,
        "placebo_other_bandwidths": [fit(placebo_rows, h) for h in OTHER_BANDWIDTHS],
        "placebo_short_2016": short,
        "power": {
            "smallest_effect": SMALLEST,
            "limit": limit,
            "mde_2020_only": main["mde"],
            "mde_projected_both_years": projected,
            "powered": powered,
        },
        "validity": {**valid, "minimum": VALIDITY_MIN, "passes": valid_ok},
        "checks": {
            "powered": powered,
            "placebo_interval_holds_zero": placebo_ok,
            "validity": valid_ok,
            "finite": gate.all_finite([main["b"], main["se"], projected, valid["pooled"]]),
        },
        "reading": "go" if powered and placebo_ok and valid_ok else "stop",
    }


def words_per_function(words: dict[str, str]) -> dict[str, int]:
    out = {c: 0 for c in CODES}
    for code in words.values():
        out[code] += 1
    return out


def run(store: Store, paths: dict[str, str]) -> tuple[str, dict[str, Any]]:
    half = exploration_municipalities(store, national=True)
    docs = {y: gate.read_docs(store, paths[f"docs_{y}"], half, y) for y in YEARS}
    races = {y: read_races(store, paths[f"votes_{y}"], half) for y in YEARS}
    shares = read_shares(store, paths["spending"], half)
    results = gate.clean(build_results(docs, races, shares, load_functions()))
    return summarize(results), results


def _f(value: Any, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}f}"


def summarize(r: dict[str, Any]) -> str:
    p, w, v = r["placebo"], r["power"], r["validity"]
    lines = [
        "# Idea 0051, pre-check: power and validity (exploration half)",
        "",
        "No outcome after an election was read. Nothing here is a finding.",
        "",
        f"Word list: {r['words']['n']} words from the official names of the 28 functions "
        "and their subfunctions. No label by a person or a model.",
        "",
        "| Year | Platforms with text | With 20 hits or more | Median hits | Top-two races "
        "| Both measured | Within 0.10 |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for y in YEARS:
        a, b = r["platforms"][str(y)], r["races"][str(y)]
        lines.append(
            f"| {y} | {a['with_text']} | {a['with_hits']} | {_f(a['median_hits'], 0)} | "
            f"{b['top_two']} | {b['both_measured']} | {b['in_bandwidth']} |"
        )
    lines += [
        "",
        "Functions with a mean budget share of 1% or more in 2013-2016: "
        + ", ".join(f"{f['code']} {f['name']} ({_f(f['mean_share'])})" for f in r["functions"])
        + ".",
        "",
        "## Power (placebo outcome: change in shares before the 2020 election)",
        "",
        "| Bandwidth | Races | b | SE | 95% interval | MDE (2.8 x SE) | SD of D | SD of y |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for e in [p, *r["placebo_other_bandwidths"]]:
        lines.append(
            f"| {e['bandwidth']} | {e['races']} | {_f(e['b'])} | {_f(e['se'])} | "
            f"{_f(e['lo'])} to {_f(e['hi'])} | {_f(e['mde'])} | {_f(e['sd_D'])} | "
            f"{_f(e['sd_y'], 4)} |"
        )
    lines += [
        "",
        f"MDE with races of 2020 only: {_f(w['mde_2020_only'])}. Projected with both years: "
        f"**{_f(w['mde_projected_both_years'])}**. Limit: {w['limit']} "
        f"({MARGIN} x {w['smallest_effect']}). Powered: **{w['powered']}**.",
        "",
        f"Placebo interval holds zero: **{r['checks']['placebo_interval_holds_zero']}**.",
    ]
    for y, e in r["placebo_short_2016"].items():
        lines.append(
            f"Short placebo, races of {y} (2015-2016 minus 2013-2014, not used for power): "
            f"b {_f(e['b'])} (SE {_f(e['se'])}), {e['races']} races."
        )
    lines += [
        "",
        "## Validity (emphasis against the town's budget share, election year)",
        "",
        f"Rank correlation within function: **{_f(v['pooled'])}** over {v['rows']} "
        f"platform-function rows. Minimum: {v['minimum']}. Passes: **{v['passes']}**.",
        "",
        "By function: " + ", ".join(f"{c} {_f(x, 2)}" for c, x in v["by_function"].items()) + ".",
        "",
        f"Reading: **{r['reading']}** (go needs power, a placebo interval that holds zero "
        "and validity).",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    paths = {f"docs_{y}": gate._paths("platform_docs", rf"(^|/)docs_{y}\.parquet$") for y in YEARS}
    for y in YEARS:
        paths[f"votes_{y}"] = gate._paths("tse_results", rf"(^|/)candidate_votes_{y}\.parquet$")
    paths["spending"] = gate._paths("function_spending_panel", r"(^|/)town_year\.parquet$")
    summary, results = run(store, paths)
    write_results(args.out_dir, summary, results)


if __name__ == "__main__":
    main()
