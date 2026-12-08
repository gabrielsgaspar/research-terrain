---
id: "0042"
title: "Is allied towns' extra Pix paid in the deputy's own election year? The close-race jump in election-year minus prior-year Pix, cycles B and C (post hoc)"
status: active  # set by the planner on 2026-12-08; decided under Gabriel's delegation of 2026-12-07; post-hoc slot
idea: "0044"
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
  # Gate: coverage, decision 0017 validity, the cycle B timing placebo and its MDE
  - id: s1
    kind: task
    type: explore
    draft: drafts/s1.md
    allowed_paths:
      - explore/0044_brokertime_gate.py
      - tests/test_explore_brokertime_gate.py
    after: []
  - id: s2
    kind: explore_run
    script: 0044_brokertime_gate
    after: [s1]
    kill_rules:
      - id: k1
        says: "Less than 95% of the timing-window Pix reais (January-September of t1 plus t1 - 1) on the cycle B and C rows inside h lie on rows with a population above 0 (set after seeing: records and a count profile show 0 such rows without a population)"
        field: coverage.reais_share
        op: "<"
        value: 0.95
        confirmed: true
      - id: k2
        says: "Decision 0017: the omnibus randomisation p of the estimator fitted to the six predetermined covariates, cycles B and C pooled at h, is below 0.05 (set after seeing: campaign 0037's gate ran this test on these rows, p 0.956)"
        field: validity.omnibus_p
        op: "<"
        value: 0.05
        confirmed: true
      - id: k3
        says: "Timing placebo (decision 0017 lagged outcome): the jump in ln(1 + all individual money, January-September 2020 / population) - ln(1 + all individual money, 2019 / population), cycle B rows at h, is above 0.1115 in absolute value and its randomisation p is below 0.05 (set after seeing: campaign 0013 recorded month-by-month jumps of all money on these rows, record 45036043356)"
        field: placebo.pre_fail
        op: "=="
        value: 1
        confirmed: true
      - id: k4
        says: "Power at the gate (R-POWER with margin): 2.8016 x the municipality-clustered SE of that timing placebo fit (cycle B rows, h = 7.5%, deputy fixed effects) is above 0.178 (0.8 x 0.223) (set after seeing: the idea's pre-check computed it, 0.109)"
        field: power.mde
        op: ">"
        value: 0.178
        confirmed: true
      - id: k5
        says: "Some gate estimate, standard error or p-value is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
  # Main: the timing jump, its realised MDE and its reading
  - id: s3
    kind: task
    type: explore
    draft: drafts/s3.md
    allowed_paths:
      - explore/0044_brokertime_main.py
      - tests/test_explore_brokertime_main.py
    after: [s2]
  - id: s4
    kind: explore_run
    script: 0044_brokertime_main
    after: [s3]
    kill_rules:
      - id: k1
        says: "Power at the main run: the realised MDE, 2.8016 x the municipality-clustered SE of the timing jump (cycles B and C pooled, at h), is above 0.223; the run is inconclusive"
        field: power.mde
        op: ">"
        value: 0.223
        confirmed: true
      - id: k2
        says: "Against the idea: the 95% upper bound of the timing jump (cycles B and C pooled, at h) is below 0.223 (set after seeing: campaign 0013 recorded month-by-month Pix jumps on these rows, records 45036043356 and 45040009981)"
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

# 0042: Is allied towns' extra Pix paid in the deputy's own election year? (post hoc)

## Question

Idea 0044 (`research/ideas/0044-allied-pix-before-the-deputy-runs.md`).
Campaign 0037 found, post hoc, that a town whose mayoralty a federal
deputy's party narrowly won gets more of that deputy's Pix over the 21
months after the election (0.254 log points,
`research/explore-runs/0038/47959494013.md`). If that premium pays the
mayor as the deputy's vote broker, it should come close to the deputy's
own election. The estimand is the jump at the cutoff, cycles B and C
pooled, of `d_time` = ln(1 + Pix of January-September of t1 per
inhabitant) - ln(1 + Pix of January-December of t1 - 1 per inhabitant),
with t1 = 2022 (B) and 2026 (C), h = 7.5%, the linear estimator of idea
0010. The smallest effect worth knowing is 0.223 log points (ln 1.25).

**Post hoc (R-POSTHOC).** The idea was formed after campaign 0037's result
on the same rows and window. Every result of this campaign goes to the
confirmation list only; none is a finding or a test. The idea file says no
timing split of any window had been computed; that is not quite so:
campaign 0013's step s6 and its fork f2 recorded the close-race jump month
by month, for all money and for Pix, in cycles B and C
(`research/explore-runs/0010/45036043356.md`,
`research/explore-runs/0010/45040009981.md`, 2026-11-22). Those are
related numbers on the same rows, so the placebo and "against" rules are
flagged set after seeing below.

**Purpose: validity and a fixed line for a confirmation-half
registration, not a test.**

## Already known

Idea 0044, "Closest work" (searches of 2026-12-08), and the records:

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| Allies get more of the deputy's money, and more of it as Pix | explored on this half (post hoc) | `research/explore-runs/0010/44538371996.md`, `research/explore-runs/0038/47959494013.md` |
| The allied jump by payment month, all money and Pix | explored on this half, descriptive | `research/explore-runs/0010/45036043356.md`, `research/explore-runs/0010/45040009981.md` |
| Election-year minus prior-year Pix as one declared contrast, with a timing placebo and a validity test | new (post hoc) | idea 0044 |
| Transfers to co-partisan mayors bring the deputy votes | published | Baião and Couto (2017), *Opinião Pública* 23(3) |
| Benefits timed to elections when politicians can claim credit | published, other setting | Bueno (2021), *AJPS* |

## Read before this runs

- **Baião and Couto (2017)**, "A eficácia do pork barrel", *Opinião
  Pública* 23(3) (abstract read via Consensus): the amount premium for
  co-partisan mayors before Pix; no timing. Not asked (planner run).
- **Bueno (2021)**, "The Timing of Public Policies", *AJPS* (abstract):
  benefits cluster before elections where credit can be claimed. Not
  asked.
- **Novaes (2017)**, "Disloyal Brokers and Weak Parties", *AJPS*
  (abstract): mayors as deputies' brokers. Not asked.

## Steps and why

- **s1** (explore task): `explore/0044_brokertime_gate.py`. Coverage of
  the timing-window Pix on usable rows, design counts, decision 0017's
  validity test (the estimator on six predetermined covariates, one
  omnibus p, reused from `explore/0038_pixtied_gate.py`), the timing
  placebo on cycle B (all individual money, January-September 2020 against
  2019, before the alliance existed) and its MDE. It fits no outcome of
  the election-year windows. Decision 0008's table is computed and shown,
  as decision 0017 asks, and decides nothing.
- **s2** (run): the gate. Any rule met skips s3 and s4.
- **s3** (explore task): `explore/0044_brokertime_main.py`. The declared
  jump, its realised MDE, its reading, the reported lines (each cycle, 5%
  and 10%, the two terms, all money, non-Pix money, the extensive margin,
  and the April-June lines under a count guard), with one figure.
- **s4** (run): the main run. Its k1 is the idea's main-run power rule,
  its k2 the idea's "against" reading.

Common design (idea 0044, "Design"): exploration half only; cycles B and C
of `amendments_panel`, population above 0; `win` of the deputy's party's
finalist; h = 7.5% read by code from
`research/explore-runs/0010/44484340952.json`, uniform kernel; 5% and 10%
reported; the estimator of `explore/0010_amendments_main.py` (`full_fit`:
local linear, deputy fixed effects, errors clustered by municipality,
randomisation inference re-flipping races, 2,000 draws, seed 20261115).
Window sums come from `amendments_monthly`.

**Cycle C's 2023-2024 money is never read.** It is the outcome window of
idea 0043. Both scripts read `amendments_monthly` cycle C only from
2025-01 to 2026-09 (a filtered scan; a loaded month before 2025-01
raises), cycle B only from 2019-01 to 2022-09, and no `amend_*` column
of the panel. The placebo is therefore cycle B's alone; cycle C has no
placebo here.

Design counts (exploration half, count profile of 2026-12-08 in the
worker's scratchpad; counts only, both sides together, no fit of an
election-year window): rows inside h 3,971 in 806 races (B) and 4,400 in
623 races (C), 8,371 in 1,429 races pooled, as campaign 0037 recorded;
rows inside h without a population 0; every panel key has its monthly
rows. Rows with Pix above 0: B 157 (January-September 2022), 193 (2021),
291 with either; C 241 (2026), 331 (2025), 433 with either. Cycle B
placebo: 303 rows with any money in 2019 or January-September 2020.

## Kill rules and why

Power pre-check (idea 0044): smallest effect worth knowing 0.223 log
points (Gabriel's 25% rule of 2026-11-18,
`research/ideas/0010-amendments-share-of-quota.md`); MDE of the exact
model on the cycle B timing placebo 0.109 (h 5%: 0.128; 10%: 0.097),
margin 0.49. The worker's count profile reproduced the SE (0.0389, 3,971
rows, 806 races). The pooled B and C fit has about twice the rows.

s2 (`on_kill: skip_dependents`):

- **k1** `coverage.reais_share < 0.95`: weighted by reais, as the
  campaign-design skill asks. A guard against a broken read or join; the
  profile shows no row inside h without a population.
- **k2** `validity.omnibus_p < 0.05`: decision 0017, points 2 and 3. A
  valid design is stopped 1 time in 20.
- **k3** `placebo.pre_fail == 1`: decision 0017's lagged-outcome gate,
  with the size the idea states: |jump| above 0.1115 (half of 0.223) and
  randomisation p below 0.05. If allied money was already back-loaded
  inside a year before the alliance existed, the timing contrast is not
  about the alliance.
- **k4** `power.mde > 0.178`: R-POWER with the wave's 0.8 margin, on the
  same rows and model as the idea's pre-check. Expected to pass (0.109).
- **k5** `estimates.finite != true`: the library rule `finite`.

s4 (`on_kill: stop`):

- **k1** `power.mde > 0.223`: the realised MDE of the declared jump; above
  0.223 the run is inconclusive.
- **k2** `contrast.ci_high < 0.223`: the idea's "against" reading. A
  precise null below the smallest effect worth knowing kills the idea.
- **k3** `estimates.finite != true`. The guarded April-June lines are
  outside it: the profile found no cycle B Pix in April-June of 2021 or
  2022 and no cycle C Pix in April-June 2025, so a Pix April-June fit
  would be degenerate (N016).

**R-RULES.** Every threshold is the idea's, set on 2026-12-08 before any
fit of an election-year window in this design. But related numbers on the
same rows exist: campaign 0037's validity test (k2 of s2), the month-by-
month jumps of campaign 0013 (k3 of s2, k2 of s4), the idea's own power
pre-check (k4 of s2), and the population counts (k1 of s2). Those rules
are flagged **set after seeing** in their text, and no step of this
campaign can count as passing a test. Only k1 of s4 reads a number not
seen in any form. No p-value rule other than decision 0017's: k2 of s2
stops a valid design 5% of the time, and k3, which joins a p-value to a
size condition, adds at most 5% more, so under 10% in all.

## Budget and why

`budget.py` (2026-12-08) suggests 2 tasks, 2 runs and 14 model jobs
(2 tasks x 7, the 90th percentile).

- `max_tasks` 2, `max_explore_runs` 2: the four steps.
- `max_pipeline_runs` 0: no data step; both datasets are built.
- `max_model_jobs` 14: as suggested; two tasks with a fix round each.
- `end_by` 2026-12-29: 21 days, as campaigns 0037 and 0041.

Forks: none, by the planner's brief (2026-12-08): a post-hoc line is
useful only as one specification fixed in advance, and the robustness
bandwidths (5% and 10%) are reported by both runs.

## New data

None. `amendments_panel` (`data/manifests/build/amendments_panel.json`)
and `amendments_monthly` (`data/manifests/build/amendments_monthly.json`,
months to 2026-10, last CGU payment month 2026-11) are in the bucket,
built from the same inputs (12,830 and 17,067 panel rows in B and C in
both manifests). Neither holds a personal identifier in the columns read
(the `deputy` key is a TSE candidacy number, used only to join and as a
fixed effect).

## What would change the plan

- **s2 k2 met:** a predetermined covariate jumps at the cutoff; the
  report names it, and nothing about timing can be read from these rows.
- **s2 k3 met:** allied money was already back-loaded within a year
  before the 2020 election; the timing jump is not about the alliance.
- **s2 k4 met:** the placebo SE is far above the pre-check's; the read or
  the join is broken, or the rows differ from the idea's.
- **s4 k1 met:** the timing jump is too noisy to read; the line goes to
  the confirmation list only as a pooled two-half estimate, if at all.
- **s4 k2 met:** allies' extra Pix is not paid mainly in the deputy's
  own election year; the brokerage reading of campaign 0037's premium
  loses its sharpest prediction.
- **s4 survives:** a line for idea 0010's registration (Gabriel's step),
  listing campaign 0037 and this campaign as tried.
- Pix is paid in few months of each year (the profile: no April-June Pix
  in 2021, 2022 or 2025 on these rows; every row with January-September
  2026 Pix has some in April-June). So the timing contrast partly reflects the
  Treasury's payment calendar, which is the same on both sides of the
  cutoff; the jump says whether allied towns are in the election-year
  batch more than in the year-before batch. The extensive-margin line
  shows how much of it is that.

## Provenance

Decided by the planner under Gabriel's delegation of 2026-12-03 (extended
2026-12-05 and 2026-12-07), brief w-brokercamp of 2026-12-08:

- the idea, its estimand (cycles B and C pooled, h = 7.5%, campaign
  0037's estimator), the smallest effect worth knowing (0.223), every kill
  rule of the idea and its threshold (the gate power rule 0.178, the
  placebo size 0.1115 with p 0.05, the validity p 0.05, the main power
  rule 0.223, the "against" rule 0.223, `finite`);
- a gate then a main run; forks none;
- status `active`, set by the planner on 2026-12-08 under Gabriel's
  delegation of 2026-12-07: this campaign takes the single post-hoc slot
  (campaign 0037 is done; no other post-hoc campaign is active). It needs
  no new data, and its validity checks (decision 0017's covariate test and
  the timing placebo) are what a later confirmation-half registration
  needs.

Proposed by the worker (w-brokercamp) within the brief, confirmed by the
planner when it merges this pull request:

- the coverage rule (k1 of s2, 0.95 by reais), as campaign 0037's;
- the "set after seeing" flags, including the campaign 0013 records the
  idea file does not mention;
- the reported lines, with non-Pix money in place of tied money (the
  monthly table has no tied series) and the 30-row guard on the April-June
  lines;
- `max_model_jobs` 14 and `end_by` 2026-12-29; `self_repair: false` (no
  data step).

Design counts read by the worker on 2026-12-08 from the exploration-half
derived files (`profile.py` and `profile2.py` in the worker's scratchpad;
counts and the cycle B placebo SE only, no coefficient printed, no money
by side, no cycle C month before 2025-01 read).

Builds dry-run: none needed (no build).
