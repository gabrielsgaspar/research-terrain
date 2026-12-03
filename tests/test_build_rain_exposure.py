"""The rain exposure build (idea 0020) on a 4 x 6 cell grid with planted precipitation."""

from __future__ import annotations

import copy
import hashlib
import io
import json
import zipfile

import numpy as np
import polars as pl
import pytest
import shapefile
import shapely
import tifffile

from terrain.builds import rain_exposure as rx
from terrain.builds.polling_place_tenure import BuildError
from terrain.catalog import dataset
from terrain.manifest import MANIFEST_NAME, validate_manifest
from terrain.storage import MemoryStore

DERIVED = "data/derived/rain_exposure/"
YEARS = list(range(1981, 2025))
ROWS, COLS = 4, 6
STEP = 0.05
X0, Y1 = -1000, -196  # cell (r, c) spans lon -50 + c*0.05 and lat -9.8 - r*0.05 (top)
A, B, C, D = "2900108", "2900207", "2900306", "2900405"


def block():
    b = copy.deepcopy(dataset("chirps_monthly")["earthengine"])
    b["years"] = YEARS
    b["grid_cells"] = {"x0": X0, "x1": X0 + COLS, "y0": Y1 - ROWS, "y1": Y1}
    return b


def cell_box(c0, c1, r0, r1):
    """Lon/lat box from column c0 to c1 and row r0 to r1 (fractions allowed)."""
    return (X0 + c0) * STEP, (Y1 - r1) * STEP, (X0 + c1) * STEP, (Y1 - r0) * STEP


TOWNS = {
    A: cell_box(0, 2, 0, 2),  # four whole cells, a spike in January 2019
    B: cell_box(2, 3.5, 0, 1),  # one cell and half a sea cell
    C: cell_box(4.25, 4.75, 2.25, 2.75),  # inside one cell, a dry 2022
    D: cell_box(0, 2, 3, 4),  # two cells, about 100 and 300 mm
}


def series(code, year, month):
    """Monthly totals in mm the test plants for each town (A, C, D) or cell column (B)."""
    if code == A:
        return 500.0 if (year, month) == (2019, 1) else 100.0 + (year % 3)
    if code == C:
        return 0.0 if year == 2022 else 100.0 + (year % 3)
    return 200.0 + (year % 5) * 2


def arrays():
    out = {}
    for y in YEARS:
        arr = np.zeros((ROWS, COLS, 13), dtype=np.uint16)
        arr[:, :, 12] = 1
        for m in range(1, 13):
            arr[0:2, 0:2, m - 1] = round(series(A, y, m) * 10)
            arr[0, 2, m - 1] = round(series(B, y, m) * 10)
            arr[2, 4, m - 1] = round(series(C, y, m) * 10)
            arr[3, 0, m - 1] = 1000 + (y % 5) * 10
            arr[3, 1, m - 1] = 3000 + (y % 5) * 10
        arr[0, 3, :] = 0  # the sea next to B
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
            w.poly([[(x0, y0), (x0, y1), (x1, y1), (x1, y0), (x0, y0)]])  # clockwise
            w.record(code)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for ext in ("shp", "shx", "dbf"):
            zf.write(f"{base}.{ext}", f"BR_Municipios_2024.{ext}")
    return buf.getvalue()


def entry(path, blob):
    return {"path": path, "sha256": hashlib.sha256(blob).hexdigest(), "bytes": len(blob)}


def stage(store, tmp_path, *, towns=None, codes=None, grids=None):
    towns = TOWNS if towns is None else towns
    codes = sorted(TOWNS) if codes is None else codes

    def put(path, blob):
        store.create(path, blob)
        return entry(path, blob)

    cp = "data/raw/chirps/monthly/2026-12-03/"
    grids = arrays() if grids is None else grids
    chirps = {
        "dataset": "chirps_monthly",
        "gcs_prefix": cp,
        "files": [put(cp + f"chirps_monthly_{y}.tif", tif(a)) for y, a in grids.items()],
    }
    bp, mp = "data/raw/ibge/boundaries_2024/2026-01-01/", "data/derived/municipalities/m1/"
    towns_zip = boundaries_zip(towns, tmp_path)
    munis = io.BytesIO()
    pl.DataFrame({"cd_ibge": codes}).write_parquet(munis)
    return (
        chirps,
        {"dataset": "ibge_boundaries_2024", "gcs_prefix": bp,
         "files": [put(bp + "BR_Municipios_2024.zip", towns_zip)]},
        {"dataset": "municipalities", "gcs_prefix": mp,
         "files": [put(mp + "municipalities.parquet", munis.getvalue())]},
    )  # fmt: skip


def run(store, manifests, tmp_path, b=None):
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    return rx.build(
        store,
        *manifests,
        block() if b is None else b,
        derived_root=DERIVED,
        tmp_dir=work,
        code_commit="abc",
        created_at="2026-12-03T00:00:00+00:00",
    )


def read(store, m, name):
    path = next(f["path"] for f in m["files"] if f["path"].endswith(name))
    return pl.read_parquet(io.BytesIO(store.read_bytes(path)))


@pytest.fixture
def built(tmp_path):
    store = MemoryStore()
    manifests = stage(store, tmp_path)
    return store, manifests, run(store, manifests, tmp_path)


def test_windows_end_the_month_before_registration():
    assert rx.window(2016) == ((2012, 8), (2016, 7))
    assert rx.window(2020) == ((2016, 9), (2020, 8))
    assert rx.window(2024) == ((2020, 8), (2024, 7))


def test_manifest(built):
    _, _, m = built
    assert m["status"] == "created"
    assert validate_manifest(m, stage="build", dataset="rain_exposure") == []
    assert sorted(f["path"].rsplit("/", 1)[-1] for f in m["files"]) == [
        "rain_exposure.parquet",
        "rain_monthly.parquet",
    ]
    assert "sealed_files" not in m  # treatment-side: not split by half


def test_monthly_means_weights_and_sea(built):
    store, _, m = built
    mon = read(store, m, "rain_monthly.parquet")
    assert mon.columns == list(rx.MONTHLY_SCHEMA) and mon.height == 4 * 44 * 12
    one = mon.filter((pl.col("year") == 2019) & (pl.col("month") == 1))
    got = dict(zip(one["cd_ibge"], one["precip_mm"], strict=True))
    assert got[A] == pytest.approx(500.0)
    assert got[B] == pytest.approx(200.0 + 4 * 2)  # the sea half-cell does not count
    assert got[C] == pytest.approx(100.0)  # 2019 % 3 == 0
    # D: two cells of one row, same weight: (100 + 4 + 300 + 4) / 2
    assert got[D] == pytest.approx(204.0)
    share = dict(zip(one["cd_ibge"], one["data_share"], strict=True))
    assert share[B] == pytest.approx(1 / 1.5) and share[A] == pytest.approx(1.0)


def test_exposure_flags(built):
    store, _, m = built
    ex = read(store, m, "rain_exposure.parquet")
    assert ex.columns == list(rx.EXPOSURE_SCHEMA) and ex.height == 4 * 3
    flags = {(r["cd_ibge"], r["election"]): (r["exposed"], r["drought"]) for r in ex.to_dicts()}
    assert [flags[(A, e)] for e in (2016, 2020, 2024)] == [
        (False, False),
        (True, False),
        (False, False),
    ]
    assert [flags[(C, e)][1] for e in (2016, 2020, 2024)] == [False, False, True]
    assert flags[(C, 2024)][0] is False
    a2020 = ex.filter((pl.col("cd_ibge") == A) & (pl.col("election") == 2020)).row(0, named=True)
    assert a2020["months_above_p99"] == 1 and a2020["max_mm"] == pytest.approx(500.0)
    assert (a2020["window_start"], a2020["window_end"]) == ("2016-09", "2020-08")
    c2024 = ex.filter((pl.col("cd_ibge") == C) & (pl.col("election") == 2024)).row(0, named=True)
    assert c2024["spi12_min"] < rx.DROUGHT_Z
    assert c2024["longest_spi12_run"] >= rx.DROUGHT_MONTHS  # a whole dry year
    assert "2020 window 2016-09 to 2020-08: exposed=1" in m["notes"]
    assert "drought: at least 6 consecutive window months" in m["notes"]
    assert "any_month_below=" in m["notes"]


def test_spi_like_standardizes_on_the_normal_only():
    rng = np.random.default_rng(7)
    precip = rng.gamma(2.0, 50.0, size=(3, 44 * 12))
    z = rx.spi_like(precip, 1981)
    sums = {s: precip[1, s - 11 : s + 1].sum() for s in range(11, 44 * 12)}
    for t in (12 * 37 + 4, 12 * 41 + 11, 12 * 5 + 0):  # May 2018, December 2022, January 1986
        same = [sums[s] for s in range(11, 30 * 12) if s % 12 == t % 12]  # ends in 1981-2010
        assert len(same) == (30 if t % 12 == 11 else 29)
        assert z[1, t] == pytest.approx((sums[t] - np.mean(same)) / np.std(same, ddof=1))
    assert np.isnan(z[:, :11]).all() and not np.isnan(z[:, 11:]).any()


def test_a_wetter_window_does_not_raise_its_own_threshold():
    # 1981-2010 at 100 mm, 2011-2024 at 150 mm: a threshold over every year would be 150 and
    # nothing would be above it; the normal's threshold is 100, so every window month is.
    precip = np.full((1, 44 * 12), 100.0)
    precip[0, 30 * 12 :] = 150.0
    precip[0, ::7] += 1.0  # spread for the anomaly
    ex = rx.exposure_rows(["2900108"], precip, 1981, [2020])
    row = ex.row(0, named=True)
    assert row["p99_mm"] == pytest.approx(101.0)
    assert row["exposed"] and row["months_above_p99"] == 48
    assert row["drought"] is False


def test_months_short_of_the_normal_stop():
    precip = np.random.default_rng(1).gamma(2.0, 60.0, size=(2, 17 * 12))
    with pytest.raises(BuildError, match="1981-2010 normal"):
        rx.exposure_rows(["1", "2"], precip, 2008, [2020])


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_exposure_rule_on_random_series(seed):
    rng = np.random.default_rng(seed)
    precip = rng.gamma(2.0, 60.0, size=(20, 44 * 12))
    ex = rx.exposure_rows([f"{i:07d}" for i in range(20)], precip, 1981, [2016, 2020, 2024])
    for row in ex.iter_rows(named=True):
        i = int(row["cd_ibge"])
        (sy, sm), (ey, em) = rx.window(row["election"])
        a, b = rx.month_index(sy, sm, 1981), rx.month_index(ey, em, 1981) + 1
        p99 = np.percentile(precip[i, : 30 * 12], 99)  # the 1981-2010 normal only
        assert row["p99_mm"] == pytest.approx(p99)
        assert row["months_above_p99"] == int((precip[i, a:b] > p99).sum())
        assert row["exposed"] == (row["months_above_p99"] > 0)
        z = rx.spi_like(precip, 1981)[i, a:b] < rx.DROUGHT_Z
        longest, run = 0, 0
        for below in z:
            run = run + 1 if below else 0
            longest = max(longest, run)
        assert row["months_spi12_below"] == int(z.sum())
        assert row["longest_spi12_run"] == longest
        assert row["drought"] == (longest >= rx.DROUGHT_MONTHS)


def test_longest_run():
    mask = np.array([[1, 1, 0, 1, 1, 1, 0], [0, 0, 0, 0, 0, 0, 0], [1, 1, 1, 1, 1, 1, 1]], bool)
    assert rx.longest_run(mask).tolist() == [3, 0, 7]


@pytest.mark.parametrize(("dry", "drought"), [(5, False), (6, True)])
def test_drought_needs_six_consecutive_months_below(dry, drought, monkeypatch):
    # anomalies set directly: -2 for `dry` consecutive window months, -2 again in isolated
    # months elsewhere (many months below in all, but never 6 in a row unless `dry` is 6)
    a = rx.month_index(2016, 9, 1981)
    z = np.zeros((1, 44 * 12))
    z[0, a + 10 : a + 10 + dry] = -2.0
    z[0, a + 30 : a + 48 : 2] = -2.0
    monkeypatch.setattr(rx, "spi_like", lambda precip, first_year: z)
    precip = np.random.default_rng(3).gamma(2.0, 60.0, size=(1, 44 * 12))
    row = rx.exposure_rows(["2900108"], precip, 1981, [2020]).row(0, named=True)
    assert row["months_spi12_below"] == dry + 9 and row["longest_spi12_run"] == dry
    assert row["drought"] is drought


def test_overlap_weights_sum_to_the_area():
    grid = {"x0": X0, "x1": X0 + COLS, "y0": Y1 - ROWS, "y1": Y1, "step": STEP}
    poly = shapely.box(*cell_box(0.3, 3.9, 0.2, 2.6))
    offsets, weights = rx.overlap(poly, grid)
    assert len(offsets) == 4 * 3
    lat = (Y1 - 1.4) * STEP
    assert weights.sum() == pytest.approx(poly.area * np.cos(np.radians(lat)), rel=1e-3)


def test_second_run_unchanged(built, tmp_path):
    store, manifests, m = built
    store.create(m["gcs_prefix"] + MANIFEST_NAME, json.dumps(m).encode())
    again = run(store, manifests, tmp_path)
    assert again["status"] == "unchanged" and again["gcs_prefix"] == m["gcs_prefix"]


def test_a_town_outside_the_grid_stops(tmp_path):
    store = MemoryStore()
    towns = {**TOWNS, D: cell_box(5, 7, 0, 1)}
    with pytest.raises(BuildError, match="outside the CHIRPS grid"):
        run(store, stage(store, tmp_path, towns=towns), tmp_path)
    assert not store.list(DERIVED)


def test_a_town_without_a_polygon_stops(tmp_path):
    store = MemoryStore()
    manifests = stage(store, tmp_path, codes=[*sorted(TOWNS), "2900504"])
    with pytest.raises(BuildError, match="1 municipalities have no polygon"):
        run(store, manifests, tmp_path)


def test_too_many_towns_without_data_stop(tmp_path, monkeypatch):
    store = MemoryStore()
    grids = arrays()
    for arr in grids.values():
        arr[:, :, :] = 0
        arr[0, 0, 12] = 1
        arr[0, 0, :12] = 1000
    monkeypatch.setattr(rx, "MAX_NO_DATA", 2)
    with pytest.raises(BuildError, match="3 municipalities have no CHIRPS data"):
        run(store, stage(store, tmp_path, grids=grids), tmp_path)
    assert not store.list(DERIVED)


def test_missing_year_file_stops(tmp_path):
    store = MemoryStore()
    grids = arrays()
    del grids[2015]
    with pytest.raises(BuildError, match="chirps_monthly_2015.tif"):
        run(store, stage(store, tmp_path, grids=grids), tmp_path)
