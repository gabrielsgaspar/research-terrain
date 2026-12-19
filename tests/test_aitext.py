"""terrain.aitext on made-up text (idea 0050)."""

import math
from collections import Counter

import numpy as np
import pytest

from terrain import aitext

SEEDS = [1, 2, 3, 4, 5]


def test_tokens_drop_accents_short_words_and_masks():
    got = aitext.tokens("A Saúde é PRIORIDADE no município: [EMAIL], [ID] 2024, ações.")
    assert got == ["saude", "prioridade", "acoes"]


def test_chunk_sets_keep_only_full_chunks():
    toks = [f"w{i % 7}" for i in range(250)]
    sets = aitext.chunk_sets(toks, size=100)
    assert len(sets) == 2 and all(isinstance(s, frozenset) for s in sets)
    assert aitext.chunk_sets(toks[:99], size=100) == []


def test_markers_need_frequency_ratio_and_not_banned():
    human = Counter({"comum": 50, "estilo": 1, "raro": 0, "proibida": 0})
    model = Counter({"comum": 50, "estilo": 40, "raro": 1, "proibida": 40, "fora": 40})
    got = aitext.markers(human, 100, model, 100, banned={"proibida"})
    assert got == ["estilo", "fora"]  # comum: ratio 1; raro: under 2% of model chunks


@pytest.mark.parametrize("seed", SEEDS)
def test_alpha_mle_recovers_a_known_mixture(seed):
    rng = np.random.default_rng(seed)
    vocab = [f"m{i:02d}" for i in range(40)]
    p, q = 0.02, 0.30
    human = Counter({w: int(p * 5000) for w in vocab})
    model = Counter({w: int(q * 5000) for w in vocab})
    scorer = aitext.Scorer(vocab, human, 5000, model, 5000)

    def draw(prob, n):
        return [frozenset(w for w in vocab if rng.random() < prob) for _ in range(n)]

    for true in (0.0, 0.1, 0.4):
        n_model = int(3000 * true)
        llr = scorer.chunks(draw(p, 3000 - n_model) + draw(q, n_model))
        assert abs(aitext.alpha_mle(llr) - true) < 0.02
    assert aitext.alpha_mle(scorer.chunks(draw(q, 500))) > 0.97
    assert math.isnan(aitext.alpha_mle(np.array([])))


def test_alpha_cluster_ci_brackets_the_estimate():
    rng = np.random.default_rng(3)
    llr = np.concatenate([rng.normal(-2, 1, 900), rng.normal(3, 1, 100)])
    rng.shuffle(llr)
    clusters = np.repeat(np.arange(100), 10)
    est, lo, hi = aitext.alpha_cluster_ci(llr, clusters, draws=100)
    assert lo <= est <= hi and 0.05 < est < 0.15 and hi - lo < 0.08


def test_doc_scores_and_rogan_gladen():
    scores = aitext.doc_scores(np.array([1.0, 3.0, 5.0]), np.array([0, 0, 2]), 3)
    assert scores[0] == 2.0 and math.isnan(scores[1]) and scores[2] == 5.0
    assert aitext.rogan_gladen(0.28, 0.01, 0.91) == pytest.approx(0.3)
    assert aitext.rogan_gladen(0.0, 0.01, 0.9) == 0.0
    assert math.isnan(aitext.rogan_gladen(0.2, 0.5, 0.5))


def test_excess_words_gap_ratio_and_counterfactuals():
    target = Counter({"sobe": 30, "dobra": 5, "igual": 100, "rara": 1})
    base = Counter({"sobe": 10, "dobra": 2, "igual": 100})
    earlier = Counter({"sobe": 5, "dobra": 2, "igual": 100})
    words = {"sobe", "dobra", "igual", "rara"}
    flat = aitext.flat_counterfactual(base, 1000, words)
    got = aitext.excess_words(target, 1000, flat, allowed=words)
    assert [r["word"] for r in got] == ["sobe", "dobra"]  # gap 0.02; ratio 2.5
    trend = aitext.trend_counterfactual(earlier, 1000, base, 1000, words)
    assert trend["sobe"] == pytest.approx(0.015) and trend["dobra"] == pytest.approx(0.002)
    got = aitext.excess_words(target, 1000, trend, allowed=words)
    assert [r["word"] for r in got] == ["sobe", "dobra"]
    assert aitext.any_share([frozenset({"a"}), frozenset({"b"})], {"a"}) == 0.5
