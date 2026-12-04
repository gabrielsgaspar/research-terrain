"""What each mayoral platform promises about climate risk: segment classes per candidacy.

Idea 0020; decision 0018. Contract: data/contracts/platform_adaptation.md.

The build cuts every mayoral platform of both halves into segments with the code of
`platform_segments` (from the same acquires, so the keys are the same), trains the plain
classifier of `terrain.pixtext.make_classifier` on the model labels of
`data/reference/platform_adaptation_labels.yaml`, and gives every segment of both halves a
class. Exploration-half rows go to the derived folder, the rest to `sealed/outcomes/`, which
is never read. It writes the measure's quality (Cohen's kappa between the two labelling
passes, the classifier's cross-validated macro-F1 on the classes and on the gate's four
groups) for the campaign's gate. No text reaches an output; no model is called. The measure
is model-only until Gabriel's hand labels exist (decision 0018, point 7).
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

import polars as pl
from sklearn.metrics import f1_score

from terrain import adaptlabels, pixtext
from terrain.builds import platform_segments as ps
from terrain.builds.amendments_panel import _fetch_frame
from terrain.builds.cell_outcomes import _upload
from terrain.builds.place_outcomes import read_lists
from terrain.builds.polling_place_tenure import BuildError, _fetch, _file
from terrain.manifest import MANIFEST_NAME, build_manifest, content_hash

__all__ = ["BuildError", "build"]

DATASET = "platform_adaptation"
CANDIDACIES = "candidacies.parquet"
QUALITY = "quality.json"
MIN_LABELS_FOUND = 0.99  # of the labelled keys that must be among exploration segments
PREDICT_CHUNK = 200_000
# Idea 0023's green measure is binary: these classes against RELIEF and NONE. Its k4 reads
# `cv_f1_green` (set by the planner under Gabriel's delegation of 2026-12-03, on 2026-12-04,
# after idea 0020's group F1s were seen).
GREEN_CLASSES = ("ADAPT_SPECIFIC", "ADAPT_GENERIC", "ENV_OTHER")
CODE_MODULES = (
    Path(__file__),
    Path(adaptlabels.__file__),
    Path(pixtext.__file__),
    *ps.CODE_MODULES,
)
COUNT_COLUMNS = tuple(f"n_{c.lower()}" for c in adaptlabels.CLASSES)
SHARE_COLUMNS = tuple(f"share_{c.lower()}" for c in adaptlabels.CLASSES)
CANDIDACY_SCHEMA = pl.Schema(
    {
        "year": pl.Int32,
        "cd_ibge": pl.Utf8,
        "sg_uf": pl.Utf8,
        "sq_candidato": pl.Utf8,
        "status": pl.Utf8,
        "segments": pl.Int32,
        **dict.fromkeys(COUNT_COLUMNS, pl.Int32),
        **dict.fromkeys(SHARE_COLUMNS, pl.Float64),
        "any_specific": pl.Boolean,
    }
)
SEGMENT_SCHEMA = pl.Schema(
    {
        "year": pl.Int32,
        "cd_ibge": pl.Utf8,
        "sq_candidato": pl.Utf8,
        "seg": pl.Int32,
        "key": pl.Utf8,
        "class": pl.Utf8,
    }
)


def segment_classes_name(year: int) -> str:
    return f"segment_classes_{year}.parquet"


def code_sources() -> list[str]:
    return [m.read_text(encoding="utf-8") for m in sorted(set(CODE_MODULES))]


def sha256_path(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def input_hash(entries: list[dict[str, Any]], split_shas: list[str], refs: list[str]) -> str:
    shas = ",".join(sorted(f["sha256"] for f in entries))
    return content_hash(shas, ",".join(split_shas), ",".join(refs), *code_sources())


# --- The measure


def train_texts(labels: dict[str, Any], explore_segs: pl.DataFrame) -> tuple[list[str], list[str]]:
    """The labelled keys' texts (first exploration-half occurrence) and their classes, sorted
    by key. Stops if less than `MIN_LABELS_FOUND` of the keys are among the segments."""
    texts = (
        explore_segs.select("key", "text")
        .filter(pl.col("key").is_in(list(labels)))
        .unique("key", keep="first", maintain_order=True)
        .sort("key")
    )
    if texts.height < MIN_LABELS_FOUND * len(labels):
        raise BuildError(
            f"{len(labels) - texts.height} of {len(labels)} labelled keys are not among the "
            f"exploration-half segments (at most {1 - MIN_LABELS_FOUND:.0%})"
        )
    keys = texts["key"].to_list()
    return texts["text"].to_list(), [labels[k]["class"] for k in keys]


def green_f1(truth: list[str], predicted: list[str]) -> float:
    """F1 of the merged GREEN class (`GREEN_CLASSES`) against all other classes."""
    return float(
        f1_score([c in GREEN_CLASSES for c in truth], [c in GREEN_CLASSES for c in predicted])
    )


def quality(doc: dict[str, Any], texts: list[str], classes: list[str], seed: int) -> dict[str, Any]:
    """Kappa between the labelling passes and the classifier's cross-validated scores, on
    the five classes and on the gate's four groups (`adaptlabels.GROUPS`)."""
    n_second, kappas = adaptlabels.kappa(doc["labels"])
    predicted = pixtext.cross_validate(texts, classes, seed=seed)
    per_class = f1_score(classes, predicted, labels=list(adaptlabels.CLASSES), average=None)
    g_true = [adaptlabels.GROUPS[c] for c in classes]
    g_pred = [adaptlabels.GROUPS[c] for c in predicted]
    per_group = f1_score(g_true, g_pred, labels=list(adaptlabels.GROUP_NAMES), average=None)
    by_class = {c: float(f) for c, f in zip(adaptlabels.CLASSES, per_class, strict=True)}
    return {
        "measure": adaptlabels.MODEL_ONLY,
        "labels": len(texts),
        "label_counts": dict(sorted(Counter(classes).items())),
        "second_pass": n_second,
        "kappa_classes": kappas["classes"],
        "kappa_groups": kappas["groups"],
        "cv_folds": pixtext.CV_FOLDS,
        **{f"cv_{k}": v for k, v in pixtext.scores(classes, predicted).items()},
        **{f"cv_{k}_groups": v for k, v in pixtext.scores(g_true, g_pred).items()},
        "cv_f1_by_class": by_class,
        "cv_f1_by_group": {
            g: float(f) for g, f in zip(adaptlabels.GROUP_NAMES, per_group, strict=True)
        },
        "cv_f1_specific": by_class[adaptlabels.SPECIFIC],
        "cv_f1_green": green_f1(classes, predicted),
        "model": doc["model"],
        "date": str(doc["date"]),
        "codebook_sha256": doc["codebook_sha256"],
        "seed": seed,
    }


def classify(classifier: Any, texts: list[str]) -> list[str]:
    out: list[str] = []
    for start in range(0, len(texts), PREDICT_CHUNK):
        out.extend(classifier.predict(texts[start : start + PREDICT_CHUNK]).tolist())
    return out


def candidacy_measure(cands: pl.DataFrame, classes: pl.DataFrame) -> pl.DataFrame:
    """One row per candidacy: segments by class, their shares (null without segments) and
    whether any segment is `ADAPT_SPECIFIC`."""
    counts = classes.group_by("year", "sq_candidato").agg(
        (pl.col("class") == c).sum().alias(n)
        for c, n in zip(adaptlabels.CLASSES, COUNT_COLUMNS, strict=True)
    )
    out = cands.select("year", "cd_ibge", "sg_uf", "sq_candidato", "status", "segments").join(
        counts, on=["year", "sq_candidato"], how="left"
    )
    out = out.with_columns(pl.col(n).fill_null(0) for n in COUNT_COLUMNS)
    total = pl.col("segments")
    out = out.with_columns(
        *(
            pl.when(total > 0).then(pl.col(n) / total).otherwise(None).alias(s)
            for n, s in zip(COUNT_COLUMNS, SHARE_COLUMNS, strict=True)
        ),
        pl.when(total > 0)
        .then(pl.col("n_adapt_specific") > 0)
        .otherwise(None)
        .alias("any_specific"),
    )
    bad = out.filter(pl.sum_horizontal(*COUNT_COLUMNS) != total).height
    if bad:
        raise BuildError(f"{bad} candidacies have class counts that do not sum to segments")
    return (
        out.select(list(CANDIDACY_SCHEMA))
        .cast(CANDIDACY_SCHEMA)
        .sort("year", "cd_ibge", "sq_candidato")
    )


def check_no_text(paths: list[Path], texts: list[str]) -> None:
    """Stop if a long segment text appears in an output file's bytes."""
    probes = sorted({t for t in texts if len(t) >= 40})[:200]
    for path in paths:
        blob = path.read_bytes()
        if any(p.encode("utf-8") in blob for p in probes):
            raise BuildError(f"{path.name} holds a segment text")


# --- Build


def build(
    store: Any,
    acquire_manifests: dict[int, dict[str, dict[str, Any]]],
    candidates_manifest: dict[str, Any],
    municipalities_manifest: dict[str, Any],
    *,
    blocks: dict[str, list[str]],
    labels_path: Path,
    codebook_path: Path,
    derived_root: str,
    sealed_root: str,
    tmp_dir: Path,
    code_commit: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build the measure per half and `quality.json`; return the manifest (the caller writes
    it when `status` is `created`). The sealed folder is never listed or read. Nothing is
    uploaded unless every check has passed."""
    doc = adaptlabels.load_labels(labels_path)
    codebook_sha = sha256_path(codebook_path)
    if doc["codebook_sha256"] != codebook_sha:
        raise BuildError("the labels were made with another codebook")
    labels: dict[str, Any] = doc["labels"]
    seed = int(doc["seed"])

    explore, split_shas = read_lists(store)
    explore_ids = sorted(explore)
    yearly = ps.acquire_entries(acquire_manifests, blocks)
    cand_entry = _file(candidates_manifest, "/candidates.parquet")
    muni_entry = _file(municipalities_manifest, "/municipalities.parquet")
    entries = [*(f for files in yearly.values() for f in files), cand_entry, muni_entry]
    hashed = input_hash(entries, split_shas, [sha256_path(labels_path), codebook_sha])
    derived_prefix = f"{derived_root}{hashed}/"
    sealed_prefix = f"{sealed_root}{hashed}/"
    if store.exists(derived_prefix + MANIFEST_NAME):
        existing = json.loads(store.read_bytes(derived_prefix + MANIFEST_NAME))
        existing["status"] = "unchanged"
        return existing

    munis = _fetch_frame(store, muni_entry, tmp_dir, ps.ap.MUNICIPALITY_COLUMNS)
    if munis.filter(pl.col("cd_tse").is_not_null())["cd_tse"].is_duplicated().any():
        raise BuildError("municipalities: a cd_tse appears twice")
    cands, _ = ps.mayoral_candidacies(
        _fetch_frame(store, cand_entry, tmp_dir, ps.CANDIDATE_COLUMNS), munis
    )

    is_explore = pl.col("cd_ibge").is_in(explore_ids)
    cand_tables, seg_tables = [], []
    for y, files in yearly.items():
        frames = []
        for f in files:
            path = _fetch(store, f, tmp_dir)
            try:
                frames.append(ps.read_pdfs(path))
            finally:
                path.unlink(missing_ok=True)
        pdfs = pl.concat(frames)
        del frames
        if pdfs.filter(pl.col("year") != y).height:
            raise BuildError(f"{y}: the acquire's files hold another year")
        year_cands, segs = ps.year_tables(y, cands, pdfs, Counter())
        del pdfs
        cand_tables.append(year_cands)
        seg_tables.append(segs.select("year", "cd_ibge", "sq_candidato", "seg", "key", "text"))
    all_cands = pl.concat(cand_tables)
    segs = pl.concat(seg_tables)
    del seg_tables

    texts, classes = train_texts(labels, segs.filter(is_explore))
    q = quality(doc, texts, classes, seed)
    classifier = pixtext.make_classifier(seed).fit(texts, classes)
    predicted = classify(classifier, segs["text"].to_list())
    probes = segs.filter(is_explore)["text"].head(5000).to_list()
    seg_classes = segs.drop("text").with_columns(pl.Series("class", predicted, dtype=pl.Utf8))
    del segs, predicted
    measure = candidacy_measure(all_cands, seg_classes)

    derived_dir, sealed_dir = tmp_dir / "derived", tmp_dir / "sealed"
    derived_dir.mkdir(exist_ok=True)
    sealed_dir.mkdir(exist_ok=True)
    sealed_local = [sealed_dir / CANDIDACIES]
    derived_local = [derived_dir / CANDIDACIES]
    measure.filter(~is_explore).write_parquet(sealed_local[0])
    measure.filter(is_explore).write_parquet(derived_local[0])
    for y in ps.YEARS:
        path = derived_dir / segment_classes_name(y)
        seg_classes.filter(is_explore & (pl.col("year") == y)).select(list(SEGMENT_SCHEMA)).cast(
            SEGMENT_SCHEMA
        ).write_parquet(path, compression="zstd")
        derived_local.append(path)
    quality_file = derived_dir / QUALITY
    quality_file.write_text(json.dumps(q, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    derived_local.append(quality_file)
    check_no_text([*sealed_local, *derived_local], probes)

    explore_measure = measure.filter(is_explore)
    notes = [
        adaptlabels.MODEL_ONLY,
        f"labels={q['labels']}, second_pass={q['second_pass']}, "
        f"kappa_classes={q['kappa_classes']}, kappa_groups={q['kappa_groups']}",
        f"cv_macro_f1_groups={q['cv_macro_f1_groups']:.4f}, "
        f"cv_macro_f1={q['cv_macro_f1']:.4f}, cv_f1_specific={q['cv_f1_specific']:.4f}, "
        f"cv_f1_green={q['cv_f1_green']:.4f}",
        "cv_f1_by_group: " + ", ".join(f"{g}={f:.3f}" for g, f in q["cv_f1_by_group"].items()),
        "cv_f1_by_class: " + ", ".join(f"{c}={f:.3f}" for c, f in q["cv_f1_by_class"].items()),
        "label_counts: " + ", ".join(f"{c}={n}" for c, n in q["label_counts"].items()),
    ]
    for y in ps.YEARS:
        e = explore_measure.filter(pl.col("year") == y)
        notes.append(
            f"{y} explore: candidacies={e.height}, "
            f"with_segments={e.filter(pl.col('segments') > 0).height}, "
            f"segments={int(e['segments'].sum() or 0)}"
        )

    # Every check has passed. Sealed first; the manifest is the caller's last step.
    sealed_files = [_upload(store, sealed_prefix + p.name, p) for p in sealed_local]
    out_files = [_upload(store, derived_prefix + p.name, p) for p in derived_local]
    manifest = build_manifest(
        dataset=DATASET,
        stage="build",
        status="created",
        gcs_prefix=derived_prefix,
        files=out_files,
        inputs=[
            m["gcs_prefix"] + MANIFEST_NAME
            for m in (
                *(acquire_manifests[y][b] for y in ps.YEARS for b in sorted(blocks)),
                candidates_manifest,
                municipalities_manifest,
            )
        ],
        notes="; ".join(notes),
        code_commit=code_commit,
        created_at=created_at,
    )
    manifest["sealed_files"] = sealed_files
    return manifest
