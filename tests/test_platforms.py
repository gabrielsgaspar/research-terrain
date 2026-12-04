"""Tests for the platforms acquire (terrain.platforms). PDFs and zips are built in memory."""

from __future__ import annotations

import hashlib
import io
import json
import time
import zipfile
from contextlib import contextmanager
from datetime import date

import polars as pl
import pypdf
import pytest

from terrain import platforms
from terrain.catalog import REPO, dataset
from terrain.http import Headers
from terrain.manifest import validate_manifest
from terrain.storage import MemoryStore

ZIP_TIME = (2024, 1, 1, 0, 0, 0)
URL = "https://example.test/proposta_governo_<year>_<uf>.zip"
ENTRY = {
    "name": "tse_platforms",
    "gcs": "data/raw/tse/platforms/",
    "platforms": {
        "url": URL,
        "years": [2020, 2024],
        "blocks": {"a": ["AC", "RR"], "b": ["SP"]},
        "min_pdfs": 3,
    },
}


def make_pdf(pages: list[str]) -> bytes:
    """A minimal PDF with one Helvetica text line per line of each page's text."""
    n = len(pages)
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(n))
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {n} >>".encode(),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ]
    for i, text in enumerate(pages):
        ops = ["BT", "/F1 12 Tf", "14 TL", "72 720 Td"]
        for line in text.split("\n"):
            esc = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            ops.append(f"({esc}) Tj T*")
        ops.append("ET")
        stream = "\n".join(ops).encode("cp1252")
        objs.append(
            (
                "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                f"/Resources << /Font << /F1 3 0 R >> >> /Contents {5 + 2 * i} 0 R >>"
            ).encode()
        )
        objs.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for k, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{k} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


def encrypted_pdf() -> bytes:
    writer = pypdf.PdfWriter(clone_from=io.BytesIO(make_pdf(["Segredo"])))
    writer.encrypt(user_password="senha", owner_password="dono", algorithm="RC4-128")
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


LONG = "Construir galerias de drenagem no bairro Centro e ampliar a Defesa Civil."


def zip_of(members: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in members.items():
            zf.writestr(zipfile.ZipInfo(name, date_time=ZIP_TIME), data)
    return buf.getvalue()


def ac_zip() -> bytes:
    return zip_of(
        {
            "AC/": b"",
            "AC/2024AC10001885334_01.pdf": make_pdf([LONG, "Saúde para todos; educação."]),
            "AC/2024AC10001885334_02.pdf": make_pdf(["Segunda parte do plano de governo."]),
            "AC/2024AC10001907913_01.PDF": make_pdf([""]),  # a scan: no text
            "AC/2024AC10001907915_01.pdf": b"%PDF-1.4 not really a pdf",
            "AC/leia-me.txt": b"x",
        }
    )


def rr_zip() -> bytes:
    return zip_of({f"2024RR2000000000{i}_01.pdf": make_pdf([LONG]) for i in range(1, 7)})


# --- one PDF --------------------------------------------------------------------------


def test_extract_pdf_reads_every_page_joined_by_a_form_feed():
    got = platforms.extract_pdf(make_pdf([LONG, "Saúde; educação."]))
    assert (got.status, got.pages, got.pages_read, got.pages_failed) == ("ok", 2, 2, 0)
    first, second = got.text.split(platforms.PAGE_BREAK)
    assert "drenagem" in first and "Defesa Civil" in first
    assert "Saúde" in second and "educação" in second


def test_extract_pdf_caps_the_pages_read():
    got = platforms.extract_pdf(make_pdf(["um", "dois", "três"]), max_pages=2)
    assert (got.pages, got.pages_read) == (3, 2)
    assert "três" not in got.text


def test_extract_pdf_flags_unreadable_and_encrypted():
    assert platforms.extract_pdf(b"not a pdf at all").status == "unreadable"
    got = platforms.extract_pdf(encrypted_pdf())
    assert (got.status, got.text) == ("encrypted", "")


def test_extract_with_timeout_stops_a_slow_pdf(monkeypatch):
    if not hasattr(platforms.signal, "SIGALRM"):
        pytest.skip("no SIGALRM on this platform")

    def slow(data, max_pages):
        time.sleep(5)

    monkeypatch.setattr(platforms, "extract_pdf", slow)
    started = time.monotonic()
    got = platforms.extract_with_timeout(b"", timeout=0.2)
    assert got.status == "timeout" and time.monotonic() - started < 3


def test_clean_removes_nul_and_lone_surrogates():
    assert platforms._clean("a\x00b\ud800c") == "ab?c"


# --- one state ------------------------------------------------------------------------


def test_read_state_rows_and_counts(tmp_path):
    path = tmp_path / "ac.zip"
    path.write_bytes(ac_zip())
    table, counts = platforms.read_state(path, 2024, "AC")
    assert table.columns == list(platforms.SCHEMA)
    assert table["member"].to_list() == sorted(table["member"].to_list())
    assert table["sq_candidato"].to_list() == [
        "10001885334",
        "10001885334",
        "10001907913",
        "10001907915",
    ]
    assert table["part"].to_list() == [1, 2, 1, 1]
    assert table["status"].to_list() == ["ok", "ok", "ok", "unreadable"]
    assert counts["pdfs"] == 4 and counts["other_txt"] == 1
    assert counts["ok"] == 3 and counts["unreadable"] == 1
    assert counts["text_dense"] == 0  # synthetic pages are short
    data = zipfile.ZipFile(path).read("AC/2024AC10001885334_01.pdf")
    assert table["pdf_sha256"][0] == hashlib.sha256(data).hexdigest()
    assert table["pdf_bytes"][0] == len(data)
    scan = table.filter(pl.col("sq_candidato") == "10001907913")
    assert scan["chars"][0] == 0 and scan["pages"][0] == 1


def test_read_state_reads_2020_names_without_a_part_as_part_1(tmp_path):
    # 2020 zips: "AC/2020AC<SQ>.pdf", one file per candidacy (seen 2026-12-03)
    path = tmp_path / "ac2020.zip"
    members = {
        "AC/2020AC10000647281.pdf": make_pdf([LONG]),
        "AC/2020AC10000985521.PDF": make_pdf(["Outro plano."]),
        "LEIAME.pdf": make_pdf(["Leia-me"]),  # no state or candidacy in the name
    }
    path.write_bytes(zip_of(members))
    table, counts = platforms.read_state(path, 2020, "AC")
    assert table["sq_candidato"].to_list() == ["10000647281", "10000985521"]
    assert table["part"].to_list() == [1, 1]
    assert counts["pdfs"] == 2 and counts["other_pdf"] == 1
    assert counts["name_other_state"] == 0 and counts["duplicate_sq_part"] == 0


def test_read_state_counts_names_of_another_state(tmp_path):
    path = tmp_path / "x.zip"
    path.write_bytes(zip_of({"2024RR20000000001_01.pdf": make_pdf([LONG])}))
    _, counts = platforms.read_state(path, 2024, "AC")
    assert counts["name_other_state"] == 1


def test_read_state_with_a_pool_equals_one_process(tmp_path):
    path = tmp_path / "ac.zip"
    path.write_bytes(ac_zip())
    one, _ = platforms.read_state(path, 2024, "AC", workers=1)
    pool, _ = platforms.read_state(path, 2024, "AC", workers=2)
    assert one.equals(pool)


def test_read_state_refuses_a_broken_zip(tmp_path):
    path = tmp_path / "bad.zip"
    path.write_bytes(b"PK not a zip")
    with pytest.raises(platforms.PlatformsError, match="bad.zip"):
        platforms.read_state(path, 2024, "AC")


# --- the year -------------------------------------------------------------------------


class FakeFetcher:
    """Serves one body per URL from memory. Never touches the network."""

    def __init__(self, bodies: dict[str, bytes], etag: str = '"e1"') -> None:
        self.bodies = bodies
        self.etag = etag
        self.gets = 0

    def head(self, url: str) -> Headers:
        return Headers("Mon, 01 Jan 2024 00:00:00 GMT", self.etag, len(self.bodies[url]))

    @contextmanager
    def get(self, url: str):
        self.gets += 1
        yield self.head(url), io.BytesIO(self.bodies[url])

    @contextmanager
    def get_from(self, url: str, offset: int):
        body = self.bodies[url]
        yield (
            206,
            f"bytes {offset}-{len(body) - 1}/{len(body)}",
            self.head(url),
            io.BytesIO(body[offset:]),
        )

    def json(self, url: str):
        raise AssertionError("not used")

    def read(self, url: str, limit: int) -> bytes:
        raise AssertionError("not used")


def bodies() -> dict[str, bytes]:
    url = URL.replace("<year>", "2024")
    return {url.replace("<uf>", "AC"): ac_zip(), url.replace("<uf>", "RR"): rr_zip()}


def acquire(store, fetcher, tmp_path, entry=ENTRY, today=date(2026, 12, 3)):
    return platforms.acquire_block(
        store, fetcher, entry, 2024, "a", today, tmp_path / "dl", "abc123"
    )


def test_acquire_writes_one_file_per_state_and_the_zip_list(tmp_path):
    store = MemoryStore()
    m = acquire(store, FakeFetcher(bodies()), tmp_path)
    assert m["status"] == "created" and m["dataset"] == "tse_platforms_2024_a"
    assert m["gcs_prefix"] == "data/raw/tse/platforms/2024/a/2026-12-03/"
    assert validate_manifest(m, stage="acquire", dataset="tse_platforms_2024_a") == []
    assert "year=2024, block=a, states=AC,RR" in m["notes"]
    names = [f["path"].rsplit("/", 1)[-1] for f in m["files"]]
    assert names == ["platforms_2024_AC.parquet", "platforms_2024_RR.parquet", "zips.json"]
    for f in m["files"]:
        assert hashlib.sha256(store.read_bytes(f["path"])).hexdigest() == f["sha256"]
    ac = pl.read_parquet(io.BytesIO(store.read_bytes(m["files"][0]["path"])))
    assert ac.height == 4 and ac["year"].unique().to_list() == [2024]
    zips = json.loads(store.read_bytes(m["files"][2]["path"]))
    assert sorted(zips) == ["AC", "RR"]
    assert zips["AC"]["sha256"] == hashlib.sha256(ac_zip()).hexdigest()
    assert "all: pdfs=10" in m["notes"] and "unreadable=1" in m["notes"]
    assert f"extractor=pypdf=={pypdf.__version__}" in m["notes"]
    assert [s["extractor"] for s in m["sources"]] == [f"pypdf=={pypdf.__version__}"] * 2
    assert not list((tmp_path / "dl").glob("*.zip"))  # the zips are deleted


def test_acquire_notes_hold_no_text(tmp_path):
    m = acquire(MemoryStore(), FakeFetcher(bodies()), tmp_path)
    for word in ("drenagem", "Defesa", "Saúde", "Segunda"):
        assert word not in m["notes"]


def test_acquire_is_deterministic(tmp_path):
    m1 = acquire(MemoryStore(), FakeFetcher(bodies()), tmp_path / "a")
    m2 = acquire(MemoryStore(), FakeFetcher(bodies()), tmp_path / "b")
    assert [f["sha256"] for f in m1["files"]] == [f["sha256"] for f in m2["files"]]


def test_second_run_unchanged_then_new_code_reacquires(tmp_path, monkeypatch):
    store = MemoryStore()
    m = acquire(store, FakeFetcher(bodies()), tmp_path / "a")
    store.create(m["gcs_prefix"] + "_MANIFEST.json", json.dumps(m).encode())
    fetcher = FakeFetcher(bodies())
    again = acquire(store, fetcher, tmp_path / "b")
    assert again["status"] == "unchanged" and fetcher.gets == 0
    monkeypatch.setattr(platforms, "rule_sha256", lambda: "0" * 64)
    third = acquire(store, FakeFetcher(bodies()), tmp_path / "c")
    assert third["status"] == "created"
    assert third["gcs_prefix"] == "data/raw/tse/platforms/2024/a/2026-12-03-2/"


def test_acquire_stops_below_the_floor_and_uploads_nothing(tmp_path):
    store = MemoryStore()
    entry = {**ENTRY, "platforms": {**ENTRY["platforms"], "min_pdfs": 11}}
    with pytest.raises(platforms.PlatformsError, match="10 PDFs"):
        acquire(store, FakeFetcher(bodies()), tmp_path, entry=entry)
    assert store.list("data/") == []


def test_check_block_stops_on_a_state_without_pdfs_or_too_many_unreadable():
    ok = platforms.Counter({"pdfs": 10, "ok": 10})
    with pytest.raises(platforms.PlatformsError, match="2024 a: .*states with none: RR"):
        platforms.check_block(2024, "a", {"AC": ok, "RR": platforms.Counter()}, 1)
    bad = platforms.Counter({"pdfs": 10, "ok": 7, "unreadable": 2, "timeout": 1})
    with pytest.raises(platforms.PlatformsError, match="3 of 20 PDFs"):
        platforms.check_block(2024, "a", {"AC": ok, "RR": bad}, 1)
    platforms.check_block(2024, "a", {"AC": ok, "RR": ok}, 20)


def test_year_or_block_not_in_catalog_refused():
    with pytest.raises(platforms.PlatformsError, match="not one of the catalog's years"):
        platforms.state_urls(ENTRY, 2016, "a")
    with pytest.raises(platforms.PlatformsError, match="not one of the catalog's blocks"):
        platforms.state_urls(ENTRY, 2024, "z")
    assert [uf for uf, _ in platforms.state_urls(ENTRY, 2020, "b")] == ["SP"]


def test_blocks_refuse_a_state_twice_or_a_bad_name():
    def entry(spec):
        return {**ENTRY, "platforms": {**ENTRY["platforms"], "blocks": spec}}

    with pytest.raises(platforms.PlatformsError, match=r"two blocks \['AC'\]"):
        platforms.blocks(entry({"a": ["AC"], "b": ["AC", "RR"]}))
    with pytest.raises(platforms.PlatformsError, match=r"bad or empty blocks \['ab', 'c'\]"):
        platforms.blocks(entry({"ab": ["AC"], "c": []}))
    with pytest.raises(platforms.PlatformsError, match="no blocks"):
        platforms.blocks(entry({}))


def test_real_catalog_blocks_cover_the_26_states_and_one_script_per_target():
    entry = dataset("tse_platforms")
    years = [int(y) for y in entry["platforms"]["years"]]
    assert years == [2016, 2020, 2024]
    spec = platforms.blocks(entry)
    assert sorted(spec) == ["a", "b", "c", "d"]
    states = sorted(uf for ufs in spec.values() for uf in ufs)
    assert len(states) == 26 and len(set(states)) == 26 and "DF" not in states
    expected = set()
    for y in years:
        for b in spec:
            name = platforms.target(y, b)
            expected.add(f"{name}.py")
            source = (REPO / "pipeline" / "acquire" / f"{name}.py").read_text(encoding="utf-8")
            assert f'run({y}, "{b}")' in source and "from terrain.platforms import run" in source
            urls = platforms.state_urls(entry, y, b)
            assert urls[0][1].endswith(f"/proposta_governo_{y}_{spec[b][0]}.zip")
    found = {p.name for p in (REPO / "pipeline" / "acquire").glob("tse_platforms_*.py")}
    assert found == expected  # the whole-year scripts are gone
