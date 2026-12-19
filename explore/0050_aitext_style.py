"""Follow-up for idea 0050, POST HOC: did the wording of the 2024 platforms change in the
way chat models write?

Exploration half only. Written on 2026-12-19 after the main run of campaign 0048
(`research/explore-runs/0050/50519013484.md`) had been read. That run's pre-set reading
was "against" (share 0.006 against a bar of 0.10), but its measure can only find text like
the 240 reference documents, and its reference-free block showed style words rising in
2024 ("promovendo", "garantindo", "implementar"). Every choice below was made after seeing
those words, so nothing here is a test: it says whether the lead survives cleaner
measurement, and what a registration on the confirmation half should fix.

- **A. Style-only share.** The mixture share of `0050_aitext_gate`, with the markers
  limited to words that are already common in human platforms (in at least `COMMON_P` of
  the human base year's chunks). This drops the topic and first-person words of the
  reference's prompts and keeps the words a model overuses in any text. Same placebo (2016
  fit, 2020 read), recall and known mixtures as the gate.
- **B. Split excess, gap rule.** Words whose frequency rises by more than 0.01 of chunks
  above the counterfactual, chosen on one half of the towns; their rise measured on the
  other half. The largest confirmed rise is Kobak et al.'s lower bound on the share of
  chunks touched. Placebo: 2020 against 2016.
- **C. Gerunds.** Words ending in -ando, -endo, -indo, -ondo per 1,000 words: a rule, not a
  word list. By year, with the 2024 break from the 2016-2020 line and the share of
  platforms above the earlier year's 95th percentile.
- **D. Who (descriptive).** Platforms above the 2020 95th percentile of the gerund rate,
  by schooling, 2020 and 2024.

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
import pyfixest as pf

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
Z95 = 1.959964
COMMON_P = 0.01  # a style marker is in at least this share of the human base year's chunks
TAIL_Q = 0.95  # "heavy" platforms: above this quantile of the earlier year's gerund rate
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
TOP = 30


class StyleError(RuntimeError):
    pass


# --- A. The share, with style markers only


class StyleFit(gate.Fit):
    """`gate.Fit` with the markers limited to words common in the human base year."""

    def __init__(self, base: Any, ref_train: Any, banned: frozenset[str]) -> None:
        floor = COMMON_P * base.n_chunks
        self.markers = [
            w
            for w in aitext.markers(
                base.counts, base.n_chunks, ref_train.counts, ref_train.n_chunks, banned=banned
            )
            if base.counts.get(w, 0) >= floor
        ]
        if not self.markers:
            raise StyleError("no style marker: no marker word is common in the human year")
        self.scorer = aitext.Scorer(
            self.markers, base.counts, base.n_chunks, ref_train.counts, ref_train.n_chunks
        )
        scores, bins = self.doc_scores(base), gate.length_bins(base)
        self.threshold = float(np.quantile(scores, gate.THRESHOLD_Q))
        self.thresholds = np.full(len(gate.LENGTH_EDGES) + 1, self.threshold)
        for b in range(len(gate.LENGTH_EDGES) + 1):
            if int((bins == b).sum()) >= gate.MIN_BIN_DOCS:
                self.thresholds[b] = float(np.quantile(scores[bins == b], gate.THRESHOLD_Q))


def share_reading(lo: float, hi: float, bar: float) -> str:
    if not (math.isfinite(lo) and math.isfinite(hi)):
        return "undecided"
    if lo > bar:
        return "supports"
    if hi < bar:
        return "against"
    return "undecided"


def style_block(corpora: dict[int, Any], reference: list[dict], banned: frozenset[str]) -> dict:
    ref_train, ref_test = gate.reference_corpora(reference)
    forward = StyleFit(corpora[PRE], ref_train, banned)
    main = StyleFit(corpora[BASE], ref_train, banned)
    placebo, target = forward.read(corpora[BASE]), main.read(corpora[TARGET])
    mixture = gate.mixture_errors(forward, corpora[BASE], ref_test)
    recall = float(main.flags(ref_test).mean())
    weights = sorted(main.scorer._present.items(), key=lambda kv: (-kv[1], kv[0]))
    return {
        "markers": len(main.markers),
        "markers_forward": len(forward.markers),
        "placebo": placebo,
        "target": target,
        "alpha_minus_placebo": target["alpha"] - placebo["alpha"],
        "recall": recall,
        "alpha_reference": aitext.alpha_mle(main.llr(ref_test)),
        "mixture_max_error": mixture.pop("max_error"),
        "mixture": mixture,
        "corrected_share": aitext.rogan_gladen(target["flag_share"], placebo["flag_share"], recall),
        "bar": gate.BAR,
        "reading_post_hoc": share_reading(target["alpha_lo"], target["alpha_hi"], gate.BAR),
        "top_markers": [w for w, _ in weights[:TOP]],
    }


# --- B. Excess words chosen on half the towns, measured on the other half


def split_excess(target: Any, base: Any, earlier: Any | None) -> dict[str, Any]:
    """Gap-rule excess words of `target` chosen on fold A; each word's rise on fold B
    against fold B's own counterfactual (the trend from `earlier` to `base`, or `base`
    flat). `max_gap` is the largest rise on fold B among the chosen words."""
    allowed = target.town_words(gate.MIN_TOWNS) | base.town_words(gate.MIN_TOWNS)

    def halves(corpus: Any) -> tuple[tuple, tuple]:
        in_a = np.array([gate.fold_a(t) for t in corpus.towns], dtype=bool)
        return corpus.subset(in_a), corpus.subset(~in_a)

    def counterfactual(fold: int) -> dict[str, float]:
        _, b, nb = base_h[fold]
        if earlier_h is None:
            return aitext.flat_counterfactual(b, nb, allowed)
        _, e, ne = earlier_h[fold]
        return aitext.trend_counterfactual(e, ne, b, nb, allowed)

    target_h, base_h = halves(target), halves(base)
    earlier_h = None if earlier is None else halves(earlier)
    (_, ta, nta), (_, tb, ntb) = target_h
    if min(nta, ntb) == 0:
        raise StyleError("a town fold has no chunk")
    chosen = [
        r["word"]
        for r in aitext.excess_words(ta, nta, counterfactual(0), allowed=allowed)
        if r["gap"] > aitext.EXCESS_GAP
    ]
    q_b = counterfactual(1)
    rows = sorted(
        (
            {"word": w, "p": tb.get(w, 0) / ntb, "q": q_b[w], "gap": tb.get(w, 0) / ntb - q_b[w]}
            for w in chosen
        ),
        key=lambda r: (-r["gap"], r["word"]),
    )
    gaps = [r["gap"] for r in rows]
    return {
        "n_chosen": len(rows),
        "n_confirmed": sum(1 for g in gaps if g > aitext.EXCESS_GAP),
        "max_gap": max(gaps) if gaps else 0.0,
        "mean_gap": float(np.mean(gaps)) if gaps else 0.0,
        "sum_gap": float(np.sum(gaps)) if gaps else 0.0,
        "top": [
            {k: (round(v, 5) if isinstance(v, float) else v) for k, v in r.items()}
            for r in rows[:TOP]
        ],
    }


# --- C. Gerunds


def is_gerund(token: str) -> bool:
    return (
        len(token) >= GERUND_MIN_LETTERS
        and token.endswith(GERUND_ENDINGS)
        and token not in NOT_GERUNDS
    )


def gerund_rate(text: str) -> float:
    """Gerund-form words per 1,000 words (`terrain.aitext.tokens`); NaN under 300 words."""
    toks = aitext.tokens(text)
    if len(toks) < gate.MIN_CHUNKS * aitext.CHUNK:
        return math.nan
    return 1000.0 * sum(1 for t in toks if is_gerund(t)) / len(toks)


def gerund_table(docs: dict[int, pl.DataFrame]) -> pl.DataFrame:
    frames = []
    for y in YEARS:
        d = docs[y]
        rates = [gerund_rate(t) for t in d["text"].to_list()]
        frames.append(
            d.select("year", "cd_ibge", "sg_ue", "sq_candidato").with_columns(
                pl.Series("rate", rates, dtype=pl.Float64)
            )
        )
    return pl.concat(frames).filter(pl.col("rate").is_finite())


def _term(formula: str, data: pl.DataFrame, term: str) -> dict[str, float]:
    fit = pf.feols(formula, data=data.to_pandas(), vcov={"CRV1": "cd_ibge"})
    b, se = float(fit.coef()[term]), float(fit.se()[term])
    if not (math.isfinite(se) and se > 0):
        b = se = math.nan
    return {"b": b, "se": se, "lo": b - Z95 * se, "hi": b + Z95 * se, "n_fit": int(fit._N)}


def gerund_block(table: pl.DataFrame) -> dict[str, Any]:
    by_year: dict[str, Any] = {}
    cut: dict[int, float] = {}
    for y in YEARS:
        r = table.filter(pl.col("year") == y)["rate"].to_numpy()
        if r.size == 0:
            raise StyleError(f"{y}: no platform long enough for a gerund rate")
        cut[y] = float(np.quantile(r, TAIL_Q))
        by_year[str(y)] = {
            "docs": int(r.size),
            "mean": float(r.mean()),
            "median": float(np.median(r)),
            "p90": float(np.quantile(r, 0.9)),
            "p95": cut[y],
        }

    def above(year: int, earlier: int) -> float:
        r = table.filter(pl.col("year") == year)["rate"].to_numpy()
        return float((r > cut[earlier]).mean())

    data = table.with_columns(
        ((pl.col("year") - PRE) / (BASE - PRE)).cast(pl.Float64).alias("t"),
        (pl.col("year") == TARGET).cast(pl.Float64).alias("y2024"),
    )
    return {
        "by_year": by_year,
        "break_2024": _term("rate ~ t + y2024", data, "y2024"),
        "heavy_2024": above(TARGET, BASE),  # 0.05 if nothing changed since 2020
        "heavy_2020_placebo": above(BASE, PRE),  # the same, one step earlier
        "tail_q": TAIL_Q,
    }


# --- D. Who writes gerund-heavy platforms (descriptive)


def who_block(table: pl.DataFrame, traits: pl.DataFrame) -> dict[str, Any]:
    cut = float(np.quantile(table.filter(pl.col("year") == BASE)["rate"].to_numpy(), TAIL_Q))
    rows = (
        table.filter(pl.col("year").is_in([BASE, TARGET]))
        .join(
            traits.select("year", "sg_ue", "sq_candidato", "cd_grau_instrucao"),
            on=["year", "sg_ue", "sq_candidato"],
            how="inner",
        )
        .filter(pl.col("cd_grau_instrucao").is_not_null())
        .with_columns(
            (pl.col("cd_grau_instrucao").cast(pl.Utf8).str.strip_chars() != gate.COLLEGE)
            .cast(pl.Float64)
            .alias("low"),
            (pl.col("rate") > cut).cast(pl.Float64).alias("heavy"),
        )
    )
    shares = {}
    for y in (BASE, TARGET):
        for low, name in ((1.0, "no_college"), (0.0, "college")):
            g = rows.filter((pl.col("year") == y) & (pl.col("low") == low))
            shares[f"{name}_{y}"] = {"share": float(g["heavy"].mean() or 0.0), "n": g.height}
    did = rows.with_columns(
        (pl.col("low") * (pl.col("year") == TARGET).cast(pl.Float64)).alias("low_post")
    )
    return {
        "cut": cut,
        "shares": shares,
        "no_college_x_2024": _term("heavy ~ low + low_post | cd_ibge + year", did, "low_post"),
    }


# --- Results


def build_results(
    docs: dict[int, pl.DataFrame],
    traits: pl.DataFrame,
    reference: list[dict[str, Any]],
    banned: frozenset[str],
) -> dict[str, Any]:
    corpora = {y: gate.corpus_of(docs[y]) for y in YEARS}
    if min(c.n_docs for c in corpora.values()) == 0:
        raise StyleError("a year has no platform long enough to score")
    table = gerund_table(docs)
    results = {
        "post_hoc": True,
        "sample": "exploration half",
        "design": {"common_p": COMMON_P, "tail_q": TAIL_Q, "excess_gap": aitext.EXCESS_GAP},
        "style": style_block(corpora, reference, banned),
        "split_excess": {
            "trend_2024": split_excess(corpora[TARGET], corpora[BASE], corpora[PRE]),
            "flat_2024": split_excess(corpora[TARGET], corpora[BASE], None),
            "placebo_flat_2020": split_excess(corpora[BASE], corpora[PRE], None),
        },
        "gerunds": gerund_block(table),
        "who": who_block(table, traits),
    }
    s = results["style"]
    checked = {
        "alpha": s["target"]["alpha"],
        "placebo": s["placebo"]["alpha"],
        "max_gap": results["split_excess"]["trend_2024"]["max_gap"],
        "gerund_break": results["gerunds"]["break_2024"]["b"],
    }
    results["estimates"] = {"finite": gate.all_finite(checked)}
    return gate.clean(results)


def run(store: Store, paths: dict[str, str]) -> tuple[str, dict[str, Any]]:
    half = exploration_municipalities(store, national=True)
    # `read_docs` already keeps exploration-half towns only; restricted again here so the
    # rule is visible in this script
    docs = {y: restrict(gate.read_docs(store, paths[f"docs_{y}"], half, y), half) for y in YEARS}
    traits = gate.read_traits(store, paths["candidates"], YEARS, ("cd_grau_instrucao",))
    reference, banned = gate.load_reference()
    results = build_results(docs, traits, reference, banned)
    return summarize(results), results


def _f(value: Any, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}f}"


def _ci(e: dict[str, Any], digits: int = 3) -> str:
    return (
        f"{_f(e['b'], digits)} (SE {_f(e['se'], digits)}; 95% interval "
        f"{_f(e['lo'], digits)} to {_f(e['hi'], digits)})"
    )


def summarize(r: dict[str, Any]) -> str:
    run_id = os.environ.get("EXPLORE_RUN_ID", "local")
    s, x, g, w = r["style"], r["split_excess"], r["gerunds"], r["who"]
    lines = [
        f"# 0050_aitext_style, run {run_id}",
        "",
        "Follow-up for idea 0050. **Post hoc**: written after the main run of campaign 0048 "
        "was read. Exploration half only. Nothing here is a test or a finding.",
        "",
        "## A. The share with style markers only",
        "",
        f"- Markers common in human platforms: {s['markers']}.",
        f"- 2024 share alpha: **{_f(s['target']['alpha'])}** (95% interval "
        f"{_f(s['target']['alpha_lo'])} to {_f(s['target']['alpha_hi'])}). Placebo (2016 fit, "
        f"2020 read): {_f(s['placebo']['alpha'])}. Against the bar of {s['bar']}, post hoc: "
        f"**{s['reading_post_hoc']}**.",
        f"- Flagged platforms: 2024 {_f(s['target']['flag_share'])}; placebo "
        f"{_f(s['placebo']['flag_share'])}; recall on held-out model text {_f(s['recall'])}; "
        f"corrected share {_f(s['corrected_share'])}.",
        f"- Known mixtures, largest error: {_f(s['mixture_max_error'])}. alpha on held-out "
        f"model text: {_f(s['alpha_reference'])}.",
        f"- Heaviest markers: {', '.join(s['top_markers'])}.",
        "",
        "## B. Excess words chosen on half the towns, measured on the other half",
        "",
        "| Comparison | Words chosen | Confirmed (rise above 0.01) | Largest rise | Sum of rises |",
        "| --- | --- | --- | --- | --- |",
    ]
    for key, label in (
        ("trend_2024", "2024 against the 2016-2020 trend"),
        ("flat_2024", "2024 against 2020"),
        ("placebo_flat_2020", "Placebo: 2020 against 2016"),
    ):
        b = x[key]
        lines.append(
            f"| {label} | {b['n_chosen']} | {b['n_confirmed']} | {_f(b['max_gap'])} | "
            f"{_f(b['sum_gap'])} |"
        )
    for key, label in (("trend_2024", "2024, trend"), ("placebo_flat_2020", "placebo")):
        words = ", ".join(f"{t['word']} ({_f(t['gap'])})" for t in x[key]["top"][:20])
        lines += ["", f"Largest confirmed rises, {label}: {words}."]
    lines += [
        "",
        "## C. Gerunds per 1,000 words",
        "",
        "| Year | Platforms | Mean | Median | 90th percentile |",
        "| --- | --- | --- | --- | --- |",
    ]
    for y in YEARS:
        e = g["by_year"][str(y)]
        lines.append(
            f"| {y} | {e['docs']} | {_f(e['mean'], 2)} | {_f(e['median'], 2)} | {_f(e['p90'], 2)} |"
        )
    lines += [
        "",
        f"- 2024 break from the 2016-2020 line: {_ci(g['break_2024'], 2)}.",
        f"- Platforms above the earlier year's 95th percentile: 2024 {_f(g['heavy_2024'])}; "
        f"placebo (2020 above 2016's) {_f(g['heavy_2020_placebo'])}; 0.050 with no change.",
        "",
        "## D. Who writes gerund-heavy platforms (descriptive)",
        "",
        "| Group | 2020 | n | 2024 | n |",
        "| --- | --- | --- | --- | --- |",
    ]
    for name, label in (("no_college", "No college degree"), ("college", "College degree")):
        a, b = w["shares"][f"{name}_{BASE}"], w["shares"][f"{name}_{TARGET}"]
        lines.append(f"| {label} | {_f(a['share'])} | {a['n']} | {_f(b['share'])} | {b['n']} |")
    lines += [
        "",
        f"- No college x 2024 (town and year effects): {_ci(w['no_college_x_2024'])}.",
        "",
        f"All checked numbers finite: {r['estimates']['finite']}.",
    ]
    return "\n".join(lines) + "\n"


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
