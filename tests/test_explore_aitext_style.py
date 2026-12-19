"""Tests for explore/0050_aitext_style.py on a made-up world (tests/aitext_world.py)."""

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
    "aitext_style", REPO / "explore" / "0050_aitext_style.py"
)
style = importlib.util.module_from_spec(SPEC)
sys.modules["aitext_style"] = style
SPEC.loader.exec_module(style)

H = "data/derived/"
PATHS = {
    **{f"docs_{y}": f"{H}platform_docs/h/docs_{y}.parquet" for y in style.YEARS},
    "candidates": f"{H}tse_candidates/h/candidates.parquet",
}
# Gerund-form words that people use too; the model overuses them. The world's own style
# words (which people never use) stay out, so only the common-word markers can work.
GERUNDS = [world.word("ger", i) + "ando" for i in range(10)]


def stage(tmp_path, monkeypatch, seed, *, ai_share):
    monkeypatch.setattr(world, "COMMON", [*world.COMMON, *GERUNDS])
    monkeypatch.setattr(world, "STYLE", GERUNDS)
    rng = np.random.default_rng(seed)
    store = MemoryStore()
    world.stage_lists(store)
    cands = []
    for year in style.YEARS:
        docs, c = world.docs_frame(rng, year, ai_share=ai_share if year == 2024 else 0.0)
        store.create(PATHS[f"docs_{year}"], world.parquet(docs.drop("_ai")))
        cands.append(c)
    store.create(PATHS["candidates"], world.parquet(pl.concat(cands)))
    ref = tmp_path / "reference.jsonl"
    ref.write_text(world.reference_lines(rng), encoding="utf-8")
    original = style.gate.load_reference
    monkeypatch.setattr(style.gate, "load_reference", lambda path=ref: original(path))
    return store


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_style_share_excess_and_gerunds_find_model_text(tmp_path, monkeypatch, seed):
    store = stage(tmp_path, monkeypatch, seed, ai_share=0.3)
    summary, r = style.run(store, PATHS)
    s = r["style"]
    assert set(s["top_markers"]) <= set(GERUNDS) and s["markers"] >= 7
    assert abs(s["target"]["alpha"] - 0.3) < 0.08
    assert s["placebo"]["alpha"] < 0.03
    assert s["recall"] > 0.9
    x = r["split_excess"]
    # the made-up world is small, so some words pass the 0.01 rule by chance in any
    # comparison: the test is on the size of the rise and on which words lead
    assert {t["word"] for t in x["trend_2024"]["top"][:5]} <= set(GERUNDS)
    assert x["trend_2024"]["max_gap"] > 0.12
    assert x["trend_2024"]["max_gap"] > 1.5 * x["placebo_flat_2020"]["max_gap"]
    g = r["gerunds"]
    assert g["break_2024"]["lo"] > 0
    assert g["heavy_2024"] > 0.2 and g["heavy_2020_placebo"] < 0.12
    assert r["estimates"]["finite"] is True and r["post_hoc"] is True
    assert "Post hoc" in summary


def test_no_model_text_gives_no_signal(tmp_path, monkeypatch):
    store = stage(tmp_path, monkeypatch, 7, ai_share=0.0)
    _, r = style.run(store, PATHS)
    assert r["style"]["target"]["alpha"] < 0.03
    assert r["style"]["reading_post_hoc"] == "against"
    assert r["split_excess"]["trend_2024"]["max_gap"] < 0.12
    assert r["gerunds"]["heavy_2024"] < 0.12
    assert r["gerunds"]["break_2024"]["lo"] < 0 < r["gerunds"]["break_2024"]["hi"]


def test_gerund_rule():
    assert style.is_gerund("promovendo") and style.is_gerund("garantindo")
    assert not style.is_gerund("quando") and not style.is_gerund("mundo")
    assert not style.is_gerund("lindo")  # under six letters
    text = " ".join(["promovendo", "saude", "para", "todos"] * 100)
    assert style.gerund_rate(text) == 250.0
    assert np.isnan(style.gerund_rate("promovendo saude"))


def test_no_identifier_is_named_in_the_source():
    source = (REPO / "explore" / "0050_aitext_style.py").read_text(encoding="utf-8")
    assert "nr_cpf" not in source and "nm_candidato" not in source and "titulo" not in source
