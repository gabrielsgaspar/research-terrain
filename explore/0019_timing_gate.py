"""Gate for idea 0019: scale, power and date alignment of show payments (campaign 0020, step s1).

Idea 0019 (`research/ideas/0019-show-timing.md`, "Design"), campaign
`research/campaigns/0020-show-timing/campaign.md` (its run is step s2), decisions 0001 and 0011
(exploration half; Paraná is in the non-Amazon list). It reads `tcepr_shows_panel`
(`commitments.parquet` and `towns.parquet`) and restricts both to the exploration half right after
reading. It writes counts and design numbers only: no election-year month is compared with
anything and no model is fitted. `results.json` carries the three fields that the kill rules of s2
read (`k1.towns_2016_2024`, `power.mde_share`, `k3.share_within_1m`). Nothing on the exploration
half is a finding.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import polars as pl

from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.storage import GCSStore

REPO = Path(__file__).resolve().parents[1]
MANIFESTS = REPO / "data" / "manifests" / "build"

COMMITMENT_COLUMNS = ["cd_ibge", "ym", "vl_net", "fully_reversed", "show_date"]
TOWN_COLUMNS = ["cd_ibge", "year", "eligible"]

FIRST_YEAR, LAST_YEAR = 2013, 2025
ELECTION_YEARS = (2016, 2020, 2024)
WINDOWS = (2016, 2024)
# 2.8 = 1.96 + 0.84: 5% two-sided, 80% power. 0.75: see the summary and the idea's Design.
Z_MDE = 2.8
VAR_FACTOR = 0.75
MDE_NONE = 99.0


# --- Reading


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


def load(
    read: Callable[[str, list[str]], pl.DataFrame], half: frozenset[str]
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Commitments and towns, both restricted to the exploration half on `cd_ibge`."""
    commitments = restrict(read("commitments", COMMITMENT_COLUMNS), half)
    towns = restrict(read("towns", TOWN_COLUMNS), half)
    return commitments, towns


# --- Payments


def payments(df: pl.DataFrame) -> pl.DataFrame:
    """Not fully reversed, `vl_net` > 0, `ym` in 2013-2025. Adds `year`, `month`, `show` (date)."""
    show = pl.col("show_date")
    if df.schema["show_date"] == pl.Utf8:
        show = show.str.to_date(strict=False)
    else:
        show = show.cast(pl.Date, strict=False)
    return (
        df.filter(
            ~pl.col("fully_reversed").fill_null(False)
            & (pl.col("vl_net") > 0)
            & pl.col("ym").is_not_null()
            & ((pl.col("ym") // 100).is_between(FIRST_YEAR, LAST_YEAR))
        )
        .with_columns(
            (pl.col("ym") // 100).alias("year"),
            (pl.col("ym") % 100).alias("month"),
            show.alias("show"),
        )
        .select("cd_ibge", "year", "month", "vl_net", "show")
    )


# --- Blocks


def _share(part: float, whole: float) -> float | None:
    return part / whole if whole > 0 else None


def _towns_in(pay: pl.DataFrame, year: int) -> set[str]:
    return set(pay.filter(pl.col("year") == year)["cd_ibge"].to_list())


def k1(pay: pl.DataFrame) -> dict[str, int]:
    """Towns with a payment in a year, and in both 2016 and 2024."""
    t16, t20, t24 = (_towns_in(pay, y) for y in (2016, 2020, 2024))
    return {
        "towns_2016": len(t16),
        "towns_2020": len(t20),
        "towns_2024": len(t24),
        "towns_2016_2024": len(t16 & t24),
    }


def power(pay: pl.DataFrame, towns: pl.DataFrame) -> dict[str, float | int | None]:
    """Power from January-June counts of 2015, 2017, 2023 and 2025 only (non-election years)."""
    codes = sorted(set(towns["cd_ibge"].drop_nulls().to_list()))
    janjun = pay.filter(pl.col("year").is_in([2015, 2017, 2023, 2025]) & (pl.col("month") <= 6))
    counted: dict[tuple[str, int], int] = {}
    for code, year, n in janjun.group_by(["cd_ibge", "year"]).len().iter_rows():
        counted[(code, year)] = n
    deltas: dict[int, list[int]] = {w: [] for w in WINDOWS}
    levels: list[float] = []
    for w in WINDOWS:
        for code in codes:
            a = counted.get((code, w - 1), 0)
            c = counted.get((code, w + 1), 0)
            deltas[w].append(c - a)
            levels.append((a + c) / 2)
    n_all = len(levels)
    baseline = sum(levels) / n_all if n_all else 0.0
    sd_delta: float | None = None
    se_level: float | None = None
    mde_level: float | None = None
    mde_share: float = MDE_NONE
    if n_all > 2:
        ss = 0.0
        for ds in deltas.values():
            if ds:
                m = sum(ds) / len(ds)
                ss += sum((d - m) ** 2 for d in ds)
        s2 = ss / (n_all - 2)
        sd_delta = math.sqrt(s2)
        se_level = math.sqrt(VAR_FACTOR * s2 / n_all)
        mde_level = Z_MDE * se_level
        if baseline > 0:
            mde_share = mde_level / baseline
    return {
        "n_town_windows": n_all,
        "baseline_janjun": baseline,
        "sd_delta": sd_delta,
        "se_level": se_level,
        "mde_level": mde_level,
        "mde_share": mde_share,
    }


def k3(pay: pl.DataFrame) -> dict[str, float | int | None]:
    """Distance in months between the show date and the commitment month, non-election years."""
    non = pay.filter(~pl.col("year").is_in(ELECTION_YEARS))
    dated = non.filter(pl.col("show").is_not_null())
    d = (pl.col("show").dt.year() * 12 + pl.col("show").dt.month()) - (
        pl.col("year") * 12 + pl.col("month")
    )
    dated = dated.with_columns(d.alias("d"))

    def reais(frame: pl.DataFrame) -> float:
        return float(frame["vl_net"].cast(pl.Float64).sum() or 0.0)

    total = reais(dated)
    return {
        "rows_dated": dated.height,
        "dated_share": _share(total, reais(non)),
        "share_within_1m": _share(reais(dated.filter(pl.col("d").abs() <= 1)), total),
        "share_same_month": _share(reais(dated.filter(pl.col("d") == 0)), total),
        "share_show_earlier": _share(reais(dated.filter(pl.col("d") < -1)), total),
        "share_show_later": _share(reais(dated.filter(pl.col("d") > 1)), total),
    }


def design(towns: pl.DataFrame) -> dict[str, int]:
    """Towns by `eligible` in 2016 and 2024; a town with no row that year counts as unknown."""
    codes = set(towns["cd_ibge"].drop_nulls().to_list())
    out: dict[str, int] = {"towns": len(codes)}
    for e in WINDOWS:
        rows = towns.filter(pl.col("year") == e).unique(subset="cd_ibge", keep="first")
        yes = set(rows.filter(pl.col("eligible") == True)["cd_ibge"].to_list())  # noqa: E712
        no = set(rows.filter(pl.col("eligible") == False)["cd_ibge"].to_list())  # noqa: E712
        out[f"eligible_{e}"] = len(yes)
        out[f"term_limited_{e}"] = len(no)
        out[f"eligible_unknown_{e}"] = len(codes) - len(yes) - len(no)
    return out


def counts(pay: pl.DataFrame) -> dict[str, Any]:
    """Payments, towns with a payment, payments per year."""
    per_year = pay.group_by("year").len().sort("year")
    return {
        "rows": pay.height,
        "towns": pay["cd_ibge"].drop_nulls().n_unique(),
        "years": {str(y): n for y, n in per_year.iter_rows()},
    }


def build_results(commitments: pl.DataFrame, towns: pl.DataFrame) -> dict[str, Any]:
    """Nested dicts, so a kill rule's dotted path (`k1.towns_2016_2024`) resolves."""
    pay = payments(commitments)
    return {
        "k1": k1(pay),
        "power": power(pay, towns),
        "k3": k3(pay),
        "design": design(towns),
        "counts": counts(pay),
    }


# --- Summary


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.1f}%"


def _num(value: float | None, digits: int = 4) -> str:
    return "n/a" if value is None else f"{value:.{digits}g}"


def summarize(results: dict[str, Any]) -> str:
    a, p, c3, d, c = (results[k] for k in ("k1", "power", "k3", "design", "counts"))
    years = ", ".join(f"{y}: {n}" for y, n in c["years"].items())
    return "\n".join(
        [
            "Gate of campaign 0020 (idea 0019) on the exploration half. Counts and design "
            "numbers only: no election-year month is compared and no model is fitted.",
            "",
            "## Scale (k1)",
            "",
            f"- Towns with a payment in 2016: {a['towns_2016']}, in 2020: {a['towns_2020']}, "
            f"in 2024: {a['towns_2024']}.",
            f"- Towns with a payment in both 2016 and 2024: {a['towns_2016_2024']}. This is the "
            "number the rule reads.",
            "",
            "## Power (k2, January-June of 2015, 2017, 2023 and 2025)",
            "",
            f"- Town-windows {p['n_town_windows']}; baseline {_num(p['baseline_janjun'])} "
            f"payments per town-window; sd of the change {_num(p['sd_delta'])}.",
            f"- Standard error of the level {_num(p['se_level'])}; minimum detectable effect "
            f"{_num(p['mde_level'])} payments, or {_num(p['mde_share'])} of the baseline "
            "(99 means no information). The share is the number the rule reads.",
            "- The formula ignores that each town appears in both windows, so it is a little "
            "optimistic. The main run checks the realised precision.",
            "",
            "## Date alignment (k3, non-election years)",
            "",
            f"- Payments with a show date: {c3['rows_dated']}; share of reais with a date: "
            f"{_pct(c3['dated_share'])}.",
            f"- Share of dated reais with the show within 1 month of the commitment month: "
            f"{_pct(c3['share_within_1m'])} (the number the rule reads); same month: "
            f"{_pct(c3['share_same_month'])}; show more than 1 month earlier: "
            f"{_pct(c3['share_show_earlier'])}; more than 1 month later: "
            f"{_pct(c3['share_show_later'])}.",
            "",
            "## Design (eligibility of the mayor)",
            "",
            f"- Towns {d['towns']}. 2016: eligible {d['eligible_2016']}, term-limited "
            f"{d['term_limited_2016']}, unknown {d['eligible_unknown_2016']}. 2024: eligible "
            f"{d['eligible_2024']}, term-limited {d['term_limited_2024']}, unknown "
            f"{d['eligible_unknown_2024']}.",
            "",
            "## Counts",
            "",
            f"- Payments {c['rows']}, towns with a payment {c['towns']}.",
            f"- Payments per year: {years}.",
            "",
            "Nothing on the exploration half is a finding.",
        ]
    )


# --- Entry point


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    half = exploration_municipalities(store, national=True)
    with tempfile.TemporaryDirectory() as tmp:

        def read(name: str, columns: list[str]) -> pl.DataFrame:
            remote = _paths("tcepr_shows_panel", rf"{name}\.parquet$")[0]
            local = Path(tmp) / Path(remote).name
            store.download(remote, local)
            frame = pl.read_parquet(local, columns=columns)
            local.unlink()
            return frame

        commitments, towns = load(read, half)
    results = build_results(commitments, towns)
    write_results(args.out_dir, summarize(results), results)


if __name__ == "__main__":
    main()
