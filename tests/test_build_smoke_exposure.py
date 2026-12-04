"""The smoke exposure build (idea 0023) on a 4 x 6 cell grid with planted AOD and fire."""

from __future__ import annotations

import copy
import hashlib
import io
import zipfile

import numpy as np
import polars as pl
import pytest
import shapefile
import tifffile

from terrain.builds import smoke_exposure as sx
from terrain.builds.polling_place_tenure import BuildError
from terrain.catalog import dataset
from terrain.manifest import MANIFEST_NAME, validate_manifest
from terrain.storage import MemoryStore

DERIVED = "data/derived/smoke_exposure/"
YEARS = list(range(2016, 2025))
ROWS, COLS = 4, 6
STEP = 0.05
X0, Y1 = -1000, -196
A, B, C, D, E = "2900108", "2900207", "2900306", "2900405", "2900504"


def block():
    b = copy.deepcopy(dataset("modis_smoke")["earthengine"])
    b["grid_cells"] = {"x0": X0, "x1": X0 + COLS, "y0": Y1 - ROWS, "y1": Y1}
    return b


def cell_box(c0, c1, r0, r1):
    return (X0 + c0) * STEP, (Y1 - r1) * STEP, (X0 + c1) * STEP, (Y1 - r0) * STEP


TOWNS = {
    A: cell_box(0, 2, 0, 2),  # four whole cells
    B: cell_box(2, 3.5, 0, 1),  # one cell with data and half a cell without
    C: cell_box(4.25, 4.75, 2.25, 2.75),  # inside one cell with half its pixels seen
    D: cell_box(0, 2, 3, 4),  # two cells: AOD 0.1 fully seen, 0.3 half seen
    E: cell_box(4, 5, 0, 1),  # burned exactly 1% in 2020
}


def aod_a(year):
    return {2024: 500, 2020: 200}.get(year, 300)


def arrays(drop=None):
    """Year -> (rows, cols, 3) file; `drop` = (year, row, col) of a cell left without data."""
    out = {}
    for y in YEARS:
        arr = np.zeros((ROWS, COLS, 3), dtype=np.uint16)
        arr[:, :, 1] = 10000
        arr[:, :, 0] = 150
        arr[0:2, 0:2, 0] = aod_a(y)
        arr[0, 2, 0] = 400
        arr[0, 3, :2] = 0  # no AOD data next to B
        arr[2, 4, :2] = [600, 5000]
        if y == 2024:
            arr[2, 4, 2] = 200  # 2% of C's cell burned in the 2024 window
        arr[3, 0, 0] = 100
        arr[3, 1, :2] = [300, 5000]
        if y == 2020:
            arr[3, 0:2, 2] = 50  # 0.5% of D: under the 1% rule
            arr[0, 4, 2] = 100  # exactly 1% of E
        if drop is not None and drop[0] == y:
            arr[drop[1], drop[2], :2] = 0
        out[y] = arr
    return out


def tif(arr):
    buf = io.BytesIO()
    tifffile.imwrite(buf, arr, photometric="minisblack", planarconfig="contig")
    return buf.getvalue()


def boundaries_zip(towns, tmp_path):
    base = tmp_path / "shp" / "BR_Municipios_2024"
    base.parent.mkdir(exist_ok=True)
    with shapefile.Writer(str(base), shapeType=shapefile.POLYGON, encoding="utf-8") as w:
        w.field("CD_MUN", "C", 7)
        for code, (x0, y0, x1, y1) in towns.items():
            w.poly([[(x0, y0), (x0, y1), (x1, y1), (x1, y0), (x0, y0)]])
            w.record(code)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for ext in ("shp", "shx", "dbf"):
            zf.write(f"{base}.{ext}", f"BR_Municipios_2024.{ext}")
    return buf.getvalue()


def entry(path, blob):
    return {"path": path, "sha256": hashlib.sha256(blob).hexdigest(), "bytes": len(blob)}


def stage(store, tmp_path, *, grids=None, years=YEARS):
    def put(path, blob):
        store.create(path, blob)
        return entry(path, blob)

    sp = "data/raw/modis/smoke/2026-12-04/"
    grids = arrays() if grids is None else grids
    smoke = {
        "dataset": "modis_smoke",
        "gcs_prefix": sp,
        "files": [put(sp + f"modis_smoke_{y}.tif", tif(grids[y])) for y in years],
    }
    bp, mp = "data/raw/ibge/boundaries_2024/2026-01-01/", "data/derived/municipalities/m1/"
    munis = io.BytesIO()
    pl.DataFrame({"cd_ibge": sorted(TOWNS)}).write_parquet(munis)
    return (
        smoke,
        {"dataset": "ibge_boundaries_2024", "gcs_prefix": bp,
         "files": [put(bp + "BR_Municipios_2024.zip", boundaries_zip(TOWNS, tmp_path))]},
        {"dataset": "municipalities", "gcs_prefix": mp,
         "files": [put(mp + "municipalities.parquet", munis.getvalue())]},
    )  # fmt: skip


def run(store, manifests, tmp_path):
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    return sx.build(
        store,
        *manifests,
        block(),
        derived_root=DERIVED,
        tmp_dir=work,
        code_commit="abc",
        created_at="2026-12-04T00:00:00+00:00",
    )


@pytest.fixture
def built(tmp_path):
    store = MemoryStore()
    manifests = stage(store, tmp_path)
    m = run(store, manifests, tmp_path)
    work = tmp_path / "read"
    work.mkdir()
    frames = {}
    for name in (sx.YEARS_FILE, sx.EXPOSURE_FILE):
        store.download(m["gcs_prefix"] + name, work / name)
        frames[name] = pl.read_parquet(work / name)
    return store, manifests, m, frames


def row(frame, code):
    return frame.filter(pl.col("cd_ibge") == code).to_dicts()[0]


def test_manifest(built):
    _, _, m, _ = built
    assert m["status"] == "created" and m["gcs_prefix"].startswith(DERIVED)
    assert validate_manifest(m, stage="build", dataset="smoke_exposure") == []
    assert [f["path"].rsplit("/", 1)[-1] for f in m["files"]] == [sx.YEARS_FILE, sx.EXPOSURE_FILE]
    assert "municipalities=5, years=2016-2024, window 08-25 to 10-05" in m["notes"]
    assert "towns without AOD data per year: 2016=0" in m["notes"]
    assert "2024=1, 2020=1, either=2" in m["notes"]


def test_schemas_and_rows(built):
    _, _, _, frames = built
    years, exposure = frames[sx.YEARS_FILE], frames[sx.EXPOSURE_FILE]
    assert years.schema == sx.YEARS_SCHEMA and exposure.schema == sx.EXPOSURE_SCHEMA
    assert years.height == 5 * 9 and exposure.height == 5
    assert exposure["cd_ibge"].to_list() == sorted(TOWNS)


def test_area_and_seen_pixel_weights(built):
    _, _, _, frames = built
    e = frames[sx.EXPOSURE_FILE]
    a = row(e, A)
    assert a["aod_2024"] == pytest.approx(0.5) and a["aod_2020"] == pytest.approx(0.2)
    assert a["aod_2016_2023"] == pytest.approx((0.2 + 7 * 0.3) / 8)
    assert a["aod_diff"] == pytest.approx(0.3)
    assert a["aod_diff_base"] == pytest.approx(0.5 - (0.2 + 7 * 0.3) / 8)
    b = row(e, B)  # the half cell without data is missing, not zero
    assert b["aod_2024"] == pytest.approx(0.4)
    assert b["aod_data_share_2024"] == pytest.approx(1 / 1.5, rel=1e-3)
    c = row(e, C)
    assert c["aod_2024"] == pytest.approx(0.6) and c["aod_data_share_2024"] == pytest.approx(0.5)
    d = row(e, D)  # 0.1 seen on all pixels, 0.3 on half: (1 x 0.1 + 0.5 x 0.3) / 1.5
    assert d["aod_2020"] == pytest.approx(0.25 / 1.5, rel=1e-3)
    assert d["aod_data_share_2020"] == pytest.approx(0.75, rel=1e-3)


def test_local_fire_rule(built):
    _, _, _, frames = built
    e = frames[sx.EXPOSURE_FILE]
    assert row(e, C)["burned_share_2024"] == pytest.approx(0.02)
    assert row(e, D)["burned_share_2020"] == pytest.approx(0.005, rel=1e-3)
    assert row(e, E)["burned_share_2020"] == pytest.approx(0.01)
    flags = dict(zip(e["cd_ibge"], e["local_fire"], strict=True))
    assert flags == {A: False, B: False, C: True, D: False, E: True}  # 1% itself counts


def test_a_town_missing_a_check_year_has_no_base_mean(tmp_path):
    store = MemoryStore()
    m = run(store, stage(store, tmp_path, grids=arrays(drop=(2018, 2, 4))), tmp_path)
    store.download(m["gcs_prefix"] + sx.EXPOSURE_FILE, tmp_path / "e.parquet")
    c = row(pl.read_parquet(tmp_path / "e.parquet"), C)
    assert c["aod_2016_2023"] is None and c["aod_diff_base"] is None
    assert c["aod_diff"] is not None
    assert "2018=1" in m["notes"]


def test_too_many_towns_without_data_stop(tmp_path, monkeypatch):
    monkeypatch.setattr(sx, "MAX_NO_DATA", 0)
    store = MemoryStore()
    manifests = stage(store, tmp_path, grids=arrays(drop=(2024, 2, 4)))
    with pytest.raises(BuildError, match="0 towns have no AOD data in 2020 and 1 in 2024"):
        run(store, manifests, tmp_path)
    assert not store.list(DERIVED)


def test_coverage_profile_counts(tmp_path, monkeypatch):
    seen = {}
    monkeypatch.setattr(sx, "MAX_NO_DATA", 0)
    monkeypatch.setattr(sx, "write_profile", lambda check, counts: seen.update(counts))
    store = MemoryStore()
    with pytest.raises(BuildError):
        run(store, stage(store, tmp_path, grids=arrays(drop=(2024, 2, 4))), tmp_path)
    assert seen[("2024", "empty")] == 1 and seen[("2024", "ok")] == 4
    assert seen[("2016", "empty")] == 0 and len(seen) == 18


def test_second_run_unchanged(built, tmp_path):
    store, manifests, m, _ = built
    store.create(m["gcs_prefix"] + MANIFEST_NAME, b"{}")
    again = run(store, manifests, tmp_path)
    assert again["status"] == "unchanged"


def test_missing_year_stops(tmp_path):
    store = MemoryStore()
    manifests = stage(store, tmp_path, years=[y for y in YEARS if y != 2020])
    with pytest.raises(BuildError):
        run(store, manifests, tmp_path)


@pytest.mark.parametrize("seed", range(5))
def test_town_means_on_random_cells(seed):
    rng = np.random.default_rng(seed)
    cells = rng.integers(0, 8000, size=(10, 3)).astype(np.uint16)
    cells[:, 1] = rng.integers(0, 10001, size=10)
    cells[:, 2] = rng.integers(0, 10001, size=10)
    owner = np.array([0] * 4 + [1] * 6)
    weights = rng.uniform(0.1, 1.0, size=10)
    aod, share, burned = sx.town_year(cells, owner, weights, 2, 10000)
    for t in (0, 1):
        k = owner == t
        w = weights[k] * cells[k, 1] / 10000
        assert aod[t] == pytest.approx((w * cells[k, 0]).sum() / w.sum() / 1000)
        assert share[t] == pytest.approx(w.sum() / weights[k].sum())
        assert burned[t] == pytest.approx(
            (weights[k] * cells[k, 2] / 10000).sum() / weights[k].sum()
        )
