# Campaign 0043 report: Does the weather vote? Extreme rain or drought in the year before a municipal election and the mayor's party keeping the town, 2008-2024

What we tested: whether a month of extreme rain or a severe drought between October before and September of a municipal election changes the chance that the mayor's party wins the town again, on the exploration half only.
What happened: the gate survived, and the main run was killed by one rule: the effect was -0.58 points (95% interval -2.88 to 1.71 points), so its larger end (0.0288) is below 0.05.
What it means: on the exploration half the data rule out an effect of 5 points or more, so the idea looks dead, but nothing here is a finding.
Decisions for you: 1 decision, the idea's status, where the agent recommends `dead`.

## Summary

All four steps finished. Step s1 (task, #993, PR #996) built the gate script. Step s2 (PR #999, run 48045835354) ran the gate and survived: no kill rule was met. Step s3 (task, #1000, PR #1004) built the main script. Step s4 (PR #1007, run 48057534355) ran it and was killed by k2 (the larger end of the 95% interval, 0.02880139036079718, is below 0.05). The power rule k1 and the finite rule k3 were not met.

The campaign took 2.3 hours, with no blocks, no fix round and no repair. Nothing here is a finding.

## What ran

From the tick's ledger (`research/campaigns/0043-weather-mayors/ledger.md`):

- s1 (task, #993, PR #996): done, merged.
- s2 (explore run, PR #999, run 48045835354): done, survived. Record: `research/explore-runs/0045/48045835354.md`.
- s3 (task, #1000, PR #1004): done, merged.
- s4 (explore run, PR #1007, run 48057534355): done, killed. Record: `research/explore-runs/0045/48057534355.md`.

## Results and their limits

These are exploration-half results. Nothing here is a finding. Sources: the gate record `research/explore-runs/0045/48045835354.md` and the main record `research/explore-runs/0045/48057534355.md`.

Gate (s2):

- Rows 13336 (bar 12000), of which 3327 have a shock (bar 2500), in 2780 towns. 13341 winner rows before the filters; 5 left out for a null `party_wins_next`.
- Placebo fit (`party_held_mayor_lag`): b -0.006201 (town SE 0.01148, p 0.5892), 13336 rows fitted. `validity.fail` was 0.
- Power: MDE 0.03217 against the bar 0.04 (margin 0.6434 over the smallest effect worth knowing, 0.05).

Main run (s4):

- Effect of a shock: -0.58 percentage points (SE 1.17, p 0.6186), 95% interval -2.88 to 1.71 points, against the 5 points worth knowing. The record's reading is "against".
- Rows 13336, rows with a shock 3327, towns 2780, state x election cells 130, mean of y 0.3245.
- Realised MDE 3.28 points against 5 points (margin 0.6566). The run is therefore not inconclusive on power. With the state-clustered SE (0.92 points, p 0.533, reported only) the MDE is 2.59 points.
- Reported, not tested: extreme rain b -0.001674 (p 0.9161) and drought b -0.01015 (p 0.5245); north-east 0.01316 (p 0.5514) against the rest -0.01339 (p 0.3327), difference 0.02655; by election 2008 -0.02136, 2012 0.01558, 2016 -0.009089, 2020 -0.005029, 2024 -0.005587 (all p above 0.47); three or more extreme months -0.004939 (p 0.7167); number of mayoral candidates -0.01806 (p 0.4902); effective number of candidates -0.001787 (p 0.8954).
- The split by whether the mayor was eligible to run again (`by_eligible`): eligible 0.05868 (p 6.77e-06), not eligible -0.1681 (p 0), difference 0.2268 (SE 0.01825). This is reported only. It is a forking path, not evidence, and it is not a test of the idea.

Limits:

- One half of the municipalities.
- A month above the 99th percentile is not always a disaster, and CHIRPS is coarse, so the estimate is the effect of a physical shock, diluted toward zero (caveat in the main record).
- Relief is political (declarations go more to aligned mayors). The record calls that a mechanism of a positive term, not a threat to the shock's randomness.

Unexplained differences:

- None found. Both `research/explore-runs/0045/48045835354.md` and `research/explore-runs/0045/48057534355.md` give 13336 rows, 3327 rows with a shock and 2780 towns. (Inside the main record, the `by_eligible` fit used 13333 rows against 13336 for the others; that is a difference within one record, not between two.)

## Kill rules applied

As the tick applied them to the run records (all outcomes match the Verdict column of the ledger: s2 survived, s4 killed):

- s2: k1 (coverage, rows): `coverage.rows < 12000`, observed 13336, not met
- s2: k2 (coverage, shocked rows): `coverage.shock_rows < 2500`, observed 3327, not met
- s2: k3 (power at the gate): `power.mde > 0.04`, observed 0.03216991861258062, not met
- s2: k4 (validity, placebo): `validity.fail == 1`, observed 0, not met
- s2: k5 (some gate number is not finite): `estimates.finite != True`, observed True, not met
- s4: k1 (power at the main run): `power.mde > 0.05`, observed 0.032830172147343295, not met
- s4: k2 (against the idea): `main.ci_abs_max < 0.05`, observed 0.02880139036079718, met: the step is killed
- s4: k3 (some primary number is not finite): `estimates.finite != True`, observed True, not met

s4 k2 was met; no other rule was.

## Budget used

Budget used: max_explore_runs 2 of 2, max_model_jobs 6 of 14, max_pipeline_runs 0 of 0, max_tasks 2 of 2.

## Stops and blocks

What slowed the campaign down, counted by the tick from the ledger, the
issues, the plan and review comments, the pull requests and the runs. A fix
round is one agent review after the first.

### Blocks

None.

### Task steps with more than one plan or a fix round

None.

One plan and no fix round: s1, s3.

### Run steps that took more than one run

None.

### Repairs

None.

### Time

Wall-clock time from `started` (2026-12-08T10:21:47Z) to `finished` (2026-12-08T12:37:39Z): 2.3 hours.

The three longest gaps between two ledger events:

| Hours | After | Before |
| --- | --- | --- |
| 0.7 | `s3:filed` (2026-12-08T11:32:27Z) | `s3:merged`, `s4:dispatched` (2026-12-08T12:14:03Z) |
| 0.6 | `s1:filed` (2026-12-08T10:27:40Z) | `s1:merged`, `s2:dispatched` (2026-12-08T11:02:55Z) |
| 0.4 | `s1:merged`, `s2:dispatched` (2026-12-08T11:02:55Z) | `s2:verdict` (2026-12-08T11:26:37Z) |

3 shorter gaps left out.

### Stops by cause

Every friction fact above, and the reason the campaign ended, with its cause
and category (`STOP_CAUSES` in `src/terrain/campaigns/closeout.py`).
"Needed you" says whether it waited for Gabriel; hours lost run until it was
unblocked, or until the work ended.

None.

## Checks not run

- Referee R5 was marked Not applicable in the review of step s1 (PR #996).
- Referee R5 was marked Not applicable in the review of step s3 (PR #1004).

Every step finished and every kill rule was applied. The only items are the referee rows above, marked "Not applicable" in the reviews named there.

## Proposed harness changes (at most three)

### Notes added

None. "Stops by cause" is "None.", so no agent, spec or design stop gives a note. The Scoreboard has one new row for 0043.

### Checks in code proposed

None. The campaign had no block, fix round, retry or repair.

## Suggested next variants (not run)

- A variant that asks about mayors who could not run again, where the reported-only split shows a large gap (0.2268). It would need its rules set before reading, and the split is a forking path here, so it would be a new idea and not a result of this one.

These are suggestions and were not run.

## Decisions for Gabriel

The recommendations below are the agent's, not Gabriel's.

1. The idea's status (idea 0045). Options: `promising`, `parked`, `dead`. Recommended by the agent: `dead`. The 95% interval of the effect (-2.88 to 1.71 points) lies inside -5 to 5 points, so the against-the-idea rule was met, and the run was well powered (realised MDE 3.28 points). `parked` is defensible only if you want to look at the eligibility split as a new idea. `promising` is not supported: the effect is close to zero.
