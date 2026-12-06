"""One row per Transferegov Pix plan of action, with its official budget functions, current and
capital reais, the ADPF 854 flag and the recipient's IBGE code, split by half (decision 0022).

Contract: data/contracts/transferegov_pix_plans.md. Logic: terrain.builds.transferegov_pix_plans.
"""

from __future__ import annotations

import argparse
import json
import os
import tempfile
from pathlib import Path

from terrain.builds.transferegov_pix_plans import BuildError, build
from terrain.catalog import REPO, dataset
from terrain.manifest import write_manifest
from terrain.storage import GCSStore

MANIFESTS = REPO / "data" / "manifests"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest-out", required=True, type=Path)
    args = parser.parse_args()

    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    entry = dataset("transferegov_pix_plans")
    acquired = json.loads(
        (MANIFESTS / "acquire" / "transferegov_pix_plans.json").read_text(encoding="utf-8")
    )
    with tempfile.TemporaryDirectory() as tmp:
        manifest = build(
            store,
            acquired,
            derived_root=entry["derived"],
            sealed_root=entry["sealed"],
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
