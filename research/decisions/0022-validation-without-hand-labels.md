---
id: "0022"
title: "Model-made measures are validated against official labels, not hand labels"
status: accepted
date: 2026-12-05
supersedes: null
---

# 0022: Model-made measures are validated against official labels, not hand labels

Date: 2026-12-05. Status: accepted. Decided by the planner under Gabriel's
delegation of 2026-12-03, extended 2026-12-05. It takes effect when the pull
request that adds it is merged.

`supersedes` is null because this decision replaces only point 7 of
decision 0018, and the records format names whole decisions only. Decision
0018 stays accepted; every other point of it holds.

## The question

Decision 0018, point 7, says that before any design using a model-made
measure is registered for the confirmation half, Gabriel hand-labels a
random sample of at least 200 texts, and the measure's error against his
labels is reported and corrected for. No such labels exist, so every idea
that uses a model-made measure waits on him (ideas 0016, 0020, 0023, 0024).
On 2026-12-05 Gabriel said: "I DO NOT want to have to manually label
ANYTHING. This should be fully autonomous and not rely on me."

How is a model-made measure validated without anyone's hand labels?

## Decision

1. **This decision replaces decision 0018, point 7** (hand labels before
   registration). Points 1 to 6 of 0018 stay as written.
2. **No task, campaign or registration may depend on manual labels**, from
   Gabriel or anyone else.
3. **The gold standard is an administrative or official label** that
   measures the same concept: government function and subfunction codes,
   capital vs current spending, standard object (natureza de despesa)
   codes, Siconfi spending by function, or labels published by a third
   party (a government body or a peer-reviewed dataset).
4. **On the overlap with such labels, report precision, recall and F1** of
   the model-made measure, per class, with the overlap's size in texts and
   in money where there is money.
5. **The design-based correction uses the official labels as the gold
   standard** where they measure the same concept: design-based supervised
   learning (Egami, Hinck, Stewart and Wei 2023) or prediction-powered
   inference (Angelopoulos, Bates, Fannjiang, Jordan and Zrnic 2023). The
   gold-standard rows must be a random or known-probability sample of the
   rows the analysis uses; if they are not, the report says how they
   differ.
6. **Agreement between two different model families is consistency only,
   never accuracy.** It may be reported, and a kill rule may read it, but
   it never stands in for points 4 and 5.
7. **Where no administrative label exists for a concept, the measure is
   exploratory** and cannot carry a main claim or a registration.

## What stays

Decision 0018, points 1 to 6: the written codebook, labels only of
exploration-half texts, labels stored as hashes in `data/reference/`, the
deterministic classifier applied by the build to both halves, kappa and
cross-validated macro-F1 gated by kill rules, and no model in tests,
pipelines or workflows. The split, the sealed outputs, the limits on LLM
labelling (at most 20,000 short texts per idea and 60,000 per run) and the
rule that nothing on the exploration half is a finding.

## Risks and how they are handled

- **Official codes can be coarse.** A function code may lump together
  things the model separates. The validation is done only at the
  granularity the code has: classes are merged up to the code's level
  before computing precision, recall and F1, and a coarse code is never
  treated as finer than it is. Finer classes without an official match
  are exploratory (point 7).
- **Official codes can be mis-coded.** Town halls and ministries make
  errors. The report states the size of the overlap and the code's own
  known error where a source documents it (for example a Treasury or
  audit-court note on misclassified spending); where none is documented,
  it says so. A low F1 may come from either side, so a low F1 stops the
  measure from carrying a claim; it is never read as proof that the code
  is wrong.
- **The overlap may not be representative.** Texts with an official code
  may differ from those without (other programmes, other years). Point 5
  asks for the gold-standard rows' sampling design; when it is not known,
  the correction is reported as descriptive, not as design-based.
- **Two models agreeing feels like validation.** Point 6 rules it out:
  two models can share the same error.

## Where it is used

- AGENTS.md, planner section: the hard-limits sentence on labels points
  here, and rule R-OFFICIAL asks for official codes before model labels.
- Ideas that cited decision 0018, point 7 (0016, 0020, 0023, 0024) now
  need an official label for the same concept, or stay exploratory.
