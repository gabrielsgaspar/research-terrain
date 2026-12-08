"""The 2018 base pairs of `deputy_base_panel` per year 2019-2023, with the RP9 money (idea 0040).

Contract of the output: data/contracts/deputy_base_rp9.md. Decisions 0001 and 0011.
Campaign 0039, step s1 (the campaign runs it as step s2).

One row per 2018 base pair (federal deputy x exploration-half town) of `deputy_base_panel` and
year 2019-2023. The 2019-2022 rows copy the panel's speech, rain and payment columns; the 2023
rows are built here with the panel's own functions (`speech_cols`, `rain_arrays`, `rain_year`);
the build checks that those functions give the panel's values for 2019-2022. The rapporteur
(RP9) money that `rp9_panel` holds for the town is added for the year, the next year and the
year before.

No name, CPF, voter id or author code is read or written. Exploration-half rows only: a town
outside both exploration lists is never written, and the build creates no sealed folder.
Nothing is uploaded unless every check has passed.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import polars as pl

from terrain.builds import deputy_base_panel as dbp
from terrain.builds.cell_outcomes import _upload
from terrain.builds.deputy_base_panel import (
    DEPUTY_YEARS_COLUMNS,
    PAIR_YEARS_SCHEMA,
    TOWNS_COLUMNS,
    rain_arrays,
    rain_year,
    read_parquet_typed,
    speech_cols,
)
from terrain.builds.place_outcomes import read_lists
from terrain.builds.polling_place_tenure import BuildError, _file
from terrain.manifest import MANIFEST_NAME, build_manifest, content_hash
from terrain.profile import write_profile
from terrain.storage import Store

__all__ = ["BuildError", "build"]

DATASET = "deputy_base_rp9"
T0 = 2018
COPIED_YEARS = (2019, 2020, 2021, 2022)  # the panel's years of the 2018 term
YEARS = (*COPIED_YEARS, 2023)
RP9_YEARS = (2020, 2021, 2022, 2023, 2024)
RP9_FIRST = RP9_YEARS[0]
KINDS = ("gov", "all")
ROWS_PER_PAIR = len(YEARS)

# Every module whose code decides what this build writes: this file and every module the
# panel build takes code from (the panel build itself is one of them).
CODE_MODULES = (Path(__file__), *dbp.CODE_MODULES)

PAIRS_COLUMNS: dict[str, Any] = {
    "t0": pl.Int64,
    "deputy_id": pl.Int64,
    "cd_ibge": pl.Utf8,
    "uf": pl.Utf8,
    "rgint": pl.Utf8,
    "author_linked": pl.Boolean,
}
RP9_COLUMNS: dict[str, Any] = {
    "cd_ibge": pl.Utf8,
    "year": pl.Int64,
    "population": pl.Int64,
    "rp9_gov_paid": pl.Float64,
    "rp9_gov_paid_pc": pl.Float64,
    "rp9_all_paid": pl.Float64,
    "rp9_all_paid_pc": pl.Float64,
}
RAIN_COLUMNS = dbp.RAIN_COLUMNS
P99_COLUMNS = dbp.P99_COLUMNS

COPIED = (
    "uf",
    "rgint",
    "spoke",
    "speeches_deputy",
    "mentions",
    "mention",
    "shock",
    "author_linked",
    "paid_now",
    "paid_now_any",
)
SHIFTS = (("", 0), ("_next", 1), ("_prev", -1))  # suffix, year offset read


def rp9_names(kind: str) -> list[str]:
    """The nine RP9 columns of one kind, in output order."""
    return [f"rp9_{kind}{s}{a}" for s, _ in SHIFTS for a in ("", "_any", "_pc")]


OUTPUT_SCHEMA: dict[str, Any] = {
    "t0": pl.Int64,
    "deputy_id": pl.Int64,
    "cd_ibge": pl.Utf8,
    "year": pl.Int64,
    "uf": pl.Utf8,
    "rgint": pl.Utf8,
    "spoke": pl.Boolean,
    "mention": pl.Boolean,
    "shock": pl.Boolean,
    "author_linked": pl.Boolean,
    "paid_now_any": pl.Boolean,
    "speeches_deputy": pl.Int64,
    "mentions": pl.Int64,
    "paid_now": pl.Float64,
    "population": pl.Int64,
    **{
        name: (pl.Boolean if name.endswith("_any") else pl.Float64)
        for kind in KINDS
        for name in rp9_names(kind)
    },
}
MONEY_COLUMNS = ["paid_now"] + [
    n for kind in KINDS for n in rp9_names(kind) if not n.endswith("_any")
]

# --- Hashing


def code_sources(modules: tuple[Path, ...] | None = None) -> list[str]:
    return [
        m.read_text(encoding="utf-8") for m in sorted(CODE_MODULES if modules is None else modules)
    ]


def spec() -> str:
    """The constants of the design, as part of the output hash."""
    return (
        f"t0={T0};years={YEARS[0]}-{YEARS[-1]};rp9_years={RP9_YEARS[0]}-{RP9_YEARS[-1]};"
        f"kinds={KINDS};lag=year t, t+1, t-1; a year before {RP9_FIRST} reads 0, false, 0;"
        f"2023 paid_now=2022 paid_next"
    )


def input_hash(
    files: list[dict[str, Any]], split_shas: list[str], code: list[str] | None = None
) -> str:
    shas = ",".join(sorted(f["sha256"] for f in files))
    sources = code_sources() if code is None else code
    return content_hash(shas, ",".join(split_shas), spec(), *sources)


# --- Checks' profile


def _profile(check: str, counts: dict[tuple[str, str], int]) -> None:
    write_profile(check, counts or {("all", "ok"): 0})


def _stop(check: str, found: dict[tuple[str, str], int], total: int, what: str) -> None:
    """Write the counts of a failed check, then raise with the counts only."""
    found.setdefault(("all", "ok"), total)
    _profile(check, found)
    detail = ", ".join(f"{p} {c}={n}" for (p, c), n in sorted(found.items()) if c != "ok")
    raise BuildError(f"{what}: {detail}")


def _by_year(frame: pl.DataFrame, category: str) -> dict[tuple[str, str], int]:
    out: dict[tuple[str, str], int] = {}
    for year, n in frame.group_by("year").len().iter_rows():
        out[(str(year), category)] = int(n)
    return out


def _manifest_of(manifest: dict[str, Any], name: str) -> None:
    if manifest.get("dataset") != name:
        raise BuildError(f"expected the manifest of {name}, got {manifest.get('dataset')}")


# --- Reading


def cut(frame: pl.DataFrame, explore: frozenset[str]) -> pl.DataFrame:
    """The rows whose `cd_ibge` is in an exploration list."""
    return frame.filter(pl.col("cd_ibge").is_in(sorted(explore)))


def read_inputs(
    store: Store,
    entries: dict[str, dict[str, Any]],
    explore: frozenset[str],
    tmp_dir: Path,
) -> dict[str, pl.DataFrame]:
    """Every frame the build reads, typed, each `cd_ibge` frame cut to the exploration half."""
    pairs = read_parquet_typed(store, entries["pairs"], tmp_dir, PAIRS_COLUMNS)
    years = read_parquet_typed(store, entries["pair_years"], tmp_dir, PAIR_YEARS_SCHEMA)
    return {
        "pairs": cut(pairs.filter(pl.col("t0") == T0), explore),
        "pair_years": cut(years.filter(pl.col("t0") == T0), explore),
        "rp9": cut(read_parquet_typed(store, entries["rp9"], tmp_dir, RP9_COLUMNS), explore),
        "towns": cut(read_parquet_typed(store, entries["towns"], tmp_dir, TOWNS_COLUMNS), explore),
        "dy": read_parquet_typed(store, entries["dy"], tmp_dir, DEPUTY_YEARS_COLUMNS),
        "monthly": cut(
            read_parquet_typed(store, entries["monthly"], tmp_dir, RAIN_COLUMNS), explore
        ),
        "p99": cut(read_parquet_typed(store, entries["p99"], tmp_dir, P99_COLUMNS), explore),
    }


# --- Rows


def _check_pairs(pairs: pl.DataFrame) -> None:
    twice = int(pairs.select(pl.struct("deputy_id", "cd_ibge").is_duplicated().sum()).item())
    if twice:
        _stop("deputy_base_rp9_pairs", {("all", "duplicate"): twice}, pairs.height, "pairs")


def copied_rows(pairs: pl.DataFrame, pair_years: pl.DataFrame) -> pl.DataFrame:
    """The 2019-2022 rows: the panel's `t0` = 2018 rows of the pairs, copied.

    A pair without exactly one row in each of the four years, or a row of a pair the pair
    file lacks, stops the build (counts only).
    """
    keys = pairs.select("deputy_id", "cd_ibge").join(
        pl.DataFrame({"year": list(COPIED_YEARS)}, schema={"year": pl.Int64}), how="cross"
    )
    rows = pair_years.filter(pl.col("year").is_in(COPIED_YEARS))
    twice = rows.filter(pl.struct("deputy_id", "cd_ibge", "year").is_duplicated())
    absent = keys.join(rows, on=["deputy_id", "cd_ibge", "year"], how="anti")
    stray = rows.join(pairs.select("deputy_id", "cd_ibge"), on=["deputy_id", "cd_ibge"], how="anti")
    found = {
        **_by_year(twice, "duplicate"),
        **_by_year(absent, "not_in_reference"),
        **_by_year(stray, "inconsistent"),
    }
    if found:
        _stop("deputy_base_rp9_copy", found, rows.height, "panel pair-years")
    return keys.join(rows, on=["deputy_id", "cd_ibge", "year"], how="inner").select(
        pl.lit(T0, dtype=pl.Int64).alias("t0"), "deputy_id", "cd_ibge", "year", *COPIED
    )


def rows_2023(
    pairs: pl.DataFrame,
    pair_years: pl.DataFrame,
    towns: pl.DataFrame,
    dy: pl.DataFrame,
    rain_2023: pl.DataFrame,
) -> pl.DataFrame:
    """The 2023 rows. Speech by `speech_cols`, `shock` from `rain_year` (null where a month or
    `p99_mm` is missing), `paid_now` and `paid_now_any` from the pair's 2022 `paid_next` and
    `paid_next_any`, null where `author_linked` is false."""
    keys = pairs.select("deputy_id", "cd_ibge", pl.lit(2023, dtype=pl.Int64).alias("year"))
    last = pair_years.filter(pl.col("year") == COPIED_YEARS[-1]).select(
        "deputy_id",
        "cd_ibge",
        pl.col("paid_next").alias("_paid"),
        pl.col("paid_next_any").alias("_any"),
    )
    linked = pl.col("author_linked")
    return (
        speech_cols(keys, towns, dy)
        .join(
            rain_2023.filter(pl.col("year") == YEARS[-1]).select("cd_ibge", "shock"),
            on="cd_ibge",
            how="left",
        )
        .join(
            pairs.select("deputy_id", "cd_ibge", "uf", "rgint", "author_linked"),
            on=["deputy_id", "cd_ibge"],
            how="left",
        )  # fmt: skip
        .join(last, on=["deputy_id", "cd_ibge"], how="left")
        .with_columns(
            pl.when(linked).then(pl.col("_paid")).otherwise(None).alias("paid_now"),
            pl.when(linked).then(pl.col("_any")).otherwise(None).alias("paid_now_any"),
        )
        .select(pl.lit(T0, dtype=pl.Int64).alias("t0"), "deputy_id", "cd_ibge", "year", *COPIED)
    )


def self_check(
    copied: pl.DataFrame, towns: pl.DataFrame, dy: pl.DataFrame, rain_years: pl.DataFrame
) -> dict[str, int]:
    """Recompute `spoke`, `mentions` and `shock` for 2019-2022 and stop (counts only) if one
    differs from the copied value where both are known. Returns the counts per column."""
    mine = (
        speech_cols(copied.select("deputy_id", "cd_ibge", "year"), towns, dy)
        .join(rain_years.select("cd_ibge", "year", "shock"), on=["cd_ibge", "year"], how="left")
        .select("deputy_id", "cd_ibge", "year", "spoke", "mentions", "shock")
    )
    both = copied.select("deputy_id", "cd_ibge", "year", "spoke", "mentions", "shock").join(
        mine, on=["deputy_id", "cd_ibge", "year"], suffix="_mine"
    )
    counts: dict[str, int] = {}
    found: dict[tuple[str, str], int] = {}
    for column in ("spoke", "mentions", "shock"):
        theirs, ours = pl.col(column), pl.col(f"{column}_mine")
        wrong = both.filter(theirs.is_not_null() & ours.is_not_null() & (theirs != ours))
        counts[column] = wrong.height
        for key, n in _by_year(wrong, "inconsistent").items():
            found[key] = found.get(key, 0) + n
    if found:
        _stop(
            "deputy_base_rp9_self",
            found,
            both.height,
            "self-check of the panel's speech and rain columns ("
            + ", ".join(f"{c}={n}" for c, n in counts.items())
            + ")",
        )
    return counts


# --- RP9


def check_rp9(towns: list[str], rp9: pl.DataFrame) -> None:
    """Every town of the pairs must have every year 2020-2024 in `rp9`, with its two money
    columns known; a duplicate town-year or a negative value stops the build."""
    need = pl.DataFrame({"cd_ibge": towns}, schema={"cd_ibge": pl.Utf8}).join(
        pl.DataFrame({"year": list(RP9_YEARS)}, schema={"year": pl.Int64}), how="cross"
    )
    have = rp9.filter(pl.col("rp9_gov_paid").is_not_null() & pl.col("rp9_all_paid").is_not_null())
    absent = need.join(have, on=["cd_ibge", "year"], how="anti")
    twice = rp9.filter(pl.struct("cd_ibge", "year").is_duplicated())
    money = [f"rp9_{k}_paid{s}" for k in KINDS for s in ("", "_pc")]
    below = rp9.filter(pl.any_horizontal(pl.col(c) < 0 for c in money).fill_null(False))
    found = {
        **_by_year(absent, "not_in_reference"),
        **_by_year(twice, "duplicate"),
        **_by_year(below, "out_of_range"),
    }
    if found:
        _stop("deputy_base_rp9_rp9", found, need.height, "rp9 town-years")


def rp9_columns(rows: pl.DataFrame, rp9: pl.DataFrame) -> pl.DataFrame:
    """Add `population` and the 18 RP9 columns to rows with `cd_ibge` and `year`.

    For each kind, the value of year t (`rp9_<k>`, `_any` = value above 0, `_pc`), of t + 1
    (`_next`) and of t - 1 (`_prev`). A year before 2020 reads 0, false and 0 (no RP9 can be
    paid before 2020); `population` of a year with no `rp9` row is null.
    """
    out = rows.join(rp9.select("cd_ibge", "year", "population"), on=["cd_ibge", "year"], how="left")
    for suffix, offset in SHIFTS:
        src = rp9.select(
            "cd_ibge",
            (pl.col("year") - offset).alias("year"),
            *[
                pl.col(f"rp9_{k}_paid{a}").alias(f"_{k}{suffix}{a}")
                for k in KINDS
                for a in ("", "_pc")
            ],
        )
        out = out.join(src, on=["cd_ibge", "year"], how="left")
        early = (pl.col("year") + offset) < RP9_FIRST
        out = out.with_columns(
            pl.when(early).then(0.0).otherwise(pl.col(f"_{k}{suffix}{a}")).alias(f"_{k}{suffix}{a}")
            for k in KINDS
            for a in ("", "_pc")
        ).with_columns(
            pl.col(f"_{k}{suffix}").alias(f"rp9_{k}{suffix}") for k in KINDS
        ).with_columns(
            (pl.col(f"rp9_{k}{suffix}") > 0).alias(f"rp9_{k}{suffix}_any") for k in KINDS
        ).with_columns(
            pl.col(f"_{k}{suffix}_pc").alias(f"rp9_{k}{suffix}_pc") for k in KINDS
        )  # fmt: skip
        out = out.drop([c for c in out.columns if c.startswith("_")])
    return out


def check_outputs(
    out: pl.DataFrame, pair_years: pl.DataFrame, pairs: pl.DataFrame, explore: frozenset[str]
) -> None:
    """Columns as in the contract; no pair-year twice; five rows per pair; every `cd_ibge` in
    an exploration list; no negative money; the 2023 `paid_now` equal to the 2022 `paid_next`."""
    if out.columns != list(OUTPUT_SCHEMA):
        raise BuildError("pair_years.parquet: columns differ from the contract")
    found: dict[tuple[str, str], int] = {}

    def add(period: object, category: str, n: int) -> None:
        if n:
            found[(str(period), category)] = found.get((str(period), category), 0) + n

    twice = out.filter(pl.struct("deputy_id", "cd_ibge", "year").is_duplicated())
    for key, n in _by_year(twice, "duplicate").items():
        add(*key, n)
    per_pair = out.group_by("deputy_id", "cd_ibge").len()
    add("all", "inconsistent", int(per_pair.filter(pl.col("len") != ROWS_PER_PAIR).height))
    add("all", "inconsistent", abs(per_pair.height - pairs.height))
    add("all", "not_in_reference", sum(1 for c in out["cd_ibge"] if c not in explore))
    below = out.filter(pl.any_horizontal(pl.col(c) < 0 for c in MONEY_COLUMNS).fill_null(False))
    for key, n in _by_year(below, "out_of_range").items():
        add(*key, n)
    last = pair_years.filter(pl.col("year") == COPIED_YEARS[-1]).select(
        "deputy_id", "cd_ibge", pl.col("paid_next").alias("_paid")
    )
    now = out.filter(pl.col("year") == YEARS[-1]).join(last, on=["deputy_id", "cd_ibge"])
    differs = now.filter(
        (pl.col("paid_now").is_null() != pl.col("_paid").is_null())
        | (pl.col("paid_now") != pl.col("_paid"))
    )
    add(YEARS[-1], "inconsistent", differs.height)
    if found:
        _stop("deputy_base_rp9_output", found, out.height, "output checks failed")


# --- Notes


def _per_year(counts: dict[int, int]) -> str:
    return "/".join(f"{y}:{n}" for y, n in sorted(counts.items()))


def _count(out: pl.DataFrame, condition: pl.Expr) -> dict[int, int]:
    got = dict(out.filter(condition).group_by("year").len().iter_rows())
    return {y: int(got.get(y, 0)) for y in YEARS}


def notes(out: pl.DataFrame, pairs: pl.DataFrame, check: dict[str, int]) -> str:
    in_2020_2023 = out.filter(pl.col("year").is_in(RP9_YEARS) & (pl.col("rp9_gov_any")))
    return (
        f"pairs={pairs.height}, deputies={pairs['deputy_id'].n_unique()}, "
        f"pair_years={_per_year(_count(out, pl.lit(True)))}; "
        f"pair_years_spoke={_per_year(_count(out, pl.col('spoke')))}; "
        f"null_shock={_per_year(_count(out, pl.col('shock').is_null()))}; "
        f"author_linked_rows={out.filter(pl.col('author_linked')).height}; "
        f"rp9_gov_any={_per_year(_count(out, pl.col('rp9_gov_any')))}; "
        f"rp9_all_any={_per_year(_count(out, pl.col('rp9_all_any')))}; "
        f"towns_rp9_gov_any_2020_2023={in_2020_2023['cd_ibge'].n_unique()}; "
        f"self_check_disagreements spoke={check['spoke']}, mentions={check['mentions']}, "
        f"shock={check['shock']}"
    )


# --- Build


def build(
    store: Store,
    panel_manifest: dict[str, Any],
    rp9_manifest: dict[str, Any],
    speech_manifest: dict[str, Any],
    rain_manifest: dict[str, Any],
    *,
    derived_root: str,
    tmp_dir: Path,
    code_commit: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build `pair_years.parquet` into `<derived_root><hash>/`; return the manifest.

    The caller writes the manifest when `status` is `created`. Everything is built and checked
    locally; nothing is uploaded unless every check has passed, and no sealed folder is
    created or read.
    """
    for manifest, name in (
        (panel_manifest, "deputy_base_panel"),
        (rp9_manifest, "rp9_panel"),
        (speech_manifest, "camara_speech_towns"),
        (rain_manifest, "rain_exposure"),
    ):
        _manifest_of(manifest, name)
    explore, split_shas = read_lists(store)
    entries = {
        "pairs": _file(panel_manifest, "/pairs.parquet"),
        "pair_years": _file(panel_manifest, "/pair_years.parquet"),
        "rp9": _file(rp9_manifest, "/town_year.parquet"),
        "towns": _file(speech_manifest, "/towns.parquet"),
        "dy": _file(speech_manifest, "/deputy_years.parquet"),
        "monthly": _file(rain_manifest, "/rain_monthly.parquet"),
        "p99": _file(rain_manifest, "/rain_exposure.parquet"),
    }
    hashed = input_hash(list(entries.values()), split_shas)
    derived_prefix = f"{derived_root}{hashed}/"
    if store.exists(derived_prefix + MANIFEST_NAME):
        existing = json.loads(store.read_bytes(derived_prefix + MANIFEST_NAME))
        existing["status"] = "unchanged"
        return existing

    data = read_inputs(store, entries, explore, tmp_dir)
    pairs = data["pairs"]
    _check_pairs(pairs)
    dbp.check_rain(data["p99"])
    codes = sorted(pairs["cd_ibge"].unique().to_list())
    one_p99 = data["p99"].group_by("cd_ibge").agg(pl.col("p99_mm").first())
    rain = rain_arrays(data["monthly"].filter(pl.col("cd_ibge").is_in(codes)), one_p99, codes)
    rain_years = rain_year(rain, list(YEARS))

    copied = copied_rows(pairs, data["pair_years"])
    check = self_check(copied, data["towns"], data["dy"], rain_years)
    last = rows_2023(pairs, data["pair_years"], data["towns"], data["dy"], rain_years)
    check_rp9(codes, data["rp9"])
    rows = pl.concat([copied, last.select(copied.columns)])
    full = rp9_columns(rows, data["rp9"])
    out = dbp._typed(full.select(list(OUTPUT_SCHEMA)), OUTPUT_SCHEMA, "pair_years.parquet")
    out = out.sort("deputy_id", "cd_ibge", "year")
    check_outputs(out, data["pair_years"], pairs, explore)

    out_dir = tmp_dir / "derived"
    out_dir.mkdir(exist_ok=True)
    dest = out_dir / "pair_years.parquet"
    out.write_parquet(dest)

    # Every check has passed. The manifest is the caller's last step.
    files = [_upload(store, derived_prefix + dest.name, dest)]
    return build_manifest(
        dataset=DATASET,
        stage="build",
        status="created",
        gcs_prefix=derived_prefix,
        files=files,
        inputs=[
            m["gcs_prefix"] + MANIFEST_NAME
            for m in (panel_manifest, rp9_manifest, speech_manifest, rain_manifest)
        ],
        notes=notes(out, pairs, check),
        code_commit=code_commit,
        created_at=created_at,
    )
