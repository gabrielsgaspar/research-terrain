# Campaign 0037 report: Do allied towns get their deputy's money as Pix rather than tied transfers? The close-race jump in Pix minus tied, cycles B and C (post hoc)

What we tested: whether a town whose mayoralty the deputy's party narrowly won gets more of that deputy's money as Pix than as tied transfers, in cycles B and C, on the exploration half only.
What happened: the gate survived (omnibus p 0.956, pre-window jump 0.0125, MDE 0.13 against 0.223) and the main run found a jump of 0.254 log points (95% interval 0.163 to 0.345, randomisation p 0.0005), so no kill rule was met.
What it means: on the exploration half the reading is "consistent" with a Pix tilt, but the idea is post hoc and four rules were set after seeing, so nothing here is a finding and the result goes to the confirmation list only.
Decisions for you: 3 decisions, the first being the idea's status, where the agent recommends `promising`.

## Summary

All four steps finished. Step s1 (task, #912, PR #913) built the gate script. Step s2 (PR #915, run 47944482031) ran it and survived: no kill rule was met. Step s3 (task, #918, PR #922) built the main script. Step s4 (PR #929, run 47959494013) ran it and survived: the 95% upper bound, 0.345, is not below 0.223.

The declared reading in the main record is **consistent** (b above 0 with randomisation p below 0.05). The campaign took 2.9 hours and had two fix rounds (s1 and s3), no block and no repair. Nothing here is a finding.

## What ran

From the tick's ledger (`research/campaigns/0037-pix-allies-post-hoc/ledger.md`):

- s1 (task, #912, PR #913): done, merged.
- s2 (explore run, PR #915, run 47944482031): done, survived. Record: `research/explore-runs/0038/47944482031.md`.
- s3 (task, #918, PR #922): done, merged.
- s4 (explore run, PR #929, run 47959494013): done, survived. Record: `research/explore-runs/0038/47959494013.md`.

## Results and their limits

These are exploration-half results and post hoc (R-POSTHOC). Nothing here is a finding. Kill rules s2 k1 to k3 and s4 k1 were set after seeing (R-RULES), so a "survived" verdict on s4 does not count as passing a test. Sources: the gate record `research/explore-runs/0038/47944482031.md` and the main record `research/explore-runs/0038/47959494013.md`.

Gate (s2):

- Rows inside h: 8371 in 1429 races (B 3971 in 806 towns, C 4400 in 623 towns).
- Coverage: share of post-window Pix plus tied reais on rows with a population 1; rows left out 0.
- Validity (decision 0017, `research/decisions/0017-rd-validity.md`): omnibus p 0.956; smallest covariate p 0.396 (party_held_mayor).
- Placebo, pre-window Pix minus tied: b 0.0125 (se 0.0349), randomisation p 0.743.
- Power: SE 0.0465, MDE 0.13 against the smallest effect worth knowing, 0.223.

Main run (s4):

- Declared contrast, Pix minus tied, post window, B and C pooled: b 0.254 (se 0.0465), 95% interval 0.163 to 0.345, randomisation p 0.0005, 8371 units, 1429 races. Reading: consistent.
- Reported, not tested: cycle B 0.2 (p 0.0015); cycle C 0.307 (p 0.0005); h = 5% 0.252; h = 10% 0.262; term Pix 0.27; term tied 0.0156 (p 0.561); Pix minus health 0.129 (p 0.0065); Pix minus non-Pix 0.123 (p 0.03); extensive margin 0.0675 (p 0.0005).
- The outcome is mostly zeros: the share of rows inside h with neither Pix nor tied money is 0.879 in B and 0.856 in C. The contrast moves largely with whether a town gets each instrument at all. The tied term alone shows no jump (0.0156), so the contrast is mostly the Pix term.

Limits:

- One half of the municipalities. The idea was formed after the Pix and tied terms were seen on the same rows (`research/explore-runs/0013/45061701322.md`), so the estimand, scale and cycles were chosen after seeing.
- The reported lines are descriptive. Only the pooled contrast is powered.

Unexplained differences:

- None found. Both records give 8371 rows in 1429 races (B 3971, C 4400) and a standard error of 0.0465 for the post-window contrast (`research/explore-runs/0038/47944482031.md`, `research/explore-runs/0038/47959494013.md`); `checks.gate_se_gap` is 0. Pre-window and window counts of the gate have no counterpart in the main record.

## Kill rules applied

As the tick applied them to the run records (outcomes match the Verdict column of the ledger: s2 survived, s4 survived):

- s2: k1 (Less than 95% of the post-window Pix plus tied reais on the cycle B and C rows inside h lie on rows with a population above 0 (set after seeing: records show 0 such rows without a population)): `coverage.reais_share < 0.95`, observed 1.0, not met
- s2: k2 (Decision 0017: the omnibus randomisation p of the estimator fitted to the six predetermined covariates, cycles B and C pooled at h, is below 0.05 (set after seeing: decision 0008's balance table on these rows was seen)): `validity.omnibus_p < 0.05`, observed 0.9555222388805598, not met
- s2: k3 (The pre-window contrast jump (cycles B and C pooled, at h) is above 0.1115 in absolute value and its randomisation p is below 0.05 (set after seeing: the cycle C pre-window Pix jump alone was seen)): `placebo.pre_fail == 1`, observed 0, not met
- s2: k4 (The realised MDE, 2.8016 x the municipality-clustered SE of the post-window contrast jump (cycles B and C pooled, at h), is above 0.223): `power.mde > 0.223`, observed 0.13035799279514423, not met
- s2: k5 (Some gate estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met
- s4: k1 (Precise null: the 95% upper bound of the post-window contrast jump (cycles B and C pooled, at h) is below 0.223 (set after seeing: both linear terms of the contrast are in record 45061701322)): `contrast.ci_high < 0.223`, observed 0.34531685817850166, not met
- s4: k2 (Some main-run estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met

No rule was met, so both run steps survived, as in the ledger. Rules s2 k1 to k3 and s4 k1 were set after seeing, so survival is not a passed test.

## Budget used

Budget used: max_explore_runs 2 of 2, max_model_jobs 10 of 12, max_pipeline_runs 0 of 0, max_tasks 2 of 2.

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

Wall-clock time from `started` (2026-12-07T22:33:12Z) to `finished` (2026-12-08T01:27:36Z): 2.9 hours.

The three longest gaps between two ledger events:

| Hours | After | Before |
| --- | --- | --- |
| 0.9 | `s3:filed` (2026-12-07T23:55:47Z) | `s3:merged` (2026-12-08T00:47:47Z) |
| 0.8 | `s1:filed` (2026-12-07T22:38:47Z) | `s1:merged`, `s2:dispatched` (2026-12-07T23:27:03Z) |
| 0.4 | `s1:merged`, `s2:dispatched` (2026-12-07T23:27:03Z) | `s2:verdict` (2026-12-07T23:50:00Z) |

4 shorter gaps left out.

### Stops by cause

Every friction fact above, and the reason the campaign ended, with its cause
and category (`STOP_CAUSES` in `src/terrain/campaigns/closeout.py`).
"Needed you" says whether it waited for Gabriel; hours lost run until it was
unblocked, or until the work ended.

| Step | Fact | Cause | Category | Needed you | Posted | Hours lost |
| --- | --- | --- | --- | --- | --- | --- |
| s1 | fix round | a fix round: the first build or review did not pass: 1 fix round(s) | agent | no | - | - |
| s3 | fix round | a fix round: the first build or review did not pass: 1 fix round(s) | agent | no | - | - |

## Checks not run

- Referee R5 was marked Not applicable in the review of step s1 (PR #913).
- Referee R5 was marked Not applicable in the review of step s3 (PR #922).

Every step finished and every kill rule was applied. The two items above are referee rows marked "Not applicable"; the campaign file lists R5 as allowed (`referee_not_applicable_ok`).

## Proposed harness changes (at most three)

### Notes added

None. Both fix rounds (s1 and s3) are answered by N024 and N027, which already tell the builder to list and test each rule of the issue before the first commit. A third copy would add nothing. No old note was merged or removed: the file holds 25 notes. The Scoreboard has one new row for 0037, and the Scoreboard has one new row for 0037.

### Checks in code proposed

None.

## Suggested next variants (not run)

None proposed beyond the decisions below. One option is a follow-up on the extensive margin (the share of towns that get any Pix against any tied money, 0.0675, p 0.0005), because the outcome is mostly zeros. It would be a new design with its own power check. It is not run here.

## Decisions for Gabriel

The recommendations below are the agent's, not Gabriel's.

1. The idea's status (idea 0038). Options: `promising`, `parked`, `dead`. Recommended by the agent: `promising`. The gate was powered (MDE 0.13 against 0.223) and valid (omnibus p 0.956, placebo 0.0125), and the contrast is 0.254 with an interval of 0.163 to 0.345 that excludes 0 and whose upper bound is above 0.223, so the idea is not dead. The limit is that the idea is post hoc, so this goes to the confirmation list only, never as evidence of a test.
2. Whether to prepare a registration for the confirmation half. Options: prepare one on a branch for Gabriel, do not prepare one. Recommended by the agent: prepare one on a branch for Gabriel as a secondary line of idea 0010's registration, listing campaign 0015's fork f1 and this campaign as tried. The planner never merges it.
3. Whether to open a follow-up on the extensive margin. Options: open one, do not open one. Recommended by the agent: do not open one now, because the outcome is mostly zeros but the extensive-margin line is already reported (0.0675, p 0.0005), and a new design would need its own power check first.
