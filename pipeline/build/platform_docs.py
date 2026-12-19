"""Whole mayoral platforms of 2016, 2020 and 2024, exploration half only (idea 0050).

Contract: data/contracts/platform_docs.md. Logic: terrain.builds.platform_docs.
"""

from __future__ import annotations

import argparse
import json
import os
import tempfile
from pathlib import Path

from terrain import platforms
from terrain.builds.platform_docs import YEARS, BuildError, build
from terrain.catalog import REPO, dataset
from terrain.manifest import write_manifest
from terrain.storage import GCSStore

MANIFESTS = REPO / "data" / "manifests"


def _load(stage: str, name: str) -> dict:
    path = MANIFESTS / stage / f"{name}.json"
    if not path.exists():
        raise BuildError(f"no manifest on main for {stage} {name}")
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest-out", required=True, type=Path)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    out = dataset("platform_docs")
    blocks = platforms.blocks(dataset(platforms.ENTRY))
    with tempfile.TemporaryDirectory() as tmp:
        manifest = build(
            store,
            {y: {b: _load("acquire", platforms.target(y, b)) for b in blocks} for y in YEARS},
            _load("build", "tse_candidates"),
            _load("build", "municipalities"),
            blocks=blocks,
            derived_root=out["derived"],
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
