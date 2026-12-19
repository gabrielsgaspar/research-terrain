"""Tests for explore/0050_aitext_bound.py on a made-up world (tests/aitext_world.py)."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from terrain.storage import MemoryStore

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aitext_world as world  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "aitext_bound", REPO / "explore" / "0050_aitext_bound.py"
)
bound = importlib.util.module_from_spec(SPEC)
sys.modules["aitext_bound"] = bound
SPEC.loader.exec_module(bound)

H = "data/derived/"
PATHS = {
    **{f"docs_{y}": f"{H}platform_docs/h/docs_{y}.parquet" for y in bound.YEARS},
    "candidates": f"{H}tse_candidates/h/candidates.parquet",
}
GERUNDS = [world.word("ger", i) + "ando" for i in range(10)]


def stage(monkeypatch, seed, *, ai_share):
    monkeypatch.setattr(world, "COMMON", [*world.COMMON, *GERUNDS])
    monkeypatch.setattr(world, "STYLE", GERUNDS)
    rng = np.random.default_rng(seed)
    store = MemoryStore()
    world.stage_lists(store)
    cands = []
    for year in bound.YEARS:
        docs, c = world.docs_frame(rng, year, ai_share=ai_share if year == 2024 else 0.0)
        store.create(PATHS[f"docs_{year}"], world.parquet(docs.drop("_ai")))
        cands.append(c)
    store.create(PATHS["candidates"], world.parquet(pl.concat(cands)))
    return store


def test_cdf_gap_is_the_shifted_share():
    rng = np.random.default_rng(0)
    early = rng.normal(0, 1, 20000)
    late = np.concatenate([rng.normal(0, 1, 14000), rng.normal(8, 1, 6000)])
    assert abs(bound.cdf_gap(early, late) - 0.3) < 0.02
    assert bound.cdf_gap(early, rng.normal(0, 1, 20000)) < 0.03
    assert bound.cdf_gap(late, early) < 0.03  # nothing shifted down
    assert np.isnan(bound.cdf_gap(np.array([]), late))


@pytest.mark.parametrize("seed", [1, 2])
def test_bounds_find_the_share_of_model_written_platforms(monkeypatch, seed):
    store = stage(monkeypatch, seed, ai_share=0.3)
    summary, r = bound.run(store, PATHS)
    g, x = r["gerunds"], r["excess_index"]
    assert 0.18 < g["target"]["bound"] < 0.42  # the truth is 0.3; a lower bound plus noise
    assert g["target"]["lo"] > g["placebo"]["hi"]
    assert g["placebo"]["bound"] < 0.15
    assert x["target"]["bound"] > 0.15 and x["target"]["words"] > 0
    assert g["target"]["lo"] <= g["target"]["bound"] <= g["target"]["hi"] + 0.05
    assert r["estimates"]["finite"] is True and "Post hoc" in summary


def test_no_model_text_gives_bounds_like_the_placebo(monkeypatch):
    store = stage(monkeypatch, 5, ai_share=0.0)
    _, r = bound.run(store, PATHS)
    g = r["gerunds"]
    assert g["target"]["bound"] < 0.15
    assert g["target"]["lo"] < g["placebo"]["hi"]


def test_no_identifier_is_named_in_the_source():
    source = (REPO / "explore" / "0050_aitext_bound.py").read_text(encoding="utf-8")
    assert "nr_cpf" not in source and "nm_candidato" not in source and "titulo" not in source
