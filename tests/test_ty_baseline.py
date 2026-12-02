"""ty's baseline (`ty-baseline.json`) holds old diagnostics only, and only shrinks.

It exists because the modules it lists are hashed into build output keys:
editing them only to satisfy the checker would make the next pipeline run
rebuild their data. New code gets no entries: its errors are fixed.
"""

import json
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
BASELINE = REPO / "ty-baseline.json"
# The size of the baseline when it was written (2026-12-02). Lower it when an
# entry is fixed; never raise it.
MAX_ENTRIES = 25


def entries() -> dict[str, list]:
    return json.loads(BASELINE.read_text(encoding="utf-8"))["files"]


def test_the_baseline_is_the_one_ty_reads():
    pyproject = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))
    assert pyproject["tool"]["ty"]["baseline"] == BASELINE.name


def test_the_baseline_only_shrinks():
    assert sum(len(v) for v in entries().values()) <= MAX_ENTRIES


def test_the_baseline_lists_only_modules_hashed_into_build_outputs():
    for path in entries():
        assert path.startswith("src/terrain/builds/") or path == "src/terrain/ibama.py", path
