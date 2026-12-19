"""A probe of the PNCP consultation API: counts of procurements by place and mode.

Contract: `data/contracts/pncp_probe.md`. Idea 0049, campaign 0047. Target
`pipeline/acquire/pncp_probe.py`, catalog entry `pncp_probe`.

The Portal Nacional de Contratações Públicas serves procurements by publication date, one
modality code per call, in pages. The probe reads a few sample weeks (the catalog's
`windows`), every modality code of the catalog's list, every page, and stores only counts
and sums: one row per window, esfera, IBGE code of the buying unit, state, modality and
price-registration flag. No CNPJ, no name of a body or a person, no object text and no
control number is stored or logged.

Nobody could call the API while this was written (the host is not reachable from the
machine that wrote it), so nothing about its answers is taken for granted:

- every name the API uses is in the tables right below (`PARAMS`, `TOP`, `FIELDS`);
- an item without a field, or with a value of the wrong kind, counts as null for that
  field and is counted in the notes;
- the notes list the names (never the values) of the top-level keys and item keys seen;
- if the first answer has not the expected top-level shape, the acquire stops with an
  `AcquireError` that names the keys it saw. Later odd answers only mark their cell.

Calls are spread out as the Transferegov acquire spreads them: at most `workers` (1 or 2)
at a time, starting at least `gap` seconds apart, retried with a doubling pause, and an
HTTP 429 holds every thread (`terrain.siconfi.Pacer`, honouring Retry-After). Two caps, on
the number of calls and on the minutes run, end the probe cleanly: what was read is
written, and the notes say which window x modality cells are complete, partial or not
started.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import os
import re
import tempfile
import threading
import time
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from terrain.acquire import AcquireError, _free_prefix
from terrain.catalog import dataset
from terrain.http import Fetcher, HTTPStatusError, UrllibFetcher
from terrain.manifest import build_manifest, latest_manifest, write_manifest
from terrain.siconfi import GaveUp, Pacer, Retry, with_retries
from terrain.storage import GCSStore, Store
from terrain.transferegov import Spacer

ENTRY = "pncp_probe"
FILE = "pncp_probe.jsonl.gz"

# --- The API's names, all of them, in one place ----------------------------------------------

# query parameters of the endpoint
PARAMS = {
    "start": "dataInicial",  # YYYYMMDD
    "end": "dataFinal",  # YYYYMMDD
    "modality": "codigoModalidadeContratacao",
    "page": "pagina",  # from 1
    "size": "tamanhoPagina",
}
# top-level keys of an answer
TOP = {"rows": "data", "total_records": "totalRegistros", "total_pages": "totalPaginas"}
# where each value the probe reads sits in an item (a path of keys)
FIELDS: dict[str, tuple[str, ...]] = {
    "esfera": ("orgaoEntidade", "esferaId"),
    "codigo_ibge": ("unidadeOrgao", "codigoIbge"),
    "uf": ("unidadeOrgao", "ufSigla"),
    "modalidade_id": ("modalidadeId",),
    "modalidade_nome": ("modalidadeNome",),
    "srp": ("srp",),
    "valor_estimado": ("valorTotalEstimado",),
    "valor_homologado": ("valorTotalHomologado",),
    # read in memory only, to count an item sent twice within a cell; never stored
    "control": ("numeroControlePNCP",),
}
MUNICIPAL = "M"  # the esfera of a municipal body
REFUSED = frozenset({400, 422})  # the API refuses the request itself (a code it has not)

# --- What is stored --------------------------------------------------------------------------

KEYS = ("window", "esfera", "codigo_ibge", "uf", "modalidade_id", "modalidade_nome", "srp")
COLUMNS = (*KEYS, "n", "sum_valor_estimado", "sum_valor_homologado", "n_homologado_null")

# --- Bounds the catalog settings must stay within -------------------------------------------

MAX_WORKERS = 2
MIN_GAP = 0.5  # seconds
PAGE_SIZES = (10, 50)
MAX_CALLS = 12_000
MAX_MINUTES = 150.0  # the workflow stops a job at 180
MAX_BODY = 32 * 1024 * 1024  # bytes of one answer
MAX_PAGES = 100_000  # a page count above this is not believed
MAX_NAME_CHARS = 80
MAX_NAMES = 80  # key names kept for the notes
DEAD_AFTER = 3  # cells given up with no answer ever: the API is not there, stop

_ID_SHAPE = re.compile(r"\d{11}")  # a CPF has 11 digits, a CNPJ 14
_KEY_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,39}")


# --- Reading one item ------------------------------------------------------------------------


def _esfera(v: Any) -> str | None:
    return v.upper() if isinstance(v, str) and 1 <= len(v) <= 2 and v.isalpha() else None


def _ibge(v: Any) -> str | None:
    """An IBGE code as text: up to 7 digits (a longer run could be an identifier)."""
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        v = str(v)
    if isinstance(v, str) and v.strip().isdigit() and len(v.strip()) <= 7:
        return v.strip()
    return None


def _uf(v: Any) -> str | None:
    return v.upper() if isinstance(v, str) and len(v) == 2 and v.isalpha() else None


def _code(v: Any) -> int | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, str) and v.isdigit() and len(v) <= 4:
        return int(v)
    return v if isinstance(v, int) and 0 <= v < 10_000 else None


def _label(v: Any) -> str | None:
    """A short label; a text with 11 or more digits in a row, or a long one, is not kept."""
    if not isinstance(v, str):
        return None
    text = " ".join(v.split())
    if not text or len(text) > MAX_NAME_CHARS or _ID_SHAPE.search(text):
        return None
    return text


def _flag(v: Any) -> bool | None:
    return v if isinstance(v, bool) else None


def _money(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, str):
        try:
            v = float(v)
        except ValueError:
            return None
    if isinstance(v, int | float) and math.isfinite(v):
        return float(v)
    return None


def _control(v: Any) -> str | None:
    return v if isinstance(v, str) and v else None


CLEAN: dict[str, Callable[[Any], Any]] = {
    "esfera": _esfera,
    "codigo_ibge": _ibge,
    "uf": _uf,
    "modalidade_id": _code,
    "modalidade_nome": _label,
    "srp": _flag,
    "valor_estimado": _money,
    "valor_homologado": _money,
    "control": _control,
}


def _name(key: Any) -> str:
    """A key as the notes may show it: a plain field name, or a stand-in."""
    return key if isinstance(key, str) and _KEY_NAME.fullmatch(key) else "<other>"


def _dig(item: Any, path: tuple[str, ...]) -> Any:
    """The value at a path of keys, or None if any step is missing."""
    for key in path:
        item = item.get(key) if isinstance(item, dict) else None
    return item


def read_item(item: dict[str, Any]) -> tuple[dict[str, Any], list[str], list[str]]:
    """The values of `FIELDS` in one item, cleaned; the fields absent; the fields unusable.

    Absent: the key (or its parent object) is not in the item, or is null. Unusable: a
    value is there but is not of the expected kind. Both are read as null.
    """
    values: dict[str, Any] = {}
    absent: list[str] = []
    unusable: list[str] = []
    for name, path in FIELDS.items():
        raw = _dig(item, path)
        if raw is None:
            absent.append(name)
            values[name] = None
            continue
        values[name] = CLEAN[name](raw)
        if values[name] is None:
            unusable.append(name)
    return values, absent, unusable


# --- Adding up -------------------------------------------------------------------------------


@dataclass
class Group:
    n: int = 0
    estimado: list[float] = field(default_factory=list)
    homologado: list[float] = field(default_factory=list)
    homologado_null: int = 0


@dataclass
class Tally:
    """Everything the probe keeps of the items it read: sums per group, counts for the notes."""

    groups: dict[tuple[Any, ...], Group] = field(default_factory=dict)
    items: int = 0
    ok_answers: int = 0  # answers with rows and a page count, as expected
    absent: Counter[str] = field(default_factory=Counter)
    unusable: Counter[str] = field(default_factory=Counter)
    top_keys: set[str] = field(default_factory=set)
    item_keys: set[str] = field(default_factory=set)
    nested_keys: dict[str, set[str]] = field(default_factory=dict)
    by_year: Counter[int] = field(default_factory=Counter)
    municipal_by_year: dict[int, Counter[Any]] = field(default_factory=dict)
    municipal_codes: dict[int, set[str]] = field(default_factory=dict)

    def add(self, window: str, item: dict[str, Any]) -> None:
        values, absent, unusable = read_item(item)
        self.items += 1
        self.absent.update(absent)
        self.unusable.update(unusable)
        if len(self.item_keys) < MAX_NAMES:
            self.item_keys.update(_name(k) for k in item)
        for parent in sorted({p[0] for p in FIELDS.values() if len(p) > 1}):
            inner = item.get(parent)
            seen = self.nested_keys.setdefault(parent, set())
            if isinstance(inner, dict) and len(seen) < MAX_NAMES:
                seen.update(_name(k) for k in inner)
        key = (
            window,
            values["esfera"],
            values["codigo_ibge"],
            values["uf"],
            values["modalidade_id"],
            values["modalidade_nome"],
            values["srp"],
        )
        group = self.groups.setdefault(key, Group())
        group.n += 1
        if values["valor_estimado"] is not None:
            group.estimado.append(values["valor_estimado"])
        if values["valor_homologado"] is None:
            group.homologado_null += 1
        else:
            group.homologado.append(values["valor_homologado"])
        year = int(window[:4])
        self.by_year[year] += 1
        if values["esfera"] == MUNICIPAL:
            self.municipal_by_year.setdefault(year, Counter())[values["modalidade_id"]] += 1
            if values["codigo_ibge"] is not None:
                self.municipal_codes.setdefault(year, set()).add(values["codigo_ibge"])

    def rows(self) -> list[dict[str, Any]]:
        """One row per group, sorted; sums do not depend on the order the items came in."""

        def order(key: tuple[Any, ...]) -> tuple[tuple[bool, str], ...]:
            return tuple((v is None, "" if v is None else str(v).rjust(12)) for v in key)

        out = []
        for key in sorted(self.groups, key=order):
            g = self.groups[key]
            row: dict[str, Any] = dict(zip(KEYS, key, strict=True))
            row["n"] = g.n
            row["sum_valor_estimado"] = math.fsum(sorted(g.estimado))
            row["sum_valor_homologado"] = math.fsum(sorted(g.homologado))
            row["n_homologado_null"] = g.homologado_null
            out.append(row)
        return out


# --- Calls -----------------------------------------------------------------------------------


class _CapHit(Exception):
    """A cap was reached before this call could start."""


class Budget:
    """The two caps of a run: calls made (every try counts) and seconds since the start."""

    def __init__(self, max_calls: int, max_seconds: float, clock: Callable[[], float]) -> None:
        self.max_calls, self.max_seconds, self.clock = max_calls, max_seconds, clock
        self.start = clock()
        self.calls = 0
        self.hit = ""  # "", "calls" or "time"
        self._lock = threading.Lock()

    def take(self) -> bool:
        """Count one call; False (and nothing counted) once a cap is reached."""
        with self._lock:
            if not self.hit and self.calls >= self.max_calls:
                self.hit = "calls"
            if not self.hit and self.clock() - self.start >= self.max_seconds:
                self.hit = "time"
            if self.hit:
                return False
            self.calls += 1
            return True


@dataclass(frozen=True)
class Answer:
    """One page as the probe understood it.

    `status`: "ok" (rows and a page count), "empty" (no body: HTTP 204), "refused" (HTTP
    400 or 422), "gave_up" (still failing after its retries), "cap" (not called) or "odd"
    (an answer of another shape).
    """

    status: str
    rows: tuple[dict[str, Any], ...] = ()
    total_records: int | None = None
    total_pages: int = 0
    http: int = 0
    keys: tuple[str, ...] = ()  # top-level key names seen
    why: str = ""  # for "gave_up": the last error (an HTTP status or an exception's type)


def parse(body: Any) -> Answer:
    """The rows and page count of a decoded answer, or "odd" with the key names seen."""
    if not isinstance(body, dict):
        return Answer("odd")
    keys = tuple(sorted({_name(k) for k in body}))[:MAX_NAMES]
    rows, pages = body.get(TOP["rows"]), body.get(TOP["total_pages"])
    total = body.get(TOP["total_records"])
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        return Answer("odd", keys=keys)
    if isinstance(pages, bool) or not isinstance(pages, int) or not 0 <= pages <= MAX_PAGES:
        return Answer("odd", keys=keys)
    if isinstance(total, bool) or not isinstance(total, int) or total < 0:
        total = None
    return Answer("ok", tuple(rows), total, pages, keys=keys)


@dataclass(frozen=True)
class Calls:
    """How every call is made: the fetcher, its retries, the spacing and the caps."""

    fetcher: Fetcher
    retry: Retry
    spacer: Spacer
    budget: Budget

    def page(self, url: str, what: str) -> Answer:
        def once() -> Answer:
            if not self.budget.take():
                raise _CapHit
            self.spacer.wait()
            try:
                body = self.fetcher.read(url, MAX_BODY + 1)
            except HTTPStatusError as err:
                if err.status in REFUSED:
                    return Answer("refused", http=err.status)
                raise
            if len(body) > MAX_BODY:
                return Answer("odd")
            if not body.strip():
                return Answer("empty")
            # a cut or garbled body raises ValueError, which is retried
            return parse(json.loads(body.decode("utf-8")))

        try:
            return with_retries(once, what, *self.retry)
        except GaveUp as err:
            # with_retries ends its message with the last error in brackets
            return Answer("gave_up", why=str(err).rpartition("(")[2].rstrip(")"))
        except _CapHit:
            return Answer("cap")


# --- Settings --------------------------------------------------------------------------------


@dataclass(frozen=True)
class Settings:
    base: str
    endpoint: str
    windows: tuple[tuple[date, date], ...]
    modalities: tuple[int, ...]
    page_size: int
    workers: int
    gap: float
    tries: int
    tries_429: int
    max_calls: int
    max_minutes: float


def _whole(value: Any, what: str, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise AcquireError(f"{ENTRY}: {what} must be a whole number from {low} to {high}")
    return value


def settings(entry: dict[str, Any]) -> Settings:
    """The entry's `pncp:` block, checked against the bounds above."""
    cfg = entry["pncp"]
    days = _whole(cfg["window_days"], "window_days", 1, 31)
    windows = []
    for text in cfg["windows"]:
        try:
            start = date.fromisoformat(str(text))
        except ValueError:
            raise AcquireError(f"{ENTRY}: a window is not a YYYY-MM-DD date") from None
        windows.append((start, start + timedelta(days=days - 1)))
    modalities = tuple(_whole(c, "a modality code", 0, 9999) for c in cfg["modalities"])
    if not windows or not modalities:
        raise AcquireError(f"{ENTRY}: windows and modalities must not be empty")
    if len(set(windows)) != len(windows) or len(set(modalities)) != len(modalities):
        raise AcquireError(f"{ENTRY}: a window or a modality code is listed twice")
    gap, minutes = cfg["gap"], cfg["max_minutes"]
    if isinstance(gap, bool) or not isinstance(gap, int | float) or gap < MIN_GAP:
        raise AcquireError(f"{ENTRY}: gap must be at least {MIN_GAP} seconds")
    if (
        isinstance(minutes, bool)
        or not isinstance(minutes, int | float)
        or not 0 < minutes <= MAX_MINUTES
    ):
        raise AcquireError(f"{ENTRY}: max_minutes must be above 0 and at most {MAX_MINUTES:g}")
    return Settings(
        base=str(cfg["base"]).rstrip("/"),
        endpoint=str(cfg["endpoint"]).strip("/"),
        windows=tuple(windows),
        modalities=modalities,
        page_size=_whole(cfg["page_size"], "page_size", *PAGE_SIZES),
        workers=_whole(cfg["workers"], "workers", 1, MAX_WORKERS),
        gap=float(gap),
        tries=_whole(cfg["tries"], "tries", 1, 10),
        tries_429=_whole(cfg["tries_429"], "tries_429", 1, 10),
        max_calls=_whole(cfg["max_calls"], "max_calls", 1, MAX_CALLS),
        max_minutes=float(minutes),
    )


def window_label(window: tuple[date, date]) -> str:
    return f"{window[0].isoformat()}/{window[1].isoformat()}"


def page_url(cfg: Settings, window: tuple[date, date], code: int, page: int) -> str:
    query = (
        f"{PARAMS['start']}={window[0]:%Y%m%d}&{PARAMS['end']}={window[1]:%Y%m%d}"
        f"&{PARAMS['modality']}={code}&{PARAMS['page']}={page}&{PARAMS['size']}={cfg.page_size}"
    )
    return f"{cfg.base}/{cfg.endpoint}?{query}"


# --- One window x modality cell -------------------------------------------------------------


@dataclass
class Cell:
    """What happened to one window x modality cell.

    `status`: "complete" (every page read), "partial" (some pages read), "failed" (the
    first page gave no usable answer), "refused" (HTTP 400 or 422 on the first page),
    "skipped" (its code was refused in an earlier window) or "not_started" (a cap).
    """

    window: str
    code: int
    status: str
    reported: int | None = None  # the API's totalRegistros
    read: int = 0  # items read, repeats included
    repeats: int = 0  # items whose control number came twice in the cell, counted once
    pages_read: int = 0
    pages: int = 0
    why: str = ""

    def text(self) -> str:
        reported = "?" if self.reported is None else str(self.reported)
        tail = f" [{self.status}{': ' + self.why if self.why else ''}]"
        return (
            f"{self.window[:10]} m{self.code} {reported}/{self.read}/"
            f"{self.pages_read} of {self.pages}{tail if self.status != 'complete' else ''}"
        )


def _odd(what: str, answer: Answer) -> AcquireError:
    return AcquireError(
        f"{ENTRY}: {what}: the answer has not the expected shape. Top-level keys seen: "
        f"{', '.join(answer.keys) or 'none (not an object, or too large)'}. Wanted: "
        f"{TOP['rows']} (a list of objects) and {TOP['total_pages']} (a whole number)."
    )


def probe_cell(
    calls: Calls,
    cfg: Settings,
    window: tuple[date, date],
    code: int,
    tally: Tally,
) -> Cell:
    """Read every page of one cell into `tally`."""
    label = window_label(window)
    cell = Cell(label, code, "not_started")
    what = f"window {label[:10]} modality {code}"
    first = calls.page(page_url(cfg, window, code, 1), f"{what} page 1")
    tally.top_keys.update(first.keys)
    if first.status == "cap":
        return cell
    if first.status == "refused":
        cell.status, cell.why = "refused", f"HTTP {first.http}"
        return cell
    if first.status == "gave_up":
        last = f": {first.why}" if first.why else ""
        cell.status, cell.why = "failed", f"page 1 still failing after its retries{last}"
        return cell
    if first.status == "odd":
        if not tally.ok_answers:
            raise _odd(f"{what} page 1", first)
        cell.status, cell.why = "failed", "page 1 had another shape"
        return cell

    cell.reported, cell.pages = first.total_records, max(first.total_pages, 1)
    numbers = list(range(2, first.total_pages + 1))

    def one(page: int) -> Answer:
        return calls.page(page_url(cfg, window, code, page), f"{what} page {page}")

    if numbers:
        with ThreadPoolExecutor(max_workers=cfg.workers) as pool:
            answers = [first, *pool.map(one, numbers)]
    else:
        answers = [first]

    controls: set[str] = set()
    trouble: Counter[str] = Counter()
    for answer in answers:
        tally.top_keys.update(answer.keys)
        if answer.status not in ("ok", "empty"):
            trouble[answer.status] += 1
            continue
        cell.pages_read += 1
        tally.ok_answers += answer.status == "ok"
        for item in answer.rows:
            cell.read += 1
            control = _control(_dig(item, FIELDS["control"]))
            if control is not None:
                if control in controls:
                    cell.repeats += 1
                    continue
                controls.add(control)
            tally.add(label, item)
    if trouble:
        cell.status = "partial"
        cell.why = ", ".join(f"{n} pages {s}" for s, n in sorted(trouble.items()))
    else:
        cell.status = "complete"
    return cell


# --- Notes -----------------------------------------------------------------------------------


def _names(names: set[str] | tuple[str, ...]) -> str:
    return ", ".join(sorted(names)) or "none"


def build_notes(
    cfg: Settings, cells: list[Cell], tally: Tally, budget: Budget, slowdowns: int
) -> str:
    """The manifest notes: counts and field names only, national totals, no town named."""
    by_status = Counter(c.status for c in cells)
    order = ("complete", "partial", "failed", "refused", "skipped", "not_started")
    caps = {
        "": "No cap was hit.",
        "calls": f"CAP HIT: {cfg.max_calls} calls; the probe is partial.",
        "time": f"CAP HIT: {cfg.max_minutes:g} minutes; the probe is partial.",
    }
    parts = [
        f"PNCP probe: {len(cfg.windows)} windows of "
        f"{(cfg.windows[0][1] - cfg.windows[0][0]).days + 1} days by publication date x "
        f"{len(cfg.modalities)} modality codes, page size {cfg.page_size}.",
        caps[budget.hit],
        f"{budget.calls} calls made (every try counts); {slowdowns} answers asked to slow "
        "down (HTTP 429).",
        "Cells (window x modality): " + ", ".join(f"{by_status[s]} {s}" for s in order) + ".",
    ]
    refused = sorted({(c.code, c.why) for c in cells if c.status == "refused"})
    parts.append(
        "Refused codes: " + (", ".join(f"{code} ({why})" for code, why in refused) or "none") + "."
    )
    for status in ("partial", "failed", "not_started"):
        some = [c for c in cells if c.status == status]
        parts.append(
            f"Cells {status}: "
            + (", ".join(f"{c.window[:10]} m{c.code}" for c in some) or "none")
            + "."
        )
    started = [c for c in cells if c.status in ("complete", "partial")]
    parts.append(
        "Per cell, window start mCODE totalRegistros/items read/pages read of pages: "
        + ("; ".join(c.text() for c in started) or "none")
        + "."
    )
    parts.append(
        f"{sum(c.repeats for c in cells)} items came twice within a cell and were counted once."
    )
    for year in sorted(tally.by_year):
        mun = tally.municipal_by_year.get(year, Counter())
        total = sum(mun.values())
        shares = ", ".join(
            f"m{'?' if code is None else code}={n / total:.3f}"
            for code, n in sorted(mun.items(), key=lambda kv: (kv[0] is None, kv[0] or 0))
        )
        parts.append(
            f"{year}: {tally.by_year[year]} items, {total} municipal (esfera {MUNICIPAL}), "
            f"{len(tally.municipal_codes.get(year, ()))} distinct IBGE codes of municipal "
            f"units; share of municipal items by modality: {shares or 'none'}."
        )
    parts.append(f"Top-level keys seen: {_names(tally.top_keys)}.")
    parts.append(f"Item keys seen: {_names(tally.item_keys)}.")
    for parent, keys in sorted(tally.nested_keys.items()):
        parts.append(f"Keys seen in {parent}: {_names(keys)}.")
    parts.append(
        f"Of {tally.items} items, fields absent or null / of another kind (read as null): "
        + ", ".join(
            f"{'.'.join(path)} {tally.absent[name]}/{tally.unusable[name]}"
            for name, path in FIELDS.items()
        )
        + "."
    )
    parts.append(
        "Raw data is not split by sample half. The API facts are unverified; see the contract."
    )
    return " ".join(parts)


# --- The acquire -----------------------------------------------------------------------------


def write_rows(rows: list[dict[str, Any]], dest: Path) -> None:
    """One JSON object per row, gzipped with a fixed timestamp."""
    with open(dest, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as gz:
        for row in rows:
            gz.write((json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8"))


def check_file(path: Path, n_rows: int) -> None:
    """The written file holds `n_rows` rows with exactly the allowed columns."""
    with gzip.open(path, "rt", encoding="utf-8") as f:
        rows = [json.loads(line) for line in f]
    if len(rows) != n_rows:
        raise AcquireError(f"{ENTRY}: {len(rows)} rows in the file, {n_rows} expected")
    if any(set(row) != set(COLUMNS) for row in rows):
        raise AcquireError(f"{ENTRY}: a row has other columns than the contract's")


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
    """Run the probe. Returns the manifest; uploads only when `created`.

    Write-once: if the entry's folder already has a manifest, nothing is fetched and the old
    manifest is returned as `unchanged`. A cap gives a partial probe (`created`, said in the
    notes). It stops with an `AcquireError`, uploading nothing, when the first answer has
    another shape, or when the run read no item at all.
    """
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

    cfg = settings(entry)
    pacer = Pacer(sleep, clock)
    budget = Budget(cfg.max_calls, cfg.max_minutes * 60.0, clock)
    calls = Calls(
        fetcher,
        Retry(cfg.tries, cfg.tries_429, pacer),
        Spacer(cfg.gap, sleep, clock),
        budget,
    )
    tally = Tally()
    cells: list[Cell] = []
    refused_codes: set[int] = set()
    for window in cfg.windows:
        for code in cfg.modalities:
            label = window_label(window)
            if code in refused_codes:
                cells.append(Cell(label, code, "skipped", why="code refused earlier"))
                continue
            if budget.hit:
                cells.append(Cell(label, code, "not_started"))
                continue
            cell = probe_cell(calls, cfg, window, code, tally)
            cells.append(cell)
            if cell.status == "refused":
                refused_codes.add(code)
            failed = sum(1 for c in cells if c.status == "failed")
            if not tally.ok_answers and failed >= DEAD_AFTER:
                raise AcquireError(
                    f"{ENTRY}: no usable answer from the API: {failed} cells failed and none "
                    f"gave rows ({cell.why}); {budget.calls} calls made"
                )
            print(f"{cell.text()} ({budget.calls} calls)", flush=True)
    if not tally.items:
        counts = Counter(c.status for c in cells)
        raise AcquireError(
            f"{ENTRY}: no item was read ("
            + ", ".join(f"{n} cells {s}" for s, n in sorted(counts.items()))
            + f"); {budget.calls} calls made; top-level keys seen: {_names(tally.top_keys)}"
        )

    rows = tally.rows()
    tmp_dir.mkdir(parents=True, exist_ok=True)
    path = tmp_dir / FILE
    write_rows(rows, path)
    check_file(path, len(rows))
    notes = build_notes(cfg, cells, tally, budget, pacer.slowdowns)

    prefix = _free_prefix(store, root, today)
    store.create(prefix + FILE, path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    template = page_url(cfg, cfg.windows[0], 0, 0).split("?")[0]
    return build_manifest(
        dataset=ENTRY,
        stage="acquire",
        status="created",
        gcs_prefix=prefix,
        files=[{"path": prefix + FILE, "sha256": digest, "bytes": path.stat().st_size}],
        sources=[
            {
                "url": template,
                "last_modified": "",
                "etag": "",
                "bytes": None,
                "calls": budget.calls,
                "rows": len(rows),
            }
        ],
        notes=notes,
        code_commit=code_commit,
    )


def run() -> None:
    """Entry point for `pipeline/acquire/pncp_probe.py`."""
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
    except (AcquireError, GaveUp, HTTPStatusError) as err:
        raise SystemExit(f"acquire failed: {err}") from err
    print(json.dumps({"status": manifest["status"], "gcs_prefix": manifest["gcs_prefix"]}))
