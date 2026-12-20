"""Tests for explore/0051_promises_power.py on a made-up world. Nothing here is real."""

import importlib.util
import io
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from terrain.explore import EXPLORE_LIST, EXPLORE_LIST_NON_AMAZON
from terrain.storage import MemoryStore

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "promises_power", REPO / "explore" / "0051_promises_power.py"
)
power = importlib.util.module_from_spec(SPEC)
sys.modules["promises_power"] = power
SPEC.loader.exec_module(power)

H = "data/derived/"
PATHS = {
    **{f"docs_{y}": f"{H}platform_docs/h/docs_{y}.parquet" for y in power.YEARS},
    **{f"votes_{y}": f"{H}tse_results/h/candidate_votes_{y}.parquet" for y in power.YEARS},
    "spending": f"{H}function_spending_panel/h/town_year.parquet",
}
TOWNS = [f"29{i:05d}" for i in range(1, 401)]
OUTSIDE = "9900001"  # in neither list
RUNOFF = TOWNS[0]
BIG = ["04", "08", "10", "12", "15", "20"]  # functions with a real budget share
WORDS = power.dictionary(power.load_functions())
BY_FN = {c: sorted(w for w, f in WORDS.items() if f == c) for c in power.CODES}
FILLER = [f"palavra{a}{b}" for a in "abcdefghij" for b in "abcdefghij"]


def parquet(frame: pl.DataFrame) -> bytes:
    buf = io.BytesIO()
    frame.write_parquet(buf)
    return buf.getvalue()


def vote(town, sq, turno, votes, destination="Válido"):
    return {
        "cd_ibge": town,
        "sq_candidato": sq,
        "cd_cargo": "11",
        "cd_tipo_eleicao": 2,
        "nr_turno": turno,
        "nm_tipo_destinacao_votos": destination,
        "qt_votos_nominais": votes,
        "qt_votos_nominais_validos": votes,
    }


def stage(seed: int, *, signal: float = 3.0) -> MemoryStore:
    """Towns with fixed budget tastes; platforms lean (by `signal`) to the town's tastes."""
    rng = np.random.default_rng(seed)
    store = MemoryStore()
    store.create(EXPLORE_LIST, ("code_ibge\n" + "\n".join(TOWNS[:50]) + "\n").encode())
    store.create(EXPLORE_LIST_NON_AMAZON, ("code_ibge\n" + "\n".join(TOWNS[50:]) + "\n").encode())
    taste = {t: rng.dirichlet(np.full(len(BIG), 8.0)) for t in [*TOWNS, OUTSIDE]}
    panel = []
    for t, base in taste.items():
        for year in range(2013, 2025):
            s = rng.dirichlet(base * 400)
            row = {"cd_ibge": t, "year": year, "reported": True, "total_spending": 1000.0}
            row.update({f"fn_{c}": 0.0 for c in power.CODES})
            row.update({f"fn_{c}": 1000.0 * float(x) for c, x in zip(BIG, s, strict=True)})
            panel.append(row)
    store.create(PATHS["spending"], parquet(pl.DataFrame(panel)))
    for year in power.YEARS:
        docs, votes = [], []
        for i, t in enumerate([*TOWNS, OUTSIDE]):
            for k in range(3):
                sq = f"{year}{i:04d}{k}"
                lean = rng.dirichlet(taste[t] ** signal / (taste[t] ** signal).sum() * 20)
                topical = [
                    str(rng.choice(BY_FN[BIG[j]])) for j in rng.choice(len(BIG), 120, p=lean)
                ]
                text = " ".join([*topical, *rng.choice(FILLER, 300)])
                docs.append(
                    {
                        "year": year,
                        "cd_ibge": t,
                        "sg_ue": f"{i:05d}",
                        "sq_candidato": sq,
                        "status": "text" if k < 2 or i % 7 else "no_text",
                        "words": 420,
                        "headings": 1,
                        "bullets": 1,
                        "text": text,
                    }  # fmt: skip
                )
                n = int(rng.integers(900, 1100)) if k < 2 else 100
                votes.append(vote(t, sq, 1, n // 2))
                votes.append(vote(t, sq, 1, n - n // 2))
                votes.append(vote(t, sq, 1, 99999, "Anulado"))
                if t == RUNOFF and k < 2:
                    votes.append(vote(t, sq, 2, n))
        store.create(PATHS[f"docs_{year}"], parquet(pl.DataFrame(docs)))
        store.create(PATHS[f"votes_{year}"], parquet(pl.DataFrame(votes)))
    return store


def test_word_list_follows_the_rule():
    assert WORDS["educacao"] == "12" and WORDS["saude"] == "10"
    assert WORDS["ensino"] == "12"  # a subfunction word under one function only
    assert "social" not in WORDS  # in two function names
    assert "basica" not in WORDS  # under two functions
    assert "vegetal" not in WORDS  # only in subfunctions the annex marks excluded
    assert not power.STOP & set(WORDS)
    assert set(WORDS.values()) <= set(power.CODES)


def test_window_change_needs_two_years_per_window():
    shares = pl.DataFrame(
        {
            "cd_ibge": ["a"] * 5 + ["b"] * 3,
            "year": [1, 2, 3, 4, 5, 1, 2, 5],
            "fn": ["10"] * 8,
            "share": [0.1, 0.1, 0.2, 0.2, 0.9, 0.1, 0.1, 0.3],
        }  # fmt: skip
    )
    out = power.window_change(shares, (3, 4), (1, 2))
    assert out.height == 1 and abs(out["y"][0] - 0.1) < 1e-12


def test_races_drop_runoffs_annulled_votes_and_towns_outside():
    store = stage(1)
    half = power.exploration_municipalities(store, national=True)
    races = power.read_races(store, PATHS["votes_2020"], half)
    assert len(TOWNS) - 8 < races.height <= len(TOWNS) - 1  # exact ties drop too
    assert RUNOFF not in races["cd_ibge"] and OUTSIDE not in races["cd_ibge"]
    assert races["share_1"].max() < 0.6  # the annulled rows did not count
    assert (races["share_1"] > races["share_2"]).all()


def test_run_reads_power_and_validity():
    summary, r = power.run(stage(2), PATHS)
    assert [f["code"] for f in r["functions"]] == BIG
    assert len(TOWNS) - 8 < r["races"]["2020"]["top_two"] <= len(TOWNS) - 1
    assert 0 < r["races"]["2020"]["both_measured"] < len(TOWNS)  # some lack text
    p = r["placebo"]
    assert p["se"] > 0 and abs(p["b"]) < 4 * p["se"]  # no effect was built in
    w = r["power"]
    assert w["mde_projected_both_years"] < w["mde_2020_only"]
    assert r["validity"]["pooled"] > 0.2 and r["validity"]["passes"]
    assert r["checks"]["finite"]
    assert r["reading"] in ("go", "stop")
    assert "Nothing here is a finding" in summary
    for word in BY_FN["12"]:
        assert word not in summary  # no word of the list is printed


def test_validity_fails_when_platforms_ignore_the_budget():
    _, r = power.run(stage(3, signal=0.0), PATHS)
    assert abs(r["validity"]["pooled"]) < 0.1
    assert not r["validity"]["passes"] and r["reading"] == "stop"


def test_a_town_outside_the_lists_changes_nothing():
    store = stage(2)
    _, before = power.run(store, PATHS)
    panel = pl.read_parquet(io.BytesIO(store.read_bytes(PATHS["spending"])))
    panel = panel.with_columns(
        pl.when(pl.col("cd_ibge") == OUTSIDE).then(5000.0).otherwise(pl.col("fn_10")).alias("fn_10")
    )
    store3 = MemoryStore()
    for path in [EXPLORE_LIST, EXPLORE_LIST_NON_AMAZON, *PATHS.values()]:
        store3.create(path, parquet(panel) if path == PATHS["spending"] else store.read_bytes(path))
    _, after = power.run(store3, PATHS)
    assert before["races"] == after["races"]
    assert [f["code"] for f in before["functions"]] == [f["code"] for f in after["functions"]]
    for b, a in zip(before["functions"], after["functions"], strict=True):
        assert b["mean_share"] == pytest.approx(a["mean_share"], abs=1e-9)
    assert before["placebo"]["b"] == pytest.approx(after["placebo"]["b"], abs=1e-9)
    assert before["validity"]["pooled"] == pytest.approx(after["validity"]["pooled"], abs=1e-9)
