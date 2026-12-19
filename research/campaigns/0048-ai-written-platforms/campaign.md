---
id: "0048"
title: "AI-written platforms: what share of the 2024 mayoral platforms did language models write, and did the gap between candidates narrow?"
status: active  # set by the scout planner on 2026-12-19; decided under Gabriel's delegation of 2026-12-07; regular slot (third of three)
idea: "0050"
owner: gabrielsgaspar
created: 2026-12-19
end_by: 2027-01-09
budget:
  max_tasks: 0
  max_explore_runs: 2
  max_pipeline_runs: 1
  max_model_jobs: 0
referee_not_applicable_ok: [R5]
self_repair: false
datasets:
  - name: platform_docs
    source: https://divulgacandcontas.tse.jus.br
    licence: public
    max_size_gb: 2
    identifiers: none
steps:
  # Build: whole platform texts of 2016, 2020 and 2024, exploration half only (code merged with this file)
  - id: s1
    kind: pipeline_run
    stage: build
    target: platform_docs
    dataset: platform_docs
    after: []
  # Gate: the measure against truth zero (2016 fit, 2020 read) and truth one (held-out model text); never opens 2024
  - id: s2
    kind: explore_run
    script: 0050_aitext_gate
    after: [s1]
    kill_rules:
      - id: k1
        says: "Coverage (idea 0050): fewer than 4,500 exploration-half platforms with at least 300 tokens in 2016 or in 2020, the smaller of the two years (set knowing only the counts of platforms with text, 6,324 and 7,636, not their lengths)"
        field: coverage.docs_min
        op: "<"
        value: 4500
        confirmed: true
      - id: k2
        says: "Reference (idea 0050): fewer than 200 of the 240 model-written reference documents are long enough to use"
        field: reference.docs_usable
        op: "<"
        value: 200
        confirmed: true
      - id: k3
        says: "Truth zero, share (idea 0050): with 2016 as the human reference, the mixture share alpha of the 2020 platforms is above 0.05, half the bar of 0.10 (set before any platform was scored)"
        field: placebo.alpha
        op: ">"
        value: 0.05
        confirmed: true
      - id: k4
        says: "Truth zero, flags (idea 0050): with the 2016 fit and its threshold, more than 0.05 of the 2020 platforms are flagged (set before any platform was scored)"
        field: placebo.flag_share
        op: ">"
        value: 0.05
        confirmed: true
      - id: k5
        says: "Truth one (idea 0050): fewer than 0.80 of the held-out model-written reference documents are flagged by the 2020 fit"
        field: validation.recall
        op: "<"
        value: 0.8
        confirmed: true
      - id: k6
        says: "Known mixtures (idea 0050): for 2020 chunks mixed with held-out reference chunks at 5%, 10% and 25%, the largest absolute error of the estimated share is above 0.05"
        field: validation.mixture_max_error
        op: ">"
        value: 0.05
        confirmed: true
      - id: k7
        says: "Some gate share, error, estimate or standard error is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
  # Main: the 2024 share against the bar of 0.10, who uses it, levelling, sameness, votes (untested unless powered)
  - id: s3
    kind: explore_run
    script: 0050_aitext_main
    after: [s2]
    kill_rules:
      - id: k1
        says: "Against the idea (idea 0050 k7): the upper end of the 95% town-bootstrap interval of the 2024 mixture share alpha is below 0.10: language models wrote less than a tenth of the text of the 2024 platforms"
        field: adoption.alpha_hi
        op: "<"
        value: 0.1
        confirmed: true
      - id: k2
        says: "Some share, interval end or flag rate of the main run is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
---

# 0048: AI-written platforms

## Question

What share of the text of the 2024 mayoral platforms was written by a
language model, measured with no label of any platform; which candidates
used it; and did the gap in platform length between candidates with and
without a college degree narrow? Idea 0050 has the claim, the literature
and the power statement. This campaign runs it: one build and two explore
runs.

## Already known

- New in the repository: no record compares platforms across years by
  wording, length or similarity (ideas 0020, 0023 and 0024 read platform
  segments for climate and culture-war content).
- New in the literature as far as the check of 2026-12-19 found: no paper
  measures model-written text in election platforms or manifestos. The
  method is published (Liang et al. 2024, 2025; Kobak et al. 2025). The
  table is in idea 0050, "Closest work".
- Counts known before any run: 6,324, 7,636 and 6,818 exploration-half
  candidacies with votes and platform text in 2016, 2020 and 2024
  (`data/manifests/build/culture_war_races.json`).

## Read before this runs

Gabriel has read none of these for this campaign; the planner read
abstracts and snippets only (the session could not open the PDFs).

- Liang et al. (2025), "The Widespread Adoption of Large Language
  Model-Assisted Writing Across Society": the closest paper; same share
  measure, other texts.
- Kobak et al. (2025), "Delving into LLM-assisted writing in biomedical
  publications through excess vocabulary": the reference-free measure.
- Galdin and Silbert (2025), "Making Talk Cheap": what a levelling result
  would mean for writing as a signal.

## Steps and why

- **s1, build `platform_docs`.** Whole platform texts for three years,
  exploration half only. The 2016 texts were only ever read inside the
  `culture_war_races` build; no derived file holds them. No sealed folder
  is written.
- **s2, gate.** Fits the measure and tests it where the truth is known:
  2016 fit and 2020 read (truth zero), held-out model text (truth one),
  known mixtures. It also writes the levelling MDE from the 2016-2020
  fit. It never opens the 2024 file.
- **s3, main.** Refits exactly as the gate did, then reads 2024: the share
  against the bar of 0.10, who uses it, levelling, sameness and local
  content, and the vote reduced form with its implied MDE.

No task step: the scripts, the build and their tests are merged with this
file, because the scout session cannot merge pull requests. One merge
starts everything.

## Kill rules and why

All set by the scout planner on 2026-12-19 under Gabriel's delegation,
before the build existed and before any platform was scored.

- s2 k1 (4,500): about 70% of the smaller year's count of platforms with
  text; below it the share's interval and the levelling cells thin out.
- s2 k2 (200 of 240): the reference must be large enough to split in two.
- s2 k3, k4 (0.05): half the bar. If four years of ordinary change look
  like a 5% model share, a 10% reading in 2024 means nothing.
- s2 k5 (0.80), k6 (0.05): the measure must find model text when it is
  there and recover a known share to within half the bar.
- s3 k1: the idea's "against" reading. An interval across 0.10 is
  undecided and is reported as such; it kills nothing.
- Levelling and vote power are not kill rules. They bind the reading: the
  main run prints "untested" where the realised MDE is above 0.8 x the
  smallest effect worth knowing (idea 0050, "Power").

## Budget and why

No task and no model job: nothing is written by agents. One build, two
explore runs. If a run fails, the tick's retries apply and then the
campaign waits for the owner.

## New data

`platform_docs`: derived from `tse_platforms` (public TSE files, already
acquired). About 0.3 GB. No personal identifier: the candidate's own e-mail
addresses and long digit strings are masked by the same code as
`platform_segments`; the key is the public candidacy number.

Also `data/reference/ai_platform_reference.jsonl` (in Git, about 2 MB): 240
documents written by Claude models from made-up prompts. No platform text
was shown to a model; no platform is labelled.

## What would change the plan

- The gate's placebo fails: park the idea, or file a follow-up with a
  narrower marker set fixed on 2016-2020 only.
- Recall is high on Claude text but the 2024 share is near zero while the
  excess-vocabulary count is large: the reference misses the models
  candidates used; a second reference from other model families is then
  the next step (owner step: needs other providers).
- The share is above the bar: register the share and the levelling
  contrast on the confirmation half (needs a build with a sealed half and
  Gabriel's unblinding).

## Provenance

Every rule, threshold and step: decided by the scout planner on 2026-12-19
under Gabriel's delegation of 2026-12-03 (extended 2026-12-05 and
2026-12-07) and his instruction of 2026-12-19 to test other ideas in a
parallel session (issue #1036). None stated by Gabriel.
