"""The platform docs build (idea 0050) on synthetic inputs. Every town and text is made up."""

from __future__ import annotations

import hashlib
import io
import json

import polars as pl
import pytest

from terrain import platforms
from terrain.builds import platform_docs as build_mod
from terrain.builds.polling_place_tenure import BuildError
from terrain.catalog import dataset
from terrain.explore import EXPLORE_LIST, EXPLORE_LIST_NON_AMAZON
from terrain.manifest import MANIFEST_NAME, validate_manifest
from terrain.storage import MemoryStore

DERIVED = "data/derived/platform_docs/"
E1, E2, C1 = "2900108", "2900207", "2900306"  # E1, E2 exploration; C1 confirmation
BLOCKS = platforms.blocks(dataset(platforms.ENTRY))
TSE = {E1: "33014", E2: "33022", C1: "33030"}
BASE = {2016: "4900", 2020: "5000", 2024: "5100"}
SECRET = "Texto que so existe na metade de confirmacao do municipio."

TEXT = "\n".join(
    [
        "PROPOSTAS",
        "• Construir galerias de drenagem nos bairros que alagam todo ano.",
        "• Criar alerta de chuvas por mensagem para as áreas de risco da cidade.",
        "Contato: CPF 123.456.789-09.",
    ]
)
DENSE = TEXT + "\n" + "Ampliar o atendimento das unidades de saúde da família. " * 3


def parquet(frame: pl.DataFrame) -> bytes:
    buf = io.BytesIO()
    frame.write_parquet(buf)
    return buf.getvalue()


def entry(path: str, blob: bytes) -> dict:
    return {"path": path, "sha256": hashlib.sha256(blob).hexdigest(), "bytes": len(blob)}


def municipalities() -> pl.DataFrame:
    rows = [(c, TSE[c], "BA", f"Cidade {i}") for i, c in enumerate((E1, E2, C1))]
    rows.append(("1100015", "00019", "RO", "Alta Floresta d'Oeste"))
    return pl.DataFrame(rows, schema=["cd_ibge", "cd_tse", "uf", "name_ibge"], orient="row")


def cand(year, town, sq, cargo="11", tipo=2, cd_eleicao=1):
    return {
        "ano_eleicao": year,
        "cd_tipo_eleicao": tipo,
        "cd_eleicao": cd_eleicao,
        "sg_uf": "BA",
        "sg_ue": TSE[town],
        "cd_cargo": cargo,
        "sq_candidato": sq,
        "cd_situacao_candidatura": "12",
    }


def candidates() -> pl.DataFrame:
    rows = []
    for y, base in BASE.items():
        rows += [
            cand(y, E1, f"{base}01"),  # text, two parts
            cand(y, E1, f"{base}02"),  # scanned: no_text
            cand(y, E2, f"{base}03"),  # unreadable
            cand(y, E2, f"{base}04"),  # no PDF
            cand(y, C1, f"{base}05"),  # confirmation half, text
            cand(y, E1, f"{base}06", cargo="13"),  # a councillor: never kept
            cand(y, E1, f"{base}07", tipo=1, cd_eleicao=999),  # a supplementary election
        ]
    rows.append(cand(2012, E1, "4000001"))  # another year: never kept
    return pl.DataFrame(rows)


def pdf_row(year, sq, part, *, text=DENSE, pages=1, status="ok"):
    chars = len("".join(text.split())) if status == "ok" else 0
    return {
        "year": year,
        "uf": "BA",
        "member": f"BA/{year}BA{sq}_{part:02d}.pdf",
        "sq_candidato": sq,
        "part": part,
        "pdf_bytes": 100,
        "pdf_sha256": "0" * 64,
        "pages": pages if status == "ok" else 0,
        "pages_read": pages if status == "ok" else 0,
        "pages_failed": 0,
        "chars": chars,
        "status": status,
        "text": text if status == "ok" else "",
    }


def pdfs(year: int) -> pl.DataFrame:
    base = BASE[year]
    rows = [
        pdf_row(
            year,
            f"{base}01",
            2,
            text="Segunda parte: ampliar a Defesa Civil com novas equipes. " * 4,
        ),
        pdf_row(year, f"{base}01", 1),
        pdf_row(year, f"{base}02", 1, text="", pages=3),
        pdf_row(year, f"{base}03", 1, status="unreadable"),
        pdf_row(year, f"{base}05", 1, text=(SECRET + " ") * 6),
        pdf_row(year, f"{base}06", 1),  # the councillor's PDF matches no mayoral candidacy
    ]
    return pl.DataFrame(rows, schema=platforms.SCHEMA, orient="row")


def stage(store, *, years_pdfs=None):
    store.create(EXPLORE_LIST, b"code_ibge\n1100015\n")
    store.create(EXPLORE_LIST_NON_AMAZON, f"code_ibge\n{E1}\n{E2}\n".encode())

    def put(path, blob):
        store.create(path, blob)
        return entry(path, blob)

    acquires: dict[int, dict[str, dict]] = {}
    empty = parquet(pl.DataFrame(schema=platforms.SCHEMA))
    for y in build_mod.YEARS:
        frame = (years_pdfs or {}).get(y, pdfs(y))
        acquires[y] = {}
        for b, ufs in BLOCKS.items():  # every PDF in BA's file, the other states empty
            p = f"data/raw/tse/platforms/{y}/{b}/2026-12-03/"
            files = [
                put(p + f"platforms_{y}_{uf}.parquet", parquet(frame) if uf == "BA" else empty)
                for uf in ufs
            ]
            acquires[y][b] = {
                "dataset": platforms.target(y, b),
                "gcs_prefix": p,
                "files": [*files, put(p + "zips.json", b"{}")],
            }
    cp, mp = "data/derived/tse_candidates/c1/", "data/derived/municipalities/m1/"
    return (
        acquires,
        {"dataset": "tse_candidates", "gcs_prefix": cp,
         "files": [put(cp + "candidates.parquet", parquet(candidates()))]},
        {"dataset": "municipalities", "gcs_prefix": mp,
         "files": [put(mp + "municipalities.parquet", parquet(municipalities()))]},
    )  # fmt: skip


def run(store, manifests, tmp_path, blocks=None):
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    return build_mod.build(
        store,
        *manifests,
        blocks=blocks or BLOCKS,
        derived_root=DERIVED,
        tmp_dir=work,
        code_commit="abc",
        created_at="2026-12-19T00:00:00+00:00",
    )


def read(store, path) -> pl.DataFrame:
    return pl.read_parquet(io.BytesIO(store.read_bytes(path)))


def by_name(manifest):
    return {f["path"].rsplit("/", 1)[-1]: f["path"] for f in manifest["files"]}


@pytest.fixture
def built(tmp_path):
    store = MemoryStore()
    manifests = stage(store)
    return store, manifests, run(store, manifests, tmp_path)


def test_manifest_and_only_the_exploration_half(built):
    store, _, m = built
    assert m["status"] == "created"
    assert validate_manifest(m, stage="build", dataset="platform_docs") == []
    assert "sealed_files" not in m
    files = by_name(m)
    names = [build_mod.docs_name(y) for y in build_mod.YEARS]
    assert sorted(files) == sorted([*names, "coverage.parquet"])
    assert all(p.startswith(DERIVED) for p in files.values())
    for name in names:
        docs = read(store, files[name])
        assert docs.columns == list(build_mod.DOC_SCHEMA)
        assert set(docs["cd_ibge"]) == {E1, E2}
    # Nothing of the confirmation half is written anywhere.
    for path in store.list(""):
        if path.startswith("data/raw/") or path.startswith("data/derived/tse_candidates"):
            continue
        assert SECRET.encode() not in store.read_bytes(path)
    assert not store.list("sealed/")


def test_status_and_text(built):
    store, _, m = built
    d = read(store, by_name(m)["docs_2016.parquet"])
    assert d.height == 4
    status = dict(zip(d["sq_candidato"], d["status"], strict=True))
    assert status == {
        "490001": "text", "490002": "no_text", "490003": "unreadable", "490004": "no_pdf",
    }  # fmt: skip
    one = d.filter(pl.col("sq_candidato") == "490001").row(0, named=True)
    lines = one["text"].split("\n")
    assert lines[0] == "Construir galerias de drenagem nos bairros que alagam todo ano."
    assert one["segments"] == len(lines) and one["n_pdfs"] == 2
    assert one["words"] == sum(len(s.split()) for s in lines)
    assert one["bullets"] == 2 and one["headings"] == 1
    assert one["sg_ue"] == TSE[E1]
    # Part 1 comes before part 2.
    first_part2 = next(i for i, t in enumerate(lines) if t.startswith("Segunda parte"))
    assert all("drenagem" not in t for t in lines[first_part2:])
    assert "[ID]" in one["text"] and "123.456" not in one["text"]
    rest = d.filter(pl.col("status") != "text")
    assert rest["text"].to_list() == ["", "", ""] and rest["segments"].sum() == 0


def test_coverage_and_notes(built):
    store, _, m = built
    cov = read(store, by_name(m)["coverage.parquet"])
    assert cov.columns == list(build_mod.COVERAGE_SCHEMA)
    assert cov["year"].to_list() == [2016, 2020, 2024]
    row = cov.filter(pl.col("year") == 2024).row(0, named=True)
    assert row["candidacies"] == 4 and row["with_pdf"] == 3
    assert (row["text"], row["no_text"], row["unreadable"], row["no_pdf"]) == (1, 1, 1, 1)
    assert "pdfs_both_halves=6, pdfs_matched_both_halves=5" in m["notes"]
    for word in ("drenagem", "Defesa", "galerias", "123.456", "confirmacao"):
        assert word not in m["notes"]


def test_second_run_unchanged(built, tmp_path):
    store, manifests, m = built
    store.create(m["gcs_prefix"] + MANIFEST_NAME, json.dumps(m).encode())
    again = run(store, manifests, tmp_path)
    assert again["status"] == "unchanged" and again["gcs_prefix"] == m["gcs_prefix"]


def test_too_few_matched_pdfs_stop(tmp_path):
    store = MemoryStore()
    frame = pdfs(2016).with_columns(pl.lit("999999").alias("sq_candidato"))
    manifests = stage(store, years_pdfs={2016: frame})
    with pytest.raises(BuildError, match="2016: 0 of 6 PDFs match"):
        run(store, manifests, tmp_path)
    assert not store.list(DERIVED)


def test_an_unmasked_identifier_stops(tmp_path, monkeypatch):
    store = MemoryStore()
    manifests = stage(store)
    monkeypatch.setattr(build_mod.platformtext, "mask", lambda text: text)
    with pytest.raises(BuildError, match="ID-shaped"):
        run(store, manifests, tmp_path)
    assert not store.list(DERIVED)


def test_candidacy_without_a_town_stops(tmp_path):
    store = MemoryStore()
    manifests = stage(store)
    munis = municipalities().filter(pl.col("cd_ibge") != C1)
    mp = "data/derived/municipalities/m2/"
    blob = parquet(munis)
    store.create(mp + "municipalities.parquet", blob)
    m2 = {"dataset": "municipalities", "gcs_prefix": mp,
          "files": [entry(mp + "municipalities.parquet", blob)]}  # fmt: skip
    with pytest.raises(BuildError, match="match no municipality"):
        run(store, (manifests[0], manifests[1], m2), tmp_path)


def test_missing_block_and_wrong_states_stop(tmp_path):
    store = MemoryStore()
    acquires, cands, munis = stage(store)
    del acquires[2016]["c"]
    with pytest.raises(BuildError, match="no tse_platforms_2016_c manifest"):
        run(store, (acquires, cands, munis), tmp_path)
    manifests = stage(MemoryStore())
    short = {**BLOCKS, "d": BLOCKS["d"][1:]}
    with pytest.raises(BuildError, match=r"hold 25 states \(26 expected\)"):
        run(store, manifests, tmp_path, blocks=short)
