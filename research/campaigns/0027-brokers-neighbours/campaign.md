---
id: "0027"
title: "Brokers on the ballot, follow-up: do health-claim candidacies fall after a SAMU base, once towns served from next door are dropped, in shares and in counts?"
status: active           # set by the planner on 2026-12-04 in campaign 0026's slot
idea: "0026"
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
      - explore/0026_brokers_nbr_gate.py
      - tests/test_explore_brokers_nbr_gate.py
    after: []
  - id: s2
    kind: explore_run
    script: 0026_brokers_nbr_gate
    after: [s1]
    kill_rules:
      - id: k1
        says: "Fewer than 300 exploration-half towns first treated 2012-2023 are left after towns that border a town with an earlier SAMU unit are dropped"
        field: k1.towns_treated_clean
        op: "<"
        value: 300
        confirmed: true
      - id: k2
        says: "The minimum detectable effect at 80% power (5%, two-sided) is above 25% of the outcome's baseline mean"
        field: power.mde_share
        op: ">"
        value: 0.25
        confirmed: true
      - id: k3
        says: "The placebo coefficient of the main specification (false treatment at e = -4, pre-period cycles only, with the treated trend) is larger in absolute value than the minimum detectable effect and its p is below 0.05"
        field: placebo.fail
        op: "=="
        value: 1
        confirmed: true
      - id: k4
        says: "Some estimate, standard error or p-value is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
  - id: s3
    kind: task
    type: explore
    draft: drafts/s3.md
    allowed_paths:
      - explore/0026_brokers_nbr_main.py
      - tests/test_explore_brokers_nbr_main.py
    after: [s2]
  - id: s4
    kind: explore_run
    script: 0026_brokers_nbr_main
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

# 0027: Brokers on the ballot, follow-up: without towns served from next door

## Question

Campaign 0022 asked whether council candidacies that claim a health
service in their ballot name ("Zé da Ambulância") fall after the first
SAMU 192 ambulance is based in town. On the exploration half, the
health-claim share rose instead, and with a trend for the treated towns
the change was near zero: the treated towns were already on a different
path (`research/campaigns/0022-brokers-on-the-ballot/report.md`). The
report named two limits of the design: towns served from a neighbour's
base sat among the controls, and a share cannot tell fewer brokers from
more other candidates.

This campaign asks the same question with both limits fixed. Towns that
border a town with an earlier SAMU unit are dropped. The count of
health-claim candidacies is a second outcome (Poisson). The main
specification is the triple difference against other-service claims with
a linear trend for the treated towns. Idea 0026
(`research/ideas/0026-brokers-neighbours.md`) declares the drop, the
outcomes and the signs before any outcome of this design is read.
Exploration half only (decisions 0001 and 0011).

Why economists would care: whether universal public provision crowds out
clientelist brokers, with the two objections a referee would raise first
to campaign 0022 answered in the design.

## Already known

Repository scan (`.claude/skills/campaign-design/scripts/novelty_scan.py`
on SAMU, neighbour, contiguity, spillover, ballot name, ambulância,
broker; 2026-12-04): only idea 0021, campaign 0022 and their scripts and
records. Web searches of the same day (unverified), from the idea file:

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| Service-broker ballot names against SAMU arrival | partly explored (here) | campaign 0022 |
| SAMU 192 staggered rollout and health | explored (health outcomes) | FGV thesis on SAMU-192 and population health (staggered DiD; patients move to other towns' hospitals) |
| SAMU regional coverage | explored (descriptive) | *Ciência & Saúde Coletiva* 2022, 27(7), 2921-2934 |
| Neighbour-clean SAMU treatment and broker candidacies, shares and counts | new, as far as found | no study found |

What this campaign adds: campaign 0022's test without neighbour
contamination, with a count outcome, and with the pre-trend checked at a
gate before any post-treatment outcome is read.

## Read before this runs

- **Bobonis, Gertler, Gonzalez-Navarro and Nichter (2022)**,
  "Vulnerability and Clientelism", *AER* 112(11). The closest mechanism.
  Gabriel: not asked (four steps).
- **Cengiz, Dube, Lindner and Zipperer (2019)**, *QJE* 134(3). The stacked
  DiD. Gabriel: not asked.
- **Campaign 0022's report** (`research/campaigns/0022-brokers-on-the-ballot/report.md`).

## Steps and why

- **s1** (explore task): `explore/0026_brokers_nbr_gate.py`. Applies the
  neighbour drop and counts the treated towns left (k1). Fits the main
  specification on pre-period cycles only (e = -12, -8, -4), with a false
  treatment at e = -4 and the treated trend: the placebo (k3) and its
  power (k2). It reads no outcome at or after a treated town's own first
  vote after its unit. Cheapest kill first.
- **s2** (run): dies on any of k1-k4; s3 and s4 are then skipped, but the
  run is still a fork point.
- **s3** (explore task): `explore/0026_brokers_nbr_main.py`. Stacked DiD
  2004-2024 on the kept towns: the ATT on `diff` (health minus other
  share) with the treated trend (main), the separate shares, the Poisson
  counts (health, other, and their triple difference in a long frame),
  and the ATT without the 2012 cohort.
- **s4** (run): dies if the realised precision is too low or an estimate
  is not finite. A fork point.

No data step: `municipal_neighbours` was built by owner pull request #775
(run 47381728623, manifest pull request #777) before this campaign, so
`self_repair` does not apply.

## Kill rules and why

- **s2 k1** `k1.towns_treated_clean < 300` (the brief's): campaign 0022's
  k4 at the same level, after the drop. Before the drop, 943
  exploration-half towns were first treated 2012-2023 (campaign 0022,
  s2).
- **s2 k2** `power.mde_share > 0.25` (library rule `power_mde_share`):
  2.8 x the clustered se of the placebo coefficient on `diff`, over the
  baseline health-claim share of kept treated towns at e = -4. It uses
  the pre-period as a stand-in for the post-period precision (as campaign
  0023's gate did); s4 checks the realised precision.
- **s2 k3** `placebo.fail == 1` (the brief's, decision 0017 point 3
  style): the placebo coefficient is larger in absolute value than the
  minimum detectable effect (2.8 x its se) **and** its p is below 0.05.
  Since |coef| > 2.8 se already means p below about 0.005, it stops a
  valid design about 1 time in 200; it is lenient by design. It reads only
  pre-period cycles.
- **s2 k4** `estimates.finite != true`: the library rule `finite`.
- **s4 k1** `power.mde_share > 0.25`, **s4 k2** `estimates.finite != true`:
  the library rules, as in campaign 0022's s4.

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

None inside the campaign. `municipal_neighbours`
(`data/contracts/municipal_neighbours.md`) is built from the public IBGE
2024 boundaries; it holds municipality codes only. Ballot names are
public TSE data; no script writes a name, only counts.

## What would change the plan

- **Too few treated towns left.** SAMU bases spread from regional
  centres, so many later towns border an earlier one. If k1 fires, the
  gate's counts by cohort say how many; a sample fork can only run once
  `min_clusters` is confirmed.
- **Only the first ring.** A base may serve towns two borders away.
- **Registration wave.** SAMU vehicles entered CNES in a wave around
  2012; the check without the 2012 cohort stays.
- **Names are a choice.** The outcome is the public claim, not the practice.

## Provenance

Decided by the planner under Gabriel's delegation of 2026-12-03 (the brief
w-next of 2026-12-04, and the planner's reply of the same day):

- the follow-up's two fixes: drop towns that border a town with a SAMU
  base before their own first unit, with the neighbour list built from
  `ibge_boundaries_2024` in code with tests; the count outcome by Poisson
  (`terrain.poisson.fepois`);
- the main specification: the triple difference with other-service claims
  and the treated-group trend;
- the gate rules: power (MDE share at most 0.25, library rule), the
  pre-trend placebo (decision 0017 point 3 style: the pre-period
  coefficient larger than the MDE with p below 0.05 kills), at least 300
  treated towns after the drop; the main run's library rules;
- forks (`max_forks` 3, `fork_points: all`); status `draft` (three
  campaigns are active); no local dry run of the build (the planner's
  reply: the runner build uploads only after its checks pass).

Suggested by the designer (w-next):

- contiguity within 0.0001 degrees (shared edge or corner) rather than a
  coverage radius, since the CNES files give no base coordinates;
- the drop rules: a treated town goes when a neighbour's unit is in a
  strictly earlier December; a control leaves a stack when a neighbour
  has a unit by the December before the window's last vote;
- the placebo at e = -4 on pre-period cycles with the treated trend, and
  its se as the gate's power stand-in;
- the long-frame Poisson triple difference; no votes and no event study
  in the main run (fewer outcomes than campaign 0022);
- `finite` as gate k4, since the gate fits a model; `referee_not_applicable_ok:
  [R5]` because both runs make estimates;
- the budget from `scripts/budget.py`, `end_by` 2026-12-18.

Seen before this design: campaign 0022's report and run records,
including idea 0021's exploration-half estimates (the share rose after
the unit; negative pre-period coefficients; near zero with the trend).
This campaign exists because of them. The `municipal_neighbours` build
notes (5,571 municipalities, 33,020 directed pairs, 2 with no neighbour,
median 6). No count of towns after the drop and no outcome of this design
was seen.

Closest paper: Bobonis et al. (2022). The campaign has four steps, so
Gabriel was not asked whether he has read it (skill, stage 3).

Builds dry-run: none locally. `municipal_neighbours` ran on a GitHub
runner (run 47381728623) and passed its checks.
