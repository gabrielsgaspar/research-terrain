"""Amendment payments to town governments and MiDES commitments by procurement mode, per
town and month, exploration half only (idea 0049, campaign 0047).

Contract: data/contracts/pix_landing_panel.md. Logic: terrain.builds.pix_landing_panel.
"""

from __future__ import annotations

import argparse
import json
import os
import tempfile
from pathlib import Path

from terrain.builds.pix_landing_panel import BuildError, build
from terrain.catalog import REPO, dataset
from terrain.manifest import write_manifest
from terrain.storage import GCSStore

MANIFESTS = REPO / "data" / "manifests"


def _load(stage: str, name: str) -> dict:
    path = MANIFESTS / stage / f"{name}.json"
    if not path.exists():
        raise BuildError(f"the manifest of {name} ({stage}) is missing")
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest-out", required=True, type=Path)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    panel = dataset("pix_landing_panel")
    with tempfile.TemporaryDirectory() as tmp:
        manifest = build(
            store,
            _load("acquire", "mides_mode_monthly"),
            _load("acquire", "cgu_amendments"),
            _load("build", "municipalities"),
            _load("acquire", "ibge_population_annual"),
            derived_root=panel["derived"],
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
