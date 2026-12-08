# Campaign 0042 report: Is allied towns' extra Pix paid in the deputy's own election year? The close-race jump in election-year minus prior-year Pix, cycles B and C (post hoc)

What we tested: whether allied towns' Pix in January-September of the deputy's election year is above their Pix in the year before, at the close-race cutoff, cycles B and C pooled, on the exploration half only.
What happened: the gate survived, and the main run was killed by one rule: the jump was negative (-0.121, 95% interval -0.196 to -0.0457), so its upper bound is below 0.223.
What it means: on the exploration half the data run against the idea, but the idea is post hoc, so nothing here is a finding and the numbers go to the confirmation list only.
Decisions for you: 2 decisions, the first being the idea's status, where the agent recommends `dead`.

## Summary

All four steps finished. Step s1 (task, #984, PR #986) built the gate script. Step s2 (PR #990, run 48036879711) ran the gate and survived: no kill rule was met. Step s3 (task, #995, PR #998) built the main script. Step s4 (PR #1001, run 48049798562) ran it and was killed by k2 (the upper bound of the jump, -0.0457101209354525, is below 0.223). The power rule k1 and the finite rule k3 were not met.

The campaign took 2.4 hours, with no blocks, no fix round and no repair. Nothing here is a finding.

## What ran

From the tick's ledger (`research/campaigns/0042-allied-pix-deputy-year/ledger.md`):

- s1 (task, #984, PR #986): done, merged.
- s2 (explore run, PR #990, run 48036879711): done, survived. Record: `research/explore-runs/0044/48036879711.md`.
- s3 (task, #995, PR #998): done, merged.
- s4 (explore run, PR #1001, run 48049798562): done, killed. Record: `research/explore-runs/0044/48049798562.md`.

## Results and their limits

These are exploration-half results, and the idea is post hoc (R-POSTHOC). Nothing here is a finding. Sources: the gate record `research/explore-runs/0044/48036879711.md` and the main record `research/explore-runs/0044/48049798562.md`.

Gate (s2):

- Rows inside h = 7.5% with a population: cycle B 3971 in 806 races, cycle C 4400 in 623 races, pooled 8371 in 1429 races. Share of timing-window Pix reais on rows with a population: 1.
- Validity (decision 0017): omnibus p 0.956, smallest p 0.396 (party_held_mayor).
- Timing placebo, cycle B, all individual money, January-September 2020 against 2019: b -0.052 (SE 0.0389), randomisation p 0.198, 3971 units, 806 races. `placebo.pre_fail` was 0.
- Power: SE 0.0389, MDE 0.109 against the limit 0.178 and the smallest effect worth knowing 0.223 (margin 0.489).

Main run (s4):

- Declared jump, cycles B and C pooled: b -0.121 (SE 0.0383), 95% interval -0.196 to -0.0457, randomisation p 0.001, normal p 0.00161, 8371 units, 1429 races. The record's reading is "against".
- Realised MDE 0.107 against 0.223 (margin 0.481). The run is therefore not inconclusive on power.
- Reported, not tested: cycle B -0.105 (SE 0.0525, p 0.0495); cycle C -0.14 (SE 0.0558, p 0.0135); h = 5% -0.149 (p 0.0065); h = 10% -0.0818 (p 0.0165); all individual money -0.0781 (p 0.142); non-Pix money 0.013 (p 0.77); extensive margin -0.0296 (p 0.003).
- April-June lines: the Pix line was not fitted (241 rows in t1, 0 in t1 - 1); the all-money line was fitted at 0.112 (SE 0.0405, p 0.0105) on 740 and 204 rows.

Limits:

- One half of the municipalities, and a post-hoc idea: campaign 0037 read the window sums on these rows and campaign 0013 recorded month-by-month jumps (`research/explore-runs/0010/45036043356.md`). Nothing here is a finding.
- The outcome is mostly zeros: the share of rows with no Pix in either window is 0.927 in cycle B and 0.902 in cycle C. The extensive-margin line shows part of the jump is whether a town gets Pix in each year at all.
- The all-money April-June line is positive (0.112) while the Pix jump is negative; the record fits no Pix line there, so the two cannot be compared.

Unexplained differences:

- Omnibus randomisation p on the same rows (8371 units, 1429 races): 0.956 under "Validity (k2, decision 0017)" against 0.753 in the w7_5pct row of "Decision 0008's table", both in `research/explore-runs/0044/48036879711.md`. The record calls the second table information only and does not say why the two differ. Unexplained.
- No other quantity differs between `research/explore-runs/0044/48036879711.md` and `research/explore-runs/0044/48049798562.md`: both give 8371 rows in 1429 races and cycle rows 3971 (B) and 4400 (C).

## Kill rules applied

As the tick applied them to the run records (all outcomes match the Verdict column of the ledger: s2 survived, s4 killed):

- s2: k1 (coverage of timing-window Pix reais): `coverage.reais_share < 0.95`, observed 1.0, not met
- s2: k2 (decision 0017 omnibus randomisation p): `validity.omnibus_p < 0.05`, observed 0.9555222388805598, not met
- s2: k3 (timing placebo): `placebo.pre_fail == 1`, observed 0, not met
- s2: k4 (power at the gate): `power.mde > 0.178`, observed 0.10900918762955969, not met
- s2: k5 (some gate number is not finite): `estimates.finite != True`, observed True, not met
- s4: k1 (power at the main run): `power.mde > 0.223`, observed 0.10719340875361033, not met
- s4: k2 (against the idea): `contrast.ci_high < 0.223`, observed -0.0457101209354525, met: the step is killed
- s4: k3 (some main-run number is not finite): `estimates.finite != True`, observed True, not met

s4 k2 was met; no other rule was. Rules k1 to k4 of s2 and k2 of s4 were set after seeing (campaign file).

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

Wall-clock time from `started` (2026-12-08T09:24:04Z) to `finished` (2026-12-08T11:49:06Z): 2.4 hours.

The three longest gaps between two ledger events:

| Hours | After | Before |
| --- | --- | --- |
| 0.7 | `s1:filed` (2026-12-08T09:29:44Z) | `s1:merged`, `s2:dispatched` (2026-12-08T10:10:07Z) |
| 0.6 | `s3:filed` (2026-12-08T10:39:16Z) | `s3:merged` (2026-12-08T11:14:40Z) |
| 0.4 | `s1:merged`, `s2:dispatched` (2026-12-08T10:10:07Z) | `s2:verdict` (2026-12-08T10:33:29Z) |

4 shorter gaps left out.

### Stops by cause

Every friction fact above, and the reason the campaign ended, with its cause
and category (`STOP_CAUSES` in `src/terrain/campaigns/closeout.py`).
"Needed you" says whether it waited for Gabriel; hours lost run until it was
unblocked, or until the work ended.

| Step | Fact | Cause | Category | Needed you | Posted | Hours lost |
| --- | --- | --- | --- | --- | --- | --- |
| campaign | end | a kill rule ended the campaign: a kill rule stopped it | design | no | 2026-12-08T11:49:06Z | - |

## Checks not run

- Referee R5 was marked Not applicable in the review of step s1 (PR #986).
- Referee R5 was marked Not applicable in the review of step s3 (PR #998).

Every step finished and every kill rule was applied. The only items are the referee rows above, marked "Not applicable" in the reviews named there.

## Proposed harness changes (at most three)

### Notes added

- [N033] (design) Before filing a timing idea, read the sign of the earlier month-by-month jump on the same rows in its record, so a jump that is already negative is found without a run. From: campaign 0042, the campaign end on the against-the-idea rule. Added 2026-12-08.

No old note was merged or removed: the file stays within its limit of 30 notes. The Scoreboard has one new row for 0042.

### Checks in code proposed

None. The campaign had no block, fix round, retry or repair.

## Suggested next variants (not run)

- A check of why the pooled jump is negative: a variant that splits the extensive margin (whether a town gets Pix in each year, -0.0296) from the size of the payment, with its rules set before reading. Neither was set as a test here.
- A variant on the April-June window with all money, where the fitted line was positive (0.112, p 0.0105), once enough rows with Pix exist in both windows (the Pix line had 241 and 0).

These are suggestions and were not run. The idea is post hoc, so any result would go to the confirmation list only.

## Decisions for Gabriel

The recommendations below are the agent's, not Gabriel's.

1. The idea's status (idea 0044). Options: `promising`, `parked`, `dead`. Recommended by the agent: `dead`. The 95% upper bound of the jump (-0.0457) is below 0.223, so the against-the-idea rule was met, and the run was well powered (realised MDE 0.107). `parked` is defensible because the idea is post hoc and the outcome is mostly zeros. `promising` is not supported: the jump is negative.
2. Whether to register this design for the confirmation half. Options: register it, do not register it. Recommended by the agent: do not register it, because the exploration-half run went against the idea and the idea is post hoc, so its numbers go to the confirmation list only.
