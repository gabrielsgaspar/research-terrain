# Campaign 0032 report: Paper 1 W2 (post hoc): does the money explain the reversal? Where amendment money weighs more in the town budget, did the mayor's party's re-election rise more after 2015?

What we tested: whether a budget-size exposure E (idea 0031, post hoc) predicts how much amendment money weighs in a town's budget, and whether the national design could detect money explaining a third of the reversal, on the exploration half only.
What happened: E predicts the money weight (first stage b 0.208, F 60.5), but the gate was killed on power (national minimum detectable effect 0.0297 against an effect worth knowing of 0.015); no re-election outcome was read.
What it means: on the exploration half the first-stage slope is too flat for the national design to see a third of the swing, and nothing here is a finding.
Decisions for you: 2 decisions, the first being the idea's status, where the agent recommends `dead`.

## Summary

Step s1 was a task (#848, PR #850) and built the gate script. Step s2 ran it (PR #852, run 47649816528) and was killed by k3 (`power.shortfall_national` 0.01471737753146764). Coverage (k1), the first stage (k2) and finiteness (k4) passed. Steps s3 and s4 did not run because s2 was killed.

The campaign took 0.9 hours, with no blocks, no fix round and no repair. Nothing here is a finding.

## What ran

From the tick's ledger (`research/campaigns/0032-money-weight-post-hoc/ledger.md`):

- s1 (task, #848, PR #850): done, merged.
- s2 (explore run, PR #852, run 47649816528): done, killed. Record: `research/explore-runs/0031/47649816528.md`.
- s3 (task): skipped, step s2 was killed.
- s4 (explore run): skipped, step s3 was skipped.

## Results and their limits

These are exploration-half results, and the idea is post hoc (R-POSTHOC). Nothing here is a finding. The gate reads no re-election outcome; it measures coverage, a first stage and power from a noise stand-in. Source: `research/explore-runs/0031/47649816528.md`.

- Coverage: 0.997 of race rows of 2008-2020 have E (towns with E 2773 of 2783). By election: 2008 0.998, 2012 0.997, 2016 0.997, 2020 0.997.
- Exposure: E = -ln(mean spending 2005-2007) has mean -16.3 and SD 0.995 over 2773 towns.
- First stage (Poisson of `amend_after_total` on `E_z`, state x election effects, errors by town): b 0.208, SE 0.0268, F 60.5, 5338 rows (16 left out). Fits: 2016 b 0.215 (SE 0.0273); 2020 b 0.206 (SE 0.0286); Pix 2020 b 0.343 (SE 0.0426); per head b 0.219 (SE 0.0332).
- Power (effect worth knowing 0.072 x b = 0.015; 200 Bernoulli(0.5) draws; MDE = 2.80 x mean SE):

| Design | SE | MDE | shortfall |
| --- | --- | --- | --- |
| national | 0.0106 | 0.0297 | 0.0147 |
| close race | 0.0307 | 0.0859 | 0.0709 |
| triple | 0.031 | 0.0868 | 0.0718 |

Limits:

- One half of the municipalities, and a noise stand-in for the outcome, so the real outcome was never read.
- The idea's pre-check said the national design needs a first-stage slope far larger than the one observed. The observed slope, 0.208, is well below that, so the national MDE (0.0297) is about twice the effect worth knowing (0.015). A larger F does not help: F measures how sure the slope is, not how large.
- The close-race and triple designs are further from power (shortfalls 0.0709 and 0.0718).

Unexplained differences:

- None found. The gate is the only run record of this campaign. The pre-check figures in the idea file (a standard error and a race count) are planning inputs, not run records, so they are limits and not differences.

## Kill rules applied

As the tick applied them to the run records (all outcomes match the Verdict column of the ledger):

- s2: k1 (Fewer than 95% of the exploration-half race rows of 2008-2020 have the money-weight exposure E (2005-2007 budget)): `coverage.e_row_share < 0.95`, observed 0.9974638361826038, not met
- s2: k2 (E does not predict the weight of amendment money in the term's budget (2016 and 2020 races): municipality-clustered F below 10): `first_stage.f_cluster < 10`, observed 60.53750826626384, not met
- s2: k3 (The national design cannot detect money explaining a third of the swing: its MDE (pure-noise stand-in, no outcome read) exceeds 0.072 x the first-stage slope): `power.shortfall_national > 0`, observed 0.01471737753146764, met: the step is killed
- s2: k4 (Some gate estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met

The verdict is: s2 killed, as in the ledger.

## Budget used

From the tick's ledger: max_explore_runs 1 of 2, max_model_jobs 3 of 10, max_pipeline_runs 0 of 0, max_tasks 1 of 2.

## Stops and blocks

What slowed the campaign down, counted by the tick from the ledger, the
issues, the plan and review comments, the pull requests and the runs. A fix
round is one agent review after the first.

### Blocks

None.

### Task steps with more than one plan or a fix round

None.

One plan and no fix round: s1.

### Run steps that took more than one run

None.

### Repairs

None.

### Time

Wall-clock time from `started` (2026-12-06T11:51:45Z) to `finished` (2026-12-06T12:48:32Z): 0.9 hours.

The three longest gaps between two ledger events:

| Hours | After | Before |
| --- | --- | --- |
| 0.6 | `s1:filed` (2026-12-06T11:57:26Z) | `s1:merged`, `s2:dispatched` (2026-12-06T12:32:09Z) |
| 0.3 | `s1:merged`, `s2:dispatched` (2026-12-06T12:32:09Z) | `finished`, `s2:verdict`, `s3:skipped`, `s4:skipped` (2026-12-06T12:48:32Z) |
| 0.1 | `started` (2026-12-06T11:51:45Z) | `s1:filed` (2026-12-06T11:57:26Z) |

### Stops by cause

Every friction fact above, and the reason the campaign ended, with its cause
and category (`STOP_CAUSES` in `src/terrain/campaigns/closeout.py`).
"Needed you" says whether it waited for Gabriel; hours lost run until it was
unblocked, or until the work ended.

| Step | Fact | Cause | Category | Needed you | Posted | Hours lost |
| --- | --- | --- | --- | --- | --- | --- |
| s3 | skip | skipped because a kill rule stopped an earlier step: step s2 was killed | design | no | 2026-12-06T12:48:32Z | - |
| s4 | skip | skipped because a kill rule stopped an earlier step: step s3 was skipped | design | no | 2026-12-06T12:48:32Z | - |

## Checks not run

- Step s3 (task) did not finish (skipped: step s2 was killed).
- Step s4 (explore_run) did not finish (skipped: step s3 was skipped).
- Kill rule k1 of step s4 (Pre-trend: the national event study's lead (2008 against 2012, per SD of E) exceeds half the effect worth knowing with clustered p below 0.05) was never applied: step s4 did not run to a result.
- Kill rule k2 of step s4 (Some main-run estimate, standard error or p-value is not a finite number) was never applied: step s4 did not run to a result.
- Referee R5 was marked Not applicable in the review of step s1 (PR #850).

## Proposed harness changes (at most three)

### Notes added

- [N025] (design) Before filing, bound the first-stage slope from an earlier record or a no-outcome profile, since the power bar scales with it and a flat slope ends the gate. From: campaign 0032, s3 and s4 did not run after s2 stopped on power. Added 2026-12-06.

No old notes were merged or removed.

### Checks in code proposed

None. There was no plumbing or agent friction.

## Suggested next variants (not run)

None proposed. A budget exposure that is a measured allocation (not a town's size) might give a steeper first stage, but that would be a new idea, and it must not repeat campaign 0033 (RP9), which is already filed.

## Decisions for Gabriel

The recommendations below are the agent's, not Gabriel's.

1. The idea's status (idea 0031). Options: `promising`, `parked`, `dead`. Recommended by the agent: `dead`. The money-weight first stage (b 0.208) is too flat for any design of this size to see a third of the swing, and the confirmation half is no larger than the exploration half.
2. Whether to register a confirmation-half design for idea 0031. Options: register, do not register. Recommended by the agent: do not register, because the national design is under-powered (shortfall 0.0147) and the close-race designs more so (0.0709, 0.0718).
