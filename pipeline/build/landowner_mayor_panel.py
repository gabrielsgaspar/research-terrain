"""Mayoral races with a rural-landholder finalist and the ITR after them, split by half.

Contract: data/contracts/landowner_mayor_panel.md. Logic: terrain.builds.landowner_mayor_panel.
"""

from __future__ import annotations

import argparse
import json
import os
import tempfile
from pathlib import Path

from terrain.builds.landowner_mayor_panel import BuildError, build
from terrain.catalog import REPO, dataset
from terrain.manifest import write_manifest
from terrain.storage import GCSStore

MANIFESTS = REPO / "data" / "manifests"
TESOURO_YEARS = range(2007, 2027)  # one acquire target per year: tesouro_transfers_<year>


def _load(stage: str, name: str) -> dict:
    return json.loads((MANIFESTS / stage / f"{name}.json").read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest-out", required=True, type=Path)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    panel = dataset("landowner_mayor_panel")
    with tempfile.TemporaryDirectory() as tmp:
        manifest = build(
            store,
            _load("build", "tse_results"),
            _load("build", "tse_candidates"),
            _load("build", "candidate_rural_assets"),
            _load("build", "mayor_incumbency_panel"),
            _load("build", "municipalities"),
            _load("acquire", "ibge_population_annual"),
            _load("acquire", "ibge_farm_area_2017"),
            [_load("acquire", f"tesouro_transfers_{y}") for y in TESOURO_YEARS],
            derived_root=panel["derived"],
            sealed_root=panel["sealed"],
            tmp_dir=Path(tmp),
            code_commit=os.environ.get("CODE_COMMIT", ""),
        )
        if manifest["status"] == "created":
            write_manifest(manifest, store, args.manifest_out)
        else:
            args.manifest_out.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": manifest["status"], "gcs_prefix": manifest["gcs_prefix"]}))


if __name__ == "__main__":
    try:
        main()
    except BuildError as err:
        raise SystemExit(f"build failed: {err}") from err
