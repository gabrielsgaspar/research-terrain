"""Draw the platform segments a model labels (decision 0018, idea 0020). Run once, locally.

    uv run python scripts/platform_label_sample.py

Reads the built `platform_segments` (exploration half: `segments_2020.parquet`,
`segments_2024.parquet`, `candidacies.parquet`) and `rain_exposure` through their manifests
on main (each file checked against its SHA-256). Each distinct segment key takes the
stratum of its first occurrence (by year, town, candidacy, segment): the exposure group of
its town and election (`hit` if exposed or in drought in that election's window, else
`not`) and its state. Draws `adaptlabels.N_TEXTS` keys with seed `adaptlabels.SEED`, equal
shares per exposure group and proportional to state within a group, and marks
`adaptlabels.N_SECOND` of them for a second labelling pass. Writes, in the git-ignored
`build/platform_texts/`:

- `sample.jsonl`: one line per text, `{"key": ..., "text": ...}`, nothing else (no town,
  candidate, party, year or exposure);
- `second_pass.txt`: the keys of the marked texts, one per line.

It prints counts only, never a text. Delete `build/platform_texts/` once the labels are
written.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

import polars as pl

from terrain import adaptlabels
from terrain.builds.platform_segments import YEARS, segments_name
from terrain.builds.polling_place_tenure import _fetch, _file
from terrain.catalog import REPO
from terrain.storage import GCSStore

MANIFESTS = REPO / "data" / "manifests" / "build"
OUT = REPO / "build" / "platform_texts"


def strata(segs: pl.DataFrame, cands: pl.DataFrame, exposure: pl.DataFrame) -> pl.DataFrame:
    """One row per distinct key: `key`, `group` and `uf` of its first occurrence."""
    hit = exposure.select(
        pl.col("cd_ibge"),
        pl.col("election").cast(pl.Int32).alias("year"),
        pl.when(pl.col("exposed") | pl.col("drought"))
        .then(pl.lit("hit"))
        .otherwise(pl.lit("not"))
        .alias("group"),
    )
    first = (
        segs.sort("year", "cd_ibge", "sq_candidato", "seg")
        .unique("key", keep="first", maintain_order=True)
        .join(
            cands.select("year", "sq_candidato", pl.col("sg_uf").alias("uf")),
            on=["year", "sq_candidato"],
            how="left",
        )
        .join(hit, on=["cd_ibge", "year"], how="left")
    )
    missing = first.filter(pl.col("uf").is_null() | pl.col("group").is_null()).height
    if missing:
        raise SystemExit(f"{missing} keys have no state or no exposure")
    return first.select("key", "group", "uf", "text")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.parse_args(argv)
    segments_manifest = json.loads(
        (MANIFESTS / "platform_segments.json").read_text(encoding="utf-8")
    )
    exposure_manifest = json.loads((MANIFESTS / "rain_exposure.json").read_text(encoding="utf-8"))
    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)

        def frame(manifest: dict, name: str, columns: list[str]) -> pl.DataFrame:
            path = _fetch(store, _file(manifest, "/" + name), work)
            try:
                return pl.read_parquet(path, columns=columns)
            finally:
                path.unlink(missing_ok=True)

        seg_cols = ["year", "cd_ibge", "sq_candidato", "seg", "key", "text"]
        segs = pl.concat(frame(segments_manifest, segments_name(y), seg_cols) for y in YEARS)
        cands = frame(segments_manifest, "candidacies.parquet", ["year", "sq_candidato", "sg_uf"])
        exposure = frame(
            exposure_manifest,
            "rain_exposure.parquet",
            ["cd_ibge", "election", "exposed", "drought"],
        )
    keyed = strata(segs, cands, exposure)
    chosen, second = adaptlabels.sample_keys(
        keyed.select("key", "group", "uf"), adaptlabels.N_TEXTS, adaptlabels.N_SECOND
    )
    picked = keyed.filter(pl.col("key").is_in(chosen)).sort("key")
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "sample.jsonl", "w", encoding="utf-8") as out:
        for key, text in picked.select("key", "text").iter_rows():
            out.write(json.dumps({"key": key, "text": text}, ensure_ascii=False) + "\n")
    (OUT / "second_pass.txt").write_text("".join(k + "\n" for k in second), encoding="utf-8")
    print(f"segments={segs.height}, distinct_keys={keyed.height}")
    pools = keyed.group_by("group").len().sort("group")
    drawn = picked.group_by("group").len().sort("group")
    for (g, n), (_, k) in zip(pools.iter_rows(), drawn.iter_rows(), strict=True):
        print(f"group {g}: keys={n}, drawn={k}")
    by_uf = picked.group_by("group", "uf").len().sort("group", "uf")
    print("drawn by group and state: " + ", ".join(f"{g}/{u}={n}" for g, u, n in by_uf.iter_rows()))
    print(f"sample={len(chosen)}, second_pass={len(second)}, written to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
