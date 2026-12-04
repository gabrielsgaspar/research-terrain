"""The platform adaptation measure (idea 0020, decision 0018) on synthetic inputs.

Every town, candidacy and sentence is made up. Five sentence templates, one per class, with
words no other class uses, so a classifier trained on a few labels separates them.
"""

from __future__ import annotations

import hashlib
import io
import json

import polars as pl
import pytest
import yaml

from terrain import adaptlabels, platforms, platformtext
from terrain.builds import platform_adaptation as pa
from terrain.builds.polling_place_tenure import BuildError
from terrain.catalog import dataset
from terrain.explore import EXPLORE_LIST, EXPLORE_LIST_NON_AMAZON
from terrain.manifest import MANIFEST_NAME, validate_manifest
from terrain.storage import MemoryStore

DERIVED = "data/derived/platform_adaptation/"
SEALED = "sealed/outcomes/platform_adaptation/"
E1, E2, C1 = "2900108", "2900207", "2900306"  # E1, E2 exploration; C1 confirmation
TSE = {E1: "33014", E2: "33022", C1: "33030"}
BLOCKS = platforms.blocks(dataset(platforms.ENTRY))  # the catalog's four blocks
TEMPLATES = {
    "ADAPT_SPECIFIC": (
        "Construir galerias de drenagem e contenção de encostas no bairro {n} contra alagamentos."
    ),
    "ADAPT_GENERIC": (
        "Enfrentar as mudanças climáticas e tornar a cidade resiliente na região {n} do município."
    ),
    "RELIEF": "Apoiar as famílias desabrigadas pela enchente da vila {n} com auxílio e aluguel.",
    "ENV_OTHER": (
        "Ampliar a coleta seletiva e a reciclagem de resíduos no setor {n} com educação ambiental."
    ),
    "NONE": "Construir uma escola de ensino fundamental e uma creche no loteamento {n} da cidade.",
}


def sentences(numbers, classes=tuple(TEMPLATES)):
    return [(c, TEMPLATES[c].format(n=n)) for n in numbers for c in classes]


def platform(numbers, classes=tuple(TEMPLATES)):
    return "\n".join("• " + s for _, s in sentences(numbers, classes))


def parquet(frame):
    buf = io.BytesIO()
    frame.write_parquet(buf)
    return buf.getvalue()


def entry(path, blob):
    return {"path": path, "sha256": hashlib.sha256(blob).hexdigest(), "bytes": len(blob)}


def cand(year, town, sq):
    return {
        "ano_eleicao": year, "cd_tipo_eleicao": 2, "cd_eleicao": 426 if year == 2020 else 619,
        "sg_uf": "BA", "sg_ue": TSE[town], "cd_cargo": "11", "sq_candidato": sq,
        "cd_situacao_candidatura": "12",
    }  # fmt: skip


CANDS = [
    (2020, E1, "500001", platform(range(1, 13))),  # the labelled platform
    (2020, E2, "500002", None),  # no PDF
    (2020, C1, "500003", platform(range(30, 36))),  # confirmation half
    (2024, E1, "510001", platform(range(13, 17), ("ADAPT_SPECIFIC", "NONE"))),
    (2024, E2, "510002", platform(range(17, 21), ("NONE", "ENV_OTHER"))),
    (2024, C1, "510003", platform(range(36, 40))),
]


def pdfs(year):
    rows = []
    for y, _, sq, text in CANDS:
        if y != year or text is None:
            continue
        rows.append(
            {
                "year": y, "uf": "BA", "member": f"BA/{y}BA{sq}_01.pdf", "sq_candidato": sq,
                "part": 1, "pdf_bytes": 100, "pdf_sha256": "0" * 64, "pages": 1,
                "pages_read": 1, "pages_failed": 0, "chars": len("".join(text.split())),
                "status": "ok", "text": text,
            }
        )  # fmt: skip
    return pl.DataFrame(rows, schema=platforms.SCHEMA, orient="row")


def write_refs(tmp_path, *, second=12, codebook_text="codebook v1", drop=0, extra=0):
    codebook = tmp_path / "codebook.md"
    codebook.write_text(codebook_text, encoding="utf-8")
    labelled = sentences(range(1, 13))
    labels = {}
    for i, (cls, text) in enumerate(labelled):
        if i < drop:
            continue
        e = {"class": cls}
        if i < second:
            e["second"] = cls
        labels[platformtext.text_key(text)] = e
    for i in range(extra):  # keys of texts no platform holds
        labels[hashlib.sha256(f"x{i}".encode()).hexdigest()] = {"class": "NONE"}
    doc = {
        "model": "test-model",
        "date": "2026-12-04",
        "codebook_sha256": hashlib.sha256(b"codebook v1").hexdigest(),
        "seed": adaptlabels.SEED,
        "labels": labels,
    }
    path = tmp_path / "labels.yaml"
    path.write_text(yaml.safe_dump(doc), encoding="utf-8")
    return path, codebook


def stage(store):
    store.create(EXPLORE_LIST, b"code_ibge\n1100015\n")
    store.create(EXPLORE_LIST_NON_AMAZON, f"code_ibge\n{E1}\n{E2}\n".encode())

    def put(path, blob):
        store.create(path, blob)
        return entry(path, blob)

    acquires: dict[int, dict[str, dict]] = {}
    empty = parquet(pl.DataFrame(schema=platforms.SCHEMA))
    for y in (2020, 2024):
        blob = parquet(pdfs(y))
        acquires[y] = {}
        for b, ufs in BLOCKS.items():  # every PDF in BA's file, the other states empty
            p = f"data/raw/tse/platforms/{y}/{b}/2026-12-03/"
            acquires[y][b] = {
                "dataset": platforms.target(y, b),
                "gcs_prefix": p,
                "files": [
                    put(p + f"platforms_{y}_{uf}.parquet", blob if uf == "BA" else empty)
                    for uf in ufs
                ],
            }
    munis = pl.DataFrame(
        [(c, TSE[c], "BA", f"Cidade {i}") for i, c in enumerate((E1, E2, C1))],
        schema=["cd_ibge", "cd_tse", "uf", "name_ibge"], orient="row",
    )  # fmt: skip
    cands = pl.DataFrame([cand(y, t, sq) for y, t, sq, _ in CANDS])
    cp, mp = "data/derived/tse_candidates/c1/", "data/derived/municipalities/m1/"
    return (
        acquires,
        {"dataset": "tse_candidates", "gcs_prefix": cp,
         "files": [put(cp + "candidates.parquet", parquet(cands))]},
        {"dataset": "municipalities", "gcs_prefix": mp,
         "files": [put(mp + "municipalities.parquet", parquet(munis))]},
    )  # fmt: skip


def run(store, manifests, tmp_path, refs):
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    labels, codebook = refs
    return pa.build(
        store, *manifests, blocks=BLOCKS, labels_path=labels, codebook_path=codebook,
        derived_root=DERIVED, sealed_root=SEALED, tmp_dir=work, code_commit="abc",
        created_at="2026-12-04T00:00:00+00:00",
    )  # fmt: skip


def read(store, path):
    return pl.read_parquet(io.BytesIO(store.read_bytes(path)))


def by_name(m, key="files"):
    return {f["path"].rsplit("/", 1)[-1]: f["path"] for f in m[key]}


@pytest.fixture
def built(tmp_path):
    store = MemoryStore()
    manifests = stage(store)
    refs = write_refs(tmp_path)
    return store, manifests, refs, run(store, manifests, tmp_path, refs)


def test_manifest_files_and_split(built):
    store, _, _, m = built
    assert m["status"] == "created"
    assert validate_manifest(m, stage="build", dataset="platform_adaptation") == []
    assert sorted(by_name(m)) == [
        "candidacies.parquet", "quality.json",
        "segment_classes_2020.parquet", "segment_classes_2024.parquet",
    ]  # fmt: skip
    assert sorted(by_name(m, "sealed_files")) == ["candidacies.parquet"]
    explore = read(store, by_name(m)["candidacies.parquet"])
    sealed = read(store, by_name(m, "sealed_files")["candidacies.parquet"])
    assert set(explore["cd_ibge"]) == {E1, E2} and set(sealed["cd_ibge"]) == {C1}


def test_quality(built):
    store, _, _, m = built
    q = json.loads(store.read_bytes(by_name(m)["quality.json"]))
    assert q["labels"] == 60 and q["second_pass"] == 12
    assert q["kappa_classes"] == pytest.approx(1.0) and q["kappa_groups"] == pytest.approx(1.0)
    assert q["label_counts"] == dict.fromkeys(sorted(TEMPLATES), 12)
    assert q["cv_macro_f1"] > 0.95 and set(q["cv_f1_by_class"]) == set(adaptlabels.CLASSES)
    assert q["cv_macro_f1_groups"] > 0.95
    assert set(q["cv_f1_by_group"]) == set(adaptlabels.GROUP_NAMES)
    assert q["cv_f1_specific"] == q["cv_f1_by_class"]["ADAPT_SPECIFIC"]
    assert q["cv_f1_green"] > 0.95 and "cv_f1_green=" in m["notes"]
    assert q["measure"].startswith("model-only")
    assert q["model"] == "test-model" and q["seed"] == adaptlabels.SEED
    assert m["notes"].startswith("model-only measure")
    assert "cv_macro_f1_groups=" in m["notes"] and "kappa_classes=1.0" in m["notes"]


def test_candidacy_measure(built):
    store, _, _, m = built
    c = read(store, by_name(m)["candidacies.parquet"])
    assert c.columns == list(pa.CANDIDACY_SCHEMA)
    row = {r["sq_candidato"]: r for r in c.to_dicts()}
    assert row["500001"]["segments"] == 60 and row["500001"]["n_adapt_specific"] == 12
    assert row["500001"]["share_relief"] == pytest.approx(0.2) and row["500001"]["any_specific"]
    # unlabelled platforms, classified by the trained classifier
    assert row["510001"]["n_adapt_specific"] == 4 and row["510001"]["n_none"] == 4
    assert row["510002"]["any_specific"] is False and row["510002"]["n_env_other"] == 4
    assert row["500002"]["status"] == "no_pdf" and row["500002"]["segments"] == 0
    assert row["500002"]["share_none"] is None and row["500002"]["any_specific"] is None
    counts = c.select(pl.sum_horizontal(*pa.COUNT_COLUMNS)).to_series()
    assert (counts == c["segments"]).all()
    sealed = read(store, by_name(m, "sealed_files")["candidacies.parquet"])
    assert sealed.filter(pl.col("sq_candidato") == "500003")["n_adapt_specific"].item() == 6


def test_segment_classes_have_keys_not_text(built):
    store, _, _, m = built
    s = read(store, by_name(m)["segment_classes_2024.parquet"])
    assert s.columns == list(pa.SEGMENT_SCHEMA) and "text" not in s.columns
    assert set(s["cd_ibge"]) == {E1, E2} and s.height == 16
    for path in [*by_name(m).values(), *by_name(m, "sealed_files").values()]:
        assert b"galerias" not in store.read_bytes(path)


def test_second_run_unchanged(built, tmp_path):
    store, manifests, refs, m = built
    store.create(m["gcs_prefix"] + MANIFEST_NAME, json.dumps(m).encode())
    again = run(store, manifests, tmp_path, refs)
    assert again["status"] == "unchanged" and again["gcs_prefix"] == m["gcs_prefix"]


def test_new_labels_give_a_new_folder(built, tmp_path):
    store, manifests, _, m = built
    other = tmp_path / "other"
    other.mkdir()
    again = run(store, manifests, tmp_path, write_refs(other, second=6))
    assert again["status"] == "created" and again["gcs_prefix"] != m["gcs_prefix"]


def test_labels_of_another_codebook_stop(tmp_path):
    store = MemoryStore()
    labels, codebook = write_refs(tmp_path)
    codebook.write_text("codebook v2", encoding="utf-8")
    with pytest.raises(BuildError, match="another codebook"):
        run(store, stage(store), tmp_path, (labels, codebook))
    assert not store.list(DERIVED) and not store.list(SEALED)


def test_labelled_keys_missing_from_the_segments_stop(tmp_path):
    store = MemoryStore()
    refs = write_refs(tmp_path, extra=2)  # 2 of 62 keys match no segment
    with pytest.raises(BuildError, match="2 of 62 labelled keys"):
        run(store, stage(store), tmp_path, refs)
    assert not store.list(DERIVED) and not store.list(SEALED)


def test_a_text_in_an_output_stops(tmp_path):
    p = tmp_path / "x.parquet"
    pl.DataFrame({"t": ["Construir galerias de drenagem e contenção de encostas"]}).write_parquet(
        p, compression="uncompressed"
    )
    with pytest.raises(BuildError, match="holds a segment text"):
        pa.check_no_text([p], ["Construir galerias de drenagem e contenção de encostas"])


def test_green_f1_merges_classes():
    truth = ["ADAPT_SPECIFIC", "ENV_OTHER", "ADAPT_GENERIC", "RELIEF", "NONE", "NONE"]
    # ADAPT_SPECIFIC read as ENV_OTHER stays green; one green missed, one NONE read as green
    predicted = ["ENV_OTHER", "ENV_OTHER", "NONE", "RELIEF", "ADAPT_GENERIC", "NONE"]
    # 2 true positives, 1 false positive, 1 false negative: F1 = 2 * 2 / (2 * 2 + 1 + 1)
    assert pa.green_f1(truth, predicted) == pytest.approx(4 / 6)
    assert pa.green_f1(truth, truth) == pytest.approx(1.0)
