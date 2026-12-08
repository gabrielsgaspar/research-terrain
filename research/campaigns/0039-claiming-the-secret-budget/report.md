# Campaign 0039 report: Claiming the secret budget: do federal deputies name the base towns whose town hall got rapporteur (RP9) money?

What we tested: whether a federal deputy's speeches name a base town more in a year when the town government is paid rapporteur (RP9) money, against the same deputy's other base towns and the same pair in other years, on the exploration half only.
What happened: the gate survived (MDE share 0.2004), and the main run was killed by two rules: the RP9 term was -0.0823 of the base rate (95% interval -0.264 to 0.0992), so its upper bound was below 0.25, and the realised MDE share was 0.259, just above 0.25.
What it means: on the exploration half there is no sign that deputies named base towns more when RP9 money reached the town hall, but the design was only just powered for a quarter of the base rate, and nothing here is a finding.
Decisions for you: 3 decisions, the first being the idea's status, where the agent recommends `dead`.

## Summary

All six steps finished. Step s1 (task, #938, PR #940) built the panel. Step s2 (pipeline run 47975730204, PR #943) built the data and was recorded. Step s3 (task, #942, PR #945) built the gate script. Step s4 (PR #947, run 47981207586) ran the gate and survived: no kill rule was met. Step s5 (task, #949, PR #953) built the main script. Step s6 (PR #956, run 47989412184) ran it and was killed by k1 (realised MDE share 0.25940598140622156 above 0.25) and by k2, the precise-null rule (95% upper bound 0.09915618568573642 of the base rate, below 0.25).

The campaign took 2.8 hours, with no blocks, no fix round and no repair. Nothing here is a finding.

## What ran

From the tick's ledger (`research/campaigns/0039-claiming-the-secret-budget/ledger.md`):

- s1 (task, #938, PR #940): done, merged.
- s2 (pipeline run, PR #943, run 47975730204): done, recorded.
- s3 (task, #942, PR #945): done, merged.
- s4 (explore run, PR #947, run 47981207586): done, survived. Record: `research/explore-runs/0040/47981207586.md`.
- s5 (task, #949, PR #953): done, merged.
- s6 (explore run, PR #956, run 47989412184): done, killed. Record: `research/explore-runs/0040/47989412184.md`.

## Results and their limits

These are exploration-half results. Nothing here is a finding. Sources: the gate record `research/explore-runs/0040/47981207586.md` and the main record `research/explore-runs/0040/47989412184.md`.

Gate (s4):

- Rows D (2020-2023 pair-years with a deputy speech and a known shock): N = 27023, share with RP9 s = 0.3598. Base rate of a mention in 2015-2018 (pre.base) 0.04465. MDE share of the base rate 0.2004 against 0.25 (the idea's projection was 0.201).
- Coverage: 9722 RP9 pair-years (bar 1000) in 1967 towns (bar 300).
- Reported only: 0.212 with the other regressors in R2, 0.1739 for 2019-2023, 0.2299 with the idea's 2003-2010 recipe.

Main run (s6):

- RP9 term (primary): b = -0.00212 (SE used 0.00238), n = 35357 on a base rate of 0.0257. As a share of the base rate: -0.0823, 95% interval -0.264 to 0.0992, against 0.25 worth knowing. The realised MDE share is 0.259.
- Lead (money next year): b = -0.00233 (SE used 0.00217); lag (money last year): b = -0.000785 (SE used 0.00257). RP9 term minus lead = 0.00021; lead share -0.0905, lag share -0.0305.
- Reported only: count form b = -0.0117; per capita b = 0.0213; RP9 to any recipient b = -0.00355; without own payments b = -0.00211; without 2023 b = -0.00122 (n = 30292); linked deputies only b = -0.002 (n = 33353). The secret-against-public row (difference -0.00552, SE 0.0035) is descriptive and not powered.

Limits:

- One half of the municipalities, so nothing here is a finding.
- The interval's upper end (0.0992) is below 0.25, but its lower end (-0.264) is wide and below -0.25. The precise-null rule read only the upper bound.
- The realised MDE share (0.259) is above 0.25, so the design was slightly underpowered for the quarter of the base rate worth knowing. Both k1 and k2 were met; the first says the test could not see 0.25, the second says the estimate rules out a rise of that size. They point the same way for a rise, not for a fall.
- The treatment is the town's, shared by its base deputies (about three per town-year), so the term averages sponsors and non-sponsors (caveat in the main record).

Unexplained differences:

- MDE share of the base rate: 0.2004 in `research/explore-runs/0040/47981207586.md` (gate, 2015-2018 pre-period inputs) against 0.259 in `research/explore-runs/0040/47989412184.md` (main, larger of two clustered SEs on the fitted rows). The definitions differ; neither record states that this explains all of the gap. Unexplained.
- Base rate of a mention: 0.04465 (2015-2018 pre-period, pre.base) in the gate record against 0.0257 (mean of mention on the fitted rows, 2019-2023) in the main record. They cover different years; neither record explains the size of the gap. Unexplained.
- Rows: N = 27023 in the gate's power rows (2020-2023) against n = 35357 in the main record, which fits 2019-2023. The gate record's power_all (2019-2023) also has N = 35357, and the main record's 2019 rows are 8334, which with 27023 makes 35357. Explained by the years used.
- RP9 pair-years: 9722 in the gate record (coverage.rp9_pair_years); the main record's rows with RP9 by year (1945 + 2517 + 2802 + 2458) also sum to 9722. No difference. Rows by year 2020-2023 (7450, 7314, 7194, 5065) are the same in both records.

## Kill rules applied

As the tick applied them to the run records (all outcomes match the Verdict column of the ledger: s4 survived, s6 killed):

- s4: k1 (Power (idea 0040 g1 on the real rows): 2.8 x SD_pre x F x sqrt(deff) / sqrt(N s (1 - s)), with N, s and F measured on the exploration-half 2018-base pair-years 2020-2023 with a deputy speech and a known shock, and the base rate, residual SD and town-year ICC (in deff) from the 2015-2018 speeches of the 2014 bases, divided by the base rate and by the square root of the town-tag ratio, is above 0.25; no 2019-2023 mention read): `power.mde_share > 0.25`, observed 0.2004166221238, not met
- s4: k2 (Coverage (idea 0040 g2, rows): fewer than 1,000 of those pair-years have RP9 paid to the town government in the year): `coverage.rp9_pair_years < 1000`, observed 9722, not met
- s4: k3 (Coverage (idea 0040 g2, towns): fewer than 300 exploration-half towns of those pair-years have RP9 paid to the town government in some year 2020-2023): `coverage.rp9_towns < 300`, observed 1967, not met
- s4: k4 (Some gate number (an MDE, an R², a share) is not a finite number): `estimates.finite != True`, observed True, not met
- s6: k1 (The realised minimum detectable effect of the RP9 term, 2.8 x the larger of the two clustered SEs, is above 25% of the base rate (mean of mention on the fitted rows)): `power.mde_share > 0.25`, observed 0.25940598140622156, met: the step is killed
- s6: k2 (Against the idea (precise null): the 95% upper bound of the RP9 term, as a share of the base rate, is below 0.25): `main.ci_high_share < 0.25`, observed 0.09915618568573642, met: the step is killed
- s6: k3 (Against the idea (talk before money): the lead term (RP9 paid to the town government in t + 1) is at least as large as the RP9 term): `main.rp9_minus_lead <= 0`, observed 0.00021046967392506334, not met
- s6: k4 (Some primary estimate, standard error, p-value or share is not a finite number): `estimates.finite != True`, observed True, not met

s6 k1 and k2 were met; no other rule was.

## Budget used

Budget used: max_explore_runs 2 of 2, max_model_jobs 9 of 24, max_pipeline_runs 1 of 1, max_tasks 3 of 3.

## Stops and blocks

What slowed the campaign down, counted by the tick from the ledger, the
issues, the plan and review comments, the pull requests and the runs. A fix
round is one agent review after the first.

### Blocks

None.

### Task steps with more than one plan or a fix round

None.

One plan and no fix round: s1, s3, s5.

### Run steps that took more than one run

None.

### Repairs

None.

### Time

Wall-clock time from `started` (2026-12-08T02:27:07Z) to the end of the work (`closeout:waiting:1`, 2026-12-08T05:12:28Z): 2.8 hours. The close-out then waited 0.2 hours for another campaign's close-out to merge (one close-out at a time), not counted here.

The three longest gaps between two ledger events:

| Hours | After | Before |
| --- | --- | --- |
| 0.5 | `s1:filed` (2026-12-08T02:33:13Z) | `s1:merged`, `s2:dispatched` (2026-12-08T03:03:15Z) |
| 0.5 | `s5:filed` (2026-12-08T04:13:46Z) | `s5:merged` (2026-12-08T04:43:08Z) |
| 0.4 | `s6:dispatched` (2026-12-08T04:48:52Z) | `closeout:waiting:1`, `s6:verdict` (2026-12-08T05:12:28Z) |

7 shorter gaps left out.

### Stops by cause

Every friction fact above, and the reason the campaign ended, with its cause
and category (`STOP_CAUSES` in `src/terrain/campaigns/closeout.py`).
"Needed you" says whether it waited for Gabriel; hours lost run until it was
unblocked, or until the work ended.

None.

## Checks not run

- Referee R5 was marked Not applicable in the review of step s5 (PR #953).

Every step finished and every kill rule was applied. The only item is the referee row above, marked "Not applicable" in the review named there; the campaign file allows R4 and R5.

## Proposed harness changes (at most three)

### Notes added

None. No row of "Stops by cause" has category agent, spec or design, so the campaign gives no note. No old note was merged or removed. The Scoreboard has one new row for 0039.

### Checks in code proposed

None. The campaign had no block, fix round, retry or repair.

## Suggested next variants (not run)

- A sponsor-level treatment (the deputy's own RP9 request reaching the base town), only for the 2022 budget from the CMO list described in the idea's redesign check. The idea's redesign check found its minimum detectable effect above the 0.25 share limit, so it would need a different design first.
- The count form of mention, which the main run reports only. It was not powered as a primary test, so it would need its own power check first.

These are suggestions and were not run.

## Decisions for Gabriel

The recommendations below are the agent's, not Gabriel's.

1. The idea's status (idea 0040). Options: `promising`, `parked`, `dead`. Recommended by the agent: `dead`. The main run was killed by the precise-null rule: the upper bound of the RP9 term was 0.0992 of the base rate, below 0.25 worth knowing, and the lead term was not larger than the RP9 term in a way that would show talk before money. The realised MDE share (0.259) was just above 0.25, which could argue for `parked`; the agent still prefers `dead` because the point estimate is negative.
2. Whether to register a confirmation-half design for idea 0040. Options: register, do not register. Recommended by the agent: do not register, because the primary term shows no rise of the size worth knowing.
3. Whether to open a follow-up campaign on this idea. Options: open one, do not open one. Recommended by the agent: do not open one now; a sponsor-level treatment is not powered on the available lists.
