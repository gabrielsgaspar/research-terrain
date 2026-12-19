"""Label-free measures of model-written text in a dated corpus (idea 0050).

Three measures, none of which needs a hand label:

1. **Excess vocabulary** (Kobak, González-Márquez, Horvát and Lause 2025, Science
   Advances): a word's frequency in the target year against a counterfactual from earlier
   years. Needs only the dated corpus.
2. **The mixture share** (Liang et al. 2024, ICML; Liang et al. 2025): the target corpus is
   a mixture (1 - alpha) P + alpha Q of human text P and model text Q; alpha is estimated
   by maximum likelihood. Needs a human reference (an earlier year) and a model reference
   (documents written by language models).
3. **Flags**: a document is flagged when its mean log-likelihood ratio (Q against P) is
   above a threshold set on human text alone. The flagged share is corrected for the false
   positive rate and the recall (Rogan and Gladen 1978).

The unit of frequency is a **chunk** of `CHUNK` consecutive tokens, so that documents of
different lengths are comparable: a word's frequency is the share of chunks that contain
it. Every function here is deterministic and reads no file.
"""

from __future__ import annotations

import math
import re
import sys
import unicodedata
from collections import Counter
from collections.abc import Collection, Iterable, Sequence
from typing import Any

import numpy as np

CHUNK = 100  # tokens per chunk
MIN_LETTERS = 3
DROP = frozenset({"email", "candidato", "municipio"})  # mask and placeholder tokens
MARKER_MIN_Q = 0.02  # a marker is in at least this share of model chunks
MARKER_MIN_RATIO = 2.0  # and at least this many times more frequent than in human chunks
EXCESS_GAP = 0.01  # Kobak et al.: excess if p - q is above this
EXCESS_RATIO = 2.0  # or p / q is above this
EXCESS_MIN_P = 0.002  # words rarer than this in the target year are not tested

_TOKEN = re.compile(rf"[a-z]{{{MIN_LETTERS},}}")


def tokens(text: str) -> list[str]:
    """Lower-case words of at least `MIN_LETTERS` letters, accents removed; mask and
    placeholder tokens (`DROP`) left out."""
    plain = unicodedata.normalize("NFKD", text.lower())
    plain = "".join(c for c in plain if not unicodedata.combining(c))
    # interned: a corpus holds each distinct word once, not once per chunk
    return [sys.intern(t) for t in _TOKEN.findall(plain) if t not in DROP]


def chunk_sets(toks: Sequence[str], size: int = CHUNK) -> list[frozenset[str]]:
    """The distinct words of each full chunk of `size` consecutive tokens (a remainder
    shorter than `size` is dropped, so a text under `size` tokens has no chunk)."""
    return [frozenset(toks[i : i + size]) for i in range(0, len(toks) - size + 1, size)]


def chunk_counts(chunks: Iterable[Collection[str]]) -> tuple[Counter[str], int]:
    """Per word, the chunks that contain it; and the number of chunks."""
    counts: Counter[str] = Counter()
    n = 0
    for c in chunks:
        counts.update(c)
        n += 1
    return counts, n


def freq(counts: Counter[str], n: int, word: str) -> float:
    """Smoothed share of chunks with the word: (count + 0.5) / (n + 1), never 0 or 1."""
    return (counts.get(word, 0) + 0.5) / (n + 1)


def markers(
    human: Counter[str],
    n_human: int,
    model: Counter[str],
    n_model: int,
    *,
    banned: frozenset[str] | set[str] = frozenset(),
) -> list[str]:
    """Words the model reference uses much more than the human reference: not in `banned`
    (words of the prompts that produced the model reference), in at least `MARKER_MIN_Q` of
    the model chunks and at least `MARKER_MIN_RATIO` times as frequent there as in human
    chunks (smoothed, so a word humans never use can be a marker). Sorted."""
    out = []
    for w, c in model.items():
        if w in banned or c < MARKER_MIN_Q * n_model:
            continue
        if freq(model, n_model, w) >= MARKER_MIN_RATIO * freq(human, n_human, w):
            out.append(w)
    return sorted(out)


class Scorer:
    """Log-likelihood ratio of a chunk under the model reference against the human one,
    over a fixed marker vocabulary, with independent word occurrences (the model of Liang
    et al.): sum over markers of x log(q/p) + (1 - x) log((1 - q)/(1 - p))."""

    def __init__(
        self,
        vocab: Sequence[str],
        human: Counter[str],
        n_human: int,
        model: Counter[str],
        n_model: int,
    ) -> None:
        self.vocab = list(vocab)
        p = np.array([freq(human, n_human, w) for w in self.vocab])
        q = np.array([freq(model, n_model, w) for w in self.vocab])
        self._present = dict(
            zip(self.vocab, np.log(q / p) - np.log((1 - q) / (1 - p)), strict=True)
        )
        self._base = float(np.log((1 - q) / (1 - p)).sum()) if self.vocab else 0.0

    def chunk(self, words: Collection[str]) -> float:
        return self._base + sum(self._present[w] for w in words if w in self._present)

    def chunks(self, chunks: Iterable[Collection[str]]) -> np.ndarray:
        return np.array([self.chunk(c) for c in chunks], dtype=float)


def alpha_mle(llr: np.ndarray, weights: np.ndarray | None = None) -> float:
    """The share alpha in [0, 1] that maximises sum w log((1 - alpha) + alpha exp(llr)).

    The objective is concave in alpha, so its derivative is decreasing: bisection on the
    derivative. An empty input gives NaN."""
    if llr.size == 0:
        return math.nan
    w = np.ones_like(llr) if weights is None else weights
    ratio = np.expm1(np.clip(llr, -700.0, 700.0))  # exp(llr) - 1

    def slope(a: float) -> float:
        return float((w * ratio / (1.0 + a * ratio)).sum())

    if slope(0.0) <= 0:
        return 0.0
    if slope(1.0 - 1e-12) >= 0:
        return 1.0
    lo, hi = 0.0, 1.0 - 1e-12
    for _ in range(60):
        mid = (lo + hi) / 2
        if slope(mid) > 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def alpha_cluster_ci(
    llr: np.ndarray, clusters: np.ndarray, *, draws: int = 200, seed: int = 20261219
) -> tuple[float, float, float]:
    """alpha, and its 95% interval from a bootstrap that redraws clusters (towns) with
    replacement (whole clusters, multinomial counts as weights)."""
    est = alpha_mle(llr)
    if llr.size == 0:
        return est, math.nan, math.nan
    ids, inv = np.unique(clusters, return_inverse=True)
    rng = np.random.default_rng(seed)
    sims = []
    for _ in range(draws):
        w = np.bincount(rng.integers(0, ids.size, ids.size), minlength=ids.size).astype(float)
        sims.append(alpha_mle(llr, w[inv]))
    lo, hi = np.percentile(sims, [2.5, 97.5])
    return est, float(lo), float(hi)


def doc_scores(llr: np.ndarray, doc_index: np.ndarray, n_docs: int) -> np.ndarray:
    """Mean chunk log-likelihood ratio per document (NaN for a document with no chunk)."""
    total = np.bincount(doc_index, weights=llr, minlength=n_docs)
    n = np.bincount(doc_index, minlength=n_docs)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(n > 0, total / np.maximum(n, 1), np.nan)


def rogan_gladen(flagged_share: float, fpr: float, recall: float) -> float:
    """The true share behind a flagged share, given the false positive rate and the recall:
    (flagged - fpr) / (recall - fpr), cut to [0, 1]. NaN when recall is not above fpr."""
    if not recall > fpr:
        return math.nan
    return min(1.0, max(0.0, (flagged_share - fpr) / (recall - fpr)))


def excess_words(
    target: Counter[str],
    n_target: int,
    counterfactual: dict[str, float],
    *,
    allowed: frozenset[str] | set[str],
) -> list[dict[str, Any]]:
    """Kobak et al.'s excess words: words of `allowed` whose share of target chunks p is at
    least `EXCESS_MIN_P` and exceeds the counterfactual share q by more than `EXCESS_GAP`
    (p - q) or by a factor above `EXCESS_RATIO` (p / q). Sorted by the gap, largest first.
    A word missing from `counterfactual` has q = 0.5 / (n_target + 1)."""
    floor = 0.5 / (n_target + 1)
    out = []
    for w in allowed:
        p = target.get(w, 0) / n_target if n_target else 0.0
        if p < EXCESS_MIN_P:
            continue
        q = max(counterfactual.get(w, 0.0), floor)
        if p - q > EXCESS_GAP or p / q > EXCESS_RATIO:
            out.append({"word": w, "p": p, "q": q, "gap": p - q, "ratio": p / q})
    return sorted(out, key=lambda r: (-r["gap"], r["word"]))


def trend_counterfactual(
    earlier: Counter[str], n_earlier: int, base: Counter[str], n_base: int, words: Iterable[str]
) -> dict[str, float]:
    """Kobak et al.'s counterfactual, for two earlier periods one step apart:
    q = p_base + max(p_base - p_earlier, 0)."""
    out = {}
    for w in words:
        pb = base.get(w, 0) / n_base if n_base else 0.0
        pe = earlier.get(w, 0) / n_earlier if n_earlier else 0.0
        out[w] = pb + max(pb - pe, 0.0)
    return out


def flat_counterfactual(base: Counter[str], n_base: int, words: Iterable[str]) -> dict[str, float]:
    """The counterfactual with one earlier period: q = p_base."""
    return {w: (base.get(w, 0) / n_base if n_base else 0.0) for w in words}


def any_share(chunks: Iterable[Collection[str]], words: frozenset[str] | set[str]) -> float:
    """Share of chunks that hold at least one of `words` (NaN with no chunk)."""
    n = hit = 0
    for c in chunks:
        n += 1
        hit += not words.isdisjoint(c)
    return hit / n if n else math.nan
