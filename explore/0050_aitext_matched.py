"""Idea 0050, the one step that can reopen it: the 2024 share with a MATCHED reference.

Exploration half only. Written on 2026-12-20, before the reference existed and before any
run. The idea is parked with the verdict "against" (run 50519013484). That verdict used a
reference written by one model family from prompts, and was checked only on text of the
same kind. Here the reference is `data/reference/ai_matched_reference.json`: 300 platforms
of 2020, each rewritten by three models of 2024 from three providers
(`scripts/aitext_matched_reference.py`). Each model text has a human twin with the same
content, so the marker words are words of style, not of topic.

Measure. The mixture share of Liang et al. over the marker words. The human word rates p
come from the 2020 platforms of the fit half of the towns. The model rates are
q = p x (rate in the model texts / rate in their human twins), kept inside 0.0001 and
0.95. Shares are estimated on chunks of 100 words, with 95% intervals from redrawing
towns.

**Stop rule, fixed now.** The measure must first pass three checks:

- V1. Truth zero: the share is at most 0.02 in the 2020 platforms of the other half of
  the towns, and at most 0.02 in the 2016 platforms.
- V2. Truth known: held-out model texts mixed into held-out 2020 platforms at 5%, 10% and
  25% are recovered within 0.05, for every model.
- V3. A model the fit never saw: with marker words and rates from the other models only,
  a 10% mix of the held-out model's texts is recovered within 0.05, for every model.

Then the reading. Excess = share in 2024 minus the larger of the two truth-zero shares.
Its 95% interval combines the two shares' intervals as independent (root of the sum of
the squared half-widths).

- **Reopen** if V1 to V3 pass and the 95% interval of the excess lies above 0.03.
- **Closed** otherwise. If a check fails, the idea is closed as "cannot be measured this
  way". If the checks pass and the interval does not lie above 0.03, it is closed as
  "no sign of model text above three in a hundred". Either way idea 0050 is then dead.

No platform is labelled by a person or a model (decision 0022). The model wrote reference
text; it judged nothing.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import sys
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from terrain import aitext
from terrain.explore import exploration_municipalities, restrict, write_results
from terrain.storage import GCSStore, Store

_SPEC = importlib.util.spec_from_file_location(
    "aitext_gate_0050", Path(__file__).resolve().parent / "0050_aitext_gate.py"
)
gate = importlib.util.module_from_spec(_SPEC)  # type: ignore[arg-type]
sys.modules["aitext_gate_0050"] = gate
_SPEC.loader.exec_module(gate)  # type: ignore[union-attr]

REFERENCE = gate.REPO / "data" / "reference" / "ai_matched_reference.json"
YEARS = (2016, 2020, 2024)
PRE, BASE, TARGET = YEARS
KINDS = ("polish", "expand")
Q_MIN, Q_MAX = 1e-4, 0.95
ZERO_LIMIT = 0.02
MIX_ALPHAS = (0.05, 0.10, 0.25)
MIX_LIMIT = 0.05
UNSEEN_ALPHA = 0.10
EXCESS_BAR = 0.03
MIN_MARKERS = 20
Z95 = 1.959964


class MatchedError(RuntimeError):
    """A stop whose message names no value of the data."""


def load_reference(path: Path = REFERENCE) -> dict[str, Any]:
    if not path.exists():
        raise SystemExit(
            "the matched reference is not on main yet: run "
            "scripts/aitext_matched_reference.py locally first"
        )
    ref = json.loads(path.read_text(encoding="utf-8"))
    if len(ref["rewrites"]) < 2:
        raise MatchedError("the reference needs at least two models")
    return ref


class Measure:
    """The scorer over the marker words of `models` (see the module text)."""

    def __init__(self, ref: dict[str, Any], models: list[str], human: gate.Corpus) -> None:
        idx = sorted({i for m in models for i in ref["markers"][m]})
        if len(idx) < MIN_MARKERS:
            raise MatchedError("too few marker words")
        self.index = idx
        vocab = [ref["vocab"][i] for i in idx]
        p = np.array([aitext.freq(human.counts, human.n_chunks, w) for w in vocab])
        twin = ref["originals_fit"]
        n_model = sum(ref["rewrites"][m][k]["fit"]["n_chunks"] for m in models for k in KINDS)
        ratio = np.empty(len(idx))
        for j, i in enumerate(idx):
            c = sum(ref["rewrites"][m][k]["fit"]["counts"][i] for m in models for k in KINDS)
            ratio[j] = ((c + 0.5) / (n_model + 1)) / (
                (twin["counts"][i] + 0.5) / (twin["n_chunks"] + 1)
            )
        q = np.clip(p * ratio, Q_MIN, Q_MAX)
        self._present = dict(zip(vocab, np.log(q / p) - np.log((1 - q) / (1 - p)), strict=True))
        self._by_index = {i: self._present[w] for i, w in zip(idx, vocab, strict=True)}
        self._base = float(np.log((1 - q) / (1 - p)).sum())

    def chunks(self, chunks: list[tuple[str, ...]]) -> np.ndarray:
        present = self._present
        return np.array([self._base + sum(present[w] for w in c if w in present) for c in chunks])

    def held_out(self, ref: dict[str, Any], model: str) -> np.ndarray:
        """Scores of the held-out chunks of one model's texts (both kinds)."""
        by = self._by_index
        return np.array(
            [
                self._base + sum(by[i] for i in chunk if i in by)
                for k in KINDS
                for doc in ref["rewrites"][model][k]["test"]
                for chunk in doc
            ]
        )


def mix(human: np.ndarray, model: np.ndarray, alpha: float) -> float:
    """The share the measure finds when model chunks are `alpha` of the mixture."""
    if human.size == 0 or model.size == 0:
        return math.nan
    weight = alpha / (1 - alpha) * human.size / model.size
    weights = np.concatenate([np.ones(human.size), np.full(model.size, weight)])
    return aitext.alpha_mle(np.concatenate([human, model]), weights)


def share(measure: Measure, corpus: gate.Corpus, keep: np.ndarray | None = None) -> dict:
    llr = measure.chunks(corpus.chunks)
    towns = corpus.chunk_towns()
    if keep is not None:
        mask = keep[corpus.doc]
        llr, towns = llr[mask], towns[mask]
    est, lo, hi = aitext.alpha_cluster_ci(llr, towns, seed=gate.SEED)
    return {"share": est, "lo": lo, "hi": hi, "chunks": int(llr.size)}


def build_results(docs: dict[int, pl.DataFrame], ref: dict[str, Any]) -> dict[str, Any]:
    corpora = {y: gate.corpus_of(docs[y]) for y in YEARS}
    base = corpora[BASE]
    in_a = np.array([gate.fold_a(t) for t in base.towns], dtype=bool)
    a_chunks, a_counts, a_n = base.subset(in_a)
    human = type("Half", (), {"counts": a_counts, "n_chunks": a_n})()
    models = sorted(ref["rewrites"])
    measure = Measure(ref, models, human)

    zero_base = share(measure, base, ~in_a)
    zero_pre = share(measure, corpora[PRE])
    target = share(measure, corpora[TARGET])
    held_human = measure.chunks(base.chunks)[~in_a[base.doc]]

    mixtures, worst = {}, 0.0
    for m in models:
        scores = measure.held_out(ref, m)
        row = {str(a): mix(held_human, scores, a) for a in MIX_ALPHAS}
        row["pure"] = aitext.alpha_mle(scores)
        mixtures[m] = row
        worst = max(worst, *(abs(row[str(a)] - a) for a in MIX_ALPHAS))
    unseen, worst_unseen = {}, 0.0
    for m in models:
        rest = [x for x in models if x != m]
        other = Measure(ref, rest, human)
        found = mix(
            other.chunks(base.chunks)[~in_a[base.doc]], other.held_out(ref, m), UNSEEN_ALPHA
        )
        unseen[m] = found
        worst_unseen = max(worst_unseen, abs(found - UNSEEN_ALPHA))

    zero = max(zero_base, zero_pre, key=lambda s: s["share"])
    excess = target["share"] - zero["share"]
    half_width = math.hypot((target["hi"] - target["lo"]) / 2, (zero["hi"] - zero["lo"]) / 2)
    v1 = zero_base["share"] <= ZERO_LIMIT and zero_pre["share"] <= ZERO_LIMIT
    v2 = worst <= MIX_LIMIT
    v3 = worst_unseen <= MIX_LIMIT
    finite = gate.all_finite([zero_base, zero_pre, target, mixtures, unseen])
    valid = bool(v1 and v2 and v3 and finite)
    above = bool(excess - half_width > EXCESS_BAR)
    if not valid:
        reading = "closed: cannot be measured this way"
    elif above:
        reading = "reopen"
    else:
        reading = "closed: no sign of model text above three in a hundred"
    return {
        "idea": "0050",
        "reference": {
            "made": ref.get("made"),
            "models": models,
            "n_docs": ref.get("n_docs"),
            "markers": len(measure.index),
            "fit_chunks": {
                m: sum(ref["rewrites"][m][k]["fit"]["n_chunks"] for k in KINDS) for m in models
            },
        },
        "platforms": {str(y): corpora[y].n_docs for y in YEARS},
        "truth_zero": {"2020_other_half": zero_base, "2016": zero_pre, "limit": ZERO_LIMIT},
        "mixtures": {"by_model": mixtures, "worst_error": worst, "limit": MIX_LIMIT},
        "unseen_model": {
            "by_model": unseen,
            "alpha": UNSEEN_ALPHA,
            "worst_error": worst_unseen,
            "limit": MIX_LIMIT,
        },  # fmt: skip
        "target": target,
        "excess": {
            "value": excess,
            "lo": excess - half_width,
            "hi": excess + half_width,
            "bar": EXCESS_BAR,
        },  # fmt: skip
        "checks": {
            "v1_truth_zero": bool(v1),
            "v2_mixtures": bool(v2),
            "v3_unseen_model": bool(v3),
            "finite": finite,
            "excess_above_bar": above,
        },  # fmt: skip
        "reading": reading,
    }


def run(
    store: Store, paths: dict[str, str], reference: Path = REFERENCE
) -> tuple[str, dict[str, Any]]:
    ref = load_reference(reference)
    half = exploration_municipalities(store, national=True)
    docs = {y: restrict(gate.read_docs(store, paths[f"docs_{y}"], half, y), half) for y in YEARS}
    results = gate.clean(build_results(docs, ref))
    return summarize(results), results


def _f(value: Any, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}f}"


def summarize(r: dict[str, Any]) -> str:
    z, t, e, c = r["truth_zero"], r["target"], r["excess"], r["checks"]
    ref = r["reference"]
    lines = [
        "# Idea 0050: the 2024 share with a matched reference (exploration half)",
        "",
        "The stop rule was fixed on 2026-12-20, before the reference existed.",
        "",
        f"Reference: {ref['n_docs']} platforms of 2020, rewritten by {len(ref['models'])} "
        f"models ({', '.join(ref['models'])}); {ref['markers']} marker words.",
        "",
        "| Where | Share | 95% interval |",
        "| --- | --- | --- |",
        f"| 2016 (truth zero) | {_f(z['2016']['share'])} | {_f(z['2016']['lo'])} to "
        f"{_f(z['2016']['hi'])} |",
        f"| 2020, other half of towns (truth zero) | {_f(z['2020_other_half']['share'])} | "
        f"{_f(z['2020_other_half']['lo'])} to {_f(z['2020_other_half']['hi'])} |",
        f"| 2024 | {_f(t['share'])} | {_f(t['lo'])} to {_f(t['hi'])} |",
        "",
        f"V1, truth zero at most {z['limit']}: **{c['v1_truth_zero']}**.",
        "",
        "| Held-out texts of | Pure | Mixed at 5% | at 10% | at 25% | Unseen model, 10% |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for m, row in r["mixtures"]["by_model"].items():
        lines.append(
            f"| {m} | {_f(row['pure'])} | {_f(row['0.05'])} | {_f(row['0.1'])} | "
            f"{_f(row['0.25'])} | {_f(r['unseen_model']['by_model'][m])} |"
        )
    lines += [
        "",
        f"V2, mixtures within {r['mixtures']['limit']}: **{c['v2_mixtures']}** (worst error "
        f"{_f(r['mixtures']['worst_error'])}). V3, unseen model within "
        f"{r['unseen_model']['limit']}: **{c['v3_unseen_model']}** (worst error "
        f"{_f(r['unseen_model']['worst_error'])}).",
        "",
        f"Excess (2024 minus the larger truth-zero share): **{_f(e['value'])}** "
        f"({_f(e['lo'])} to {_f(e['hi'])}). Bar: {e['bar']}.",
        "",
        f"Reading: **{r['reading']}**.",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    paths = {f"docs_{y}": gate._paths("platform_docs", rf"(^|/)docs_{y}\.parquet$") for y in YEARS}
    summary, results = run(store, paths)
    write_results(args.out_dir, summary, results)


if __name__ == "__main__":
    main()
