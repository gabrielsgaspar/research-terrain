"""Acquire the Pix work plans (transferências especiais) from the Transferegov public API.

Contract: `data/contracts/transferegov_pix_plans.md`. Decision 0022 (official labels as the
gold standard) and idea 0028. Target `pipeline/acquire/transferegov_pix_plans.py`.

The Ministério da Gestão's open API (api-publica.transferegov.gestao.gov.br/especiais/, no
key) serves each table of the transferências especiais module in pages of at most 200 rows.
Five tables are read, every page: beneficiaries (name, state, CNPJ), plans of action (year,
amendment, the budget functions and subfunctions the town chose, current and capital
reais), work plans (status, among them "Legado ADPF 854"), executors (current and capital
reais) and their purposes (function and subfunction codes). The Tesouro's Siconfi `entes`
list (every federal unit with its IBGE code and CNPJ) is stored next to them: it is the
crosswalk from a beneficiary's CNPJ to its IBGE code, which the build applies.

What is stored. Each row keeps only the fields named in `TABLES`, as answered; any other
field (bank accounts, names of people, e-mail addresses) is dropped and only its name is
counted in the notes. Free-text fields are never stored: each is replaced by
`<field>_key`, the SHA-256 of `terrain.pixtext.norm_text` of the text (null when the text is
empty), the same key as the label file and `amendments_objects` use. Rows of every
recipient are stored (both halves of the sample): raw data is not split; the build splits.

Calls are spread out: at most `workers` at a time, starting at least `gap` seconds apart,
and an HTTP 429 holds every thread (`terrain.siconfi.Pacer`, honouring Retry-After). A page
whose call still fails after its retries is fetched again in a later pass (pages already in
are kept for the run); one that fails every pass stops the acquire. A table whose pages do
not add up to its `total_items`, or whose answers change `total_items` part way, stops it;
so does a change of the API's update date during the run.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import tempfile
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from terrain.catalog import dataset
from terrain.http import Fetcher, HTTPStatusError, UrllibFetcher
from terrain.manifest import build_manifest, latest_manifest, write_manifest
from terrain.pixtext import norm_text
from terrain.siconfi import GaveUp, Pacer, Retry, with_retries
from terrain.storage import GCSStore, Store

ENTRY = "transferegov_pix_plans"
PAGE_SIZE = 200  # the API's largest page
MIN_ENTES_MUNICIPALITIES = 5000
PASS_PAUSE = 300.0  # seconds between two passes over the pages still missing
# Rows sharing a table's key but differing in a stored field: counted; above this share of
# the table's rows the acquire stops (identical repeats, which the API sends, are dropped).
MAX_KEY_CONFLICTS = 0.001


class TransferegovError(RuntimeError):
    """The acquire cannot finish; nothing was uploaded."""


@dataclass(frozen=True)
class Table:
    endpoint: str  # path under the API's base
    name: str  # file stem in the bucket
    key: tuple[str, ...]  # the fields that identify a row
    keep: tuple[str, ...]  # fields stored as answered
    texts: tuple[str, ...] = ()  # free-text fields, stored only as `<field>_key`
    min_rows: int = 1  # fewer rows than this stops the acquire (the API answered short)


TABLES: tuple[Table, ...] = (
    Table(
        "beneficiarios-especiais",
        "beneficiarios",
        ("id_beneficiario",),
        ("id_beneficiario", "uf_beneficiario", "nome_beneficiario", "cnpj_beneficiario", "id_ente"),
        min_rows=5000,
    ),
    Table(
        "planos-acao-especiais",
        "planos_acao",
        ("id_plano_acao",),
        (
            "id_plano_acao",
            "codigo_plano_acao",
            "ano_plano_acao",
            "modalidade_plano_acao",
            "situacao_plano_acao",
            "data_aceite_plano_acao",
            "ano_emenda_parlamentar_plano_acao",
            "codigo_parlamentar_emenda_plano_acao",
            "sequencial_emenda_parlamentar_plano_acao",
            "numero_emenda_parlamentar_plano_acao",
            "categoria_despesa_plano_acao",
            "codigo_descricao_areas_politicas_publicas_plano_acao",
            "valor_custeio_plano_acao",
            "valor_investimento_plano_acao",
            "id_beneficiario",
            "id_objeto",
            "nome_objeto",
            "id_programa",
        ),
        texts=(
            "detalhamento_objeto",
            "descricao_programacao_orcamentaria_plano_acao",
            "motivo_impedimento_plano_acao",
        ),
        min_rows=50_000,
    ),
    Table(
        "planos-trabalho-especiais",
        "planos_trabalho",
        ("id_plano_trabalho",),
        (
            "id_plano_trabalho",
            "id_plano_acao",
            "situacao_plano_trabalho",
            "dt_hora_situacao_plano_trabalho",
            "dt_hora_pt_aprovado",
            "ind_orcamento_proprio_plano_trabalho",
            "data_inicio_execucao_plano_trabalho",
            "data_fim_execucao_plano_trabalho",
            "prazo_execucao_meses_plano_trabalho",
            "classificacao_orcamentaria_pt",
            "ind_justificativa_prorrogacao_atraso_pt",
            "ind_justificativa_prorrogacao_paralizacao_pt",
            "ind_orgao_analises_pendentes",
        ),
        texts=("justificativa_prorrogacao_paralizacao_pt",),
        min_rows=40_000,
    ),
    Table(
        "executores-especiais",
        "executores",
        ("id_executor",),
        (
            "id_executor",
            "id_plano_acao",
            "vl_custeio_executor",
            "vl_investimento_executor",
            "ind_recursos_gerenciados_conta_especifica_executor",
        ),
        texts=("objeto_executor",),
        min_rows=50_000,
    ),
    Table(
        "finalidade-especiais",
        "finalidades",
        ("id_executor", "cd_area_politica_publica_tipo_pt", "cd_area_politica_publica_pt"),
        (
            "id_executor",
            "cd_area_politica_publica_tipo_pt",
            "area_politica_publica_tipo_pt",
            "cd_area_politica_publica_pt",
            "area_politica_publica_pt",
        ),
        min_rows=80_000,
    ),
)


def table_file(table: Table) -> str:
    return f"{table.name}.jsonl.gz"


def page_url(base: str, endpoint: str, page: int) -> str:
    return f"{base}/{endpoint}?pagina={page}&tamanho_da_pagina={PAGE_SIZE}"


def text_key(text: Any) -> str | None:
    """SHA-256 of `pixtext.norm_text` of a text, as the label file keys it; None if empty."""
    if text is None:
        return None
    norm = norm_text(str(text))
    return hashlib.sha256(norm.encode("utf-8")).hexdigest() if norm else None


# --- Spreading the calls -------------------------------------------------------------------


class Spacer:
    """Starts calls at least `gap` seconds apart, across every thread of the acquire."""

    def __init__(
        self,
        gap: float,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.gap, self.sleep, self.clock = gap, sleep, clock
        self._lock = threading.Lock()
        self._next = float("-inf")

    def wait(self) -> None:
        with self._lock:
            now = self.clock()
            start = max(now, self._next)
            self._next = start + self.gap
        if start > now:
            self.sleep(start - now)


@dataclass(frozen=True)
class Calls:
    """How every call is made: the fetcher, its retries and the spacing between calls."""

    fetcher: Fetcher
    retry: Retry
    spacer: Spacer

    def json(self, url: str, what: str) -> Any:
        def once() -> Any:
            self.spacer.wait()
            return self.fetcher.json(url)

        return with_retries(once, what, *self.retry)


# --- Pages ----------------------------------------------------------------------------------


def check_page(body: Any, what: str) -> tuple[list[dict[str, Any]], int, int]:
    """The rows, `total_pages` and `total_items` of one answer; stops on any other shape."""
    if not isinstance(body, dict):
        raise TransferegovError(f"{what}: the answer is not an object")
    rows, pages, items = body.get("data"), body.get("total_pages"), body.get("total_items")
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise TransferegovError(f"{what}: the answer has no list of rows")
    if not isinstance(pages, int) or not isinstance(items, int) or pages < 0 or items < 0:
        raise TransferegovError(f"{what}: the answer has no page count")
    return rows, pages, items


def fetch_pages(
    calls: Calls,
    base: str,
    table: Table,
    workers: int,
    cache: Path,
    passes: int,
) -> tuple[list[dict[str, Any]], int]:
    """Every row of `table`, page by page, and the table's `total_items`.

    Page 1 gives the page count. Each page is kept in `cache` (one JSON file per page) once
    in, so a later pass fetches only the pages an earlier one gave up on, `PASS_PAUSE` apart.
    """
    cache.mkdir(parents=True, exist_ok=True)
    first, total_pages, total_items = check_page(
        calls.json(page_url(base, table.endpoint, 1), f"{table.name} page 1"),
        f"{table.name} page 1",
    )

    def one(page: int) -> list[dict[str, Any]] | str:
        path = cache / f"{page:06d}.json"
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
        what = f"{table.name} page {page}"
        try:
            body = calls.json(page_url(base, table.endpoint, page), what)
        except GaveUp as err:
            return str(err)
        rows, _, items = check_page(body, what)
        if items != total_items:
            raise TransferegovError(
                f"{what}: total_items {items}, page 1 said {total_items} (the table changed)"
            )
        if page < total_pages and len(rows) != PAGE_SIZE:
            raise TransferegovError(f"{what}: {len(rows)} rows on a page that is not the last")
        part = path.with_suffix(".part")
        part.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
        part.replace(path)
        return rows

    pages = list(range(2, total_pages + 1))
    gave_up: list[str] = []
    for done in range(1, passes + 1):
        with ThreadPoolExecutor(max_workers=workers) as pool:
            answers = list(pool.map(one, pages))
        gave_up = [a for a in answers if isinstance(a, str)]
        if not gave_up:
            rows = list(first)
            for answer in answers:
                if isinstance(answer, list):
                    rows.extend(answer)
            if len(rows) != total_items:
                raise TransferegovError(
                    f"{table.name}: {len(rows)} rows in {total_pages} pages, "
                    f"total_items {total_items}"
                )
            return rows, total_items
        print(
            f"{table.name}: pass {done} of {passes} left {len(gave_up)} pages "
            f"(first: {gave_up[0]})",
            flush=True,
        )
        if done < passes:
            calls.retry.pacer.back_off(PASS_PAUSE)
    raise TransferegovError(
        f"{table.name}: {len(gave_up)} pages still failing after {passes} passes "
        f"(first: {gave_up[0]})"
    )


# --- Rows -----------------------------------------------------------------------------------


@dataclass
class Kept:
    rows: list[dict[str, Any]]
    dropped_fields: list[str]  # names of the fields answered but not stored
    repeats: int  # identical rows sent more than once, dropped
    conflicts: int  # keys with more than one distinct stored row


def keep_rows(table: Table, answered: list[dict[str, Any]]) -> Kept:
    """The stored rows of a table: the `keep` fields as answered, each text as its key.

    A row without one of the `keep` or `texts` fields stops the acquire (the API changed).
    Identical rows are stored once. Rows are sorted by the table's key, then by content.
    """
    wanted = set(table.keep) | set(table.texts)
    dropped: set[str] = set()
    seen: dict[str, dict[str, Any]] = {}
    for row in answered:
        missing = [f for f in (*table.keep, *table.texts) if f not in row]
        if missing:
            raise TransferegovError(f"{table.name}: a row has no field {missing[0]}")
        dropped.update(f for f in row if f not in wanted)
        out = {f: row[f] for f in table.keep}
        out.update({f"{f}_key": text_key(row[f]) for f in table.texts})
        line = json.dumps(out, ensure_ascii=False, sort_keys=True)
        seen.setdefault(line, out)
    repeats = len(answered) - len(seen)

    def order(item: tuple[str, dict[str, Any]]) -> tuple[Any, ...]:
        line, row = item
        return (*(str(row[k]).zfill(20) for k in table.key), line)

    ordered = sorted(seen.items(), key=order)
    keys = [tuple(row[k] for k in table.key) for _, row in ordered]
    conflicts = len(keys) - len(set(keys))
    if ordered and conflicts / len(ordered) > MAX_KEY_CONFLICTS:
        raise TransferegovError(
            f"{table.name}: {conflicts} of {len(ordered)} rows share a key with another "
            f"stored row (more than {MAX_KEY_CONFLICTS:.1%})"
        )
    return Kept([row for _, row in ordered], sorted(dropped), repeats, conflicts)


def write_rows(rows: list[dict[str, Any]], dest: Path) -> None:
    """One JSON object per row, gzipped with a fixed timestamp."""
    with open(dest, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as gz:
        for row in rows:
            gz.write((json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n").encode())


def fetch_entes(calls: Calls, url: str) -> list[dict[str, Any]]:
    """The Siconfi `entes` list, every esfera, sorted by IBGE code; checked for the build."""
    body = calls.json(url, "entes")
    items = body.get("items") if isinstance(body, dict) else None
    if not isinstance(items, list) or body.get("hasMore"):
        raise TransferegovError("entes: not a complete items list")
    if not all(isinstance(e, dict) for e in items):
        raise TransferegovError("entes: an item is not an object")
    mun = [e for e in items if e.get("esfera") == "M"]
    if len(mun) < MIN_ENTES_MUNICIPALITIES:
        raise TransferegovError(
            f"entes: {len(mun)} municipalities, expected {MIN_ENTES_MUNICIPALITIES}+"
        )
    for e in items:
        code, cnpj = e.get("cod_ibge"), str(e.get("cnpj") or "")
        if not isinstance(code, int) or not (len(cnpj) == 14 and cnpj.isdigit()):
            raise TransferegovError("entes: an item has no integer cod_ibge or 14-digit cnpj")
    cnpjs = [str(e["cnpj"]) for e in items]
    if len(set(cnpjs)) != len(cnpjs):
        raise TransferegovError("entes: a cnpj appears twice")
    return sorted(items, key=lambda e: (e["cod_ibge"], str(e["cnpj"])))


def update_date(calls: Calls, base: str) -> str:
    body = calls.json(f"{base}/data-atualizacao", "data-atualizacao")
    value = body.get("data_ultima_atualizacao") if isinstance(body, dict) else None
    if not isinstance(value, str) or not value:
        raise TransferegovError("data-atualizacao: no date in the answer")
    return value


# --- The acquire ----------------------------------------------------------------------------


def acquire(
    store: Store,
    fetcher: Fetcher,
    entry: dict[str, Any],
    today: date,
    tmp_dir: Path,
    code_commit: str,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> dict[str, Any]:
    """Run the acquire. Returns the manifest; uploads only when `created`.

    Write-once: if the entry's folder already has a manifest, nothing is fetched (the API
    gives no version to compare) and the old manifest is returned as `unchanged`.
    """
    cfg = entry["transferegov"]
    root = str(entry["gcs"])
    old = latest_manifest(store, root)
    if old is not None:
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

    base = str(cfg["base"])
    workers, passes = int(cfg["workers"]), int(cfg["passes"])
    pacer = Pacer(sleep, clock)
    calls = Calls(
        fetcher,
        Retry(int(cfg["tries"]), int(cfg["tries_429"]), pacer),
        Spacer(float(cfg["gap"]), sleep, clock),
    )
    tmp_dir.mkdir(parents=True, exist_ok=True)
    updated = update_date(calls, base)

    local: list[tuple[str, Path]] = []
    sources: list[dict[str, Any]] = []
    notes: list[str] = [f"API data date {updated}."]
    entes_url = str(cfg["entes"])
    entes = fetch_entes(calls, entes_url)
    entes_path = tmp_dir / "entes.json"
    entes_path.write_text(json.dumps(entes, ensure_ascii=False, indent=1), encoding="utf-8")
    local.append(("entes.json", entes_path))
    sources.append({"url": entes_url, "last_modified": "", "etag": "", "bytes": None})
    esferas = sorted({str(e.get("esfera")) for e in entes})
    notes.append(
        f"Siconfi entes: {len(entes)} ("
        + ", ".join(f"{s}={sum(1 for e in entes if e.get('esfera') == s)}" for s in esferas)
        + ")."
    )

    for table in TABLES:
        answered, total = fetch_pages(
            calls, base, table, workers, tmp_dir / "pages" / table.name, passes
        )
        kept = keep_rows(table, answered)
        if len(kept.rows) < table.min_rows:
            raise TransferegovError(
                f"{table.name}: {len(kept.rows)} rows, expected at least {table.min_rows}"
            )
        name = table_file(table)
        write_rows(kept.rows, tmp_dir / name)
        local.append((name, tmp_dir / name))
        sources.append(
            {
                "url": page_url(base, table.endpoint, 0).replace("pagina=0", "pagina=<n>"),
                "last_modified": "",
                "etag": "",
                "bytes": None,
                "rows": len(kept.rows),
                "total_items": total,
            }
        )
        notes.append(
            f"{table.name}: total_items {total}, {len(kept.rows)} rows stored, "
            f"{kept.repeats} identical repeats dropped, {kept.conflicts} key conflicts; "
            f"fields not stored: {', '.join(kept.dropped_fields) or 'none'}; "
            f"texts stored as keys: {', '.join(table.texts) or 'none'}."
        )
        print(f"{table.name}: {len(kept.rows)} rows, {pacer.slowdowns} slow-downs", flush=True)

    if update_date(calls, base) != updated:
        raise TransferegovError("data-atualizacao changed during the acquire; run it again")
    notes.append(f"{pacer.slowdowns} answers asked to slow down (HTTP 429).")

    prefix = f"{root}{today.isoformat()}/"
    n = 2
    while store.list(prefix):
        prefix = f"{root}{today.isoformat()}-{n}/"
        n += 1
    files = []
    for name, path in local:
        store.create(prefix + name, path)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        files.append({"path": prefix + name, "sha256": digest, "bytes": path.stat().st_size})
    return build_manifest(
        dataset=ENTRY,
        stage="acquire",
        status="created",
        gcs_prefix=prefix,
        files=files,
        sources=sources,
        notes=" ".join(notes),
        code_commit=code_commit,
    )


def run() -> None:
    """Entry point for `pipeline/acquire/transferegov_pix_plans.py`."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest-out", required=True, type=Path)
    args = parser.parse_args()
    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    try:
        with tempfile.TemporaryDirectory() as tmp:
            manifest = acquire(
                store,
                UrllibFetcher(),
                dataset(ENTRY),
                datetime.now(UTC).date(),
                Path(tmp),
                os.environ.get("CODE_COMMIT", ""),
            )
            if manifest["status"] == "created":
                write_manifest(manifest, store, args.manifest_out)
            else:
                args.manifest_out.write_text(
                    json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
                )
    except (TransferegovError, GaveUp, HTTPStatusError) as err:
        raise SystemExit(f"acquire failed: {err}") from err
    print(json.dumps({"status": manifest["status"], "gcs_prefix": manifest["gcs_prefix"]}))
