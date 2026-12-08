# Campaign 0040 report: Money for mayors who can run: do federal deputies pay their base towns more in the municipal election year when the mayor is eligible for re-election?

What we tested: whether a federal deputy is more likely to pay a base town in the municipal election year (2020, 2024) when the town's mayor is eligible for re-election, against the same pair in other years of the mayor's term and the same deputy's other base towns, on the exploration half only.
What happened: the gate survived (11652 treated pair-years in 2686 towns, MDE share 0.131), and the main run was killed by one rule: the election-year term was -0.0526 of the base rate (95% interval -0.132 to 0.0265), so its upper bound was below 0.25.
What it means: on the exploration half there is no sign that deputies tilt election-year payments toward towns whose mayor can run, and the design was well powered (MDE share 0.113), but nothing here is a finding.
Decisions for you: 2 decisions, the first being the idea's status, where the agent recommends `dead`.

## Summary

All four steps finished. Step s1 (task, #951, PR #954) built the gate script. Step s2 (PR #958, run 47992443349) ran the gate and survived: no kill rule was met. Step s3 (task, #962, PR #966) built the main script. Step s4 (PR #973, run 48011014992) ran it and was killed by k3 (95% upper bound of the D term 0.026458560513920083 of the base rate, below 0.25). The placebo rule k2 and the power rule k1 were not met.

The campaign took 3.4 hours, with no blocks and no repair. Step s3 needed 3 fix rounds. Nothing here is a finding.

## What ran

From the tick's ledger (`research/campaigns/0040-mayors-who-can-run/ledger.md`):

- s1 (task, #951, PR #954): done, merged.
- s2 (explore run, PR #958, run 47992443349): done, survived. Record: `research/explore-runs/0042/47992443349.md`.
- s3 (task, #962, PR #966): done, merged.
- s4 (explore run, PR #973, run 48011014992): done, killed. Record: `research/explore-runs/0042/48011014992.md`.

## Results and their limits

These are exploration-half results. Nothing here is a finding. Sources: the gate record `research/explore-runs/0042/47992443349.md` and the main record `research/explore-runs/0042/48011014992.md`.

Gate (s2):

- Treated pair-years 11652 (bar 5000) in 2686 towns (bar 800). Fit rows 68778, towns 2774, deputies 933, pair-term cells 34389, rows with P = 1: 12831.
- Base rate of any payment 0.1966; MDE share of the base rate 0.131 (inflated by 1.75), against the bar 0.2.

Main run (s4):

- D term (eligible mayor x municipal election year): b = -0.0103 (SE used 0.00793), p 0.192, on 68778 rows and a base rate of 0.197. As a share of the base rate: -0.0526, 95% interval -0.132 to 0.0265, against 0.25 worth knowing. The realised MDE share is 0.113.
- Placebo (eligible mayor x first year of the term, one-sided): b = -0.00615 (SE used 0.00777), p 0.429, share -0.0313; fail 0. A negative term is reported, not a kill.
- Reported only, descriptive and not tests: by election, D 2020 b = -0.00134 (p 0.892) and D 2024 b = -0.0172 (p 0.136); Pix and tied money in 2017-2022: D Pix b = 0.000627 (p 0.907), D tied b = -0.00635 (p 0.491), Pix minus tied b = 0.00698 (p 0.514); reais per inhabitant D b = -0.0702 (p 0.93); general-election years: D b = -0.0103 (p 0.192), P b = -0.0329 (p 0.0112), G b = -0.0267 (p 0.0369).

Limits:

- One half of the municipalities, so nothing here is a finding.
- The interval's upper end (0.0265) is below 0.25, so the rise of the size worth knowing is ruled out on this half. Its lower end (-0.132) is above -0.25.
- The P and G terms in the general-election years are negative with p below 0.05. They are reported only, no rule reads them, and they were not corrected for the many terms looked at.
- The estimate is an equilibrium flow. A first-term mayor may ask for more in the election year, so it cannot say whose initiative the money is (caveat in the main record).
- The co-partisan split is declared in the idea and was not run (main record).

Unexplained differences:

- MDE share of the base rate: 0.131 in `research/explore-runs/0042/47992443349.md` (gate, with the 1.75 inflation on the SE) against 0.113 in `research/explore-runs/0042/48011014992.md` (main, 2.8 x the larger of two clustered SEs, realised). The definitions differ; neither record states that this explains all of the gap. Unexplained.
- Fit rows 68778, towns 2774, deputies 933, cells 34389 and rows with P = 1: 12831 are the same in both records. Treated pair-years: 11652 in the gate record, and 11652 rows with D = 1 in the main record (6513 + 5139 by year in both). No difference.

## Kill rules applied

As the tick applied them to the run records (all outcomes match the Verdict column of the ledger: s2 survived, s4 killed):

- s2: k1 (Coverage, rows): `coverage.d_pair_years < 5000`, observed 11652, not met
- s2: k2 (Coverage, towns): `coverage.d_towns < 800`, observed 2686, not met
- s2: k3 (Power at the gate): `power.mde_share > 0.2`, observed 0.13104303235499662, not met
- s2: k4 (Some gate number is not finite): `estimates.finite != True`, observed True, not met
- s4: k1 (Power at the main run): `power.mde_share > 0.25`, observed 0.1129753039699474, not met
- s4: k2 (Placebo, one-sided): `placebo.fail == 1`, observed 0, not met
- s4: k3 (Against the idea): `main.ci_high_share < 0.25`, observed 0.026458560513920083, met: the step is killed
- s4: k4 (Some primary estimate is not finite): `estimates.finite != True`, observed True, not met

s4 k3 was met; no other rule was.

## Budget used

Budget used: max_explore_runs 2 of 2, max_model_jobs 12 of 12, max_pipeline_runs 0 of 0, max_tasks 2 of 2.

## Stops and blocks

What slowed the campaign down, counted by the tick from the ledger, the
issues, the plan and review comments, the pull requests and the runs. A fix
round is one agent review after the first.

### Blocks

None.

### Task steps with more than one plan or a fix round

| Step | Plans posted | Fix rounds | Model jobs |
| --- | --- | --- | --- |
| s3 | 1 | 3 | 9 |

One plan and no fix round: s1.

### Run steps that took more than one run

None.

### Repairs

None.

### Time

Wall-clock time from `started` (2026-12-08T04:25:36Z) to `finished` (2026-12-08T07:51:27Z): 3.4 hours.

The three longest gaps between two ledger events:

| Hours | After | Before |
| --- | --- | --- |
| 1.7 | `s3:filed` (2026-12-08T05:47:56Z) | `s3:merged`, `s4:dispatched` (2026-12-08T07:29:05Z) |
| 0.6 | `s1:filed` (2026-12-08T04:31:33Z) | `s1:merged` (2026-12-08T05:06:43Z) |
| 0.5 | `s2:dispatched` (2026-12-08T05:12:29Z) | `s2:verdict` (2026-12-08T05:42:11Z) |

4 shorter gaps left out.

### Stops by cause

Every friction fact above, and the reason the campaign ended, with its cause
and category (`STOP_CAUSES` in `src/terrain/campaigns/closeout.py`).
"Needed you" says whether it waited for Gabriel; hours lost run until it was
unblocked, or until the work ended.

| Step | Fact | Cause | Category | Needed you | Posted | Hours lost |
| --- | --- | --- | --- | --- | --- | --- |
| s3 | fix round | a fix round: the first build or review did not pass: 3 fix round(s) | agent | no | - | - |

## Checks not run

- Referee R4 was marked Not applicable in the review of step s1 (PR #954).
- Referee R5 was marked Not applicable in the review of step s1 (PR #954).
- Referee R5 was marked Not applicable in the review of step s3 (PR #966).

Every step finished and every kill rule was applied. The only items are the referee rows above, marked "Not applicable" in the reviews named there; the campaign file allows R4 and R5.

## Proposed harness changes (at most three)

### Notes added

- [N032] (builder) For a task that adds a main-run script, list every item the issue and the referee rows ask of it before the first commit and test each, because s3 needed 3 fix rounds. From: campaign 0040, s3 had 3 fix rounds. Added 2026-12-08.

It answers the s3 row of "Stops by cause" (category agent). No old note was merged or removed. The Scoreboard has one new row for 0040.

### Checks in code proposed

None. The only friction fact is the s3 fix rounds, and the reasons are not in the records this task reads.

## Suggested next variants (not run)

- The co-partisan split, which the idea declares and the main run did not run. It needs the deputy's party, which `deputy_base_panel` does not hold, so it would need a build first and its own power check.
- The general-election years (the deputy's own race), where the P and G terms are negative with p below 0.05. They are reported only and were not set as tests, so a follow-up would have to set its rules before reading them again.

These are suggestions and were not run.

## Decisions for Gabriel

The recommendations below are the agent's, not Gabriel's.

1. The idea's status (idea 0042). Options: `promising`, `parked`, `dead`. Recommended by the agent: `dead`. The main run was killed by the precise-null rule: the upper bound of the D term was 0.0265 of the base rate, below 0.25 worth knowing, and the run was well powered (MDE share 0.113). `parked` is defensible because the 2024 term (p 0.136) and the general-election P and G terms are not null, but those are reported only.
2. Whether to open a follow-up for the co-partisan split. Options: open one, do not open one. Recommended by the agent: do not open one, because the main term rules out a rise of the size worth knowing and the split would need a new build and a new power check first.
