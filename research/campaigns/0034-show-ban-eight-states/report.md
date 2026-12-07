# Campaign 0034 report: The ban on paid shows before elections, in seven new states: does it cut town show payments or move them earlier, in municipal and in general election years? (post hoc)

What we tested: whether the gate of idea 0034 could be passed, that is, whether the exploration half of seven fresh states has enough covered town-windows, power, a sound measure and good date alignment to compare show payments in election years with odd years.
What happened: step s4 (the gate) was killed by k2, because the minimum detectable effect was 0.1314 of the baseline, above the limit of 0.1; k1, k3, k4 and k5 were not met, and s5 and s6 did not run after s4 stopped.
What it means: on the exploration half the design was underpowered, not refuted, because no election-year month was compared; nothing here is a finding.
Decisions for you: 2 decisions, the first being the idea's status, where the agent recommends `parked`.

## Summary

Step s1 (task, #869, PR #874) and step s3 (task, #877, PR #878) were merged. Step s2 (pipeline run, repair #879, PR #896, run 47908666836) built the panel after five earlier runs ended in failure. Step s4 (PR #899, run 47910587974) ran the gate and was killed by k2: the municipal minimum detectable effect, 0.1314 of the baseline, is above 0.1. Step s5 (task) and step s6 (explore run) did not run after s4 stopped.

The campaign took 26.8 hours, of which 23.1 hours were one block on the s2 repair task. Nothing here is a finding.

## What ran

From the tick's ledger (`research/campaigns/0034-show-ban-eight-states/ledger.md`):

- s1 (task, #869, PR #874): done, merged.
- s2 (pipeline run, repair #879, PR #896, run 47908666836): done, recorded.
- s3 (task, #877, PR #878): done, merged.
- s4 (explore run, PR #899, run 47910587974): done, killed. Record: `research/explore-runs/0034/47910587974.md`.
- s5 (task): not run after s4 stopped (step s4 was killed).
- s6 (explore run): not run after s4 stopped (step s5 was skipped).

## Results and their limits

These are exploration-half results. Nothing here is a finding. The gate counts and design numbers only: no election-year month was compared and no model was fitted. Sources: `research/explore-runs/0034/47910587974.md` and `research/explore-runs/0034/47910587974.json`.

- Coverage (k1): town-windows in the municipal arm 3127; general arm 3694. After the cell rule, municipal 3127 and general 3694; no state-arm cell was dropped. States with no rows in the panel: PE and SC.
- Power (k2): municipal town-windows 3127; baseline 2.561 payments per town-window; sd of the change 7.76; standard error of the level 0.1202; minimum detectable effect 0.3365 payments, or 0.1314 of the baseline. The general arm (reported only): 3694 town-windows, minimum detectable share 0.09357. Difference between the arms: 0.1613.
- Measure (k3): 1192 fully reported Paraná town-years; MiDES payment rows 6136; TCE-PR commitments 5976; ratio 1.027; outside the band 0.
- Dating (k4): 15434 payments with a show date; 39.5% of reais have a date. Of dated reais, 79.2% have the show within one month of the commitment month; 47.9% in the same month; 1.3% more than one month earlier; 19.5% more than one month later.
- Finite (k5): every number the rules read is finite.

Limits:

- One half of the municipalities, and post hoc: the idea was formed after campaign 0020 and campaign 0028 read Paraná results (R-POSTHOC). Results can only become findings on the confirmation half.
- The gate did not test the idea's claim. It only found that the municipal arm cannot detect an effect of 10% of the baseline. The record notes that its formula ignores that windows share odd years across arms, so it is a little optimistic.
- The idea forecast about 3,714 municipal town-windows and an MDE share of about 0.063 (`research/ideas/0034-show-ban-eight-states.md`, "Power pre-check"). The run found 3127 and 0.1314. The forecast assumed per-town counts and spread like Paraná's. The forecast is not a run record; it is a limit, not a difference.
- To read 0.1 at the same spread, the municipal arm would need about 3127 x (0.1314 / 0.10)^2, about 5,400 covered town-windows, both inputs from the record.

Unexplained differences (a pair is called explained only where a record states why):

- Town-windows in the municipal arm: 3127 in `research/explore-runs/0034/47910587974.md` (coverage) and 3127 in `research/explore-runs/0034/47910587974.json` (`coverage.town_windows_municipal`). The sum of `coverage.by_state_arm` municipal cells in the `.json` is also 3127 (168 + 854 + 448 + 184 + 828 + 645), and the sum of `coverage.by_window` municipal windows is 3127. General arm: 3694 in the `.md`, 3694 in the `.json`, and 3694 by state-arm cells and by window. No mismatch.
- Paraná payments: 9735 in `research/explore-runs/0034/47910587974.json` (`counts.payments_by_state.PR`) and 6136 in `research/explore-runs/0034/47910587974.md` (Measure, `measure.pr_mides` in the `.json`). The `.md` states that the 6136 is for fully reported Paraná town-years (1192), so the two count different sets. Explained by the record.
- Everything else compared between the `.md` and the `.json` (baseline, sd, MDE shares, ratio, dating shares) agrees. No other difference found.

## Kill rules applied

As the tick applied them to the run record (outcomes match the Verdict column of the ledger: s4 killed):

- s4: k1 (Fewer than 1,500 exploration-half municipal-election town-windows in the seven fresh states where the town reports commitments in all 36 months of its own window): `coverage.town_windows_municipal < 1500`, observed 3127, not met
- s4: k2 (The minimum detectable municipal-election-year January-June excess in show payments, from non-election years only (campaign 0020's gate formula), is above 10% of the non-election-year January-June mean): `power.mde_share > 0.1`, observed 0.13139722021565078, met: the step is killed
- s4: k3 (In Paraná's exploration half, MiDES show payments built with idea 0034's rule number less than 80% or more than 125% of tcepr_shows_panel's in the same town-years of 2015-2017 and 2023-2025): `measure.pr_outside == 1`, observed 0, not met
- s4: k4 (Among dated non-election-year show payments in the fresh states, less than 70% of their reais have the show in the commitment month or the month either side): `dating.share_within_1m < 0.7`, observed 0.7916306573087628, not met
- s4: k5 (Some gate number (power, measure or dating) is not a finite number): `estimates.finite != True`, observed True, not met

The verdict is: s4 was killed by k2 alone, as in the ledger. The rules were set before any MiDES count was seen, so the stop reads as a power result for the municipal arm.

## Budget used

From the tick's ledger: max_explore_runs 1 of 2, max_model_jobs 12 of 20, max_pipeline_runs 1 of 1, max_tasks 2 of 3.

## Stops and blocks

What slowed the campaign down, counted by the tick from the ledger, the
issues, the plan and review comments, the pull requests and the runs. A fix
round is one agent review after the first.

### Blocks

| Step | Cause | Posted | Hours until unblocked |
| --- | --- | --- | --- |
| s2 | the repair task: the planner answered 'Needs clarification - no plan yet' | 2026-12-06T19:54:08Z | 23.1 |
| s2 | run 47896497329 ended 'failure'. Retried 2 times | 2026-12-07T18:57:48Z | 1.0 |
| s2 | run 47905138669 ended 'failure'. Retried 2 times | 2026-12-07T19:59:41Z | 0.3 |

### Task steps with more than one plan or a fix round

| Step | Plans posted | Fix rounds | Model jobs |
| --- | --- | --- | --- |
| s1 | 1 | 2 | 6 |
| s3 | 1 | 1 | 5 |

### Run steps that took more than one run

| Step | Runs | Run ids and how they ended |
| --- | --- | --- |
| s2 | 6 | 47687921271 failure, 47688517268 failure, 47689132775 failure, 47896497329 failure, 47905138669 failure, 47908666836 success |

### Repairs

| Step | Repair issue | Pull request | Model jobs | How it ended | Data rules |
| --- | --- | --- | --- | --- | --- |
| s2 | #879 | none | 1 | done | not known: the run after the repair recorded no manifest |

### Time

Wall-clock time from `started` (2026-12-06T17:49:00Z) to `finished` (2026-12-07T20:38:52Z): 26.8 hours.

The three longest gaps between two ledger events:

| Hours | After | Before |
| --- | --- | --- |
| 23.1 | `s2:blocked:e959a195`, `s2:repair:1:filed` (2026-12-06T19:54:08Z) | `s2:blocked:c446511c`, `s2:unblocked:e959a195` (2026-12-07T18:57:48Z) |
| 1.0 | `s2:blocked:c446511c`, `s2:unblocked:e959a195` (2026-12-07T18:57:48Z) | `s2:blocked:8e1eea5d`, `s2:unblocked:c446511c` (2026-12-07T19:59:41Z) |
| 1.0 | `s1:filed` (2026-12-06T17:54:38Z) | `s1:merged`, `s2:dispatched` (2026-12-06T18:52:33Z) |

8 shorter gaps left out.

### Stops by cause

Every friction fact above, and the reason the campaign ended, with its cause
and category (`STOP_CAUSES` in `src/terrain/campaigns/closeout.py`).
"Needed you" says whether it waited for Gabriel; hours lost run until it was
unblocked, or until the work ended.

| Step | Fact | Cause | Category | Needed you | Posted | Hours lost |
| --- | --- | --- | --- | --- | --- | --- |
| s2 | retry | a failed run the tick started again by itself: `s2:retry:1` | handled | no | 2026-12-06T18:58:37Z | - |
| s2 | retry | a failed run the tick started again by itself: `s2:retry:2` | handled | no | 2026-12-06T19:04:22Z | - |
| s2 | repair | a run failed after both retries and got a repair task: `s2:repair:1` | agent | no | 2026-12-06T19:48:29Z | - |
| s2 | block | the planner asked a question instead of planning: the repair task: the planner answered 'Needs clarification - no plan yet' | spec | yes | 2026-12-06T19:54:08Z | 23.1 |
| s2 | block | a run failed after its retries (the code failed on the data): run 47896497329 ended 'failure'. Retried 2 times | agent | yes | 2026-12-07T18:57:48Z | 1.0 |
| s2 | block | a run failed after its retries (the code failed on the data): run 47905138669 ended 'failure'. Retried 2 times | agent | yes | 2026-12-07T19:59:41Z | 0.3 |
| s1 | fix round | a fix round: the first build or review did not pass: 2 fix round(s) | agent | no | - | - |
| s3 | fix round | a fix round: the first build or review did not pass: 1 fix round(s) | agent | no | - | - |
| s5 | skip | skipped because a kill rule stopped an earlier step: step s4 was killed | design | no | 2026-12-07T20:38:52Z | - |
| s6 | skip | skipped because a kill rule stopped an earlier step: step s5 was skipped | design | no | 2026-12-07T20:38:52Z | - |

## Checks not run

- Step s5 (task) did not finish (skipped: step s4 was killed).
- Step s6 (explore_run) did not finish (skipped: step s5 was skipped).
- Kill rule k1 of step s6 (The realised minimum detectable effect of the pre-cutoff or the displacement term in municipal-election windows is above 10% of the baseline) was never applied: step s6 did not run to a result.
- Kill rule k2 of step s6 (Some main-run estimate, standard error or p-value is not a finite number) was never applied: step s6 did not run to a result.
- Referee R5 was marked Not applicable in the review of step s3 (PR #878).

## Proposed harness changes (at most three)

### Notes added

- [N028] (design) Profile the per-town spread of the outcome counts, not only the town-window counts, before filing, so a power gate that cannot pass is found without a run. From: campaign 0034, s5 and s6 not run after s4 stopped on power. Added 2026-12-07.
- [N029] (planner) For a repair task, read N002 first, then restate the failing run's error and the files it touches, so the answer is never "Needs clarification". From: campaign 0034, s2 repair answered 'Needs clarification' (23.1 hours). Added 2026-12-07.
- [N030] (builder) Before a pipeline build is merged, run it on the messiest real-file shape the issue describes, because the s2 build failed five runs in a row. From: campaign 0034, s2 runs ended in failure on the data. Added 2026-12-07.

No old note was merged or removed: the file now holds 25 notes. The Scoreboard has one new row for 0034.

### Checks in code proposed

- Friction fact: s4 stopped on power (0.1314 against 0.1) after the idea forecast 0.063. Check: warn when an idea's power pre-check lists no per-town spread taken from a no-outcome profile. File: `src/terrain/campaigns/spec.py`. Not applied.

## Suggested next variants (not run)

None proposed beyond decision 2. A variant would need more covered municipal town-windows (about 5,400 at the same spread, see above) or a design with less spread in the outcome; it would need its own power check first. It is not run here.

## Decisions for Gabriel

The recommendations below are the agent's, not Gabriel's.

1. The idea's status (idea 0034). Options: `promising`, `parked`, `dead`. Recommended by the agent: `parked`. The gate stopped on power (MDE 0.1314 against 0.1), not on a result: no election-year month was compared, so the idea was not refuted. Reopening would need about 3127 x (0.1314 / 0.10)^2, about 5,400 covered municipal town-windows. `dead` would be too strong; `promising` is not supported because the claim was never tested.
2. Whether to open a follow-up campaign, for example re-acquiring PE and SC. Options: open one, do not open one. Recommended by the agent: do not open one. PE has 92 forecast municipal windows in the idea's table, far short of the gap between 3127 and about 5,400 town-windows, so it would not close the gap.
