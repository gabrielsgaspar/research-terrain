# Campaign 0046 close-out report

What we tested: whether federal deputies who lost re-election stop paying their base towns in the year after the vote (idea 0047, 2014 and 2018 terms, exploration half).
What happened: both runs survived every kill rule, and the main run gave b = -0.0303 (95% interval -0.0531 to -0.00748), outside the band of +/-0.0424.
What it means: on the exploration half, losing deputies paid their base towns less in the year after the vote, but the drop comes from the 2018 term and nothing here is a finding.
Decisions for you: 3 decisions, each with the agent's recommendation first.

## Summary

Campaign 0046 ran a gate and a main run on `deputy_base_panel`, exploration half only (`research/ideas/0047-lame-duck-money.md`, decision 0010 in `research/decisions/0010-campaigns.md`). The gate (`research/explore-runs/0047/50476263114.md`) counted 736 deputy-terms, 273 of them lost, with a placebo MDE of 0.031 and no validity fail. The main run (`research/explore-runs/0047/50509015815.md`) gave b -0.0303 (p 0.00923) with MDE 0.0326 against the smallest effect worth knowing, 0.0424. All 4 steps finished, in 6.7 hours.

## What ran

- s1 (task, #1033, PR #1037): the gate script and its test.
- s2 (explore run 50476263114): the gate, years t0 + 2 to t0 + 4. Survived.
- s3 (task, #1043, PR #1048): the main-run script and its test.
- s4 (explore run 50509015815): the main run, years t0 + 2 to t0 + 5. Survived.

The full table is in `research/campaigns/0046-lame-duck-money/ledger.md`.

## Results and their limits

These are exploration-half results. Nothing here is a finding.

- Gate (`research/explore-runs/0047/50476263114.md`): 736 deputy-terms (bar 600), 273 lost (bar 150), 2770 towns. Placebo b 0.0125 (p 0.184) at t0 + 3 and -0.00139 (p 0.9) at t0 + 4; larger MDE 0.031 against the bar 0.0339; validity fail 0.
- Main run (`research/explore-runs/0047/50509015815.md`): b (lost x year t0 + 5) -0.0303, 95% interval -0.0531 to -0.00748, SE by deputy-term 0.0116, by town 0.00933, p 0.00923. Share of the won base rate 0.17: -0.179. MDE 0.0326 against 0.0424. Fit rows 54108 of 57608, treated 4020.
- Reported, not tested: not ran vs won -0.0524; ln(1 + reais) -0.37; Pix with t0 = 2018 -0.0681; t0 = 2014 only 0.00727 (p 0.619).

Limits, as the main record states them:

- The t0 = 2014-only line is 0.00727 (p 0.619), so the drop comes from the 2018 term.
- A re-elected deputy with no exploration-half town where she had 5% of the vote is read as lost, which pulls b toward zero.
- A drop could come from lost pull in the ministries after 1 February of t0 + 5, not from the towns chosen when writing. The Pix line is the closest read of the choice, and it is not tested.
- Only b is tested.

Unexplained differences: None found. Both records give 736 deputy-terms with 273 lost, 2770 towns and base rate 0.17, and the main run's gap to the gate's rows (checks.gate_rows_gap) is 0. The fit rows differ: 40581 of 43206 in `research/explore-runs/0047/50476263114.md` and 54108 of 57608 in `research/explore-runs/0047/50509015815.md`. The main run adds the year t0 + 5, which its record states, so this is not an unexplained difference.

## Kill rules applied

All 8 rules were applied to the run records. None was met.

- s2 k1 (`coverage.deputy_terms < 600`): observed 736, not met. Survived.
- s2 k2 (`coverage.lost_terms < 150`): observed 273, not met. Survived.
- s2 k3 (`power.mde > 0.0339`): observed 0.031003281052809792, not met. Survived.
- s2 k4 (`placebo.validity_fail == 1`): observed 0, not met. Survived.
- s2 k5 (`estimates.finite != True`): observed True, not met. Survived.
- s4 k1 (`power.mde > 0.0424`): observed 0.032574436085049036, not met. Survived.
- s4 k2 (`contrast.inside_band == 1`): observed 0, not met. Survived.
- s4 k3 (`estimates.finite != True`): observed True, not met. Survived.

## Budget used

Budget used: max_explore_runs 2 of 2, max_model_jobs 8 of 14, max_pipeline_runs 0 of 0, max_tasks 2 of 2.

## Stops and blocks

What slowed the campaign down, counted by the tick from the ledger, the issues, the plan and review comments, the pull requests and the runs. A fix round is one agent review after the first.

### Blocks

| Step | Cause | Posted | Hours until unblocked |
| --- | --- | --- | --- |
| s3 | an agent stopped and labelled it needs-human | 2026-12-19T11:13:25Z | 4.3 |

### Task steps with more than one plan or a fix round

| Step | Plans posted | Fix rounds | Model jobs |
| --- | --- | --- | --- |
| s3 | 1 | 1 | 4 |

One plan and no fix round: s1.

### Run steps that took more than one run

None.

### Repairs

None.

### Time

Wall-clock time from `started` (2026-12-19T09:47:08Z) to `finished` (2026-12-19T16:30:36Z): 6.7 hours.

The three longest gaps between two ledger events:

| Hours | After | Before |
| --- | --- | --- |
| 4.3 | `s3:blocked:7494477d` (2026-12-19T11:13:25Z) | `s3:restart:owner-20261219153151`, `s3:unblocked:7494477d` (2026-12-19T15:33:10Z) |
| 0.6 | `s1:filed` (2026-12-19T09:52:50Z) | `s1:merged`, `s2:dispatched` (2026-12-19T10:27:45Z) |
| 0.6 | `s3:restart:owner-20261219153151`, `s3:unblocked:7494477d` (2026-12-19T15:33:10Z) | `s3:merged`, `s4:dispatched` (2026-12-19T16:07:47Z) |

5 shorter gaps left out.

### Stops by cause

| Step | Fact | Cause | Category | Needed you | Posted | Hours lost |
| --- | --- | --- | --- | --- | --- | --- |
| s3 | block | an agent stopped and asked for a person (needs-human): an agent stopped and labelled it needs-human | agent | yes | 2026-12-19T11:13:25Z | 4.3 |
| s3 | fix round | a fix round: the first build or review did not pass: 1 fix round(s) | agent | no | - | - |

## Checks not run

- Referee R5 was marked Not applicable in the review of step s1 (PR #1037).
- Referee R5 was marked Not applicable in the review of step s3 (PR #1048).

The campaign file lists R5 under `referee_not_applicable_ok`, so both are allowed.

## Proposed harness changes (at most three)

### Notes added

- [N037] (builder) Before the first commit of a main-run script, test each reported line and key the issue lists, then run ruff and pytest, so no stop for a person and no fix round follows. From: campaign 0046, s3 stopped for a person (4.3 hours) and had 1 fix round. Added 2026-12-19.

Removed: N002 (the oldest note), so the file stays at 30 notes. No note was merged.

### Checks in code proposed

- Friction fact: s3 stopped for a person (4.3 hours). Check: when a build stops for a person, post the one missing input as a short comment on the issue. File: `src/terrain/campaigns/closeout.py`.
- Friction fact: s3 had 1 fix round. Check: before the first review of an explore task, list each reported line the issue names and fail the build if one has no test. File: `scripts/validate_records.py`.

These are not applied. Gabriel batches them into tasks later.

## Suggested next variants (not run)

- Split the pooled drop by term: a design for 2018 alone, since the 2014-only line is 0.00727 (p 0.619).
- A build that reads the town named in each amendment of budget year t0 + 5, to separate the towns chosen when writing from lost pull in the ministries.
- The deputy's t1 base towns that were not t0 bases, which the main record lists as not run.

## Decisions for Gabriel

The recommendations are the agent's, not yours.

1. The idea's status (`research/ideas/0047-lame-duck-money.md`). Options: `promising`, `parked`, `dead`. Recommended: `promising`, because the interval excludes the band and the power rule passed. The pooled drop rests on the 2018 term alone. This close-out sets `promising` in the idea file; you accept it by approving the pull request.
2. Whether to prepare a registration for the confirmation half. Options: prepare one for the pooled b, prepare one for 2018 alone, or wait. Recommended: wait, until the 2014 and 2018 terms are understood (decision 3).
3. Whether to open a follow-up campaign on the 2014 and 2018 split and the Pix line. Options: open it, or do not. Recommended: open it, because the split decides what a registration would test.
