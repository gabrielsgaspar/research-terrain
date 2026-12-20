"""CGU's open-data file of published audits, cut to nine columns.

Contract: `data/contracts/cgu_audits.md`. Idea "audit memory". Target
`pipeline/acquire/cgu_audits.py`, catalog entry `cgu_audits`.

CGU (the federal comptroller) publishes one CSV, `Auditorias.csv`, with a row per published
audit report. Its last column says in which edition of the random audit lotteries (Programa
de Fiscalização por Sorteios Públicos) or of its successor (FEF) the audited town was drawn,
if any. This acquire downloads the file once and stores nine of its columns. It never
stores, logs or notes the report's title or the audited unit's name or acronym: they are
free text and can name people.

Nobody could open the file while this was written (the download host is not reachable from
the machine that wrote it), so nothing about it is taken for granted:

- the encoding is found by trying `ENCODINGS` in order, the separator by trying `SEPARATORS`;
- headers are matched by a normalised name (no accents, no case, no punctuation), by the
  rules in `RULES`, never by position;
- if a needed column is missing the acquire stops, and the error lists the header names
  only, never a value;
- the manifest notes say what the file really looks like (see `build_notes`).
"""

from __future__ import annotations

import argparse
import codecs
import csv
import gzip
import hashlib
import json
import os
import re
import tempfile
import time
import unicodedata
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from http.client import IncompleteRead
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from terrain.acquire import AcquireError, _free_prefix
from terrain.catalog import dataset
from terrain.http import Fetcher, HTTPStatusError, UrllibFetcher
from terrain.manifest import build_manifest, latest_manifest, write_manifest
from terrain.siconfi import GaveUp, Pacer, with_retries
from terrain.storage import GCSStore, Store

ENTRY = "cgu_audits"
FILE = "cgu_audits.jsonl.gz"

# --- What is stored --------------------------------------------------------------------------

# Stored column -> the words its normalised header must hold. A rule is a tuple of
# alternatives; each alternative is a set of words that must all be there.
RULES: dict[str, tuple[frozenset[str], ...]] = {
    "id_tarefa": (frozenset({"id", "tarefa"}),),
    "id_auditoria": (frozenset({"id", "auditoria"}),),
    "data_publicacao": (frozenset({"data", "publicacao"}),),
    "uf": (frozenset({"uf"}), frozenset({"ufs"})),
    "municipio": (frozenset({"municipio"}), frozenset({"municipios"})),
    "tipo_servico": (frozenset({"tipo", "servico"}),),
    "linha_acao": (frozenset({"linha", "acao"}),),
    "grupo_atividade": (frozenset({"grupo", "atividade"}),),
    "edicao_sorteio_fef": (frozenset({"sorteio"}), frozenset({"fef"})),
}
COLUMNS = tuple(RULES)
# Without these the file is of no use. One of `EITHER` is needed too.
NEEDED = ("uf", "municipio", "edicao_sorteio_fef", "data_publicacao")
EITHER = ("tipo_servico", "linha_acao")

# --- Bounds ----------------------------------------------------------------------------------

MAX_MB = 200  # the catalog's max_mb may be lower, never higher
CHUNK = 1 << 20
ENCODINGS = ("utf-8-sig", "cp1252", "latin-1")  # latin-1 decodes anything: the last resort
SEPARATORS = (";", ",", "\t", "|")
MAX_HEADERS = 60  # header names shown in an error or in the notes
MAX_HEADER_CHARS = 60
MAX_VALUE_CHARS = 60  # a value shown in the notes
MAX_EDITIONS = 120  # distinct edition values listed in the notes
TOP = 15  # most common tipo_servico and linha_acao values listed

_ID_SHAPE = re.compile(r"\d{11}")  # a CPF has 11 digits, a CNPJ 14
_YEAR = (
    re.compile(r"^\s*\d{1,2}[/.-]\d{1,2}[/.-](\d{4})(?!\d)"),  # 31/12/2015, with or without time
    re.compile(r"^\s*(\d{4})[/.-]\d{1,2}[/.-]\d{1,2}(?!\d)"),  # 2015-12-31
)


# --- Reading the header ----------------------------------------------------------------------


def normalise(name: str) -> str:
    """A header name without accents, case or punctuation: 'Município ' -> 'municipio'.

    Words run together are split where a capital follows a small letter: the file's real
    headers (first run, 2026-12-19) are 'IdTarefa', 'DataPublicacao', 'UFs', 'Municipios'.
    """
    plain = unicodedata.normalize("NFKD", name)
    plain = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", plain)
    plain = "".join(c for c in plain if not unicodedata.combining(c)).lower()
    return " ".join(re.findall(r"[a-z0-9]+", plain))


def shown(text: str, limit: int = MAX_VALUE_CHARS) -> str:
    """A header name or a category as a note or an error may show it.

    One line, cut to `limit` characters; a text with 11 or more digits in a row (the shape
    of a CPF or CNPJ) is replaced whole.
    """
    flat = " ".join(text.split())
    if _ID_SHAPE.search(flat):
        return "<digits>"
    return flat[:limit]


def header_names(header: list[str]) -> str:
    """The header names for an error or a note, quoted, at most `MAX_HEADERS` of them."""
    names = [f"'{shown(h, MAX_HEADER_CHARS)}'" for h in header[:MAX_HEADERS]]
    more = len(header) - len(names)
    return ", ".join(names) + (f" and {more} more" if more > 0 else "")


def match_headers(header: list[str]) -> tuple[dict[str, int], dict[str, list[int]]]:
    """Where each stored column sits in the header; and the columns matched more than once.

    A header matches a column when its normalised name holds every word of one of the
    column's alternatives. When several headers match one column, the one whose words are
    exactly an alternative's wins ("UF" over "UF do Órgão"); if that does not settle it, the
    column is returned as matched more than once and the caller stops.
    """
    words = [set(normalise(h).split()) for h in header]
    where: dict[str, int] = {}
    twice: dict[str, list[int]] = {}
    for column, alternatives in RULES.items():
        places = [i for i, w in enumerate(words) if any(a <= w for a in alternatives)]
        exact = [i for i in places if words[i] in alternatives]
        if len(places) > 1 and len(exact) == 1:
            places = exact
        if len(places) == 1:
            where[column] = places[0]
        elif places:
            twice[column] = places
    return where, twice


def missing(where: dict[str, int]) -> list[str]:
    """The needed columns that `where` lacks (the either-or pair as one name)."""
    lacking = [c for c in NEEDED if c not in where]
    if not any(c in where for c in EITHER):
        lacking.append(" or ".join(EITHER))
    return lacking


# --- Encoding and separator ------------------------------------------------------------------


def find_encoding(path: Path) -> str:
    """The first of `ENCODINGS` that decodes the whole file."""
    for encoding in ENCODINGS:
        decoder = codecs.getincrementaldecoder(encoding)(errors="strict")
        try:
            with open(path, "rb") as f:
                for chunk in iter(lambda: f.read(CHUNK), b""):
                    decoder.decode(chunk)
                decoder.decode(b"", final=True)
        except UnicodeDecodeError:
            continue
        return encoding
    raise AcquireError(f"{ENTRY}: no encoding of {ENCODINGS} decodes the file")  # unreachable


def find_separator(first_line: str) -> str:
    """The separator under which most headers of the first line match a stored column.

    Ties go to the one that gives more fields, then to the order of `SEPARATORS`.
    """
    best, best_key = SEPARATORS[0], (-1, -1)
    for sep in SEPARATORS:
        try:
            fields = next(csv.reader([first_line], delimiter=sep), [])
        except csv.Error:  # a line too long for one field under this separator
            continue
        where, twice = match_headers(fields)
        # distinct headers, so that a whole line read as one field does not count nine times
        key = (len(set(where.values())) + len(twice), len(fields))
        if key > best_key:
            best, best_key = sep, key
    return best


# --- Counting --------------------------------------------------------------------------------


def year_of(text: str) -> str:
    """The year of a publication date as text, 'empty' or 'unreadable'."""
    if not text:
        return "empty"
    for shape in _YEAR:
        got = shape.match(text)
        if got and 1990 <= int(got.group(1)) <= 2100:
            return got.group(1)
    return "unreadable"


@dataclass
class Tally:
    """What the notes say about the rows: counts only."""

    received: int = 0  # records the CSV reader gave, the header aside
    written: int = 0
    blank: int = 0  # records with no field at all
    wrong_width: int = 0  # records with another number of fields than the header: not written
    with_edition: int = 0
    empty_municipio: int = 0
    many_municipio: Counter[str] = field(default_factory=Counter)  # values with , ; | or /
    empty_uf: int = 0
    digits_municipio: Counter[int] = field(default_factory=Counter)  # all-digit values, by length
    editions: Counter[str] = field(default_factory=Counter)
    years: Counter[str] = field(default_factory=Counter)
    years_with_edition: Counter[str] = field(default_factory=Counter)
    tipo: Counter[str] = field(default_factory=Counter)
    linha: Counter[str] = field(default_factory=Counter)
    ufs: set[str] = field(default_factory=set)
    places: set[tuple[str, str]] = field(default_factory=set)
    places_with_edition: set[tuple[str, str]] = field(default_factory=set)
    tarefas: set[str] = field(default_factory=set)
    auditorias: set[str] = field(default_factory=set)

    def add(self, row: dict[str, str | None]) -> None:
        self.written += 1
        uf, municipio = row["uf"] or "", row["municipio"] or ""
        edition = row["edicao_sorteio_fef"] or ""
        year = year_of(row["data_publicacao"] or "")
        self.years[year] += 1
        if not uf:
            self.empty_uf += 1
        else:
            self.ufs.add(uf.upper())
        if not municipio:
            self.empty_municipio += 1
        else:
            for mark in ",;|/":
                if mark in municipio:
                    self.many_municipio[mark] += 1
            if municipio.isdigit():
                self.digits_municipio[len(municipio)] += 1
            self.places.add((uf.upper(), municipio.upper()))
        if edition:
            self.with_edition += 1
            self.editions[edition] += 1
            self.years_with_edition[year] += 1
            if municipio:
                self.places_with_edition.add((uf.upper(), municipio.upper()))
        self.tipo[row["tipo_servico"] or ""] += 1
        self.linha[row["linha_acao"] or ""] += 1
        if row["id_tarefa"]:
            self.tarefas.add(row["id_tarefa"])
        if row["id_auditoria"]:
            self.auditorias.add(row["id_auditoria"])


def _ranked(counts: Counter[str], limit: int) -> str:
    """'value=n; value=n', most common first (ties by value), at most `limit` values."""
    order = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    parts = [f"'{shown(v) if v else '<empty>'}'={n}" for v, n in order[:limit]]
    rest = order[limit:]
    if rest:
        parts.append(f"and {len(rest)} more values with {sum(n for _, n in rest)} rows")
    return "; ".join(parts) or "none"


def _by_year(counts: Counter[str]) -> str:
    return ", ".join(f"{y}={n}" for y, n in sorted(counts.items())) or "none"


# --- The file --------------------------------------------------------------------------------


@dataclass(frozen=True)
class Source:
    """The downloaded file as found."""

    bytes: int
    sha256: str
    lines: int  # line feeds in the body
    content_length: int | None
    last_modified: str
    etag: str


def download(fetcher: Fetcher, url: str, dest: Path, max_bytes: int) -> Source:
    """Stream `url` to `dest`, never past `max_bytes`.

    A body above the cap (by its Content-Length, or by what arrives) stops with an
    `AcquireError`, which is not retried. A body shorter than its Content-Length raises an
    `OSError`, which is.
    """
    cap = f"{ENTRY}: the file is larger than the cap of {max_bytes} bytes"
    digest = hashlib.sha256()
    size = lines = 0
    with fetcher.get(url) as (headers, stream):
        if headers.content_length is not None and headers.content_length > max_bytes:
            raise AcquireError(f"{cap} (Content-Length {headers.content_length}); nothing stored")
        try:
            with open(dest, "wb") as out:
                for chunk in iter(lambda: stream.read(CHUNK), b""):
                    size += len(chunk)
                    if size > max_bytes:
                        raise AcquireError(f"{cap}; nothing stored")
                    digest.update(chunk)
                    lines += chunk.count(b"\n")
                    out.write(chunk)
        except IncompleteRead as err:
            raise OSError("the body ended early") from err
    if headers.content_length is not None and size != headers.content_length:
        raise OSError(f"got {size} bytes, Content-Length said {headers.content_length}")
    return Source(
        size, digest.hexdigest(), lines, headers.content_length, headers.last_modified, headers.etag
    )


@dataclass(frozen=True)
class Layout:
    """How the file is laid out: found, never assumed."""

    encoding: str
    separator: str
    header: tuple[str, ...]
    where: dict[str, int]


def read_layout(path: Path) -> Layout:
    """Encoding, separator and the place of each stored column; stops if one is missing."""
    encoding = find_encoding(path)
    with open(path, encoding=encoding, newline="") as f:
        first = ""
        for line in f:
            if line.strip():
                first = line.rstrip("\r\n")
                break
    if not first:
        raise AcquireError(f"{ENTRY}: the file is empty; nothing stored")
    separator = find_separator(first)
    header = next(csv.reader([first], delimiter=separator))
    where, twice = match_headers(header)
    found = f"encoding {encoding}, separator {separator!r}, {len(header)} header fields"
    if not where and not twice:
        # Perhaps the file has no header line: its first line is then data, and is not shown.
        raise AcquireError(
            f"{ENTRY}: no expected column name in the first line ({found}); the first line is "
            "not shown because it may be a data row. Nothing stored."
        )
    if twice:
        raise AcquireError(
            f"{ENTRY}: more than one header matches "
            + "; ".join(f"{c} ({header_names([header[i] for i in p])})" for c, p in twice.items())
            + f". Headers ({found}): {header_names(header)}. Nothing stored."
        )
    if len(set(where.values())) < len(where):
        raise AcquireError(
            f"{ENTRY}: one header matches more than one stored column. "
            f"Headers ({found}): {header_names(header)}. Nothing stored."
        )
    lacking = missing(where)
    if lacking:
        raise AcquireError(
            f"{ENTRY}: needed columns not found: {', '.join(lacking)}. "
            f"Headers ({found}): {header_names(header)}. Nothing stored."
        )
    return Layout(encoding, separator, tuple(header), where)


def convert(path: Path, layout: Layout, dest: Path) -> Tally:
    """Write the nine columns of every row to `dest` (gzipped JSON lines), in file order.

    A stored column the file has not is null in every row. A record with another number of
    fields than the header is counted and not written: its values may sit in the wrong
    columns, and free text must not land in a stored one.
    """
    tally = Tally()
    width = len(layout.header)
    with (
        open(path, encoding=layout.encoding, newline="") as f,
        open(dest, "wb") as raw,
        gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as gz,
    ):
        reader = csv.reader(f, delimiter=layout.separator)
        seen_header = False
        try:
            for record in reader:
                if not seen_header:
                    seen_header = any(cell.strip() for cell in record)
                    continue
                tally.received += 1
                if not any(cell.strip() for cell in record):
                    tally.blank += 1
                    continue
                if len(record) != width:
                    tally.wrong_width += 1
                    continue
                row: dict[str, str | None] = {
                    c: record[layout.where[c]].strip() if c in layout.where else None
                    for c in COLUMNS
                }
                tally.add(row)
                gz.write(
                    (json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")
                )
        except csv.Error as err:
            raise AcquireError(
                f"{ENTRY}: the CSV reader stopped at line {reader.line_num} "
                f"({type(err).__name__}; perhaps a stray quote). Nothing stored."
            ) from None
    return tally


def check_file(path: Path, n_rows: int) -> None:
    """The written file holds `n_rows` rows with exactly the stored columns."""
    n = 0
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            n += 1
            if set(json.loads(line)) != set(COLUMNS):
                raise AcquireError(f"{ENTRY}: a row has other columns than the contract's")
    if n != n_rows:
        raise AcquireError(f"{ENTRY}: {n} rows in the file, {n_rows} expected")


# --- Notes -----------------------------------------------------------------------------------


def build_notes(source: Source, layout: Layout, tally: Tally) -> str:
    """The manifest notes: the file's layout and national counts. No title, no unit name."""
    stored = ", ".join(
        f"{c}<-'{shown(layout.header[layout.where[c]], MAX_HEADER_CHARS)}'"
        for c in COLUMNS
        if c in layout.where
    )
    absent = [c for c in COLUMNS if c not in layout.where]
    length = "none sent" if source.content_length is None else str(source.content_length)
    digits = ", ".join(f"{n} with {k} digits" for k, n in sorted(tally.digits_municipio.items()))
    parts = [
        f"CGU Auditorias.csv: {source.bytes} bytes, {source.lines} line feeds, Content-Length "
        f"{length}, source SHA-256 {source.sha256}.",
        f"Encoding found: {layout.encoding}. Separator found: {layout.separator!r}.",
        f"Raw header names ({len(layout.header)}): {header_names(list(layout.header))}.",
        f"Stored columns and their headers: {stored}.",
        f"Stored columns with no header in the file (null in every row): "
        f"{', '.join(absent) or 'none'}.",
        f"Rows received: {tally.received}. Rows written: {tally.written}. Not written: "
        f"{tally.blank} blank, {tally.wrong_width} with another number of fields than the "
        "header.",
        f"Distinct id_tarefa: {len(tally.tarefas)}. Distinct id_auditoria: "
        f"{len(tally.auditorias)}.",
        f"Rows with a non-empty edition: {tally.with_edition}.",
        f"Distinct edition values ({len(tally.editions)}; at most {MAX_EDITIONS} listed, each "
        f"cut to {MAX_VALUE_CHARS} characters): {_ranked(tally.editions, MAX_EDITIONS)}.",
        f"Rows per publication year: {_by_year(tally.years)}.",
        f"Rows with a non-empty edition per publication year: "
        f"{_by_year(tally.years_with_edition)}.",
        f"Rows with empty municipality: {tally.empty_municipio}. Rows with empty UF: "
        f"{tally.empty_uf}. Distinct UF values: {len(tally.ufs)}.",
        f"Non-empty municipality values made of digits only: {digits or 'none'} (none means "
        "the column holds names, not codes).",
        f"Distinct (uf, municipio) pairs: {len(tally.places)}; with a non-empty edition: "
        f"{len(tally.places_with_edition)}.",
        "Rows whose municipality holds a list mark (the header is plural, so a cell may name "
        f"several towns): {dict(sorted(tally.many_municipio.items())) or 'none'}.",
        f"Most common tipo_servico ({TOP} at most): {_ranked(tally.tipo, TOP)}.",
        f"Most common linha_acao ({TOP} at most): {_ranked(tally.linha, TOP)}.",
        "Counts are of audit rows nationally; no outcome data. Raw data is not split by "
        "sample half. The report title and the audited unit's name and acronym are not stored.",
    ]
    return " ".join(parts)


# --- The acquire -----------------------------------------------------------------------------


@dataclass(frozen=True)
class Settings:
    url: str
    max_bytes: int
    tries: int
    tries_429: int


def _whole(value: Any, what: str, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise AcquireError(f"{ENTRY}: {what} must be a whole number from {low} to {high}")
    return value


def settings(entry: dict[str, Any]) -> Settings:
    """The entry's `cgu_audits:` block, checked against the bounds above."""
    cfg = entry["cgu_audits"]
    url = str(cfg["url"])
    if urlsplit(url).scheme != "https" or not urlsplit(url).netloc:
        raise AcquireError(f"{ENTRY}: url must be an https address")
    return Settings(
        url=url,
        max_bytes=_whole(cfg["max_mb"], "max_mb", 1, MAX_MB) * 1024 * 1024,
        tries=_whole(cfg["tries"], "tries", 1, 10),
        tries_429=_whole(cfg["tries_429"], "tries_429", 1, 10),
    )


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
    """Download, cut and store the file. Returns the manifest; uploads only when `created`.

    Write-once: if the entry's folder already has a manifest, nothing is fetched and the old
    manifest is returned as `unchanged`. Stops with an `AcquireError`, uploading nothing,
    when the file is above the cap, a needed column is missing or no row can be written.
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
    tmp_dir.mkdir(parents=True, exist_ok=True)
    body, path = tmp_dir / "source.csv", tmp_dir / FILE
    source: Source = with_retries(
        lambda: download(fetcher, cfg.url, body, cfg.max_bytes),
        "the audits file",
        cfg.tries,
        cfg.tries_429,
        Pacer(sleep, clock),
    )
    try:
        layout = read_layout(body)
        tally = convert(body, layout, path)
    finally:
        body.unlink(missing_ok=True)  # the source holds titles and unit names: never kept
    if not tally.written:
        raise AcquireError(
            f"{ENTRY}: no row could be written ({tally.received} received, {tally.blank} "
            f"blank, {tally.wrong_width} with another number of fields than the header)"
        )
    check_file(path, tally.written)
    notes = build_notes(source, layout, tally)

    prefix = _free_prefix(store, root, today)
    store.create(prefix + FILE, path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return build_manifest(
        dataset=ENTRY,
        stage="acquire",
        status="created",
        gcs_prefix=prefix,
        files=[{"path": prefix + FILE, "sha256": digest, "bytes": path.stat().st_size}],
        sources=[
            {
                "url": cfg.url,
                "last_modified": source.last_modified,
                "etag": source.etag,
                "bytes": source.bytes,
                "sha256": source.sha256,
                "rows": tally.written,
            }
        ],
        notes=notes,
        code_commit=code_commit,
    )


def run() -> None:
    """Entry point for `pipeline/acquire/cgu_audits.py`."""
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
