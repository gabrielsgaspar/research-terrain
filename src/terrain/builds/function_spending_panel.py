"""Build the function-spending panel: committed spending in total and on each budget function
per municipality and year, 2013-2024, split by half (idea 0028).

Contract of the output: data/contracts/function_spending_panel.md. Decisions 0003 and 0011.

Inputs: the twelve `tesouro_siconfi_dca_<year>` acquires (Siconfi DCA Annex I-E, written by
`terrain.siconfi`), the built `municipalities` table and `ibge_population_annual`. FINBRA
(2005-2012) is not read: idea 0028 needs 2013-2024 only.

What one town-year holds (committed spending, despesa empenhada, outside the intra-budget part):
- `total_spending`: the line "Despesas Exceto Intraorçamentárias" (letters only, as in
  `terrain.builds.culture_spending_panel`).
- `fn_01` to `fn_28`: the function lines "NN - <name>" (Portaria MOG 42/1999). The
  "FUNN - Demais Subfunções" and subfunction lines ("NN.NNN - ...") are not function lines.
A town that declared the year but gave no line for a function spent nothing on it (0). A town
that did not declare the year has `reported` false and null amounts, never zeros.

Codes and names are matched as `culture_spending_panel` matches them (its `match_year`, with
its reviewed name variants). Checks, each stopping the build after a profile:
- more than 1% of a year's declaring towns give a line twice (those amounts are null);
- more than 1% of a year's declaring towns have a value that is not a number (its text is
  kept in `bad_raw`, a JSON object of column to text);
- fewer than 90% of a year's declaring towns have a health line (10) and fewer than 90% an
  education line (12): every municipality spends on both, so fewer means the line format
  changed.

Rows of exploration-half municipalities (both exploration lists) go to the derived folder;
every other row goes to a sealed folder this build only creates in and never reads.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import polars as pl

import terrain.siconfi as siconfi_acquire
from terrain.builds import culture_spending_panel as culture
from terrain.builds.amendments_panel import _fetch_frame
from terrain.builds.cell_outcomes import _upload
from terrain.builds.place_outcomes import read_lists
from terrain.builds.polling_place_tenure import BuildError, _fetch, _file
from terrain.manifest import MANIFEST_NAME, build_manifest, content_hash
from terrain.profile import write_profile
from terrain.storage import Store

__all__ = ["BuildError", "build"]

DATASET = "function_spending_panel"
YEARS = culture.SICONFI_YEARS  # 2013-2024
SICONFI_TARGETS = culture.SICONFI_TARGETS
FUNCTIONS = tuple(f"{n:02d}" for n in range(1, 29))
FUNCTION_LINE = re.compile(r"^(\d{2})\s*-\s")
CORE = ("10", "12")  # health and education: every municipality spends on both
MIN_CORE_SHARE = 0.90
MAX_BAD_VALUES = culture.MAX_BAD_VALUES
MAX_DUPLICATES = culture.MAX_DUPLICATES

AMOUNTS = ("total_spending", *(f"fn_{f}" for f in FUNCTIONS))
TOWN_YEAR_SCHEMA: dict[str, Any] = {
    "cd_ibge": pl.Utf8,
    "uf": pl.Utf8,
    "year": pl.Int64,
    "reported": pl.Boolean,
    **{c: pl.Float64 for c in AMOUNTS},
    "population": pl.Int64,
    "bad_raw": pl.Utf8,
}
OUTPUTS = ("town_year.parquet",)

# Every module whose code decides what this build writes: this file, the culture build whose
# matching and number rules it reuses, and the Siconfi acquire that wrote the rows it reads.
CODE_MODULES = (Path(__file__), Path(culture.__file__), Path(siconfi_acquire.__file__))


# --- Siconfi ------------------------------------------------------------------------------


def siconfi_rows(
    lines: list[dict[str, Any]], entes: dict[int, str]
) -> tuple[list[dict[str, Any]], int]:
    """One dict per declaring town (code7, source name, amounts, `bad`) and the number of towns
    whose answer gives one of the lines twice (those amounts are null)."""
    by_town: dict[int, list[dict[str, Any]]] = {}
    for line in lines:
        if line.get("coluna") == culture.SICONFI_STAGE:
            by_town.setdefault(int(line["cod_ibge"]), []).append(line)
    rows: list[dict[str, Any]] = []
    duplicated = 0
    for code, town_lines in sorted(by_town.items()):
        found: dict[str, list[Any]] = {c: [] for c in AMOUNTS}
        for line in town_lines:
            conta = str(line.get("conta") or "").strip()
            hit = FUNCTION_LINE.match(conta)
            if culture.letters(conta) == culture.TOTAL_LABEL:
                found["total_spending"].append(line.get("valor"))
            elif hit and hit.group(1) in FUNCTIONS:
                found[f"fn_{hit.group(1)}"].append(line.get("valor"))
        row: dict[str, Any] = {"code7": f"{code:07d}", "source_name": entes.get(code)}
        bad: dict[str, str] = {}
        twice = False
        for col in AMOUNTS:
            values = found[col]
            if len(values) > 1:
                twice = True
                row[col] = None
            elif not values:
                # no total: unknown; no function line: nothing spent on it
                row[col] = None if col == "total_spending" else 0.0
            else:
                row[col], raw = culture.money(values[0])
                if raw is not None:
                    bad[col] = raw
        row["has_core"] = {f: bool(found[f"fn_{f}"]) for f in CORE}
        row["bad"] = bad
        duplicated += twice
        rows.append(row)
    return rows, duplicated


# --- Checks -------------------------------------------------------------------------------


def check_values(rows: list[dict[str, Any]], year: int, duplicated: int) -> int:
    """Stop (after a profile) when more than MAX_BAD_VALUES of the year's towns have a value
    that is not a number, or more than MAX_DUPLICATES give a line twice; return the bad rows."""
    bad = sum(1 for r in rows if r["bad"])
    total = len(rows)
    if total and bad / total > MAX_BAD_VALUES:
        write_profile(
            "siconfi_function_value",
            [(str(year), "ok", total - bad), (str(year), "unparseable", bad)],
        )
        raise BuildError(
            f"siconfi {year}: {bad} of {total} towns have a value that is not a number "
            f"(more than {MAX_BAD_VALUES:.0%})"
        )
    if total and duplicated / total > MAX_DUPLICATES:
        write_profile(
            "siconfi_function_duplicate",
            [(str(year), "ok", total - duplicated), (str(year), "duplicate", duplicated)],
        )
        raise BuildError(
            f"siconfi {year}: {duplicated} of {total} towns give a line twice "
            f"(more than {MAX_DUPLICATES:.0%})"
        )
    return bad


def check_core(rows: list[dict[str, Any]], year: int) -> dict[str, int]:
    """Towns with a health line and with an education line; stop (after a profile) when either
    is below MIN_CORE_SHARE of the year's declaring towns."""
    total = len(rows)
    have = {f: sum(1 for r in rows if r["has_core"][f]) for f in CORE}
    short = [f for f in CORE if total and have[f] / total < MIN_CORE_SHARE]
    if short:
        f = short[0]
        write_profile(
            "siconfi_function_line",
            [(str(year), "ok", have[f]), (str(year), "empty", total - have[f])],
        )
        raise BuildError(
            f"siconfi {year}: only {have[f]} of {total} towns have a line for function {f} "
            f"(at least {MIN_CORE_SHARE:.0%} expected)"
        )
    return have


# --- Table --------------------------------------------------------------------------------


def town_year(
    by_year: dict[int, list[dict[str, Any]]], munis: pl.DataFrame, population: pl.DataFrame
) -> pl.DataFrame:
    """One row per town of `munis` and year of YEARS (TOWN_YEAR_SCHEMA)."""
    schema = {"cd_ibge": pl.Utf8, **{c: pl.Float64 for c in AMOUNTS}, "bad_raw": pl.Utf8}
    frames = []
    for year, rows in sorted(by_year.items()):
        records = [
            {
                "cd_ibge": r["cd_ibge"],
                **{c: r.get(c) for c in AMOUNTS},
                "bad_raw": json.dumps(r["bad"], ensure_ascii=False, sort_keys=True)
                if r["bad"]
                else None,
            }
            for r in rows
        ]
        frames.append(
            pl.DataFrame(records, schema=schema).with_columns(year=pl.lit(year, pl.Int64))
        )
    declared = pl.concat(
        frames or [pl.DataFrame(schema={**schema, "year": pl.Int64})]
    ).with_columns(reported=pl.lit(True))
    grid = munis.select("cd_ibge", "uf").join(
        pl.DataFrame({"year": list(YEARS)}, schema={"year": pl.Int64}), how="cross"
    )
    out = (
        grid.join(declared, on=["cd_ibge", "year"], how="left")
        .join(population, on=["cd_ibge", "year"], how="left")
        .with_columns(reported=pl.col("reported").fill_null(False))
        .sort("cd_ibge", "year")
    )
    return out.select([pl.col(n).cast(t) for n, t in TOWN_YEAR_SCHEMA.items()])


# --- Build --------------------------------------------------------------------------------


def code_sources(modules: tuple[Path, ...] = CODE_MODULES) -> list[str]:
    return [m.read_text(encoding="utf-8") for m in sorted(modules)]


def input_hash(
    files: list[dict[str, Any]], split_shas: list[str], code: list[str] | None = None
) -> str:
    shas = ",".join(sorted(f["sha256"] for f in files))
    return content_hash(shas, ",".join(split_shas), *(code_sources() if code is None else code))


def build(
    store: Store,
    siconfi_manifests: list[dict[str, Any]],
    municipalities_manifest: dict[str, Any],
    population_manifest: dict[str, Any],
    *,
    derived_root: str,
    sealed_root: str,
    tmp_dir: Path,
    code_commit: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build the table, per half; return the manifest. The caller writes it when `status` is
    `created`. The sealed folder is never listed or read. Nothing is uploaded unless every
    check has passed."""
    explore, split_shas = read_lists(store)
    explore_ids = sorted(explore)
    siconfi_entries: dict[int, dict[str, Any]] = {}
    entes_entries: list[dict[str, Any]] = []
    for m in siconfi_manifests:
        entes_entries.append(_file(m, "/entes.json"))
        for f in m["files"]:
            hit = re.search(r"/dca_(\d{4})\.jsonl\.gz$", f["path"])
            if hit:
                if int(hit.group(1)) in siconfi_entries:
                    raise BuildError(f"Siconfi {hit.group(1)}: two files")
                siconfi_entries[int(hit.group(1))] = f
    if sorted(siconfi_entries) != list(YEARS):
        raise BuildError(f"Siconfi years {sorted(siconfi_entries)}, expected 2013-2024")
    muni_entry = _file(municipalities_manifest, "/municipalities.parquet")
    pop_entry = _file(population_manifest, "/ibge_population_annual.parquet")
    entries = [*siconfi_entries.values(), *entes_entries, muni_entry, pop_entry]
    hashed = input_hash(entries, split_shas)
    derived_prefix, sealed_prefix = f"{derived_root}{hashed}/", f"{sealed_root}{hashed}/"
    if store.exists(derived_prefix + MANIFEST_NAME):
        existing = json.loads(store.read_bytes(derived_prefix + MANIFEST_NAME))
        existing["status"] = "unchanged"
        return existing

    tmp_dir.mkdir(parents=True, exist_ok=True)
    munis = _fetch_frame(store, muni_entry, tmp_dir, culture.MUNICIPALITY_COLUMNS)
    population = _fetch_frame(store, pop_entry, tmp_dir, culture.POPULATION_COLUMNS).select(
        pl.col("id_municipio").cast(pl.Utf8).str.zfill(7).alias("cd_ibge"),
        pl.col("ano").cast(pl.Int64).alias("year"),
        pl.col("populacao").cast(pl.Int64).alias("population"),
    )
    entes: dict[int, str] = {}
    for entry in entes_entries:
        path = _fetch(store, entry, tmp_dir)
        for e in json.loads(path.read_text(encoding="utf-8")):
            entes[int(e["cod_ibge"])] = str(e.get("ente") or "")
        path.unlink(missing_ok=True)

    by_year: dict[int, list[dict[str, Any]]] = {}
    notes: list[str] = []
    for year in YEARS:
        path = _fetch(store, siconfi_entries[year], tmp_dir)
        try:
            raw, duplicated = siconfi_rows(culture.read_jsonl_gz(path), entes)
        finally:
            path.unlink(missing_ok=True)
        rows, counts = culture.match_year(raw, year, "siconfi", munis)
        bad = check_values(rows, year, duplicated)
        have = check_core(rows, year)
        by_year[year] = rows
        no_total = sum(1 for r in rows if r["total_spending"] is None)
        notes.append(
            f"{year}: declaring={len(raw)}, matched={len(rows)}, "
            + ", ".join(f"{k}={v}" for k, v in sorted(counts.items()))
            + f", bad_value_rows={bad}, duplicated_lines={duplicated}, no_total={no_total}, "
            + ", ".join(f"with_fn_{f}={have[f]}" for f in CORE)
        )

    panel = town_year(by_year, munis, population)
    half = panel.filter(pl.col("cd_ibge").is_in(explore_ids))
    notes.append(
        f"towns={munis.height}, years={YEARS[0]}-{YEARS[-1]}, "
        f"town_years_reported={int(panel['reported'].sum())} of {panel.height}; "
        f"exploration_half: towns={half['cd_ibge'].n_unique()}, "
        f"town_years_reported={int(half['reported'].sum())} of {half.height}, "
        f"with_population={half.filter(pl.col('population').is_not_null()).height}"
    )

    derived_dir, sealed_dir = tmp_dir / "derived", tmp_dir / "sealed"
    derived_dir.mkdir(exist_ok=True)
    sealed_dir.mkdir(exist_ok=True)
    local: list[tuple[Path, Path]] = []
    for name in OUTPUTS:
        is_explore = panel["cd_ibge"].is_in(explore_ids)
        sealed_file, derived_file = sealed_dir / name, derived_dir / name
        panel.filter(~is_explore).write_parquet(sealed_file, compression="zstd", statistics=False)
        panel.filter(is_explore).write_parquet(derived_file, compression="zstd", statistics=False)
        local.append((sealed_file, derived_file))

    # Every check has passed. Sealed first; the manifest is the caller's last step.
    sealed_files = [_upload(store, sealed_prefix + p.name, p) for p, _ in local]
    files = [_upload(store, derived_prefix + p.name, p) for _, p in local]
    manifest = build_manifest(
        dataset=DATASET,
        stage="build",
        status="created",
        gcs_prefix=derived_prefix,
        files=files,
        inputs=[
            m["gcs_prefix"] + MANIFEST_NAME
            for m in (*siconfi_manifests, municipalities_manifest, population_manifest)
        ],
        notes="; ".join(notes),
        code_commit=code_commit,
        created_at=created_at,
    )
    manifest["sealed_files"] = sealed_files
    return manifest
