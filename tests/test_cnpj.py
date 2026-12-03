"""Receita CNPJ religious-organization acquire (idea 0022) on synthetic zips.

Every file here is built in the test. CNPJ numbers, names, phones and e-mails are made up
here, to check that none of them reaches the bucket except the names the contract keeps.
"""

import gzip
import io
import zipfile
from contextlib import contextmanager
from datetime import date
from pathlib import Path

import pytest

from terrain import cnpj
from terrain.catalog import dataset
from terrain.manifest import validate_manifest, write_manifest
from terrain.storage import MemoryStore

REPO = Path(__file__).resolve().parents[1]
TODAY = date(2026, 12, 3)
SPEC = {
    "webdav": "https://share.example.test/public.php/webdav/",
    "share": "token",
    "folder": "Dados/CNPJ/",
    "empresas": 2,
    "estabelecimentos": 2,
    "municipios": "Municipios.zip",
    "min_organizations": 1,
    "min_establishments": 1,
}
ENTRY = {"name": "receita_cnpj_religious", "gcs": "data/raw/receita/cnpj_religious/", "cnpj": SPEC}


def line(fields: list[str]) -> str:
    return ";".join(f'"{f}"' for f in fields)


def company(basico: str, name: str, natureza: str) -> str:
    return line([basico, name, natureza, "16", "0,00", "05", ""])


def establishment(
    basico: str,
    ordem: str,
    *,
    cnae: str,
    secondary: str = "",
    fantasia: str = "",
    situacao: str = "02",
    phone: str = "55551234",
) -> str:
    fields = [basico, ordem, "77", "1" if ordem == "0001" else "2", fantasia, situacao,
              "20200101", "00", "", "", "20100105", cnae, secondary, "RUA", "DAS FLORES",
              "10", "", "CENTRO", "01000000", "SP", "7107", "11", phone, "", "", "", "",
              "pessoa@example.test", "", ""]  # fmt: skip
    assert len(fields) == 30
    return line(fields)


EMPRESAS = {
    "Empresas0.zip": [
        company("00000001", "IGREJA TESTE 123.456.789-01", "3220"),
        company("00000002", "FULANO DE TAL 98765432100", "2135"),
        company("00000003", "ASSOCIACAO BENEFICENTE", "3999"),
        company("00000004", "MERCADO", "2062"),
    ],
    "Empresas1.zip": [company("00000005", "MINISTERIO Y", "3220")],
}
ESTAB = {
    "Estabelecimentos0.zip": [
        establishment("00000001", "0001", cnae="9491000", fantasia="TEMPLO CENTRAL"),
        establishment("00000001", "0002", cnae="8800600", fantasia="FILIAL NORTE"),
        establishment(
            "00000002",
            "0001",
            cnae="4711302",
            secondary="9491000,1234567",
            fantasia="LOJA DO FULANO",
        ),  # fmt: skip
        establishment("00000003", "0001", cnae="9491000", fantasia="CASA DE ORACAO"),
        establishment("00000004", "0001", cnae="4711302", phone="9491000"),
    ],
    "Estabelecimentos1.zip": [
        establishment("00000005", "0001", cnae="9491000", situacao="08"),
    ],
}
MUNICIPIOS = [line(["7107", "SAO PAULO"]), line(["0001", "GUAJARA-MIRIM"])]
SECRETS = [b"00000001", b"0000000100", b"98765432100", b"FULANO", b"LOJA DO FULANO",
           b"pessoa@example", b"DAS FLORES", b"01000000", b"55551234", b"ASSOCIACAO",
           b"MERCADO", b"CASA DE ORACAO", b"123.456.789"]  # fmt: skip


def zip_bytes(lines: list[str], member: str = "K3241.K03200Y0.D61114.CSV") -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        info = zipfile.ZipInfo(member, date_time=(2026, 11, 15, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        zf.writestr(info, ("\n".join(lines) + "\n").encode("latin-1"))
    return buf.getvalue()


def month_files(**override: list[str]) -> dict[str, bytes]:
    files = {**EMPRESAS, **ESTAB, "Municipios.zip": MUNICIPIOS}
    files.update(override)
    return {name: zip_bytes(lines) for name, lines in files.items()}


class FakeSource:
    """Serves the months' files in 37-byte chunks. `short` names a file always cut by 10
    bytes; `drops` a file whose first `drops` reads stop half-way with an OSError."""

    def __init__(
        self, months: dict[str, dict[str, bytes]], short: str = "", drop: str = "", drops: int = 0
    ) -> None:
        self.months, self.short, self.fetched = months, short, []
        self.drop, self.drops = drop, drops

    def list(self, folder: str) -> dict[str, cnpj.Listed]:
        if folder == SPEC["folder"]:
            return {f"{m}/": cnpj.Listed(-1, "", "") for m in self.months} | {
                "cnpj.tar.gz": cnpj.Listed(10, "", "")
            }
        month = folder[len(SPEC["folder"]) :].rstrip("/")
        return {
            n: cnpj.Listed(len(b), "Mon, 16 Nov 2026 10:00:00 GMT", f"e-{n}")
            for n, b in self.months[month].items()
        }

    @contextmanager
    def stream(self, path: str):
        month, name = path[len(SPEC["folder"]) :].split("/")
        data = self.months[month][name]
        if name == self.short:
            data = data[:-10]
        self.fetched.append(name)
        cut = name == self.drop and self.fetched.count(name) <= self.drops

        def chunks():
            for i in range(0, len(data), 37):
                if cut and i > len(data) // 2:
                    raise OSError("connection reset")
                yield data[i : i + 37]

        yield chunks()


def run(tmp_path: Path, source: FakeSource, store: MemoryStore | None = None):
    store = store if store is not None else MemoryStore()
    manifest = cnpj.acquire(store, source, ENTRY, TODAY, tmp_path / "work", "abc")
    if manifest["status"] == "created":
        write_manifest(manifest, store, tmp_path / "manifest.json")
    return store, manifest


def read_gz_csv(store: MemoryStore, path: str) -> list[list[str]]:
    import csv

    text = gzip.decompress(store.read_bytes(path)).decode("utf-8")
    return list(csv.reader(io.StringIO(text)))


def test_keeps_natureza_3220_and_cnae_9491_establishments(tmp_path):
    store, m = run(tmp_path, FakeSource({"2026-11": month_files()}))
    assert m["status"] == "created"
    assert not validate_manifest(m, stage="acquire", dataset="receita_cnpj_religious")
    assert m["gcs_prefix"] == "data/raw/receita/cnpj_religious/2026-11/2026-12-03/"
    rows = read_gz_csv(store, m["gcs_prefix"] + cnpj.ESTABLISHMENTS_FILE)
    assert tuple(rows[0]) == cnpj.ESTABLISHMENT_COLUMNS
    body = [dict(zip(rows[0], r, strict=True)) for r in rows[1:]]
    assert len(body) == 5  # four of the 3220 or 9491 companies, not the market
    by_cnpj = {r["cnpj_sha256"]: r for r in body}
    first = by_cnpj[cnpj.sha("00000001000177")]
    assert first["natureza"] == "3220" and first["nome_fantasia"] == "TEMPLO CENTRAL"
    branch = by_cnpj[cnpj.sha("00000001000277")]
    assert branch["cnae_principal"] == "8800600" and branch["matriz_filial"] == "2"
    shop = by_cnpj[cnpj.sha("00000002000177")]
    assert shop["natureza"] == "2135" and shop["cnae_9491_secundaria"] == "1"
    assert shop["nome_fantasia"] == ""
    assoc = by_cnpj[cnpj.sha("00000003000177")]
    assert assoc["natureza"] == "3999" and assoc["nome_fantasia"] == ""
    closed = by_cnpj[cnpj.sha("00000005000177")]
    assert closed["situacao"] == "08" and closed["data_situacao"] == "20200101"
    assert {r["municipio_rf"] for r in body} == {"7107"} and {r["uf"] for r in body} == {"SP"}
    assert all(r["data_inicio"] == "20100105" for r in body)
    assert "by_rule=both:2,natureza_only:1,cnae_only:2" in m["notes"]


def test_keeps_the_legal_names_of_3220_companies_only_and_scrubs_long_numbers(tmp_path):
    store, m = run(tmp_path, FakeSource({"2026-11": month_files()}))
    rows = read_gz_csv(store, m["gcs_prefix"] + cnpj.ORGANIZATIONS_FILE)
    assert tuple(rows[0]) == cnpj.ORGANIZATION_COLUMNS
    names = sorted(r[3] for r in rows[1:])
    assert names == ["IGREJA TESTE #", "MINISTERIO Y"]
    assert "names_scrubbed=legal:1,trade:0" in m["notes"]


def test_no_cnpj_contact_or_other_name_reaches_the_bucket(tmp_path):
    store, m = run(tmp_path, FakeSource({"2026-11": month_files()}))
    for path in store.list(""):
        data = store.read_bytes(path)
        if path.endswith(".gz"):
            data = gzip.decompress(data)
        for secret in SECRETS:
            assert secret not in data, (path, secret)


def test_municipality_table_and_source_files_are_written(tmp_path):
    store, m = run(tmp_path, FakeSource({"2026-11": month_files()}))
    text = store.read_bytes(m["gcs_prefix"] + cnpj.MUNICIPIOS_FILE).decode("utf-8")
    assert text.splitlines() == ["municipio_rf,nome", "7107,SAO PAULO", "0001,GUAJARA-MIRIM"]
    assert sorted(p.rsplit("/", 1)[1] for p in store.list(m["gcs_prefix"])) == sorted(
        [
            cnpj.ESTABLISHMENTS_FILE,
            cnpj.ORGANIZATIONS_FILE,
            cnpj.MUNICIPIOS_FILE,
            cnpj.SOURCE_FILES,
            "_MANIFEST.json",
        ]
    )


def test_newest_complete_month_is_used(tmp_path):
    files = month_files()
    partial = {k: v for k, v in files.items() if k != "Estabelecimentos1.zip"}
    source = FakeSource({"2026-10": files, "2026-12": partial, "notes": files})
    _, m = run(tmp_path, source)
    assert m["sources"][0]["month"] == "2026-10"


def test_rerun_is_unchanged_and_downloads_nothing(tmp_path):
    source = FakeSource({"2026-11": month_files()})
    store, first = run(tmp_path / "a", source)
    source.fetched.clear()
    _, second = run(tmp_path / "b", source, store)
    assert second["status"] == "unchanged" and second["gcs_prefix"] == first["gcs_prefix"]
    assert source.fetched == []


def test_a_code_change_gives_a_new_acquire(tmp_path, monkeypatch):
    source = FakeSource({"2026-11": month_files()})
    store, first = run(tmp_path / "a", source)
    monkeypatch.setattr(cnpj, "code_sha256", lambda: "0" * 64)
    _, second = run(tmp_path / "b", source, store)
    assert second["status"] == "created" and second["gcs_prefix"] != first["gcs_prefix"]


def test_output_is_deterministic(tmp_path):
    _, a = run(tmp_path / "a", FakeSource({"2026-11": month_files()}))
    _, b = run(tmp_path / "b", FakeSource({"2026-11": month_files()}))
    assert [f["sha256"] for f in a["files"]] == [f["sha256"] for f in b["files"]]


def test_a_month_missing_a_file_is_refused(tmp_path):
    files = {k: v for k, v in month_files().items() if k != "Municipios.zip"}
    store = MemoryStore()
    with pytest.raises(cnpj.CnpjError, match="no month folder"):
        run(tmp_path, FakeSource({"2026-11": files}), store)
    assert store.list("") == []


def test_a_short_download_stops_before_any_upload(tmp_path):
    store = MemoryStore()
    with pytest.raises(cnpj.CnpjError):
        run(tmp_path, FakeSource({"2026-11": month_files()}, short="Estabelecimentos1.zip"), store)
    assert store.list("") == []


def test_a_corrupt_zip_stops(tmp_path):
    files = month_files()
    data = bytearray(files["Empresas1.zip"])
    data[60] ^= 0xFF  # inside the compressed member
    files["Empresas1.zip"] = bytes(data)
    store = MemoryStore()
    with pytest.raises(cnpj.CnpjError, match="Empresas1.zip"):
        run(tmp_path, FakeSource({"2026-11": files}), store)
    assert store.list("") == []


def test_more_than_one_percent_bad_lines_stops(tmp_path):
    broken = [*ESTAB["Estabelecimentos1.zip"], '"00000009";"0001";"9491000"']
    files = month_files(**{"Estabelecimentos1.zip": broken})
    store = MemoryStore()
    with pytest.raises(cnpj.CnpjError, match="do not split into fields"):
        run(tmp_path, FakeSource({"2026-11": files}), store)
    assert store.list("") == []


def test_cnae_only_companies_missing_from_empresas_stop(tmp_path):
    extra = [*ESTAB["Estabelecimentos1.zip"], establishment("00000099", "0001", cnae="9491000")]
    files = month_files(**{"Estabelecimentos1.zip": extra})
    with pytest.raises(cnpj.CnpjError, match="have no Empresas row"):
        run(tmp_path, FakeSource({"2026-11": files}))


def test_floors_stop_a_thin_month(tmp_path):
    entry = {**ENTRY, "cnpj": {**SPEC, "min_establishments": 6}}
    with pytest.raises(cnpj.CnpjError, match="fewer than 6"):
        cnpj.acquire(MemoryStore(), FakeSource({"2026-11": month_files()}), entry, TODAY,
                     tmp_path, "abc")  # fmt: skip


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("IGREJA 12345678901", ("IGREJA #", True)),
        ("IGREJA 123.456.789-01 SEDE", ("IGREJA # SEDE", True)),
        ("IGREJA 12.345.678/0001-90", ("IGREJA #", True)),
        ("IGREJA BATISTA 2", ("IGREJA BATISTA 2", False)),
        ("IGREJA 1234567890", ("IGREJA 1234567890", False)),  # 10 digits: not a CPF
    ],
)
def test_scrub(name, expected):
    assert cnpj.scrub(name) == expected


def test_split_line_handles_quotes_and_latin1():
    raw = '"1";"IGREJA SÃO JOÃO ""CENTRAL""";"3220"'.encode("latin-1")
    assert cnpj.split_line(raw + b"\r") == ["1", 'IGREJA SÃO JOÃO "CENTRAL"', "3220"]


def lines_of(data: bytes, chunk: int = 7) -> tuple[list[bytes], cnpj.StreamStats]:
    stats = cnpj.StreamStats()
    pieces = [data[i : i + chunk] for i in range(0, len(data), chunk)]
    return list(cnpj.stream_lines(pieces, "t.zip", stats)), stats


TEXT = "\n".join(f'"{i:08d}";"NOME {i}";"3999"' for i in range(500)) + "\n"


def unseekable_zip(text: str, force_zip64: bool) -> bytes:
    """A zip written to a stream that cannot seek: sizes after the data (a data descriptor)."""

    class Sink(io.RawIOBase):
        def __init__(self) -> None:
            self.buf = bytearray()

        def writable(self) -> bool:
            return True

        def write(self, b) -> int:
            self.buf += b
            return len(b)

    sink = Sink()
    with zipfile.ZipFile(sink, "w", zipfile.ZIP_DEFLATED) as zf:
        info = zipfile.ZipInfo("M.CSV", date_time=(2026, 11, 15, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        with zf.open(info, "w", force_zip64=force_zip64) as fh:
            fh.write(text.encode("latin-1"))
    return bytes(sink.buf)


@pytest.mark.parametrize("chunk", [1, 7, 4096])
def test_stream_lines_reads_a_zip_without_seeking(chunk):
    data = zip_bytes(TEXT.splitlines())
    got, stats = lines_of(data, chunk)
    assert [g.decode() for g in got] == TEXT.splitlines()
    assert stats.bytes == len(data) and stats.member_bytes == len(TEXT)
    assert stats.member == "K3241.K03200Y0.D61114.CSV"


@pytest.mark.parametrize("force_zip64", [False, True])
def test_stream_lines_reads_data_descriptors_and_zip64(force_zip64):
    data = unseekable_zip(TEXT, force_zip64)
    got, stats = lines_of(data)
    assert len(got) == 500 and stats.member_bytes == len(TEXT)


def test_stream_lines_refuses_a_cut_stream():
    data = zip_bytes(TEXT.splitlines())
    with pytest.raises(cnpj.CnpjError):
        lines_of(data[: len(data) // 2])
    with pytest.raises(cnpj.CnpjError, match="central directory"):
        lines_of(data[:-5])


def test_stream_lines_refuses_a_wrong_crc():
    data = bytearray(zip_bytes(TEXT.splitlines()))
    cd = data.rfind(b"PK\x01\x02")
    data[cd + 16] ^= 0xFF  # the CRC-32 in the central directory
    with pytest.raises(cnpj.CnpjError, match="CRC"):
        lines_of(bytes(data))


def test_stream_lines_refuses_two_members():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in ("A", "B"):
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            zf.writestr(info, b"x\n", compress_type=zipfile.ZIP_DEFLATED)
    with pytest.raises(cnpj.CnpjError, match="2 members"):
        lines_of(buf.getvalue())


def test_a_dropped_stream_reads_the_file_again(tmp_path):
    source = FakeSource({"2026-11": month_files()}, drop="Estabelecimentos0.zip", drops=1)
    store, m = run(tmp_path, source)
    assert source.fetched.count("Estabelecimentos0.zip") == 2
    rows = read_gz_csv(store, m["gcs_prefix"] + cnpj.ESTABLISHMENTS_FILE)
    assert len(rows) == 6 and "rereads=1" in m["notes"]


def test_a_stream_that_keeps_dropping_stops(tmp_path):
    source = FakeSource({"2026-11": month_files()}, drop="Empresas1.zip", drops=9)
    store = MemoryStore()
    with pytest.raises(cnpj.CnpjError, match="failed 3 times"):
        run(tmp_path, source, store)
    assert store.list("") == []


def test_natureza_lookup():
    parts = [cnpj.Companies(), cnpj.Companies()]
    parts[0].basicos.extend([5, 1]), parts[0].naturezas.extend([3999, 2135])
    parts[1].basicos.extend([99999999]), parts[1].naturezas.extend([3220])
    find = cnpj.natureza_lookup(parts)
    assert find(["00000001", "00000005", "99999999", "00000002"]) == {
        "00000001": "2135",
        "00000005": "3999",
        "99999999": "3220",
    }


PROPFIND = """<?xml version="1.0"?>
<d:multistatus xmlns:d="DAV:" xmlns:oc="http://owncloud.org/ns">
 <d:response><d:href>/public.php/webdav/Dados/CNPJ/2026-11/</d:href>
  <d:propstat><d:prop><d:getlastmodified>Mon, 16 Nov 2026 10:10:13 GMT</d:getlastmodified>
  </d:prop></d:propstat></d:response>
 <d:response><d:href>/public.php/webdav/Dados/CNPJ/2026-11/Empresas0.zip</d:href>
  <d:propstat><d:prop><d:getcontentlength>580989288</d:getcontentlength>
  <d:getlastmodified>Mon, 16 Nov 2026 10:01:04 GMT</d:getlastmodified>
  <d:getetag>&quot;634cb2ae&quot;</d:getetag></d:prop></d:propstat></d:response>
 <d:response><d:href>/public.php/webdav/Dados/CNPJ/2026-11/Sub%20Folder/</d:href>
  <d:propstat><d:prop></d:prop></d:propstat></d:response>
</d:multistatus>"""


def test_parse_propfind():
    got = cnpj.parse_propfind(PROPFIND, "/public.php/webdav/Dados/CNPJ/2026-11/")
    assert got == {
        "Empresas0.zip": cnpj.Listed(580989288, "Mon, 16 Nov 2026 10:01:04 GMT", "634cb2ae"),
        "Sub Folder/": cnpj.Listed(-1, "", ""),
    }


def test_real_catalog_entry_and_script():
    entry = dataset("receita_cnpj_religious")
    spec = entry["cnpj"]
    assert entry["gcs"] == "data/raw/receita/cnpj_religious/"
    assert spec["webdav"].startswith("https://arquivos.receitafederal.gov.br/")
    assert (spec["empresas"], spec["estabelecimentos"]) == (10, 10)
    assert spec["municipios"] == "Municipios.zip"
    script = REPO / "pipeline" / "acquire" / "receita_cnpj_religious.py"
    assert "from terrain.cnpj import run" in script.read_text(encoding="utf-8")
