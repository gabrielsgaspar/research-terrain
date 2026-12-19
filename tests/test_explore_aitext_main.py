"""Tests for explore/0050_aitext_main.py on a made-up world (idea 0050, campaign 0048 s3)."""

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
    "aitext_main", REPO / "explore" / "0050_aitext_main.py"
)
main = importlib.util.module_from_spec(SPEC)
sys.modules["aitext_main"] = main
SPEC.loader.exec_module(main)

SEEDS = [1, 2, 3, 4, 5]
H = "data/derived/"
PATHS = {
    **{f"docs_{y}": f"{H}platform_docs/h/docs_{y}.parquet" for y in main.YEARS},
    **{f"votes_{y}": f"{H}tse_results/h/candidate_votes_{y}.parquet" for y in main.YEARS},
    "candidates": f"{H}tse_candidates/h/candidates.parquet",
    "municipalities": f"{H}municipalities/h/municipalities.parquet",
}


def stage(tmp_path, monkeypatch, seed, *, ai_share=0.3, low_boost=0.0, ai_bonus=0.0):
    rng = np.random.default_rng(seed)
    store = MemoryStore()
    world.stage_lists(store)
    cands = []
    for year in main.YEARS:
        post = year == 2024
        docs, c = world.docs_frame(
            rng, year, ai_share=ai_share if post else 0.0, low_boost=low_boost if post else 0.0
        )
        store.create(PATHS[f"docs_{year}"], world.parquet(docs.drop("_ai")))
        store.create(PATHS[f"votes_{year}"], world.parquet(world.votes_frame(rng, docs, ai_bonus)))
        cands.append(c)
    store.create(PATHS["candidates"], world.parquet(pl.concat(cands)))
    store.create(PATHS["municipalities"], world.parquet(world.municipalities_frame()))
    ref = tmp_path / "reference.jsonl"
    ref.write_text(world.reference_lines(rng), encoding="utf-8")
    original = main.gate.load_reference
    monkeypatch.setattr(main.gate, "load_reference", lambda path=ref: original(path))
    return store


@pytest.mark.parametrize("seed", SEEDS)
def test_share_is_recovered_and_read_against_the_bar(tmp_path, monkeypatch, seed):
    store = stage(tmp_path, monkeypatch, seed, ai_share=0.3)
    summary, r = main.run(store, PATHS)
    a = r["adoption"]
    assert a["alpha"] == pytest.approx(0.3, abs=0.08)
    assert a["alpha_lo"] <= a["alpha"] <= a["alpha_hi"]
    assert a["flag_share"] == pytest.approx(0.3, abs=0.08)
    assert a["corrected_share"] == pytest.approx(0.3, abs=0.09)
    assert a["placebo_alpha"] <= 0.02 and a["recall"] >= 0.95
    assert a["reading"] == "supports" and r["estimates"]["finite"] is True
    assert r["coverage"]["docs_scored"]["2024"] == 240
    # The style words are excess words of 2024, and not of the placebo year.
    top = [w["word"] for w in r["excess"]["flat"]["top"]]
    assert set(top[:10]) <= set(world.STYLE)
    assert r["excess"]["trend"]["set_excess"] > 0.1
    assert r["excess"]["trend"]["set_excess"] > 5 * abs(r["excess"]["placebo_flat"]["set_excess"])
    assert "**supports**" in summary
    write_results(tmp_path / "out", summary, r)
    keys = json.loads((tmp_path / "out" / "results.json").read_text(encoding="utf-8"))
    assert keys["adoption"]["alpha"] == a["alpha"] and keys["estimates"]["finite"] is True


def test_no_model_text_reads_against(tmp_path, monkeypatch):
    store = stage(tmp_path, monkeypatch, 1, ai_share=0.0)
    _, r = main.run(store, PATHS)
    assert r["adoption"]["alpha"] <= 0.02 and r["adoption"]["reading"] == "against"


@pytest.mark.parametrize("seed", SEEDS)
def test_levelling_term_and_flag_contrasts(tmp_path, monkeypatch, seed):
    store = stage(tmp_path, monkeypatch, seed, low_boost=0.4)
    _, r = main.run(store, PATHS)
    lv = r["levelling"]
    assert lv["lnwords"]["b"] == pytest.approx(0.4, abs=4 * lv["lnwords"]["se"])
    assert lv["share_of_gap_closed"] == pytest.approx(lv["lnwords"]["b"] / abs(lv["gap_2020"]))
    assert lv["reading"] in {"supports", "untested"}
    assert (lv["reading"] == "untested") == (lv["gate_powered"] == 0)
    # Model-written platforms carry more structure in this world (+4 headings, +10 bullets).
    assert r["sameness"]["structure"]["by_flag"]["b"] > 0
    assert r["sameness"]["structure"]["b"] > 0
    # A minority style is less like the average platform; the contrast is finite.
    assert np.isfinite(r["sameness"]["sim"]["by_flag"]["b"])


def test_who_groups_and_votes(tmp_path, monkeypatch):
    store = stage(tmp_path, monkeypatch, 2, ai_bonus=0.5)
    _, r = main.run(store, PATHS)
    w = r["who"]
    assert set(w["groups"]) == {"low", "female", "older", "big_party", "small_town"}
    assert w["groups"]["female"]["1"]["n"] + w["groups"]["female"]["0"]["n"] == w["n"] == 240
    assert w["groups"]["older"]["1"]["n"] == 120  # born 1960 against 1975
    v = r["votes"]
    assert v["association_within_race"]["b"] > 0.05  # flagged candidates got 50% more votes
    assert v["reading"] == "untested"  # schooling does not move adoption here: no first stage
    assert r["coverage"]["with_votes"] == 720


def test_votes_count_round_one_valid_rows_only(tmp_path, monkeypatch):
    store = stage(tmp_path, monkeypatch, 3)
    half = main.exploration_municipalities(store, national=True)
    v = main.read_votes(store, PATHS["votes_2024"], half, 2024)
    assert v.height == 240 and world.OUTSIDE not in set(v["cd_ibge"])
    assert v["votes"].max() < 2000  # the round-2 and annulled rows (99,999) never count
    sums = v.group_by("cd_ibge").agg(pl.col("vote_share").sum())
    assert sums["vote_share"].to_list() == pytest.approx([1.0] * 120)


def test_readings_and_small_helpers():
    est = {"lo": 0.01, "hi": 0.2}
    assert main.reading(est, 0.1) == "supports"
    assert main.reading({"lo": -0.2, "hi": -0.01}, 0.1) == "opposite"
    assert main.reading({"lo": -0.05, "hi": 0.05}, 0.1) == "against"
    assert main.reading({"lo": -0.05, "hi": 0.3}, 0.1) == "undecided"
    assert main.reading(est, 0.1, powered=False) == "untested"
    assert main.share_reading(0.12, 0.2, 0.1) == "supports"
    assert main.share_reading(0.02, 0.08, 0.1) == "against"
    assert main.share_reading(0.05, 0.15, 0.1) == "undecided"
    assert main.name_mentions(["vila", "bela", "tem", "vila", "bela"], "vila bela") == 2
    assert main.name_mentions(["vilabela"], "vila bela") == 0
    sim = main.similarity_to_other_towns(
        ["aaa bbb ccc", "aaa bbb ccc", "ddd eee fff"], ["1", "2", "3"]
    )
    assert sim[0] == pytest.approx(0.5) and sim[2] == pytest.approx(0.0)
    same_town = main.similarity_to_other_towns(["aaa bbb", "aaa bbb"], ["1", "1"])
    assert np.isnan(same_town).all()


def test_no_identifier_is_named_in_the_source():
    source = (REPO / "explore" / "0050_aitext_main.py").read_text(encoding="utf-8")
    assert "nr_cpf" not in source and "nm_candidato" not in source and "titulo" not in source


def test_traits_keep_exploration_half_candidacies_only(tmp_path, monkeypatch):
    store = stage(tmp_path, monkeypatch, 4)
    half = main.exploration_municipalities(store, national=True)
    codes = main.half_tse(store, PATHS["municipalities"], half)
    assert len(codes) == len(world.TOWNS)
    assert f"{len(world.TOWNS):05d}" not in codes  # the town in neither list


def test_flag_threshold_is_set_by_length_bin():
    rng = np.random.default_rng(5)
    texts = [world.human_text(rng, int(n)) for n in rng.choice([350, 900, 2500], 900)]
    base = main.gate.Corpus(texts, [f"t{i}" for i in range(len(texts))], main.gate.MIN_CHUNKS)
    ref = main.gate.Corpus([world.model_text(rng, 800) for _ in range(60)], ["r"] * 60, 1)
    fit = main.gate.Fit(base, ref, frozenset())
    bins = main.gate.length_bins(base)
    assert set(bins.tolist()) == {0, 1, 3}
    flags = fit.flags(base)
    for b in (0, 1, 3):  # no length bin holds more than its 1% of in-sample flags
        assert flags[bins == b].mean() <= 0.02
    assert len(set(fit.thresholds[[0, 1, 3]].tolist())) == 3
