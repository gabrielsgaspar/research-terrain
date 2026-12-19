"""Gate for idea 0050: is the measure of model-written platform text valid before 2024 is read?

Campaign 0048, step s2. Exploration half only. Reads the platforms of **2016 and 2020 only**
(`platform_docs`), the model-written reference corpus
(`data/reference/ai_platform_reference.jsonl`) and, for the levelling placebo, the schooling
code of the 2016 and 2020 candidacies (`tse_candidates`). It never opens `docs_2024.parquet`.

What it checks (logic in `terrain.aitext`; every rule fixed in idea 0050 before any run):

- **Truth zero, forward placebo.** Fit the scorer with 2016 as the human reference, then
  read 2020, four years later and before any chat model existed: the mixture share alpha
  and the share of flagged platforms should be near zero. This is the same step as fitting
  on 2020 and reading 2024.
- **Truth one.** The held-out half of the model-written reference: the share of its
  documents flagged (recall).
- **Known mixtures.** 2020 chunks mixed with held-out reference chunks at 5%, 10% and 25%:
  the estimated share against the true one.
- **Excess vocabulary placebo.** Excess words of 2020 against 2016, and the excess of a
  word set chosen on one half of the towns, measured on the other half.
- **Levelling power and placebo.** ln(words) on no-college x 2020 over 2016 and 2020 with
  town and year effects: its SE gives the MDE of the planned 2020-2024 contrast, its
  coefficient the pre-trend.

Nothing on the exploration half is a finding.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl
import pyfixest as pf

from terrain import aitext
from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.power import mde_from_se
from terrain.storage import GCSStore, Store

REPO = Path(__file__).resolve().parents[1]
MANIFESTS = REPO / "data" / "manifests" / "build"
REFERENCE = REPO / "data" / "reference" / "ai_platform_reference.jsonl"

GATE_YEARS = (2016, 2020)
LENGTH_EDGES = (
    6,
    11,
    21,
    41,
)  # chunk-count bins for the flag threshold: 3-5, 6-10, 11-20, 21-40, 41+
MIN_BIN_DOCS = 200  # a bin with fewer base-year documents uses the all-lengths threshold
MIN_CHUNKS = 3  # a platform needs this many chunks (300 tokens) to be scored
MIN_TOWNS = 50  # a word must appear in this many towns' platforms of the base year
THRESHOLD_Q = 0.99  # flags: above this quantile of the base year's document scores
MIX_ALPHAS = (0.05, 0.10, 0.25)
SEED = 20261219
BAR = 0.10  # the share the main run's interval is compared with (idea 0050)
PLACEBO_LIMIT = 0.05  # half the bar
RECALL_MIN = 0.80
MIX_LIMIT = 0.05
DOCS_MIN = 4500
REFERENCE_MIN = 200
COLLEGE = "8"  # cd_grau_instrucao: SUPERIOR COMPLETO
LEVEL_SHARE = 0.25  # smallest effect worth knowing: this share of the 2020 gap
LEVEL_MARGIN = 0.8  # R-POWER with margin
RARE_Q = 0.01  # excess-set words: counterfactual share below this
SET_SIZE = 100

DOC_COLUMNS = [
    "year",
    "cd_ibge",
    "sg_ue",
    "sq_candidato",
    "status",
    "words",
    "headings",
    "bullets",
    "text",
]
CAND_COLUMNS = ["ano_eleicao", "cd_tipo_eleicao", "cd_cargo", "sg_ue", "sq_candidato"]


class GateError(RuntimeError):
    """A stop whose message names no value of the data."""


# --- Reading


def _paths(manifest: str, pattern: str) -> str:
    data = json.loads((MANIFESTS / f"{manifest}.json").read_text(encoding="utf-8"))
    hits = sorted(
        f["path"]
        for f in data["files"]
        if re.search(pattern, f["path"]) and not f["path"].startswith("sealed/")
    )
    if not hits:
        raise SystemExit(f"{manifest}: no file matches {pattern}")
    return hits[0]


def read_docs(store: Store, path: str, half: frozenset[str], year: int) -> pl.DataFrame:
    """One year's platforms with extractable text, exploration half only."""
    with tempfile.TemporaryDirectory() as tmp:
        local = Path(tmp) / "docs.parquet"
        store.download(path, local)
        df = pl.read_parquet(local, columns=DOC_COLUMNS)
    df = restrict(df, half)
    if df.filter(pl.col("year") != year).height:
        raise GateError(f"the {year} file holds another year")
    if df.select("sq_candidato").is_duplicated().any():
        raise GateError(f"a candidacy of {year} appears twice")
    return df.filter(pl.col("status") == "text").sort("cd_ibge", "sq_candidato")


def read_traits(
    store: Store, path: str, years: tuple[int, ...], extra: tuple[str, ...]
) -> pl.DataFrame:
    """Mayoral candidacies of `years` (ordinary election) with the columns in `extra`; one
    row per (`year`, `sg_ue`, `sq_candidato`). No name, CPF or voter id is loaded."""
    with tempfile.TemporaryDirectory() as tmp:
        local = Path(tmp) / "candidates.parquet"
        store.download(path, local)
        df = (
            pl.scan_parquet(local)
            .select([*CAND_COLUMNS, *extra])
            .filter(
                pl.col("ano_eleicao").cast(pl.Int64, strict=False).is_in(list(years))
                & (pl.col("cd_cargo").cast(pl.Int64, strict=False) == 11)
                & (pl.col("cd_tipo_eleicao").cast(pl.Int64, strict=False) == 2)
            )
            .collect()
        )
    return (
        df.with_columns(
            pl.col("ano_eleicao").cast(pl.Int32).alias("year"),
            pl.col("sg_ue").cast(pl.Utf8).str.zfill(5),
            pl.col("sq_candidato").cast(pl.Utf8),
        )
        .drop("ano_eleicao", "cd_tipo_eleicao", "cd_cargo")
        .unique(["year", "sg_ue", "sq_candidato"], keep="first", maintain_order=True)
    )


def load_reference(path: Path = REFERENCE) -> tuple[list[dict[str, Any]], frozenset[str]]:
    """The model-written reference documents, sorted by id, and the words of their prompts
    (never used as markers)."""
    docs = [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]
    docs.sort(key=lambda d: d["id"])
    if len({d["id"] for d in docs}) != len(docs):
        raise GateError("the reference file repeats an id")
    banned = frozenset(t for d in docs for t in aitext.tokens(d["prompt"]))
    return docs, banned


# --- Corpora


class Corpus:
    """Documents as chunk sets. `doc` maps each chunk to its document's row; `town` is the
    document's town (or its id, for the reference)."""

    def __init__(self, texts: list[str], towns: list[str], min_chunks: int) -> None:
        self.n_input = len(texts)
        # the distinct words of each chunk, as a tuple: far smaller in memory than a set
        self.chunks: list[tuple[str, ...]] = []
        doc: list[int] = []
        self.towns: list[str] = []
        self.rows: list[int] = []  # the input row of each kept document
        for i, (text, town) in enumerate(zip(texts, towns, strict=True)):
            sets = aitext.chunk_sets(aitext.tokens(text))
            if len(sets) < min_chunks:
                continue
            doc += [len(self.towns)] * len(sets)
            self.chunks += [tuple(c) for c in sets]
            self.towns.append(town)
            self.rows.append(i)
        self.doc = np.array(doc, dtype=np.int64)
        self.n_docs = len(self.towns)
        self.counts, self.n_chunks = aitext.chunk_counts(self.chunks)

    def chunk_towns(self) -> np.ndarray:
        return np.array(self.towns, dtype=object)[self.doc] if self.n_docs else np.array([])

    def town_words(self, min_towns: int) -> frozenset[str]:
        """Words that appear in the documents of at least `min_towns` towns."""
        seen: dict[str, set[str]] = {}
        for c, d in zip(self.chunks, self.doc, strict=True):
            town = self.towns[d]
            for w in c:
                seen.setdefault(w, set()).add(town)
        return frozenset(w for w, t in seen.items() if len(t) >= min_towns)

    def subset(self, keep: np.ndarray) -> tuple[list[tuple[str, ...]], Counter[str], int]:
        """Chunks of the documents where `keep` (per document) is true, with their counts."""
        chunks = [c for c, d in zip(self.chunks, self.doc, strict=True) if keep[d]]
        counts, n = aitext.chunk_counts(chunks)
        return chunks, counts, n


def corpus_of(df: pl.DataFrame) -> Corpus:
    return Corpus(df["text"].to_list(), df["cd_ibge"].to_list(), MIN_CHUNKS)


def reference_corpora(docs: list[dict[str, Any]]) -> tuple[Corpus, Corpus]:
    """Train (even positions) and held-out (odd positions) halves of the reference."""
    train, test = docs[0::2], docs[1::2]
    return (
        Corpus([d["text"] for d in train], [d["id"] for d in train], 1),
        Corpus([d["text"] for d in test], [d["id"] for d in test], 1),
    )


def recall_other_model(
    base: Corpus, docs: list[dict[str, Any]], banned: frozenset[str]
) -> dict[str, float]:
    """Recall on each model's documents when the measure is fitted on the other models'
    only: how far the markers carry to a model the fit never saw. Reported, not a rule."""
    out: dict[str, float] = {}
    for model in sorted({d["model"] for d in docs}):
        rest = [d for d in docs if d["model"] != model]
        held = [d for d in docs if d["model"] == model]
        train = Corpus([d["text"] for d in rest], [d["id"] for d in rest], 1)
        test = Corpus([d["text"] for d in held], [d["id"] for d in held], 1)
        if train.n_docs == 0 or test.n_docs == 0:
            continue
        out[model] = float(Fit(base, train, banned).flags(test).mean())
    return out


def fold_a(town: str) -> bool:
    """A fixed half of the towns, from the SHA-256 of the IBGE code."""
    return int(hashlib.sha256(town.encode("utf-8")).hexdigest(), 16) % 2 == 0


# --- The fitted measure


def length_bins(corpus: Corpus) -> np.ndarray:
    """Each document's length bin (by its number of chunks, edges `LENGTH_EDGES`)."""
    n = np.bincount(corpus.doc, minlength=corpus.n_docs)
    return np.searchsorted(np.array(LENGTH_EDGES), n, side="right")


class Fit:
    """The scorer fitted with `base` as the human reference and `ref_train` as the model
    reference, and the flag threshold from the base year's documents."""

    def __init__(self, base: Corpus, ref_train: Corpus, banned: frozenset[str]) -> None:
        self.markers = aitext.markers(
            base.counts,
            base.n_chunks,
            ref_train.counts,
            ref_train.n_chunks,
            banned=banned,
        )
        if not self.markers:
            raise GateError("no marker word: the reference and the base year share no usable word")
        self.scorer = aitext.Scorer(
            self.markers, base.counts, base.n_chunks, ref_train.counts, ref_train.n_chunks
        )
        scores, bins = self.doc_scores(base), length_bins(base)
        self.threshold = float(np.quantile(scores, THRESHOLD_Q))
        # The mean of few chunks varies more than the mean of many, so one threshold would
        # flag short platforms more often whoever wrote them: one threshold per length bin.
        self.thresholds = np.full(len(LENGTH_EDGES) + 1, self.threshold)
        for b in range(len(LENGTH_EDGES) + 1):
            if int((bins == b).sum()) >= MIN_BIN_DOCS:
                self.thresholds[b] = float(np.quantile(scores[bins == b], THRESHOLD_Q))

    def llr(self, corpus: Corpus) -> np.ndarray:
        return self.scorer.chunks(corpus.chunks)

    def doc_scores(self, corpus: Corpus) -> np.ndarray:
        return aitext.doc_scores(self.llr(corpus), corpus.doc, corpus.n_docs)

    def flags(self, corpus: Corpus) -> np.ndarray:
        return self.doc_scores(corpus) > self.thresholds[length_bins(corpus)]

    def read(self, corpus: Corpus) -> dict[str, float]:
        """alpha with its town-bootstrap interval, and the flagged share, of a corpus."""
        alpha, lo, hi = aitext.alpha_cluster_ci(self.llr(corpus), corpus.chunk_towns(), seed=SEED)
        flags = self.flags(corpus)
        return {
            "alpha": alpha,
            "alpha_lo": lo,
            "alpha_hi": hi,
            "flag_share": float(flags.mean()) if flags.size else math.nan,
            "docs": corpus.n_docs,
            "chunks": corpus.n_chunks,
        }


def mixture_errors(fit: Fit, human: Corpus, ref_test: Corpus) -> dict[str, Any]:
    """Estimated against true share for mixtures of human chunks and held-out reference
    chunks: every reference chunk, with a seeded draw of n_ref (1 - a) / a human chunks."""
    h, r = fit.llr(human), fit.llr(ref_test)
    rng = np.random.default_rng(SEED)
    out: dict[str, Any] = {}
    worst = 0.0
    for a in MIX_ALPHAS:
        n_h = min(h.size, round(r.size * (1 - a) / a))
        true = r.size / (r.size + n_h) if r.size + n_h else math.nan
        est = aitext.alpha_mle(np.concatenate([rng.choice(h, n_h, replace=False), r]))
        out[f"a{round(a * 100):02d}"] = {"true": true, "estimate": est, "error": est - true}
        worst = max(worst, abs(est - true)) if math.isfinite(est) else math.nan
    out["max_error"] = worst
    return out


def excess_block(target: Corpus, base: Corpus, earlier: Corpus | None) -> dict[str, Any]:
    """Kobak et al.'s excess vocabulary of `target` against `base` (flat counterfactual),
    or against the trend from `earlier` to `base` when `earlier` is given. The set excess
    is honest about selection: the word set is chosen on one half of the towns (`fold_a`)
    and its excess is measured on the other half. Words tested: those in the platforms of at
    least `MIN_TOWNS` towns in the target or the base year."""
    allowed = target.town_words(MIN_TOWNS) | base.town_words(MIN_TOWNS)

    def counterfactual(b: Counter[str], nb: int, e: Counter[str] | None, ne: int) -> dict:
        if e is None:
            return aitext.flat_counterfactual(b, nb, allowed)
        return aitext.trend_counterfactual(e, ne, b, nb, allowed)

    words = aitext.excess_words(
        target.counts,
        target.n_chunks,
        counterfactual(
            base.counts,
            base.n_chunks,
            None if earlier is None else earlier.counts,
            0 if earlier is None else earlier.n_chunks,
        ),
        allowed=allowed,
    )
    halves: dict[str, Any] = {}
    for corpus, name in ((target, "t"), (base, "b"), (earlier, "e")):
        if corpus is None:
            continue
        in_a = np.array([fold_a(t) for t in corpus.towns], dtype=bool)
        halves[name] = (corpus.subset(in_a), corpus.subset(~in_a))
    (_, ta, nta), (tb_chunks, _, _) = halves["t"]
    (_, ba, nba), (bb_chunks, _, _) = halves["b"]
    ea, nea, eb_chunks = None, 0, None
    if earlier is not None:
        (_, ea, nea), (eb_chunks, _, _) = halves["e"]
    chosen = [
        r
        for r in aitext.excess_words(ta, nta, counterfactual(ba, nba, ea, nea), allowed=allowed)
        if r["q"] < RARE_Q
    ]
    chosen = sorted(chosen, key=lambda r: (-r["ratio"], r["word"]))[:SET_SIZE]
    word_set = frozenset(r["word"] for r in chosen)
    p_t = aitext.any_share(tb_chunks, word_set) if word_set else 0.0
    p_b = aitext.any_share(bb_chunks, word_set) if word_set else 0.0
    q = p_b
    if eb_chunks is not None and word_set:
        q = p_b + max(p_b - aitext.any_share(eb_chunks, word_set), 0.0)
    return {
        "n_words_tested": len(allowed),
        "n_excess": len(words),
        "n_excess_gap": sum(1 for r in words if r["gap"] > aitext.EXCESS_GAP),
        "set_size": len(word_set),
        "set_share_target": p_t,
        "set_share_counterfactual": q,
        "set_excess": p_t - q,
        "top": [
            {k: (round(v, 5) if isinstance(v, float) else v) for k, v in r.items()}
            for r in words[:40]
        ],
    }


# --- Levelling


def levelling_rows(docs: pl.DataFrame, traits: pl.DataFrame) -> pl.DataFrame:
    """Platforms with text and a schooling code: `y` = ln(words), `low` = 1 without a
    completed college degree."""
    return (
        docs.filter(pl.col("words") > 0)
        .join(
            traits.select("year", "sg_ue", "sq_candidato", "cd_grau_instrucao"),
            on=["year", "sg_ue", "sq_candidato"],
            how="inner",
        )
        .filter(pl.col("cd_grau_instrucao").is_not_null())
        .with_columns(
            pl.col("words").cast(pl.Float64).log().alias("y"),
            (pl.col("cd_grau_instrucao").cast(pl.Utf8).str.strip_chars() != COLLEGE)
            .cast(pl.Float64)
            .alias("low"),
        )
        .select("year", "cd_ibge", "y", "low")
    )


def normal_p(b: float, se: float) -> float:
    if not (math.isfinite(b) and math.isfinite(se)) or se <= 0:
        return math.nan
    return math.erfc(abs(b / se) / math.sqrt(2))


def did(rows: pl.DataFrame, post_year: int) -> dict[str, float]:
    """`y ~ low + low x post | town + year`, errors clustered by town; the term's b, SE,
    two-sided normal p and MDE."""
    data = rows.with_columns(
        (pl.col("low") * (pl.col("year") == post_year).cast(pl.Float64)).alias("low_post")
    ).to_pandas()
    fit = pf.feols("y ~ low + low_post | cd_ibge + year", data=data, vcov={"CRV1": "cd_ibge"})
    b, se = float(fit.coef()["low_post"]), float(fit.se()["low_post"])
    if not (math.isfinite(se) and se > 0):
        b = se = math.nan
    return {
        "b": b,
        "se": se,
        "p": normal_p(b, se),
        "mde": mde_from_se(se) if math.isfinite(se) else math.nan,
        "n_fit": int(fit._N),
        "n_rows": rows.height,
        "n_towns": rows["cd_ibge"].n_unique(),
    }


def levelling_block(rows: pl.DataFrame, pre: int, base: int) -> dict[str, Any]:
    """The 2020 gap, the placebo contrast (no-college x base over pre and base) and the
    power of the planned contrast."""
    at_base = rows.filter(pl.col("year") == base)
    gap = float(
        at_base.filter(pl.col("low") == 0)["y"].mean()
        - at_base.filter(pl.col("low") == 1)["y"].mean()
    )
    placebo = did(rows.filter(pl.col("year").is_in([pre, base])), base)
    smallest = LEVEL_SHARE * abs(gap)
    powered = (
        1 if math.isfinite(placebo["mde"]) and placebo["mde"] <= LEVEL_MARGIN * smallest else 0
    )
    return {
        "gap_base": gap,
        "sd_base": float(at_base["y"].std()),
        "n_low_base": at_base.filter(pl.col("low") == 1).height,
        "n_college_base": at_base.filter(pl.col("low") == 0).height,
        "smallest_effect": smallest,
        "limit": LEVEL_MARGIN * smallest,
        "placebo": placebo,
        "mde": placebo["mde"],
        "powered": powered,
    }


# --- Results


def all_finite(value: Any) -> bool:
    if isinstance(value, dict):
        return all(all_finite(v) for v in value.values())
    if isinstance(value, list):
        return all(all_finite(v) for v in value)
    if isinstance(value, bool) or isinstance(value, str):
        return True
    return value is not None and math.isfinite(value)


def clean(value: Any) -> Any:
    """JSON-safe: a non-finite number becomes null."""
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    if isinstance(value, list):
        return [clean(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, np.generic):
        return clean(value.item())
    return value


def build_results(
    docs: dict[int, pl.DataFrame],
    traits: pl.DataFrame,
    reference: list[dict[str, Any]],
    banned: frozenset[str],
) -> dict[str, Any]:
    pre, base = GATE_YEARS
    corpora = {y: corpus_of(docs[y]) for y in GATE_YEARS}
    ref_train, ref_test = reference_corpora(reference)
    coverage = {
        "docs_text": {str(y): docs[y].height for y in GATE_YEARS},
        "docs_scored": {str(y): corpora[y].n_docs for y in GATE_YEARS},
        "chunks": {str(y): corpora[y].n_chunks for y in GATE_YEARS},
        "towns": {str(y): len(set(corpora[y].towns)) for y in GATE_YEARS},
        "docs_min": min(corpora[y].n_docs for y in GATE_YEARS),
    }
    ref_block = {
        "docs": len(reference),
        "docs_usable": ref_train.n_docs + ref_test.n_docs,
        "train_docs": ref_train.n_docs,
        "test_docs": ref_test.n_docs,
        "train_chunks": ref_train.n_chunks,
        "test_chunks": ref_test.n_chunks,
        "models": dict(sorted(Counter(d["model"] for d in reference).items())),
        "prompt_words_banned": len(banned),
    }
    if (
        min(corpora[y].n_docs for y in GATE_YEARS) == 0
        or min(ref_train.n_docs, ref_test.n_docs) == 0
    ):
        raise GateError("a corpus has no document long enough to score")

    forward = Fit(corpora[pre], ref_train, banned)  # human = 2016; reads 2020
    main = Fit(corpora[base], ref_train, banned)  # human = 2020; the main run reads 2024
    placebo = forward.read(corpora[base])
    placebo["markers"] = len(forward.markers)
    ref_flags = main.flags(ref_test)
    validation = {
        "markers": len(main.markers),
        "markers_shared_with_forward": len(set(main.markers) & set(forward.markers)),
        "threshold": main.threshold,
        "recall": float(ref_flags.mean()),
        "recall_forward": float(forward.flags(ref_test).mean()),
        "recall_other_model": recall_other_model(corpora[base], reference, banned),
        "alpha_reference": aitext.alpha_mle(main.llr(ref_test)),
        "in_sample_flag_share": float(main.flags(corpora[base]).mean()),
        "backward": main.read(corpora[pre]),
        "mixture": mixture_errors(forward, corpora[base], ref_test),
        "top_markers": main.markers[:0],
    }
    validation["mixture_max_error"] = validation["mixture"].pop("max_error")
    validation["top_markers"] = [
        w for w, _ in sorted(main.scorer._present.items(), key=lambda kv: (-kv[1], kv[0]))[:40]
    ]
    excess = excess_block(corpora[base], corpora[pre], None)
    levelling = levelling_block(levelling_rows(pl.concat(docs.values()), traits), pre, base)
    results: dict[str, Any] = {
        "design": {
            "years_read": list(GATE_YEARS),
            "chunk_tokens": aitext.CHUNK,
            "min_chunks": MIN_CHUNKS,
            "min_towns": MIN_TOWNS,
            "threshold_quantile": THRESHOLD_Q,
            "bar": BAR,
            "placebo_limit": PLACEBO_LIMIT,
            "recall_min": RECALL_MIN,
            "mixture_limit": MIX_LIMIT,
            "seed": SEED,
        },
        "coverage": coverage,
        "reference": ref_block,
        "placebo": placebo,
        "validation": validation,
        "excess_placebo": excess,
        "levelling": levelling,
    }
    checked = {
        "placebo": {k: placebo[k] for k in ("alpha", "alpha_lo", "alpha_hi", "flag_share")},
        "recall": validation["recall"],
        "mixture": validation["mixture"],
        "mixture_max_error": validation["mixture_max_error"],
        "levelling": {"mde": levelling["mde"], "gap": levelling["gap_base"]},
    }
    results["estimates"] = {"finite": all_finite(checked)}
    return clean(results)


def run(store: Store, paths: dict[str, str]) -> tuple[str, dict[str, Any]]:
    half = exploration_municipalities(store, national=True)
    docs = {y: read_docs(store, paths[f"docs_{y}"], half, y) for y in GATE_YEARS}
    traits = read_traits(store, paths["candidates"], GATE_YEARS, ("cd_grau_instrucao",))
    reference, banned = load_reference()
    results = build_results(docs, traits, reference, banned)
    return summarize(results), results


def _f(value: Any, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}f}"


def summarize(r: dict[str, Any]) -> str:
    run_id = os.environ.get("EXPLORE_RUN_ID", "local")
    c, ref, p, v, x, lv = (
        r["coverage"],
        r["reference"],
        r["placebo"],
        r["validation"],
        r["excess_placebo"],
        r["levelling"],
    )
    mix = v["mixture"]
    lines = [
        f"# 0050_aitext_gate, run {run_id}",
        "",
        "Gate of campaign 0048 (idea 0050). Exploration half only. It reads the platforms of "
        "2016 and 2020 and the model-written reference; **no 2024 platform is read**. "
        "Nothing on the exploration half is a finding.",
        "",
        "## Coverage",
        "",
        "| Year | Platforms with text | Scored (300+ tokens) | Chunks | Towns |",
        "| --- | --- | --- | --- | --- |",
        *[
            f"| {y} | {c['docs_text'][y]} | {c['docs_scored'][y]} | {c['chunks'][y]} | "
            f"{c['towns'][y]} |"
            for y in ("2016", "2020")
        ],
        "",
        f"Reference: {ref['docs']} model-written documents ({ref['docs_usable']} usable; "
        f"train {ref['train_docs']}, held out {ref['test_docs']}); models: "
        + ", ".join(f"{k} {n}" for k, n in ref["models"].items())
        + ".",
        "",
        "## Truth zero: the forward placebo (fit on 2016, read 2020)",
        "",
        f"- Mixture share alpha: {_f(p['alpha'])} (95% interval {_f(p['alpha_lo'])} to "
        f"{_f(p['alpha_hi'])}; limit {r['design']['placebo_limit']}).",
        f"- Flagged platforms: {_f(p['flag_share'])} (limit {r['design']['placebo_limit']}; "
        "0.010 by construction in the fitting year).",
        f"- Markers: {p['markers']}.",
        "",
        "## Truth one: the held-out reference (fit on 2020)",
        "",
        f"- Recall (held-out reference documents flagged): {_f(v['recall'])} "
        f"(at least {r['design']['recall_min']}).",
        "- Recall on each model's documents when fitted on the other models only: "
        + ", ".join(f"{m} {_f(x)}" for m, x in v["recall_other_model"].items())
        + ".",
        f"- alpha on the held-out reference: {_f(v['alpha_reference'])}.",
        f"- Markers: {v['markers']} ({v['markers_shared_with_forward']} shared with the 2016 fit).",
        f"- Backward check (fit on 2020, read 2016): alpha {_f(v['backward']['alpha'])}, "
        f"flagged {_f(v['backward']['flag_share'])}.",
        "",
        "## Known mixtures (2020 chunks + held-out reference, 2016 fit)",
        "",
        "| True share | Estimate | Error |",
        "| --- | --- | --- |",
        *[
            f"| {_f(mix[k]['true'])} | {_f(mix[k]['estimate'])} | {_f(mix[k]['error'])} |"
            for k in sorted(mix)
        ],
        "",
        f"Largest absolute error: {_f(v['mixture_max_error'])} (limit "
        f"{r['design']['mixture_limit']}).",
        "",
        "## Excess vocabulary placebo (2020 against 2016)",
        "",
        f"- Excess words: {x['n_excess']} of {x['n_words_tested']} tested "
        f"({x['n_excess_gap']} by the gap rule).",
        f"- Set excess on the held-out towns: {_f(x['set_excess'])} "
        f"({x['set_size']} words chosen on the other towns).",
        "",
        "## Levelling: power and placebo (ln words, no college x 2020, 2016 and 2020)",
        "",
        f"- 2020 gap (college minus no college): {_f(lv['gap_base'])} log points; SD "
        f"{_f(lv['sd_base'])}.",
        f"- Placebo term: {_f(lv['placebo']['b'])} (SE {_f(lv['placebo']['se'])}, p "
        f"{_f(lv['placebo']['p'])}).",
        f"- MDE {_f(lv['mde'])} against {_f(lv['limit'])} (0.8 x a quarter of the gap): "
        + ("powered." if lv["powered"] else "**not powered**; the main run reads it as untested."),
        "",
        f"All gate numbers finite: {r['estimates']['finite']}.",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    paths = {f"docs_{y}": _paths("platform_docs", rf"(^|/)docs_{y}\.parquet$") for y in GATE_YEARS}
    paths["candidates"] = _paths("tse_candidates", r"(^|/)candidates\.parquet$")
    summary, results = run(store, paths)
    write_results(args.out_dir, summary, results)


if __name__ == "__main__":
    main()
