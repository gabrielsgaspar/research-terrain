"""TCE-PR acquire (idea 0015) on synthetic XML zips.

Every municipality, artist, creditor document, name and description is made up here.
Creditor documents are synthetic 11- and 14-digit strings built inside the test.
"""

import gzip
import hashlib
import io
import random
import re
import zipfile
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from xml.sax.saxutils import quoteattr

import pytest

from terrain import tcepr
from terrain.catalog import dataset
from terrain.http import Headers
from terrain.manifest import validate_manifest
from terrain.storage import MemoryStore

REPO = Path(__file__).resolve().parents[1]
STAMP = (2024, 1, 1, 0, 0, 0)
YEAR = 2024
URL = f"https://example.test/{YEAR}_PIT_TodosArquivos.zip"
ENTRY = {
    "name": "tcepr_shows",
    "gcs": "data/raw/tcepr/shows/",
    "tcepr": {
        "url": "https://example.test/<year>_PIT_TodosArquivos.zip",
        "years": [2023, 2024],
        "min_municipalities": 2,
    },
}


def fake_cpf(i: int) -> str:
    return f"{i:011d}"


def fake_cnpj(i: int) -> str:
    return f"{i:014d}"


def xml(tag: str, records: list[dict]) -> bytes:
    body = "".join(
        f"<{tag} " + " ".join(f"{k}={quoteattr(str(v))}" for k, v in r.items()) + "/>"
        for r in records
    )
    return f'<?xml version="1.0" encoding="utf-8"?><root>{body}</root>'.encode()


def zip_bytes(members: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in members.items():
            zf.writestr(zipfile.ZipInfo(name, date_time=STAMP), data)
    return buf.getvalue()


def empenho(code6, n, text, value=30000.0, *, doc=None, doc_type="CNPJ", **extra):
    rec = {
        "cdIBGE": code6,
        "idPessoa": "12345",
        "idEmpenho": f"{code6}{n:03d}",
        "nrAnoEmpenho": str(YEAR),
        "vlEmpenho": f"{value:.2f}",
        "dtEmpenho": f"{YEAR}-03-0{1 + n % 9}T00:00:00",
        "sgDocCredor": doc_type.ljust(10),
        "nrDocCredor": doc or fake_cnpj(n + 1),
        "nmCredor": "FULANO DE TAL PRODUCOES",
        "nrDocOrdernador": fake_cpf(999),
        "nmOrdernador": "BELTRANO ORDENADOR",
        "cdElemento": "39",
        "cdDesdobramento": "23",
        "cdSubFuncao": "392",
        "dsOrigemFonte": "Recursos Ordinários / Livres",
        "dsHistorico": text,
    }
    rec.update(extra)
    return rec


def municipality(code6, empenhos, *, links=(), liqs=(), revenue=(100.0, 200.0)):
    despesa = {
        f"{YEAR}_{code6}_Empenho.xml": xml("Empenho", empenhos),
        f"{YEAR}_{code6}_EmpenhoLiquidacao.xml": xml(
            "EmpenhoLiquidacao",
            [
                {
                    "idEmpenho": e,
                    "dtLiquidacao": d,
                    "nrDocLiquidante": fake_cpf(7),
                    "nmLiquidante": "CICLANO",
                }
                for e, d in liqs
            ],
        ),
    }
    lic = {
        f"{YEAR}_{code6}_Licitacao.xml": xml(
            "Licitacao",
            [
                {"idLicitacao": "L1", "dsModalidadeLicitacao": "Processo Inexigibilidade"},
                {"idLicitacao": "L2", "dsModalidadeLicitacao": "Pregão"},
            ],
        )
    }
    rel = {
        f"{YEAR}_{code6}_LicitacaoXEmpenho.xml": xml(
            "LicitacaoXEmpenho", [{"idEmpenho": e, "idLicitacao": li} for e, li in links]
        )
    }
    rec = {
        f"{YEAR}_{code6}_ReceitasConsolidado.xml": xml(
            "ReceitasConsolidado",
            [
                {"dsItem": "RECEITAS CORRENTES", "nrMes": str(m + 1), "vlRealizadoDoMes": v}
                for m, v in enumerate(revenue)
            ]
            + [{"dsItem": "Impostos", "nrMes": "1", "vlRealizadoDoMes": "999"}],
        )
    }
    return {
        f"{YEAR}_{code6}_Despesa.zip": zip_bytes(despesa),
        f"{YEAR}_{code6}_Licitacao.zip": zip_bytes(lic),
        f"{YEAR}_{code6}_Relacionamentos.zip": zip_bytes(rel),
        f"{YEAR}_{code6}_Receita.zip": zip_bytes(rec),
    }


def year_zip(*munis) -> bytes:
    members: dict[str, bytes] = {}
    for m in munis:
        members.update(m)
    members[f"{YEAR}_410010_Obra.zip"] = zip_bytes({"x.xml": b"<root/>"})
    return zip_bytes(members)


SHOW_A = "Contratação de show artístico com a banda Vento Norte, dia 10/05/2024."
SHOW_B = "Show com a dupla Zeca e Juca na festa do município"
BUNDLE = "Locação de palco e sonorização para o show da festa"


def standard_zip() -> bytes:
    a = municipality(
        "410010",
        [
            empenho("410010", 1, SHOW_A, doc=fake_cnpj(77)),
            empenho("410010", 2, BUNDLE),
            empenho("410010", 3, "Aquisição de pneus"),
            empenho("410010", 4, SHOW_B, value=4999.0),  # below the floor
            empenho("410010", 5, SHOW_B, cdElemento="30"),  # not a service element
            empenho("410010", 6, SHOW_B, nrAnoEmpenho="2023"),  # restos of another year
        ],
        links=[("410010001", "L1"), ("410010002", "L2")],
        liqs=[("410010001", "2024-05-20T00:00:00"), ("410010001", "2024-05-12T00:00:00")],
    )
    b = municipality(
        "410020",
        [
            empenho("410020", 1, SHOW_B, doc=fake_cnpj(77)),  # same creditor, 2nd artist
            empenho("410020", 2, SHOW_A, doc=fake_cpf(5), doc_type="CPF"),
        ],
        revenue=(),
    )
    return year_zip(a, b)


def read(tmp_path, data: bytes, min_munis=2):
    p = tmp_path / "y.zip"
    p.write_bytes(data)
    return tcepr.read_year(p, YEAR, min_munis)


def test_read_year_rows_and_counts(tmp_path):
    rows, revenue, counts = read(tmp_path, standard_zip())
    assert [r["id_empenho"] for r in rows] == ["410010001", "410010002", "410020001", "410020002"]
    by_id = {r["id_empenho"]: r for r in rows}
    a = by_id["410010001"]
    assert a["verdict"] == "one_show"
    assert a["artist"] == "VENTO NORTE"
    assert a["show_date"] == "2024-05-10"
    assert a["dt_liquidacao"] == "2024-05-12"  # the first liquidation
    assert a["modality"] == "Processo Inexigibilidade"
    assert a["no_bid"] is True
    assert a["creditor_is_firm"] is True
    assert by_id["410010002"]["verdict"] == "bundle"
    assert by_id["410010002"]["no_bid"] is False
    assert by_id["410020002"]["creditor_is_firm"] is False
    assert counts["municipalities"] == 2
    assert counts["other_year"] == 1
    assert counts["verdict_not_show"] == 1
    assert counts["no_revenue"] == 1
    assert revenue == [
        {"cd_ibge6": "410010", "year": YEAR, "current_revenue": 300.0, "revenue_months": 2},
        {"cd_ibge6": "410020", "year": YEAR, "current_revenue": "", "revenue_months": 0},
    ]


def test_creditor_counts_across_municipalities(tmp_path):
    rows, _, _ = read(tmp_path, standard_zip())
    by_id = {r["id_empenho"]: r for r in rows}
    # one firm paid for VENTO NORTE in one town and ZECA E JUCA in another
    assert by_id["410010001"]["creditor_n_artists"] == 2
    assert by_id["410020001"]["creditor_n_artists"] == 2
    assert by_id["410020002"]["creditor_n_artists"] == 1
    assert by_id["410010002"]["creditor_n_artists"] == 0  # a bundle names no artist


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_creditor_counts_random(seed):
    rng = random.Random(seed)
    artists = ["VENTO NORTE", "PEDRA AZUL", "RIO CLARO", "TICO LIMA"]
    rows, docs, expected = [], [], {}
    for _ in range(300):
        doc = rng.choice(["", fake_cnpj(rng.randint(1, 8))])
        verdict = rng.choice(["one_show", "no_show_item", "bundle", "no_artist"])
        artist = rng.choice(artists) if verdict in ("one_show", "no_show_item") else ""
        rows.append({"verdict": verdict, "artist": artist, "creditor_n_artists": None})
        docs.append(doc)
        if doc and artist:
            expected.setdefault(doc, set()).add(artist)
    tcepr.add_creditor_counts(rows, docs)
    for row, doc in zip(rows, docs, strict=True):
        assert row["creditor_n_artists"] == (len(expected.get(doc, ())) if doc else 0)


def test_too_few_municipalities_stop(tmp_path):
    with pytest.raises(tcepr.TceprError, match="2 municipalities have a Despesa file"):
        read(tmp_path, standard_zip(), min_munis=3)


def test_bad_commitment_dates_stop(tmp_path):
    bad = [empenho("410010", i, SHOW_A, dtEmpenho="31/02/2024") for i in range(1, 4)]
    data = year_zip(municipality("410010", bad), municipality("410020", []))
    with pytest.raises(tcepr.TceprError, match="no readable dtEmpenho"):
        read(tmp_path, data)


def test_not_a_zip_stops(tmp_path):
    with pytest.raises(tcepr.TceprError, match="BadZipFile"):
        read(tmp_path, b"<html>not a zip</html>")


def test_identifier_shaped_text_stops():
    rows = [{"artist": "BANDA X", "modality": "x", "fonte_origem": "y " + fake_cpf(42)}]
    with pytest.raises(tcepr.TceprError, match="fonte_origem"):
        tcepr.check_no_identifiers(rows, tcepr.TEXT_COLUMNS, "t")
    rows[0]["fonte_origem"] = "Recursos 2024"
    tcepr.check_no_identifiers(rows, tcepr.TEXT_COLUMNS, "t")


# --- the whole acquire --------------------------------------------------------------


class FakeFetcher:
    """Serves one body from memory. Never touches the network."""

    def __init__(self, body: bytes, etag='"e1"') -> None:
        self.body = body
        self.etag = etag
        self.gets = 0

    def head(self, url: str) -> Headers:
        assert url == URL
        return Headers("Mon, 01 Jan 2024 00:00:00 GMT", self.etag, len(self.body))

    @contextmanager
    def get(self, url: str):
        self.gets += 1
        yield self.head(url), io.BytesIO(self.body)

    @contextmanager
    def get_from(self, url: str, offset: int):
        total = len(self.body)
        yield (
            206,
            f"bytes {offset}-{total - 1}/{total}",
            self.head(url),
            io.BytesIO(self.body[offset:]),
        )

    def json(self, url: str):
        raise AssertionError("not used")

    def read(self, url: str, limit: int) -> bytes:
        raise AssertionError("not used")


def acquire(store, fetcher, tmp_path, today=date(2026, 12, 3)):
    return tcepr.acquire_year(store, fetcher, ENTRY, YEAR, today, tmp_path / "dl", "abc123")


def test_acquire_creates_deidentified_files(tmp_path):
    store = MemoryStore()
    m = acquire(store, FakeFetcher(standard_zip()), tmp_path)
    assert m["status"] == "created"
    assert m["dataset"] == "tcepr_shows_2024"
    assert m["gcs_prefix"] == "data/raw/tcepr/shows/2024/2026-12-03/"
    assert validate_manifest(m, stage="acquire", dataset="tcepr_shows_2024") == []
    names = [f["path"].rsplit("/", 1)[-1] for f in m["files"]]
    assert names == ["commitments_2024.csv.gz", "revenue_2024.csv.gz"]
    for f in m["files"]:
        data = store.read_bytes(f["path"])
        assert hashlib.sha256(data).hexdigest() == f["sha256"]
        text = gzip.decompress(data).decode("utf-8")
        # nothing personal: no creditor or official document, name or description
        assert not re.search(r"\d{11}", text)
        for secret in ("FULANO", "BELTRANO", "CICLANO", "Contratação", "Locação", "festa"):
            assert secret not in text
    header = gzip.decompress(store.read_bytes(m["files"][0]["path"])).decode().splitlines()[0]
    assert header.split(",") == list(tcepr.COMMITMENT_COLUMNS)
    assert "rows=4" in m["notes"] and "one_show_artists=2" in m["notes"]
    assert not (tmp_path / "dl" / "2024.zip").exists()  # the source zip is deleted


def test_acquire_is_deterministic(tmp_path):
    m1 = acquire(MemoryStore(), FakeFetcher(standard_zip()), tmp_path / "a")
    m2 = acquire(MemoryStore(), FakeFetcher(standard_zip()), tmp_path / "b")
    assert [f["sha256"] for f in m1["files"]] == [f["sha256"] for f in m2["files"]]


def test_second_run_unchanged_then_new_rule_reacquires(tmp_path, monkeypatch):
    store = MemoryStore()
    m = acquire(store, FakeFetcher(standard_zip()), tmp_path / "a")
    store.create(m["gcs_prefix"] + "_MANIFEST.json", __import__("json").dumps(m).encode())
    fetcher = FakeFetcher(standard_zip())
    again = acquire(store, fetcher, tmp_path / "b")
    assert again["status"] == "unchanged" and fetcher.gets == 0
    monkeypatch.setattr(tcepr, "rule_sha256", lambda: "0" * 64)
    third = acquire(store, FakeFetcher(standard_zip()), tmp_path / "c")
    assert third["status"] == "created"
    assert third["gcs_prefix"] == "data/raw/tcepr/shows/2024/2026-12-03-2/"


def test_year_not_in_catalog_refused():
    with pytest.raises(tcepr.TceprError, match="not one of the catalog's years"):
        tcepr.year_url(ENTRY, 2019)


def test_real_catalog_and_one_script_per_year():
    entry = dataset("tcepr_shows")
    years = [int(y) for y in entry["tcepr"]["years"]]
    assert years == list(range(2013, 2026))
    for y in years:
        script = REPO / "pipeline" / "acquire" / f"tcepr_shows_{y}.py"
        source = script.read_text(encoding="utf-8")
        assert f"run({y})" in source and "from terrain.tcepr import run" in source
        assert tcepr.year_url(entry, y).endswith(f"/{y}_PIT_TodosArquivos.zip")
    extra = sorted((REPO / "pipeline" / "acquire").glob("tcepr_shows_*.py"))
    assert len(extra) == len(years)


# --- members that cannot be read (a real 2025 file had one) -------------------------

BROKEN_XML = b'<?xml version="1.0" encoding="utf-8"?><root><Empenho a="1"/><Empenho b=</root>'


def with_member(muni: dict[str, bytes], topic: str, member: str, data: bytes) -> dict:
    """The municipality with one XML member of `topic` replaced by `data`."""
    code6 = next(iter(muni)).split("_")[1]
    outer = f"{YEAR}_{code6}_{topic}.zip"
    with zipfile.ZipFile(io.BytesIO(muni[outer])) as zf:
        members = {n: zf.read(n) for n in zf.namelist()}
    members[f"{YEAR}_{code6}_{member}"] = data
    return {**muni, outer: zip_bytes(members)}


def three_towns(bad: dict | None = None):
    towns = [
        municipality("410010", [empenho("410010", 1, SHOW_A)], links=[("410010001", "L1")]),
        municipality("410020", [empenho("410020", 1, SHOW_B)], links=[("410020001", "L1")]),
        municipality("410030", [empenho("410030", 1, SHOW_A)], links=[("410030001", "L1")]),
    ]
    if bad is not None:
        towns[0] = bad(towns[0])
    return year_zip(*towns)


def read_with(tmp_path, data, monkeypatch=None, share=None):
    if share is not None and monkeypatch is not None:
        monkeypatch.setattr(tcepr, "MAX_BAD_DESPESA_SHARE", share)
    p = tmp_path / "y.zip"
    p.write_bytes(data)
    unreadable: list[str] = []
    rows, revenue, counts = tcepr.read_year(p, YEAR, 2, unreadable)
    return rows, revenue, counts, unreadable


def test_bad_despesa_member_stops_above_the_share_and_names_it(tmp_path, monkeypatch):
    profile = tmp_path / "profile.json"
    monkeypatch.setenv("TERRAIN_PROFILE_OUT", str(profile))
    data = three_towns(lambda m: with_member(m, "Despesa", "Empenho.xml", BROKEN_XML))
    with pytest.raises(tcepr.TceprError) as err:
        read_with(tmp_path, data)
    message = str(err.value)
    assert "1 of 3 municipalities' Despesa files cannot be read (more than 1%)" in message
    assert "2024_410010_Despesa.zip/2024_410010_Empenho.xml" in message
    assert '"tcepr_despesa_parse"' in profile.read_text(encoding="utf-8")
    assert '["2024", "unparseable", 1]' in profile.read_text(encoding="utf-8")


def test_bad_despesa_member_below_the_share_skips_the_town(tmp_path, monkeypatch):
    data = three_towns(lambda m: with_member(m, "Despesa", "Empenho.xml", BROKEN_XML))
    rows, revenue, counts, unreadable = read_with(tmp_path, data, monkeypatch, 0.5)
    assert sorted(r["cd_ibge6"] for r in rows) == ["410020", "410030"]
    assert len(revenue) == 3  # the town keeps its revenue row
    assert counts["unreadable_despesa"] == 1
    assert counts["empenhos_read"] == 2  # the partly read file adds no counts
    assert unreadable == ["2024_410010_Despesa.zip/2024_410010_Empenho.xml"]


def test_bad_liquidation_member_counts_as_despesa(tmp_path, monkeypatch):
    data = three_towns(lambda m: with_member(m, "Despesa", "EmpenhoLiquidacao.xml", BROKEN_XML))
    rows, _, counts, _ = read_with(tmp_path, data, monkeypatch, 0.5)
    assert sorted(r["cd_ibge6"] for r in rows) == ["410020", "410030"]
    assert counts["unreadable_despesa"] == 1


def test_bad_licitacao_member_leaves_modality_empty(tmp_path):
    data = three_towns(lambda m: with_member(m, "Licitacao", "Licitacao.xml", BROKEN_XML))
    rows, _, counts, unreadable = read_with(tmp_path, data)
    by_town = {r["cd_ibge6"]: r for r in rows}
    assert by_town["410010"]["modality"] == "" and by_town["410010"]["no_bid"] is False
    assert by_town["410020"]["modality"] == "Processo Inexigibilidade"
    assert counts["unreadable_licitacao"] == 1
    assert unreadable == ["2024_410010_Licitacao.zip/2024_410010_Licitacao.xml"]


def test_bad_revenue_member_leaves_revenue_empty(tmp_path):
    data = three_towns(lambda m: with_member(m, "Receita", "ReceitasConsolidado.xml", BROKEN_XML))
    _, revenue, counts, _ = read_with(tmp_path, data)
    by_town = {r["cd_ibge6"]: r for r in revenue}
    assert by_town["410010"]["current_revenue"] == ""
    assert by_town["410020"]["current_revenue"] == 300.0
    assert counts["unreadable_receita"] == 1 and counts["no_revenue"] == 1


def test_topic_zip_that_is_not_a_zip_is_counted(tmp_path):
    def corrupt(m):
        return {**m, f"{YEAR}_410010_Relacionamentos.zip": b"not a zip"}

    rows, _, counts, unreadable = read_with(tmp_path, three_towns(corrupt))
    assert {r["cd_ibge6"] for r in rows} == {"410010", "410020", "410030"}
    assert counts["unreadable_relacionamentos"] == 1
    assert unreadable == ["2024_410010_Relacionamentos.zip"]


def test_acquire_notes_name_unreadable_members(tmp_path):
    data = three_towns(lambda m: with_member(m, "Licitacao", "Licitacao.xml", BROKEN_XML))
    m = acquire(MemoryStore(), FakeFetcher(data), tmp_path)
    assert "unreadable_licitacao=1" in m["notes"]
    assert "unreadable_members=2024_410010_Licitacao.zip/2024_410010_Licitacao.xml" in m["notes"]
    assert not (tmp_path / "dl" / "2024.zip").exists()


def test_source_zip_deleted_when_reading_fails(tmp_path):
    data = three_towns(lambda m: with_member(m, "Despesa", "Empenho.xml", BROKEN_XML))
    with pytest.raises(tcepr.TceprError):
        acquire(MemoryStore(), FakeFetcher(data), tmp_path)
    assert not (tmp_path / "dl" / "2024.zip").exists()
