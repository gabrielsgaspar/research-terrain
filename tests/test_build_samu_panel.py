"""SAMU panel build (idea 0021) on synthetic CNES CSVs and a synthetic municipality table."""

import gzip
import io
import json
from pathlib import Path

import polars as pl
import pytest

from terrain.builds import samu_panel as sp
from terrain.catalog import dataset
from terrain.manifest import validate_manifest
from terrain.storage import MemoryStore

REPO = Path(__file__).resolve().parents[1]
TOWNS = ["1200013", "1200054", "1400027", "5300108"]
BLOCKS = [(2005, 2009), (2010, 2014), (2015, 2019), (2020, 2024)]


def csv_gz(rows: list[tuple[str, str]]) -> bytes:
    """An acquire CSV: (codufmun, tp_unid) per row; other columns filled."""
    lines = ["uf,cnes,codufmun,tp_unid,competen,vinc_sus,tpgestao"]
    lines += [f"AC,{i:07d},{mun},{tp},200512,1,M" for i, (mun, tp) in enumerate(rows)]
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as gz:
        gz.write(("\n".join(lines) + "\n").encode("utf-8"))
    return buf.getvalue()


def year_rows(year: int) -> list[tuple[str, str]]:
    """Town 120001 gets SAMU in 2010 (2 units), 140002 in 2016; 530010 has a central from 2012."""
    rows = [("120001", "02"), ("120005", "02"), ("530010", "05")]
    if year >= 2010:
        rows += [("120001", "42"), ("120001", "42")]
    if year >= 2016:
        rows += [("140002", "42")]
    if year >= 2012:
        rows += [("530010", "76")]
    return rows


def put(store: MemoryStore, path: str, data: bytes) -> dict:
    store.create(path, data)
    import hashlib

    return {"path": path, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}


def inputs(store: MemoryStore, rows=year_rows) -> tuple[list[dict], dict]:
    acquires = []
    for first, last in BLOCKS:
        prefix = f"data/raw/datasus/cnes_st/{first}-{last}/2026-12-04/"
        files = [
            put(store, f"{prefix}cnes_st_{y}12.csv.gz", csv_gz(rows(y)))
            for y in range(first, last + 1)
        ]
        files.append(put(store, f"{prefix}source_files.json", b"[]\n"))
        acquires.append(
            {"dataset": f"datasus_cnes_st_{first}_{last}", "gcs_prefix": prefix, "files": files}
        )
    munis = pl.DataFrame({"cd_ibge": TOWNS, "uf": ["AC", "AC", "RR", "DF"]})
    buf = io.BytesIO()
    munis.write_parquet(buf)
    mprefix = "data/derived/municipalities/abc/"
    mfile = put(store, mprefix + "municipalities.parquet", buf.getvalue())
    return acquires, {"dataset": "municipalities", "gcs_prefix": mprefix, "files": [mfile]}


def run(store: MemoryStore, tmp_path: Path, acquires: list[dict], munis: dict) -> dict:
    return sp.build(
        store,
        acquires,
        munis,
        derived_root="data/derived/samu_panel/",
        tmp_dir=tmp_path / "work",
        code_commit="abc",
        created_at="2026-12-04T00:00:00+00:00",
    )


def read_panel(store: MemoryStore, m: dict) -> pl.DataFrame:
    return pl.read_parquet(io.BytesIO(store.read_bytes(m["files"][0]["path"])))


def test_panel_counts_units_per_town_and_year(tmp_path):
    store = MemoryStore()
    m = run(store, tmp_path, *inputs(store))
    assert m["status"] == "created"
    assert validate_manifest(m, stage="build", dataset="samu_panel") == []
    table = read_panel(store, m)
    assert table.height == 4 * 20
    assert table.columns == [
        "cd_ibge",
        "year",
        "n_mobile_urgency",
        "n_regulation",
        "n_establishments",
        "in_cnes",
        "first_samu_year",
    ]
    row = table.filter(pl.col("cd_ibge") == "1200013", pl.col("year") == 2010).row(0, named=True)
    assert row["n_mobile_urgency"] == 2
    assert row["n_establishments"] == 3
    assert row["first_samu_year"] == 2010
    rr = table.filter(pl.col("cd_ibge") == "1400027")
    assert rr["first_samu_year"].unique().to_list() == [2016]
    assert rr.filter(pl.col("year") == 2015)["in_cnes"].to_list() == [False]
    assert rr.filter(pl.col("year") == 2016)["in_cnes"].to_list() == [True]
    df = table.filter(pl.col("cd_ibge") == "5300108")
    assert df["first_samu_year"].null_count() == 20
    assert df.filter(pl.col("year") == 2012)["n_regulation"].to_list() == [1]
    assert "towns_ever_type42=2" in m["notes"]
    assert (
        "2016: rows=7 unmatched_rows=0 df_region_rows=0 "
        "towns_with_type42=2 type42=3 towns_in_cnes=4" in m["notes"]
    )


def test_rerun_is_unchanged(tmp_path):
    store = MemoryStore()
    acquires, munis = inputs(store)
    m = run(store, tmp_path, acquires, munis)
    store.create(m["gcs_prefix"] + "_MANIFEST.json", json.dumps(m).encode())
    assert run(store, tmp_path / "b", acquires, munis)["status"] == "unchanged"


def test_output_is_deterministic(tmp_path):
    a, b = MemoryStore(), MemoryStore()
    ma = run(a, tmp_path / "a", *inputs(a))
    mb = run(b, tmp_path / "b", *inputs(b))
    assert ma["files"] == mb["files"]


def test_a_missing_year_stops(tmp_path):
    store = MemoryStore()
    acquires, munis = inputs(store)
    acquires[1]["files"] = [f for f in acquires[1]["files"] if "cnes_st_2012" not in f["path"]]
    with pytest.raises(sp.BuildError, match=r"no CNES file for \[2012\]"):
        run(store, tmp_path, acquires, munis)


def test_a_repeated_year_stops(tmp_path):
    store = MemoryStore()
    acquires, munis = inputs(store)
    acquires[0]["files"].append(acquires[1]["files"][0])
    with pytest.raises(sp.BuildError, match="year 2010 is in more than one acquire"):
        run(store, tmp_path, acquires, munis)


def test_a_changed_file_stops(tmp_path):
    store = MemoryStore()
    acquires, munis = inputs(store)
    acquires[0]["files"][0]["sha256"] = "0" * 64
    with pytest.raises(sp.BuildError, match="does not match the sha256"):
        run(store, tmp_path, acquires, munis)


def test_unmatched_codes_above_one_percent_stop_with_a_profile(tmp_path, monkeypatch):
    out = tmp_path / "profile.json"
    monkeypatch.setenv("TERRAIN_PROFILE_OUT", str(out))

    def rows(year: int) -> list[tuple[str, str]]:
        base = year_rows(year) * 20
        return [*base, ("999999", "02")] if year == 2007 else base

    store = MemoryStore()
    with pytest.raises(sp.BuildError, match="2007: 1 of 61 CNES rows match no municipality"):
        run(store, tmp_path, *inputs(store, rows))
    profile = json.loads(out.read_text(encoding="utf-8"))
    assert profile == {
        "check": "samu_municipality_code",
        "counts": [["2007", "not_in_reference", 1], ["2007", "ok", 60]],
    }


def test_unmatched_codes_at_one_percent_pass_and_are_counted(tmp_path):
    def rows(year: int) -> list[tuple[str, str]]:
        base = year_rows(year) * 33 + [("120001", "02")]
        return [*base, ("999999", "02")] if year == 2007 else base

    store = MemoryStore()
    m = run(store, tmp_path, *inputs(store, rows))
    assert "2007: rows=101 unmatched_rows=1" in m["notes"]
    assert read_panel(store, m).height == 80


def test_federal_district_regions_count_as_brasilia(tmp_path):
    """CNES gives DF's administrative regions codes 530020-530180 (run 47201579987)."""

    def rows(year: int) -> list[tuple[str, str]]:
        base = year_rows(year)
        if year == 2018:
            base += [("530020", "42"), ("530180", "42"), ("530180", "02"), ("530135", "76")]
        return base

    store = MemoryStore()
    m = run(store, tmp_path, *inputs(store, rows))
    df = read_panel(store, m).filter(pl.col("cd_ibge") == "5300108", pl.col("year") == 2018)
    assert df.row(0, named=True) == {
        "cd_ibge": "5300108",
        "year": 2018,
        "n_mobile_urgency": 2,
        "n_regulation": 2,
        "n_establishments": 6,
        "in_cnes": True,
        "first_samu_year": 2018,
    }
    assert "2018: rows=11 unmatched_rows=0 df_region_rows=4 " in m["notes"]
    assert "2017: rows=7 unmatched_rows=0 df_region_rows=0 " in m["notes"]


def test_a_code_of_another_state_is_not_moved_to_brasilia(tmp_path):
    def rows(year: int) -> list[tuple[str, str]]:
        base = year_rows(year) * 40
        return [*base, ("520000", "42"), ("520000", "02")] if year == 2009 else base

    store = MemoryStore()
    with pytest.raises(sp.BuildError, match="2009: 2 of 122 CNES rows match no municipality"):
        run(store, tmp_path, *inputs(store, rows))


def test_towns_sharing_six_digits_stop():
    munis = pl.DataFrame({"cd_ibge": ["1200013", "1200014"]})
    with pytest.raises(sp.BuildError, match="share their first six digits"):
        sp.code_map(munis)


def test_the_hash_covers_the_acquire_code():
    names = {p.name for p in sp.CODE_MODULES}
    assert names == {"samu_panel.py", "cnes.py"}


def test_real_catalog_entry():
    entry = dataset("samu_panel")
    assert entry["derived"] == "data/derived/samu_panel/"
    assert "sealed" not in entry  # a treatment, not an outcome: no sealed folder
    blocks = [tuple(b) for b in dataset("datasus_cnes_st")["cnes"]["blocks"]]
    assert blocks == BLOCKS
    assert (sp.YEARS[0], sp.YEARS[-1]) == (blocks[0][0], blocks[-1][1])
    assert (REPO / "pipeline" / "build" / "samu_panel.py").is_file()
