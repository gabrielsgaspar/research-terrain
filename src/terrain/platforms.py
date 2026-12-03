"""Acquire one block of states' mayoral platforms filed with the TSE, as text (idea 0020).

Contract: `data/contracts/tse_platforms.md`. One acquire target per year and block of
states (`pipeline/acquire/tse_platforms_<year>_<block>.py`), all reading the catalog entry
`tse_platforms`; its `blocks` split the 26 states into four groups of about 2.6 GB, so that
each job ends well inside the workflow's time limit (a whole year took over 180 minutes at
the TSE server's speed). The builds take a year's blocks together.

The source is one zip per state and year, `proposta_governo_<year>_<UF>.zip` (40 MB to
1.4 GB; about 10 GB a year), holding one PDF per candidacy (and part), named
`<year><UF><SQ_CANDIDATO>_<part>.pdf` (2024) or `<year><UF><SQ_CANDIDATO>.pdf` (2020: one
file per candidacy, read as part 1). The zips are not stored: each is downloaded, read
member by member and deleted before the next. Each PDF's text is extracted with pypdf, in a
pool of worker processes, with a page cap and a time limit per PDF. What is written, per
state: one Parquet file with a row per PDF member (its name, SQ_CANDIDATO, part, size,
SHA-256, pages, the pages read, the pages that failed, the non-space characters, the status
and the text), and `zips.json` with each zip's URL, size and SHA-256.

The text is written as extracted: both halves of the sample, like every raw TSE file. It is
split by half only by the build `platform_segments`. Error messages and notes name files,
states and counts only, never a value of the text.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import logging
import os
import re
import signal
import tempfile
import time
import zipfile
from collections import Counter
from collections.abc import Iterator, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from datetime import UTC, date, datetime
from multiprocessing import get_context
from pathlib import Path
from typing import Any

import polars as pl
import pypdf

from terrain.acquire import AcquireError, _download  # the shared resumable download
from terrain.catalog import dataset
from terrain.http import Fetcher, HTTPStatusError, UrllibFetcher
from terrain.manifest import build_manifest, latest_manifest, sha256_file, write_manifest
from terrain.profile import write_profile
from terrain.storage import GCSStore, Store

ENTRY = "tse_platforms"
# A PDF member: optional folder, year, state, SQ_CANDIDATO, optional part (2020 names have
# none: part 1). Case of `.pdf` ignored.
MEMBER = re.compile(r"^(?:.*/)?(\d{4})([A-Za-z]{2})(\d{1,20})(?:_(\d{1,3}))?\.pdf$", re.IGNORECASE)
BLOCK_NAME = re.compile(r"^[a-z]$")
MAX_PAGES = 300  # pages read per PDF; the rest are counted, not read
PDF_TIMEOUT = 120  # seconds per PDF before it counts as `timeout`
BATCH_PER_WORKER = 4  # PDFs held in memory per worker at a time
MAX_UNREADABLE_SHARE = 0.10  # of a block's PDFs: `unreadable`, `encrypted` or `timeout`
CHARS_PER_PAGE = 150  # non-space characters per page; only for the notes (the build decides)
STATUSES = ("ok", "encrypted", "unreadable", "timeout")
PAGE_BREAK = "\f"  # written between the text of two pages

SCHEMA: dict[str, Any] = {
    "year": pl.Int32,
    "uf": pl.Utf8,
    "member": pl.Utf8,
    "sq_candidato": pl.Utf8,
    "part": pl.Int32,
    "pdf_bytes": pl.Int64,
    "pdf_sha256": pl.Utf8,
    "pages": pl.Int32,
    "pages_read": pl.Int32,
    "pages_failed": pl.Int32,
    "chars": pl.Int64,
    "status": pl.Utf8,
    "text": pl.Utf8,
}


class PlatformsError(RuntimeError):
    """The year's data failed a check; nothing was uploaded."""


def target(year: int, block: str) -> str:
    """The acquire target (script name and manifest dataset) of one year and block."""
    return f"{ENTRY}_{year}_{block}"


def block_root(entry: dict[str, Any], year: int, block: str) -> str:
    return f"{entry['gcs']}{year}/{block}/"


def blocks(entry: dict[str, Any]) -> dict[str, list[str]]:
    """The catalog's blocks of states, checked: one-letter names, every state once."""
    spec = entry["platforms"].get("blocks")
    if not isinstance(spec, dict) or not spec:
        raise PlatformsError(f"{ENTRY}: the catalog names no blocks of states")
    out = {str(b): [str(uf) for uf in ufs] for b, ufs in spec.items()}
    seen: Counter[str] = Counter(uf for ufs in out.values() for uf in ufs)
    bad = sorted(b for b in out if not BLOCK_NAME.match(b) or not out[b])
    twice = sorted(uf for uf, n in seen.items() if n > 1)
    if bad or twice:
        raise PlatformsError(
            f"{ENTRY}: bad or empty blocks {bad or 'none'}; states in two blocks {twice or 'none'}"
        )
    return out


def output_name(year: int, uf: str) -> str:
    return f"platforms_{year}_{uf}.parquet"


def state_urls(entry: dict[str, Any], year: int, block: str) -> list[tuple[str, str]]:
    """(UF, URL) of every state zip of the year's block, in the catalog's order."""
    spec = entry["platforms"]
    if year not in [int(y) for y in spec["years"]]:
        raise PlatformsError(f"{year} is not one of the catalog's years for {ENTRY}")
    ufs = blocks(entry).get(block)
    if ufs is None:
        raise PlatformsError(f"{block!r} is not one of the catalog's blocks for {ENTRY}")
    url = str(spec["url"]).replace("<year>", str(year))
    return [(uf, url.replace("<uf>", uf)) for uf in ufs]


def rule_sha256() -> str:
    """SHA-256 of the code that decides what is written (this module)."""
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def extractor() -> str:
    return f"pypdf=={pypdf.__version__}"


# --- one PDF --------------------------------------------------------------------------


@dataclass(frozen=True)
class Extracted:
    pages: int
    pages_read: int
    pages_failed: int
    text: str
    status: str


class _Timeout(BaseException):
    """Raised by the alarm; a BaseException, so pypdf's own `except Exception` lets it pass."""


def _on_alarm(signum: int, frame: Any) -> None:
    raise _Timeout


def _clean(text: str) -> str:
    """Valid UTF-8 (lone surrogates replaced) with no NUL characters."""
    return text.encode("utf-8", "replace").decode("utf-8").replace("\x00", "")


def extract_pdf(data: bytes, max_pages: int = MAX_PAGES) -> Extracted:
    """The text of a PDF, page by page, joined by `PAGE_BREAK`.

    A PDF pypdf cannot open is `unreadable`; one it cannot decrypt with the empty password
    is `encrypted`. A page whose text cannot be extracted gives "" and counts in
    `pages_failed`. Only the first `max_pages` pages are read.
    """
    try:
        reader = pypdf.PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            try:
                if not reader.decrypt(""):
                    return Extracted(0, 0, 0, "", "encrypted")
            except Exception:  # pypdf raises many types for bad or unsupported encryption
                return Extracted(0, 0, 0, "", "encrypted")
        pages = len(reader.pages)
    except _Timeout:
        raise
    except Exception:  # pypdf raises many types (PdfReadError, ValueError, KeyError, ...)
        return Extracted(0, 0, 0, "", "unreadable")
    parts: list[str] = []
    failed = 0
    for i in range(min(pages, max_pages)):
        try:
            parts.append(reader.pages[i].extract_text() or "")
        except _Timeout:
            raise
        except Exception:  # one bad page leaves the rest of the PDF readable
            parts.append("")
            failed += 1
    return Extracted(pages, len(parts), failed, _clean(PAGE_BREAK.join(parts)), "ok")


def extract_with_timeout(
    data: bytes, max_pages: int = MAX_PAGES, timeout: float = PDF_TIMEOUT
) -> Extracted:
    """`extract_pdf` stopped after `timeout` seconds (status `timeout`), where the platform
    has SIGALRM (Linux, where the pipeline runs); elsewhere without a limit."""
    if not hasattr(signal, "SIGALRM"):
        return extract_pdf(data, max_pages)
    previous = signal.signal(signal.SIGALRM, _on_alarm)
    signal.setitimer(signal.ITIMER_REAL, timeout)
    try:
        return extract_pdf(data, max_pages)
    except _Timeout:
        return Extracted(0, 0, 0, "", "timeout")
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def _work(args: tuple[bytes, int, float]) -> Extracted:
    """One task of the worker pool (module level, so `spawn` workers can import it)."""
    logging.getLogger("pypdf").setLevel(logging.ERROR)  # pypdf warns once per odd object
    data, max_pages, timeout = args
    return extract_with_timeout(data, max_pages, timeout)


# --- one state ------------------------------------------------------------------------


def _batches(items: Sequence[str], size: int) -> Iterator[Sequence[str]]:
    for start in range(0, len(items), size):
        yield items[start : start + size]


def read_state(
    path: Path,
    year: int,
    uf: str,
    *,
    workers: int = 1,
    max_pages: int = MAX_PAGES,
    timeout: float = PDF_TIMEOUT,
) -> tuple[pl.DataFrame, Counter[str]]:
    """One row per PDF member of the state zip at `path`, sorted by member, and counts.

    Members that are not PDFs named like `<year><UF><SQ>[_<part>].pdf` are counted by
    extension (`other_<ext>`), never read. A PDF whose name carries another year or state is
    kept and counted (`name_other_state`). With `workers` above 1, PDFs are read by a pool
    of `spawn` processes, `BATCH_PER_WORKER` per worker at a time, so memory stays bounded.
    """
    counts: Counter[str] = Counter()
    rows: list[dict[str, Any]] = []
    try:
        with zipfile.ZipFile(path) as zf:
            members: list[tuple[str, re.Match[str]]] = []
            for info in zf.infolist():
                if info.is_dir():
                    continue
                m = MEMBER.match(info.filename)
                if m is None:
                    ext = info.filename.rsplit(".", 1)[-1].lower() if "." in info.filename else ""
                    counts[f"other_{re.sub(r'[^a-z0-9]', '', ext)[:8] or 'none'}"] += 1
                    continue
                if int(m.group(1)) != year or m.group(2).upper() != uf:
                    counts["name_other_state"] += 1
                members.append((info.filename, m))
            members.sort(key=lambda x: x[0])
            names = [n for n, _ in members]
            found = dict(members)
            executor = (
                ProcessPoolExecutor(workers, mp_context=get_context("spawn"))
                if workers > 1
                else None
            )
            try:
                for batch in _batches(names, max(1, workers) * BATCH_PER_WORKER):
                    datas = [zf.read(n) for n in batch]
                    tasks = [(d, max_pages, timeout) for d in datas]
                    results = (
                        list(executor.map(_work, tasks))
                        if executor is not None
                        else [_work(t) for t in tasks]
                    )
                    for name, data, got in zip(batch, datas, results, strict=True):
                        m = found[name]
                        counts[got.status] += 1
                        rows.append(
                            {
                                "year": year,
                                "uf": uf,
                                "member": name,
                                "sq_candidato": m.group(3),
                                "part": int(m.group(4) or 1),
                                "pdf_bytes": len(data),
                                "pdf_sha256": hashlib.sha256(data).hexdigest(),
                                "pages": got.pages,
                                "pages_read": got.pages_read,
                                "pages_failed": got.pages_failed,
                                "chars": len(re.sub(r"\s", "", got.text)),
                                "status": got.status,
                                "text": got.text,
                            }
                        )
            finally:
                if executor is not None:
                    executor.shutdown(cancel_futures=True)
    except (zipfile.BadZipFile, EOFError) as err:
        raise PlatformsError(f"{path.name}: {type(err).__name__}") from None
    table = pl.DataFrame(rows, schema=SCHEMA, orient="row")
    counts["pdfs"] = table.height
    counts["pages"] = int(table["pages"].sum() or 0)
    counts["pages_capped"] = table.filter(pl.col("pages") > pl.col("pages_read")).height
    counts["pages_failed"] = int(table["pages_failed"].sum() or 0)
    dense = (pl.col("chars") >= CHARS_PER_PAGE * pl.col("pages")) & (pl.col("pages") > 0)
    counts["text_dense"] = table.filter(dense).height
    counts["duplicate_sq_part"] = int(
        table.select(pl.struct("sq_candidato", "part").is_duplicated().sum()).item()
    )
    return table, counts


# --- the block ------------------------------------------------------------------------


def check_block(year: int, block: str, by_state: dict[str, Counter[str]], min_pdfs: int) -> None:
    """Stop unless every state has a PDF, the block has at least `min_pdfs` PDFs and at most
    `MAX_UNREADABLE_SHARE` of them are unreadable, encrypted or timed out."""
    label = f"{year} {block}"
    empty = sorted(uf for uf, c in by_state.items() if c["pdfs"] == 0)
    total = sum(c["pdfs"] for c in by_state.values())
    if empty or total < min_pdfs:
        write_profile(
            "platform_pdfs",
            [(str(year), "ok", total), (str(year), "empty", len(empty))],
        )
        raise PlatformsError(
            f"{label}: {total} PDFs (at least {min_pdfs} expected); states with none: "
            f"{','.join(empty) or 'none'}"
        )
    bad = sum(c[s] for c in by_state.values() for s in STATUSES if s != "ok")
    if bad > MAX_UNREADABLE_SHARE * total:
        write_profile(
            "platform_pdfs_readable",
            [(str(year), "ok", total - bad), (str(year), "unparseable", bad)],
        )
        raise PlatformsError(
            f"{label}: {bad} of {total} PDFs are unreadable, encrypted or timed out "
            f"(more than {MAX_UNREADABLE_SHARE:.0%})"
        )


def _state_note(uf: str, c: Counter[str]) -> str:
    keys = ["pdfs", "pages", "text_dense", *STATUSES, "pages_capped", "pages_failed"]
    keys += sorted(k for k in c if k not in keys)
    return f"{uf}: " + ", ".join(f"{k}={c[k]}" for k in keys)


def acquire_block(
    store: Store,
    fetcher: Fetcher,
    entry: dict[str, Any],
    year: int,
    block: str,
    today: date,
    tmp_dir: Path,
    code_commit: str,
    *,
    workers: int = 1,
) -> dict[str, Any]:
    """Run one year's block of states. Returns the manifest; uploads only when `created`."""
    states = state_urls(entry, year, block)
    root = block_root(entry, year, block)
    sources: list[dict[str, Any]] = []
    heads = {}
    for _, url in states:
        head = fetcher.head(url)
        if head.content_length is None:
            raise PlatformsError(f"{url}: no Content-Length")
        heads[url] = head
        sources.append(
            {
                "url": url,
                "last_modified": head.last_modified,
                "etag": head.etag,
                "bytes": head.content_length,
                "rule_sha256": rule_sha256(),
                "extractor": extractor(),
            }
        )
    old = latest_manifest(store, root)
    if old is not None and old.get("sources") == sources:
        return build_manifest(
            dataset=target(year, block),
            stage="acquire",
            status="unchanged",
            gcs_prefix=old["gcs_prefix"],
            files=old["files"],
            sources=old["sources"],
            notes=old.get("notes", ""),
            code_commit=code_commit,
        )

    tmp_dir.mkdir(parents=True, exist_ok=True)
    by_state: dict[str, Counter[str]] = {}
    zips: dict[str, dict[str, Any]] = {}
    local: list[tuple[str, Path]] = []
    for uf, url in states:
        started = time.monotonic()
        zpath = tmp_dir / f"{year}_{uf}.zip"
        size = heads[url].content_length
        digest = _download(fetcher, url, heads[url], zpath, size)
        if zpath.stat().st_size != size:
            raise PlatformsError(f"{zpath.name}: size differs from Content-Length")
        try:
            table, counts = read_state(zpath, year, uf, workers=workers)
        finally:
            zpath.unlink()  # the zip itself is never stored
        name = output_name(year, uf)
        dest = tmp_dir / name
        table.write_parquet(dest, compression="zstd", statistics=False)
        local.append((name, dest))
        by_state[uf] = counts
        zips[uf] = {"url": url, "bytes": size, "sha256": digest}
        seconds = round(time.monotonic() - started)
        print(f"{_state_note(uf, counts)}, seconds={seconds}", flush=True)
    check_block(year, block, by_state, int(entry["platforms"]["min_pdfs"]))

    zips_path = tmp_dir / "zips.json"
    zips_path.write_text(json.dumps(zips, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    local.append(("zips.json", zips_path))

    prefix = f"{root}{today.isoformat()}/"
    n = 2
    while store.list(prefix):
        prefix = f"{root}{today.isoformat()}-{n}/"
        n += 1
    files = []
    for name, dest in local:
        store.create(prefix + name, dest)
        files.append(
            {"path": prefix + name, "sha256": sha256_file(dest), "bytes": dest.stat().st_size}
        )
    total: Counter[str] = Counter()
    for c in by_state.values():
        total.update(c)
    notes = [
        f"year={year}, block={block}, states={','.join(uf for uf, _ in states)}",
        f"extractor={extractor()}, max_pages={MAX_PAGES}, pdf_timeout_s={PDF_TIMEOUT}, "
        f"text_dense=at least {CHARS_PER_PAGE} non-space characters per page",
        _state_note("all", total),
        *[_state_note(uf, by_state[uf]) for uf, _ in states],
    ]
    return build_manifest(
        dataset=target(year, block),
        stage="acquire",
        status="created",
        gcs_prefix=prefix,
        files=files,
        sources=sources,
        notes="; ".join(notes),
        code_commit=code_commit,
    )


def run(year: int, block: str) -> None:
    """Entry point for `pipeline/acquire/tse_platforms_<year>_<block>.py`. Contract:
    pipeline/README.md."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest-out", required=True, type=Path)
    args = parser.parse_args()
    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    try:
        with tempfile.TemporaryDirectory() as tmp:
            manifest = acquire_block(
                store,
                UrllibFetcher(),
                dataset(ENTRY),
                year,
                block,
                datetime.now(UTC).date(),
                Path(tmp),
                os.environ.get("CODE_COMMIT", ""),
                workers=os.cpu_count() or 1,
            )
            if manifest["status"] == "created":
                write_manifest(manifest, store, args.manifest_out)
            else:
                args.manifest_out.write_text(
                    json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
                )
    except (PlatformsError, AcquireError, HTTPStatusError) as err:
        raise SystemExit(f"acquire failed: {err}") from err
    print(json.dumps({"status": manifest["status"], "gcs_prefix": manifest["gcs_prefix"]}))
