"""Draw the Pix work-plan texts a model labels (decision 0018). Run once, locally, by Gabriel.

    uv run python scripts/pix_label_sample.py

Reads the acquired `cgu_amendments` zip and the `municipalities` table through the catalog
and their manifests (each file checked against its SHA-256), and the two exploration lists.
Keeps the work-plan rows of exploration-half municipalities, draws 3,000 distinct texts with
seed 20261121, stratified by amendment year, and marks 500 of them for a second labelling
pass. Writes, in the git-ignored `build/pix_texts/`:

- `sample.jsonl`: one line per text, `{"key": ..., "text": ...}`, nothing else (no place,
  amendment, value or year);
- `second_pass.txt`: the keys of the 500 marked texts, one per line.

It prints counts only, never a text. Delete `build/pix_texts/` once the labels are written.

    uv run python scripts/pix_label_sample.py --extend

draws a further 3,000 texts (500 marked) the same way from the exploration-half texts not
yet in `data/reference/pix_object_labels.yaml`, with seed 20261122 (`EXTEND_SEED`). The
first sample (seed 20261121) gave a cross-validated macro-F1 on groups of 0.788; Gabriel
asked for 3,000 more labels on 2026-11-22.

    uv run python scripts/pix_label_sample.py --handlabel

draws 200 texts for Gabriel to label by hand (decision 0018, point 7), with equal
probability and seed 20261130 (`HANDLABEL_SEED`), from the exploration-half texts not in
the label file (the classifier never trained on them, as on the confirmation half). Writes
`build/handlabel_0013/handlabel_0013.ods`: sheet Label (number, text, an empty class
column, an optional note, key) and sheet Classes (how to label, then the codebook). No
model label is shown. It prints counts only, never a text.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

import polars as pl

from terrain import ods, pixtext
from terrain.builds.amendments_panel import MUNICIPALITY_COLUMNS, _fetch_frame
from terrain.builds.place_outcomes import read_lists
from terrain.builds.polling_place_tenure import _fetch, _file
from terrain.catalog import REPO
from terrain.storage import GCSStore

MANIFESTS = REPO / "data" / "manifests"
OUT = REPO / "build" / "pix_texts"
LABELS = REPO / "data" / "reference" / "pix_object_labels.yaml"
N_TEXTS = 3000
N_SECOND = 500
EXTEND_SEED = pixtext.SEED + 1  # 20261122: the second sample
HANDLABEL_SEED = 20261130  # the hand-labelling sample (decision 0018, point 7)
N_HAND = 200
HAND_OUT = REPO / "build" / "handlabel_0013"
HAND_FILE = "handlabel_0013.ods"
CODEBOOK = REPO / "data" / "reference" / "pix_object_codebook.md"
HAND_HEADER = ["n", "text", "class", "note", "key"]
HAND_HELP = [
    "How to label (decision 0018, point 7).",
    "In the sheet Label, type one class code in column C (class) for each text.",
    "Class codes: " + ", ".join(pixtext.CLASSES) + ".",
    "Judge only the text, as the codebook below says. Specificity is not asked.",
    "Column D (note) is optional. Do not change columns A, B or E.",
    "When done, save the file in place, as ODS, and tell Claude Code.",
    "",
]


def codebook_lines(text: str) -> list[str]:
    """The codebook up to its answer format, which is for the labelling model only."""
    return text.split("\n## Answer format")[0].rstrip("\n").split("\n")


def write_handlabel(
    keys: pl.DataFrame, out: Path, codebook: str, seed: int = HANDLABEL_SEED
) -> list[str]:
    """The hand-labelling file: `N_HAND` texts drawn with equal probability, in random order.

    Sheet Label: one row per text (number, text, an empty class and note, key). Sheet
    Classes: how to label, then the codebook. No model label appears. Returns the keys in
    the order shown.
    """
    chosen = pixtext.simple_sample(keys["key"].to_list(), N_HAND, seed)
    texts = dict(keys.select("key", "text").iter_rows())
    label = [HAND_HEADER] + [[str(i + 1), texts[k], "", "", k] for i, k in enumerate(chosen)]
    classes = [[line] for line in HAND_HELP + codebook_lines(codebook)]
    ods.write_ods(
        out / HAND_FILE,
        {"Label": label, "Classes": classes},
        {"Label": [1.2, 16.0, 4.0, 5.0, 3.0], "Classes": [24.0]},
    )
    return chosen


def _load(stage: str, name: str) -> dict:
    return json.loads((MANIFESTS / stage / f"{name}.json").read_text(encoding="utf-8"))


def unlabelled(keys: pl.DataFrame, labelled: set[str]) -> pl.DataFrame:
    """The keys not in the label file yet."""
    return keys.filter(~pl.col("key").is_in(sorted(labelled)))


def exploration_keys(plans: pl.DataFrame, explore: frozenset[str]) -> pl.DataFrame:
    """One row per distinct text of exploration-half plans: `key`, `text`, `year` (the
    earliest amendment year the text appears under there)."""
    mine = plans.filter(pl.col("cd_ibge").is_in(sorted(explore)))
    return mine.group_by("key").agg(pl.col("text").first(), pl.col("year").min()).sort("key")


def write_sample(
    keys: pl.DataFrame, out: Path, seed: int = pixtext.SEED
) -> tuple[list[str], list[str]]:
    chosen, second = pixtext.sample_keys(keys.select("key", "year"), N_TEXTS, N_SECOND, seed)
    texts = dict(keys.select("key", "text").iter_rows())
    out.mkdir(parents=True, exist_ok=True)
    with (out / "sample.jsonl").open("w", encoding="utf-8") as f:
        for key in chosen:
            f.write(json.dumps({"key": key, "text": texts[key]}, ensure_ascii=False) + "\n")
    (out / "second_pass.txt").write_text("".join(k + "\n" for k in second), encoding="utf-8")
    return chosen, second


def main() -> int:
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--extend", action="store_true", help="draw 3,000 texts not yet labelled")
    mode.add_argument(
        "--handlabel", action="store_true", help="draw 200 unlabelled texts for hand labelling"
    )
    args = parser.parse_args()
    store = GCSStore(os.environ.get("TERRAIN_BUCKET", "research-terrain"))
    explore, _ = read_lists(store)
    cgu_entry = _file(_load("acquire", "cgu_amendments"), "/EmendasParlamentares.zip")
    muni_entry = _file(_load("build", "municipalities"), "/municipalities.parquet")
    with tempfile.TemporaryDirectory() as tmp:
        munis = _fetch_frame(store, muni_entry, Path(tmp), MUNICIPALITY_COLUMNS)
        zip_path = _fetch(store, cgu_entry, Path(tmp))
        plans = pixtext.plans_with_municipality(pixtext.read_plans(zip_path), munis)
    keys = exploration_keys(plans, explore)
    if args.handlabel:
        labelled = set(pixtext.load_labels(LABELS)["labels"])
        pool = unlabelled(keys, labelled)
        chosen = write_handlabel(pool, HAND_OUT, CODEBOOK.read_text(encoding="utf-8"))
        print(f"distinct exploration-half texts: {keys.height}")
        print(f"already model-labelled: {len(labelled)}")
        print(f"distinct unlabelled exploration-half texts to draw from: {pool.height}")
        print(f"sampled with equal probability, seed {HANDLABEL_SEED}: {len(chosen)}")
        print(f"written: {HAND_OUT / HAND_FILE}")
        return 0
    seed = pixtext.SEED
    if args.extend:
        labelled = set(pixtext.load_labels(LABELS)["labels"])
        print(f"already labelled: {len(labelled)}")
        keys, seed = unlabelled(keys, labelled), EXTEND_SEED
    chosen, second = write_sample(keys, OUT, seed)
    per_year = keys.filter(pl.col("key").is_in(chosen)).group_by("year").len().sort("year")
    print(f"plan rows: {plans.height}")
    print(f"plan rows with a municipality: {plans['cd_ibge'].drop_nulls().len()}")
    print(f"plan rows with no municipality (states, DF): {plans['name_key'].null_count()}")
    print(
        "plan rows naming a municipality that matches none: "
        f"{plans.filter(pl.col('name_key').is_not_null() & pl.col('cd_ibge').is_null()).height}"
    )
    print(f"distinct exploration-half texts to draw from: {keys.height}")
    print("sampled per amendment year: " + ", ".join(f"{y}:{n}" for y, n in per_year.iter_rows()))
    print(f"sampled: {len(chosen)}, marked for a second pass: {len(second)}")
    print(f"written: {OUT / 'sample.jsonl'} and {OUT / 'second_pass.txt'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
