# Campaign 0047 close-out report

What we tested: whether town-month commitments move to waivers of tender after Pix payments land (idea 0049, exploration half, nine MiDES states).
What happened: the gate step s6 was killed by three rules (k1, k2, k3) because it kept 0 states, found 0 Pix towns and could not fit the power model; s7 and s8 did not run.
What it means: the gate read all commitment value as class O and none as waiver or competitive, which looks like a failure of the mode label and not evidence about the idea, and nothing here is a finding.
Decisions for you: 2 decisions, each with the agent's recommendation first.

## Summary

Campaign 0047 ran three tasks, two data builds and one gate on the exploration half only (`research/ideas/0049-when-pix-lands.md`, decision 0010 in `research/decisions/0010-campaigns.md`). The gate (`research/explore-runs/0049/50521445343.md`) kept 0 states (bar 4), found 0 design towns with a Pix month (bar 600) and returned the placeholder MDE 99 (bar 0.08). In all 9 states the share of commitment value by class was W 0, C 0, O 1. Steps s1 to s6 finished, s7 and s8 did not run, in 3.0 hours.

## What ran

- s1 (task, #1047, PR #1049): the first task of the campaign.
- s2 (pipeline run 50510866825, PR #1052): a data run, recorded.
- s3 (task, #1051, PR #1056): a task, merged.
- s4 (pipeline run 50515887105, PR #1060): a data run, recorded.
- s5 (task, #1059, PR #1062): the gate script task, merged.
- s6 (explore run 50521445343, PR #1066): the gate. Killed.
- s7 (task): not run, because step s6 was killed.
- s8 (explore run): not run, because step s7 was not run.

The full table is in `research/campaigns/0047-when-pix-lands/ledger.md`.

## Results and their limits

These are exploration-half results. Nothing here is a finding.

- Label coverage (`research/explore-runs/0049/50521445343.md`): states kept 0 (bar 4). In each of CE, MG, PB, PE, PR, RJ, RS, SC and SP the share of commitments by class is W 0, C 0, O 1, and the lowest W+C share and the lowest W share are 0. Reporting years: CE 3, MG 7, PB 2, PE 5, PR 7, RJ 4, RS 3, SC 4, SP 3.
- Pix towns (same record): 0 design towns, so 0 towns with a Pix month (bar 600). Omega comes from source "none" for all 1686 towns.
- Placebo power (same record): SE 99, MDE 99 against the bar 0.08. The record says a value of 99 means the fit could not be made (G is empty). Rows in the fit: 0.
- All gate numbers are finite (estimates.finite: True), so k4 was not met.

Limits:

- Every state puts all value in class O. One possible reason is that the label map (DISPENSA or INEXIG for W; PREGAO and the other tender words for C) does not match the labels the data hold, or that the label field is blank or a code. This is a guess. No record shows it.
- With 0 states kept, the design had no towns, so the gate says nothing about the effect of Pix on waiver spending, whatever its size.
- The idea's main run, its anticipation test and its reading never ran.

Unexplained differences: None found. Only one run record exists for this campaign (`research/explore-runs/0049/50521445343.md`), so no quantity can differ between two records.

## Kill rules applied

The 4 rules of step s6 were applied to the run record. The step was killed.

- s6 k1 (`coverage.states_kept < 4`): observed 0, met. Killed.
- s6 k2 (`coverage.towns_pix < 600`): observed 0, met. Killed.
- s6 k3 (`power.mde > 0.08`): observed 99.0, met. Killed.
- s6 k4 (`estimates.finite != True`): observed True, not met.

Verdict in the ledger: killed.

## Budget used

Budget used: max_explore_runs 1 of 2, max_model_jobs 9 of 34, max_pipeline_runs 2 of 2, max_tasks 3 of 4.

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

Wall-clock time from `started` (2026-12-19T15:33:12Z) to the end of the work (`closeout:waiting:1`, 2026-12-19T18:30:48Z): 3.0 hours. The close-out then waited 7.7 hours for another campaign's close-out to merge (one close-out at a time), not counted here.

The three longest gaps between two ledger events:

| Hours | After | Before |
| --- | --- | --- |
| 0.8 | `s1:filed` (2026-12-19T15:39:03Z) | `s1:merged`, `s2:dispatched` (2026-12-19T16:25:28Z) |
| 0.6 | `s4:recorded` (2026-12-19T17:32:00Z) | `s5:merged`, `s6:dispatched` (2026-12-19T18:07:24Z) |
| 0.5 | `s2:recorded` (2026-12-19T16:42:59Z) | `s3:merged`, `s4:dispatched` (2026-12-19T17:13:55Z) |

6 shorter gaps left out.

### Stops by cause

Every friction fact above, and the reason the campaign ended, with its cause
and category (`STOP_CAUSES` in `src/terrain/campaigns/closeout.py`).
"Needed you" says whether it waited for Gabriel; hours lost run until it was
unblocked, or until the work ended.

| Step | Fact | Cause | Category | Needed you | Posted | Hours lost |
| --- | --- | --- | --- | --- | --- | --- |
| s7 | skip | skipped because a kill rule stopped an earlier step: step s6 was killed | design | no | 2026-12-19T18:30:48Z | - |
| s8 | skip | skipped because a kill rule stopped an earlier step: step s7 was skipped | design | no | 2026-12-19T18:30:48Z | - |

## Checks not run

- Step s7 (task) did not finish (skipped: step s6 was killed).
- Step s8 (explore_run) did not finish (skipped: step s7 was skipped).
- Kill rule k1 of step s8 (Anticipation (idea 0049): the sum of the three lead terms of Pix (the three months before the money lands) is above 0.10 in absolute value with p below 0.05 (two-sided, town clusters); the timing of payments is not as good as random) was never applied: step s8 did not run to a result.
- Kill rule k2 of step s8 (Some primary estimate, standard error, p-value or bound is not a finite number) was never applied: step s8 did not run to a result.
- Referee R5 was marked Not applicable in the review of step s5 (PR #1062).

## Proposed harness changes (at most three)

### Notes added

- N038 (design): "Before filing, profile the class shares a label map gives per state and year, so a map that puts every value in one class is found without a run." Added to `research/agent-notes.md`.
- Removed to keep the cap of 30 notes: N003, the oldest. No note was merged.

### Checks in code proposed

None.

## Suggested next variants (not run)

- Profile the raw `modalidade_licitacao` values by state against the W, C and O class map, in a build task, and rebuild the panel if the map is wrong. Nothing here is run.
- If the label field turns out to hold only blanks or codes in these states, take the waiver flag from another official field, or drop the idea.

## Decisions for Gabriel

The recommendations below are the agent's, not Gabriel's.

1. Idea 0049's status. Options: `promising`, `parked`, `dead`. Recommended: `parked`. The gate failed because every state's value fell in class O, which points to the label measure and not to the idea, so the idea is not shown to be dead and has no result that makes it promising.
2. Whether to open a build task that profiles the raw mode labels against the class map and fixes the panel build. Options: open it, or do not. Recommended: open it, since the campaign cannot test the idea until the label map works. No registration for the confirmation half is proposed.
