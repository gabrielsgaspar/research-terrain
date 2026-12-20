"""Tests for the matched-reference step of idea 0050 (made-up world, tests/aitext_world.py):
`scripts/aitext_matched_reference.py` and `explore/0050_aitext_matched.py`."""

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pytest

from terrain import aitext
from terrain.storage import MemoryStore

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aitext_world as world  # noqa: E402

REPO = Path(__file__).resolve().parents[1]


def load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, REPO / path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


make = load("aitext_matched_reference", "scripts/aitext_matched_reference.py")
matched = load("aitext_matched", "explore/0050_aitext_matched.py")

PATHS = {f"docs_{y}": f"data/derived/platform_docs/h/docs_{y}.parquet" for y in matched.YEARS}
MODELS = ("one", "two", "three")
OTHER = [world.word("out", i) for i in range(25)]  # a style no platform uses


def reference(seed: int, style: list[str] | None = None) -> dict:
    """160 human texts and, per model, two model texts for each."""
    rng = np.random.default_rng(seed)
    originals = [world.human_text(rng, 800) for _ in range(160)]
    fit = [i % 2 == 0 for i in range(160)]

    def text() -> str:
        if style is None:
            return world.model_text(rng, 800)
        words = [
            str(rng.choice(style)) if rng.random() < 0.15 else str(rng.choice(world.COMMON))
            for _ in range(800)
        ]
        return " ".join(words)

    written = {m: {k: [text() for _ in originals] for k in make.KINDS} for m in MODELS}
    out = make.assemble(originals, fit, written)
    return {"made": "2026-12-20", "n_docs": 160, "models": dict.fromkeys(MODELS, "x"), **out}


def stage(tmp_path, seed: int, *, ai_share: float, style: list[str] | None = None):
    rng = np.random.default_rng(seed)
    store = MemoryStore()
    world.stage_lists(store)
    for year in matched.YEARS:
        docs, _ = world.docs_frame(rng, year, ai_share=ai_share if year == 2024 else 0.0)
        store.create(PATHS[f"docs_{year}"], world.parquet(docs.drop("_ai")))
    path = tmp_path / "reference.json"
    path.write_text(json.dumps(reference(seed, style)), encoding="utf-8")
    return store, path


def test_assemble_writes_counts_and_no_text():
    ref = reference(1)
    assert set(ref["vocab"]) <= set(world.STYLE) and len(ref["vocab"]) >= 20
    assert not set(ref["vocab"]) & make.BANNED
    n = len(ref["vocab"])
    for m in MODELS:
        assert all(0 <= i < n for i in ref["markers"][m])
        for k in make.KINDS:
            block = ref["rewrites"][m][k]
            assert len(block["fit"]["counts"]) == n and block["fit"]["n_chunks"] == 80 * 8
            assert len(block["test"]) == 80  # the held-out half, by document
            assert all(0 <= i < n for doc in block["test"] for chunk in doc for i in chunk)
    assert max(len(w) for w in json.dumps(ref).split()) < 200  # no run of prose


def test_draw_is_fixed_and_takes_one_platform_a_town():
    rng = np.random.default_rng(0)
    docs, _ = world.docs_frame(rng, 2020)
    a, b = make.draw(docs, 30), make.draw(docs.sample(fraction=1.0, shuffle=True, seed=3), 30)
    assert a["sq_candidato"].to_list() == b["sq_candidato"].to_list()
    assert a.height == 30 and a["cd_ibge"].n_unique() == 30
    assert make.fold_a("2900001") == matched.gate.fold_a("2900001")


def test_versions_ask_three_times_then_read_the_cache(tmp_path):
    calls = []

    def ask(model: str, prompt: str) -> str:
        calls.append(prompt)
        return "- tópico um\n- tópico dois" if prompt.startswith("Liste") else "texto novo"

    first = make.versions(ask, tmp_path, "one", "id", "k", "texto original do plano")
    assert first == {"polish": "texto novo", "expand": "texto novo"} and len(calls) == 3
    assert "texto original" not in calls[2] and "tópico um" in calls[2]  # expand is blind
    assert make.versions(ask, tmp_path, "one", "id", "k", "x") == first and len(calls) == 3


def test_mix_recovers_a_known_share():
    rng = np.random.default_rng(0)
    # a true log-likelihood ratio: N(2, 4) against N(-2, 4) at x is x
    human, model = rng.normal(-2, 2, 40000), rng.normal(2, 2, 5000)
    assert abs(matched.mix(human, model, 0.10) - 0.10) < 0.02
    assert np.isnan(matched.mix(human, np.array([]), 0.10))


@pytest.mark.parametrize("seed", [1, 2])
def test_reopens_when_a_fifth_of_2024_is_model_text(tmp_path, seed):
    store, path = stage(tmp_path, seed, ai_share=0.2)
    summary, r = matched.run(store, PATHS, path)
    assert r["checks"]["v1_truth_zero"] and r["checks"]["v2_mixtures"]
    assert r["checks"]["v3_unseen_model"]
    assert abs(r["target"]["share"] - 0.2) < 0.08
    assert r["reading"] == "reopen"
    assert "Reading: **reopen**" in summary
    assert not any(w in summary for w in world.STYLE)  # no marker word is printed


def test_closed_when_2024_has_no_model_text(tmp_path):
    store, path = stage(tmp_path, 3, ai_share=0.0)
    _, r = matched.run(store, PATHS, path)
    assert r["target"]["share"] < 0.02
    assert r["reading"].startswith("closed: no sign")


def test_closed_when_the_reference_style_is_not_the_one_used(tmp_path):
    store, path = stage(tmp_path, 4, ai_share=0.3, style=OTHER)
    _, r = matched.run(store, PATHS, path)
    assert r["reading"].startswith("closed")


def test_a_missing_reference_stops_before_any_data(tmp_path):
    with pytest.raises(SystemExit):
        matched.run(MemoryStore(), PATHS, tmp_path / "none.json")


def test_tokens_of_the_prompts_cannot_be_markers():
    assert "reescreva" in make.BANNED and aitext.tokens("Reescreva")[0] in make.BANNED
