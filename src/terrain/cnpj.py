"""Acquire the religious organizations of the Receita Federal's CNPJ open data (idea 0022).

Contract: data/contracts/receita_cnpj_religious.md. The share, folder, file counts and floors
come from the catalog entry `receita_cnpj_religious`.

The Receita publishes the whole CNPJ registry once a month on a public WebDAV share, in a
folder per month (`2026-11/`): `Empresas0-9.zip` (one row per company: the 8-digit `CNPJ
básico`, the legal name, the `natureza jurídica`, ...) and `Estabelecimentos0-9.zip` (one row
per establishment, head office or branch: the full CNPJ, status, dates, CNAE, address,
phones, e-mail, ...), about 7 GB in all. Every file is `;`-separated, quoted, Latin-1, with
no header. Only the latest complete month is read.

The files are read on the runner and never stored. A religious establishment is one whose
company has `natureza jurídica` 3220 (Organização Religiosa, created by Lei 10.825/2003) or
whose main or secondary CNAE is 9491-0/00 (Atividades de organizações religiosas ou
filosóficas): before 2003 churches registered as associations, so the CNAE catches them.

1. Pass A, over every Empresas file: the companies of natureza 3220 (kept on disk until 3).
2. Pass B, over every Estabelecimentos file, one at a time (each deleted once read): the
   establishments of those companies, and every establishment with CNAE 9491000.
3. Pass C, over the Empresas files again: the natureza of the companies found only by CNAE.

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

Nothing is uploaded unless every file was found, downloaded at its listed size, read to its
end (the zip CRC is checked) and every check passed.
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
import tempfile
import threading
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
import zlib
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, NamedTuple, Protocol
from urllib.parse import quote, unquote, urlparse

from terrain.catalog import dataset
from terrain.http import USER_AGENT
from terrain.manifest import build_manifest, latest_manifest, sha256_file, write_manifest
from terrain.profile import write_profile
from terrain.storage import GCSStore, Store

ENTRY = "receita_cnpj_religious"
RELIGIOUS_NATUREZA = "3220"
RELIGIOUS_CNAE = "9491000"
MAX_BAD_SHARE = 0.01  # of the candidate lines of one file that do not split into fields
MAX_NO_COMPANY_SHARE = 0.01  # of the CNAE-only CNPJ básicos with no Empresas row
CHUNK = 64 * 1024 * 1024  # bytes per ranged request
WORKERS = 8  # parallel ranged requests per file
MAX_FAILURES = 8  # failed requests tolerated per chunk before the run stops
TIMEOUT = 120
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


def member_lines(path: Path) -> Iterator[bytes]:
    """The lines of the one member of a Receita zip. Reading to the end checks its CRC."""
    try:
        with zipfile.ZipFile(path) as zf:
            names = zf.namelist()
            if len(names) != 1:
                raise CnpjError(f"{path.name}: {len(names)} members, expected 1")
            with zf.open(names[0]) as fh:
                rest = b""
                while block := fh.read(1 << 22):
                    lines = (rest + block).split(b"\n")
                    rest = lines.pop()
                    yield from lines
                if rest:
                    yield rest
    except (zipfile.BadZipFile, zlib.error, EOFError, OSError) as err:
        raise CnpjError(f"{path.name}: cannot read ({type(err).__name__}: {err})") from err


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
                f"{name}: {self.bad} of {self.candidates} candidate lines do not split into "
                f"fields (more than {MAX_BAD_SHARE:.0%})"
            )


# --- The three passes -------------------------------------------------------------

_NATUREZA_FIELD = f'";"{RELIGIOUS_NATUREZA}";"'.encode("ascii")
_CNAE_FIELD = RELIGIOUS_CNAE.encode("ascii")


def pass_a(lines: Iterable[bytes], count: FileCount) -> dict[str, tuple[str, str, str, bool]]:
    """Companies of natureza 3220: básico -> (natureza, porte, scrubbed legal name, scrubbed)."""
    out: dict[str, tuple[str, str, str, bool]] = {}
    for line in lines:
        count.lines += 1
        if _NATUREZA_FIELD not in line:
            continue
        count.candidates += 1
        f = split_line(line)
        if len(f) != EMP_FIELDS:
            count.bad += 1
            continue
        if f[EMP_NATUREZA] != RELIGIOUS_NATUREZA:
            continue
        name, scrubbed = scrub(f[EMP_NAME])
        out[f[EMP_BASICO]] = (f[EMP_NATUREZA], f[EMP_PORTE], name, scrubbed)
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


def pass_b(
    lines: Iterable[bytes], religious: set[bytes], count: FileCount
) -> Iterator[Establishment]:
    """Establishments of a natureza-3220 company, or with CNAE 9491000."""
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
        yield Establishment(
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


def pass_c(lines: Iterable[bytes], wanted: set[bytes], count: FileCount) -> dict[str, str]:
    """The natureza of each wanted básico."""
    out: dict[str, str] = {}
    for line in lines:
        count.lines += 1
        if line[1:9] not in wanted:
            continue
        count.candidates += 1
        f = split_line(line)
        if len(f) != EMP_FIELDS:
            count.bad += 1
            continue
        out[f[EMP_BASICO]] = f[EMP_NATUREZA]
        count.kept += 1
    return out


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

    def fetch(self, path: str, dest: Path, size: int) -> None:
        """Download `path` (relative to the share's root) to `dest`, exactly `size` bytes."""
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

    def __init__(self, base: str, share: str, workers: int = WORKERS) -> None:
        self.base = base.rstrip("/") + "/"
        self.auth = "Basic " + base64.b64encode(f"{share}:".encode("ascii")).decode("ascii")
        self.workers = workers

    def _request(self, path: str, method: str, **headers: str) -> urllib.request.Request:
        url = self.base + quote(path)
        h = {"Authorization": self.auth, "User-Agent": USER_AGENT, **headers}
        return urllib.request.Request(url, method=method, headers=h)

    def list(self, folder: str) -> dict[str, Listed]:
        req = self._request(folder, "PROPFIND", Depth="1")
        for attempt in range(MAX_FAILURES + 1):
            try:
                with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                    text = resp.read().decode("utf-8")
                break
            except (OSError, urllib.error.URLError) as err:
                if attempt == MAX_FAILURES:
                    raise CnpjError(f"listing {folder}: {err}") from err
        path = urlparse(self.base + quote(folder)).path
        return parse_propfind(text, path)

    def _range(self, path: str, start: int, end: int, write: Callable[[int, bytes], None]) -> None:
        """Bytes start..end (inclusive) of `path`, resumed after a dropped link."""
        at = start
        for attempt in range(MAX_FAILURES + 1):
            try:
                req = self._request(path, "GET", Range=f"bytes={at}-{end}")
                with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                    if resp.status != 206:
                        raise CnpjError(f"{path}: the server ignored the byte range")
                    while at <= end:
                        block = resp.read(min(1 << 20, end - at + 1))
                        if not block:
                            break
                        write(at, block)
                        at += len(block)
                if at > end:
                    return
            except (OSError, urllib.error.URLError) as err:
                if attempt == MAX_FAILURES:
                    raise CnpjError(f"{path}: bytes {start}-{end} failed ({err})") from err
        raise CnpjError(f"{path}: bytes {start}-{end} still short after {MAX_FAILURES} tries")

    def fetch(self, path: str, dest: Path, size: int) -> None:
        fetch_in_chunks(lambda s, e, w: self._range(path, s, e, w), dest, size, self.workers)


def fetch_in_chunks(
    get_range: Callable[[int, int, Callable[[int, bytes], None]], None],
    dest: Path,
    size: int,
    workers: int = WORKERS,
    chunk: int = CHUNK,
) -> None:
    """Fill `dest` with `size` bytes, `workers` ranges at a time (the share limits the speed
    of each connection: about 75 KB/s each from a local session, 8 at once 0.6 MB/s)."""
    lock = threading.Lock()
    with open(dest, "wb") as out:
        out.truncate(size)

        def write(at: int, block: bytes) -> None:
            with lock:
                out.seek(at)
                out.write(block)

        spans = [(s, min(s + chunk, size) - 1) for s in range(0, size, chunk)]
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for future in [pool.submit(get_range, s, e, write) for s, e in spans]:
                future.result()
    if dest.stat().st_size != size:
        raise CnpjError(f"{dest.name}: got {dest.stat().st_size} bytes, listed {size}")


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


def read_municipios(path: Path) -> list[tuple[str, str]]:
    rows = []
    for line in member_lines(path):
        f = split_line(line)
        if len(f) != 2 or not f[0].isdigit():
            raise CnpjError(f"{path.name}: a line is not (code, name)")
        rows.append((f[0], f[1]))
    if not rows:
        raise CnpjError(f"{path.name}: no rows")
    return rows


def acquire(
    store: Store,
    source: Source,
    entry: dict[str, Any],
    today: date,
    tmp_dir: Path,
    code_commit: str,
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

    tmp_dir.mkdir(parents=True, exist_ok=True)
    per_file: list[dict[str, Any]] = []

    def download(name: str) -> Path:
        dest = tmp_dir / name
        source.fetch(folder + name, dest, listing[name].size)
        if dest.stat().st_size != listing[name].size:
            raise CnpjError(f"{name}: got {dest.stat().st_size} bytes, listed {listing[name].size}")
        return dest

    def record(name: str, path: Path, count: FileCount) -> None:
        count.check(name)
        if count.lines == 0:
            raise CnpjError(f"{name}: no lines")
        per_file.append(
            {
                "name": name,
                "bytes": path.stat().st_size,
                "sha256": sha256_file(path),
                "modified": listing[name].modified,
                "etag": listing[name].etag,
                "lines": count.lines,
                "kept": count.kept,
                "bad_lines": count.bad,
            }
        )

    # Pass A: natureza-3220 companies. The Empresas files stay on disk for pass C.
    orgs: dict[str, tuple[str, str, str, bool]] = {}
    emp_paths: list[Path] = []
    for name in empresas:
        path = download(name)
        count = FileCount()
        orgs.update(pass_a(member_lines(path), count))
        record(name, path, count)
        emp_paths.append(path)
    religious = {b.encode("ascii", "replace") for b in orgs}

    # Pass B: establishments, one file at a time.
    found: list[Establishment] = []
    for name in estab:
        path = download(name)
        count = FileCount()
        found.extend(pass_b(member_lines(path), religious, count))
        record(name, path, count)
        path.unlink()

    # Pass C: natureza of the companies found by CNAE only.
    extra = {e.basico for e in found} - set(orgs)
    extra_bytes = {b.encode("ascii", "replace") for b in extra}
    naturezas: dict[str, str] = {}
    for path in emp_paths:
        naturezas.update(pass_c(member_lines(path), extra_bytes, FileCount()))
        path.unlink()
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

    mun_path = download(municipios)
    mun_rows = read_municipios(mun_path)
    per_file.append(
        {
            "name": municipios,
            "bytes": mun_path.stat().st_size,
            "sha256": sha256_file(mun_path),
            "modified": listing[municipios].modified,
            "etag": listing[municipios].etag,
            "lines": len(mun_rows),
            "kept": len(mun_rows),
            "bad_lines": 0,
        }
    )
    mun_path.unlink()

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
        f"month={month}; source_bytes={src['bytes']}; "
        f"empresas_lines={sum(p['lines'] for p in per_file if p['name'].startswith('Empresas'))}; "
        f"estabelecimentos_lines="
        f"{sum(p['lines'] for p in per_file if p['name'].startswith('Estabelecimentos'))}; "
        f"bad_lines={sum(p['bad_lines'] for p in per_file)}; "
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
