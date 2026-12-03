"""Acquire the religious organizations of the Receita Federal's CNPJ open data (idea 0022).

Contract: data/contracts/receita_cnpj_religious.md. The share, folder, file counts and floors
come from the catalog entry `receita_cnpj_religious`.

The Receita publishes the whole CNPJ registry once a month on a public WebDAV share, in a
folder per month (`2026-11/`): `Empresas0-9.zip` (one row per company: the 8-digit `CNPJ
básico`, the legal name, the `natureza jurídica`, ...) and `Estabelecimentos0-9.zip` (one row
per establishment, head office or branch: the full CNPJ, status, dates, CNAE, address,
phones, e-mail, ...), about 7 GB in all. Every file is `;`-separated, quoted, Latin-1, with
no header. Only the latest complete month is read.

No file is stored, not even on the runner's disk. Each is downloaded whole over one
connection (the share ignores byte ranges from GitHub's runners: run 47214600128) and
unzipped as it arrives (`stream_lines`): the zip's local header, the deflated member, then its
central directory, against which the member's CRC-32 and sizes are checked. A file whose
stream drops is read again from its start, at most MAX_FILE_TRIES times.

A religious establishment is one whose company has `natureza jurídica` 3220 (Organização
Religiosa, created by Lei 10.825/2003) or whose main or secondary CNAE is 9491-0/00
(Atividades de organizações religiosas ou filosóficas): before 2003 churches registered as
associations, so the CNAE catches them.

1. Pass A, over every Empresas file: the companies of natureza 3220 (with their names), and
   the natureza of every company, kept in memory as two compact arrays.
2. Pass B, over every Estabelecimentos file: the establishments of natureza-3220 companies,
   and every establishment with CNAE 9491000. The natureza of the companies found only by
   CNAE comes from pass A's arrays.

What is written (gzip CSV, UTF-8): per establishment, a SHA-256 of its 14-digit CNPJ and of
its 8-digit CNPJ básico (the raw numbers are never written; no salt exists in the data
workflow, so the hash is a pseudonym, not a secret: an organization's CNPJ is public in the
same open file), head office or branch, status and its date and reason, opening date, main
CNAE, whether 9491000 is a secondary CNAE, state, the Receita's municipality code, natureza,
and the trade name for natureza 3220 only. Per natureza-3220 company, its legal name and size.
Addresses, postcodes, phones, e-mails and the legal names of other companies (an individual
entrepreneur's carries a person's name, sometimes a CPF) are never written. Runs of 11 or
more digits in a kept name are replaced by `#`. The Receita's municipality table
(`Municipios.zip`, code and name) is written as it is.

Nothing is uploaded unless every file was found, read whole at its listed size, its CRC
matched and every check passed.
"""

from __future__ import annotations

import argparse
import base64
import csv
import gzip
import hashlib
import io
import json
import os
import re
import struct
import tempfile
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zlib
from array import array
from collections import Counter
from collections.abc import Callable, Generator, Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, NamedTuple, Protocol
from urllib.parse import quote, unquote, urlparse

import numpy as np

from terrain.catalog import dataset
from terrain.http import USER_AGENT
from terrain.manifest import build_manifest, latest_manifest, sha256_file, write_manifest
from terrain.profile import write_profile
from terrain.storage import GCSStore, Store

ENTRY = "receita_cnpj_religious"
RELIGIOUS_NATUREZA = "3220"
RELIGIOUS_CNAE = "9491000"
MAX_BAD_SHARE = 0.01  # of the lines of one file that do not split into fields
MAX_NO_COMPANY_SHARE = 0.01  # of the CNAE-only CNPJ básicos with no Empresas row
MAX_FILE_TRIES = 3  # reads of one file (a dropped stream starts the file again)
WORKERS = 4  # files read at once, one connection each
READ_BLOCK = 1 << 20
TIMEOUT = 300
_MONTH = re.compile(r"^\d{4}-\d{2}$")
_LONG_DIGITS = re.compile(r"\d[\d.\-/ ]{9,}\d")  # 11+ characters of digits and separators

# Field positions (0-based) in the Receita's layout.
EMP_FIELDS = 7
EMP_BASICO, EMP_NAME, EMP_NATUREZA, EMP_PORTE = 0, 1, 2, 5
EST_FIELDS = 30
EST_BASICO, EST_ORDEM, EST_DV, EST_MATRIZ, EST_FANTASIA = 0, 1, 2, 3, 4
EST_SITUACAO, EST_DATA_SITUACAO, EST_MOTIVO, EST_INICIO = 5, 6, 7, 10
EST_CNAE, EST_CNAE2, EST_UF, EST_MUNICIPIO = 11, 12, 19, 20

ESTABLISHMENT_COLUMNS = (
    "cnpj_sha256",
    "basico_sha256",
    "matriz_filial",
    "situacao",
    "data_situacao",
    "motivo_situacao",
    "data_inicio",
    "cnae_principal",
    "cnae_9491_secundaria",
    "uf",
    "municipio_rf",
    "natureza",
    "nome_fantasia",
)
ORGANIZATION_COLUMNS = ("basico_sha256", "natureza", "porte", "razao_social")
MUNICIPIO_COLUMNS = ("municipio_rf", "nome")

ESTABLISHMENTS_FILE = "religious_establishments.csv.gz"
ORGANIZATIONS_FILE = "religious_organizations.csv.gz"
MUNICIPIOS_FILE = "municipios.csv"
SOURCE_FILES = "source_files.json"


class CnpjError(RuntimeError):
    """A file is missing, cut or unreadable, or a check failed; nothing was uploaded."""


# --- Small rules ----------------------------------------------------------------


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def scrub(name: str) -> tuple[str, bool]:
    """`name` with every run of 11 or more digits (with dots, dashes, slashes or spaces
    between them, as a CPF or CNPJ is written) replaced by `#`, and whether one was."""
    out, n = _LONG_DIGITS.subn("#", name)
    return " ".join(out.split()), n > 0


def split_line(line: bytes) -> list[str]:
    """One line of a Receita file as its fields (Latin-1, `;`, double quotes)."""
    text = line.decode("latin-1").rstrip("\r\n")
    return next(csv.reader([text], delimiter=";", quotechar='"'), [])


# --- Reading a zip as it streams ------------------------------------------------------

_LOCAL = b"PK\x03\x04"
_CENTRAL = b"PK\x01\x02"
_EOCD = b"PK\x05\x06"
_EOCD64 = b"PK\x06\x06"
_EOCD64_LOCATOR = b"PK\x06\x07"
_FULL32 = 0xFFFFFFFF


@dataclass
class StreamStats:
    """What one streamed file turned out to be."""

    bytes: int = 0
    sha256: str = ""
    member: str = ""
    member_bytes: int = 0


def _zip64_extra(extra: bytes, wanted: list[str]) -> dict[str, int]:
    """The zip64 extended-information fields (id 1) named in `wanted`, in order."""
    at = 0
    while at + 4 <= len(extra):
        kind, size = struct.unpack("<HH", extra[at : at + 4])
        body = extra[at + 4 : at + 4 + size]
        if kind == 1:
            values = struct.unpack(f"<{len(body) // 8}Q", body[: len(body) // 8 * 8])
            return dict(zip(wanted, values, strict=False))
        at += 4 + size
    return {}


def _central_entry(tail: bytes, tail_start: int, name: str) -> tuple[int, int, int, int]:
    """(CRC-32, compressed size, uncompressed size, entries) of the first central-directory
    entry, from the bytes after the member (`tail`, which starts at offset `tail_start`)."""
    end = tail.rfind(_EOCD)
    if end < 0 or len(tail) < end + 22:
        raise CnpjError(f"{name}: no end of central directory")
    entries, cd_size, cd_offset = struct.unpack("<HII", tail[end + 10 : end + 20])
    if cd_offset == _FULL32 or entries == 0xFFFF:
        loc = tail.rfind(_EOCD64_LOCATOR, 0, end)
        if loc < 0:
            raise CnpjError(f"{name}: zip64 end record missing")
        (eocd64_at,) = struct.unpack("<Q", tail[loc + 8 : loc + 16])
        rec = eocd64_at - tail_start
        if rec < 0 or tail[rec : rec + 4] != _EOCD64:
            raise CnpjError(f"{name}: zip64 end record not where its locator says")
        entries, cd_size, cd_offset = struct.unpack("<QQQ", tail[rec + 32 : rec + 56])
    at = cd_offset - tail_start
    if at < 0 or tail[at : at + 4] != _CENTRAL:
        raise CnpjError(f"{name}: central directory not where the end record says")
    crc, csize, usize = struct.unpack("<III", tail[at + 16 : at + 28])
    name_len, extra_len = struct.unpack("<HH", tail[at + 28 : at + 32])
    extra = tail[at + 46 + name_len : at + 46 + name_len + extra_len]
    wanted = [k for k, v in (("usize", usize), ("csize", csize)) if v == _FULL32]
    big = _zip64_extra(extra, wanted)
    return crc, big.get("csize", csize), big.get("usize", usize), entries


def stream_lines(chunks: Iterable[bytes], name: str, stats: StreamStats) -> Iterator[bytes]:
    """The lines of the one member of a zip that arrives as `chunks`, without a seek.

    Reads the local header, inflates the member (deflate or stored) as it comes, then reads
    the rest of the stream and checks the member's CRC-32 and sizes against the central
    directory, which must list exactly one entry. Fills `stats` once the stream ends.
    """
    it = iter(chunks)
    digest = hashlib.sha256()
    total = 0
    buf = b""

    def more() -> bool:
        nonlocal buf, total
        block = next(it, b"")
        if block:
            digest.update(block)
            total += len(block)
            buf += block
        return bool(block)

    while len(buf) < 30:
        if not more():
            raise CnpjError(f"{name}: shorter than a zip header")
    if buf[:4] != _LOCAL:
        raise CnpjError(f"{name}: not a zip file")
    method = struct.unpack("<H", buf[8:10])[0]
    name_len, extra_len = struct.unpack("<HH", buf[26:30])
    while len(buf) < 30 + name_len + extra_len:
        if not more():
            raise CnpjError(f"{name}: zip header is cut")
    stats.member = buf[30 : 30 + name_len].decode("latin-1")
    if method not in (0, 8):
        raise CnpjError(f"{name}: compression method {method} is not deflate")
    data_start = 30 + name_len + extra_len
    buf = buf[data_start:]
    inflate = zlib.decompressobj(-15) if method == 8 else None
    crc, usize, rest = 0, 0, b""
    if inflate is None:
        raise CnpjError(f"{name}: stored members are not read (the Receita deflates)")
    try:
        while True:
            out = inflate.decompress(buf)
            buf = b""
            if out:
                crc = zlib.crc32(out, crc)
                usize += len(out)
                lines = (rest + out).split(b"\n")
                rest = lines.pop()
                yield from lines
            if inflate.eof:
                break
            if not more():
                raise CnpjError(f"{name}: the stream ended inside the member")
    except zlib.error as err:
        raise CnpjError(f"{name}: cannot inflate ({err})") from err
    if rest:
        yield rest
    tail = inflate.unused_data
    tail_start = total - len(tail)
    while more():
        pass
    tail = tail + buf
    csize = tail_start - data_start
    want_crc, want_csize, want_usize, entries = _central_entry(tail, tail_start, name)
    if entries != 1:
        raise CnpjError(f"{name}: {entries} members, expected 1")
    if (crc, csize, usize) != (want_crc, want_csize, want_usize):
        raise CnpjError(f"{name}: CRC or sizes differ from the central directory")
    stats.bytes, stats.sha256, stats.member_bytes = total, digest.hexdigest(), usize


# --- The two passes -------------------------------------------------------------------

_NATUREZA_FIELD = f'";"{RELIGIOUS_NATUREZA}";"'.encode("ascii")
_CNAE_FIELD = RELIGIOUS_CNAE.encode("ascii")
_SEP = b'";"'


@dataclass
class FileCount:
    """Lines read, lines that passed the cheap test, kept rows and bad lines of one file."""

    lines: int = 0
    candidates: int = 0
    kept: int = 0
    bad: int = 0

    def check(self, name: str) -> None:
        if self.candidates and self.bad / self.candidates > MAX_BAD_SHARE:
            write_profile(
                "cnpj_line_shape",
                [("all", "ok", self.candidates - self.bad), ("all", "unparseable", self.bad)],
            )
            raise CnpjError(
                f"{name}: {self.bad} of {self.candidates} lines read do not split into "
                f"fields (more than {MAX_BAD_SHARE:.0%})"
            )


@dataclass
class Companies:
    """Pass A's result for one Empresas file."""

    religious: dict[str, tuple[str, str, str, bool]] = field(default_factory=dict)
    basicos: array = field(default_factory=lambda: array("i"))
    naturezas: array = field(default_factory=lambda: array("h"))


def pass_a(lines: Iterable[bytes], count: FileCount) -> Companies:
    """Every company's (básico, natureza), and the natureza-3220 companies' natureza, porte,
    scrubbed legal name and whether it was scrubbed."""
    out = Companies()
    for line in lines:
        count.lines += 1
        count.candidates += 1  # every company line is read
        parts = line.rstrip(b"\r").split(_SEP)
        if len(parts) == EMP_FIELDS:
            basico, natureza = parts[0][1:], parts[EMP_NATUREZA]
        else:  # a quote or separator inside a field: the full parser decides
            f = split_line(line)
            if len(f) != EMP_FIELDS:
                count.bad += 1
                continue
            basico, natureza = f[EMP_BASICO].encode("latin-1"), f[EMP_NATUREZA].encode("latin-1")
        if not (basico.isdigit() and len(basico) == 8 and natureza.isdigit()):
            count.bad += 1
            continue
        out.basicos.append(int(basico))
        out.naturezas.append(int(natureza))
        if _NATUREZA_FIELD in line:
            f = split_line(line)
            if len(f) == EMP_FIELDS and f[EMP_NATUREZA] == RELIGIOUS_NATUREZA:
                name, scrubbed = scrub(f[EMP_NAME])
                out.religious[f[EMP_BASICO]] = (f[EMP_NATUREZA], f[EMP_PORTE], name, scrubbed)
                count.kept += 1
    return out


class Establishment(NamedTuple):
    """The fields of one establishment that are kept, before hashing."""

    basico: str
    cnpj: str
    matriz_filial: str
    situacao: str
    data_situacao: str
    motivo: str
    data_inicio: str
    cnae: str
    cnae_9491_secundaria: str
    uf: str
    municipio: str
    nome_fantasia: str  # empty unless the company is of natureza 3220
    fantasia_scrubbed: bool


def pass_b(lines: Iterable[bytes], religious: set[bytes], count: FileCount) -> list[Establishment]:
    """Establishments of a natureza-3220 company, or with CNAE 9491000."""
    out: list[Establishment] = []
    for line in lines:
        count.lines += 1
        if line[1:9] not in religious and _CNAE_FIELD not in line:
            continue
        count.candidates += 1
        f = split_line(line)
        if len(f) != EST_FIELDS:
            count.bad += 1
            continue
        in_3220 = f[EST_BASICO].encode("ascii", "replace") in religious
        secondary = RELIGIOUS_CNAE in f[EST_CNAE2].split(",")
        if not (in_3220 or f[EST_CNAE] == RELIGIOUS_CNAE or secondary):
            continue
        fantasia, scrubbed = scrub(f[EST_FANTASIA]) if in_3220 else ("", False)
        count.kept += 1
        out.append(
            Establishment(
                basico=f[EST_BASICO],
                cnpj=f[EST_BASICO] + f[EST_ORDEM] + f[EST_DV],
                matriz_filial=f[EST_MATRIZ],
                situacao=f[EST_SITUACAO],
                data_situacao=f[EST_DATA_SITUACAO],
                motivo=f[EST_MOTIVO],
                data_inicio=f[EST_INICIO],
                cnae=f[EST_CNAE],
                cnae_9491_secundaria="1" if secondary else "0",
                uf=f[EST_UF],
                municipio=f[EST_MUNICIPIO],
                nome_fantasia=fantasia,
                fantasia_scrubbed=scrubbed,
            )
        )
    return out


def natureza_lookup(parts: list[Companies]) -> Callable[[Iterable[str]], dict[str, str]]:
    """A function: CNPJ básicos -> their natureza (4 digits), for those with an Empresas row."""
    keys = np.concatenate([np.frombuffer(p.basicos, dtype=np.int32) for p in parts])
    vals = np.concatenate([np.frombuffer(p.naturezas, dtype=np.int16) for p in parts])
    order = np.argsort(keys, kind="stable")
    keys, vals = keys[order], vals[order]

    def find(basicos: Iterable[str]) -> dict[str, str]:
        wanted = sorted(b for b in set(basicos) if b.isdigit())
        if not wanted:
            return {}
        q = np.array([int(b) for b in wanted], dtype=np.int32)
        at = np.searchsorted(keys, q)
        out = {}
        for b, i, v in zip(wanted, at.tolist(), q.tolist(), strict=True):
            if i < len(keys) and int(keys[i]) == v:
                out[b] = f"{int(vals[i]):04d}"
        return out

    return find


def establishment_row(e: Establishment, natureza: str) -> tuple[str, ...]:
    """The written columns of one establishment (ESTABLISHMENT_COLUMNS)."""
    return (
        sha(e.cnpj),
        sha(e.basico),
        e.matriz_filial,
        e.situacao,
        e.data_situacao,
        e.motivo,
        e.data_inicio,
        e.cnae,
        e.cnae_9491_secundaria,
        e.uf,
        e.municipio,
        natureza,
        e.nome_fantasia,
    )


# --- The share ----------------------------------------------------------------------


@dataclass(frozen=True)
class Listed:
    size: int
    modified: str
    etag: str


class Source(Protocol):
    """What the acquire needs from the share; tests pass a fake."""

    def list(self, folder: str) -> dict[str, Listed]:
        """Name -> Listed for every entry of `folder` (sub-folders end with `/`)."""
        ...

    def stream(self, path: str) -> AbstractContextManager[Iterator[bytes]]:
        """The bytes of `path` (relative to the share's root), as they arrive."""
        ...


_DAV = "{DAV:}"


def parse_propfind(xml_text: str, folder_href: str) -> dict[str, Listed]:
    """Entries of a WebDAV PROPFIND (Depth 1) answer, without the folder itself."""
    out: dict[str, Listed] = {}
    root = ET.fromstring(xml_text)
    for resp in root.iter(f"{_DAV}response"):
        href = unquote(resp.findtext(f"{_DAV}href") or "")
        if href.rstrip("/") == folder_href.rstrip("/"):
            continue
        name = href.rstrip("/").rsplit("/", 1)[-1] + ("/" if href.endswith("/") else "")
        size = resp.findtext(f".//{_DAV}getcontentlength")
        out[name] = Listed(
            size=int(size) if size else -1,
            modified=(resp.findtext(f".//{_DAV}getlastmodified") or "").strip(),
            etag=(resp.findtext(f".//{_DAV}getetag") or "").strip().strip('"'),
        )
    return out


class WebdavSource:
    """A public Nextcloud share over WebDAV: the share token is the user, with no password."""

    def __init__(self, base: str, share: str) -> None:
        self.base = base.rstrip("/") + "/"
        self.auth = "Basic " + base64.b64encode(f"{share}:".encode("ascii")).decode("ascii")

    def _request(self, path: str, method: str, **headers: str) -> urllib.request.Request:
        url = self.base + quote(path)
        h = {"Authorization": self.auth, "User-Agent": USER_AGENT, **headers}
        return urllib.request.Request(url, method=method, headers=h)

    def list(self, folder: str) -> dict[str, Listed]:
        req = self._request(folder, "PROPFIND", Depth="1")
        for attempt in range(MAX_FILE_TRIES + 1):
            try:
                with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                    text = resp.read().decode("utf-8")
                path = urlparse(self.base + quote(folder)).path
                return parse_propfind(text, path)
            except (OSError, urllib.error.URLError) as err:
                if attempt == MAX_FILE_TRIES:
                    raise CnpjError(f"listing {folder}: {err}") from err
        raise AssertionError("unreachable")

    @contextmanager
    def stream(self, path: str) -> Generator[Iterator[bytes]]:
        req = self._request(path, "GET", **{"Accept-Encoding": "identity"})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            if resp.status != 200:
                raise CnpjError(f"{path}: HTTP {resp.status}")
            length = resp.headers.get("Content-Length")

            def blocks() -> Iterator[bytes]:
                got = 0
                while block := resp.read(READ_BLOCK):
                    got += len(block)
                    yield block
                if length is not None and got != int(length):
                    raise OSError(f"{path}: got {got} bytes, Content-Length {length}")

            yield blocks()


# --- The acquire --------------------------------------------------------------------


def code_sha256() -> str:
    """SHA-256 of this module: a code change gives a new acquire."""
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def wanted_files(spec: dict[str, Any]) -> tuple[list[str], list[str], str]:
    """(Empresas files, Estabelecimentos files, municipality table) the catalog names."""
    empresas = [f"Empresas{i}.zip" for i in range(int(spec["empresas"]))]
    estab = [f"Estabelecimentos{i}.zip" for i in range(int(spec["estabelecimentos"]))]
    return empresas, estab, str(spec["municipios"])


def latest_month(source: Source, spec: dict[str, Any]) -> tuple[str, dict[str, Listed]]:
    """The newest month folder holding every wanted file, and its listing."""
    folder = spec["folder"]
    empresas, estab, municipios = wanted_files(spec)
    months = sorted((n.rstrip("/") for n in source.list(folder) if n.endswith("/")), reverse=True)
    for month in (m for m in months if _MONTH.match(m)):
        listing = source.list(f"{folder}{month}/")
        if all(n in listing and listing[n].size > 0 for n in [*empresas, *estab, municipios]):
            return month, listing
    raise CnpjError(f"no month folder under {folder} holds every wanted file")


def write_csv_gz(header: tuple[str, ...], rows: Iterable[tuple[str, ...]], dest: Path) -> None:
    """A deterministic gzip CSV (mtime 0), UTF-8, with `header`."""
    with open(dest, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as gz:
        text = io.TextIOWrapper(gz, encoding="utf-8", newline="")
        writer = csv.writer(text, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)
        text.flush()
        text.detach()


def read_municipios(lines: Iterable[bytes], name: str, count: FileCount) -> list[tuple[str, str]]:
    rows = []
    for line in lines:
        count.lines += 1
        count.candidates += 1
        count.kept += 1
        f = split_line(line)
        if len(f) != 2 or not f[0].isdigit():
            raise CnpjError(f"{name}: a line is not (code, name)")
        rows.append((f[0], f[1]))
    if not rows:
        raise CnpjError(f"{name}: no rows")
    return rows


def read_file[T](
    source: Source,
    folder: str,
    name: str,
    listed: Listed,
    read: Callable[[Iterator[bytes], FileCount], T],
) -> tuple[T, dict[str, Any]]:
    """`read` applied to the lines of one zip on the share, and the file's record.

    A dropped or cut stream reads the file again from its start (MAX_FILE_TRIES in all);
    `read` starts afresh each time. The file must have its listed size.
    """
    for attempt in range(1, MAX_FILE_TRIES + 1):
        stats, count = StreamStats(), FileCount()
        try:
            with source.stream(folder + name) as chunks:
                result = read(stream_lines(chunks, name, stats), count)
        except (OSError, urllib.error.URLError, CnpjError) as err:
            if attempt == MAX_FILE_TRIES:
                raise CnpjError(f"{name}: failed {attempt} times, last: {err}") from err
            continue
        if stats.bytes != listed.size:
            raise CnpjError(f"{name}: got {stats.bytes} bytes, the share lists {listed.size}")
        count.check(name)
        if stats.member_bytes == 0 or count.lines == 0:
            raise CnpjError(f"{name}: no lines")
        return result, {
            "name": name,
            "bytes": stats.bytes,
            "sha256": stats.sha256,
            "modified": listed.modified,
            "etag": listed.etag,
            "member_bytes": stats.member_bytes,
            "lines": count.lines,
            "kept": count.kept,
            "bad_lines": count.bad,
            "tries": attempt,
        }
    raise AssertionError("unreachable")


def read_all[T](
    source: Source,
    folder: str,
    names: list[str],
    listing: dict[str, Listed],
    read: Callable[[Iterator[bytes], FileCount], T],
    workers: int,
) -> list[tuple[T, dict[str, Any]]]:
    """`read_file` over `names`, `workers` files at once; results in the order of `names`."""
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(read_file, source, folder, n, listing[n], read) for n in names]
        return [f.result() for f in futures]


def acquire(
    store: Store,
    source: Source,
    entry: dict[str, Any],
    today: date,
    tmp_dir: Path,
    code_commit: str,
    workers: int = WORKERS,
) -> dict[str, Any]:
    """Run the acquire. Returns the manifest; uploads only when `created`."""
    spec = entry["cnpj"]
    empresas, estab, municipios = wanted_files(spec)
    month, listing = latest_month(source, spec)
    folder = f"{spec['folder']}{month}/"
    names = [*empresas, *estab, municipios]
    listing_text = "".join(
        f"{n} {listing[n].size} {listing[n].modified} {listing[n].etag}\n" for n in sorted(names)
    )
    src = {
        "url": f"{spec['webdav']}{folder}",
        "month": month,
        "last_modified": max(listing[n].modified for n in names),
        "etag": hashlib.sha256(listing_text.encode("utf-8")).hexdigest(),
        "bytes": sum(listing[n].size for n in names),
        "files": len(names),
        "code_sha256": code_sha256(),
    }
    root = f"{entry['gcs']}{month}/"
    old = latest_manifest(store, root)
    if old is not None and old.get("sources") == [src]:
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

    # Pass A: every company's natureza, and the natureza-3220 companies.
    companies = read_all(source, folder, empresas, listing, pass_a, workers)
    orgs: dict[str, tuple[str, str, str, bool]] = {}
    for part, _ in companies:
        orgs.update(part.religious)
    natureza_of = natureza_lookup([part for part, _ in companies])
    n_companies = sum(len(part.basicos) for part, _ in companies)
    per_file = [record for _, record in companies]
    del companies
    religious = {b.encode("ascii", "replace") for b in orgs}

    # Pass B: the establishments.
    found: list[Establishment] = []
    for part, record in read_all(
        source, folder, estab, listing, lambda ls, c: pass_b(ls, religious, c), workers
    ):
        found.extend(part)
        per_file.append(record)

    extra = {e.basico for e in found} - set(orgs)
    naturezas = natureza_of(extra)
    no_company = len(extra - set(naturezas))
    if extra and no_company / len(extra) > MAX_NO_COMPANY_SHARE:
        write_profile(
            "cnpj_company_link",
            [("all", "ok", len(extra) - no_company), ("all", "not_in_reference", no_company)],
        )
        raise CnpjError(
            f"{no_company} of {len(extra)} CNAE-only CNPJ básicos have no Empresas row "
            f"(more than {MAX_NO_COMPANY_SHARE:.0%})"
        )
    if len(orgs) < int(spec["min_organizations"]):
        raise CnpjError(
            f"{len(orgs)} natureza-3220 companies, fewer than {spec['min_organizations']}"
        )
    if len(found) < int(spec["min_establishments"]):
        raise CnpjError(
            f"{len(found)} religious establishments, fewer than {spec['min_establishments']}"
        )

    rows = sorted(
        establishment_row(e, orgs[e.basico][0] if e.basico in orgs else naturezas.get(e.basico, ""))
        for e in found
    )
    scrubbed = {
        "legal_names": sum(1 for v in orgs.values() if v[3]),
        "trade_names": sum(1 for e in found if e.fantasia_scrubbed),
    }
    org_rows = sorted((sha(b), v[0], v[1], v[2]) for b, v in orgs.items())

    mun_rows, mun_record = read_file(
        source,
        folder,
        municipios,
        listing[municipios],
        lambda ls, c: read_municipios(ls, municipios, c),
    )
    per_file.append(mun_record)

    tmp_dir.mkdir(parents=True, exist_ok=True)
    out_est, out_org = tmp_dir / ESTABLISHMENTS_FILE, tmp_dir / ORGANIZATIONS_FILE
    out_mun, out_src = tmp_dir / MUNICIPIOS_FILE, tmp_dir / SOURCE_FILES
    write_csv_gz(ESTABLISHMENT_COLUMNS, rows, out_est)
    write_csv_gz(ORGANIZATION_COLUMNS, org_rows, out_org)
    with open(out_mun, "w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(MUNICIPIO_COLUMNS)
        writer.writerows(mun_rows)
    out_src.write_text(json.dumps(per_file, indent=2) + "\n", encoding="utf-8")

    by_rule = Counter(
        "both"
        if (r[11] == RELIGIOUS_NATUREZA and (r[7] == RELIGIOUS_CNAE or r[8] == "1"))
        else "natureza_only"
        if r[11] == RELIGIOUS_NATUREZA
        else "cnae_only"
        for r in rows
    )
    notes = (
        f"month={month}; source_bytes={src['bytes']}; companies={n_companies}; "
        f"empresas_lines="
        f"{sum(p['lines'] for p in per_file if p['name'].startswith('Empresas'))}; "
        f"estabelecimentos_lines="
        f"{sum(p['lines'] for p in per_file if p['name'].startswith('Estabelecimentos'))}; "
        f"bad_lines={sum(p['bad_lines'] for p in per_file)}; "
        f"rereads={sum(p['tries'] - 1 for p in per_file)}; "
        f"organizations_3220={len(orgs)}; establishments={len(rows)}; "
        f"by_rule=both:{by_rule['both']},natureza_only:{by_rule['natureza_only']},"
        f"cnae_only:{by_rule['cnae_only']}; cnae_only_companies={len(extra)}; "
        f"cnae_only_without_company={no_company}; "
        f"names_scrubbed=legal:{scrubbed['legal_names']},trade:{scrubbed['trade_names']}; "
        f"municipios={len(mun_rows)}"
    )

    prefix = f"{root}{today.isoformat()}/"
    n = 2
    while store.list(prefix):
        prefix = f"{root}{today.isoformat()}-{n}/"
        n += 1
    stored = []
    for path in (out_est, out_org, out_mun, out_src):
        store.create(prefix + path.name, path)
        stored.append(
            {"path": prefix + path.name, "sha256": sha256_file(path), "bytes": path.stat().st_size}
        )
    return build_manifest(
        dataset=ENTRY,
        stage="acquire",
        status="created",
        gcs_prefix=prefix,
        files=stored,
        sources=[src],
        notes=notes,
        code_commit=code_commit,
    )


def run() -> None:
    """Entry point for `pipeline/acquire/receita_cnpj_religious.py` (pipeline/README.md)."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest-out", required=True, type=Path)
    args = parser.parse_args()
    entry = dataset(ENTRY)
    source = WebdavSource(entry["cnpj"]["webdav"], entry["cnpj"]["share"])
    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    try:
        with tempfile.TemporaryDirectory() as tmp:
            manifest = acquire(
                store,
                source,
                entry,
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
    except CnpjError as err:
        raise SystemExit(f"acquire failed: {err}") from err
    print(json.dumps({"status": manifest["status"], "gcs_prefix": manifest["gcs_prefix"]}))
