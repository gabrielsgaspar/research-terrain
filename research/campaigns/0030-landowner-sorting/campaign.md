---
id: "0030"
title: "Landowner mayors: is the pre-election jump in rural land tax sorting or noise? Joint placebo gate, then H1 with a trend control"
status: stopped
idea: "0029"
owner: gabrielsgaspar
created: 2026-12-04
end_by: 2026-12-18
budget:
  max_tasks: 2
  max_explore_runs: 2
  max_pipeline_runs: 0
  max_model_jobs: 10
referee_not_applicable_ok: [R5]
self_repair: false
forks:
  max_forks: 3
  per_point: 3
  max_new_datasets: 0
  max_steps_per_fork: 4
  types: [transform, sample, spec, measure, question]
  max_question_forks: 1
  on: [killed, survived]
  fork_points: all
  budget:
    max_tasks: 6
    max_explore_runs: 4
    max_pipeline_runs: 0
    max_model_jobs: 27
datasets: []
steps:
  # The gate: the joint placebo over three lagged outcomes, at_risk at narrower bandwidths, the donut; no outcome of the term
  - id: s1
    kind: task
    type: explore
    draft: drafts/s1.md
    allowed_paths:
      - explore/0029_sorting_gate.py
      - tests/test_explore_sorting_gate.py
    after: []
  - id: s2
    kind: explore_run
    script: 0029_sorting_gate
    after: [s1]
    kill_rules:
      - id: k1
        says: "The mean jump in log ITR per hectare of year e-1, of the mean of e-3 to e and of year e-5 is larger than 0.15 in absolute value and its randomisation p is below 0.05"
        field: joint.fail
        op: "=="
        value: 1
        confirmed: false
      - id: k2
        says: "Some gate estimate, standard error or p-value is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
  # The main run: H1 of idea 0017 with the level and trend controls
  - id: s3
    kind: task
    type: explore
    draft: drafts/s3.md
    allowed_paths:
      - explore/0029_sorting_main.py
      - tests/test_explore_sorting_main.py
    after: [s2]
  - id: s4
    kind: explore_run
    script: 0029_sorting_main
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

# 0030: Landowner mayors: is the pre-election jump in rural land tax sorting or noise?

## Question

Campaign 0019 (`research/campaigns/0019-landowner-mayors/report.md`) passed every kill rule of
idea 0017 on the exploration half, but in close races where exactly one finalist holds rural
land, log ITR per hectare of year e-1 was already 0.233 log points higher where the landholder
narrowly won (randomisation p 0.064), and the town's `at_risk` flag jumped too (p 0.0325). Its
report recommends a follow-up on this one validity question before any registration (decision
3, option B). This campaign asks: do landholders win close races in towns already on a
different ITR path (sorting), or is the e-1 jump chance (noise)? If the design survives, it
re-estimates idea 0017's H1 with a control for the pre-election trend. Idea 0029
(`research/ideas/0029-landowner-sorting.md`), decision 0017
(`research/decisions/0017-rd-validity.md`). Exploration half only (decisions 0001 and 0011).

## Already known

From the idea file's novelty check (2026-12-04: repository scan, web searches; web finds
unverified unless noted).

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| Sorting in close races, in general | explored: found in US House races, not elsewhere | Eggers, Fowler, Hainmueller, Hall and Snyder (2015), *AJPS* 59(1) (seen on RePEc); Caughey and Sekhon (2011), *Political Analysis* 19(4) |
| Donut checks in Brazilian local close races | used elsewhere | Pal et al. (IZA DP 18659); Barreca et al. (2011), *QJE* 126(4) |
| Landholders, close races and the prior ITR path | new, as far as found | no study found; campaign 0019's placebo is the only evidence |

What this campaign adds: the pre-election jump of campaign 0019 checked over five years before
the vote, at narrower bandwidths and without the closest races, with one pre-stated rule.

## Read before this runs

- **Eggers, Fowler, Hainmueller, Hall and Snyder (2015)**, "On the Validity of the Regression
  Discontinuity Design for Estimating Electoral Effects: New Evidence from Over 40,000 Close
  Races", *AJPS* 59(1), 259-274 (closest on method; journal and pages seen on RePEc, full text
  not read). Gabriel: not asked (every decision was delegated to the planner on 2026-12-03).
- **Campaign 0019's report** (`research/campaigns/0019-landowner-mayors/report.md`) and gate
  record (`research/explore-runs/0017/47309255719.md`).

## Steps and why

- **s1** (explore task): the gate script `explore/0029_sorting_gate.py`. It reuses campaign
  0019's model (`explore/0017_landowner_gate.py`, loaded, not changed) and reads no column
  measured after the election. It estimates the jump at the cutoff in three lagged outcomes
  (log ITR per hectare of year e-1, of the mean of e-3 to e, of year e-5), their mean jump with
  one randomisation p, the trend from e-5 to e-1, and `at_risk`, at h = 0.135, 0.10 and 0.075
  and in a donut. Cheapest kill first: no outcome of the term is read before the gate.
- **s2** (gate run): dies on the joint placebo (k1) or a non-finite number (k2); s3 and s4 are
  then skipped. A fork point.
- **s3** (explore task): the main script `explore/0029_sorting_main.py`: idea 0017's H1 with the
  level and trend controls, the level-only model on the same rows, and the trend model at h =
  0.10, 0.20 and in the donut. It waits for s2, so no code is written for a design the gate
  kills.
- **s4** (main run): the only step that reads an outcome after the election
  (`ln_itr_ha_post`). Finite rule only.

No data step: `landowner_mayor_panel` is built (run 47230520439) and campaign 0019 ran on it.

## Kill rules and why

s2 (`on_kill: skip_dependents`):

- **k1** `joint.fail == 1`: the mean of the three lagged-outcome jumps is larger than 0.15 log
  points in absolute value and its randomisation p is below 0.05 (decision 0017 point 3: size
  and significance). 0.15 is idea 0017's k2 effect size, the one campaign 0019's placebo rule
  used. The mean, not each year alone: sorting on a town's ITR path shows in several years
  before the vote at once; the mean's p comes from re-fitting all three under each re-flip, so
  the overlap between them is accounted for. A p-value rule with a size condition: it stops a
  valid design less than 1 time in 20. Its power is low: campaign 0019's e-1 placebo had a
  standard error of 0.123, so a true mean jump of 0.15 is often not detected.
- **k2** `estimates.finite != true` (library rule `finite`).

s4 (`on_kill: skip_dependents`): `estimates.finite != true`. No power rule: power was gated by
campaign 0019 (MDE 0.11 log points), and this run is a second look at the same outcome.

## Budget and why

- `max_tasks` 2 and `max_explore_runs` 2: the four steps.
- `max_pipeline_runs` 0: no data step.
- `max_model_jobs` 10: two tasks at about 3 jobs each, plus one fix round each.
- `end_by` 2026-12-18: 14 days, room to wait for a free active slot (the campaign starts as
  draft) and for forks.

Forks (decision 0015; the brief: `max_forks` 3, `fork_points: all`, here s2 only, since s4 has
only the finite rule): the envelope of campaign 0019, with no new data (`max_new_datasets` 0,
fork `max_pipeline_runs` 0) because the brief rules out new data.

## New data

None. `landowner_mayor_panel` (`data/contracts/landowner_mayor_panel.md`, run 47230520439) is
built from public TSE, IBGE and Tesouro (ODbL) data; no personal identifier is read.

## What would change the plan

- **The e-1 jump is already known.** It is one of the three in the mean. If the other two years
  show nothing, the mean is about a third of 0.233 and passes; if they jump as e-1 does, the mean
  fails. A pass at this power is "no evidence of sorting", not "no sorting".
- **The gate fails.** Idea 0017's close-race design is then not credible for ITR, and H1 should
  not be registered; a fork may try a variant (another bandwidth, the CMS measure), but no fork
  result is a finding.
- **The trend jump is large while the mean passes.** Towns differ in path rather than level; the
  main run's trend control is the answer the plan gives, and the report should say so.
- **`at_risk` keeps jumping at narrower bandwidths.** That concerns H2 of idea 0017 (towns at
  risk of signing), which this campaign does not re-estimate.

## Provenance

Decided by the planner under Gabriel's delegation of 2026-12-03 (brief w-next2 of 2026-12-04):

- the question (sorting or noise) on `landowner_mayor_panel` only, no new data;
- the gate: a joint placebo over several years before the election in decision 0017 point 3
  style (size 0.15 log points, p below 0.05), `at_risk` at h = 0.10 and 0.075, the donut
  dropping races decided by less than 0.5 percentage points;
- the kill rules: the joint placebo (pre-stated) and finite; the main run: H1 with the
  lagged-outcome-trend control;
- forks (`max_forks` 3, `fork_points: all`); status `draft` (the planner activates it).

Suggested by the designer (w-next2), pending the planner's confirmation:

- **k1's three years.** The brief named e-1, e-2 and e-3. The panel holds e-1
  (`ln_itr_ha_pre`), the mean of e-3 to e (`ln_itr_ha_lag`) and e-5 (`ln_itr_ha_lag_control`),
  not e-2 and e-3 one by one, and a rebuild would be new data. So k1 uses those three. Hence
  `confirmed: false` until the planner confirms.
- The mean of the three jumps as the joint statistic (one number with a size, as decision 0017
  point 3 asks); the min-p omnibus of the three, the trend jump (e-5 to e-1) and each year alone
  reported only.
- The donut and the narrower bandwidths reported, not gated; the same seed (20261203) and draws
  as campaign 0019; the main run's controls (`ln_itr_ha_pre` and `ln_itr_ha_pre` minus
  `ln_itr_ha_lag_control`, one coefficient each per election) and its robustness list (h = 0.10,
  0.20, the donut, the level-only model on the same rows).
- No new data in forks.

Seen before this design: campaign 0019's report and run records (the e-1 placebo, `at_risk`,
the forks' placebos, H1 and the other main-run estimates). This campaign exists because of
them. No jump in the mean of e-3 to e, in e-5 or in the e-5 to e-1 trend was ever estimated.

Probe: not needed; the campaign is probe-sized (four steps, no new data).

Builds dry-run: none needed (no build; the panel ran in campaign 0019).

## Status

- 2026-12-05: **stopped**. Closed 2026-12-05 by the planner before it ran (R-POWER): campaign
  0019's placebo SE was 0.123 log points, so the minimum detectable jump is about 2.8 x 0.123 =
  0.34, over twice the 0.15 the gate tests; averaging three correlated lags cannot close that
  gap. The idea is post hoc (formed after 0019's placebo), the parent H1 had the wrong sign, and
  Paper 1 needs the slot. No issue was filed, no step started and no run was made. Decided by
  the planner under Gabriel's delegation of 2026-12-03 (extended 2026-12-05). Source of the SE:
  `research/campaigns/0019-landowner-mayors/report.md` (placebo on log ITR per hectare of year
  e-1: SE 0.123; MDE = 2.8016 x 0.123 = 0.345 log points at 80% power, 5% two-sided).
