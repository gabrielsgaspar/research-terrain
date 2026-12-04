"""The municipal neighbours build (idea 0026) on a small planted map."""

from __future__ import annotations

import hashlib
import io
import zipfile

import numpy as np
import polars as pl
import pytest
import shapefile
import shapely

from terrain.builds import municipal_neighbours as mn
from terrain.builds.polling_place_tenure import BuildError
from terrain.manifest import MANIFEST_NAME, validate_manifest
from terrain.storage import MemoryStore

DERIVED = "data/derived/municipal_neighbours/"
A, B, C, D, E, F, G = "2900108", "2900207", "2900306", "2900405", "2900504", "2900603", "3100104"

# A 2 x 2 block of unit squares (A B / C D), a town touching D at one corner only (E), a
# town 0.00005 degrees from B (a sliver gap, still a neighbour: F) and an island (G).
TOWNS = {
    A: [(0, 1, 1, 2)],
    B: [(1, 1, 2, 2)],
    C: [(0, 0, 1, 1)],
    D: [(1, 0, 2, 1)],
    E: [(2, -1, 3, 0)],
    F: [(2.00005, 1, 3, 2)],
    G: [(10, 10, 11, 11), (12, 10, 13, 11)],  # two parts, far from everyone
}


def square(x0, y0, x1, y1):
    return [(x0, y0), (x0, y1), (x1, y1), (x1, y0), (x0, y0)]


def boundaries_zip(towns, tmp_path, lagoon=False):
    base = tmp_path / "shp" / "BR_Municipios_2024"
    base.parent.mkdir(exist_ok=True)
    with shapefile.Writer(str(base), shapeType=shapefile.POLYGON, encoding="utf-8") as w:
        w.field("CD_MUN", "C", 7)
        for code, boxes in towns.items():
            w.poly([square(*b) for b in boxes])
            w.record(code)
        if lagoon:  # a lagoon between C and the far right: never a municipality
            w.poly([square(1, -1, 2, 0)])
            w.record("4300001")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for ext in ("shp", "shx", "dbf"):
            zf.write(f"{base}.{ext}", f"BR_Municipios_2024.{ext}")
    return buf.getvalue()


def entry(path, blob):
    return {"path": path, "sha256": hashlib.sha256(blob).hexdigest(), "bytes": len(blob)}


def stage(store, tmp_path, towns=TOWNS, codes=None, lagoon=False):
    def put(path, blob):
        store.create(path, blob)
        return entry(path, blob)

    bp, mp = "data/raw/ibge/boundaries_2024/2026-01-01/", "data/derived/municipalities/m1/"
    munis = io.BytesIO()
    pl.DataFrame({"cd_ibge": sorted(towns) if codes is None else codes}).write_parquet(munis)
    return (
        {"dataset": "ibge_boundaries_2024", "gcs_prefix": bp,
         "files": [put(bp + "BR_Municipios_2024.zip", boundaries_zip(towns, tmp_path, lagoon))]},
        {"dataset": "municipalities", "gcs_prefix": mp,
         "files": [put(mp + "municipalities.parquet", munis.getvalue())]},
    )  # fmt: skip


def run(store, manifests, tmp_path):
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    return mn.build(
        store,
        *manifests,
        derived_root=DERIVED,
        tmp_dir=work,
        code_commit="abc",
        created_at="2026-12-04T00:00:00+00:00",
    )


def read(store, m, tmp_path):
    local = tmp_path / "n.parquet"
    store.download(m["gcs_prefix"] + mn.NEIGHBOURS_FILE, local)
    return pl.read_parquet(local)


def neighbours_of(frame, code):
    return sorted(frame.filter(pl.col("cd_ibge") == code)["cd_ibge_neighbour"].to_list())


@pytest.fixture
def built(tmp_path):
    store = MemoryStore()
    manifests = stage(store, tmp_path)
    m = run(store, manifests, tmp_path)
    return store, manifests, m, read(store, m, tmp_path)


def test_manifest(built):
    _, _, m, _ = built
    assert m["status"] == "created" and m["gcs_prefix"].startswith(DERIVED)
    assert validate_manifest(m, stage="build", dataset="municipal_neighbours") == []
    assert [f["path"].rsplit("/", 1)[-1] for f in m["files"]] == [mn.NEIGHBOURS_FILE]
    assert "municipalities=7, touch_degrees=0.0001" in m["notes"]
    assert "with no neighbour=1" in m["notes"]


def test_edges_corners_slivers_and_islands(built):
    _, _, _, frame = built
    assert frame.schema == mn.SCHEMA
    assert neighbours_of(frame, A) == [B, C, D]  # D at a corner
    assert neighbours_of(frame, B) == [A, C, D, F]  # F across a 0.00005 degree gap
    assert neighbours_of(frame, D) == [A, B, C, E, F]  # E at a corner, F at a corner
    assert neighbours_of(frame, E) == [D]
    assert neighbours_of(frame, G) == []  # an island of two parts


def test_symmetric_sorted_no_self(built):
    _, _, _, frame = built
    pairs = set(zip(frame["cd_ibge"], frame["cd_ibge_neighbour"], strict=True))
    assert all((b, a) in pairs for a, b in pairs)
    assert all(a != b for a, b in pairs)
    assert frame.height == len(pairs)
    assert frame.sort("cd_ibge", "cd_ibge_neighbour").equals(frame)


def test_lagoon_is_not_a_bridge(tmp_path):
    towns = {A: [(0, 0, 1, 1)], B: [(2, 0, 3, 1)]}  # the lagoon touches neither
    store = MemoryStore()
    m = run(store, stage(store, tmp_path, towns=towns, lagoon=True), tmp_path)
    frame = read(store, m, tmp_path)
    assert frame.height == 0 and "4300001" not in m["notes"]


def test_a_gap_wider_than_the_tolerance_is_not_a_border(tmp_path):
    towns = {A: [(0, 0, 1, 1)], B: [(1.001, 0, 2, 1)], C: [(0, 1, 1, 2)]}
    store = MemoryStore()
    m = run(store, stage(store, tmp_path, towns=towns), tmp_path)
    frame = read(store, m, tmp_path)
    assert neighbours_of(frame, A) == [C] and neighbours_of(frame, B) == []


def test_too_many_isolated_stop_with_a_profile(tmp_path, monkeypatch):
    seen = {}
    monkeypatch.setattr(mn, "MAX_ISOLATED", 0)
    monkeypatch.setattr(mn, "write_profile", lambda check, counts: seen.update(counts))
    store = MemoryStore()
    with pytest.raises(BuildError, match="1 municipalities have no neighbour"):
        run(store, stage(store, tmp_path), tmp_path)
    assert not store.list(DERIVED)
    assert seen == {("all", "ok"): 6, ("all", "empty"): 1}


def test_a_municipality_without_a_polygon_stops(tmp_path):
    store = MemoryStore()
    manifests = stage(store, tmp_path, codes=[*sorted(TOWNS), "5300108"])
    with pytest.raises(BuildError, match="1 municipalities have no polygon"):
        run(store, manifests, tmp_path)


def test_second_run_unchanged(built, tmp_path):
    store, manifests, m, _ = built
    store.create(m["gcs_prefix"] + MANIFEST_NAME, b"{}")
    assert run(store, manifests, tmp_path)["status"] == "unchanged"


@pytest.mark.parametrize("seed", range(5))
def test_pairs_match_a_brute_force_check(seed):
    rng = np.random.default_rng(seed)
    codes = [f"29{i:05d}" for i in range(25)]
    polygons = {}
    for c in codes:
        x, y = rng.integers(0, 6, size=2)
        w, h = rng.integers(1, 3, size=2)
        polygons[c] = shapely.box(float(x), float(y), float(x + w), float(y + h))
    frame = mn.neighbour_pairs(polygons, codes)
    got = set(zip(frame["cd_ibge"], frame["cd_ibge_neighbour"], strict=True))
    want = {
        (a, b)
        for a in codes
        for b in codes
        if a != b and polygons[a].distance(polygons[b]) <= mn.TOUCH_DEGREES
    }
    assert got == want
