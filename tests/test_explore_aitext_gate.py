"""Tests for explore/0050_aitext_gate.py on a made-up world (idea 0050, campaign 0048 s2)."""

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from terrain.explore import write_results
from terrain.storage import MemoryStore

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aitext_world as world  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "aitext_gate", REPO / "explore" / "0050_aitext_gate.py"
)
gate = importlib.util.module_from_spec(SPEC)
sys.modules["aitext_gate"] = gate
SPEC.loader.exec_module(gate)

SEEDS = [1, 2, 3, 4, 5]
PATHS = {
    "docs_2016": "data/derived/platform_docs/h/docs_2016.parquet",
    "docs_2020": "data/derived/platform_docs/h/docs_2020.parquet",
    "candidates": "data/derived/tse_candidates/h/candidates.parquet",
}


def stage(tmp_path, monkeypatch, seed, *, drift=0.0, low_boost_2020=0.0):
    rng = np.random.default_rng(seed)
    store = MemoryStore()
    world.stage_lists(store)
    cands = []
    for year in (2016, 2020):
        docs, c = world.docs_frame(
            rng, year, drift=drift if year == 2020 else 0.0,
            low_boost=low_boost_2020 if year == 2020 else 0.0,
        )  # fmt: skip
        store.create(PATHS[f"docs_{year}"], world.parquet(docs.drop("_ai")))
        cands.append(c)
    store.create(PATHS["candidates"], world.parquet(pl.concat(cands)))
    ref = tmp_path / "reference.jsonl"
    ref.write_text(world.reference_lines(rng), encoding="utf-8")
    monkeypatch.setattr(gate, "REFERENCE", ref)
    monkeypatch.setattr(gate, "load_reference", lambda path=ref: _load(path))
    return store


_ORIGINAL_LOAD = gate.load_reference


def _load(path):
    return _ORIGINAL_LOAD(path)


@pytest.mark.parametrize("seed", SEEDS)
def test_gate_passes_in_a_clean_world(tmp_path, monkeypatch, seed):
    store = stage(tmp_path, monkeypatch, seed)
    summary, r = gate.run(store, PATHS)
    assert r["coverage"]["docs_scored"] == {"2016": 240, "2020": 240}  # the outside town dropped
    assert r["coverage"]["docs_min"] == 240
    assert r["reference"]["docs_usable"] == 60 and r["reference"]["test_docs"] == 30
    assert r["placebo"]["alpha"] <= 0.02 and r["placebo"]["flag_share"] <= 0.05
    assert r["validation"]["recall"] >= 0.95
    assert r["validation"]["alpha_reference"] >= 0.95
    assert r["validation"]["mixture_max_error"] <= 0.03
    assert r["validation"]["in_sample_flag_share"] <= 0.0125
    assert r["estimates"]["finite"] is True
    # The model's style words are the markers; the prompt's words never are.
    assert set(r["validation"]["top_markers"]) <= set(world.STYLE) - {world.STYLE[0]}
    assert "no 2024 platform is read" in summary
    write_results(tmp_path / "out", summary, r)
    keys = json.loads((tmp_path / "out" / "results.json").read_text(encoding="utf-8"))
    for dotted in (
        "coverage.docs_min", "reference.docs_usable", "placebo.alpha", "placebo.flag_share",
        "validation.recall", "validation.mixture_max_error", "estimates.finite",
        "levelling.mde", "levelling.powered",
    ):  # fmt: skip
        node = keys
        for part in dotted.split("."):
            node = node[part]


@pytest.mark.parametrize("seed", SEEDS)
def test_levelling_gap_placebo_and_power(tmp_path, monkeypatch, seed):
    store = stage(tmp_path, monkeypatch, seed)
    _, r = gate.run(store, PATHS)
    lv = r["levelling"]
    assert lv["gap_base"] == pytest.approx(0.5, abs=0.15)
    assert abs(lv["placebo"]["b"]) < 4 * lv["placebo"]["se"]
    assert lv["mde"] == pytest.approx(2.8016 * lv["placebo"]["se"], rel=1e-3)
    assert lv["smallest_effect"] == pytest.approx(0.25 * abs(lv["gap_base"]))
    assert lv["powered"] == int(lv["mde"] <= 0.8 * lv["smallest_effect"])
    # A pre-trend of 0.4 log points shows in the placebo term.
    store = stage(tmp_path, monkeypatch, seed, low_boost_2020=0.4)
    _, r = gate.run(store, PATHS)
    assert r["levelling"]["placebo"]["b"] > 0.2


def test_only_the_gate_years_are_read_and_no_identifier(tmp_path, monkeypatch):
    store = stage(tmp_path, monkeypatch, 1)
    assert gate.GATE_YEARS == (2016, 2020)
    source = (REPO / "explore" / "0050_aitext_gate.py").read_text(encoding="utf-8")
    assert "nr_cpf" not in source and "nm_candidato" not in source and "titulo" not in source
    traits = gate.read_traits(store, PATHS["candidates"], gate.GATE_YEARS, ("cd_grau_instrucao",))
    assert set(traits.columns) == {"year", "sg_ue", "sq_candidato", "cd_grau_instrucao"}
    # A 2024 file in the store changes nothing: the gate has no path to it.
    _, before = gate.run(store, PATHS)
    docs24, _ = world.docs_frame(np.random.default_rng(9), 2024, ai_share=0.5)
    store.create(
        "data/derived/platform_docs/h/docs_2024.parquet", world.parquet(docs24.drop("_ai"))
    )
    _, after = gate.run(store, PATHS)
    assert before == after


def test_a_wrong_year_or_a_repeated_candidacy_stops(tmp_path, monkeypatch):
    store = stage(tmp_path, monkeypatch, 1)
    half = gate.exploration_municipalities(store, national=True)
    with pytest.raises(gate.GateError, match="another year"):
        gate.read_docs(store, PATHS["docs_2016"], half, 2020)
    docs, _ = world.docs_frame(np.random.default_rng(2), 2016)
    twice = pl.concat([docs, docs.head(1)]).drop("_ai")
    store.create("data/derived/platform_docs/h/twice.parquet", world.parquet(twice))
    with pytest.raises(gate.GateError, match="appears twice"):
        gate.read_docs(store, "data/derived/platform_docs/h/twice.parquet", half, 2016)


def test_all_finite_and_clean():
    assert gate.all_finite({"a": [1.0, 2], "b": {"c": True, "d": "x"}})
    assert not gate.all_finite({"a": float("nan")})
    assert not gate.all_finite({"a": None})
    assert gate.clean({"a": float("inf"), "b": np.float64(1.5)}) == {"a": None, "b": 1.5}
