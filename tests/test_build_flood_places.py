"""flood_places: synthetic GeoPackage, polling places and TSE sections, made in the test."""

import hashlib
import io
import json
import sqlite3
import struct
import zipfile
from pathlib import Path

import numpy as np
import polars as pl
import pytest
import shapely
from pyproj import Transformer
from shapely.geometry import box

from terrain.acquire import AcquireError, check_file, expand_urls
from terrain.builds import flood_places as fp
from terrain.catalog import dataset
from terrain.manifest import MANIFEST_NAME, validate_manifest
from terrain.storage import MemoryStore

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "data" / "contracts" / "flood_places.md"
DERIVED = dataset("flood_places")["derived"]
FIXED_TIME = (2024, 1, 1, 0, 0, 0)
RAW_FLOOD = "data/raw/ufrgs/cheias_rhguaiba_2024/2026-12-04/"
RAW_TSE = "data/raw/tse/polling_places/2026-11-02/"
PLACES = "data/derived/polling_places/0123456789abcdef/"

# Near Porto Alegre, in degrees. The basin is a big box; the extent a small one in it; the
# ADA layer the extent's box widened by 0.01 degrees east.
BASIN = box(-52.0, -31.0, -50.0, -29.0)
WATER = box(-51.30, -30.10, -51.20, -30.00)
MUD = box(-51.20, -30.10, -51.19, -30.00)
ADA_BOX = box(-51.30, -30.10, -51.18, -30.00)
# (lon, lat, expected in_basin, flooded, flooded_100m, flooded_ada)
POINTS = {
    "wet": (-51.25, -30.05, True, True, True, True),
    "mud": (-51.195, -30.05, True, True, True, True),
    "near": (-51.1895, -30.05, True, False, True, True),  # ~50 m east of the mud
    "ada": (-51.183, -30.05, True, False, False, True),
    "dry": (-51.00, -29.50, True, False, False, False),
    "out": (-49.00, -29.50, False, False, False, False),
}


# --- A GeoPackage


def gp_blob(geom, srs: int = 4326, envelope: bool = True) -> bytes:
    flags = 0b0000_0011 if envelope else 0b0000_0001  # little endian; envelope code 1 (xy)
    head = b"GP" + bytes([0, flags]) + struct.pack("<i", srs)
    env = struct.pack("<4d", *geom.bounds) if envelope else b""
    return head + env + shapely.to_wkb(geom)


def make_gpkg(path: Path, layers: dict[str, list]) -> Path:
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE gpkg_contents (table_name TEXT, data_type TEXT, srs_id INT)")
    con.execute(
        "CREATE TABLE gpkg_geometry_columns (table_name TEXT, column_name TEXT, "
        "geometry_type_name TEXT, srs_id INT)"
    )
    for name, geoms in layers.items():
        con.execute("INSERT INTO gpkg_contents VALUES (?, 'features', 4326)", (name,))
        con.execute(
            "INSERT INTO gpkg_geometry_columns VALUES (?, 'geom', 'POLYGON', 4326)", (name,)
        )
        con.execute(f'CREATE TABLE "{name}" (fid INTEGER PRIMARY KEY, geom BLOB)')
        for i, g in enumerate(geoms):
            con.execute(
                f'INSERT INTO "{name}" (geom) VALUES (?)', (gp_blob(g, envelope=i % 2 == 0),)
            )
    con.commit()
    con.close()
    return path


def standard_layers() -> dict[str, list]:
    return {
        fp.WATER_0506: [WATER],
        fp.MUD_0506: [MUD],
        fp.WATER_0508: [box(-51.30, -30.01, -51.29, -30.00)],
        fp.ADA: [ADA_BOX],
        fp.BASIN: [BASIN],
    }


# --- Polling places and TSE sections


def places_frame(year: int, names=tuple(POINTS)) -> pl.DataFrame:
    rows = []
    for i, name in enumerate(names):
        lon, lat = POINTS[name][:2]
        rows.append(
            {
                "ano": year,
                "cd_ibge": "4314902" if name != "out" else "4300000",
                "sg_ue": "88013" if name != "out" else "80000",
                "nr_zona": 1,
                "nr_local_votacao": 1000 + i,
                "lat": lat,
                "long": lon,
                "conf_dist_km": 0.0,
                "panel_id": f"p{i}",
            }
        )
    # A place of another state, dropped; and an RS place without a coordinate.
    rows.append({**rows[0], "cd_ibge": "1500000", "sg_ue": "01000", "nr_local_votacao": 1})
    rows.append({**rows[0], "nr_local_votacao": 2000, "lat": None, "long": None, "panel_id": None})
    return pl.DataFrame(rows)


def parquet_bytes(df: pl.DataFrame) -> bytes:
    buf = io.BytesIO()
    df.write_parquet(buf)
    return buf.getvalue()


def tse_csv(year: int, extra: list[str] | None = None) -> bytes:
    head = (
        '"AA_ELEICAO";"NR_TURNO";"SG_UF";"CD_MUNICIPIO";"NR_ZONA";"NR_SECAO";'
        '"NR_LOCAL_VOTACAO";"NR_TELEFONE_LOCAL";"QT_ELEITOR_SECAO";"NR_LOCAL_VOTACAO_ORIGINAL"'
    )
    lines = [head]
    for i in range(len(POINTS)):
        sg = "88013" if i != len(POINTS) - 1 else "80000"
        for turno in (1, 2):
            lines.append(
                f'"{year}";"{turno}";"RS";"{sg}";"1";"{10 + i}";"{1000 + i}";"5555";"300";'
                f'"{1000 + i if i else 999}"'
            )
    lines.append(f'"{year}";"1";"RS";"88013";"1";"99";"2000";"5555";"-1";"-1"')
    lines.append(f'"{year}";"1";"SC";"80001";"1";"10";"1000";"5555";"300";"-1"')
    lines += extra or []
    return ("\n".join(lines) + "\n").encode("latin-1")


def zip_bytes(members: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in members.items():
            zf.writestr(zipfile.ZipInfo(name, FIXED_TIME), data)
    return buf.getvalue()


def entry(path: str, blob: bytes) -> dict:
    return {"path": path, "sha256": hashlib.sha256(blob).hexdigest(), "bytes": len(blob)}


def manifest(name: str, prefix: str, files: list[dict]) -> dict:
    return {"dataset": name, "gcs_prefix": prefix, "files": files}


def inputs(tmp_path: Path, layers=None, places=None, tse=None):
    store = MemoryStore()
    gpkg = make_gpkg(tmp_path / "in.gpkg", layers or standard_layers()).read_bytes()
    g = entry(RAW_FLOOD + fp.GPKG, gpkg)
    store.create(g["path"], gpkg)
    pfiles, tfiles = [], []
    for y in fp.YEARS:
        blob = parquet_bytes((places or places_frame)(y))
        e = entry(f"{PLACES}polling_places_{y}.parquet", blob)
        store.create(e["path"], blob)
        pfiles.append(e)
        zblob = zip_bytes({f"eleitorado_local_votacao_{y}.csv": (tse or tse_csv)(y)})
        e = entry(f"{RAW_TSE}eleitorado_local_votacao_{y}.zip", zblob)
        store.create(e["path"], zblob)
        tfiles.append(e)
    return (
        store,
        manifest("ufrgs_flood_rhguaiba", RAW_FLOOD, [g]),
        manifest("polling_places", PLACES, pfiles),
        manifest("tse_polling_places", RAW_TSE, tfiles),
    )


def run(tmp_path: Path, max_missing: float = 0.2, **kw):
    store, flood, places, tse = inputs(tmp_path, **kw)
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    out = fp.build(
        store,
        flood,
        places,
        tse,
        derived_root=DERIVED,
        tmp_dir=work,
        max_missing_coord_share=max_missing,
        code_commit="0" * 40,
        created_at="2026-12-04T00:00:00+00:00",
    )
    return store, out


def read(store: MemoryStore, out: dict, name: str) -> pl.DataFrame:
    path = next(f["path"] for f in out["files"] if f["path"].endswith(name))
    return pl.read_parquet(io.BytesIO(store.read_bytes(path)))


# --- Tests


def test_gpkg_blob_with_and_without_envelope():
    for env in (True, False):
        g = fp.gpkg_geometry(gp_blob(WATER, envelope=env))
        assert g.equals(WATER)
    with pytest.raises(fp.BuildError):
        fp.gpkg_geometry(b"XX" + gp_blob(WATER)[2:])


def test_flags_follow_the_rules(tmp_path):
    layers = fp.Layers(make_gpkg(tmp_path / "l.gpkg", standard_layers()))
    names = list(POINTS)
    lon = np.array([POINTS[n][0] for n in names] + [np.nan])
    lat = np.array([POINTS[n][1] for n in names] + [np.nan])
    flags = layers.flags(lon, lat)
    for i, name in enumerate(names):
        got = tuple(bool(flags[f][i]) for f in fp.FLAGS)
        assert got == POINTS[name][2:], name
    assert all(flags[f][-1] is None for f in fp.FLAGS)


def test_100m_buffer_is_in_metres(tmp_path):
    layers = fp.Layers(make_gpkg(tmp_path / "l.gpkg", standard_layers()))
    t = Transformer.from_crs("EPSG:4326", fp.METRIC, always_xy=True)
    x0, y0 = t.transform(-51.19, -30.05)  # the mud's east edge
    back = Transformer.from_crs(fp.METRIC, "EPSG:4326", always_xy=True)
    lon, lat = zip(*(back.transform(x0 + d, y0) for d in (90.0, 110.0)), strict=True)
    flags = layers.flags(np.array(lon), np.array(lat))
    assert list(flags["flooded_100m"]) == [True, False]
    assert list(flags["flooded"]) == [False, False]


def test_build_writes_both_files(tmp_path):
    store, out = run(tmp_path)
    validate_manifest(out, stage="build", dataset="flood_places")
    assert out["status"] == "created"
    places = read(store, out, fp.PLACES_FILE)
    assert places.columns == fp.PLACE_COLUMNS
    assert places.height == 3 * (len(POINTS) + 1)  # the other state's place is dropped
    assert places.select(fp.PLACE_KEY).n_unique() == places.height
    for name, (lon, _lat, *flags) in POINTS.items():
        row = places.filter((pl.col("ano") == 2024) & (pl.col("long") == lon))
        assert tuple(row.row(0, named=True)[f] for f in fp.FLAGS) == tuple(flags), name
    nocoord = places.filter(pl.col("lat").is_null())
    assert nocoord.height == 3
    assert nocoord.select(fp.FLAGS).null_count().row(0) == (3, 3, 3, 3)

    sections = read(store, out, fp.SECTIONS_FILE)
    assert sections.columns == fp.SECTION_COLUMNS
    s24 = sections.filter(pl.col("ano") == 2024)
    assert s24.height == len(POINTS) + 1  # round 1 only, RS only
    assert s24["qt_eleitor"].null_count() == 1  # "-1" becomes null
    assert s24["nr_local_votacao_original"].drop_nulls().to_list() == [999]
    assert s24.filter(pl.col("sg_ue") == "80000")["cd_ibge"].to_list() == ["4300000"]
    assert "areas_km2: extent=" in out["notes"]
    assert "moved_with_original=1" in out["notes"]


def test_second_run_is_unchanged_and_code_changes_the_path(tmp_path, monkeypatch):
    store, flood, places, tse = inputs(tmp_path)
    work = tmp_path / "w"
    work.mkdir()
    kw = {"derived_root": DERIVED, "tmp_dir": work, "max_missing_coord_share": 0.2}
    first = fp.build(store, flood, places, tse, **kw)
    store.create(first["gcs_prefix"] + MANIFEST_NAME, json.dumps(first).encode())
    again = fp.build(store, flood, places, tse, **kw)
    assert again["status"] == "unchanged"
    monkeypatch.setattr(fp, "code_sources", lambda modules=None: ["changed"])
    other = fp.build(store, flood, places, tse, **kw)
    assert other["gcs_prefix"] != first["gcs_prefix"]


def test_extent_outside_the_basin_stops_and_uploads_nothing(tmp_path):
    layers = standard_layers()
    layers[fp.BASIN] = [box(-49.5, -31.0, -49.0, -29.0)]
    store, flood, places, tse = inputs(tmp_path, layers=layers)
    before = set(store.list(""))
    with pytest.raises(fp.BuildError, match="outside the basin"):
        fp.build(store, flood, places, tse, derived_root=DERIVED, tmp_dir=tmp_path)
    assert set(store.list("")) == before


def test_too_many_places_without_a_coordinate_stop(tmp_path):
    def blank(year):
        return places_frame(year).with_columns(pl.lit(None, dtype=pl.Float64).alias("lat"))

    with pytest.raises(fp.BuildError, match="no coordinate"):
        run(tmp_path, places=blank)


def test_sections_of_unknown_places_stop(tmp_path):
    extra = [f'"2016";"1";"RS";"88013";"7";"{n}";"1";"5555";"10";"-1"' for n in range(5)]

    def tse(year):
        return tse_csv(year, extra if year == 2016 else None)

    with pytest.raises(fp.BuildError, match="2016: 5 of 12 RS sections match no RS place"):
        run(tmp_path, tse=tse)


def test_a_repeated_section_stops(tmp_path):
    def tse(year):
        return tse_csv(year, [f'"{year}";"1";"RS";"88013";"1";"10";"1000";"5555";"1";"-1"'])

    with pytest.raises(fp.BuildError, match="section rows repeat their key"):
        run(tmp_path, tse=tse)


def test_a_missing_layer_stops(tmp_path):
    layers = standard_layers()
    del layers[fp.ADA]
    with pytest.raises(fp.BuildError, match="no layer"):
        fp.Layers(make_gpkg(tmp_path / "l.gpkg", layers))


def test_phone_column_is_never_kept(tmp_path):
    store, out = run(tmp_path)
    for name in (fp.PLACES_FILE, fp.SECTIONS_FILE):
        assert not any("telefone" in c for c in read(store, out, name).columns)
    assert "nr_telefone_local" not in fp.TSE_COLUMNS


def test_gpkg_acquire_check(tmp_path):
    path = make_gpkg(tmp_path / "a.gpkg", standard_layers())
    md5 = hashlib.md5(path.read_bytes(), usedforsecurity=False).hexdigest()
    check_file(path, {"type": "gpkg", "layers": list(fp.LAYERS), "md5": md5})
    with pytest.raises(AcquireError, match="MD5"):
        check_file(path, {"type": "gpkg", "md5": "0" * 32})
    with pytest.raises(AcquireError, match="missing layers"):
        check_file(path, {"type": "gpkg", "layers": ["nope"]})
    junk = tmp_path / "junk.gpkg"
    junk.write_bytes(b"not sqlite at all" * 100)
    with pytest.raises(AcquireError, match="not a readable GeoPackage"):
        check_file(junk, {"type": "gpkg"})


def test_catalog_entries():
    flood = dataset("ufrgs_flood_rhguaiba")
    (item,) = flood["acquire"]["files"]
    assert item["check"]["type"] == "gpkg"
    assert set(item["check"]["layers"]) == set(fp.LAYERS)
    assert item["check"]["md5"] == "60e59ed5a6e1e799d8bed240670b80d3"
    # Zenodo's HEAD and GET headers differ (run 47409370360): no HEAD, size from the GET.
    assert item["complete_by"] == "get_length"
    (wanted,) = expand_urls(flood)
    assert wanted.complete_by == "get_length" and wanted.name == fp.GPKG
    assert dataset("flood_places")["contract"] == "data/contracts/flood_places.md"
    assert [str(y) for y in dataset("tse_general_sections_rs")["acquire"]["files"][0]["years"]] == [
        "2022",
        "2026",
    ]


def test_the_contract_names_the_rules():
    text = CONTRACT.read_text(encoding="utf-8")
    for name in (*fp.LAYERS, "EPSG:31982", "100 m", "QT_ELEITOR_SECAO", "decision 0003"):
        assert name in text
    for column in (*fp.PLACE_COLUMNS, *fp.SECTION_COLUMNS):
        assert f"`{column}`" in text
