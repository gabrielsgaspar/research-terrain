"""CNES establishment acquire (idea 0021) on synthetic DBF and .dbc files.

Every file here is built in the test. The owner document column holds made-up
11-digit strings built here, to check that it never reaches the output.
"""

import ftplib
import gzip
import json
import struct
from collections import Counter
from datetime import date
from pathlib import Path

import pytest

from terrain import cnes
from terrain.catalog import dataset
from terrain.manifest import validate_manifest
from terrain.storage import MemoryStore

REPO = Path(__file__).resolve().parents[1]

ENTRY = {
    "name": "datasus_cnes_st",
    "gcs": "data/raw/datasus/cnes_st/",
    "cnes": {
        "host": "ftp.example.test",
        "directory": "/ST/",
        "prefix": "ST",
        "month": 12,
        "blocks": [[2023, 2024], [2025, 2025]],
        "states": ["AC", "RR"],
    },
}
TODAY = date(2026, 12, 3)
# Fields of the synthetic files: the kept ones, an owner document and filler.
FIELDS_OLD = [
    ("CNES", 7),
    ("CODUFMUN", 6),
    ("CPF_CNPJ", 14),
    ("VINC_SUS", 1),
    ("TPGESTAO", 1),
    ("TP_UNID", 2),
    ("COMPETEN", 6),
]
# 2024 files move COMPETEN after other fields.
FIELDS_NEW = [
    ("CNES", 7),
    ("CODUFMUN", 6),
    ("VINC_SUS", 1),
    ("TPGESTAO", 1),
    ("TP_UNID", 2),
    ("CPF_CNPJ", 14),
    ("NAT_JUR", 4),
    ("COMPETEN", 6),
]


def fake_doc(i: int) -> str:
    return f"{90000000000 + i:011d}"


def dbf_bytes(
    fields: list[tuple[str, int]],
    records: list[dict[str, str]],
    *,
    terminator: int = 0x0D,
    padding: int = 0,
    deleted: frozenset[int] = frozenset(),
) -> bytes:
    """A dBASE III file. With terminator 0x00 and padding, like DATASUS's 2024 files."""
    record_len = 1 + sum(w for _, w in fields)
    header_len = 32 + 32 * len(fields) + 1 + padding
    head = bytearray(32)
    head[0] = 3
    head[4:12] = struct.pack("<IHH", len(records), header_len, record_len)
    for name, width in fields:
        d = bytearray(32)
        d[: len(name)] = name.encode("ascii")
        d[11] = ord("C")
        d[16] = width
        head += d
    head.append(terminator)
    head += b"\0" * padding
    body = bytearray()
    for i, rec in enumerate(records):
        body += b"*" if i in deleted else b" "
        for name, width in fields:
            body += rec.get(name, "").encode("latin-1").ljust(width)[:width]
    return bytes(head) + bytes(body) + b"\x1a"


def encode_dbc(dbf: bytes) -> bytes:
    """A .dbc: the DBF header, a 4-byte CRC (not checked), then a PKWare DCL stream.

    The stream has literals only: binary mode, dictionary 6, each byte a 0 bit
    and 8 bits; the end is a 1 bit, the 7-bit code of length symbol 15 (all
    zeros) and 8 one bits (length 519). Bits are packed from the low end.
    """
    header_len = struct.unpack("<H", dbf[8:10])[0]
    bits: list[int] = []
    for b in dbf[header_len:]:
        bits.append(0)
        bits.extend((b >> i) & 1 for i in range(8))
    bits += [1] + [0] * 7 + [1] * 8
    out = bytearray([0, 6])
    for i in range(0, len(bits), 8):
        out.append(sum(bit << j for j, bit in enumerate(bits[i : i + 8])))
    return dbf[:header_len] + b"\0\0\0\0" + bytes(out)


def records(uf: str, year: int, n: int, *, n_samu: int = 0, start: int = 0) -> list[dict]:
    code = cnes.STATE_CODE[uf]
    return [
        {
            "CNES": f"{start + i:07d}",
            "CODUFMUN": f"{code}{(i % 3) * 10:04d}",
            "CPF_CNPJ": fake_doc(start + i),
            "VINC_SUS": "1",
            "TPGESTAO": "M",
            "TP_UNID": "42" if i < n_samu else "02",
            "COMPETEN": f"{year}12",
            "NAT_JUR": "1244",
        }
        for i in range(n)
    ]


def dbc_for(uf: str, year: int, recs: list[dict]) -> bytes:
    if year >= 2024:
        return encode_dbc(dbf_bytes(FIELDS_NEW, recs, terminator=0x00, padding=7))
    return encode_dbc(dbf_bytes(FIELDS_OLD, recs))


class FakeSource:
    def __init__(self, files: dict[str, bytes], sizes: dict[str, int] | None = None) -> None:
        self.files = files
        self.sizes = sizes or {}
        self.fetched: list[str] = []

    def names(self) -> list[str]:
        return [*self.files, "STAC2411.dbc"]

    def size(self, name: str) -> int:
        return self.sizes.get(name, len(self.files[name]))

    def modified(self, name: str) -> str:
        return "20250117140454"

    def fetch(self, name: str, dest: Path) -> None:
        self.fetched.append(name)
        dest.write_bytes(self.files[name])


def all_files(samu: dict[tuple[str, int], int] | None = None) -> dict[str, bytes]:
    samu = samu or {}
    out = {}
    for k, (uf, year) in enumerate([("AC", 2023), ("RR", 2023), ("AC", 2024), ("RR", 2024)]):
        recs = records(uf, year, 5, n_samu=samu.get((uf, year), 0), start=100 * k)
        out[cnes.file_name("ST", uf, year, 12)] = dbc_for(uf, year, recs)
    return out


def run(store: MemoryStore, source: FakeSource, tmp_path: Path) -> dict:
    return cnes.acquire(
        store, lambda: source, ENTRY, 2023, TODAY, tmp_path / "work", "abc", workers=2
    )


def read_csv(store: MemoryStore, path: str) -> list[list[str]]:
    text = gzip.decompress(store.read_bytes(path)).decode("utf-8")
    return [line.split(",") for line in text.splitlines()]


# --- DBF and DBC ------------------------------------------------------------------


def test_read_dbf_finds_columns_by_name_and_skips_deleted():
    recs = records("AC", 2008, 4, n_samu=1)
    rows = list(cnes.read_dbf(dbf_bytes(FIELDS_OLD, recs, deleted=frozenset({2})), "x"))
    assert len(rows) == 3
    assert rows[0] == ("0000000", "120000", "42", "200812", "1", "M")
    assert [r[0] for r in rows] == ["0000000", "0000001", "0000003"]


def test_read_dbf_accepts_a_zero_terminator_and_a_padded_header():
    recs = records("AC", 2024, 3)
    data = dbf_bytes(FIELDS_NEW, recs, terminator=0x00, padding=11)
    rows = list(cnes.read_dbf(data, "x"))
    assert [r[3] for r in rows] == ["202412"] * 3
    assert [r[2] for r in rows] == ["02"] * 3


def test_read_dbf_refuses_a_missing_column():
    fields = [f for f in FIELDS_OLD if f[0] != "TP_UNID"]
    with pytest.raises(cnes.CnesError, match="no column TP_UNID"):
        list(cnes.read_dbf(dbf_bytes(fields, records("AC", 2008, 2)), "x"))


def test_read_dbf_refuses_widths_that_do_not_add_up():
    data = bytearray(dbf_bytes(FIELDS_OLD, records("AC", 2008, 2)))
    data[10:12] = struct.pack("<H", 99)
    with pytest.raises(cnes.CnesError, match="field widths"):
        list(cnes.read_dbf(bytes(data), "x"))


def test_read_dbf_refuses_a_cut_file():
    data = dbf_bytes(FIELDS_OLD, records("AC", 2008, 3))
    with pytest.raises(cnes.CnesError, match="shorter"):
        list(cnes.read_dbf(data[:-40], "x"))


def test_dbc_round_trip():
    dbf = dbf_bytes(FIELDS_OLD, records("RR", 2008, 6, n_samu=2))
    assert cnes.decode_dbc(encode_dbc(dbf), "x") == dbf


def test_decode_dbc_refuses_garbage():
    with pytest.raises(cnes.CnesError, match="cannot decompress"):
        cnes.decode_dbc(b"not a dbc file at all", "x")


# --- The real catalog ----------------------------------------------------------


def test_real_catalog_lists_540_december_files_in_four_blocks():
    entry = dataset("datasus_cnes_st")
    blocks = [tuple(b) for b in entry["cnes"]["blocks"]]
    assert blocks == [(2005, 2009), (2010, 2014), (2015, 2019), (2020, 2024)]
    files = [f for first, last in blocks for f in cnes.wanted(entry, first, last)]
    assert len(files) == 540
    assert len({name for _, _, name in files}) == 540
    assert files[0] == (2005, "AC", "STAC0512.dbc")
    assert files[-1] == (2024, "TO", "STTO2412.dbc")
    assert entry["cnes"]["host"] == "ftp.datasus.gov.br"


def test_each_block_has_its_acquire_script():
    entry = dataset("datasus_cnes_st")
    for first, last in entry["cnes"]["blocks"]:
        script = REPO / "pipeline" / "acquire" / f"{cnes.target(first, last)}.py"
        assert f"run({first})" in script.read_text(encoding="utf-8")


def test_a_year_that_starts_no_block_is_refused():
    with pytest.raises(cnes.CnesError, match="no block starts in 2024"):
        cnes.block_of(ENTRY, 2024)


def test_unknown_state_is_refused():
    entry = {**ENTRY, "cnes": {**ENTRY["cnes"], "states": ["AC", "XX"]}}
    with pytest.raises(cnes.CnesError, match="unknown states"):
        cnes.wanted(entry, 2023, 2024)


# --- The acquire -------------------------------------------------------------------


def test_acquire_writes_a_csv_per_year_and_the_source_files(tmp_path):
    store = MemoryStore()
    files = all_files({("AC", 2023): 1, ("AC", 2024): 2, ("RR", 2024): 1})
    m = run(store, FakeSource(files), tmp_path)
    assert m["status"] == "created"
    assert validate_manifest(m, stage="acquire", dataset="datasus_cnes_st_2023_2024") == []
    prefix = "data/raw/datasus/cnes_st/2023-2024/2026-12-03/"
    assert m["gcs_prefix"] == prefix
    names = sorted(f["path"].rsplit("/", 1)[1] for f in m["files"])
    assert names == ["cnes_st_202312.csv.gz", "cnes_st_202412.csv.gz", "source_files.json"]
    rows = read_csv(store, prefix + "cnes_st_202412.csv.gz")
    assert rows[0] == list(cnes.COLUMNS)
    assert len(rows) == 11
    assert Counter(r[3] for r in rows[1:])["42"] == 3
    assert {r[0] for r in rows[1:]} == {"AC", "RR"}
    assert "2023: rows=10 type42=1 municipality_codes=6" in m["notes"]
    assert "2024: rows=10 type42=3 municipality_codes=6" in m["notes"]
    listed = json.loads(store.read_bytes(prefix + "source_files.json"))
    assert [r["name"] for r in listed] == list(files)
    assert all(r["rows"] == 5 for r in listed)
    assert m["sources"][0]["files"] == 4
    assert m["sources"][0]["bytes"] == sum(len(b) for b in files.values())


def test_no_owner_document_reaches_the_bucket(tmp_path):
    store = MemoryStore()
    run(store, FakeSource(all_files()), tmp_path)
    blob = b"".join(
        gzip.decompress(store.read_bytes(p)) if p.endswith(".gz") else store.read_bytes(p)
        for p in store.list("data/raw/")
    )
    for i in range(400):
        assert fake_doc(i).encode() not in blob
    assert not list((tmp_path / "work").glob("*.dbc"))


def test_rerun_is_unchanged_and_downloads_nothing(tmp_path):
    store = MemoryStore()
    m = run(store, FakeSource(all_files()), tmp_path)
    store.create(m["gcs_prefix"] + "_MANIFEST.json", json.dumps(m).encode())
    again = FakeSource(all_files())
    m2 = run(store, again, tmp_path)
    assert m2["status"] == "unchanged"
    assert m2["gcs_prefix"] == m["gcs_prefix"]
    assert again.fetched == []


def test_a_code_change_gives_a_new_acquire(tmp_path, monkeypatch):
    store = MemoryStore()
    m = run(store, FakeSource(all_files()), tmp_path)
    store.create(m["gcs_prefix"] + "_MANIFEST.json", json.dumps(m).encode())
    monkeypatch.setattr(cnes, "code_sha256", lambda: "0" * 64)
    m2 = run(store, FakeSource(all_files()), tmp_path)
    assert m2["status"] == "created"
    assert m2["gcs_prefix"] == "data/raw/datasus/cnes_st/2023-2024/2026-12-03-2/"


def test_output_is_deterministic(tmp_path):
    a, b = MemoryStore(), MemoryStore()
    ma = run(a, FakeSource(all_files()), tmp_path / "a")
    mb = run(b, FakeSource(all_files()), tmp_path / "b")
    assert [f["sha256"] for f in ma["files"]] == [f["sha256"] for f in mb["files"]]


def test_a_missing_file_stops_before_any_upload(tmp_path):
    store = MemoryStore()
    files = all_files()
    del files["STRR2412.dbc"]
    with pytest.raises(cnes.CnesError, match="not on the server.*STRR2412"):
        run(store, FakeSource(files), tmp_path)
    assert store.list("data/") == []


def test_a_short_download_stops(tmp_path):
    store = MemoryStore()
    files = all_files()
    source = FakeSource(files, sizes={"STAC2412.dbc": len(files["STAC2412.dbc"]) + 1})
    with pytest.raises(cnes.CnesError, match="STAC2412.dbc: got"):
        run(store, source, tmp_path)
    assert store.list("data/") == []


def test_an_empty_file_stops(tmp_path):
    store = MemoryStore()
    files = all_files()
    files["STRR2312.dbc"] = encode_dbc(dbf_bytes(FIELDS_OLD, []))
    with pytest.raises(cnes.CnesError, match="STRR2312.dbc: no records"):
        run(store, FakeSource(files), tmp_path)


def _with_wrong_state(n_wrong: int, n: int) -> dict[str, bytes]:
    files = all_files()
    recs = records("AC", 2023, n)
    for r in recs[:n_wrong]:
        r["CODUFMUN"] = "140010"  # a Roraima code in the Acre file
    files["STAC2312.dbc"] = dbc_for("AC", 2023, recs)
    return files


def test_more_than_one_percent_in_the_wrong_state_stops_with_a_profile(tmp_path, monkeypatch):
    out = tmp_path / "profile.json"
    monkeypatch.setenv("TERRAIN_PROFILE_OUT", str(out))
    store = MemoryStore()
    with pytest.raises(cnes.CnesError, match="2023: 2 of 105 rows fail the state check"):
        run(store, FakeSource(_with_wrong_state(2, 100)), tmp_path)
    profile = json.loads(out.read_text(encoding="utf-8"))
    assert profile["check"] == "cnes_state"
    assert ["2023", "inconsistent", 2] in profile["counts"]
    assert store.list("data/") == []


def test_one_percent_in_the_wrong_state_passes(tmp_path):
    m = run(MemoryStore(), FakeSource(_with_wrong_state(1, 100)), tmp_path)
    assert m["status"] == "created"


def test_wrong_month_stops(tmp_path):
    files = all_files()
    recs = records("RR", 2024, 5)
    recs[0]["COMPETEN"] = "202411"
    files["STRR2412.dbc"] = dbc_for("RR", 2024, recs)
    with pytest.raises(cnes.CnesError, match="2024: 1 of 10 rows fail the month check"):
        run(MemoryStore(), FakeSource(files), tmp_path)


# --- FTP reconnects -------------------------------------------------------------------


class FlakyFTP:
    """Stands in for ftplib.FTP: the first connection drops on RETR."""

    made = 0
    rests: list = []

    def __init__(self, host, timeout, encoding):
        FlakyFTP.made += 1
        self.n = FlakyFTP.made

    def login(self):
        return "230"

    def set_pasv(self, flag):
        pass

    def cwd(self, d):
        return "250"

    def voidcmd(self, cmd):
        return "213 20250117140454" if cmd.startswith("MDTM") else "200"

    def size(self, name):
        return 3

    def nlst(self):
        return ["STAC2412.dbc"]

    def retrbinary(self, cmd, callback, rest=None):
        FlakyFTP.rests.append(rest)
        if self.n == 1:
            callback(b"ab")
            raise EOFError
        callback(b"abc"[rest or 0 :])

    def close(self):
        pass


def test_ftp_source_reconnects_after_a_dropped_link(tmp_path, monkeypatch):
    FlakyFTP.made = 0
    FlakyFTP.rests = []
    monkeypatch.setattr(ftplib, "FTP", FlakyFTP)
    src = cnes.FtpSource("ftp.example.test", "/ST/")
    dest = tmp_path / "f.dbc"
    src.fetch("STAC2412.dbc", dest)
    assert dest.read_bytes() == b"abc"
    assert FlakyFTP.made == 2
    assert FlakyFTP.rests == [None, 2]
    assert src.modified("STAC2412.dbc") == "20250117140454"
    assert src.size("STAC2412.dbc") == 3


def test_ftp_source_gives_up_after_max_failures(tmp_path, monkeypatch):
    class Dead(FlakyFTP):
        def retrbinary(self, cmd, callback, rest=None):
            raise OSError("reset")

    monkeypatch.setattr(ftplib, "FTP", Dead)
    with pytest.raises(cnes.CnesError, match="failed 9 times"):
        cnes.FtpSource("h", "/").fetch("x.dbc", tmp_path / "x")


# --- Parallel downloads ------------------------------------------------------------


def test_downloads_use_one_source_per_worker(tmp_path):
    files = all_files()
    made: list[FakeSource] = []

    def make() -> FakeSource:
        made.append(FakeSource(files))
        return made[-1]

    sizes = {n: len(b) for n, b in files.items()}
    cnes.download_all(make, list(files), sizes, tmp_path, workers=3)
    assert 1 <= len(made) <= 3
    assert sorted(n for src in made for n in src.fetched) == sorted(files)
    assert all((tmp_path / n).read_bytes() == b for n, b in files.items())


def test_a_wrong_size_in_a_worker_stops(tmp_path):
    files = all_files()
    sizes = {n: len(b) for n, b in files.items()}
    sizes["STRR2412.dbc"] += 5
    with pytest.raises(cnes.CnesError, match="STRR2412.dbc: got"):
        cnes.download_all(lambda: FakeSource(files), list(files), sizes, tmp_path, workers=2)
