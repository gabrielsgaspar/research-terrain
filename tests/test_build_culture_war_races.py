"""The culture-war race panel (idea 0024) on the incumbency panel's synthetic world.

The world is `test_build_mayor_incumbency_panel`'s: R1 and C1 are in the exploration half, the
rest go to sealed; elections 2016 and 2020 with 2024 after. Its incumbency panel is built
first, here, and read as this build's input. Platforms are made up here: every text is
invented, and all PDFs sit in RO's file of block d (the other states' files are empty).
"""

from __future__ import annotations

import io
import json

import polars as pl
import pytest
import test_build_mayor_incumbency_panel as world

from terrain import platforms
from terrain.builds import culture_war_races as cwr
from terrain.builds.culture_war_races import BuildError, build
from terrain.catalog import dataset
from terrain.manifest import MANIFEST_NAME, validate_manifest
from terrain.storage import MemoryStore

R1, R2, C1 = world.R1, world.R2, world.C1
DERIVED = "data/derived/culture_war_races/"
SEALED = "sealed/outcomes/culture_war_races/"
BLOCKS = platforms.blocks(dataset(platforms.ENTRY))
HOME = "d"  # RO's block: every PDF goes in platforms_<year>_RO.parquet

FILLER = "Ampliar o atendimento das unidades de saúde em todos os bairros da cidade. " * 3
CW_TEXT = "Combater a ideologia de gênero nas escolas municipais com firmeza.\n" + FILLER
CW_TWO = (
    "Somos contra o aborto em todas as suas formas e situações.\n"
    "Defesa da família tradicional e dos valores cristãos na cidade.\n" + FILLER
)
PLAIN = "Pavimentar as ruas do centro e dos bairros com drenagem adequada.\n" + FILLER

# (year, sq, kind): kind is a text, "scanned" (no_text) or "unreadable". No row: no_pdf.
PLATFORMS = {
    2016: [
        ("m1", CW_TEXT),  # R1 finalist, party 10
        ("m2", PLAIN),  # R1 finalist, party 20 (CPF B)
        ("m3", CW_TWO),  # R1 third candidate, party 30
        ("m9", CW_TEXT),  # C1 finalist, party 30; m10 has no PDF
        ("m4", CW_TEXT),  # R2 (sealed)
        ("m6", PLAIN),
    ],
    2020: [
        ("n1", CW_TEXT),  # R1, party 10 (CPF C)
        ("n2", PLAIN),  # R1, party 20 (CPF B: m2 again)
        ("p1", "unreadable"),  # C1, party 25 (CPF E)
        ("p2", "scanned"),  # C1, party 13
        ("n3", PLAIN),  # R2 (sealed)
        ("n4", CW_TEXT),
    ],
    2024: [
        ("s1", CW_TEXT),  # R1, party 10 (CPF C: n1 again)
        ("s2", PLAIN),  # R1, party 13
        ("r1", CW_TEXT),  # C1, party 44 (DEM's successor; CPF E: p1 again)
        ("r2", PLAIN),  # C1, party 65 (federation 2, with 13)
        ("t1", PLAIN),  # R2 (sealed)
    ],
}


def pdf_row(year: int, sq: str, kind: str) -> dict:
    ok = kind != "unreadable"
    text = "" if kind in ("scanned", "unreadable") else kind
    return {
        "year": year,
        "uf": "RO",
        "member": f"RO/{year}RO{sq}.pdf",
        "sq_candidato": sq,
        "part": 1,
        "pdf_bytes": 100,
        "pdf_sha256": "0" * 64,
        "pages": 1 if ok else 0,
        "pages_read": 1 if ok else 0,
        "pages_failed": 0,
        "chars": len("".join(text.split())),
        "status": "ok" if ok else "unreadable",
        "text": text,
    }


def pdf_frame(year: int, platforms_: dict | None = None) -> pl.DataFrame:
    rows = [pdf_row(year, sq, kind) for sq, kind in (platforms_ or PLATFORMS)[year]]
    return pl.DataFrame(rows, schema=platforms.SCHEMA, orient="row")


def stage_platforms(store: MemoryStore, platforms_: dict | None = None) -> dict:
    empty = world.parquet(pl.DataFrame(schema=platforms.SCHEMA))
    acquires: dict[int, dict[str, dict]] = {}
    for y in cwr.YEARS:
        full = world.parquet(pdf_frame(y, platforms_))
        acquires[y] = {}
        for b, ufs in BLOCKS.items():
            prefix = f"data/raw/tse/platforms/{y}/{b}/2026-12-04/"
            files = []
            for uf in ufs:
                blob = full if (b == HOME and uf == "RO") else empty
                path = prefix + platforms.output_name(y, uf)
                store.create(path, blob)
                files.append(world.entry(path, blob))
            acquires[y][b] = {
                "dataset": platforms.target(y, b),
                "gcs_prefix": prefix,
                "files": files,
            }
    return acquires


def stage(tmp_path, platforms_: dict | None = None):
    store = MemoryStore()
    manifests = world.stage(store)
    panel = world.run(store, manifests, tmp_path / "panel")
    results, candidates, parties = manifests[0], manifests[1], manifests[2]
    return store, [stage_platforms(store, platforms_), results, candidates, parties, panel]


def run(store, inputs, tmp_path, **kwargs):
    tmp = tmp_path / "work"
    tmp.mkdir(parents=True, exist_ok=True)
    options = {"min_runners_with_pdf": 0.3}
    options.update(kwargs)
    return build(
        store,
        *inputs,
        blocks=options.pop("blocks", BLOCKS),
        derived_root=DERIVED,
        sealed_root=SEALED,
        tmp_dir=tmp,
        code_commit="abc",
        created_at="2026-12-04T00:00:00+00:00",
        **options,
    )


@pytest.fixture
def built(tmp_path):
    store, inputs = stage(tmp_path)
    return store, run(store, inputs, tmp_path), inputs


def read(store, path) -> pl.DataFrame:
    return pl.read_parquet(io.BytesIO(store.read_bytes(path)))


def by_name(manifest, key="files"):
    return {f["path"].rsplit("/", 1)[-1]: f["path"] for f in manifest[key]}


def whole(store, manifest, e) -> pl.DataFrame:
    name = cwr.output_name(e)
    paths = [f["path"] for f in manifest["files"] + manifest["sealed_files"]]
    return pl.concat([read(store, p) for p in paths if p.endswith("/" + name)])


def row(table, cd_ibge, party) -> dict:
    found = table.filter((pl.col("cd_ibge") == cd_ibge) & (pl.col("party") == party))
    assert found.height == 1
    return found.to_dicts()[0]


# --- Rows and split


def test_manifest_split_and_schema(built):
    store, m, _ = built
    assert m["status"] == "created"
    assert validate_manifest(m, stage="build", dataset="culture_war_races") == []
    derived, sealed = by_name(m), by_name(m, "sealed_files")
    assert sorted(derived) == ["coverage.parquet", "races_2016.parquet", "races_2020.parquet"]
    assert sorted(sealed) == ["races_2016.parquet", "races_2020.parquet"]
    assert all(p.startswith(SEALED) for p in sealed.values())
    for name in ("races_2016.parquet", "races_2020.parquet"):
        d, s = read(store, derived[name]), read(store, sealed[name])
        assert d.schema == pl.Schema(cwr.SCHEMA)
        assert set(d["cd_ibge"]) == {R1, C1}
        assert not set(s["cd_ibge"]) & {R1, C1}


def test_rows_are_the_incumbency_panels(built):
    store, m, inputs = built
    for e in (2016, 2020):
        mine = whole(store, m, e).select("cd_ibge", "party", "margin").sort("cd_ibge", "party")
        panel = world.whole(store, inputs[4], e).select("cd_ibge", "party", "margin")
        assert mine.equals(panel.sort("cd_ibge", "party"))


# --- The finalist's platform


def test_finalist_platforms(built):
    store, m, _ = built
    t = whole(store, m, 2016)
    m1, m2, m10 = row(t, R1, "10"), row(t, R1, "20"), row(t, C1, "25")
    assert (m1["fin_status"], m1["fin_cw_segments"], m1["fin_cw_themes"]) == ("text", 1, "gender")
    assert m1["fin_segments"] >= 2 and m1["win"] is True
    assert (m2["fin_status"], m2["fin_cw_segments"], m2["fin_cw_themes"]) == ("text", 0, "")
    assert (m10["fin_status"], m10["fin_segments"], m10["fin_cw_themes"]) == ("no_pdf", 0, "")
    t20 = whole(store, m, 2020)
    assert row(t20, C1, "25")["fin_status"] == "unreadable"
    assert row(t20, C1, "13")["fin_status"] == "no_text"


# --- Rivals at e


def test_rivals_now_are_the_other_parties_of_the_race(built):
    store, m, _ = built
    t = whole(store, m, 2016)
    m1, m2 = row(t, R1, "10"), row(t, R1, "20")
    # m1's rivals: m2 (plain) and m3 (two culture-war segments, abortion and family)
    assert (m1["rivals_now_candidacies"], m1["rivals_now_text"]) == (2, 2)
    assert (m1["rivals_now_cw_segments"], m1["rivals_now_cw_platforms"]) == (2, 1)
    # m2's rivals: m1 and m3, both culture-war
    assert (m2["rivals_now_cw_segments"], m2["rivals_now_cw_platforms"]) == (3, 2)
    c1 = row(t, C1, "30")  # m9's only rival, m10, has no PDF
    assert (c1["rivals_now_candidacies"], c1["rivals_now_text"], c1["rivals_now_segments"]) == (
        1,
        0,
        0,
    )


# --- Rivals at e+4


def test_rivals_next_leave_out_the_party_and_the_finalist(built):
    store, m, _ = built
    t = whole(store, m, 2016)
    # m2 (party 20, CPF B) at 2020: n1 (10, culture-war) is a rival; n2 is party 20 and B.
    m2 = row(t, R1, "20")
    assert m2["held_next"] is True
    assert (m2["rivals_next_candidacies"], m2["rivals_next_cw_platforms"]) == (1, 1)
    # m1 (party 10) at 2020: n2 (20, plain) only.
    m1 = row(t, R1, "10")
    assert (m1["rivals_next_candidacies"], m1["rivals_next_cw_segments"]) == (1, 0)
    # m9 (30) at 2020 in C1: p1 (unreadable) and p2 (scanned): two rivals, no text.
    m9 = row(t, C1, "30")
    assert (m9["rivals_next_candidacies"], m9["rivals_next_text"]) == (2, 0)
    assert m9["rivals_next_segments"] == 0


def test_rivals_next_follow_mergers_and_federations(built):
    store, m, _ = built
    t = whole(store, m, 2020)
    # p1: party 25 (DEM) is 44 by 2024, so r1 (44, also the same person) is not a rival;
    # r2 (65) is.
    p1 = row(t, C1, "25")
    assert (p1["rivals_next_candidacies"], p1["rivals_next_cw_platforms"]) == (1, 0)
    # p2: party 13 is in federation 2 with 65 in 2024, so r2 is not a rival; r1 (44) is.
    p2 = row(t, C1, "13")
    assert (p2["rivals_next_candidacies"], p2["rivals_next_cw_platforms"]) == (1, 1)
    # n1 (10, CPF C) in R1: s1 is party 10 and C; s2 (13) is the rival.
    n1 = row(t, R1, "10")
    assert (n1["rivals_next_candidacies"], n1["rivals_next_cw_platforms"]) == (1, 0)
    n2 = row(t, R1, "20")
    assert (n2["rivals_next_candidacies"], n2["rivals_next_cw_platforms"]) == (2, 1)


# --- Coverage and notes


def test_coverage_counts_the_exploration_runners(built):
    store, m, _ = built
    cov = read(store, by_name(m)["coverage.parquet"])
    assert cov.schema == pl.Schema(cwr.COVERAGE_SCHEMA)
    y16 = cov.filter(pl.col("year") == 2016).row(0, named=True)
    # R1: m1, m2, m3 (text); C1: m9 (text), m10 (no PDF)
    assert (y16["candidacies"], y16["with_pdf"], y16["text"], y16["no_pdf"]) == (5, 4, 4, 1)
    y20 = cov.filter(pl.col("year") == 2020).row(0, named=True)
    assert (y20["text"], y20["no_text"], y20["unreadable"]) == (2, 1, 1)
    assert sorted(cov["year"].to_list()) == [2016, 2020, 2024]


def test_notes_hold_treatment_counts_and_no_text(built):
    _, m, _ = built
    notes = m["notes"]
    assert "E2016 explore: finalists=4, finalists_text=3, finalists_cw=2" in notes
    assert "races_one_cw=2, races_one_cw_within_0.135=0, races_two_cw=0" in notes
    assert "finalists_theme_gender=2" in notes
    assert "rivals_next_cw" not in notes
    for word in ("ideologia", "aborto", "Pavimentar", "saúde"):
        assert word not in notes


def test_second_run_unchanged(built, tmp_path):
    store, m, inputs = built
    store.create(m["gcs_prefix"] + MANIFEST_NAME, json.dumps(m).encode())
    again = run(store, inputs, tmp_path)
    assert again["status"] == "unchanged" and again["gcs_prefix"] == m["gcs_prefix"]


# --- Checks


def test_too_few_runners_with_a_pdf_stop(tmp_path):
    store, inputs = stage(tmp_path)
    with pytest.raises(BuildError, match="2016: 6 of 13 round-1 mayoral candidacies"):
        run(store, inputs, tmp_path, min_runners_with_pdf=0.9)
    assert not store.list(DERIVED) and not store.list(SEALED)


def test_a_missing_block_stops(tmp_path):
    store, inputs = stage(tmp_path)
    del inputs[0][2016]["b"]
    with pytest.raises(BuildError, match="no tse_platforms_2016_b manifest"):
        run(store, inputs, tmp_path)


def test_rows_unlike_the_panels_stop(tmp_path):
    store, inputs = stage(tmp_path)
    panel = inputs[4]
    path = next(f["path"] for f in panel["files"] if f["path"].endswith("/panel_2016.parquet"))
    frame = read(store, path).with_columns(pl.col("margin") + 0.01)
    blob = world.parquet(frame)
    new_path = path.replace("/panel_2016.parquet", "/x/panel_2016.parquet")
    store.create(new_path, blob)
    panel["files"] = [
        world.entry(new_path, blob) if f["path"] == path else f for f in panel["files"]
    ]
    with pytest.raises(BuildError, match="2016: the rows are not the incumbency panel's"):
        run(store, inputs, tmp_path)
    assert not store.list(DERIVED) and not store.list(SEALED)


def test_check_table_refuses_an_identifier_and_impossible_counts():
    good = {c: [0] for c, t in cwr.SCHEMA.items() if t == pl.Int64}
    base = pl.DataFrame(
        {
            **good,
            "cd_ibge": [R1],
            "party": ["10"],
            "margin": [0.1],
            "win": [True],
            "fin_status": ["text"],
            "fin_cw_themes": [""],
            "held_next": [True],
        }
    ).select([pl.col(c).cast(t) for c, t in cwr.SCHEMA.items()])
    cwr.check_table(2016, base)
    with pytest.raises(BuildError, match="11-, 12- or 14-digit"):
        cwr.check_table(2016, base.with_columns(pl.lit("123456789012").alias("party")))
    with pytest.raises(BuildError, match="more culture-war segments"):
        cwr.check_table(2016, base.with_columns(pl.lit(2, dtype=pl.Int64).alias("fin_cw_segments")))
    with pytest.raises(BuildError, match="below 0"):
        cwr.check_table(2016, base.with_columns(pl.lit(-1, dtype=pl.Int64).alias("fin_segments")))
