---
id: "0022"
title: "Brokers on the ballot: do health-service-claim candidacies ('Zé da Ambulância') fall after a SAMU 192 ambulance is based in town?"
status: active
idea: "0021"
owner: gabrielsgaspar
created: 2026-12-03
end_by: 2026-12-17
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
      - explore/0021_brokers_gate.py
      - tests/test_explore_brokers_gate.py
    after: []
  - id: s2
    kind: explore_run
    script: 0021_brokers_gate
    after: [s1]
    kill_rules:
      - id: k1
        says: "Fewer than 1,000 exploration-half candidacies (councillor and mayor) with a health-service-claim ballot name in some cycle 2008-2024"
        field: k1.min_health_2008_2024
        op: "<"
        value: 1000
        confirmed: true
      - id: k3
        says: "The SAMU panel covers less than 80% of exploration-half town-years 2005-2024"
        field: k3.coverage_share
        op: "<"
        value: 0.80
        confirmed: true
      - id: k4
        says: "Fewer than 300 exploration-half towns get their first SAMU unit in 2012-2023 (towns with a unit by December 2011 left out)"
        field: k4.towns_first_2012_2023
        op: "<"
        value: 300
        confirmed: true
    on_kill: skip_dependents
  - id: s3
    kind: task
    type: explore
    draft: drafts/s3.md
    allowed_paths:
      - explore/0021_brokers_main.py
      - tests/test_explore_brokers_main.py
    after: [s2]
  - id: s4
    kind: explore_run
    script: 0021_brokers_main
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

# 0022: Brokers on the ballot

## Question

Many council candidates put a service they personally deliver into their
ballot name: "Zé da Ambulância", "Maria do Posto", "João do Transporte".
When the state starts to deliver that service to everyone, does the market
for such brokers shrink? Specifically: after the first SAMU 192 ambulance
is based in a town, do fewer of its council candidacies make a health-service
claim in their ballot name, and do those that do get a smaller share of the
vote? Other-service claims (transport, water) in the same town are the
within-town control. Idea 0021 (`research/ideas/0021-brokers-on-the-ballot.md`)
declares the measure, the treatment, the comparison and the signs before
any outcome is read. Exploration half only (decisions 0001 and 0011; the
idea is national).

Why economists would care: it tests whether universal public provision
crowds out clientelist brokers, on the supply side (who runs, and with
what claim) as well as on votes, nationally and over six cycles.

## Already known

Repository scan (`.claude/skills/campaign-design/scripts/novelty_scan.py`
on ballot name, nome de urna, ambulance, ambulância, SAMU, broker,
clientelism, NM_URNA; 2026-12-03): no record measures ballot names or uses
SAMU. Web searches of the same day (unverified), from the idea file:

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| Ballot names as signals (titles, occupations) | explored | Boas (2014, *Journal of Politics in Latin America*) |
| Ballot names of councillors, read by hand | partly explored | Morosini and Amaral (UFU, *Revista GTLex*): 194 councillors in 12 Minas Gerais towns, descriptive |
| Councillors as brokers | partly explored | Minas Gerais councillor surveys; Novaes (2018, AJPS) on mayors as brokers |
| Public provision crowds out clientelism | explored (other service) | Bobonis, Gertler, Gonzalez-Navarro and Nichter (2022, AER), cisterns |
| SAMU 192 rollout as a treatment | explored (health outcomes) | FGV thesis on SAMU-192 and mortality (Callaway and Sant'Anna DiD) |
| Service-broker ballot names, nationally, against SAMU arrival | new, as far as found | no study found |

What this campaign adds: a national, rule-based measure of service-broker
candidacies from ballot names, 2000-2024, and a staggered test of
crowd-out by a universal service, with a placebo service in the same town.

## Read before this runs

- **Bobonis, Gertler, Gonzalez-Navarro and Nichter (2022)**,
  "Vulnerability and Clientelism", *AER* 112(11). The closest mechanism
  (cisterns cut requests to politicians). Gabriel: not asked (four steps).
- **Boas (2014)**, "Pastor Paulo vs. Doctor Carlos: Professional Titles as
  Voting Heuristics in Brazil", *Journal of Politics in Latin America*
  6(2). Ballot names as signals. Gabriel: not asked.
- **Cengiz, Dube, Lindner and Zipperer (2019)**, "The Effect of Minimum
  Wages on Low-Wage Jobs", *QJE* 134(3). The stacked DiD the main run
  uses. Gabriel: not asked.

## Steps and why

- **s1** (explore task): `explore/0021_brokers_gate.py`. Counts and
  design numbers only: health-service-claim candidacies per cycle (k1),
  SAMU panel coverage of town-years (k3), and towns first treated
  2012-2023 (k4). It also reports health claims without "do Posto", other
  and all-service claims, the counts by office and word, and the cohort
  sizes with and without the 2012 cohort. It never crosses names with
  treatment and reads no votes. Cheapest kill first.
- **s2** (run): dies on any of k1, k3, k4; then s3 and s4 are skipped
  (`skip_dependents`), but the run is still a fork point (decision 0015).
- **s3** (explore task): `explore/0021_brokers_main.py`. Town x cycle
  council outcomes 2004-2024: the share of candidacies with a health claim,
  with an other-service claim, their difference (the triple difference),
  and the same three as vote shares. Stacked DiD (one stack per election
  cohort 2016, 2020, 2024; clean controls only), town and cycle fixed
  effects within stack, errors clustered by town; an event study on the
  difference and on the health share; the ATT on the difference without
  the 2012 cohort as a check.
- **s4** (run): dies if the realised precision is too low or an estimate
  is not finite. A fork point.

No data step: `datasus_cnes_st` (four acquires, manifest PRs #603, #604,
#606, #607) and `samu_panel` (run 47204553886, manifest PR #639) were
built by owner pull requests (#596, #636) before this campaign, so
`self_repair` does not apply. The name rule is `terrain.servicenames`,
fixed in owner PR #640 before any name was read.

## Kill rules and why

- **s2 k1** `k1.min_health_2008_2024 < 1000` (the planner's): with fewer
  than 1,000 health claims in a cycle, a share outcome per town-cycle is
  mostly zeros and the design cannot see a fall. Councillor and mayoral
  candidacies together, rule-based measure. If it fires, the gate also
  reports the all-service count (`k1.min_service_2008_2024`), and the
  planner decides whether a service-wide question is worth a fork.
- **s2 k3** `k3.coverage_share < 0.80` (the planner's): a town-year is
  covered when the state's December CNES file lists at least one
  establishment of any type in the town (`in_cnes`). Without coverage, "no
  type-42 unit" is not informative. Nationally the build lists 111,343 of
  111,420 town-years (manifest notes).
- **s2 k4** `k4.towns_first_2012_2023 < 300` (the planner's, option A
  below): exploration-half towns with no unit by December 2011 whose
  first unit is in December 2012-2023, the towns that can be treated
  within the data. Nationally, 486 towns had a unit in December 2011 and
  2,318 in December 2023 (build notes).
- **s4 k1** `power.mde_share > 0.25`: the library rule
  `power_mde_share`: 2.8 x the clustered standard error of the ATT on the
  difference, over the baseline health-claim share of treated towns one
  cycle before treatment. It reads no estimate.
- **s4 k2** `estimates.finite != true`: the library rule `finite`.

No p-value rule, so no rule stops a valid design by chance. The
pre-trend coefficients (event times -12 and -8) are reported in the
summary for the referee, not used as a kill rule.

## Budget and why

`scripts/budget.py` (2026-12-03) suggests 2 tasks, 2 runs and 10 model
jobs, the brief's "about 10".

- `max_tasks` 2, `max_explore_runs` 2: the four steps.
- `max_pipeline_runs` 0: no data step.
- `max_model_jobs` 10: two tasks at about 3 jobs each, plus one fix round
  each.
- `end_by` 2026-12-17 (the brief): 14 days, room for waiting on a free
  active slot, forks and a blocked step.

Forks (the brief: `max_forks` 3): the envelope of campaign 0020, the
skill's defaults scaled to about 3/5.

## New data

None inside the campaign. `datasus_cnes_st` (`data/contracts/datasus_cnes_st.md`)
and `samu_panel` (`data/contracts/samu_panel.md`) are public DATASUS
establishment files with no personal identifier. Ballot names are public
TSE data; no script writes a name, only counts.

The decision 0018 labelling stage (at most 15,000 exploration-half ballot
names, k2: macro-F1 at least 0.80, kappa at least 0.70) is an owner step
outside this campaign, only after s2 survives and the planner says go.

## What would change the plan

- **Neighbours.** A base also serves nearby towns; SAMU regions are not in
  the file. Towns served from a neighbour's base sit among the controls,
  which biases the estimate towards zero.
- **Registration wave.** SAMU vehicles entered CNES in a wave around 2012.
  Option A drops towns with a unit by December 2011; the 2012 cohort may
  still date registration rather than arrival, hence the check without it.
- **Names are a choice.** A broker may drop the word and keep the trade:
  the outcome is the public claim, not the practice.
- **"do Posto"** may be a petrol station; the gate reports the health
  count without it, and a fork may use it.

## Provenance

Decided by the planner under Gabriel's delegation of 2026-12-03 (the brief
for this campaign and the planner's answers to the designer of the same
day):

- the measure (stage 1 rule-based on `nm_urna_candidato`, health against
  other services; stage 2 labels only after the gate, at most 15,000
  names);
- the treatment from CNES type 42 and the data (`datasus_cnes_st`,
  `samu_panel`, `tse_candidates`, `tse_results`, `municipalities`);
- the comparison: staggered DiD with a heterogeneity-robust estimator and
  a triple difference against other-service names, errors by town;
- k1 (fewer than 1,000 health claims in a cycle 2008-2024; all-service
  count reported if it fires), k3 (coverage below 80%), the main run's
  rules from the library (`power_mde_share` at 0.25, `finite`);
- option A for treatment timing: the treatment is the first December from
  2012 on with a type-42 unit; towns with a unit by December 2011 are left
  out of the event study; k4 (fewer than 300 exploration-half towns first
  treated 2012-2023);
- the budget (about 10 model jobs), `end_by` 2026-12-17, `max_forks` 3.

Suggested by the designer (w-brokers):

- the word lists of `terrain.servicenames` beyond the brief's words, and
  the "do Posto" sensitivity count;
- the coverage definition (`in_cnes`) and the timing (a unit by the
  December before the October vote treats that cycle);
- the stacked DiD (Cengiz et al. 2019) as the heterogeneity-robust
  estimator, the cohorts 2016, 2020, 2024 and the window of three cycles
  before to one after; the check without the 2012 cohort;
- councillors only in the main run (mayoral names are counted in the gate
  only); the MDE formula; the fork envelope copied from campaign 0020;
  `referee_not_applicable_ok: [R4, R5]` because the gate makes no
  estimate (the main run's referee should still rate R4).

Seen before this design: the `samu_panel` build notes (national counts of
towns and units per year) and DATASUS files of a few states read while
writing the acquire (codes and counts only). No ballot name was counted
or read, and no outcome of the idea was seen.

Closest paper: Bobonis et al. (2022). The campaign has four steps, so
Gabriel was not asked whether he has read it (skill, stage 3).

Builds dry-run: the CNES acquire was dry-run by the planner from the
designer's worktree (15 files); all builds ran on GitHub runners.
