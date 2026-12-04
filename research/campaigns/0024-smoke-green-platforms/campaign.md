---
id: "0024"
title: "Smoke and green platforms: did candidates with environmental platforms filed before the September 2024 smoke gain votes where the smoke was thicker?"
status: active           # set by the planner on 2026-12-04 after Gabriel accepted k4
idea: "0023"
owner: gabrielsgaspar
created: 2026-12-04
end_by: 2027-01-03
budget:
  max_tasks: 2
  max_explore_runs: 3
  max_pipeline_runs: 0
  max_model_jobs: 12
referee_not_applicable_ok: [R4, R5]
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
  - id: s1
    kind: task
    type: explore
    draft: drafts/s1.md
    allowed_paths:
      - explore/0023_smoke_gate.py
      - tests/test_explore_smoke_gate.py
    after: []
  - id: s2
    kind: explore_run
    script: 0023_smoke_gate
    after: [s1]
    kill_rules:
      - id: k1
        says: "Fewer than 400 exploration-half 2024 mayoral races in the analysis sample with exactly one green-platform candidacy (keyword measure)"
        field: k1.races_one_green
        op: "<"
        value: 400
        confirmed: true
      - id: k2
        says: "The mean 2024-minus-2020 AOD difference of the top tercile of analysis-sample towns exceeds the bottom tercile's by less than 0.1 AOD"
        field: k2.tercile_gap
        op: "<"
        value: 0.1
        confirmed: true
      - id: k3
        says: "The minimum detectable green x top-tercile effect on vote share (80% power, 5% two-sided, from 2020 races' spread) is above 3 percentage points"
        field: k3.mde_pp
        op: ">"
        value: 3
        confirmed: true
    on_kill: skip_dependents
  - id: s3
    kind: task
    type: explore
    draft: drafts/s3.md
    allowed_paths:
      - explore/0023_smoke_measure.py
      - explore/0023_smoke_main.py
      - tests/test_explore_smoke_measure.py
      - tests/test_explore_smoke_main.py
    after: [s2]
  - id: s4
    kind: explore_run
    script: 0023_smoke_measure
    after: [s3]
    kill_rules:
      - id: k4
        says: "idea 0020's classifier: cross-validated F1 of the merged GREEN class (ADAPT_SPECIFIC, ADAPT_GENERIC or ENV_OTHER) below 0.80. FORKING-PATHS FLAG: set by the planner on 2026-12-04 AFTER idea 0020's group F1s were seen; under the four-group reading (macro-F1 0.689) the measure fails"
        field: quality.cv_f1_green
        op: "<"
        value: 0.80
        confirmed: true
      - id: k5
        says: "idea 0020's labels: two-pass Cohen's kappa on the codebook's classes below 0.70"
        field: quality.kappa_classes
        op: "<"
        value: 0.70
        confirmed: true
      - id: k6
        says: "Fewer than 400 exploration-half 2024 mayoral races in the analysis sample with exactly one green-platform candidacy (classifier measure)"
        field: classifier.races_one_green
        op: "<"
        value: 400
        confirmed: true
    on_kill: skip_dependents
  - id: s5
    kind: explore_run
    script: 0023_smoke_main
    after: [s4]
    kill_rules:
      - id: k7
        says: "Some estimate, standard error or p-value is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
---

# 0024: Smoke and green platforms

## Question

Mayoral platforms for the 2024 municipal election were filed with the
candidacies by 15 August 2024. From late August through September, smoke
from record Amazon and Pantanal fires covered much of Brazil, including
towns far from any fire. Did candidates whose filed platform held
environmental commitments gain votes, relative to the other candidates in
the same race, in towns that got more smoke? The platform was fixed before
the shock, so the candidate's "treatment" cannot respond to it. Idea 0023
(`research/ideas/0023-smoke-green-platforms.md`) states the measure, the
exposure, the comparison and the signs before any 2024 vote is read.
Exploration half only (decisions 0001 and 0011; the idea is national).

Why economists would care: it tests whether experienced environmental harm
moves political demand (Hazlett and Mildenberger 2020), with a harm felt
far from its source and a candidate attribute fixed before the shock.

## Already known

Repository: idea 0020 (`research/ideas/0020-disasters-adaptation-ballot.md`)
builds the platforms and their classes (supply side, rain shocks); no
record uses smoke, AOD or the 2024 vote against platform content. Web
searches of 2026-12-03 (w-ideas) and 2026-12-04 (this designer),
unverified:

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| Wildfire exposure and pro-environment votes | explored (US) | Hazlett and Mildenberger (2020, APSR) |
| Wildfires and the Green vote | explored (Sweden) | Electoral Studies (2024), 2018 fires, about +1 pp |
| Air pollution and incumbents | explored (Germany) | Bellani et al. (2024, PNAS) |
| Fires and green votes in Brazil | partly explored | Monteiro (2024, FGV): governors, fire counts, weak negative link |
| Mayoral platforms in Brazil | partly explored | Le Pennec (2026): platforms predict policy; idea 0020 |
| Smoke x pre-filed platform content, 2024 municipal vote | new, as far as found | no study found |

What this campaign adds: smoke (AOD), not fire proximity, as the
exposure; a candidate attribute fixed before the shock; a within-race
comparison across 2024 mayoral races.

## Read before this runs

- **Hazlett and Mildenberger (2020)**, "Wildfire Exposure Increases
  Pro-Environment Voting within Democratic but Not Republican Areas",
  *APSR* 114(4), doi 10.1017/S0003055420000441. The closest design.
  Gabriel: not asked (the planner decides under the delegation of
  2026-12-03).
- **Monteiro (2024)**, "Playing with fire: do forest fires ignite green
  votes in Brazil?", FGV working paper
  (repositorio.fgv.br). The closest Brazilian result, a null. Gabriel: not
  asked.
- **Bellani et al. (2024)**, air pollution on election day and incumbent
  votes in Germany, *PNAS* (unverified). Gabriel: not asked.

## Steps and why

- **s1** (explore task): `explore/0023_smoke_gate.py`. Counts, the
  exposure's spread and power, with no 2024 vote read. It applies the
  keyword measure (`terrain.greenwords`) to 2020 and 2024 platform
  segments, sets the green cutoff from 2020 text only, and counts 2024
  races in the analysis sample (exploration half, no local fire, AOD in
  2020 and 2024) with exactly one green candidacy (k1). It cuts the AOD
  difference into terciles (k2) and computes the minimum detectable
  effect from 2020 races' spread (k3). Cheapest kill first.
- **s2** (run): dies on k1, k2 or k3; then s3-s5 are skipped. A fork point
  (decision 0015).
- **s3** (explore task): two scripts and their tests.
  - `0023_smoke_measure`: reads `platform_adaptation`'s `quality.json` (k4,
    k5) and counts races under the classifier measure (k6). It reads no
    vote.
  - `0023_smoke_main`: the 2024 vote shares, race fixed effects,
    green x smoke (continuous and top against bottom tercile), errors by
    town; checks with the 2016-2023 baseline and the keyword measure; the
    secondary incumbent-party change.
- **s4** (run): dies if the classifier's GREEN class is measured badly (k4
  and k5, together the idea's k4) or too few races remain (k6), before
  any vote is read. A fork point.
- **s5** (run): the main estimates; dies only on a non-finite number. A
  fork point.

**Precondition for merging:** `platform_adaptation`'s build manifest
(`data/manifests/build/platform_adaptation.json`) is on main, from a build
whose `quality.json` has `cv_f1_green` (owner PR #708). That build
is idea 0020's owner build and needs the owner-step labels, so this
campaign has no data step of its own (decided by the planner under
Gabriel's delegation of 2026-12-03). The same holds for `smoke_exposure`
and `platform_segments`.

## Kill rules and why

All set or confirmed by the planner under Gabriel's delegation of
2026-12-03.

- **s2 k1** `k1.races_one_green < 400`: a within-race design needs races
  with one green and at least one other candidacy; 400 races split in
  terciles leave about 130 in each extreme tercile.
- **s2 k2** `k2.tercile_gap < 0.1`: an AOD difference under 0.1 between the
  smokiest and the cleanest third is close to the retrieval's own
  uncertainty, so "more smoke" would not mean anything a voter sees.
- **s2 k3** `k3.mde_pp > 3`: 2.8 x the standard deviation of the 2020
  green-minus-others vote-share gap x the square root of (1 / top-tercile
  races + 1 / bottom-tercile races). It reads 2020 votes only (before the
  shock), never 2024's. Effects of about 1 pp in Sweden make 3 pp
  already generous.
- **s4 k4** `quality.cv_f1_green < 0.80` and **s4 k5**
  `quality.kappa_classes < 0.70` (together the idea's k4), from idea
  0020's labels (`data/contracts/platform_adaptation.md`). The F1 is the
  merged GREEN class's (ADAPT_SPECIFIC, ADAPT_GENERIC or ENV_OTHER, against
  RELIEF and NONE), because this idea's measure is binary.
  - **Forking-paths flag for Gabriel.** k4 first copied idea 0020's rule
    (macro-F1 over four groups at least 0.80). On 2026-12-04, idea 0020's
    measure failed that rule:
    - macro-F1 0.689;
    - group F1s: SPECIFIC 0.687, OTHER_RISK 0.281, ENVIRONMENT 0.806, NONE 0.982;
    - kappa on the classes 0.987.
  - The planner then set the GREEN-class rule. That was **after** those
    group F1s were seen, and before the GREEN F1 was computed. Under the
    four-group reading, the measure fails and this campaign would stop at
    s4. No vote was read.
  - **The outcome was foreseeable** (planner, 2026-12-04). ENV_OTHER
    holds 1,085 of the 1,265 green labels, and its F1 was 0.806 when k4
    was set, so a GREEN F1 near 0.81 was foreseeable. The result is
    0.8119 (`platform_adaptation` rebuild, run 47262527376), which passes
    by 0.012. **Gabriel should treat k4 as not pre-registered.**
  - `cv_f1_green` comes from owner PR #708. `platform_adaptation` must be
    rebuilt with it before this campaign merges.
- **s4 k6**: k1's 400-race floor again, under the classifier measure the
  main run uses, before any vote is read (suggested by the designer,
  confirmed by the planner on 2026-12-04).
- **s5 k7** `estimates.finite != true`: the library rule `finite`.

No p-value rule, so no rule stops a valid design by chance.

## Budget and why

`scripts/budget.py` (2026-12-04, 2 tasks, 3 runs) suggests 10 model jobs.

- `max_tasks` 2, `max_explore_runs` 3: the plan's steps.
- `max_pipeline_runs` 0: no data step.
- `max_model_jobs` 12: two tasks at about 5 jobs each; s3 writes two
  scripts, so a fix round there is likely.
- `end_by` 2027-01-03: 30 days, since the campaign waits for a free active
  slot and for idea 0020's labels.

Forks (the brief: `max_forks` 3, `fork_points` all): the envelope of
campaign 0022.

## New data

None inside the campaign. Built before it by owner pull requests:

- `modis_smoke` (#686): MODIS AOD and burned area, no restrictions on use, about 40 MB;
- `smoke_exposure` (#686), treatment-side;
- `platform_segments` and `platform_adaptation` (idea 0020's owner
  builds; `data/contracts/platform_adaptation.md`: segment classes and
  quality, exploration rows in derived, no text, no identifier);
- the keyword rule `terrain.greenwords` (#688).

## What would change the plan

- **Smoke masked as cloud.** MAIAC sometimes flags thick smoke as cloud:
  the AOD contrast is then too small, not too large (k2 guards).
- **Local fire.** Towns with burned area of at least 1% in the window are
  out; fire just outside a town still adds local smoke.
- **Who is green.** Green is relative (top quarter of 2020 shares). A
  platform-length artefact (long platforms mention everything) would show
  in the keyword-against-classifier check.
- **Candidacies dropped before the vote.** The gate counts registered
  candidacies (the 2024 candidate file has no registration status); the
  main run keeps candidacies with round-1 votes only.

## Provenance

Decided by the planner under Gabriel's delegation of 2026-12-03 (the brief
for this campaign and the planner's answers of 2026-12-04):

- the question, the within-race design, race fixed effects and errors by
  town, the secondary incumbent outcome;
- the exposure (MODIS MCD19A2 AOD, 25 August to 5 October, 2024 minus 2020,
  2016-2023 as a check), the clear-sky rule and the stated MAIAC limit;
- local fire from MODIS MCD64A1 (not MapBiomas Fogo), 1% of the town's area
  in 2024 or 2020;
- green: the keyword measure at the gate; idea 0020's ENV_OTHER and ADAPT_*
  classes at the measure step; the 75th percentile of 2020 cutoff; k1 also
  reported under "any segment";
- k1-k5 and their thresholds, and the confirmation of k6 (2026-12-04);
- k4 reset to the GREEN-class F1 (2026-12-04), after idea 0020's group
  F1s were seen (the flag under "Kill rules and why");
- no data step: `platform_adaptation` is idea 0020's owner build, and this
  PR merges only once its manifest, rebuilt with `cv_f1_green`, is on main
  (2026-12-04);
- forks (`max_forks` 3, `fork_points` all);
  campaign PR opened as `draft` (no active slot is free).

Suggested by the designer (w-smoke):

- the phrases of `terrain.greenwords` beyond the brief's list;
- the gate's race definition (registered candidacies);
- the MDE formula of k3;
- k6;
- the order of the steps (measure before main);
- the budget;
- `referee_not_applicable_ok: [R4, R5]` because the gate and the measure
  step make no estimate (the main run's referee should still rate R4).

Seen before this design: treatment-side counts only (the probe's image
counts). No platform text was read and no vote of 2020 or 2024 was seen.

Closest paper: Hazlett and Mildenberger (2020). The campaign has five
steps; Gabriel delegated the reading question to the planner on
2026-12-03.

Builds dry-run: none locally (GCS reads are too slow from this machine).
`modis_smoke` and `smoke_exposure` run on GitHub runners before this PR
merges; `platform_adaptation` is idea 0020's build.
