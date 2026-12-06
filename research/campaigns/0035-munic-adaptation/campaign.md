---
id: "0035"
title: "Do towns adopt disaster-prevention tools after extreme rain? MUNIC instruments 2013-2025 against CHIRPS shocks (rules set after seeing; never for registration)"
status: draft            # the planner activates it once the munic_risk_panel record (#858) has merged and a slot is free
idea: "0036"
owner: gabrielsgaspar
created: 2026-12-06
end_by: 2026-12-27
budget:
  max_tasks: 2
  max_explore_runs: 2
  max_pipeline_runs: 0
  max_model_jobs: 10
referee_not_applicable_ok: [R5]
self_repair: false
datasets: []
steps:
  - id: s1
    kind: task
    type: explore
    draft: drafts/s1.md
    allowed_paths:
      - explore/0036_munic_gate.py
      - tests/test_explore_munic_gate.py
    after: []
  - id: s2
    kind: explore_run
    script: 0036_munic_gate
    after: [s1]
    kill_rules:
      - id: k1
        says: "Power: the MDE of exposed on any_new, 2.8 x 0.5 x sqrt(1 + 2 r) / sqrt(sum over the three pairs of n p (1 - p)), is above 5 percentage points; treatment-side counts only (set after seeing)"
        field: power.mde_pp
        op: ">"
        value: 5
        confirmed: true
      - id: k2
        says: "Coverage: under 90% of exploration-half towns have any_new and exposed both known in some one of the three edition pairs (set after seeing)"
        field: coverage.min_share
        op: "<"
        value: 0.90
        confirmed: true
      - id: k4
        says: "Some gate number (an MDE, a correlation, a share) is not a finite number"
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
      - explore/0036_munic_main.py
      - tests/test_explore_munic_main.py
    after: [s2]
  - id: s4
    kind: explore_run
    script: 0036_munic_main
    after: [s3]
    kill_rules:
      - id: k3
        says: "Main: the pooled effect of exposed on any_new (LPM, earlier held count as control, state-by-pair FE, clustered by town) has a 95% upper bound below 5 percentage points (set after seeing)"
        field: main.ci_high_pp
        op: "<"
        value: 5
        confirmed: true
      - id: k5
        says: "Some main-run estimate, standard error or p-value is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
---

# 0035: Do towns adopt disaster-prevention tools after extreme rain?

## Question

After a month of extreme rain, do Brazilian municipalities adopt
disaster-risk instruments they did not have before: risk maps, early
warning, contingency plans, a risk-reduction plan, a civil-defence unit?
The instruments are the towns' own answers to IBGE's MUNIC survey in the
four editions with a risk module (2013, 2017, 2020, 2025), so the outcome
is official and needs no label (R-OFFICIAL). The shock is a month above
the town's own 1981-2010 99th percentile of CHIRPS rain between two
editions. The campaign runs idea 0036
(`research/ideas/0036-munic-adaptation-after-rain.md`) on the exploration
half: a gate that reads only treatment-side counts, then the main run.

**Not post hoc (R-POSTHOC), but every rule is "set after seeing"
(R-RULES).** No record of this repository has estimated instrument
adoption after rain. But during the source check (PR #840) the designer
read the four national MUNIC files, both halves, and saw a related
outcome: towns that report a disaster in the survey hold some planning
instrument more often (idea 0036, "R-POSTHOC", lists exactly what was
read). So every kill rule and threshold below (k1-k3, the 5 pp effect
worth knowing) is flagged "set after seeing": **no step of this campaign
can count as passing a test**, and the confirmation half is not clean for
this question. **This campaign may never lead to a registration** (idea
0036, "Consequence 2"; only Gabriel can decide otherwise).

## Already known

Repository scan (`novelty_scan.py` MUNIC, "disaster risk", "civil
defence", adaptation, 2026-12-06): idea 0036 itself; idea 0020 (parked:
adaptation in mayors' platforms, its platform classifier failed, macro-F1
0.689, no outcome read by exposure); idea 0018 (parked: blame for the 2024
Rio Grande do Sul floods at the polling place); idea 0030 (exploring:
where cities grow after extreme rain, a land-use outcome); idea 0035
(proposed: federal deputies and their base towns after extreme rain).
None reads MUNIC instruments.

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| MUNIC instruments after recorded disasters | partly explored outside | Ten Cate (2026, Frontiers in Political Science): MUNIC 2013-2023, three instruments, recorded hydrological disasters x capacity; little effect of exposure alone (unverified) |
| Edition-pair panel of 24 instruments against a town-specific CHIRPS threshold | new, as far as found | idea 0036, "Closest work" (searched 2026-12-06) |
| Learning after floods, size of the response | explored elsewhere | Gallagher (2014, AEJ: Applied): flood insurance take-up up about 9% the year after a flood; Magontier (2020, SSRN): US mitigation after storms only with local news coverage (unverified) |

## Read before this runs

- **Ten Cate (2026)**, "Triggering local climate adaptation: municipal
  capacity and disaster response in Brazil", Frontiers in Political
  Science (unverified): the closest paper. Not asked (planner run).
- **Gallagher (2014)**, "Learning about an infrequent event: evidence from
  flood insurance take-up in the United States", AEJ: Applied 6(3): the
  size of a learning response, behind the 5 pp bar. Not asked.
- **Healy and Malhotra (2009)**, "Myopic voters and natural disaster
  policy", APSR: voters reward relief, not preparedness. Not asked.
- **Magontier (2020)**, "Does media coverage affect governments'
  preparation for natural disasters?", SSRN (unverified). Not asked.

## Steps and why

- **s1** (explore task): `explore/0036_munic_gate.py`. On the exploration
  half, per edition pair (2013-2017, 2017-2020, 2020-2025): towns, towns
  with `any_new` known (`items_valid` > 0, which is the build's rule for a
  non-null `any_new`) and `exposed` known, towns exposed; the within-town
  correlation r of `exposed` across the pairs; the MDE of idea 0036's k1
  formula; the coverage share of k2. It reads no outcome column: not
  `any_new`, `n_new`, `n_lost`, `held_prev` or `held_now`, and not the
  items file. Cheapest kill first: if the shocks are too rare or too
  persistent across windows for a 5 pp effect to be seen, nothing else
  runs.
- **s2** (run): dies on k1, k2 or k4; s3 and s4 are then skipped.
- **s3** (explore task): `explore/0036_munic_main.py`. The estimate of
  idea 0036 ("Design", "Estimate"): linear probability of `any_new` on
  `exposed`, the earlier edition's held count (`held_prev`) as a control,
  state-by-pair fixed effects, errors clustered by town. Reported only:
  `n_new` as the outcome, intensity (`max_ratio`, `months_above_p99`) in
  place of `exposed`, a town fixed-effect version, and the descriptive
  splits by an election in the window and by whether the mayor in office
  could run again (`mayor_incumbency_panel`, `finalist_eligible` of the
  winner).
- **s4** (run): dies when the 95% upper bound is below 5 pp (a precise
  null against the smallest effect worth knowing) or a number is not
  finite.

No data step: `munic_risk` (acquire run 47645395793, record #846, merged)
and `munic_risk_panel` (build run 47673825804, record PR #858) are done
outside this campaign. Activate it only after #858 merges: s1's script
reads `data/manifests/build/munic_risk_panel.json`.

## Kill rules and why

Power pre-check (idea 0036, "Power"): smallest effect worth knowing,
**5 percentage points** on `any_new` (Gallagher 2014's learning response
of about 9%; under 5 pp leaves the capacity picture as it is). MDE at 80%
power, 5% two-sided (2.8 x SE), from non-outcome inputs: 4.3 pp at a
design effect of 1.5 (idea 0036).

Check against the build's manifest notes (PR #858, national counts of
towns exposed, treatment-side only; no outcome count is in the notes):
exposed shares 28.8%, 13.1% and 46.4% of 5,570 towns per pair (the idea
projected 28.6%, 14.8% and 47.0%); towns with no item known at both
editions 2, 106 and 107. Scaled to the 2,783 exploration-half towns, k1's
formula gives 3.5 pp at r = 0, 4.3 pp at r = 0.25 and 5.0 pp at r = 0.5:
**k1 passes only if r is below about 0.49.** r has not been computed (it
needs per-town exposure). Coverage on the same counts is about 98%.

- **s2 k1** `power.mde_pp > 5`: R-POWER applied at the gate with the real
  exploration-half counts and r, both treatment-side (idea 0036, k1). r is
  floored at 0 in the formula (stricter; the raw r is reported).
- **s2 k2** `coverage.min_share < 0.90`: idea 0036, k2. The share of
  exploration-half towns (the list, so a town missing from a pair counts
  as not known) with `any_new` and `exposed` both known, the smallest of
  the three pairs. Towns, not money: every town is one row of the
  analysis, so rows and towns weigh the same.
- **s2 k4** and **s4 k5**: the library rule `finite`. At the gate it also
  guards k1: a non-finite MDE would otherwise pass `>`.
- **s4 k3** `main.ci_high_pp < 5`: idea 0036, k3. A precise null against
  the smallest effect worth knowing. The interval is b ± 1.959964 x the
  town-clustered SE, in percentage points.

**R-RULES.** Every rule and the 5 pp bar are flagged "set after seeing"
(see "Question"); no step can count as passing a test. No number these
rules read has been computed. The build's manifest notes (treatment-side
and missingness counts only) were read for the check above. No p-value
rule.

## Budget and why

`budget.py` (2026-12-06) suggests 2 tasks, 2 runs and 10 model jobs.

- `max_tasks` 2, `max_explore_runs` 2: the four steps.
- `max_pipeline_runs` 0: no data step.
- `max_model_jobs` 10: two tasks at about 3 jobs each, plus a fix round
  each.
- `end_by` 2026-12-27: 21 days, room to wait for a free active slot (the
  campaign starts as draft).

Forks: none, by the planner's brief (2026-12-06): a vetted single test;
the idea's two fork variants (`n_new` and `max_ratio`) are reported in s3
instead.

## New data

None. `munic_risk_panel` (`data/contracts/munic_risk_panel.md`) is built
from public IBGE MUNIC files and CHIRPS (public domain); it holds survey
answers about the municipality's own instruments, no personal
identifiers. `mayor_incumbency_panel` as built (run 44766227487); s3
reads only `election`, `cd_ibge`, `win` and `finalist_eligible`, never a
`*_next` column or an identifier.

## What would change the plan

- **k1 met:** exposure is too persistent across windows (r above about
  0.49) or too rare for a 5 pp effect. The report should say the design
  cannot see 5 pp on this half, not that towns do not respond; a design
  with intensity (`max_ratio`) as the treatment would need its own
  campaign.
- **k3 met (precise null):** counts against the idea, as Ten Cate (2026)
  found with recorded disasters; the idea goes to `dead` or `parked`.
- **A positive effect:** still not a finding. The rules were set after
  seeing a related outcome on both halves, so it cannot go to the
  confirmation list unless Gabriel decides otherwise; the report should
  say what an outside sample (another survey, another country) would need.
- **The town fixed-effect version differs in sign:** the pooled estimate
  rests on comparing towns with different rain climates; say so.

## Provenance

Decided by the planner under Gabriel's delegation of 2026-12-03, extended
2026-12-05 (briefs w-munic and w-municcamp, 2026-12-06):

- the question, the outcome, the windows, the estimate, the 5 pp bar and
  kill rules k1-k3, all as fixed in idea 0036 by its designer (w-munic)
  and flagged there "set after seeing";
- the flag copied here on every rule, and "never for registration";
- no forks; status `draft` (the planner activates it once #858 has
  merged and a slot is free).

Suggested by the designer (w-municcamp), within the brief:

- the library rule `finite` at both runs (k4, k5), and ids k4 and k5 so
  k1-k3 keep the idea's numbers;
- `any_new` known read as `items_valid` > 0 (the build's null rule), so
  the gate never opens the outcome column;
- r = the mean of the three pairwise correlations of `exposed`, floored at
  0 in k1's formula (stricter); the constant 2.8 exactly as k1 says;
- the coverage denominator is the exploration list, not the towns in the
  file (stricter);
- reported only at the gate: the same MDE within state-by-pair cells
  (closer to the fixed-effect estimate) and the cells with no variation
  in `exposed` (note N016);
- in s3, the normal 95% interval, the election and mayor splits as
  interactions, and the idea's fork variants reported, not run as forks;
- `end_by` 21 days.

Builds dry-run: none needed. `munic_risk_panel` met the real files in run
47673825804 (record PR #858).
