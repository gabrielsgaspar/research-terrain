"""Follow-up for idea 0050, POST HOC: at least what share of the 2024 platforms is written
differently from 2020?

Exploration half only. Written on 2026-12-19 after run 50526733729 of
`explore/0050_aitext_style.py` had been read (gerunds per 1,000 words: 15.8, 15.9, 18.0 in
2016, 2020, 2024). That run says the wording moved; it does not say in how many platforms.

The bound needs no reference text and no label. Take a score per platform and its
distribution in two years, F_early and F_late. If a share s of the late year's platforms
were written in a new way and the rest as before, then for every cut-off t,
F_early(t) - F_late(t) <= s. So the largest gap between the two distribution functions is
a lower bound on s. It is a bound on "written differently", whatever the cause: a chat
model, a consultant's template or a fashion. The same bound from 2016 to 2020 is the
placebo: it holds sampling noise and ordinary drift.

Scores:
- **Gerund forms**: distinct words ending in -ando, -endo, -indo, -ondo per chunk of 100
  words (a rule, not a word list).
- **Excess-word index**: words whose frequency rose by more than 0.01 of chunks, chosen
  on one half of the towns; the index is the mean number of them per chunk, and the bound
  is computed on the platforms of the other half only.

Each bound comes with a 95% interval from redrawing towns, and by schooling (descriptive).
No platform is labelled by a person or a model (decision 0022).
"""

from __future__ import annotations

import argparse
import importlib.util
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

YEARS = (2016, 2020, 2024)
PRE, BASE, TARGET = YEARS
DRAWS = 200
GERUND_ENDINGS = ("ando", "endo", "indo", "ondo")
GERUND_MIN_LETTERS = 6
NOT_GERUNDS = frozenset(
    {
        "quando",
        "comando",
        "memorando",
        "dividendo",
        "contrabando",
        "doutorando",
        "graduando",
        "educando",
        "formando",
    }
)


class BoundError(RuntimeError):
    pass


# --- The bound


def cdf_gap(early: np.ndarray, late: np.ndarray) -> float:
    """max over t of F_early(t) - F_late(t): the least share of `late` that must come from
    a distribution shifted up from `early`'s. Never negative; NaN with an empty input."""
    if early.size == 0 or late.size == 0:
        return math.nan
    grid = np.sort(np.concatenate([early, late]))
    f_early = np.searchsorted(np.sort(early), grid, side="right") / early.size
    f_late = np.searchsorted(np.sort(late), grid, side="right") / late.size
    return float(max((f_early - f_late).max(), 0.0))


def bound(
    early: np.ndarray, early_towns: np.ndarray, late: np.ndarray, late_towns: np.ndarray
) -> dict[str, float]:
    """The gap with a 95% interval from redrawing towns (both years together)."""
    point = cdf_gap(early, late)
    towns = np.unique(np.concatenate([early_towns, late_towns]))
    rng = np.random.default_rng(gate.SEED)
    e_idx = {t: np.flatnonzero(early_towns == t) for t in towns}
    l_idx = {t: np.flatnonzero(late_towns == t) for t in towns}
    draws = []
    for _ in range(DRAWS):
        pick = rng.choice(towns, towns.size)
        e = np.concatenate([early[e_idx[t]] for t in pick])
        la = np.concatenate([late[l_idx[t]] for t in pick])
        draws.append(cdf_gap(e, la))
    lo, hi = (float(x) for x in np.nanquantile(draws, [0.025, 0.975]))
    return {
        "bound": point,
        "lo": lo,
        "hi": hi,
        "n_early": int(early.size),
        "n_late": int(late.size),
    }


# --- Scores


def is_gerund(token: str) -> bool:
    return (
        len(token) >= GERUND_MIN_LETTERS
        and token.endswith(GERUND_ENDINGS)
        and token not in NOT_GERUNDS
    )


def gerund_rates(corpus: Any) -> np.ndarray:
    """Per scored platform: gerund-form words per 100 distinct-word slots of its chunks.

    A chunk holds the distinct words of 100 consecutive words, so this is the mean number
    of distinct gerund forms per chunk: the same unit in every year."""
    hits = np.zeros(corpus.n_docs)
    for c, d in zip(corpus.chunks, corpus.doc, strict=True):
        hits[d] += sum(1 for w in c if is_gerund(w))
    return hits / np.bincount(corpus.doc, minlength=corpus.n_docs)


def chosen_words(target: Any, base: Any, in_a: dict[int, np.ndarray]) -> frozenset[str]:
    """Gap-rule excess words of `target` against `base` (flat), from fold A's towns only."""
    allowed = target.town_words(gate.MIN_TOWNS) | base.town_words(gate.MIN_TOWNS)
    _, ta, nta = target.subset(in_a[id(target)])
    _, ba, nba = base.subset(in_a[id(base)])
    if min(nta, nba) == 0:
        raise BoundError("a town fold has no chunk")
    rows = aitext.excess_words(
        ta, nta, aitext.flat_counterfactual(ba, nba, allowed), allowed=allowed
    )
    return frozenset(r["word"] for r in rows if r["gap"] > aitext.EXCESS_GAP)


def index(corpus: Any, words: frozenset[str]) -> np.ndarray:
    """Per scored platform: the mean number of `words` per chunk."""
    hits = np.zeros(corpus.n_docs)
    for c, d in zip(corpus.chunks, corpus.doc, strict=True):
        hits[d] += sum(1 for w in c if w in words)
    return hits / np.bincount(corpus.doc, minlength=corpus.n_docs)


# --- Results


def low_flags(df: pl.DataFrame, corpus: Any, traits: pl.DataFrame) -> np.ndarray:
    """Per scored platform: 1 without a college degree, 0 with one, NaN if unknown."""
    joined = df.join(
        traits.select("year", "sg_ue", "sq_candidato", "cd_grau_instrucao"),
        on=["year", "sg_ue", "sq_candidato"],
        how="left",
        maintain_order="left",
    )
    code = joined["cd_grau_instrucao"].cast(pl.Utf8).str.strip_chars().to_list()
    out = np.array([math.nan if c is None else float(c != gate.COLLEGE) for c in code])
    return out[np.array(corpus.rows, dtype=np.int64)]


def build_results(docs: dict[int, pl.DataFrame], traits: pl.DataFrame) -> dict[str, Any]:
    corpora = {y: gate.corpus_of(docs[y]) for y in YEARS}
    if min(c.n_docs for c in corpora.values()) == 0:
        raise BoundError("a year has no platform long enough to score")
    towns = {y: np.array(corpora[y].towns, dtype=object) for y in YEARS}
    in_a = {
        id(corpora[y]): np.array([gate.fold_a(t) for t in corpora[y].towns], dtype=bool)
        for y in YEARS
    }
    fold_b = {y: ~in_a[id(corpora[y])] for y in YEARS}
    low = {y: low_flags(docs[y], corpora[y], traits) for y in YEARS}

    rate = {y: gerund_rates(corpora[y]) for y in YEARS}
    gerunds = {
        "target": bound(rate[BASE], towns[BASE], rate[TARGET], towns[TARGET]),
        "placebo": bound(rate[PRE], towns[PRE], rate[BASE], towns[BASE]),
        "reverse": cdf_gap(rate[TARGET], rate[BASE]),  # platforms shifted down: about zero
        "mean": {str(y): float(rate[y].mean()) for y in YEARS},
    }
    for name, flag in (("no_college", 1.0), ("college", 0.0)):
        e, la = low[BASE] == flag, low[TARGET] == flag
        gerunds[name] = bound(rate[BASE][e], towns[BASE][e], rate[TARGET][la], towns[TARGET][la])

    def index_bound(late: int, early: int) -> dict[str, Any]:
        words = chosen_words(corpora[late], corpora[early], in_a)
        if not words:
            return {"words": 0, "bound": math.nan, "lo": math.nan, "hi": math.nan}
        e, la = index(corpora[early], words), index(corpora[late], words)
        be, bl = fold_b[early], fold_b[late]
        out = bound(e[be], towns[early][be], la[bl], towns[late][bl])
        out["words"] = len(words)
        return out

    excess = {"target": index_bound(TARGET, BASE), "placebo": index_bound(BASE, PRE)}
    results = {
        "post_hoc": True,
        "sample": "exploration half",
        "docs": {str(y): corpora[y].n_docs for y in YEARS},
        "gerunds": gerunds,
        "excess_index": excess,
    }
    checked = {
        "g": gerunds["target"]["bound"],
        "gp": gerunds["placebo"]["bound"],
        "x": excess["target"]["bound"],
        "xp": excess["placebo"]["bound"],
    }
    results["estimates"] = {"finite": gate.all_finite(checked)}
    return gate.clean(results)


def run(store: Store, paths: dict[str, str]) -> tuple[str, dict[str, Any]]:
    half = exploration_municipalities(store, national=True)
    # `read_docs` already keeps exploration-half towns only; restricted again here so the
    # rule is visible in this script
    docs = {y: restrict(gate.read_docs(store, paths[f"docs_{y}"], half, y), half) for y in YEARS}
    traits = gate.read_traits(store, paths["candidates"], YEARS, ("cd_grau_instrucao",))
    results = build_results(docs, traits)
    return summarize(results), results


def _f(value: Any, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}f}"


def _b(e: dict[str, Any]) -> str:
    return f"{_f(e['bound'])} ({_f(e['lo'])} to {_f(e['hi'])})"


def summarize(r: dict[str, Any]) -> str:
    run_id = os.environ.get("EXPLORE_RUN_ID", "local")
    g, x = r["gerunds"], r["excess_index"]
    return (
        "\n".join(
            [
                f"# 0050_aitext_bound, run {run_id}",
                "",
                "Follow-up for idea 0050. **Post hoc**. Exploration half only. Nothing here is a "
                "test or a finding. Each number is a lower bound on the share of the later "
                "year's platforms written differently from the earlier year's, whatever the "
                "cause, with a 95% interval from redrawing towns. The placebo holds sampling "
                "noise and ordinary drift.",
                "",
                "| Score | 2024 against 2020 | Placebo: 2020 against 2016 |",
                "| --- | --- | --- |",
                f"| Gerund forms per chunk | {_b(g['target'])} | {_b(g['placebo'])} |",
                f"| Excess-word index, held-out towns ({x['target']['words']} and "
                f"{x['placebo']['words']} words) | {_b(x['target'])} | {_b(x['placebo'])} |",
                "",
                f"- Gerund forms per chunk, mean: 2016 {_f(g['mean']['2016'], 2)}, 2020 "
                f"{_f(g['mean']['2020'], 2)}, 2024 {_f(g['mean']['2024'], 2)}.",
                f"- The bound the other way (2024 platforms with fewer gerunds than 2020): "
                f"{_f(g['reverse'])}.",
                f"- By schooling, gerunds, 2024 against 2020: no college {_b(g['no_college'])}; "
                f"college {_b(g['college'])}.",
                "",
                f"All checked numbers finite: {r['estimates']['finite']}.",
            ]
        )
        + "\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    store = GCSStore(os.environ["TERRAIN_BUCKET"])
    paths = {f"docs_{y}": gate._paths("platform_docs", rf"(^|/)docs_{y}\.parquet$") for y in YEARS}
    paths["candidates"] = gate._paths("tse_candidates", r"(^|/)candidates\.parquet$")
    summary, results = run(store, paths)
    write_results(args.out_dir, summary, results)


if __name__ == "__main__":
    main()
