"""The HTTP layer shared by every acquire script. Tests pass a fake `Fetcher` instead."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
import urllib.response
from collections.abc import Generator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass
from typing import Any, BinaryIO, Protocol, cast

from terrain.need import need

TIMEOUT = 120
# Some servers (the World Bank's, behind Cloudflare) refuse urllib's default agent with 403.
USER_AGENT = "research-terrain (+github.com/gabrielsgaspar/research-terrain)"


class HTTPStatusError(OSError):
    """A request was answered with an HTTP error status.

    An `OSError`, as urllib's own `HTTPError` is, so callers that retry on
    `OSError` (the download loop in `terrain.acquire`) still do.
    """

    def __init__(
        self, method: str, url: str, status: int, reason: str, *, retry_after: str = ""
    ) -> None:
        super().__init__(f"{method} {url}: HTTP {status} {reason}".rstrip())
        self.method = method
        self.url = url
        self.status = status
        self.reason = reason
        self.retry_after = retry_after  # the Retry-After header as sent, "" if none


@dataclass(frozen=True)
class Headers:
    last_modified: str
    etag: str
    content_length: int | None
    # The full size a `Content-Range: bytes a-b/<total>` header gives, if one was sent. Some
    # servers (Tesouro Transparente's CKAN) send it on a plain 200 and no Content-Length.
    range_total: int | None = None


_RANGE_TOTAL = re.compile(r"^bytes (?:\d+-\d+|\*)/(\d+)$")


def range_total(content_range: str | None) -> int | None:
    """The total of a `Content-Range` value (`bytes 0-99/1000` -> 1000); None otherwise."""
    found = _RANGE_TOTAL.match((content_range or "").strip())
    return int(found.group(1)) if found else None


class Fetcher(Protocol):
    def head(self, url: str) -> Headers: ...

    def get(self, url: str) -> AbstractContextManager[tuple[Headers, BinaryIO]]: ...

    def json(self, url: str) -> Any:
        """GET `url` and return the parsed JSON body."""
        ...

    def read(self, url: str, limit: int) -> bytes:
        """GET `url` and return at most `limit` bytes of its body (a record, never a data file)."""
        ...

    def get_from(
        self, url: str, offset: int
    ) -> AbstractContextManager[tuple[int, str, Headers, BinaryIO]]:
        """GET with `Range: bytes=<offset>-`; yields (status, Content-Range, headers, stream)."""
        ...


def _headers(resp: urllib.response.addinfourl) -> Headers:
    length = resp.headers.get("Content-Length")
    return Headers(
        last_modified=resp.headers.get("Last-Modified", ""),
        etag=resp.headers.get("ETag", ""),
        content_length=int(length) if length is not None else None,
        range_total=range_total(resp.headers.get("Content-Range")),
    )


def _request(url: str, method: str, **extra: str) -> urllib.request.Request:
    # identity: a compressed body would make Content-Length meaningless
    headers = {"Accept-Encoding": "identity", "User-Agent": USER_AGENT, **extra}
    return urllib.request.Request(url, method=method, headers=headers)


def _urlopen(request: urllib.request.Request) -> urllib.response.addinfourl:
    """Open `request`; an HTTP error status raises `HTTPStatusError` naming method and URL."""
    try:
        return urllib.request.urlopen(request, timeout=TIMEOUT)
    except urllib.error.HTTPError as err:
        retry_after = (err.headers.get("Retry-After") if err.headers else None) or ""
        err.close()
        method, url = request.get_method(), request.full_url
        raise HTTPStatusError(
            method, url, err.code, str(err.reason or ""), retry_after=retry_after
        ) from None


class UrllibFetcher:
    def head(self, url: str) -> Headers:
        with _urlopen(_request(url, "HEAD")) as resp:
            return _headers(resp)

    @contextmanager
    def get(self, url: str) -> Generator[tuple[Headers, BinaryIO], None, None]:
        with _urlopen(_request(url, "GET")) as resp:
            yield _headers(resp), cast(BinaryIO, resp)

    def json(self, url: str) -> Any:
        with _urlopen(_request(url, "GET")) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def read(self, url: str, limit: int) -> bytes:
        with _urlopen(_request(url, "GET")) as resp:
            return resp.read(limit)

    @contextmanager
    def get_from(
        self, url: str, offset: int
    ) -> Generator[tuple[int, str, Headers, BinaryIO], None, None]:
        with _urlopen(_request(url, "GET", Range=f"bytes={offset}-")) as resp:
            status = need(resp.status, "the HTTP status")
            span = resp.headers.get("Content-Range", "")
            yield status, span, _headers(resp), cast(BinaryIO, resp)
