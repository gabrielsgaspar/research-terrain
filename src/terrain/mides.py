"""Acquire MiDES municipal commitments that may pay for shows (idea 0034).

Contract: `data/contracts/mides_shows.md`. Target: `pipeline/acquire/mides_shows.py`,
reading the catalog entry `mides_shows`. MiDES is the World Bank's harmonised table of
municipal commitments (empenhos) from state audit courts, copied to BigQuery by Base dos
Dados (`basedosdados.world_wb_mides.empenho`).

One query, built by `terrain.bigquery` from the catalog block: the listed columns of the
listed states and years, where the description (folded to upper case without accents)
contains a show word and the commitment's value reaches R$ 5,000. The description
(`descricao`) is free text that may hold names or document numbers. It is read in memory
only, one page of rows at a time, by the single-show rule `terrain.showtext.classify`,
and dropped at once: it is never written, logged or raised. What is written is
de-identified, as for `tcepr_shows`: the row's keys, dates, values and budget labels,
the rule's verdict, the artist key, the show date from the text and two flags.

The WHERE clause is a superset of the rule's first test (show words), so every row the
rule could keep is fetched; rows the rule calls `not_show` are counted and dropped.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import tempfile
from collections import Counter
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import polars as pl

from terrain import showtext
from terrain.acquire import AcquireError, _free_prefix, _sha256
from terrain.bigquery import build_query, default_session, run_query
from terrain.catalog import dataset
from terrain.manifest import build_manifest, latest_manifest, write_manifest
from terrain.profile import write_profile
from terrain.storage import GCSStore, Store

ENTRY = "mides_shows"
DESCRIPTION = "descricao"
MIN_VALUE = 5000.0  # reais, the floor of idea 0015 and campaign 0020
MAX_ID_SHAPED_SHARE = 0.01  # of written rows
MAX_BYTES = 2 * 1024**3
# A cell shaped like a CPF (11 digits) or a CNPJ (14) is never written.
ID_SHAPE = re.compile(r"\d{11}")
# Budget labels copied from the source; an ID-shaped cell among them is blanked.
LABEL_COLUMNS = ("elemento_despesa", "funcao", "subfuncao", "modalidade", "modalidade_licitacao")
# The columns the query must select, besides the description.
REQUIRED = (
    "sigla_uf",
    "id_municipio",
    "ano",
    "mes",
    "data",
    "id_empenho_bd",
    "valor_inicial",
    "valor_final",
    *LABEL_COLUMNS,
)
DERIVED = (
    "value",
    "element",
    "item",
    "element_from",
    "subfunction",
    "no_bid",
    "verdict",
    "artist",
    "show_date",
    "includes_travel",
    "tabular_text",
)
CODE = re.compile(r"\s*(\d[\d.]*)")


def rule_sha256() -> str:
    """SHA-256 of the code that decides what is written: this module and the rule."""
    h = hashlib.sha256()
    for path in (Path(__file__), Path(showtext.__file__)):
        h.update(path.read_bytes())
    return h.hexdigest()


def budget_element(label: str | None) -> tuple[str, str, str]:
    """(element, item, how) from MiDES's `elemento_despesa` label.

    The label is a code ("3.3.90.39.23 - Festividades", "33903905"), a name only
    ("Outros Serviços de Terceiros - Pessoa Jurídica"), or empty, depending on the state.
    A code of group 3.3.90 gives the element (its 5th-6th digits) and the item (7th-8th,
    when present): how = "code". A name without a code gives element 39 (third-party
    services, legal entity) or 36 (natural person): how = "name". Anything else gives
    ("", "", "none").
    """
    if not label:
        return "", "", "none"
    m = CODE.match(label)
    if m:
        digits = m.group(1).replace(".", "")
        if digits.startswith("3390") and len(digits) >= 6:
            return digits[4:6], digits[6:8] if len(digits) >= 8 else "", "code"
    t = showtext.normalise(label)
    if "SERVICOS DE TERCEIROS" in t:
        if "PESSOA JURIDICA" in t:
            return "39", "", "name"
        if "PESSOA FISICA" in t:
            return "36", "", "name"
    return "", "", "none"


def subfunction_code(label: str | None) -> str:
    """The three-digit subfunction from `subfuncao` ("392 - Difusão Cultural" or a name)."""
    if not label:
        return ""
    m = re.match(r"\s*(\d{3})\b", label)
    if m:
        return m.group(1)
    return "392" if "DIFUSAO CULTURAL" in showtext.normalise(label) else ""


def _blank_id_shaped(value: Any, counts: Counter[str], state: str) -> Any:
    if isinstance(value, str) and ID_SHAPE.search(value):
        counts[f"{state}:id_shaped_blanked"] += 1
        return ""
    return value


class Keeper:
    """The per-row step of the acquire, applied page by page inside `run_query`.

    It reads the description, classifies the row and returns the output row, or None.
    Counts go to `counts` (keys `<state>:<what>`, values whole numbers); no value of a
    row is kept anywhere else.
    """

    def __init__(self, columns: list[str]) -> None:
        missing = [c for c in (*REQUIRED, DESCRIPTION) if c not in columns]
        if missing:
            raise AcquireError(f"mides: the query lacks columns {', '.join(missing)}")
        self.columns = columns
        self.out_columns = [c for c in columns if c != DESCRIPTION] + list(DERIVED)
        self.index = {c: i for i, c in enumerate(columns)}
        self.counts: Counter[str] = Counter()
        self.received_per_year: Counter[int] = Counter()
        self.written_per_year: Counter[int] = Counter()

    def __call__(self, row: list[Any]) -> list[Any] | None:
        r = {c: row[i] for c, i in self.index.items()}
        text = r.pop(DESCRIPTION) or ""
        state = str(r["sigla_uf"])
        self.counts[f"{state}:received"] += 1
        if r["ano"] is None:  # the partition column; never null in the table's metadata
            self.counts[f"{state}:no_ano"] += 1
            return None
        year = int(r["ano"])
        self.received_per_year[year] += 1
        value = r["valor_inicial"] if r["valor_inicial"] is not None else r["valor_final"]
        if value is None or value < MIN_VALUE:
            self.counts[f"{state}:below_floor"] += 1
            return None
        element, item, how = budget_element(r["elemento_despesa"])
        subfunction = subfunction_code(r["subfuncao"])
        no_bid = "INEXIGIBILIDADE" in showtext.normalise(r["modalidade_licitacao"] or "")
        verdict = showtext.classify(
            text,
            element=element,
            item=item,
            subfunction=subfunction,
            no_bid=no_bid,
            commitment_year=year,
        )
        del text
        self.counts[f"{state}:verdict_{verdict.verdict}"] += 1
        if verdict.verdict == showtext.NOT_SHOW:
            return None
        self.counts[f"{state}:element_{how}"] += 1
        self.counts[f"{state}:written"] += 1
        self.written_per_year[year] += 1
        for c in LABEL_COLUMNS:
            r[c] = _blank_id_shaped(r[c], self.counts, state)
        derived = {
            "value": float(value),
            "element": element,
            "item": item,
            "element_from": how,
            "subfunction": subfunction,
            "no_bid": no_bid,
            "verdict": verdict.verdict,
            "artist": _blank_id_shaped(verdict.artist or "", self.counts, state),
            "show_date": verdict.show_date,
            "includes_travel": verdict.includes_travel,
            "tabular_text": verdict.tabular_text,
        }
        return [r[c] if c in r else derived[c] for c in self.out_columns]


def _frame(columns: list[str], rows: list[list[Any]], kinds: dict[str, Any]) -> pl.DataFrame:
    data = {c: [row[i] for row in rows] for i, c in enumerate(columns)}
    try:
        return pl.DataFrame(data, schema={c: kinds.get(c, pl.Utf8) for c in columns})
    except Exception as err:
        raise AcquireError("mides: a value does not fit its column type") from err


KINDS: dict[str, Any] = {
    "ano": pl.Int64,
    "mes": pl.Int64,
    "data": pl.Date,
    "valor_inicial": pl.Float64,
    "valor_final": pl.Float64,
    "valor_anulacao": pl.Float64,
    "value": pl.Float64,
    "no_bid": pl.Boolean,
    "show_date": pl.Date,
    "includes_travel": pl.Boolean,
    "tabular_text": pl.Boolean,
}


def _check(keeper: Keeper, states: list[str], min_rows: int, received: int) -> None:
    """Stop before upload on too few rows, a listed state with none, or many ID-shaped cells."""
    per_year = [(str(y), "ok", n) for y, n in sorted(keeper.received_per_year.items())][:60]
    if received < min_rows:
        write_profile("mides_rows", per_year or [("all", "ok", received)])
        raise AcquireError(f"mides: the query returned {received} rows, fewer than {min_rows}")
    empty = [s for s in states if keeper.counts[f"{s}:received"] == 0]
    if empty:
        write_profile("mides_states", per_year)
        raise AcquireError(f"mides: no rows for the listed states {', '.join(empty)}")
    written = sum(keeper.written_per_year.values())
    blanked = sum(v for k, v in keeper.counts.items() if k.endswith(":id_shaped_blanked"))
    if written and blanked / written > MAX_ID_SHAPED_SHARE:
        write_profile("mides_id_shaped", [("all", "ok", written), ("all", "other", blanked)])
        raise AcquireError(
            f"mides: {blanked} label cells of {written} written rows hold 11 or more digits "
            f"in a row (more than {MAX_ID_SHAPED_SHARE:.0%})"
        )


def _notes(keeper: Keeper, states: list[str], received: int) -> str:
    parts = [f"rows received: {received}", f"rows written: {sum(keeper.written_per_year.values())}"]
    for s in states:
        keys = sorted(k for k in keeper.counts if k.startswith(f"{s}:"))
        parts.append(f"{s}: " + ", ".join(f"{k.split(':', 1)[1]}={keeper.counts[k]}" for k in keys))
    years = sorted(keeper.written_per_year)
    parts.append(
        "written per ano: " + ", ".join(f"{y}={keeper.written_per_year[y]}" for y in years)
    )
    return "\n".join(parts)


def acquire(
    store: Store,
    session_factory: Callable[[], Any],
    project: str | None,
    today: date,
    tmp_dir: Path,
    code_commit: str,
    entry: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run the acquire. Returns the manifest; uploads only when `created`."""
    entry = entry or dataset(ENTRY)
    bq = entry.get("bigquery")
    if not isinstance(bq, dict):
        raise AcquireError(f"{ENTRY} has no bigquery block in the catalog")
    if not project:
        raise AcquireError("GOOGLE_CLOUD_PROJECT is not set")
    root = entry["gcs"]
    query = build_query(bq)
    keeper = Keeper(list(bq["columns"]))
    rule = rule_sha256()

    result = run_query(
        session_factory(),
        bq["endpoint"],
        project,
        query,
        bq["location"],
        int(bq["maximum_bytes_billed"]),
        allowed_columns=bq["columns"],
        keep=keeper,
    )
    if result.columns != list(bq["columns"]):
        raise AcquireError("mides: the result's columns differ from the catalog's list")
    received = result.rows_received
    states = list(bq["states"])
    _check(keeper, states, int(bq.get("min_rows", 1)), received)

    old = latest_manifest(store, root)
    if old is not None:
        for s in old.get("sources", []):
            if (
                s.get("query") == query
                and s.get("rule_sha256") == rule
                and s.get("rows_received") == received
            ):
                return build_manifest(
                    dataset=ENTRY,
                    stage="acquire",
                    status="unchanged",
                    gcs_prefix=old["gcs_prefix"],
                    files=old["files"],
                    sources=old["sources"],
                    notes=old.get("notes", ""),
                    code_commit=code_commit,
                )

    frame = _frame(keeper.out_columns, result.rows, KINDS).sort(
        ["sigla_uf", "id_municipio", "ano", "mes", "id_empenho_bd"], nulls_last=True
    )
    tmp_dir.mkdir(parents=True, exist_ok=True)
    out = tmp_dir / f"{ENTRY}.parquet"
    frame.write_parquet(out)
    size = out.stat().st_size
    if size > MAX_BYTES:
        raise AcquireError(f"{out.name} is {size} bytes, over the 2 GB limit")
    prefix = _free_prefix(store, root, today)
    store.create(prefix + out.name, out)
    source = {
        "fonte": "basedosdados",
        "url": bq.get("page"),
        "table": bq["table"],
        "query": query,
        "location": result.location,
        "rows_received": received,
        "rows": frame.height,
        "total_bytes_processed": result.total_bytes_processed,
        "job_id": result.job_id,
        "rule_sha256": rule,
    }
    return build_manifest(
        dataset=ENTRY,
        stage="acquire",
        status="created",
        gcs_prefix=prefix,
        files=[{"path": prefix + out.name, "sha256": _sha256(out), "bytes": size}],
        sources=[source],
        notes=_notes(keeper, states, received),
        code_commit=code_commit,
    )


def run() -> None:
    """Entry point for `pipeline/acquire/mides_shows.py`. Contract: pipeline/README.md."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest-out", required=True, type=Path)
    args = parser.parse_args()

    entry = dataset(ENTRY)
    scope = entry["bigquery"]["scope"]
    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    try:
        with tempfile.TemporaryDirectory() as tmp:
            manifest = acquire(
                store,
                lambda: default_session(scope),
                os.environ.get("GOOGLE_CLOUD_PROJECT"),
                datetime.now(UTC).date(),
                Path(tmp),
                os.environ.get("CODE_COMMIT", ""),
                entry,
            )
            if manifest["status"] == "created":
                write_manifest(manifest, store, args.manifest_out)
            else:
                args.manifest_out.write_text(
                    json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
                )
    except AcquireError as err:
        raise SystemExit(f"acquire failed: {err}") from err
    print(json.dumps({"status": manifest["status"], "gcs_prefix": manifest["gcs_prefix"]}))
