# Campaign 0044 report: Do towns rebuild after extreme rain? Spending on public safety, urban works, housing, sanitation and transport in the shock year, 2019-2024

What we tested: whether a town that has a month of extreme rain spends more, in the same calendar year, on public safety, urban works, housing, sanitation and transport, on the exploration half only.
What happened: the gate survived, and the main run was killed by one rule: the shock-year term b was -0.0225 (95% interval -0.0546 to 0.00966), inside the band of -0.0953 to 0.0953.
What it means: on the exploration half the data rule out a response of 10% or more, so the idea looks dead, but nothing here is a finding.
Decisions for you: 2 decisions, the idea's status (the agent recommends `dead`) and whether to open a follow-up on declared disasters.

## Summary

All four steps finished. Step s1 (task, #994, PR #997) built the gate script. Step s2 (PR #1003, run 48053554656) ran the gate and survived: no kill rule was met. Step s3 (task, #1006, PR #1008) built the main script. Step s4 (PR #1022, run 48074363475) ran it and was killed by k2 (the 95% interval of b lies inside the band). The power rule k1 and the finite rule k3 were not met.

The campaign took 3.8 hours, with no blocks and no repair. Steps s1 and s3 each had one fix round. Nothing here is a finding.

## What ran

From the tick's ledger (`research/campaigns/0044-rebuilding-after-rain/ledger.md`):

- s1 (task, #994, PR #997): done, merged.
- s2 (explore run, PR #1003, run 48053554656): done, survived. Record: `research/explore-runs/0046/48053554656.md`.
- s3 (task, #1006, PR #1008): done, merged.
- s4 (explore run, PR #1022, run 48074363475): done, killed. Record: `research/explore-runs/0046/48074363475.md`.

## Results and their limits

These are exploration-half results. Nothing here is a finding. Sources: the gate record `research/explore-runs/0046/48053554656.md` and the main record `research/explore-runs/0046/48074363475.md`.

Gate (s2):

- Rows 16649 (bar 14000), of which 2301 have a shock (bar 1500), in 2781 towns. 49 rows were left out as not declared.
- Placebo fit (the shock of t+3 in place of ext_t, 2013-2018): b 0.0003267 (town SE 0.02023, p 0.9871), 16285 rows, 2780 towns. `placebo.validity_fail` was 0.
- Power: MDE 0.06684 against the bar 0.0762 (0.0953 is the smallest effect worth knowing).

Main run (s4):

- b (the `ext_t` term) -0.0225; 95% interval -0.0546 to 0.00966; town SE 0.0164, p 0.171; state SE 0.014, p 0.122. The record's reading is "against".
- Rows 16649, 2301 with a shock, 2781 towns, mean level 857 reais per inhabitant.
- Realised MDE 0.0459 against 0.0953 (margin 0.482). The run is therefore not inconclusive on power.
- Reported, not tested: cumulative (b + b_lag) -0.0451 (p 0.0924); function 06 -0.0244 (p 0.295); function 15 -0.0356 (p 0.0865); function 16 -0.0192 (p 0.47); function 17 -0.0241 (p 0.476); function 26 0.0235 (p 0.471); share of total spending -0.000361 (p 0.756); ln(1 + total per inhabitant) -0.0135 (p 0.0292); dry year -0.00119 (p 0.927); ext_t x election year -0.0422 (p 0.264). These are forking paths, not evidence. The one with p below 0.05, ln total spending, points down, not up.

Limits:

- One half of the municipalities.
- A month above the town's own 99th percentile is not always a disaster, so b is biased toward zero, as the main record says. The null is for the satellite shock, not for declared disasters.
- Rule timing: s2's k4 was "set after seeing" (the idea's pre-check computed it), and k1 and k2 of s2 were set knowing treatment-side counts only. The rule that ended the campaign, s4's k2, was set before any 2019-2024 spending was contrasted with rain.

Unexplained differences:

- Between the two records: none found. Both `research/explore-runs/0046/48053554656.md` and `research/explore-runs/0046/48074363475.md` give 16649 rows, 2301 rows with a shock and 2781 towns, and the main record's `checks.gate_rows_gap` is 0.
- Inside the gate record `research/explore-runs/0046/48053554656.md`, the Reporting table lists 2306 shocked town-years, while `coverage.shocked_rows` is 2301. The record does not say why they differ. Both are listed here with their path; the kill rule reads 2301.
- Inside the main record `research/explore-runs/0046/48074363475.md`, the share and total-spending lines use 16647 rows against 16649 for the others. This is within one record, not between two.

## Kill rules applied

As the tick applied them to the run records (all outcomes match the Verdict column of the ledger: s2 survived, s4 killed):

- s2: k1 (coverage, rows): `coverage.rows < 14000`, observed 16649, not met
- s2: k2 (coverage, shocked rows): `coverage.shocked_rows < 1500`, observed 2301, not met
- s2: k3 (validity, placebo): `placebo.validity_fail == 1`, observed 0, not met
- s2: k4 (power at the gate): `power.mde > 0.0762`, observed 0.06683547901770369, not met
- s2: k5 (some gate number is not finite): `estimates.finite != True`, observed True, not met
- s4: k1 (power at the main run): `power.mde > 0.0953`, observed 0.04590219460918005, not met
- s4: k2 (against the idea): `contrast.inside_band == 1`, observed 1, met: the step is killed
- s4: k3 (some main-run number is not finite): `estimates.finite != True`, observed True, not met

s4 k2 was met; no other rule was.

## Budget used

Budget used: max_explore_runs 2 of 2, max_model_jobs 10 of 14, max_pipeline_runs 0 of 0, max_tasks 2 of 2.

## Stops and blocks

What slowed the campaign down, counted by the tick from the ledger, the
issues, the plan and review comments, the pull requests and the runs. A fix
round is one agent review after the first.

### Blocks

None.

### Task steps with more than one plan or a fix round

| Step | Plans posted | Fix rounds | Model jobs |
| --- | --- | --- | --- |
| s1 | 1 | 1 | 5 |
| s3 | 1 | 1 | 5 |

### Run steps that took more than one run

None.

### Repairs

None.

### Time

Wall-clock time from `started` (2026-12-08T10:21:50Z) to `finished` (2026-12-08T14:12:47Z): 3.8 hours.

The three longest gaps between two ledger events:

| Hours | After | Before |
| --- | --- | --- |
| 1.5 | `s3:filed` (2026-12-08T12:20:19Z) | `s3:merged`, `s4:dispatched` (2026-12-08T13:49:30Z) |
| 1.0 | `s1:filed` (2026-12-08T10:27:45Z) | `s1:merged` (2026-12-08T11:26:40Z) |
| 0.4 | `s2:dispatched` (2026-12-08T11:49:55Z) | `s2:verdict` (2026-12-08T12:14:06Z) |

4 shorter gaps left out.

### Stops by cause

Every friction fact above, and the reason the campaign ended, with its cause
and category (`STOP_CAUSES` in `src/terrain/campaigns/closeout.py`).
"Needed you" says whether it waited for Gabriel; hours lost run until it was
unblocked, or until the work ended.

| Step | Fact | Cause | Category | Needed you | Posted | Hours lost |
| --- | --- | --- | --- | --- | --- | --- |
| campaign | end | a kill rule ended the campaign: a kill rule stopped it | design | no | 2026-12-08T14:12:47Z | - |
| s1 | fix round | a fix round: the first build or review did not pass: 1 fix round(s) | agent | no | - | - |
| s3 | fix round | a fix round: the first build or review did not pass: 1 fix round(s) | agent | no | - | - |

## Checks not run

- Referee R5 was marked Not applicable in the review of step s1 (PR #997).

Every step finished and every kill rule was applied. The only item is the referee row above, marked "Not applicable" in the review named there. The campaign file lists R5 as allowed.

## Proposed harness changes (at most three)

### Notes added

- [N034] (builder) Before the first commit of a gate script, test that it reads only the columns the issue allows and writes every key the campaign's rules read, then run ruff and pytest. From: campaign 0044, s1 had 1 fix round. Added 2026-12-08.
- [N035] (builder) Before the first commit of a main-run script, write one test per reported line the issue lists and one for the printed reading, then run ruff and pytest. From: campaign 0044, s3 had 1 fix round. Added 2026-12-08.

No old note was merged or removed: the file now holds 30 notes, the most it may hold. The campaign's end on a kill rule (category design) gives no note: the rule did its job and the tick's facts show no process fault.

### Checks in code proposed

None. The facts name two fix rounds but not what failed in them, so no one check is supported.

## Suggested next variants (not run)

- A variant on federal disaster declarations (S2ID, candidate C8 of `research/papers/idea-candidates-2026-12-08c.md`) as the shock, because the satellite shock biases b toward zero. The data are not on main, so it would need a data step first, and its rules would be set before any reading. It would be a new idea, not a result of this one.

These are suggestions and were not run.

## Decisions for Gabriel

The recommendations below are the agent's, not Gabriel's.

1. The idea's status (idea 0046). Options: `promising`, `parked`, `dead`. Recommended by the agent: `dead`. The 95% interval of b (-0.0546 to 0.00966) lies inside -0.0953 to 0.0953, so the against-the-idea rule was met, and the run was well powered (realised MDE 0.0459). The rule was set before seeing, so the null is clean. `parked` is defensible only if you want the declared-disaster variant below. `promising` is not supported: b is close to zero and negative.
2. Whether to open a follow-up on declared disasters (S2ID). Options: `open a follow-up` (a data task first, then a new campaign) or `do not open one`. Recommended by the agent: `do not open one` for now. The satellite null already fits the nulls of ideas 0035 and 0036, and the follow-up needs new data and a new design; it can be raised again if you want the budget half of the weather paper to use declared disasters.
