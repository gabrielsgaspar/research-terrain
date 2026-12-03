"""The platform segments build (idea 0020) on synthetic inputs. Every town and text is made up."""

from __future__ import annotations

import hashlib
import io

import polars as pl
import pytest

from terrain import platforms
from terrain.builds import platform_segments as build_mod
from terrain.builds.polling_place_tenure import BuildError
from terrain.catalog import dataset
from terrain.explore import EXPLORE_LIST, EXPLORE_LIST_NON_AMAZON
from terrain.manifest import MANIFEST_NAME, validate_manifest
from terrain.storage import MemoryStore

DERIVED = "data/derived/platform_segments/"
SEALED = "sealed/outcomes/platform_segments/"
E1, E2, C1 = "2900108", "2900207", "2900306"  # E1, E2 exploration; C1 confirmation
BLOCKS = platforms.blocks(dataset(platforms.ENTRY))  # the catalog's four blocks
TSE = {E1: "33014", E2: "33022", C1: "33030"}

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


def cand(year, town, sq, cargo="11", tipo=2, cd_eleicao=None):
    return {
        "ano_eleicao": year,
        "cd_tipo_eleicao": tipo,
        "cd_eleicao": cd_eleicao or (426 if year == 2020 else 619),
        "sg_uf": "BA",
        "sg_ue": TSE[town],
        "cd_cargo": cargo,
        "sq_candidato": sq,
        "cd_situacao_candidatura": "12",
    }


def candidates() -> pl.DataFrame:
    rows = []
    for y, base in ((2020, "5000"), (2024, "5100")):
        rows += [
            cand(y, E1, f"{base}01"),  # text, two parts
            cand(y, E1, f"{base}02"),  # scanned: no_text
            cand(y, E2, f"{base}03"),  # unreadable
            cand(y, E2, f"{base}04"),  # no PDF
            cand(y, C1, f"{base}05"),  # confirmation half, text
            cand(y, E1, f"{base}06", cargo="13"),  # a councillor: never kept
            cand(y, E1, f"{base}07", tipo=1, cd_eleicao=999),  # a supplementary election
        ]
    rows.append(cand(2016, E1, "4000001"))  # another year: never kept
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
    base = "5000" if year == 2020 else "5100"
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
        pdf_row(year, f"{base}05", 1),
        pdf_row(year, f"{base}06", 1),  # the councillor's PDF matches no mayoral candidacy
    ]
    rows += [
        pdf_row(year, f"{base}01", 3 + i, text="Mais uma parte do plano de governo local. " * 5)
        for i in range(10)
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
        sealed_root=SEALED,
        tmp_dir=work,
        code_commit="abc",
        created_at="2026-12-03T00:00:00+00:00",
    )


def read(store, path) -> pl.DataFrame:
    return pl.read_parquet(io.BytesIO(store.read_bytes(path)))


def by_name(manifest, key="files"):
    return {f["path"].rsplit("/", 1)[-1]: f["path"] for f in manifest[key]}


@pytest.fixture
def built(tmp_path):
    store = MemoryStore()
    manifests = stage(store)
    return store, manifests, run(store, manifests, tmp_path)


def test_manifest_and_split(built):
    store, _, m = built
    assert m["status"] == "created"
    assert validate_manifest(m, stage="build", dataset="platform_segments") == []
    derived, sealed = by_name(m), by_name(m, "sealed_files")
    names = ["candidacies.parquet", "segments_2020.parquet", "segments_2024.parquet"]
    assert sorted(derived) == sorted([*names, "coverage.parquet"])
    assert sorted(sealed) == names
    assert all(p.startswith(SEALED) for p in sealed.values())
    for name in names:
        assert set(read(store, derived[name])["cd_ibge"]) <= {E1, E2}
        assert set(read(store, sealed[name])["cd_ibge"]) == {C1}


def test_candidacies_status(built):
    store, _, m = built
    c = read(store, by_name(m)["candidacies.parquet"])
    assert c.columns == list(build_mod.CANDIDACY_SCHEMA)
    assert c.height == 8  # four exploration-half mayoral candidacies a year
    status = dict(zip(c["sq_candidato"], c["status"], strict=True))
    assert status == {
        "500001": "text", "500002": "no_text", "500003": "unreadable", "500004": "no_pdf",
        "510001": "text", "510002": "no_text", "510003": "unreadable", "510004": "no_pdf",
    }  # fmt: skip
    first = c.filter(pl.col("sq_candidato") == "500001").row(0, named=True)
    assert first["n_pdfs"] == 12 and first["pages"] == 12 and first["segments"] > 0


def test_segments_in_part_order_masked_and_keyed(built):
    store, _, m = built
    s = read(store, by_name(m)["segments_2020.parquet"])
    assert s.columns == list(build_mod.SEGMENT_SCHEMA)
    one = s.filter(pl.col("sq_candidato") == "500001").sort("seg")
    texts = one["text"].to_list()
    assert texts[0] == "Construir galerias de drenagem nos bairros que alagam todo ano."
    first_part2 = next(i for i, t in enumerate(texts) if t.startswith("Segunda parte"))
    assert all("drenagem" not in t for t in texts[first_part2:])
    assert one["seg"].to_list() == list(range(1, one.height + 1))
    assert not s["text"].str.contains(r"\d{11}|123\.456").any()
    assert any("[ID]" in t for t in texts)
    for t, k in zip(s["text"], s["key"], strict=True):
        assert k == hashlib.sha256(" ".join(t.split()).upper()[:600].encode()).hexdigest()


def test_coverage_counts(built):
    store, _, m = built
    cov = read(store, by_name(m)["coverage.parquet"])
    assert cov.columns == list(build_mod.COVERAGE_SCHEMA)
    total = cov.filter((pl.col("uf") == "all") & (pl.col("year") == 2024)).row(0, named=True)
    assert total["candidacies"] == 4 and total["with_pdf"] == 3
    assert (total["text"], total["no_text"], total["unreadable"], total["no_pdf"]) == (1, 1, 1, 1)
    assert total["pdfs"] == 14
    assert "pdfs_unmatched=1" in m["notes"] and "pdfs=16" in m["notes"]


def test_notes_hold_no_text(built):
    _, _, m = built
    for word in ("drenagem", "Defesa", "galerias", "123.456"):
        assert word not in m["notes"]


def test_second_run_unchanged(built, tmp_path):
    store, manifests, m = built
    store.create(m["gcs_prefix"] + MANIFEST_NAME, __import__("json").dumps(m).encode())
    again = run(store, manifests, tmp_path)
    assert again["status"] == "unchanged" and again["gcs_prefix"] == m["gcs_prefix"]


def test_too_few_matched_pdfs_stop(tmp_path):
    store = MemoryStore()
    frame = pdfs(2020).with_columns(pl.lit("999999").alias("sq_candidato"))
    manifests = stage(store, years_pdfs={2020: frame})
    with pytest.raises(BuildError, match="2020: 0 of 16 PDFs match"):
        run(store, manifests, tmp_path)
    assert not store.list(DERIVED) and not store.list(SEALED)


def test_an_unmasked_identifier_stops(tmp_path, monkeypatch):
    store = MemoryStore()
    manifests = stage(store)
    monkeypatch.setattr(build_mod.platformtext, "mask", lambda text: text)
    with pytest.raises(BuildError, match="ID-shaped"):
        run(store, manifests, tmp_path)
    assert not store.list(DERIVED) and not store.list(SEALED)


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


def test_missing_year_or_block_stops(tmp_path):
    store = MemoryStore()
    acquires, cands, munis = stage(store)
    del acquires[2024]["c"]
    with pytest.raises(BuildError, match="no tse_platforms_2024_c manifest"):
        run(store, (acquires, cands, munis), tmp_path)
    del acquires[2020]
    with pytest.raises(BuildError, match="no tse_platforms_2020_a manifest"):
        run(store, (acquires, cands, munis), tmp_path)


def test_block_files_must_be_its_states(tmp_path):
    store = MemoryStore()
    acquires, cands, munis = stage(store)
    a = acquires[2024]["a"]
    a["files"] = [f for f in a["files"] if not f["path"].endswith("_MG.parquet")]
    with pytest.raises(BuildError, match="tse_platforms_2024_a: state files .*: MG"):
        run(store, (acquires, cands, munis), tmp_path)
    acquires, cands, munis = stage(MemoryStore())
    b = acquires[2020]["b"]
    b["files"].append(dict(b["files"][0]))  # AL twice
    with pytest.raises(BuildError, match="tse_platforms_2020_b: state files .*: AL"):
        run(store, (acquires, cands, munis), tmp_path)
    acquires[2020]["b"]["dataset"] = "tse_platforms_2020_c"
    with pytest.raises(BuildError, match="the manifest is for tse_platforms_2020_c"):
        run(store, (acquires, cands, munis), tmp_path)


def test_blocks_must_hold_the_26_states_once(tmp_path):
    store = MemoryStore()
    manifests = stage(store)
    short = {**BLOCKS, "d": BLOCKS["d"][1:]}
    with pytest.raises(BuildError, match=r"hold 25 states \(26 expected\)"):
        run(store, manifests, tmp_path, blocks=short)
    twice = {**BLOCKS, "d": [*BLOCKS["d"], "MG"]}
    with pytest.raises(BuildError, match="in two blocks: MG"):
        run(store, manifests, tmp_path, blocks=twice)
