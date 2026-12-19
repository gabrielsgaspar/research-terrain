"""Acquire MiDES commitments per town, month and procurement-mode label (idea 0049).

Contract: `data/contracts/mides_mode_monthly.md`. Target:
`pipeline/acquire/mides_mode_monthly.py`, reading the catalog entry
`mides_mode_monthly`. One BigQuery aggregate of `basedosdados.world_wb_mides.empenho`:
the commitments of the listed states and years, counted and summed per year, month,
state, municipality and `modalidade_licitacao`.

The generic `terrain.basedosdados.acquire` sends no dry run, keeps every grouped row in
memory without a cap and does not clean text. This module reuses its parts and adds three
things: both queries are dry-run first and nothing real is sent if either would scan more
than `maximum_bytes_billed`; the count query is checked against `MAX_ROWS` before the main
query is sent; and the label is cleaned as `terrain.mides` cleans it (a cell with 11 or
more digits in a row is never written).

Nothing here logs or raises a label text or an identifier: notes and profiles hold counts.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import tempfile
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import polars as pl

from terrain.acquire import AcquireError
from terrain.basedosdados import _frame, _rows_per_year, _unchanged
from terrain.bigquery import (
    aggregate_columns,
    build_query,
    build_summary_query,
    default_session,
    dry_run_query,
    run_query,
)
from terrain.catalog import dataset
from terrain.inep import _count, _finish_manifest, _source, _write_parquet
from terrain.manifest import write_manifest
from terrain.profile import write_profile
from terrain.storage import GCSStore, Store

MAX_ROWS = 5_000_000  # grouped rows: run_query keeps every row in memory
MAX_LABEL_CHARS = 80
MAX_BLANKED_SHARE = 0.01  # of the rows received
MAX_BAD_KEY_SHARE = 0.01  # of the rows received
# A cell shaped like a CPF (11 digits) or a CNPJ (14) is never written.
ID_SHAPE = re.compile(r"\d{11}")
LABEL = "modalidade_licitacao"
KEYS = ["ano", "mes", "sigla_uf", "id_municipio", LABEL]
KEY_COLUMNS = ["ano", "mes", "sigla_uf", "id_municipio"]
COUNT = "n_empenhos"
SUM = "sum_valor_final"
OUT_SCHEMA: dict[str, pl.DataType | type[pl.DataType]] = {
    "ano": pl.Int64,
    "mes": pl.Int64,
    "sigla_uf": pl.Utf8,
    "id_municipio": pl.Utf8,
    LABEL: pl.Utf8,
    COUNT: pl.Int64,
    SUM: pl.Float64,
}


def _gb(n: int) -> str:
    return f"{n / 1e9:.2f}"


def _profile(name: str, frame: pl.DataFrame, bad: pl.Expr, bad_category: str) -> None:
    """Write the counts of a failing check: rows per `ano`, `ok` and `bad_category`."""
    counts: dict[tuple[str, str], int] = {}
    grouped = frame.select(pl.col("ano"), bad.alias("_bad")).group_by("ano", "_bad").len()
    for ano, is_bad, n in grouped.iter_rows():
        key = ("all" if ano is None else str(ano), bad_category if is_bad else "ok")
        counts[key] = counts.get(key, 0) + n
    write_profile(name, sorted((p, c, n) for (p, c), n in counts.items())[:60])


def _per_state(frame: pl.DataFrame, flag: pl.Expr) -> dict[str, int]:
    out = frame.filter(flag).group_by("sigla_uf").len()
    return {str(s): n for s, n in out.iter_rows() if s is not None}


def _clean(frame: pl.DataFrame, states: list[str]) -> tuple[pl.DataFrame, dict[str, Any]]:
    """The cleaned, merged and sorted frame, and the per-state counts for the notes."""
    frame = frame.with_columns(
        pl.col("ano").cast(pl.Int64),
        pl.col("mes").cast(pl.Int64),
        pl.col(COUNT).cast(pl.Int64),
        pl.col(SUM).cast(pl.Float64),
    )
    label = pl.col(LABEL)
    null_label = label.is_null()
    blanked = label.is_not_null() & (
        label.str.contains(ID_SHAPE.pattern) | (label.str.len_chars() > MAX_LABEL_CHARS)
    )
    null_value = pl.col(SUM).is_null()
    bad_key = pl.any_horizontal(*(pl.col(c).is_null() for c in KEY_COLUMNS))
    received = frame.height

    # the profile of a failing check, written before the error is raised
    n_bad = frame.filter(bad_key).height
    if received and n_bad / received > MAX_BAD_KEY_SHARE:
        _profile("mides_modes_key", frame, bad_key, "empty")
        raise AcquireError(
            f"mides_modes: {n_bad} of {received} rows have a null year, month, state or "
            f"municipality (more than {MAX_BAD_KEY_SHARE:.0%})"
        )
    n_blanked = frame.filter(blanked).height
    if received and n_blanked / received > MAX_BLANKED_SHARE:
        _profile("mides_modes_blanked", frame, blanked, "other")
        raise AcquireError(
            f"mides_modes: {n_blanked} of {received} labels hold 11 or more digits in a row "
            f"or are longer than {MAX_LABEL_CHARS} characters (more than {MAX_BLANKED_SHARE:.0%})"
        )

    counts = {
        "rows": _per_state(frame, pl.lit(True)),
        "null_label": _per_state(frame, null_label),
        "blanked": _per_state(frame, blanked),
        "null_value": _per_state(frame, null_value),
        "bad_key": _per_state(frame, bad_key),
    }
    counts["bad_key_no_state"] = {"": frame.filter(bad_key & pl.col("sigla_uf").is_null()).height}

    kept = frame.filter(~bad_key).with_columns(
        pl.when(null_label | blanked).then(pl.lit("")).otherwise(label).alias(LABEL),
        pl.col(SUM).fill_null(0.0),
    )
    present = {str(s) for s in kept["sigla_uf"].unique().to_list()}
    missing = [s for s in states if s not in present]
    if missing:
        _profile("mides_modes_states", frame, pl.lit(False), "other")
        raise AcquireError(f"mides_modes: no rows for the listed states {', '.join(missing)}")

    merged = (
        kept.group_by(KEYS)
        .agg(pl.col(COUNT).sum(), pl.col(SUM).sum())
        .sort(KEYS)
        .select(pl.col(c).cast(t) for c, t in OUT_SCHEMA.items())
    )
    labels = (
        merged.filter(pl.col(LABEL) != "").group_by("sigla_uf").agg(pl.col(LABEL).n_unique()).rows()
    )
    counts["labels"] = {str(s): n for s, n in labels}
    return merged, counts


def _notes(
    received: int,
    merged: pl.DataFrame,
    dry_bytes: dict[str, int],
    per_year: dict[str, int],
    counts: dict[str, Any],
    states: list[str],
) -> str:
    parts = [
        f"rows received: {received}",
        f"rows written: {merged.height}",
        f"dry run main: {_gb(dry_bytes['main'])} GB, count: {_gb(dry_bytes['count'])} GB",
        "rows per ano: " + ", ".join(f"{a}={n}" for a, n in per_year.items()),
    ]
    for s in states:
        parts.append(
            f"{s}: rows={counts['rows'].get(s, 0)}, labels={counts['labels'].get(s, 0)}, "
            f"null_label={counts['null_label'].get(s, 0)}, blanked={counts['blanked'].get(s, 0)}, "
            f"null_value={counts['null_value'].get(s, 0)}, bad_key={counts['bad_key'].get(s, 0)}"
        )
    parts.append(f"bad_key without a state: {counts['bad_key_no_state']['']}")
    return "\n".join(parts)


def acquire(
    name: str,
    store: Store,
    session_factory: Callable[[], Any],
    project: str | None,
    today: date,
    tmp_dir: Path,
    code_commit: str,
    entry: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run the acquire for `name`. Uploads the Parquet only when `created`."""
    entry = entry or dataset(name)
    bq = entry.get("bigquery")
    if not isinstance(bq, dict):
        raise AcquireError(f"{name} has no bigquery block in the catalog")
    if bq.get("aggregate") is None:
        raise AcquireError(f"{name} has no aggregate in its bigquery block")
    if not project:
        raise AcquireError("GOOGLE_CLOUD_PROJECT is not set")
    root = entry["gcs"]
    query = build_query(bq)
    summary_query = build_summary_query(bq)
    limit = int(bq["maximum_bytes_billed"])
    states = list(bq["states"])
    session = session_factory()

    # 1. dry runs: no rows read, nothing real sent if either is over the limit
    dry_bytes = {
        "main": dry_run_query(session, bq["endpoint"], project, query, bq["location"], limit),
        "count": dry_run_query(
            session, bq["endpoint"], project, summary_query, bq["location"], limit
        ),
    }
    for kind, n in dry_bytes.items():
        if n > limit:
            raise AcquireError(
                f"mides_modes: the {kind} query would scan {n} bytes, over the limit of {limit}"
            )

    # 2. count, before the main query
    count = int(_count(session, bq, project, summary_query))
    if count > MAX_ROWS:
        raise AcquireError(f"mides_modes: the count is {count} rows, over {MAX_ROWS}")
    min_rows = int(bq.get("min_rows", 1))
    if count < min_rows:
        raise AcquireError(f"mides_modes: the count is {count} rows, fewer than {min_rows}")

    # 3. main query
    result = run_query(
        session,
        bq["endpoint"],
        project,
        query,
        bq["location"],
        limit,
        allowed_columns=aggregate_columns(bq),
    )
    if len(result.rows) != count:
        raise AcquireError(f"the query returned {len(result.rows)} rows, the count says {count}")

    frame = _frame(result)
    per_year = _rows_per_year(frame)
    merged, counts = _clean(frame, states)

    old = _unchanged(store, root, name, query, count, per_year, code_commit)
    if old is not None:
        return old

    tmp_dir.mkdir(parents=True, exist_ok=True)
    out, size = _write_parquet(name, merged, tmp_dir)
    source = {
        **_source(bq, query, result),
        "rows_per_year": per_year,
        "dry_run_bytes": dry_bytes,
    }
    notes = _notes(frame.height, merged, dry_bytes, per_year, counts, states)
    return _finish_manifest(name, store, root, today, out, size, [source], notes, code_commit)


def execute(
    name: str,
    store: Store,
    session_factory: Callable[[], Any],
    project: str | None,
    today: date,
    tmp_dir: Path,
    code_commit: str,
    manifest_out: Path,
    entry: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run one acquire, then write the manifest last (a created one goes to the store too)."""
    manifest = acquire(name, store, session_factory, project, today, tmp_dir, code_commit, entry)
    if manifest["status"] == "created":
        write_manifest(manifest, store, manifest_out)
    else:
        manifest_out.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def run(name: str) -> None:
    """Entry point for `pipeline/acquire/<name>.py`. Contract: pipeline/README.md."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest-out", required=True, type=Path)
    args = parser.parse_args()

    entry = dataset(name)
    scope = entry["bigquery"]["scope"]
    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    try:
        with tempfile.TemporaryDirectory() as tmp:
            manifest = execute(
                name,
                store,
                lambda: default_session(scope),
                os.environ.get("GOOGLE_CLOUD_PROJECT"),
                datetime.now(UTC).date(),
                Path(tmp),
                os.environ.get("CODE_COMMIT", ""),
                args.manifest_out,
                entry,
            )
    except AcquireError as err:
        raise SystemExit(f"acquire failed: {err}") from err
    print(json.dumps({"status": manifest["status"], "gcs_prefix": manifest["gcs_prefix"]}))
