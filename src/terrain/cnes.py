"""Acquire DATASUS CNES establishment files (ST), December of each year (idea 0021).

Contract: data/contracts/datasus_cnes_st.md. The FTP host, folder, states,
year blocks and month come from the catalog entry `datasus_cnes_st`; each
block of years is its own target, `datasus_cnes_st_<first>_<last>`, so one
slow block does not hold up the others.

DATASUS publishes one compressed DBF file (`.dbc`) per state and month:
`ST<UF><YY><MM>.dbc`. Each is downloaded, decompressed with `datasus_dbc`
and read in memory; only the columns in KEEP are written, one gzip CSV per
year. The ST files also carry the CPF or CNPJ of the establishment's owner
(CPF_CNPJ and others), so the files themselves are never stored and no other
column is read.

Nothing is uploaded unless every file was found, downloaded at its listed
size, decompressed, read and checked.
"""

from __future__ import annotations

import argparse
import csv
import ftplib
import gzip
import hashlib
import io
import json
import os
import struct
import tempfile
import threading
from collections import Counter
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Protocol

import datasus_dbc

from terrain.catalog import dataset
from terrain.manifest import build_manifest, latest_manifest, write_manifest
from terrain.profile import write_profile
from terrain.storage import GCSStore, Store

ENTRY = "datasus_cnes_st"
# Columns kept, in the order written. All are establishment fields, none personal.
KEEP = ("CNES", "CODUFMUN", "TP_UNID", "COMPETEN", "VINC_SUS", "TPGESTAO")
COLUMNS = ("uf", "cnes", "codufmun", "tp_unid", "competen", "vinc_sus", "tpgestao")
# IBGE state code (first two digits of a municipality code) of each state.
STATE_CODE = {
    "RO": "11", "AC": "12", "AM": "13", "RR": "14", "PA": "15", "AP": "16", "TO": "17",
    "MA": "21", "PI": "22", "CE": "23", "RN": "24", "PB": "25", "PE": "26", "AL": "27",
    "SE": "28", "BA": "29", "MG": "31", "ES": "32", "RJ": "33", "SP": "35", "PR": "41",
    "SC": "42", "RS": "43", "MS": "50", "MT": "51", "GO": "52", "DF": "53",
}  # fmt: skip
MOBILE_URGENCY = "42"  # CNES type of SAMU 192 mobile units (Portaria SAS 288/2018)
MAX_BAD_SHARE = 0.01  # of a year's rows: wrong state, wrong month or bad codes
MAX_FAILURES = 8  # failed downloads tolerated per file before the run stops
WORKERS = 6  # parallel FTP connections


class CnesError(RuntimeError):
    """A file is missing, cut or unreadable, or a check failed; nothing was uploaded."""


# --- DBC and DBF --------------------------------------------------------------


def decode_dbc(raw: bytes, name: str) -> bytes:
    """The DBF bytes inside a DATASUS `.dbc` file."""
    try:
        return bytes(datasus_dbc.decompress_bytes(raw))
    except Exception as err:  # the library raises its own error types
        raise CnesError(f"{name}: cannot decompress ({type(err).__name__})") from err


def read_dbf(data: bytes, name: str, keep: tuple[str, ...] = KEEP) -> Iterator[tuple[str, ...]]:
    """The `keep` columns of every record not marked deleted, as stripped text.

    The field list ends at a 0x0D byte (the dBASE rule) or at a 0x00 byte, as
    in DATASUS files from 2024. The widths must add up to the record length.
    Text is Latin-1, as DATASUS writes it.
    """
    if len(data) < 33:
        raise CnesError(f"{name}: DBF header is cut")
    n_records, header_len, record_len = struct.unpack("<IHH", data[4:12])
    fields: dict[str, tuple[int, int]] = {}
    offset, start = 32, 1  # byte 0 of a record is the deletion flag
    while offset < header_len - 1 and data[offset] not in (0x0D, 0x00):
        field = data[offset : offset + 32]
        if len(field) < 32:
            raise CnesError(f"{name}: DBF field list is cut")
        fname = field[:11].split(b"\0")[0].decode("latin-1").strip()
        width = field[16]
        fields[fname] = (start, width)
        start += width
        offset += 32
    if start != record_len:
        raise CnesError(f"{name}: field widths add to {start}, record length is {record_len}")
    missing = [k for k in keep if k not in fields]
    if missing:
        raise CnesError(f"{name}: no column {', '.join(missing)}")
    if len(data) < header_len + n_records * record_len:
        raise CnesError(f"{name}: {n_records} records announced, the file is shorter")
    spans = [fields[k] for k in keep]
    for i in range(n_records):
        at = header_len + i * record_len
        record = data[at : at + record_len]
        if record[:1] == b"*":
            continue
        yield tuple(record[s : s + w].decode("latin-1").strip() for s, w in spans)


# --- FTP ----------------------------------------------------------------------


class Source(Protocol):
    """What the acquire needs from the server; tests pass a fake."""

    def names(self) -> list[str]: ...

    def size(self, name: str) -> int: ...

    def modified(self, name: str) -> str: ...

    def fetch(self, name: str, dest: Path) -> None: ...


class FtpSource:
    """Anonymous, passive FTP to one folder. Reconnects after a dropped link."""

    def __init__(self, host: str, directory: str, timeout: float = 120.0) -> None:
        self.host, self.directory, self.timeout = host, directory, timeout
        self._ftp: ftplib.FTP | None = None

    def _conn(self) -> ftplib.FTP:
        if self._ftp is None:
            ftp = ftplib.FTP(self.host, timeout=self.timeout, encoding="latin-1")
            ftp.login()
            ftp.set_pasv(True)
            ftp.cwd(self.directory)
            ftp.voidcmd("TYPE I")
            self._ftp = ftp
        return self._ftp

    def _retry[T](self, what: str, call: Callable[[ftplib.FTP], T]) -> T:
        for attempt in range(MAX_FAILURES + 1):
            try:
                return call(self._conn())
            except (OSError, EOFError, ftplib.Error) as err:
                if self._ftp is not None:
                    self._ftp.close()
                self._ftp = None
                if attempt == MAX_FAILURES:
                    raise CnesError(f"{what}: failed {attempt + 1} times ({err})") from err
        raise AssertionError("unreachable")

    def names(self) -> list[str]:
        return self._retry("listing", lambda f: f.nlst())

    def size(self, name: str) -> int:
        def call(f: ftplib.FTP) -> int:
            got = f.size(name)
            if got is None:
                raise CnesError(f"{name}: the server gave no size")
            return got

        return self._retry(f"size of {name}", call)

    def modified(self, name: str) -> str:
        return self._retry(f"date of {name}", lambda f: f.voidcmd(f"MDTM {name}")[4:].strip())

    def fetch(self, name: str, dest: Path) -> None:
        """Download `name` to `dest`; after a dropped link, resume from the bytes written."""
        dest.unlink(missing_ok=True)

        def call(f: ftplib.FTP) -> None:
            offset = dest.stat().st_size if dest.exists() else 0
            with open(dest, "ab") as out:
                f.retrbinary(f"RETR {name}", out.write, rest=offset or None)

        self._retry(f"download of {name}", call)


# --- The acquire --------------------------------------------------------------


def file_name(prefix: str, uf: str, year: int, month: int) -> str:
    return f"{prefix}{uf}{year % 100:02d}{month:02d}.dbc"


def block_of(entry: dict[str, Any], first_year: int) -> tuple[int, int]:
    """The catalog block (first year, last year) that starts at `first_year`."""
    for first, last in entry["cnes"]["blocks"]:
        if int(first) == first_year:
            return int(first), int(last)
    raise CnesError(f"no block starts in {first_year}")


def target(first: int, last: int) -> str:
    """The pipeline target and manifest dataset of one block."""
    return f"{ENTRY}_{first}_{last}"


def wanted(entry: dict[str, Any], first: int, last: int) -> list[tuple[int, str, str]]:
    """(year, state, file name) of every file of the block, by year then state."""
    spec = entry["cnes"]
    unknown = sorted(set(spec["states"]) - set(STATE_CODE))
    if unknown:
        raise CnesError(f"unknown states in the catalog: {unknown}")
    return [
        (y, uf, file_name(spec["prefix"], uf, y, int(spec["month"])))
        for y in range(first, last + 1)
        for uf in spec["states"]
    ]


def code_sha256() -> str:
    """SHA-256 of this module: a code change gives a new acquire."""
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def _year_check(year: int, counts: Counter[str], what: str, n_rows: int) -> None:
    bad = sum(n for k, n in counts.items() if k != "ok")
    if n_rows and bad / n_rows > MAX_BAD_SHARE:
        write_profile(f"cnes_{what}", [(str(year), k, n) for k, n in sorted(counts.items())])
        raise CnesError(
            f"{year}: {bad} of {n_rows} rows fail the {what} check (more than {MAX_BAD_SHARE:.0%})"
        )


def read_file(
    raw: bytes, name: str, uf: str, year: int, month: int
) -> tuple[list[tuple[str, ...]], dict[str, Counter[str]]]:
    """The kept rows of one file, each led by its state, and the check counts."""
    rows: list[tuple[str, ...]] = []
    checks: dict[str, Counter[str]] = {"state": Counter(), "month": Counter(), "codes": Counter()}
    expected_month = f"{year}{month:02d}"
    for cnes, mun, tp_unid, competen, vinc_sus, tpgestao in read_dbf(decode_dbc(raw, name), name):
        checks["state"]["ok" if mun[:2] == STATE_CODE[uf] else "inconsistent"] += 1
        checks["month"]["ok" if competen == expected_month else "outside_window"] += 1
        if not (len(mun) == 6 and mun.isdigit() and len(tp_unid) == 2 and tp_unid.isdigit()):
            checks["codes"]["unparseable"] += 1
        else:
            checks["codes"]["ok"] += 1
        rows.append((uf, cnes, mun, tp_unid, competen, vinc_sus, tpgestao))
    if not rows:
        raise CnesError(f"{name}: no records")
    return rows, checks


def write_csv_gz(rows: list[tuple[str, ...]], dest: Path) -> None:
    """A deterministic gzip CSV (mtime 0), UTF-8, with COLUMNS as header."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(COLUMNS)
    writer.writerows(rows)
    with open(dest, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as gz:
        gz.write(buf.getvalue().encode("utf-8"))


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def download_all(
    make_source: Callable[[], Source],
    names: list[str],
    sizes: dict[str, int],
    tmp_dir: Path,
    workers: int = WORKERS,
) -> None:
    """Download every file into `tmp_dir`, `workers` at a time, one connection each.

    DATASUS limits the speed of each connection (about 10-17 KB/s measured from
    a local session on 2026-12-03), so files come over several at once. Each
    must have the size the server lists.
    """
    local = threading.local()

    def one(name: str) -> None:
        if not hasattr(local, "source"):
            local.source = make_source()
        dest = tmp_dir / name
        local.source.fetch(name, dest)
        got = dest.stat().st_size
        if got != sizes[name]:
            raise CnesError(f"{name}: got {got} bytes, the server lists {sizes[name]}")

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for future in [pool.submit(one, n) for n in names]:
            future.result()


def acquire(
    store: Store,
    make_source: Callable[[], Source],
    entry: dict[str, Any],
    first_year: int,
    today: date,
    tmp_dir: Path,
    code_commit: str,
    workers: int = WORKERS,
) -> dict[str, Any]:
    """Run the acquire of one block. Returns the manifest; uploads only when `created`."""
    spec = entry["cnes"]
    first, last = block_of(entry, first_year)
    name = target(first, last)
    root = f"{entry['gcs']}{first}-{last}/"
    month = int(spec["month"])
    files = wanted(entry, first, last)

    source = make_source()
    listed = set(source.names())
    missing = [n for _, _, n in files if n not in listed]
    if missing:
        raise CnesError(f"{len(missing)} files are not on the server: {missing[:10]}")
    listing = {n: (source.size(n), source.modified(n)) for _, _, n in files}
    listing_text = "".join(f"{n} {s} {m}\n" for n, (s, m) in sorted(listing.items()))
    src = {
        "url": f"ftp://{spec['host']}{spec['directory']}",
        "last_modified": max(m for _, m in listing.values()),
        "etag": hashlib.sha256(listing_text.encode("utf-8")).hexdigest(),
        "bytes": sum(s for s, _ in listing.values()),
        "files": len(files),
        "code_sha256": code_sha256(),
    }
    old = latest_manifest(store, root)
    if old is not None and old.get("sources") == [src]:
        return build_manifest(
            dataset=name,
            stage="acquire",
            status="unchanged",
            gcs_prefix=old["gcs_prefix"],
            files=old["files"],
            sources=old["sources"],
            notes=old.get("notes", ""),
            code_commit=code_commit,
        )

    tmp_dir.mkdir(parents=True, exist_ok=True)
    sizes = {n: s for n, (s, _) in listing.items()}
    download_all(make_source, [n for _, _, n in files], sizes, tmp_dir, workers)

    per_file: list[dict[str, Any]] = []
    outputs: list[tuple[str, Path]] = []
    year_notes: list[str] = []
    for year in range(first, last + 1):
        rows: list[tuple[str, ...]] = []
        checks: dict[str, Counter[str]] = {}
        for _, uf, fname in (f for f in files if f[0] == year):
            local = tmp_dir / fname
            raw = local.read_bytes()
            local.unlink()  # the file holds owners' CPFs and CNPJs: never stored
            got, file_checks = read_file(raw, fname, uf, year, month)
            rows.extend(got)
            for what, c in file_checks.items():
                checks.setdefault(what, Counter()).update(c)
            per_file.append(
                {
                    "name": fname,
                    "bytes": len(raw),
                    "sha256": hashlib.sha256(raw).hexdigest(),
                    "modified": listing[fname][1],
                    "rows": len(got),
                }
            )
        for what, c in checks.items():
            _year_check(year, c, what, len(rows))
        out = tmp_dir / f"cnes_st_{year}{month:02d}.csv.gz"
        write_csv_gz(rows, out)
        outputs.append((out.name, out))
        n_mobile = sum(1 for r in rows if r[3] == MOBILE_URGENCY)
        n_mun = len({r[2] for r in rows})
        year_notes.append(f"{year}: rows={len(rows)} type42={n_mobile} municipality_codes={n_mun}")

    files_json = tmp_dir / "source_files.json"
    files_json.write_text(json.dumps(per_file, indent=2) + "\n", encoding="utf-8")
    outputs.append((files_json.name, files_json))

    prefix = f"{root}{today.isoformat()}/"
    n = 2
    while store.list(prefix):
        prefix = f"{root}{today.isoformat()}-{n}/"
        n += 1
    stored = []
    for fname, path in outputs:
        store.create(prefix + fname, path)
        stored.append(
            {"path": prefix + fname, "sha256": _sha256(path), "bytes": path.stat().st_size}
        )
    return build_manifest(
        dataset=name,
        stage="acquire",
        status="created",
        gcs_prefix=prefix,
        files=stored,
        sources=[src],
        notes=f"files={len(files)}; source_bytes={src['bytes']}; " + "; ".join(year_notes),
        code_commit=code_commit,
    )


def run(first_year: int) -> None:
    """Entry point for `pipeline/acquire/datasus_cnes_st_<first>_<last>.py`.

    Contract: pipeline/README.md.
    """
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest-out", required=True, type=Path)
    args = parser.parse_args()
    entry = dataset(ENTRY)
    host, directory = entry["cnes"]["host"], entry["cnes"]["directory"]
    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    try:
        with tempfile.TemporaryDirectory() as tmp:
            manifest = acquire(
                store,
                lambda: FtpSource(host, directory),
                entry,
                first_year,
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
    except CnesError as err:
        raise SystemExit(f"acquire failed: {err}") from err
    print(json.dumps({"status": manifest["status"], "gcs_prefix": manifest["gcs_prefix"]}))
