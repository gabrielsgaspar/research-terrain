"""The platform label file, kappa and the stratified sample (terrain.adaptlabels)."""

from __future__ import annotations

import hashlib
import random

import polars as pl
import pytest
import yaml

from terrain import adaptlabels as al
from terrain.builds.polling_place_tenure import BuildError


def key(i):
    return hashlib.sha256(str(i).encode()).hexdigest()


def test_group_quotas_equal_then_redistributed():
    assert al.group_quotas({"hit": 100, "not": 100}, 50) == {"hit": 25, "not": 25}
    assert al.group_quotas({"hit": 10, "not": 100}, 50) == {"hit": 10, "not": 40}
    assert al.group_quotas({"hit": 0, "not": 30}, 30) == {"hit": 0, "not": 30}
    with pytest.raises(ValueError, match="available"):
        al.group_quotas({"hit": 1, "not": 1}, 3)


def pool(seed, n=2000):
    rng = random.Random(seed)
    return pl.DataFrame(
        {
            "key": [key(i) for i in range(n)],
            "group": [rng.choice(["hit", "not", "not", "not"]) for _ in range(n)],
            "uf": [rng.choice(["BA", "RS", "SP", "AC"]) for _ in range(n)],
        }
    )


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_sample_is_distinct_stratified_and_repeatable(seed):
    keys = pool(seed)
    chosen, second = al.sample_keys(keys, 400, 50, seed=seed)
    assert len(chosen) == len(set(chosen)) == 400 and chosen == sorted(chosen)
    assert set(second) <= set(chosen) and len(second) == 50
    drawn = keys.filter(pl.col("key").is_in(chosen))
    by_group = dict(drawn.group_by("group").len().iter_rows())
    assert by_group == {"hit": 200, "not": 200}  # equal shares per exposure group
    for group in ("hit", "not"):
        pool_uf = dict(keys.filter(pl.col("group") == group).group_by("uf").len().iter_rows())
        got_uf = dict(drawn.filter(pl.col("group") == group).group_by("uf").len().iter_rows())
        total = sum(pool_uf.values())
        for uf, n in pool_uf.items():
            assert abs(got_uf.get(uf, 0) - 200 * n / total) < 1  # proportional by state
    assert al.sample_keys(keys, 400, 50, seed=seed) == (chosen, second)
    assert al.sample_keys(keys.reverse(), 400, 50, seed=seed) == (chosen, second)


def test_sample_refuses_duplicate_keys():
    keys = pl.DataFrame({"key": [key(1), key(1)], "group": ["hit", "not"], "uf": ["BA", "BA"]})
    with pytest.raises(ValueError, match="twice"):
        al.sample_keys(keys, 1, 0)


def write(tmp_path, doc):
    path = tmp_path / "labels.yaml"
    path.write_text(yaml.safe_dump(doc), encoding="utf-8")
    return path


def good_doc():
    return {
        "model": "m",
        "date": "2026-12-04",
        "codebook_sha256": "0" * 64,
        "seed": al.SEED,
        "labels": {
            key(1): {"class": "ADAPT_SPECIFIC", "second": "ADAPT_SPECIFIC"},
            key(2): {"class": "NONE", "second": "NONE"},
            key(3): {"class": "RELIEF", "second": "NONE"},
            key(4): {"class": "ENV_OTHER"},
        },
    }


def test_load_labels_and_kappa(tmp_path):
    doc = al.load_labels(write(tmp_path, good_doc()))
    n, k = al.kappa(doc["labels"])
    assert n == 3 and k["classes"] == pytest.approx(0.5)  # (2/3 - 1/3) / (1 - 1/3)
    # groups: SPECIFIC/SPECIFIC, NONE/NONE, OTHER_RISK/NONE: the same agreement here
    assert k["groups"] == pytest.approx(0.5)


def test_groups_cover_every_class_and_pool_the_rare_ones():
    assert set(al.GROUPS) == set(al.CLASSES)
    assert set(al.GROUPS.values()) == set(al.GROUP_NAMES)
    assert al.GROUPS["ADAPT_GENERIC"] == al.GROUPS["RELIEF"] == "OTHER_RISK"
    assert al.GROUPS["ADAPT_SPECIFIC"] == "SPECIFIC"


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda d: d.pop("codebook_sha256"), "no codebook_sha256"),
        (lambda d: d["labels"].update({"abc": {"class": "NONE"}}), "not a SHA-256"),
        (lambda d: d["labels"][key(1)].update({"class": "FLOOD"}), "unknown class"),
        (lambda d: d["labels"][key(2)].update({"second": "X"}), "unknown second-pass"),
    ],
)
def test_load_labels_refuses_bad_files(tmp_path, change, message):
    doc = good_doc()
    change(doc)
    with pytest.raises(BuildError, match=message):
        al.load_labels(write(tmp_path, doc))
