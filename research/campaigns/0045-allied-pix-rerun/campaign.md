---
id: "0045"
title: "Do allied towns get more of the deputy's Pix before the mayor's re-run? The close-race jump in January 2023 to September 2024 Pix, cycle B (post hoc)"
status: active  # set by the planner on 2026-12-08; decided under Gabriel's delegation of 2026-12-07; post-hoc slot
idea: "0043"
owner: gabrielsgaspar
created: 2026-12-08
end_by: 2026-12-29
budget:
  max_tasks: 2
  max_explore_runs: 2
  max_pipeline_runs: 0
  max_model_jobs: 14
referee_not_applicable_ok: [R5]
self_repair: false
datasets: []
steps:
  # Gate: coverage of late-window Pix, decision 0017 validity, the lagged outcome and two MDEs
  - id: s1
    kind: task
    type: explore
    draft: drafts/s1.md
    allowed_paths:
      - explore/0043_rerunpix_gate.py
      - tests/test_explore_rerunpix_gate.py
    after: []
  - id: s2
    kind: explore_run
    script: 0043_rerunpix_gate
    after: [s1]
    kill_rules:
      - id: k1
        says: "Coverage: fewer than 150 cycle B rows inside h = 7.5% (win and lose sides pooled) have any Pix from the row's deputy in January 2023 to September 2024"
        field: coverage.rows_late_pix
        op: "<"
        value: 150
        confirmed: true
      - id: k2
        says: "Decision 0017: the omnibus randomisation p of the estimator fitted to the six predetermined covariates, cycle B at h, is below 0.05 (set after seeing: campaign 0037's gate ran this test on rows that include these, p 0.956)"
        field: validity.omnibus_p
        op: "<"
        value: 0.05
        confirmed: true
      - id: k3
        says: "Lagged outcome (decision 0017): the jump in ln(1 + amend_pre_total / population_m), cycle B at h, is above 0.1115 in absolute value and its randomisation p is below 0.05 (set after seeing: campaign 0011's gate read a pre-window money placebo on rows that include cycle B)"
        field: lagged.pre_fail
        op: "=="
        value: 1
        confirmed: true
      - id: k4
        says: "Power at the gate (R-POWER with margin): 2.8016 x the municipality-clustered SE of that lagged-outcome fit (cycle B, h = 7.5%, deputy fixed effects) is above 0.178 (0.8 x 0.223) (set after seeing: the idea's pre-check computed it, 0.134)"
        field: power.mde
        op: ">"
        value: 0.178
        confirmed: true
      - id: k5
        says: "Honest power (wave 9: the larger MDE binds): 2.8016 x the municipality-clustered SE of the same model fitted to ln(1 + Pix of January 2021 to September 2022 / population_m), cycle B at h, is above 0.178 (set after seeing: record 45061701322 gives it on these rows, 0.144)"
        field: power.mde_post_pix
        op: ">"
        value: 0.178
        confirmed: true
      - id: k6
        says: "Some gate estimate, standard error or p-value is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
  # Main: the late-window jump, its realised MDE and its reading
  - id: s3
    kind: task
    type: explore
    draft: drafts/s3.md
    allowed_paths:
      - explore/0043_rerunpix_main.py
      - tests/test_explore_rerunpix_main.py
    after: [s2]
  - id: s4
    kind: explore_run
    script: 0043_rerunpix_main
    after: [s3]
    kill_rules:
      - id: k1
        says: "Power at the main run: the realised MDE, 2.8016 x the municipality-clustered SE of the late-window jump (cycle B, at h), is above 0.223; the run is inconclusive"
        field: power.mde
        op: ">"
        value: 0.223
        confirmed: true
      - id: k2
        says: "Against the idea: the 95% upper bound of the late-window jump (cycle B, at h) is below 0.223 (set after seeing: campaigns 0037 and 0042 read allied Pix jumps of 2021-2022 on these rows, records 47959494013 and 48049798562)"
        field: contrast.ci_high
        op: "<"
        value: 0.223
        confirmed: true
      - id: k3
        says: "Some main-run estimate, standard error or p-value is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: stop
---

# 0045: Do allied towns get more of the deputy's Pix before the mayor's re-run? (post hoc)

## Question

Idea 0043 (`research/ideas/0043-allied-pix-before-the-rerun.md`). Campaign
0037 found, post hoc, that a town whose mayoralty a federal deputy's party
narrowly won in 2020 gets more of that deputy's Pix in the 21 months after
the election (0.254 log points, `research/explore-runs/0038/47959494013.md`).
If deputies use Pix to keep allied mayors in office, the premium should
still be there in the 21 months before the allied mayor's re-run, January
2023 to September 2024: the cohort where the incumbency curse reversed
(`research/papers/budget-power-incumbency.md`). The estimand is the jump at
the cutoff, cycle B, of `y_late` = ln(1 + Pix paid by the row's deputy to
the town, 2023-01 to 2024-09, / `population_m`), h = 7.5%, the linear
estimator of idea 0010. The smallest effect worth knowing is 0.223 log
points (ln 1.25).

**Post hoc (R-POSTHOC).** The idea was formed after campaign 0037's result
on rows that include these (cycle B is half of 0037's sample). Every result
of this campaign goes to the confirmation list only; none is a finding or a
test. No payment of 2023 or 2024 by a row's deputy to a cycle B town has
been fitted or summed by side: `amendments_monthly` stops at 2022-10 for
cycle B, and `amendments_monthly_2024` (built for this idea, run 48028874207)
has been read only for the counts below.

**Purpose: validity and a fixed line for a confirmation-half
registration, not a test.**

## Already known

Idea 0043, "Closest work" (searches of 2026-12-08), and the records:

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| Allies get more of the deputy's money, and more of it as Pix, in 2021-2022 | explored on this half (post hoc) | `research/explore-runs/0010/44538371996.md`, `research/explore-runs/0038/47959494013.md` |
| The 2021-2022 allied Pix by year: no bunching in the deputy's election year 2022 | explored on this half (post hoc) | `research/explore-runs/0044/48049798562.md` (campaign 0042) |
| The allied jump in 2023-2024 money on cycle C rows (the 2024 races) | explored, other rows | `research/explore-runs/0010/45036043356.md`, `research/explore-runs/0010/45040009981.md` |
| The allied Pix jump on cycle B rows in the 21 months before the 2024 re-run | new (post hoc) | idea 0043 |
| More amendments paid to co-partisan mayors' towns | published | Baião and Couto (2017), *Opinião Pública* 23(3) |
| Aligned mayors get more transfers in pre-election years | published, the executive | Brollo and Nannicini (2012), *APSR* 106(4) |

## Read before this runs

- **Baião and Couto (2017)**, "A eficácia do pork barrel", *Opinião
  Pública* 23(3) (abstract): a close-race design on the mayor's party; more
  amendments paid to co-partisan mayors' towns, before Pix. Not asked
  (planner run).
- **Brollo and Nannicini (2012)**, "Tying Your Enemy's Hands in Close
  Races", *APSR* 106(4): aligned mayors get about a third more
  infrastructure transfers in pre-election years. Not asked.
- **Gainza et al. (2021)**, *Regional Studies* (abstract; web, unverified):
  aligned mayors in Brazil benefit especially ahead of elections. Not asked.

## Steps and why

- **s1** (explore task): `explore/0043_rerunpix_gate.py`. Design counts,
  the count of rows with any late-window Pix (k1, both sides pooled),
  decision 0017's validity test (six predetermined covariates, one omnibus
  p, from `explore/0038_pixtied_gate.py`), the lagged outcome
  ln(1 + `amend_pre_total` / `population_m`) with its size-and-p rule (k3)
  and its MDE (k4), and the honest-power MDE from the SE of the same model
  on 2021-2022 Pix (k5). It fits no late-window outcome. Decision 0008's
  table is computed and shown, as decision 0017 asks, and decides nothing.
- **s2** (run): the gate. Any rule met skips s3 and s4.
- **s3** (explore task): `explore/0043_rerunpix_main.py`. The declared
  jump, its realised MDE, its reading, and the reported lines of the idea
  (5% and 10%, all individual money, Pix of budget years 2023-2024 only,
  2023 and January-September 2024 apart, the extensive margin in each, the
  late-minus-early contrast, deputies seen in office in 2023-2024 apart from
  the rest), with one figure.
- **s4** (run): the main run. Its k1 is the idea's main-run power rule,
  its k2 the idea's "against" reading.

Common design (idea 0043, "Design"): exploration half only (national
lists, decision 0011); cycle B of `amendments_panel`, population above 0;
`win` of the deputy's party's 2020 finalist; h = 7.5% read by code from
`research/explore-runs/0010/44484340952.json`, uniform kernel; 5% and 10%
reported; the estimator of `explore/0010_amendments_main.py` (`full_fit`:
local linear, deputy fixed effects, errors clustered by municipality,
randomisation inference re-flipping races, 2,000 draws, seed 20261115),
with one `prepare` call and one draws matrix on the cycle B rows.
Late-window money comes from `amendments_monthly_2024` (`monthly_B`,
months 2023-01 to 2024-10 read); `amend_pre_total` and `amend_post_pix`
from the panel. Cycle A and cycle C are never read.

**Why the year split and the extensive margin.** Campaign 0042 found the
allied Pix of 2021-2022 is not paid in the deputy's own election year
(2022) but before it (its record `research/explore-runs/0044/48049798562.md`:
the election-year minus prior-year jump is negative; its extensive-margin
line too). The planner's brief therefore asks for 2023 and January-September
2024 apart, and for the extensive margin, reported only and not tested:
if the premium sits in 2023 rather than in the re-run year, that is the same
calendar seen again, not targeting of the re-run.

Design counts (exploration half, count profile of 2026-12-08 in the
worker's scratchpad, `profile0043.py`; counts and the lagged-outcome SE
only, both sides together, no coefficient, no late-window money by side):

- Cycle B panel: 12,830 exploration rows, each with its 70 monthly keys in
  `amendments_monthly_2024` (no key missing on either side).
- Inside h with a population: 3,971 rows in 806 races (806 towns), 438
  deputies; no row inside h without a population. The idea's "3,894 rows,
  785 towns" does not match the records: campaigns 0037 and 0042 counted
  3,971 rows in 806 races on these rows (`research/explore-runs/0038/47944482031.md`,
  `research/explore-runs/0044/48036879711.md`), as this profile does. The
  idea's SE (0.0477) is the one the profile finds on 3,971 rows.
- Rows inside h with money above 0 (both sides together): any Pix
  2023-01 to 2024-09, 467 (k1's floor is 150); Pix in 2023, 419; Pix in
  January-September 2024, 137; Pix of budget years 2023-2024, 361; Pix of
  unknown budget year, 0; any individual money in the late window, 578;
  Pix of 2021-01 to 2022-09, 291; both late and early Pix, 167;
  pre-window money (`amend_pre_total`), 303.
- At 5%: 2,725 rows, 552 races, 313 with late Pix; at 10%: 5,263 rows,
  1,062 races, 611 with late Pix.
- Deputies seen in office in 2023-2024 (a payment row of a budget-year 2024
  amendment, which only the 2023-2027 legislature wrote, on any of their
  cycle B exploration rows, months to 2024-10): 156 of 501 deputies; inside
  h, 1,733 rows (147 deputies, 637 races, 282 with late Pix) against 2,238
  rows (291 deputies, 745 races, 185 with late Pix) for the rest. The proxy
  misses re-elected deputies whose 2024 amendments were paid elsewhere or
  after October 2024; it is a reported split, not a test.
- Lagged outcome ln(1 + `amend_pre_total` / `population_m`): SE 0.0477,
  MDE 0.134 at h (3,971 units, 806 races); 5%: 0.153; 10%: 0.119.

Every cell a reported fit needs has rows (note N016). Note N033 (read the
sign of the earlier month-by-month jump on the same rows) has no record to
read here: no derived file held cycle B months after 2022-10 before this
idea's build, and the cycle C record of campaign 0013 is on other rows; it
was not read for this design.

## Kill rules and why

Power pre-check (idea 0043): smallest effect worth knowing 0.223 log
points (Gabriel's 25% rule of 2026-11-18,
`research/ideas/0010-amendments-share-of-quota.md`); MDE of the exact
model on the lagged outcome 0.134 (margin 0.60), and on the recorded
realised SE of 2021-2022 Pix on these rows 0.144 (margin 0.65,
`research/explore-runs/0013/45061701322.md`), the binding number.

s2 (`on_kill: skip_dependents`):

- **k1** `coverage.rows_late_pix < 150`: the idea's coverage floor, a
  count of rows (both sides pooled). The profile found 467.
- **k2** `validity.omnibus_p < 0.05`: decision 0017, points 2 and 3. A
  valid design is stopped 1 time in 20.
- **k3** `lagged.pre_fail == 1`: decision 0017's lagged-outcome gate,
  with the idea's size: |jump| above 0.1115 (half of 0.223) and
  randomisation p below 0.05. If allied towns already got more of the
  deputy's money before the 2020 election, a later premium is not about
  the alliance.
- **k4** `power.mde > 0.178`: R-POWER with the wave's 0.8 margin, on the
  lagged outcome, as the idea states it. Expected to pass (0.134).
- **k5** `power.mde_post_pix > 0.178`: the same margin on the realised SE
  of a real outcome on the same rows (Pix of 2021-01 to 2022-09), the
  idea's binding number (0.144). Wave 9's honest-power rule
  (`research/papers/idea-candidates-2026-12-08b.md`) says the larger of the
  two binds; k4 and k5 together apply that. The gate writes only this
  fit's SE and MDE, never its coefficient.
- **k6** `estimates.finite != true`: the library rule `finite`.

s4 (`on_kill: stop`):

- **k1** `power.mde > 0.223`: the realised MDE of the declared jump; above
  0.223 the run is inconclusive. The late outcome has more rows with Pix
  than the 2021-2022 one (467 against 291 inside h), so its SE may be
  larger than 0.0515; the rule reads the real one (lesson of campaign 0041:
  a stand-in can understate the SE).
- **k2** `contrast.ci_high < 0.223`: the idea's "against" reading. A
  precise null below the smallest effect worth knowing kills the idea.
- **k3** `estimates.finite != true`.

**R-RULES.** Every threshold is the idea's, set on 2026-12-08 before any
late-window payment was in a derived file, except k5 of s2, which applies
the idea's own margin (0.178) to the number the idea calls binding. But
related numbers on the same rows exist: campaign 0037's validity test (k2
of s2), campaign 0011's pre-window money placebo (k3 of s2), the idea's
power pre-check and the 0013 record (k4 and k5 of s2), and the 2021-2022
allied Pix jumps of campaigns 0037 and 0042 (k2 of s4). Those rules are
flagged **set after seeing** in their text, and no step of this campaign
can count as passing a test. The idea flagged only k2 and k3; this file
flags more, as campaign 0042 did. Only k1 of s4 reads a number not seen in
any form; k1 of s2 reads a count the profile saw after its floor was set.
No p-value rule other than decision 0017's: k2 of s2 stops a valid design
5% of the time, and k3, which joins a p-value to a size condition, adds at
most 5% more, so under 10% in all.

## Budget and why

`budget.py` (2026-12-08) suggests 2 tasks, 2 runs and 14 model jobs
(2 tasks x 7, the 90th percentile).

- `max_tasks` 2, `max_explore_runs` 2: the four steps.
- `max_pipeline_runs` 0: no data step; both datasets are built.
- `max_model_jobs` 14: as suggested; two tasks with a fix round each.
- `end_by` 2026-12-29: 21 days, as campaigns 0037 and 0042.

Forks: none, as campaign 0042: a post-hoc line is useful only as one
specification fixed in advance, and the robustness bandwidths (5% and 10%)
are reported by both runs.

## New data

None. `amendments_panel` (`data/manifests/build/amendments_panel.json`)
and `amendments_monthly_2024`
(`data/manifests/build/amendments_monthly_2024.json`, built 2026-12-08 by
run 48028874207: 898,701 rows, the 12,830 cycle B exploration keys times
70 months 2019-01 to 2024-10 plus budget-year rows; last CGU payment month
2026-11) are in the bucket. `amendments_monthly` is not read and not
changed. Neither file holds a personal identifier in the columns read (the
`deputy` key is a TSE candidacy number, used only to join and as a fixed
effect). The catalog entry of `amendments_monthly_2024` is not changed.

## What would change the plan

- **s2 k1 met:** too few rows with late Pix; the outcome cannot carry a
  test on this half.
- **s2 k2 met:** a predetermined covariate jumps at the cutoff; the
  report names it, and nothing about the alliance can be read from these
  rows.
- **s2 k3 met:** allied towns already got more of the deputy's money
  before the 2020 election; a later premium is not about the alliance.
- **s2 k4 or k5 met:** the SE on these rows is far above the pre-check's;
  the read or the join is broken, or the rows differ from the idea's.
- **s4 k1 met:** the late jump is too noisy to read; the line goes to the
  confirmation list only as a pooled two-half estimate, if at all.
- **s4 k2 met:** allies' Pix premium does not reach the run-up to the
  mayor's re-run; Paper 1's link from the deputy's money to the reversal
  loses its sharpest form.
- **s4 survives:** a line for idea 0010's registration (Gabriel's step),
  listing campaigns 0037, 0042 and this one as tried. The year split and
  the budget-year split say whether the premium is carry-over of 2021-2022
  commitments or new money, and whether it sits in 2023 (the same calendar
  campaign 0042 saw) or in the re-run year.

## Provenance

Decided by the planner under Gabriel's delegation of 2026-12-03 (extended
2026-12-05 and 2026-12-07), brief w-allycamp of 2026-12-08:

- the idea, its estimand (cycle B, h = 7.5%, campaign 0037's estimator),
  the smallest effect worth knowing (0.223), every kill rule of the idea
  and its threshold (the coverage floor 150 rows, the validity p 0.05, the
  lagged-outcome size 0.1115 with p 0.05, the gate power rule 0.178, the
  main power rule 0.223, the "against" rule 0.223, `finite`);
- a gate then a main run; the reported lines, including (reported only,
  not tested) the year split, 2023 against January-September 2024, and the
  extensive margin, because campaign 0042 found the allied premium in the
  year before the deputy's election year, not in it;
- no new build (`amendments_monthly_2024` is on main), no catalog edit,
  `amendments_monthly` unchanged;
- status `active`, set by the planner on 2026-12-08 under Gabriel's
  delegation of 2026-12-07: this campaign takes the single post-hoc slot
  (campaign 0042 is done; campaigns 0043 and 0044 are active in regular
  slots).

Proposed by the worker (w-allycamp) within the brief, confirmed by the
planner when it merges this pull request:

- k5 of s2 (the honest-power rule on the realised SE of 2021-2022 Pix, at
  the idea's 0.178), which makes the idea's "the larger binds" a rule;
- the "set after seeing" flags beyond the idea's two (k4 and k5 of s2, k2
  of s4);
- the proxy for deputies in office in 2023-2024 (a budget-year 2024
  payment on any of their exploration rows), since no derived file links a
  2018 deputy to her 2022 candidacy; and the extensive margin by year;
- `max_model_jobs` 14, `end_by` 2026-12-29, forks none (as campaign 0042),
  `self_repair: false` (no data step).

Design counts read by the worker on 2026-12-08 from the exploration-half
derived files (`profile0043.py` in the worker's scratchpad; counts and the
lagged-outcome SE only, no coefficient printed, no money by side, no late-
window sum printed).

Builds dry-run: none needed (no build; `amendments_monthly_2024` met the
real files in run 48028874207).
