# Campaign 0041 report: Does Pix money buy the works it declares? Town spending on the official functions of visible Pix plans, 2020-2024

What we tested: whether a real of Pix money declared in a town's accepted plan for works, events or farm machinery raises the town's committed spending on those official functions in the plan year and the next, by at least 0.25 reais above the town's own marginal share (0.17), on the exploration half only.
What happened: the gate survived (2601 towns with a visible plan, MDE 0.1645 against the bar 0.2), and the main run was killed by one rule: the realised MDE was 0.3936, above 0.25, so the run cannot count as a test, although the estimate was 1.348 reais per real (95% interval 1.073 to 1.623).
What it means: on the exploration half the point estimate is far above the benchmark, but the run was less well powered than the gate promised, the lead term (0.2004) is close to its bar, and the flypaper slope on total spending (3.644) is implausibly large, so nothing here is a finding.
Decisions for you: 2 decisions, the first being the idea's status, where the agent recommends `parked`.

## Summary

All four steps finished. Step s1 (task, #965, PR #967) built the gate script. Step s2 (PR #969, run 48002623822) ran the gate and survived: no kill rule was met. Step s3 (task, #971, PR #972) built the main script. Step s4 (PR #975, run 48014369348) ran it and was killed by k1 (realised MDE 0.39361562647854503, above 0.25). The anticipation rule k2 and the against-the-idea rule k3 were not met.

The campaign took 2.4 hours, with no blocks, no fix round and no repair. Nothing here is a finding.

## What ran

From the tick's ledger (`research/campaigns/0041-pix-buys-visible-works/ledger.md`):

- s1 (task, #965, PR #967): done, merged.
- s2 (explore run, PR #969, run 48002623822): done, survived. Record: `research/explore-runs/0041/48002623822.md`.
- s3 (task, #971, PR #972): done, merged.
- s4 (explore run, PR #975, run 48014369348): done, killed. Record: `research/explore-runs/0041/48014369348.md`.

## Results and their limits

These are exploration-half results. Nothing here is a finding. Sources: the gate record `research/explore-runs/0041/48002623822.md` and the main record `research/explore-runs/0041/48014369348.md`.

Gate (s2):

- Towns of the fit rows with an accepted plan on a visible class: 2601 (bar 1500). Share of exploration towns with a reported year in 2020-2024: 0.9993 (2781 of 2783 towns; bar 0.95).
- Primary model on the stand-in: SE 0.05872, MDE 0.1645 against the bar 0.2; 41208 rows, 41199 in the fit, 2780 towns.
- Reported only: lead term SE 0.02937, MDE 0.08229 (32916 rows); benchmark slopes 2013-2019 weighted 0.1676 (obras 0.2236, eventos 0.02956, maquinas 0.03948; 19026 rows).

Main run (s4):

- Cumulative pass-through beta_0 + beta_1 = 1.348 reais per real, 95% interval [1.073, 1.623] (SE 0.1405); beta_0 0.5907, beta_1 0.7573. This is above the benchmark 0.17 by 1.178 and above the bar 0.42. 41634 rows (41628 in the fit), 2781 towns, 10950 rows with Pix.
- Realised MDE 0.3936 against 0.25 (margin 1.574) and the stand-in 0.165 (ratio 2.386). Rule k1 was met, so the run is inconclusive and cannot count as a test, whatever the estimate.
- Lead (Pix of the next year on spending of this year): 0.2004 (SE 0.06461, p 0.00193) on 33315 rows; lead.fail 0. It is below the 0.25 bar, so k2 was not met, but its p value is below 0.05.
- Reported only, no rule reads these: same year 0.6026; by class obras 1.49, eventos 1.364, maquinas 0.7856; services saude 2.384, educ_social 2.198; flypaper on total spending 3.644 (judgement bar 0.5); 2020-2022 1.49 and 2023-2024 1.095; first term eligible 1.346 and not eligible 1.251 (97 towns with unknown status left out).

Limits:

- One half of the municipalities, so nothing here is a finding.
- The run was killed on power (k1). The interval's lower end (1.073) is above the bar 0.42, but the rule says such a run cannot count as a test.
- The timing of Pix within a town is not random: a town that plans a work may ask for Pix and spend its own money too (caveat in the main record). The lead of 0.2004 (p 0.00193) is below the 0.25 bar but is not zero.
- The flypaper slope on total spending is 3.644, above the judgement bar 0.5 and far above 1 reais per real. A plan of a real that raises total spending by more than a real is implausibly large, so the estimate may partly reflect the towns' own plans.
- Plans are declarations, not payments. Booking across functions biases each class toward zero (main record).

Unexplained differences:

- Primary-model rows: 41208 rows, 41199 in the fit, 2780 towns in `research/explore-runs/0041/48002623822.md` (gate) against 41634 rows, 41628 in the fit, 2781 towns in `research/explore-runs/0041/48014369348.md` (main). The gate record gives 41634 fit rows of 2781 towns under "Reported only" for coverage, which equals the main run's count. Neither record states why the primary model on the stand-in has fewer rows. Unexplained.
- Lead-term rows: 32916 in `research/explore-runs/0041/48002623822.md` (gate) against 33315 in `research/explore-runs/0041/48014369348.md` (main). Neither record explains the gap. Unexplained.

## Kill rules applied

As the tick applied them to the run records (all outcomes match the Verdict column of the ledger: s2 survived, s4 killed):

- s2: k1 (Coverage, plans): `coverage.visible_towns < 1500`, observed 2601, not met
- s2: k2 (Coverage, accounts): `coverage.reported_share < 0.95`, observed 0.9992813510600072, not met
- s2: k3 (Power at the gate): `power.mde > 0.2`, observed 0.1645135923327154, not met
- s2: k4 (Some gate number is not finite): `estimates.finite != True`, observed True, not met
- s4: k1 (Power at the main run): `power.mde > 0.25`, observed 0.39361562647854503, met: the step is killed
- s4: k2 (Anticipation): `lead.fail == 1`, observed 0, not met
- s4: k3 (Against the idea): `main.ci_high < 0.42`, observed 1.6233360780460906, not met
- s4: k4 (Some primary estimate is not finite): `estimates.finite != True`, observed True, not met

s4 k1 was met; no other rule was.

## Budget used

Budget used: max_explore_runs 2 of 2, max_model_jobs 6 of 12, max_pipeline_runs 0 of 0, max_tasks 2 of 2.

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

Wall-clock time from `started` (2026-12-08T05:54:00Z) to the end of the work (`closeout:waiting:1`, 2026-12-08T08:15:26Z): 2.4 hours. The close-out then waited 0.2 hours for another campaign's close-out to merge (one close-out at a time), not counted here.

The three longest gaps between two ledger events:

| Hours | After | Before |
| --- | --- | --- |
| 0.6 | `s3:filed` (2026-12-08T07:03:42Z) | `s3:merged` (2026-12-08T07:40:41Z) |
| 0.5 | `s1:filed` (2026-12-08T05:59:51Z) | `s1:merged`, `s2:dispatched` (2026-12-08T06:29:15Z) |
| 0.4 | `s4:dispatched` (2026-12-08T07:52:15Z) | `closeout:waiting:1`, `s4:verdict` (2026-12-08T08:15:26Z) |

4 shorter gaps left out.

### Stops by cause

Every friction fact above, and the reason the campaign ended, with its cause
and category (`STOP_CAUSES` in `src/terrain/campaigns/closeout.py`).
"Needed you" says whether it waited for Gabriel; hours lost run until it was
unblocked, or until the work ended.

None.

## Checks not run

- Referee R5 was marked Not applicable in the review of step s1 (PR #967).
- Referee R5 was marked Not applicable in the review of step s3 (PR #972).

Every step finished and every kill rule was applied. The only items are the referee rows above, marked "Not applicable" in the reviews named there.

## Proposed harness changes (at most three)

### Notes added

None. "Stops by cause" is "None.", so no row is of category agent, spec or design. No old note was merged or removed. The Scoreboard has one new row for 0041.

### Checks in code proposed

None. The campaign had no block, fix round, retry or repair.

## Suggested next variants (not run)

- A follow-up with more power: the realised MDE (0.3936) was 2.386 times the stand-in's (0.165). A new design would need a smaller SE, for example by more rows or a better-fitting model, and its own power check before any outcome is read.
- A check on the large flypaper slope (3.644) and the lead (0.2004): a variant that separates a town's own plans from Pix money, with its rules set before reading. Neither was set as a test here.

These are suggestions and were not run.

## Decisions for Gabriel

The recommendations below are the agent's, not Gabriel's.

1. The idea's status (idea 0041). Options: `promising`, `parked`, `dead`. Recommended by the agent: `parked`. The power rule killed the main run, so it is inconclusive, not evidence against the idea (the against-the-idea rule k3 was not met: upper bound 1.623 against 0.42). `promising` is defensible because the point estimate is 1.348 and the interval's lower end 1.073 is above 0.42, but the run cannot count as a test, the lead is 0.2004 (p 0.00193) and the flypaper slope is 3.644. `dead` is not supported by any rule.
2. Whether to open a follow-up campaign on a better-powered or lead-robust version. Options: open one, do not open one. Recommended by the agent: do not open one now, because a new design needs its own power check and a way to separate Pix from the town's own plans, and the idea can wait parked.
