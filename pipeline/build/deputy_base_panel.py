"""Federal deputies' base towns per year, exploration half only (idea 0035, campaign 0036).

Contract: data/contracts/deputy_base_panel.md. Logic: terrain.builds.deputy_base_panel.
"""

from __future__ import annotations

import argparse
import json
import os
import tempfile
from pathlib import Path

from terrain.builds.deputy_base_panel import SPEECH_LEGISLATURES, BuildError, build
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
    out = dataset("deputy_base_panel")
    with tempfile.TemporaryDirectory() as tmp:
        manifest = build(
            store,
            _load("acquire", "tse_general"),
            _load("acquire", "camara_deputies"),
            [_load("acquire", f"camara_speeches_{n}") for n in SPEECH_LEGISLATURES],
            _load("build", "camara_speech_towns"),
            _load("acquire", "cgu_amendments"),
            _load("build", "rain_exposure"),
            _load("build", "municipalities"),
            _load("acquire", "ibge_municipalities"),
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
