# Campaign 0035 report: Do towns adopt disaster-prevention tools after extreme rain? MUNIC instruments 2013-2025 against CHIRPS shocks (rules set after seeing; never for registration)

What we tested: whether a town with a month of extreme rain between two MUNIC editions is more likely to report a disaster-risk instrument it did not report before, on the exploration half only.
What happened: the gate survived (MDE 4.257 pp against a bar of 5 pp, coverage 0.978); the main run found an effect of 0.6358 pp (95% interval [-2.02, 3.291] pp), and its upper bound is below 5 pp, so step s4 was killed.
What it means: on the exploration half, a precise null against 5 pp reads "against" the idea, but every rule was set after seeing, so nothing here is a finding and the idea cannot be registered.
Decisions for you: 3 decisions, the first being the idea's status, where the agent recommends `dead`.

## Summary

All four steps finished. Step s1 (task, #870, PR #872) built the gate script. Step s2 (PR #883, run 47772199383) ran it and survived: no kill rule was met. Step s3 (task, #884, PR #885) built the main script. Step s4 (PR #886, run 47779462578) ran it and was killed by k3: the 95% upper bound, 3.291 pp, is below 5 pp.

The declared reading in the main record is **against** (supports 0, against 1). The campaign took 14.9 hours, of which one block of 12.7 hours (s1) and one fix round (s1). There was no repair. Nothing here is a finding.

## What ran

From the tick's ledger (`research/campaigns/0035-munic-adaptation/ledger.md`):

- s1 (task, #870, PR #872): done, merged.
- s2 (explore run, PR #883, run 47772199383): done, survived. Record: `research/explore-runs/0036/47772199383.md`.
- s3 (task, #884, PR #885): done, merged.
- s4 (explore run, PR #886, run 47779462578): done, killed. Record: `research/explore-runs/0036/47779462578.md`.

## Results and their limits

These are exploration-half results. Nothing here is a finding. Every rule of idea 0036 was set after a related outcome was seen on both halves, so no step counts as passing a test. Sources: the gate record `research/explore-runs/0036/47772199383.md` and the main record `research/explore-runs/0036/47779462578.md`.

Gate (s2):

- Towns in the exploration half: 2783. Smallest share known (`coverage.min_share`): 0.9781 (bar 0.9; the tick read 0.9780812073302192).
- Per pair, towns 2782 each: 2013_2017 has 2780 known and 808 exposed (share 0.2906); 2017_2020 has 2723 known and 364 exposed (0.1337); 2020_2025 has 2722 known and 1273 exposed (0.4677).
- Persistence: r is 0.22, 0.3047 and 0.1478 across the three pairs of pairs; their mean is 0.2242.
- Power: MDE (`power.mde_pp`) 4.257 pp against the bar of 5 pp. Reported only: the MDE within state-by-pair cells is 5.033 pp, with 8 cells with no variation holding 840 rows.

Main run (s4):

- Effect of exposure on `any_new`: 0.6358 pp (SE 1.355), 95% interval [-2.02, 3.291] pp, p = 0.6389, on 8225 rows and 2781 towns. Realised MDE: 3.794 pp.
- Reported variants (b and SE in pp, except `n_new` in instruments): `n_new` -0.02559 (SE 0.0695, p 0.7128); `max_ratio` 5.228 (SE 2.955, p 0.07689); `months_above_p99` 0.6612 (SE 0.7703, p 0.3907); town fixed effects 2.83 (SE 1.683, p 0.09267).
- Descriptive splits: exposed with no election in the window 0.8735 (p 0.7701); exposed x election window -0.3049 (p 0.9284); exposed with a mayor who cannot run -0.1191 (p 0.9568); `can_run` 1.769 (p 0.2142); exposed x `can_run` 1.197 (p 0.6245). The mayor split leaves out 323 rows, and its interaction's MDE is about 8.5 pp, so no claim rests on it.
- All numbers finite.

Limits:

- One half of the municipalities, and every rule set after seeing: nothing here is a finding, and the idea may never be registered for confirmation.
- Exposure is not random: wet regions get more extreme months, and state-by-pair fixed effects compare towns within a state.
- The town fixed-effect version (2.83 pp, p 0.09267) is larger than the pooled one (0.6358 pp), which fits the campaign file's warning that the pooled estimate compares towns with different rain climates. It is reported only.
- The gate's MDE within state-by-pair cells (5.033 pp) is above the bar of 5 pp; no kill rule reads it.

Unexplained differences (a pair is called explained only where a record states why):

- Towns in the exploration half: 2783 and 2782 towns in each pair in `research/explore-runs/0036/47772199383.md` against 2781 towns in `research/explore-runs/0036/47779462578.md`. No record states why. The gate's own record counts 2783 in the half and 2782 in each pair; the main record counts 2781. Unexplained.
- The gate MDE (4.257 pp, `research/explore-runs/0036/47772199383.md`) and the main run's realised MDE (3.794 pp, `research/explore-runs/0036/47779462578.md`) measure different things: the first is the gate's treatment-side formula, the second comes from the main fit. They are not listed as a conflict.

## Kill rules applied

As the tick applied them to the run records (outcomes match the Verdict column of the ledger: s2 survived, s4 killed):

- s2: k1 (Power: the MDE of exposed on any_new, 2.8 x 0.5 x sqrt(1 + 2 r) / sqrt(sum over the three pairs of n p (1 - p)), is above 5 percentage points; treatment-side counts only (set after seeing)): `power.mde_pp > 5`, observed 4.257435971050203, not met
- s2: k2 (Coverage: under 90% of exploration-half towns have any_new and exposed both known in some one of the three edition pairs (set after seeing)): `coverage.min_share < 0.9`, observed 0.9780812073302192, not met
- s2: k4 (Some gate number (an MDE, a correlation, a share) is not a finite number): `estimates.finite != True`, observed True, not met
- s4: k3 (Main: the pooled effect of exposed on any_new (LPM, earlier held count as control, state-by-pair FE, clustered by town) has a 95% upper bound below 5 percentage points (set after seeing)): `main.ci_high_pp < 5`, observed 3.291265337376755, met: the step is killed
- s4: k5 (Some main-run estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met

The verdict is: s2 survived and s4 was killed, as in the ledger. Every rule was set after seeing, so the kill counts against the idea only as an exploration reading.

## Budget used

From the tick's ledger: max_explore_runs 2 of 2, max_model_jobs 8 of 10, max_pipeline_runs 0 of 0, max_tasks 2 of 2.

## Stops and blocks

What slowed the campaign down, counted by the tick from the ledger, the
issues, the plan and review comments, the pull requests and the runs. A fix
round is one agent review after the first.

### Blocks

| Step | Cause | Posted | Hours until unblocked |
| --- | --- | --- | --- |
| s1 | Campaign 0035 step s1: referee R4 is 'Not applicable' | 2026-12-06T18:34:58Z | 12.7 |

### Task steps with more than one plan or a fix round

| Step | Plans posted | Fix rounds | Model jobs |
| --- | --- | --- | --- |
| s1 | 1 | 1 | 5 |

One plan and no fix round: s3.

### Run steps that took more than one run

None.

### Repairs

None.

### Time

Wall-clock time from `started` (2026-12-06T17:49:02Z) to `finished` (2026-12-07T08:42:55Z): 14.9 hours.

The three longest gaps between two ledger events:

| Hours | After | Before |
| --- | --- | --- |
| 12.7 | `s1:blocked:ac21df33` (2026-12-06T18:34:58Z) | `s1:unblocked:ac21df33` (2026-12-07T07:18:01Z) |
| 0.7 | `s1:filed` (2026-12-06T17:54:41Z) | `s1:blocked:ac21df33` (2026-12-06T18:34:58Z) |
| 0.5 | `s3:filed` (2026-12-07T07:52:02Z) | `s3:merged`, `s4:dispatched` (2026-12-07T08:20:33Z) |

5 shorter gaps left out.

### Stops by cause

Every friction fact above, and the reason the campaign ended, with its cause
and category (`STOP_CAUSES` in `src/terrain/campaigns/closeout.py`).
"Needed you" says whether it waited for Gabriel; hours lost run until it was
unblocked, or until the work ended.

| Step | Fact | Cause | Category | Needed you | Posted | Hours lost |
| --- | --- | --- | --- | --- | --- | --- |
| s1 | block | the campaign gate refused the pull request: Campaign 0035 step s1: referee R4 is 'Not applicable' | agent | yes | 2026-12-06T18:34:58Z | 12.7 |
| s1 | fix round | a fix round: the first build or review did not pass: 1 fix round(s) | agent | no | - | - |

## Checks not run

- Referee R4 was marked Not applicable in the review of step s1 (PR #872).
- Referee R5 was marked Not applicable in the review of step s1 (PR #872).
- Referee R5 was marked Not applicable in the review of step s3 (PR #885).

Every step finished and every kill rule was applied. The three items above are referee rows marked "Not applicable"; the campaign file lists R4 and R5 as allowed, but R4 was added to that list after the s1 block (design omission, see N026).

## Proposed harness changes (at most three)

### Notes added

- [N026] (design) When a step estimates nothing, list R4 among the referee rows that may be "Not applicable" in the campaign file before filing. From: campaign 0035, s1 block on referee R4 (12.7 hours). Added 2026-12-07.
- [N027] (builder) Before the first commit of a task that adds an explore script, list each rule the issue states for it and test each one, then run ruff and pytest, so no fix round is needed. From: campaign 0035, s1 fix round. Added 2026-12-07.

No old note was merged or removed: the file now holds 22 notes. The Scoreboard has one new row for 0035.

### Checks in code proposed

- Friction fact: s1 blocked for 12.7 hours because referee R4 was "Not applicable" and not allowed. Check: warn when a campaign's explore gate step is filed and `referee_not_applicable_ok` lacks R4. File: `src/terrain/campaigns/spec.py`. Not applied.

## Suggested next variants (not run)

None proposed. A follow-up would need a new design, for example with intensity (`max_ratio`, 5.228 pp, p 0.07689) as the treatment, which would be a new idea with its own power check and its own campaign. It is not run here.

## Decisions for Gabriel

The recommendations below are the agent's, not Gabriel's.

1. The idea's status (idea 0036). Options: `promising`, `parked`, `dead`. Recommended by the agent: `dead`. The gate was powered (MDE 4.257 pp against 5 pp) and the main run was a precise null: 0.6358 pp, upper bound 3.291 pp, below 5 pp. The limit is that every rule was set after seeing, so `parked` is the careful alternative.
2. Whether to register a confirmation-half design for idea 0036. Options: register, do not register. Recommended by the agent: do not register, because every rule was set after seeing and the campaign says it may never lead to a registration.
3. Whether to open a follow-up campaign on this question. Options: open one, do not open one. Recommended by the agent: do not open one, because the pooled effect is a precise null and any variant (intensity as the treatment) would be a new idea that needs its own power check first.
