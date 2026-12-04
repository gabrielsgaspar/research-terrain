---
id: "0026"
title: "Pentecostal mayors and culture: close races of PRB/Republicanos or PSC finalists and the culture share of municipal spending over the term"
status: active           # set by the planner on 2026-12-04 with Gabriel's permission, in campaign 0022's slot
idea: "0025"
owner: gabrielsgaspar
created: 2026-12-04
end_by: 2026-12-31
budget:
  max_tasks: 2
  max_explore_runs: 2
  max_pipeline_runs: 0
  max_model_jobs: 10
referee_not_applicable_ok: [R5]
self_repair: false
forks:
  max_forks: 3
  per_point: 2
  max_new_datasets: 1
  max_steps_per_fork: 4
  types: [transform, sample, spec, measure, question]
  max_question_forks: 1
  on: [killed, survived]
  fork_points: all
  budget:
    max_tasks: 6
    max_explore_runs: 4
    max_pipeline_runs: 4
    max_model_jobs: 27
datasets: []
steps:
  # The gate: counts, validity, the lagged-share placebo and power; no spending of a term is read
  - id: s1
    kind: task
    type: explore
    draft: drafts/s1.md
    allowed_paths:
      - explore/0025_culture_gate.py
      - tests/test_explore_culture_gate.py
    after: []
  - id: s2
    kind: explore_run
    script: 0025_culture_gate
    after: [s1]
    kill_rules:
      - id: k1
        says: "Fewer than 300 exploration-half mayoral races inside h = 0.135 (2008-2020) with exactly one PRB/Republicanos or PSC finalist"
        field: counts.races_h
        op: "<"
        value: 300
        confirmed: true
      - id: k2
        says: "The minimum detectable effect on the culture share of spending (80% power, 5% two-sided, pre-period stand-in) is above 0.25 SD of that share"
        field: power.mde_sd
        op: ">"
        value: 0.25
        confirmed: true
      - id: k3
        says: "The decision 0017 validity omnibus randomisation p is below 0.05"
        field: validity.omnibus_p
        op: "<"
        value: 0.05
        confirmed: true
      - id: k4
        says: "The jump in the culture share of the year before the election is larger than 0.25 SD of that share and its randomisation p is below 0.05 (decision 0017 point 3)"
        field: placebo.fail
        op: "=="
        value: 1
        confirmed: true
      - id: k5
        says: "Some gate estimate, standard error or p-value is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
  # The main run: the culture share over the term at the cutoff, secondary outcomes, declared robustness
  - id: s3
    kind: task
    type: explore
    draft: drafts/s3.md
    allowed_paths:
      - explore/0025_culture_main.py
      - tests/test_explore_culture_main.py
    after: [s2]
  - id: s4
    kind: explore_run
    script: 0025_culture_main
    after: [s3]
    kill_rules:
      - id: k1
        says: "Some main-run estimate, standard error or p-value is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
---

# 0026: Pentecostal mayors and culture

## Question

When a finalist of a party tied to Pentecostal churches (PRB/Republicanos,
linked to the Universal Church; PSC, linked to the Assembleias de Deus)
narrowly wins a Brazilian mayoralty, does the town spend a smaller share of
its budget on culture over the term? Culture is budget function 13; its
subfunction 392, "Difusão Cultural", pays for Carnival, São João and other
public festivals.

The outcome is the culture share of committed municipal spending in years
e+1 to e+4, against the share in year e-1. It comes from the Tesouro's
FINBRA (2005-2012) and Siconfi (2013-2024) files. Idea 0025
(`research/ideas/0025-pentecostal-mayors-culture.md`) declares the design,
outcome and sign before any outcome is read. Exploration half only
(decisions 0003 and 0011; the idea is national).

## Already known

Novelty check of 2026-12-04 (repository scan and web searches, unverified;
the idea file's "Closest work" holds the table):

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| Close races of Pentecostal-party mayors | explored (other outcome) | Mello and Garcia (2026): teen births, through school personnel, not spending |
| Evangelical growth and politics | explored (other direction) | Araújo (2025); Boas (2014; 2023) |
| Public money for gospel and religious events | descriptive (press, audit courts) | Agência Pública (2026); TCE-PB audit 02/2025 |
| Culture spending under Pentecostal-party mayors | new, as far as found | no study found |

What this campaign adds: the effect of a Pentecostal-party mayor on the
culture share of the budget, nationally, over four cycles. Novelty is
moderate: Mello and Garcia's design with a new outcome.

## Read before this runs

- **Mello and Garcia (2026)**, arXiv 2602.19388, "Pentecostal Mayors, Sexual
  Education, and Teenage Pregnancy": the party set and the closest design.
  Gabriel: not asked (four steps).
- **Klašnja and Titiunik (2017)**, *APSR* 111(1): the bandwidth h = 0.135 for
  Brazilian mayoral races, used by decision 0017's first campaign (0014).
  Gabriel: not asked.

## Steps and why

- **s1** (explore task): `explore/0025_culture_gate.py`. It counts the races,
  then runs the validity omnibus with the design's own model (decision 0017),
  the lagged-share placebo and the power check. Every number comes from years
  up to e-1 of each election. It reuses the 0012 gate's model
  (`explore/0012_incumbency_gate.py`) as it is, the same reuse as campaign
  0023's design A. It reads no spending of any election's term, so it is the
  cheapest kill.
- **s2** (run): dies on any of k1-k5. If so, s3 and s4 are skipped
  (`skip_dependents`), but the run is still a fork point (decision 0015).
- **s3** (explore task): `explore/0025_culture_main.py`.
  - Main estimate: the jump in the culture share over years e+1 to e+4,
    minus the share at e-1.
  - Secondary estimates: the level of the term share, the Difusão Cultural
    share (same form) and culture reais per inhabitant over the term.
  - Robustness: the bandwidths declared in the draft (decision 0017 point 5).
  - Reported only: splits by party (10, 20) and by election.
  - It loads the gate's functions rather than copying them.
- **s4** (run): dies if an estimate is not finite. It is a fork point.

No data step. The data come from owner pull requests merged before this
campaign, so `self_repair` does not apply:

- `tesouro_finbra` and `tesouro_siconfi_dca` (#699);
- `access-parser` (#700);
- `culture_spending_panel` (#702);
- `mayor_incumbency_panel` (campaign 0012).

## Kill rules and why

The brief's k1-k4, decided by the planner under Gabriel's delegation of
2026-12-03; k5 is the library rule `finite`.

- **k1** `counts.races_h < 300`: the races are too few. 300 is campaign
  0014's per-cycle floor of races at h = 0.135; here it counts over four
  cycles together, because one party pair is a small fraction of all races.
  The w-ideas sketch from public party totals expects about 400.
- **k2** `power.mde_sd > 0.25`.
  - MDE = 2.80 × the SD of the re-flip draws of the design's estimate.
  - The outcome stands in as the culture share of years e-3 to e-1, in
    years before the election. The rule reads no term spending.
  - Divided by that share's SD in the fit, the MDE is in SD units.
  - The main estimate takes the change from e-1, so it has less noise than
    the level stand-in. The rule is conservative.
- **k3** `validity.omnibus_p < 0.05`: decision 0017 point 2. The
  predetermined covariates are listed in the draft: the finalist, the town
  and spending per head at e-1.
- **k4** `placebo.fail == 1`: decision 0017 point 3. A jump in the culture
  share at e-1 fails it only if it is both larger than 0.25 SD of that share
  and significant at 5%.
- **k5** and **s4 k1** `estimates.finite != true`: the library rule
  `finite`.

No rule reads an estimate of the effect, so none stops the design because of
its result.

## Budget and why

- `max_tasks` 2 and `max_explore_runs` 2: the four steps.
- `max_model_jobs` 10: two tasks at about 3 jobs each, plus a fix round
  each.
- `max_pipeline_runs` 0: no data step.
- `end_by` 2026-12-31: room to wait for a free active slot.
- The fork envelope is campaign 0023's (`max_forks` 3, the brief).

## New data

None inside the campaign. Three datasets were built before it, by owner
pull requests:

- `tesouro_finbra`: Tesouro, ODbL, 69 MB, no personal data.
- `tesouro_siconfi_dca`: Tesouro Siconfi API, ODbL, no personal data.
- `culture_spending_panel`: amounts per town and year, split by half.

No model labels.

## What would change the plan

- **A budget line is not a festival.** Function 13 mixes heritage,
  libraries and events, and 392 also pays for gospel festivals. A swap of
  Carnival for a gospel event inside 392 would show no jump here.
- **Declared, not audited.** Towns code their own spending; some book shows
  under tourism (23.695). A fork could add function 23.
- **The 2013 seam.** FINBRA to Siconfi changes the source, not the
  classification; election cells absorb level shifts.
- **Missing years.** A term with a year not declared has no outcome; the
  main run reports how many.

## Provenance

Decided by the planner under Gabriel's delegation of 2026-12-03 (the brief
for this idea, `_local/planner/briefs/w-festivals.md`):

- **Data:** the Tesouro's own files only (FINBRA 2005-2012, Siconfi DCA Annex
  I-E 2013-2024), no BigQuery, no LLM labels.
- **Design:** decision 0017, h = 0.135, cycles 2008-2020, exactly one
  PRB/Republicanos or PSC finalist.
- **Outcome:** culture share of total spending over e+1 to e+4, controlling
  for the e-1 share. Secondary outcomes: the Difusão Cultural share and
  culture spending per head.
- **Kill rules k1-k4,** with their thresholds. The `access-parser`
  dependency (#700).
- **Status:** `draft` (no active slot is free), the PR left open for Gabriel.
- **Envelope:** `max_forks` 3, `fork_points` all.

Suggested by the designer (w-festivals):

- **Control for the e-1 share:** taken as the change from e-1 (a coefficient
  of one), because the 0012 gate's model takes no covariates. The level is
  reported next to it.
- **Gate details:**
  - the stand-in for k2 (the share of e-3 to e-1, without the control);
  - the SD that scales k2 and k4;
  - the covariate list, with log spending per head at e-1;
  - the seed 20261204.
- **Main-run details:**
  - robustness bandwidths: triangular 0.10 and 0.20, uniform 0.135;
  - the secondary forms;
  - the party and election splits.
- **Budget and referee:** the budget and envelope copied from campaign 0023;
  `referee_not_applicable_ok: [R5]`, as campaign 0014's gate.

Seen before this design (counts and labels only):

- **FINBRA 2005-2012:** declaring rows per year, code and name matching, and
  the number of towns with zero culture spending per year.
- **Siconfi:** row layout of a few towns, line names, and coverage counts in
  samples.
- **Not seen:** no amount was crossed with any election, party or margin.

Closest paper: Mello and Garcia (2026). The campaign has four steps, so
Gabriel was not asked whether he has read it (skill, stage 3).

Builds dry-run: the acquires and the build were checked locally on the real
FINBRA files (all years) and on Siconfi samples through their own functions,
with no upload. The runner runs are recorded in the build manifests.
