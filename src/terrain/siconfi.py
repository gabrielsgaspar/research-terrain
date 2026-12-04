"""Acquire municipal spending by function from the Siconfi API (idea 0025).

Contract: `data/contracts/tesouro_siconfi_dca.md`. One acquire target per year
(`pipeline/acquire/tesouro_siconfi_dca_<year>.py`), all reading the catalog entry
`tesouro_siconfi_dca`.

The Tesouro's Siconfi API (apidatalake.tesouro.gov.br, "dados abertos", ODbL) serves each
municipality's annual accounts (DCA) one municipality and year per call. Annex I-E is
spending by function and subfunction. The bulk FINBRA download on siconfi.tesouro.gov.br
sits behind a captcha, so the acquire calls the API once per municipality and year.

The list of municipalities is the API's own `entes` list (esfera "M"). Every answer is
stored as it came, one JSON object per line, gzipped, one file per year; the `entes`
list is stored next to them. Nothing here is personal: the rows are a public body's
accounts.

A call that still fails after its retries is tried again in a later pass over the year
(answers already in are kept for the run, not fetched again); one that fails every pass
stops the acquire: a year with holes would look like towns that spent nothing. A
municipality with no annex for a year (it did not report) is an empty answer, kept as such
and counted in the notes.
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
from datetime import UTC, date, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, NamedTuple
from urllib.parse import quote

from terrain.catalog import dataset
from terrain.http import Fetcher, HTTPStatusError, UrllibFetcher
from terrain.manifest import build_manifest, latest_manifest, write_manifest
from terrain.storage import GCSStore, Store

ENTRY = "tesouro_siconfi_dca"
PAGE = 5000  # the API's page size
MIN_MUNICIPALITIES = 5000  # the entes list must hold at least this many municipalities
MIN_REPORTING_SHARE = 0.80  # of municipalities with a non-empty annex, per year
MAX_PAUSE = 300.0  # seconds; the longest pause before one retry, Retry-After included
SLOW_DOWN = frozenset({429})  # HTTP statuses that hold every thread and get more tries
PASS_PAUSE = 300.0  # seconds between two passes over a year's municipalities still missing


class SiconfiError(RuntimeError):
    """The acquire cannot finish; nothing was uploaded."""


def target(group: str) -> str:
    return f"{ENTRY}_{group}"


def group_years(entry: dict[str, Any], group: str) -> list[int]:
    groups = entry["siconfi"]["groups"]
    if group not in groups:
        raise SiconfiError(f"{group}: not a group of {ENTRY}")
    return [int(y) for y in groups[group]]


def group_root(entry: dict[str, Any], group: str) -> str:
    return f"{entry['gcs']}{group}/"


def annex_name(cfg: dict[str, Any], year: int) -> str:
    """The annex's name for `year`: the API names it "Anexo I-E" in 2013 only."""
    by_year = {int(k): str(v) for k, v in cfg.get("anexo_by_year", {}).items()}
    return by_year.get(year, str(cfg["anexo"]))


def dca_url(base: str, anexo: str, year: int, code: int, offset: int = 0) -> str:
    url = f"{base}/dca?an_exercicio={year}&no_anexo={quote(anexo)}&id_ente={code}"
    return url + (f"&offset={offset}" if offset else "")


class GaveUp(SiconfiError):
    """One call still failed after all its tries; the next pass over the year may retry it."""


class Pacer:
    """One hold shared by every thread of an acquire.

    When the server answers HTTP 429, `back_off` holds every thread's next call, not only the
    caller's. From GitHub runners, four acquires side by side at 8 threads each (32 calls at
    a time) met HTTP 429 within 3 to 10 minutes (runs 47255818245 to 47256638249, 2026-12-04).
    """

    def __init__(
        self,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.sleep, self.clock = sleep, clock
        self._lock = threading.Lock()
        self._until = float("-inf")
        self.slowdowns = 0  # answers that asked to slow down

    def wait(self) -> None:
        """Wait out the current hold, if any."""
        with self._lock:
            hold = self._until - self.clock()
        if hold > 0:
            self.sleep(hold)

    def back_off(self, seconds: float) -> None:
        """Hold every thread's next call for `seconds` from now."""
        with self._lock:
            self._until = max(self._until, self.clock() + seconds)
            self.slowdowns += 1


class Retry(NamedTuple):
    """How each call is retried: `tries` for most errors, `slow_tries` for HTTP 429."""

    tries: int
    slow_tries: int
    pacer: Pacer


def retry_after(err: BaseException, now: datetime | None = None) -> float | None:
    """The seconds an HTTP error's Retry-After header asks for, or None if it has none.

    The header is either a number of seconds or an HTTP date.
    """
    value = str(getattr(err, "retry_after", "") or "").strip()
    if not value:
        return None
    if value.isdigit():
        return float(value)
    try:
        when = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    return max(0.0, (when - (now or datetime.now(UTC))).total_seconds())


def pause_for(err: BaseException, attempt: int) -> float:
    """2 s doubling with each try, raised to the Retry-After if longer, at most MAX_PAUSE."""
    pause = 2.0 * 2**attempt
    asked = retry_after(err)
    if asked is not None:
        pause = max(pause, asked)
    return min(MAX_PAUSE, pause)


def with_retries(
    call: Callable[[], Any], what: str, tries: int, slow_tries: int, pacer: Pacer
) -> Any:
    """`call()`, retried on network and HTTP errors.

    An HTTP 429 holds every thread (`pacer`) and counts against `slow_tries`; any other error
    pauses this thread only and counts against `tries`. Raises `GaveUp` when either runs out.
    """
    errors = slowdowns = 0
    while True:
        pacer.wait()
        try:
            return call()
        except (OSError, ValueError) as err:  # HTTPStatusError is an OSError
            slow = isinstance(err, HTTPStatusError) and err.status in SLOW_DOWN
            if slow:
                slowdowns += 1
            else:
                errors += 1
            if errors >= tries or slowdowns >= slow_tries:
                kind = (
                    f"HTTP {err.status}" if isinstance(err, HTTPStatusError) else type(err).__name__
                )
                raise GaveUp(f"{what}: failed {errors + slowdowns} times ({kind})") from err
            pause = pause_for(err, errors + slowdowns - 1)
            if slow:
                pacer.back_off(pause)
            else:
                pacer.sleep(pause)


def municipalities(fetcher: Fetcher, base: str, retry: Retry) -> list[dict[str, Any]]:
    """The API's municipalities (esfera "M"), sorted by IBGE code."""
    body = with_retries(lambda: fetcher.json(f"{base}/entes"), "entes", *retry)
    items = body.get("items") if isinstance(body, dict) else None
    if not isinstance(items, list) or body.get("hasMore"):
        raise SiconfiError("entes: not a complete items list")
    mun = [e for e in items if isinstance(e, dict) and e.get("esfera") == "M"]
    if len(mun) < MIN_MUNICIPALITIES:
        raise SiconfiError(f"entes: {len(mun)} municipalities, expected {MIN_MUNICIPALITIES}+")
    codes = [e.get("cod_ibge") for e in mun]
    if not all(isinstance(c, int) and 1_000_000 <= c <= 9_999_999 for c in codes):
        raise SiconfiError("entes: a municipality has no 7-digit cod_ibge")
    if len(set(codes)) != len(codes):
        raise SiconfiError("entes: a cod_ibge appears twice")
    return sorted(mun, key=lambda e: e["cod_ibge"])


def fetch_annex(
    fetcher: Fetcher, base: str, anexo: str, year: int, code: int, retry: Retry
) -> list[dict[str, Any]]:
    """Every row of one municipality's annex for one year, across pages."""
    rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        url = dca_url(base, anexo, year, code, offset)
        body = with_retries(lambda u=url: fetcher.json(u), f"{year} {code}", *retry)
        items = body.get("items") if isinstance(body, dict) else None
        if not isinstance(items, list):
            raise SiconfiError(f"{year} {code}: answer has no items list")
        bad = [r for r in items if not isinstance(r, dict) or r.get("cod_ibge") != code]
        if bad:
            raise SiconfiError(f"{year} {code}: {len(bad)} rows of another municipality")
        rows.extend(items)
        if not body.get("hasMore"):
            return rows
        offset += len(items)
        if not items:
            raise SiconfiError(f"{year} {code}: hasMore with an empty page")


def fetch_year(
    fetcher: Fetcher,
    base: str,
    anexo: str,
    year: int,
    codes: list[int],
    workers: int,
    retry: Retry,
    cache: Path,
) -> tuple[dict[int, list[dict[str, Any]]], list[str]]:
    """One pass over `year`: each municipality's rows, keyed by code, and the calls given up.

    A municipality already in `cache` (one JSON file per code, written by an earlier pass of
    this run) is read from there, not fetched again. One whose call gave up is left out of the
    rows and named in the second list; any other problem stops the acquire.
    """
    cache.mkdir(parents=True, exist_ok=True)

    def one(code: int) -> list[dict[str, Any]] | str:
        path = cache / f"{code}.json"
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
        try:
            rows = fetch_annex(fetcher, base, anexo, year, code, retry)
        except GaveUp as err:
            return str(err)
        part = path.with_suffix(".part")
        part.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
        part.replace(path)
        return rows

    with ThreadPoolExecutor(max_workers=workers) as pool:
        answers = dict(zip(codes, pool.map(one, codes), strict=True))
    by_code = {c: a for c, a in answers.items() if not isinstance(a, str)}
    gave_up = [a for a in answers.values() if isinstance(a, str)]
    return by_code, gave_up


def fetch_year_resuming(
    fetcher: Fetcher,
    base: str,
    anexo: str,
    year: int,
    codes: list[int],
    workers: int,
    retry: Retry,
    cache: Path,
    passes: int,
) -> dict[int, list[dict[str, Any]]]:
    """`fetch_year` until every municipality is in: at most `passes` passes, PASS_PAUSE apart.

    Each pass fetches only the municipalities the earlier ones did not get.
    """
    gave_up: list[str] = []
    for done in range(1, passes + 1):
        by_code, gave_up = fetch_year(fetcher, base, anexo, year, codes, workers, retry, cache)
        if not gave_up:
            return by_code
        print(
            f"{year}: pass {done} of {passes} left {len(gave_up)} municipalities "
            f"(first: {gave_up[0]})",
            flush=True,
        )
        if done < passes:
            retry.pacer.back_off(PASS_PAUSE)
    raise SiconfiError(
        f"{year}: {len(gave_up)} municipalities still failing after {passes} passes "
        f"(first: {gave_up[0]})"
    )


def write_year(by_code: dict[int, list[dict[str, Any]]], dest: Path) -> int:
    """One JSON object per row, gzipped with a fixed timestamp; returns the row count."""
    n = 0
    with open(dest, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as gz:
        for code in sorted(by_code):
            for row in by_code[code]:
                gz.write((json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n").encode())
                n += 1
    return n


def check_reporting(year: int, by_code: dict[int, list[dict[str, Any]]]) -> int:
    """Raise if too few municipalities reported the annex; returns how many did."""
    reporting = sum(1 for rows in by_code.values() if rows)
    share = reporting / len(by_code) if by_code else 0.0
    if share < MIN_REPORTING_SHARE:
        raise SiconfiError(
            f"{year}: {reporting} of {len(by_code)} municipalities reported the annex "
            f"({share:.3f}), expected at least {MIN_REPORTING_SHARE}"
        )
    return reporting


def acquire_group(
    store: Store,
    fetcher: Fetcher,
    entry: dict[str, Any],
    group: str,
    today: date,
    tmp_dir: Path,
    code_commit: str,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    """Run one group's acquire. Returns the manifest; uploads only when `created`.

    Write-once: if the group's folder already has a manifest, nothing is fetched (the
    API gives no version to compare) and the old manifest is returned as `unchanged`.
    """
    cfg = entry["siconfi"]
    years = group_years(entry, group)
    root = group_root(entry, group)
    old = latest_manifest(store, root)
    if old is not None:
        return build_manifest(
            dataset=target(group),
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
    pacer = Pacer(sleep)
    retry = Retry(int(cfg["tries"]), int(cfg["tries_429"]), pacer)
    tmp_dir.mkdir(parents=True, exist_ok=True)
    mun = municipalities(fetcher, base, retry)
    codes = [int(e["cod_ibge"]) for e in mun]
    entes_path = tmp_dir / "entes.json"
    entes_path.write_text(json.dumps(mun, ensure_ascii=False, indent=1), encoding="utf-8")

    local: list[tuple[str, Path]] = [("entes.json", entes_path)]
    notes: list[str] = [f"{len(codes)} municipalities in the API's entes list."]
    sources: list[dict[str, Any]] = [
        {"url": f"{base}/entes", "last_modified": "", "etag": "", "bytes": None}
    ]
    for year in years:
        anexo = annex_name(cfg, year)
        cache = tmp_dir / "answers" / str(year)
        by_code = fetch_year_resuming(
            fetcher, base, anexo, year, codes, workers, retry, cache, passes
        )
        reporting = check_reporting(year, by_code)
        name = f"dca_{year}.jsonl.gz"
        rows = write_year(by_code, tmp_dir / name)
        local.append((name, tmp_dir / name))
        sources.append(
            {
                "url": dca_url(base, anexo, year, 0).replace("&id_ente=0", "&id_ente=<cod_ibge>"),
                "last_modified": "",
                "etag": "",
                "bytes": None,
                "rows": rows,
            }
        )
        notes.append(
            f"{year}: {rows} rows; {reporting} of {len(codes)} municipalities reported "
            f"{anexo}, {len(codes) - reporting} empty answers."
        )
        print(
            f"{year}: {rows} rows, {reporting} municipalities reporting, "
            f"{pacer.slowdowns} slow-down answers so far",
            flush=True,
        )

    notes.append(f"{pacer.slowdowns} answers asked to slow down (HTTP 429).")
    prefix = f"{root}{today.isoformat()}/"
    n = 2
    while store.list(prefix):
        prefix = f"{root}{today.isoformat()}-{n}/"
        n += 1
    files = []
    for name, dest in local:
        store.create(prefix + name, dest)
        digest = hashlib.sha256(dest.read_bytes()).hexdigest()
        files.append({"path": prefix + name, "sha256": digest, "bytes": dest.stat().st_size})
    return build_manifest(
        dataset=target(group),
        stage="acquire",
        status="created",
        gcs_prefix=prefix,
        files=files,
        sources=sources,
        notes=" ".join(notes),
        code_commit=code_commit,
    )


def run(group: str) -> None:
    """Entry point for `pipeline/acquire/tesouro_siconfi_dca_<group>.py`."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest-out", required=True, type=Path)
    args = parser.parse_args()
    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    try:
        with tempfile.TemporaryDirectory() as tmp:
            manifest = acquire_group(
                store,
                UrllibFetcher(),
                dataset(ENTRY),
                group,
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
    except (SiconfiError, HTTPStatusError) as err:
        raise SystemExit(f"acquire failed: {err}") from err
    print(json.dumps({"status": manifest["status"], "gcs_prefix": manifest["gcs_prefix"]}))
