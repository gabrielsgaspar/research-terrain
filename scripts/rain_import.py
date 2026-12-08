"""Import research-terrain's records into its Rain ledger. Safe to run again: it adds nothing new.

Rain is a uv tool, not a project dependency, so run it with Rain on the path:

    uv run --frozen --with-editable ../rain-agent python scripts/rain_import.py

The logic and its tests: src/terrain/rain_import.py, tests/test_rain_import.py.
"""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Every imported entry is written by the importer, not by a person or an agent.
os.environ["RAIN_ACTOR_KIND"] = "kernel"
os.environ["RAIN_ACTOR_NAME"] = "terrain-import"

import rain  # noqa: E402

from terrain.rain_import import REPORT_PATH, import_terrain  # noqa: E402


def main() -> None:
    report = import_terrain(ROOT, lambda kind, body, **kw: rain.log(kind, body, root=ROOT, **kw))
    written = ", ".join(f"{n} {kind}" for kind, n in sorted(report.written.items())) or "nothing"
    print(f"Written: {written}. Report: {REPORT_PATH}")


if __name__ == "__main__":
    main()
