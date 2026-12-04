---
id: "0019"
title: "Landowners in office: do mayors who own rural land collect less rural land tax? Close races 2012-2020, gate first"
status: active
idea: "0017"
owner: gabrielsgaspar
created: 2026-12-03
end_by: 2026-12-17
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
  max_new_datasets: 2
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
  # The gate: counts, validity by the estimator itself, the lagged placebo and power; no outcome
  - id: s1
    kind: task
    type: explore
    draft: drafts/s1.md
    allowed_paths:
      - explore/0017_landowner_gate.py
      - tests/test_explore_landowner_gate.py
    after: []
  - id: s2
    kind: explore_run
    script: 0017_landowner_gate
    after: [s1]
    kill_rules:
      - id: k1
        says: "Fewer than 600 exploration-half races of 2012-2020 with exactly one rural finalist inside h = 0.135"
        field: counts.races_h
        op: "<"
        value: 600
        confirmed: true
      - id: k2
        says: "The minimum detectable effect on log ITR per hectare (80% power, 5% two-sided, stand-in outcome) is above 0.15"
        field: power.mde
        op: ">"
        value: 0.15
        confirmed: true
      - id: k3
        says: "The omnibus randomisation p of the design's own model on the seven predetermined covariates is below 0.05"
        field: balance.omnibus_p
        op: "<"
        value: 0.05
        confirmed: true
      - id: k4
        says: "The jump in log ITR per hectare of year e-1 is larger than 0.15 in absolute value and its randomisation p is below 0.05"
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
  # The main run: H1, H2, the per-capita check, the Northeast cut, the CMS measure, robustness
  - id: s3
    kind: task
    type: explore
    draft: drafts/s3.md
    allowed_paths:
      - explore/0017_landowner_main.py
      - tests/test_explore_landowner_main.py
    after: [s2]
  - id: s4
    kind: explore_run
    script: 0017_landowner_main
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

# 0019: Landowners in office: do mayors who own rural land collect less rural land tax?

## Question

A mayor who owns rural land pays the rural land tax (ITR) like any farmer. If policy follows
the policymaker's own interest, a landholding mayor makes the town collect less ITR: the town
does not sign the agreement (Lei 11.250/2005) under which it collects the tax itself and keeps
100% instead of 50%, or it collects less once it has signed. In close mayoral races of 2012,
2016 and 2020 where exactly one of the two finalists holds rural land or cattle, does the town
where the landholder narrowly won collect less ITR per hectare of farmland over the term (H1),
and is it less likely to sign the agreement (H2)? Idea 0017 (`research/ideas/0017-landowner-mayors.md`),
with the design fixed before any outcome was read, under decision 0017
(`research/decisions/0017-rd-validity.md`). Exploration half only (decision 0011).

## Already known

From the idea file's novelty check (re-run 2026-12-03: repository scan, Zotero notes, web
searches). Web finds are unverified unless noted.

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| Ruralist mayors and ITR revenue, 2009-2016, the 1,178 towns that took over the ITR in 2009, difference-in-differences | partly explored: no effect for Brazil; -13.6% in the Northeast | Caldeira, Moreira and Silva (2023), *Revista Brasileira de Ciência Política* 42, doi 10.1590/0103-3352.2023.42.272008 (full text read on SciELO, 2026-12-03) |
| ITR decentralisation raises collection | explored (no politics) | (web, unverified) Caldeira, Ehrl and Moreira (2023), *EJPE* 78; IPEA DiD 2006-2010 (up to +8.8%) |
| Politicians' own land and land use, close races | related | (web, unverified) Katovich and Moffette; CPI WP 004 (2021) |
| Close local races and property tax effort | related design (urban tax) | (web, unverified) Christensen et al., "The Politics of Property Taxation" |
| Repository | nothing on ITR or candidate assets before idea 0017 | `novelty_scan.py`, 2026-12-03 |

What this campaign adds: a close-race design over every town and three cycles, revenue per
hectare of farmland, and the agreement as an outcome.

## Read before this runs

- **Caldeira, Moreira and Silva (2023)**, "Clientelismo e descentralização do imposto sobre
  terras rurais no Brasil", *Revista Brasileira de Ciência Política* 42,
  https://doi.org/10.1590/0103-3352.2023.42.272008 (closest; read in full by Claude Code on
  2026-12-03). Gabriel: not asked (every decision was delegated to the planner on 2026-12-03).
- **Klašnja and Titiunik (2017)**, "The Incumbency Curse", *APSR* 111(1), 129-148,
  https://doi.org/10.1017/S0003055416000575 (the bandwidth's source; web, unverified). Gabriel:
  not asked.

## Steps and why

- **s1** (explore task): the gate script `explore/0017_landowner_gate.py`. It reads no column
  measured after the election (its `READ_COLUMNS` and `COVARIATE_COLUMNS` are listed in the
  draft). It holds the model and the re-flips s3 reuses.
- **s2** (gate run): races inside h, validity by the design's own model (decision 0017), the
  lagged-outcome placebo and the minimum detectable effect from a stand-in outcome read before
  the term. Any rule met kills the step and skips s3 and s4; a fork may then try a variant.
- **s3** (explore task): the main script `explore/0017_landowner_main.py`: H1, H2, the
  per-capita check, the Northeast cut, the CMS measure, the robustness list, the 2008 line and
  two figures, with the gate's design. It waits for s2, so no code is written for a design the
  gate kills.
- **s4** (main run): the only step that reads outcomes after the election.

## Kill rules and why

s2 (`on_kill: skip_dependents`):

- **k1** `counts.races_h < 600`: races with exactly one rural finalist inside h = 0.135, 2012,
  2016 and 2020 pooled. Feasibility from the build manifest (run 47230520439, counts only):
  3,486 exploration-half races of 2012-2020 have exactly one rural finalist (1,192, 1,143 and
  1,151). In the incumbency panel 45% of races are within 10% (campaign 0012's gate: 6,060 of
  13,345), so about 1,570 or more are expected inside 13.5%.
- **k2** `power.mde > 0.15`: the minimum detectable effect on log ITR per hectare, 80% power,
  5% two-sided, from the stand-in (log ITR per hectare of e-3 to e, with e-5 as the control, the
  same form as H1). 0.15 sits between the IPEA decentralisation effect (about 9%) and Caldeira,
  Moreira and Silva's Northeast estimate (-13.6%): a design that cannot detect 0.15 cannot
  detect the effects the literature reports.
- **k3** `balance.omnibus_p < 0.05` (decision 0017, points 2 and 3): the rural finalist's
  gender, age, higher education, eligibility and party incumbency, and the town's log population
  and log farm area. A p-value rule: it kills a valid design 1 time in 20.
- **k4** `placebo.fail == 1` (decision 0017, point 3): the jump in log ITR per hectare of year
  e-1 is larger than 0.15 in absolute value **and** its randomisation p is below 0.05. The size
  is the effect k2 asks the design to detect. A valid design meets it less than 1 time in 20.
- **k5** `estimates.finite != true`.

s4 (`on_kill: skip_dependents`): `estimates.finite != true` (`finite` in the kill-rule
library). The library's power rules (`power_mde_sd`, `power_mde_share`) are not added: power is
gated at s2 against a published effect in the outcome's own units (log points), and a share of
a log outcome's mean has no meaning.

## Budget and why

- `max_tasks` 2: exactly the two task steps.
- `max_explore_runs` 2: exactly the two run steps.
- `max_pipeline_runs` 0: the data were built by owner pull requests (#589, #595, #632, #644,
  #650, #656).
- `max_model_jobs` 10: two tasks at about 5 jobs each.
- `end_by` 2026-12-17: 14 days.

Forks (decision 0015): 3 forks at most, fork points on every gate run (`fork_points: all`; here
s2, since s4 has only the finite rule), the default types, 3 per point, 2 new datasets, 4 steps
per fork, 1 question fork. The forks' budget is the default scaled to 3 forks: 6 tasks, 4 explore
runs, 4 pipeline runs, 27 model jobs.

When a budget runs out, nothing new starts and the tick files the close-out.

## New data

None in this campaign. Inputs, all built by owner pull requests before it:
`landowner_mayor_panel` (run 47230520439, `data/manifests/build/landowner_mayor_panel.json`) and
`mayor_incumbency_panel` (`data/manifests/build/mayor_incumbency_panel.json`).

## What would change the plan

- **The measure.** Stage 1 is rule-based (keywords or asset type 14). A landholder missed by
  the rule sits among the "non-rural" finalists and biases H1 towards zero. Model labels (stage
  2, decision 0018, at most 15,000 texts) are an owner step outside this campaign, only with the
  planner's go, killed if macro-F1 is below 0.80 or two-pass kappa below 0.70 (idea 0017, k4).
- **2022 is unknown.** The source never published October 2022, so the 2020 term mean uses
  2021, 2023 and 2024 (the contract says why).
- **The outcome is revenue, not effort.** ITR is self-declared by owners at their own land
  values; a town that signs the agreement can audit them. Revenue mixes the town's effort and
  the owners' declarations.
- **The borrowed bandwidth.** h = 0.135 comes from the incumbency literature, not from these
  races; the main run reports 0.10 and 0.20 as well.

## Provenance

Every design choice below was decided by the planner under Gabriel's delegation of 2026-12-03
(brief w-land and the planner's answers in that session); Gabriel was not asked.

- The idea, its prediction, the one heterogeneity cut (Northeast) and the measure: idea 0017.
- The sample (2012, 2016, 2020; 2008 and 2024 descriptive), h = 0.135 with a triangular kernel,
  the farm-area denominator (Censo 2017) with the per-capita check, the CMS rule as the declared
  alternative.
- Kill rules k1 (600 races), k2 (MDE 0.15, against IPEA's ~9% and CMS's -13.6%), k3 (omnibus p
  0.05), finite rules from the kill-rule library, and the main run's "standard rules from the
  library": stated by the planner, so `confirmed: true`.
- Budget (`max_model_jobs` about 10, `end_by` 2026-12-17) and forks (`max_forks` 3,
  `fork_points: all`): stated by the planner. The other fork numbers are the skill's defaults,
  scaled to 3 forks.
- `status: active`: set by the planner on 2026-12-04 with Gabriel's permission, after campaigns
  0018 and 0020 closed (the tick's close-out bug was fixed in #728).
- The data rules found by the first real builds: `AJUSTE FUNDEB` counts as ITR, and 2022 is an
  unknown year (the planner's decision B); recorded in the idea file and the contract.

Suggested by Claude Code (worker w-land) and confirmed by the planner on 2026-12-03, decided by
the planner under Gabriel's delegation of 2026-12-03:

- **k4** (the lagged-outcome placebo, size 0.15): decision 0017 point 3 asks for a gate on
  lagged outcomes with a size stated in the campaign; 0.15 is k2's effect size. Hence
  `confirmed: true`.
- **The seven balance covariates** (the rural finalist's `fin_female`, `fin_age`,
  `fin_higher_ed`, `finalist_eligible`, `party_held_mayor_lag`, from `mayor_incumbency_panel`
  joined on the party; the town's log population and log farm area).
- **The power stand-in** (log ITR per hectare of e-3 to e, with e-5 as the control) and the
  control in H1 (log ITR per hectare of e-1, one coefficient per election).
- **H2's sample** (towns at risk, no control); the Northeast cut as election × Northeast cells
  with two `win` groups; the seed 20261203; the robustness list (h 0.10 and 0.20, no control);
  2008 estimated alone, 2024 not estimated (no term yet).
- `on_kill: skip_dependents` on both runs, so a fork can carry the plan on after a kill.

Probe: not recommended separately; the campaign is probe-sized (four steps, no new data) and its
gate is the probe.

Builds dry-run: `landowner_mayor_panel` met the real files in six runs on 2026-12-03 instead of
a local dry run (the planner's decision: GCS reads from the local machine time out). Runs
47208329364, 47210365545 and 47218688726 stopped before any upload; each stop was fixed in an
owner PR (#644, #650, #656). Run 47221319953 succeeded with 49 of 5,600 Tesouro names unmatched
(0.9%, under the 1% limit); the 49 were reviewed against IBGE's municipality list and added as
name variants (#668 after that run, #672 after run 47228581658). Run 47230520439, the input of
this campaign: no name unmatched, 5,570 towns with an ITR series, 133 files read, one early copy
of 2023-03 left out.

Not looked at: no ITR amount and no outcome. Only counts from the build manifests and the
probes' labels, months and shapes (idea 0017, Provenance).
