---
id: "0028"
title: "Shows in January-April of an election year: is Paraná towns' early rise in show payments Carnival, or spending moved ahead of the May fiscal rule?"
status: active           # set by the planner on 2026-12-04 in campaign 0019's slot
idea: "0027"
owner: gabrielsgaspar
created: 2026-12-04
end_by: 2026-12-18
budget:
  max_tasks: 2
  max_explore_runs: 2
  max_pipeline_runs: 0
  max_model_jobs: 10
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
      - explore/0027_early_gate.py
      - tests/test_explore_early_gate.py
    after: []
  - id: s2
    kind: explore_run
    script: 0027_early_gate
    after: [s1]
    kill_rules:
      - id: k1
        says: "The minimum detectable January-April election-year excess, from non-election years only, is above 25% of the non-election-year January-April mean"
        field: power.mde_share
        op: ">"
        value: 0.25
        confirmed: true
      - id: k2
        says: "Less than 70% of the reais of dated non-election-year show payments have the show within one month of the commitment month"
        field: k2.share_within_1m
        op: "<"
        value: 0.70
        confirmed: true
    on_kill: skip_dependents
  - id: s3
    kind: task
    type: explore
    draft: drafts/s3.md
    allowed_paths:
      - explore/0027_early_main.py
      - tests/test_explore_early_main.py
    after: [s2]
  - id: s4
    kind: explore_run
    script: 0027_early_main
    after: [s3]
    kill_rules:
      - id: k1
        says: "The minimum detectable effect at 80% power (5%, two-sided) is above 25% of the outcome's baseline mean"
        field: power.mde_share
        op: ">"
        value: 0.25
        confirmed: true
      - id: k2
        says: "Some estimate, standard error or p-value is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
---

# 0028: Shows in January-April of an election year

## Question

Campaign 0020 asked whether the electoral timing rule for shows (Lei
9.504/1997, art. 75) moves Paraná towns' show payments into May-June of
municipal election years. On the exploration half, the rise before the
cutoff sat in January-April, not in May-June
(`research/campaigns/0020-show-timing/report.md`). This campaign asks
where in January-April it sits, and under which mayors:

- in the Carnival months (February-March), and more where the mayor may
  run again: a visible, electoral pattern;
- or spread over January-April, and as large under term-limited mayors:
  payments committed ahead of 1 May, when LRF art. 42 starts to bind
  every outgoing mayor.

Idea 0027 (`research/ideas/0027-show-early-rise.md`) declares the terms,
the two readings and the signs before any monthly outcome of this design
is read. Exploration half only (decisions 0001 and 0011).

Why economists would care: whether a pre-election spending rise is
electoral (timed to visibility and re-election) or administrative (timed
to a fiscal rule's date) is the question behind every political budget
cycle.

## Already known

Repository scan (`.claude/skills/campaign-design/scripts/novelty_scan.py`
on Carnival, carnaval, LRF, art. 42, January, shows, election year;
2026-12-04): only idea 0019, campaign 0020 and their records. Web
searches of the same day (unverified), from the idea file:

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| Show spending in election years | partly explored (here, press) | campaign 0020; Agência Pública (2026); O Povo (2026) |
| End-of-term fiscal rules moving spending earlier | partly explored | Ferreira (2024, UnB thesis, with Bugarin); Senado Nota Técnica 50/2026 on art. 42 |
| Monthly show payments in January-April, Carnival against other months, eligible against term-limited | new, as far as found | no study found |

What this campaign adds: a monthly profile of the election-year excess,
a Carnival contrast and a re-election contrast on the January-April
term, on the same panel and model as campaign 0020.

## Read before this runs

- **Ferreira (2024)**, UnB doctoral thesis (with Bugarin): spending
  brought forward ahead of end-of-term rules. Gabriel: not asked (four
  steps).
- **Ferraz and Finan (2011)**, "Electoral Accountability and
  Corruption", *AER* 101(4): the re-election contrast. Gabriel: not
  asked.
- **Campaign 0020's report** (`research/campaigns/0020-show-timing/report.md`).

## Steps and why

- **s1** (explore task): `explore/0027_early_gate.py`. The power of the
  January-April term from the non-election years only (k1), with the
  Carnival and other-month blocks reported, and campaign 0020's
  date-alignment measure (k2), also on January-April payments. It fits
  no model and compares no election-year month. Cheapest kill first.
- **s2** (run): dies on k1 or k2; s3 and s4 are then skipped, but the run
  is still a fork point.
- **s3** (explore task): `explore/0027_early_main.py`. Campaign 0020's
  Poisson model on 2016 and 2024 against their neighbour years: the
  four-period model (its `early` term), the Carnival split (`carn`), the
  monthly profile, and the eligible contrast on `early` and `carn`.
- **s4** (run): dies if the realised precision of `early` is too low or
  an estimate is not finite. A fork point.

No data step: `tcepr_shows_panel` is built (run 47147408030, manifest PR
#574). Campaign 0020 ran its scripts on it.

## Kill rules and why

- **s2 k1** `power.mde_share > 0.25` (the brief's): campaign 0020's gate
  formula on January-April counts of 2015, 2017, 2023 and 2025. It is a
  little optimistic (each town sits in both windows); s4 checks the
  realised precision.
- **s2 k2** `k2.share_within_1m < 0.70` (the brief's, as campaign 0020's
  k3): without alignment between the commitment month and the show, the
  month of a payment says little about the month of a show. Campaign
  0020's gate read 72.3% on the same data and the same function, so this
  rule repeats a check that passed; the January-April version is
  reported beside it.
- **s4 k1** `power.mde_share > 0.25` (library rule `power_mde_share`):
  exp(2.8 x se of `early`) - 1, the proportional change, as campaign
  0020's main run computes it.
- **s4 k2** `estimates.finite != true`: the library rule `finite`.

No p-value rule.

## Budget and why

`scripts/budget.py` (2026-12-04) suggests 2 tasks, 2 runs and 10 model
jobs.

- `max_tasks` 2, `max_explore_runs` 2: the four steps.
- `max_pipeline_runs` 0: no data step.
- `max_model_jobs` 10: two tasks at about 3 jobs each, plus one fix round each.
- `end_by` 2026-12-18: 14 days, room for waiting on a free active slot (the campaign starts as draft), forks and a blocked step.

Forks (the brief: `max_forks` 3, `fork_points: all`): the envelope of
campaigns 0020 and 0022.

## New data

None. `tcepr_shows_panel` (`data/contracts/tcepr_shows_panel.md`) is
public TCE-PR data; the scripts read no creditor or artist text.

## What would change the plan

- **Forking paths.** The idea was formed after campaign 0020 saw the
  January-April rise on this half. A rise here repeats what was seen;
  only the confirmation half can test it. The report must say so.
- **Carnival months move.** Carnival Tuesday was in February in 2015-2017
  and 2023-2024, and on 4 March 2025; payments may come the month
  before. The monthly profile shows where the excess is, whatever the
  definition.
- **2018 and 2022** (general elections, no mayor up for a vote) would be
  a placebo for the electoral reading; they are not in this plan. A fork
  may propose it.
- **The first year of a term** is the later neighbour year, as in
  campaign 0020; its fork f3 (two preceding years) is the check.

## Provenance

Decided by the planner under Gabriel's delegation of 2026-12-03 (the brief
w-next of 2026-12-04, and the planner's reply of the same day):

- the question (is the January-April rise a separate pattern: Carnival,
  or spending moved ahead of LRF art. 42), on `tcepr_shows_panel` only;
- the design: the monthly profile by election year against neighbour
  years, Carnival months (February-March) against other early months,
  re-election-eligible against term-limited mayors;
- the gate rules: power of the January-April term (MDE share at most
  0.25) and the date-alignment rule as in campaign 0020 (at least 70%);
  the main run's library rules;
- forks (`max_forks` 3, `fork_points: all`); status `draft` (three
  campaigns are active).

Suggested by the designer (w-next):

- the two readings and what each predicts for the eligible contrast;
- the `carn` term on top of campaign 0020's four-period model, so that
  its coefficient is the contrast; the monthly model with twelve terms;
- 2020 and reais left out (campaign 0020's reais fork was killed on
  power); the Carnival and other-month power blocks and the
  January-April alignment, reported only;
- `referee_not_applicable_ok: [R4, R5]` because the gate makes no
  estimate (the main run's referee should still rate R4);
- the budget from `scripts/budget.py`, `end_by` 2026-12-18.

Seen before this design: campaign 0020's report and run records, with
idea 0019's exploration-half estimates (the `early` term positive in s4
and fork f3, `bunch` not distinguishable from zero, the eligible contrast
on the pre-cutoff term) and its gate (date alignment 72.3%; payments per
year). This campaign exists because of them. No monthly profile, no
Carnival-month count and nothing on the January-April term by
eligibility was seen.

Closest paper: Ferreira (2024). The campaign has four steps, so Gabriel
was not asked whether he has read it (skill, stage 3).

Builds dry-run: none needed (no build; the panel ran in campaign 0020).
