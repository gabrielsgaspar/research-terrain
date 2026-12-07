"""Acquire the Câmara's speech metadata of one legislature (idea 0035).

Contract: `data/contracts/camara_speeches.md`. One acquire target per legislature
(`pipeline/acquire/camara_speeches_<n>.py`, n = 54 to 57), all reading the catalog entry
`camara_speeches`, so each run stays well inside the workflow's 180 minutes.

The source is the Câmara's open data API: `/deputados?idLegislatura=<n>` lists the deputies
who sat in the legislature (a deputy appears once per party or state spell, so ids are
deduplicated), and `/deputados/{id}/discursos` gives each deputy's speeches in a date window
(at most 4 years; 100 speeches per page). Per speech only the metadata are kept: deputy id,
legislature, start date-time, event id, session phase, speech type, the Câmara's keywords and
its one-line summary (`sumario`). The transcript is never read into a row or stored.

The client is polite: at most `WORKERS` requests at a time, retries with doubling waits on
429, 5xx and network errors, and a User-Agent that names the project and no person.
"""

from __future__ import annotations

import argparse
import http.client
import json
import os
import tempfile
import time
import urllib.error
import urllib.request
from collections import Counter
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import urlencode

import polars as pl

from terrain.catalog import dataset
from terrain.manifest import build_manifest, latest_manifest, sha256_file, write_manifest
from terrain.profile import write_profile
from terrain.storage import GCSStore, Store

ENTRY = "camara_speeches"
USER_AGENT = "research-terrain-acquire/1.0"  # names the project, no person
PAGE_SIZE = 100  # the API's largest page
MAX_PAGES = 300  # per deputy and window: 30,000 speeches, far above any deputy
WORKERS = 3  # requests in flight at once
ATTEMPTS = 6  # per request: the first try and 5 retries
BACKOFF_S = 5.0  # the first wait; it doubles: 5, 10, 20, 40, 80 s
MAX_WAIT_S = 120.0
TIMEOUT_S = 90
RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})
TIME_BUDGET_S = 160 * 60  # the job is killed at 180 minutes; stop before with a clear error
MAX_SHARE = 0.01  # a check on rows or deputies stops the acquire above this share

SPEECHES = "speeches.parquet"
DEPUTIES = "deputies.parquet"
SPEECH_SCHEMA: dict[str, Any] = {
    "deputy_id": pl.Int64,
    "legislature": pl.Int64,
    "dt_start": pl.Utf8,
    "date": pl.Date,
    "year": pl.Int64,
    "event_id": pl.Utf8,
    "phase": pl.Utf8,
    "speech_type": pl.Utf8,
    "keywords": pl.Utf8,
    "summary": pl.Utf8,
}
DEPUTY_SCHEMA: dict[str, Any] = {
    "deputy_id": pl.Int64,
    "legislature": pl.Int64,
    "speeches": pl.Int64,
}


class SpeechError(RuntimeError):
    """A request or a check failed; nothing was uploaded."""


def target(legislature: int) -> str:
    """The acquire target (script name and manifest dataset) of one legislature."""
    return f"{ENTRY}_{legislature}"


def window(entry: dict[str, Any], legislature: int) -> tuple[str, str]:
    """The (first, last) day of the legislature's window, ISO text, from the catalog."""
    windows = {int(k): v for k, v in entry[ENTRY]["legislatures"].items()}
    if legislature not in windows:
        raise SpeechError(f"{legislature} is not one of the catalog's legislatures for {ENTRY}")
    first, last = (str(d) for d in windows[legislature])
    return first, last


# --- The client ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Page:
    body: Any
    total: int | None  # the X-Total-Count header, when the server sends one


class Transient(Exception):
    """A request failed in a way worth retrying (429, 5xx, a network or decoding error)."""

    def __init__(self, reason: str, retry_after: str = "") -> None:
        super().__init__(reason)
        self.reason = reason
        self.retry_after = retry_after


class Client(Protocol):
    def page(self, url: str) -> Page: ...


def wait_seconds(attempt: int, retry_after: str = "") -> float:
    """The wait before retry `attempt` (0-based): Retry-After if sent, else doubling waits."""
    if retry_after.strip().isdigit():
        return min(float(retry_after.strip()), MAX_WAIT_S)
    return min(BACKOFF_S * 2**attempt, MAX_WAIT_S)


def with_retries(
    once: Callable[[str], Page], url: str, sleep: Callable[[float], None] = time.sleep
) -> Page:
    """Call `once(url)`, retrying a `Transient` failure up to ATTEMPTS times in all."""
    last = ""
    for attempt in range(ATTEMPTS):
        try:
            return once(url)
        except Transient as err:
            last = err.reason
            if attempt < ATTEMPTS - 1:
                sleep(wait_seconds(attempt, err.retry_after))
    raise SpeechError(f"GET {url}: failed {ATTEMPTS} times; last: {last}")


def _get_once(url: str) -> Page:
    request = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as resp:
            raw = resp.read()
            total = (resp.headers.get("X-Total-Count") or "").strip()
    except urllib.error.HTTPError as err:
        retry_after = (err.headers.get("Retry-After") if err.headers else None) or ""
        status = err.code
        err.close()
        if status in RETRY_STATUSES:
            raise Transient(f"HTTP {status}", retry_after) from None
        raise SpeechError(f"GET {url}: HTTP {status}") from None
    except (OSError, http.client.HTTPException) as err:
        raise Transient(type(err).__name__) from None
    try:
        body = json.loads(raw.decode("utf-8"))
    except ValueError:
        raise Transient("a body that is not JSON") from None
    return Page(body, int(total) if total.isdigit() else None)


class UrllibClient:
    """The real client: one GET per call, with retries."""

    def __init__(self, sleep: Callable[[float], None] = time.sleep) -> None:
        self._sleep = sleep

    def page(self, url: str) -> Page:
        return with_retries(_get_once, url, self._sleep)


# --- Requests -----------------------------------------------------------------------------


def deputies_url(api: str, legislature: int, page: int) -> str:
    query = {"idLegislatura": legislature, "itens": PAGE_SIZE, "pagina": page}
    return f"{api}deputados?" + urlencode({**query, "ordem": "ASC", "ordenarPor": "id"})


def speeches_url(api: str, deputy: int, first: str, last: str, page: int) -> str:
    query = {"dataInicio": first, "dataFim": last, "itens": PAGE_SIZE, "pagina": page}
    return f"{api}deputados/{deputy}/discursos?" + urlencode(
        {**query, "ordenarPor": "dataHoraInicio", "ordem": "ASC"}
    )


def _items(body: Any, url: str) -> list[dict[str, Any]]:
    items = body.get("dados") if isinstance(body, dict) else None
    if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
        raise SpeechError(f"GET {url}: no list of records under 'dados'")
    return items


def has_next(body: Any) -> bool:
    links = body.get("links") if isinstance(body, dict) else None
    return any(isinstance(x, dict) and x.get("rel") == "next" for x in links or [])


def deputy_ids(client: Client, api: str, legislature: int) -> tuple[list[int], int]:
    """The distinct deputy ids of the legislature, sorted, and the rows listed (with repeats)."""
    ids: set[int] = set()
    listed = 0
    for page in range(1, MAX_PAGES + 1):
        url = deputies_url(api, legislature, page)
        body = client.page(url).body
        items = _items(body, url)
        for item in items:
            dep = item.get("id")
            if not isinstance(dep, int) or isinstance(dep, bool):
                raise SpeechError(f"GET {url}: a deputy without a whole-number id")
            if item.get("idLegislatura") not in (None, legislature):
                raise SpeechError(f"GET {url}: a deputy of another legislature")
            ids.add(dep)
        listed += len(items)
        if not items or not has_next(body):
            return sorted(ids), listed
    raise SpeechError(f"legislature {legislature}: more than {MAX_PAGES} pages of deputies")


def speech_row(item: dict[str, Any], deputy: int, legislature: int) -> dict[str, Any]:
    """The kept metadata of one speech. The transcript (`transcricao`) is never read."""
    phase = item.get("faseEvento")
    uri = item.get("uriEvento") or ""
    return {
        "deputy_id": deputy,
        "legislature": legislature,
        "dt_start": str(item.get("dataHoraInicio") or ""),
        "event_id": str(uri).rstrip("/").rsplit("/", 1)[-1] if uri else "",
        "phase": str((phase.get("titulo") if isinstance(phase, dict) else None) or ""),
        "speech_type": str(item.get("tipoDiscurso") or ""),
        "keywords": str(item.get("keywords") or ""),
        "summary": str(item.get("sumario") or ""),
    }


def fetch_speeches(
    client: Client, api: str, deputy: int, legislature: int, first: str, last: str
) -> tuple[list[dict[str, Any]], int | None]:
    """Every page of one deputy's speeches in the window, and the total the server stated."""
    rows: list[dict[str, Any]] = []
    total: int | None = None
    for page in range(1, MAX_PAGES + 1):
        url = speeches_url(api, deputy, first, last, page)
        got = client.page(url)
        if page == 1:
            total = got.total
        items = _items(got.body, url)
        rows.extend(speech_row(i, deputy, legislature) for i in items)
        if not items or not has_next(got.body):
            return rows, total
    raise SpeechError(f"deputy {deputy}: more than {MAX_PAGES} pages of speeches")


@dataclass
class DeputyResult:
    rows: list[dict[str, Any]]
    mismatch: bool  # rows fetched differ from the stated total, after one more try


def fetch_deputy(
    client: Client, api: str, deputy: int, legislature: int, first: str, last: str
) -> DeputyResult:
    """One deputy's speeches; fetched once more if the count differs from the stated total."""
    rows, total = fetch_speeches(client, api, deputy, legislature, first, last)
    if total is None or len(rows) == total:
        return DeputyResult(rows, False)
    rows, total = fetch_speeches(client, api, deputy, legislature, first, last)
    return DeputyResult(rows, total is not None and len(rows) != total)


def fetch_all(
    client: Client,
    api: str,
    deputies: list[int],
    legislature: int,
    first: str,
    last: str,
    *,
    clock: Callable[[], float] = time.monotonic,
    budget_s: float = TIME_BUDGET_S,
    workers: int = WORKERS,
) -> dict[int, DeputyResult]:
    """Every deputy's speeches, `workers` at a time. Stops past the time budget."""
    start = clock()

    def one(deputy: int) -> DeputyResult:
        if clock() - start > budget_s:
            raise SpeechError(
                f"legislature {legislature}: past the time budget of {budget_s / 60:.0f} "
                "minutes; nothing was uploaded"
            )
        return fetch_deputy(client, api, deputy, legislature, first, last)

    results: dict[int, DeputyResult] = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures: dict[Future[DeputyResult], int] = {pool.submit(one, d): d for d in deputies}
        try:
            for done in as_completed(futures):
                results[futures[done]] = done.result()
        except BaseException:
            for f in futures:
                f.cancel()
            raise
    return results


# --- Checks and the table -----------------------------------------------------------------


def _day(text: str) -> date | None:
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def speech_table(
    rows: list[dict[str, Any]], legislature: int, first: str, last: str
) -> tuple[pl.DataFrame, Counter[str]]:
    """The typed, checked, sorted speech rows and the counts of what was dropped.

    A row whose date does not read (`bad_date`) or falls outside the window
    (`outside_window`) is dropped; above MAX_SHARE of the rows, together, the acquire stops.
    Exact duplicate rows (paging can repeat a row when two speeches share a start time) are
    dropped; above MAX_SHARE they stop the acquire too.
    """
    counts: Counter[str] = Counter()
    lo, hi = date.fromisoformat(first), date.fromisoformat(last)
    kept: list[dict[str, Any]] = []
    for r in rows:
        day = _day(r["dt_start"])
        if day is None:
            counts["bad_date"] += 1
            continue
        if not lo <= day <= hi:
            counts["outside_window"] += 1
            continue
        kept.append({**r, "date": day, "year": day.year})
    dropped = counts["bad_date"] + counts["outside_window"]
    if rows and dropped / len(rows) > MAX_SHARE:
        write_profile(
            "camara_speeches_date",
            [
                ("all", "ok", len(kept)),
                ("all", "unparseable", counts["bad_date"]),
                ("all", "outside_window", counts["outside_window"]),
            ],
        )
        raise SpeechError(
            f"legislature {legislature}: {dropped} of {len(rows)} speeches have no date in "
            f"{first}..{last} (more than {MAX_SHARE:.0%})"
        )
    frame = pl.DataFrame(kept, schema=SPEECH_SCHEMA)
    unique = frame.unique(maintain_order=True)
    counts["exact_duplicates"] = frame.height - unique.height
    if frame.height and counts["exact_duplicates"] / frame.height > MAX_SHARE:
        write_profile(
            "camara_speeches_duplicate",
            [("all", "ok", unique.height), ("all", "duplicate", counts["exact_duplicates"])],
        )
        raise SpeechError(
            f"legislature {legislature}: {counts['exact_duplicates']} of {frame.height} "
            f"speech rows repeat another row exactly (more than {MAX_SHARE:.0%})"
        )
    order = ["deputy_id", "dt_start", "event_id", "phase", "speech_type", "keywords", "summary"]
    return unique.sort(order), counts


def check_mismatches(results: dict[int, DeputyResult], legislature: int) -> int:
    """Deputies whose speech count differs from the stated total; stops above MAX_SHARE."""
    bad = sum(1 for r in results.values() if r.mismatch)
    if results and bad / len(results) > MAX_SHARE:
        write_profile(
            "camara_speeches_count",
            [("all", "ok", len(results) - bad), ("all", "inconsistent", bad)],
        )
        raise SpeechError(
            f"legislature {legislature}: {bad} of {len(results)} deputies' speeches differ "
            f"from the count the server states, after a second try (more than {MAX_SHARE:.0%})"
        )
    return bad


def deputy_table(deputies: list[int], speeches: pl.DataFrame, legislature: int) -> pl.DataFrame:
    """One row per listed deputy, with the number of speeches kept (0 included)."""
    n = dict(speeches.group_by("deputy_id").len().iter_rows())
    rows = [
        {"deputy_id": d, "legislature": legislature, "speeches": int(n.get(d, 0))}
        for d in sorted(deputies)
    ]
    return pl.DataFrame(rows, schema=DEPUTY_SCHEMA)


def notes(
    legislature: int,
    first: str,
    last: str,
    listed: int,
    deps: pl.DataFrame,
    speeches: pl.DataFrame,
    counts: Counter[str],
    mismatched: int,
    minutes: float,
) -> str:
    by_year = speeches.group_by("year").len().sort("year")
    years = ",".join(f"{y}:{n}" for y, n in by_year.iter_rows())
    parts = [
        f"legislature={legislature}",
        f"window={first}..{last}",
        f"deputy_rows_listed={listed}",
        f"deputies={deps.height}",
        f"deputies_with_zero_speeches={deps.filter(pl.col('speeches') == 0).height}",
        f"speeches={speeches.height}",
        f"speeches_per_year={years or 'none'}",
        f"empty_keywords={speeches.filter(pl.col('keywords') == '').height}",
        f"empty_summary={speeches.filter(pl.col('summary') == '').height}",
        f"bad_date_dropped={counts['bad_date']}",
        f"outside_window_dropped={counts['outside_window']}",
        f"exact_duplicates_dropped={counts['exact_duplicates']}",
        f"deputies_count_mismatch={mismatched}",
        f"minutes={minutes:.1f}",
    ]
    return "; ".join(parts)


# --- The run ------------------------------------------------------------------------------


def acquire_legislature(
    store: Store,
    client: Client,
    entry: dict[str, Any],
    legislature: int,
    today: date,
    tmp_dir: Path,
    code_commit: str,
    *,
    clock: Callable[[], float] = time.monotonic,
) -> dict[str, Any]:
    """Run one legislature's acquire. Returns the manifest; uploads only when `created`.

    A legislature whose folder already holds a manifest is not fetched again (`unchanged`).
    """
    first, last = window(entry, legislature)
    root = f"{entry['gcs']}leg{legislature}/"
    old = latest_manifest(store, root)
    if old is not None:
        return build_manifest(
            dataset=target(legislature),
            stage="acquire",
            status="unchanged",
            gcs_prefix=old["gcs_prefix"],
            files=old["files"],
            sources=old.get("sources", []),
            notes=old.get("notes", ""),
            code_commit=code_commit,
        )

    started = clock()
    api = str(entry[ENTRY]["api"])
    deputies, listed = deputy_ids(client, api, legislature)
    minimum = int(entry[ENTRY]["min_deputies"])
    if len(deputies) < minimum:
        raise SpeechError(
            f"legislature {legislature}: {len(deputies)} deputies listed, "
            f"expected at least {minimum}"
        )
    results = fetch_all(client, api, deputies, legislature, first, last, clock=clock)
    mismatched = check_mismatches(results, legislature)
    rows = [r for d in sorted(results) for r in results[d].rows]
    speeches, counts = speech_table(rows, legislature, first, last)
    deps = deputy_table(deputies, speeches, legislature)

    tmp_dir.mkdir(parents=True, exist_ok=True)
    local = []
    for name, frame in ((SPEECHES, speeches), (DEPUTIES, deps)):
        dest = tmp_dir / name
        frame.write_parquet(dest)
        local.append(dest)

    prefix = f"{root}{today.isoformat()}/"
    n = 2
    while store.list(prefix):
        prefix = f"{root}{today.isoformat()}-{n}/"
        n += 1
    files = []
    for dest in local:
        store.create(prefix + dest.name, dest)
        files.append(
            {"path": prefix + dest.name, "sha256": sha256_file(dest), "bytes": dest.stat().st_size}
        )
    source = {
        "url": api,
        "endpoints": ["deputados?idLegislatura=<n>", "deputados/{id}/discursos"],
        "legislature": legislature,
        "window": [first, last],
    }
    return build_manifest(
        dataset=target(legislature),
        stage="acquire",
        status="created",
        gcs_prefix=prefix,
        files=files,
        sources=[source],
        notes=notes(
            legislature,
            first,
            last,
            listed,
            deps,
            speeches,
            counts,
            mismatched,
            (clock() - started) / 60,
        ),
        code_commit=code_commit,
    )


def run(legislature: int) -> None:
    """Entry point for `pipeline/acquire/camara_speeches_<n>.py`. Contract: pipeline/README.md."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest-out", required=True, type=Path)
    args = parser.parse_args()
    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    try:
        with tempfile.TemporaryDirectory() as tmp:
            manifest = acquire_legislature(
                store,
                UrllibClient(),
                dataset(ENTRY),
                legislature,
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
    except SpeechError as err:
        raise SystemExit(f"acquire failed: {err}") from err
    print(json.dumps({"status": manifest["status"], "gcs_prefix": manifest["gcs_prefix"]}))
