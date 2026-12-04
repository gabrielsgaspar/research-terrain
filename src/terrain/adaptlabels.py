"""Model labels of platform segments: classes, the label file and the sample (idea 0020).

Decision 0018. A model labels a sample of exploration-half platform segments against the
codebook `data/reference/platform_adaptation_codebook.md`; the labels are stored by key
(`terrain.platformtext.text_key`) in `data/reference/platform_adaptation_labels.yaml`, never
with their text. The measure is the plain classifier of `terrain.pixtext.make_classifier`,
trained on those labels and applied by the build `terrain.builds.platform_adaptation` to
every segment of both halves. No model is called here, in tests or in builds.

The sample (`sample_keys`) is stratified by exposure and state (decided by the planner under
Gabriel's delegation of 2026-12-03): each distinct key takes the stratum of its first
occurrence; the exposure groups get equal shares of the sample (a group with too few keys
gives all it has and the rest goes to the others), and within a group each state gets a
share proportional to its keys.
"""

from __future__ import annotations

import random
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import polars as pl
import yaml
from sklearn.metrics import cohen_kappa_score

from terrain.builds.polling_place_tenure import BuildError

CLASSES = ("ADAPT_SPECIFIC", "ADAPT_GENERIC", "RELIEF", "ENV_OTHER", "NONE")
SPECIFIC = "ADAPT_SPECIFIC"
# The four groups of the gate's macro-F1 (k2; decided by the planner under Gabriel's
# delegation of 2026-12-03, before any label): ADAPT_GENERIC and RELIEF are pooled because
# they are rare, and a macro-F1 over five classes could fail on them alone.
GROUPS = {
    "ADAPT_SPECIFIC": "SPECIFIC",
    "ADAPT_GENERIC": "OTHER_RISK",
    "RELIEF": "OTHER_RISK",
    "ENV_OTHER": "ENVIRONMENT",
    "NONE": "NONE",
}
GROUP_NAMES = ("SPECIFIC", "OTHER_RISK", "ENVIRONMENT", "NONE")
MODEL_ONLY = (
    "model-only measure: no person has labelled a text yet (decision 0018, point 7, pending)"
)
SEED = 20261203  # the sample's seed and the classifier's random_state
N_TEXTS = 15000  # the planner's cap on model labels (2026-12-03)
N_SECOND = 1000  # of them, labelled a second time for kappa
HEADER = ("model", "date", "codebook_sha256", "seed", "labels")
_KEY = re.compile(r"[0-9a-f]{64}")


def _largest_remainders(sizes: Sequence[int], n: int) -> list[int]:
    """Split `n` over pools of `sizes` in proportion, by largest remainders (ties by order)."""
    total = sum(sizes)
    if total == 0 or n == 0:
        return [0] * len(sizes)
    quotas = [n * s / total for s in sizes]
    counts = [int(q) for q in quotas]
    order = sorted(range(len(sizes)), key=lambda i: (-(quotas[i] - counts[i]), i))
    for i in order[: n - sum(counts)]:
        counts[i] += 1
    return counts


def group_quotas(sizes: dict[str, int], n: int) -> dict[str, int]:
    """Equal shares of `n` per group, capped at each group's size; what a group cannot fill
    goes to the others in equal shares, again and again."""
    if n > sum(sizes.values()):
        raise ValueError(f"{n} keys asked for, {sum(sizes.values())} available")
    quota = dict.fromkeys(sizes, 0)
    left = n
    open_groups = sorted(g for g, s in sizes.items() if s > 0)
    while left > 0 and open_groups:
        share, extra = divmod(left, len(open_groups))
        for i, g in enumerate(open_groups):
            quota[g] += share + (1 if i < extra else 0)
        left = 0
        for g in open_groups:
            if quota[g] > sizes[g]:
                left += quota[g] - sizes[g]
                quota[g] = sizes[g]
        open_groups = [g for g in open_groups if quota[g] < sizes[g]]
    return quota


def sample_keys(
    keys: pl.DataFrame, n: int, n_second: int, seed: int = SEED
) -> tuple[list[str], list[str]]:
    """Draw `n` distinct keys and `n_second` of them for a second pass; both sorted.

    `keys`: columns `key`, `group` (exposure) and `uf`, one row per distinct key. Pools are
    sorted lists, drawn with `random.Random(seed)`, so the sample depends only on the keys,
    their strata and the seed.
    """
    if keys["key"].is_duplicated().any():
        raise ValueError("a key appears twice")
    sizes = {
        str(r["group"]): int(r["len"]) for r in keys.group_by("group").len().iter_rows(named=True)
    }
    quotas = group_quotas(sizes, n)
    rng = random.Random(seed)
    chosen: list[str] = []
    for group in sorted(quotas):
        pools = (
            keys.filter(pl.col("group") == group)
            .group_by("uf")
            .agg(pl.col("key").sort())
            .sort("uf")["key"]
            .to_list()
        )
        counts = _largest_remainders([len(p) for p in pools], quotas[group])
        for pool, k in zip(pools, counts, strict=True):
            chosen.extend(rng.sample(pool, k))
    chosen.sort()
    second = sorted(rng.sample(chosen, n_second))
    return chosen, second


def load_labels(path: Path) -> dict[str, Any]:
    """The label file: its header and `labels` (key -> {class, second?}).

    Stops on a missing header field, a key that is not a SHA-256 or an unknown class.
    """
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict):
        raise BuildError("the label file is not a mapping")
    for field in HEADER:
        if field not in doc:
            raise BuildError(f"the label file has no {field}")
    for key, entry in doc["labels"].items():
        if not _KEY.fullmatch(str(key)):
            raise BuildError("the label file has a key that is not a SHA-256")
        if entry.get("class") not in CLASSES:
            raise BuildError("the label file has an unknown class")
        if "second" in entry and entry["second"] not in CLASSES:
            raise BuildError("the label file has an unknown second-pass class")
    return doc


def kappa(labels: dict[str, dict[str, str]]) -> tuple[int, dict[str, float | None]]:
    """(texts with a second pass, Cohen's kappa between the passes on classes and on
    `GROUPS`)."""
    pairs = [(e["class"], e["second"]) for e in labels.values() if "second" in e]
    if len(pairs) < 2:
        return len(pairs), {"classes": None, "groups": None}
    first, second = zip(*pairs, strict=True)
    return len(pairs), {
        "classes": float(cohen_kappa_score(first, second)),
        "groups": float(cohen_kappa_score([GROUPS[c] for c in first], [GROUPS[c] for c in second])),
    }
