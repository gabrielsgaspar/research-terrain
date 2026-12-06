# Campaign 0033 report: Paper 1 W4: did rapporteur (RP9) money end the incumbency curse? The 2020 cohort's jump against the RP9 money its town hall got

What we tested: whether the 2020 cohort's incumbency jump is larger where the town hall got more RP9 money, in close races (R2) and nationally (R1), on the exploration half only.
What happened: the gate found both designs powered and the close-race design primary; the main run read "against" on both, with R2 b 0.0392 (upper bound 0.0826, effect worth knowing 0.402) and R1 b 0.00117 (upper bound 0.0262, effect worth knowing 0.12).
What it means: on the exploration half, RP9 paid to town halls does not explain a third of the swing, but about 78% of RP9 paid is outside the exposures, and nothing here is a finding.
Decisions for you: 3 decisions, the first being the idea's status, where the agent recommends `dead`.

## Summary

All four steps finished. Step s1 (task, #861, PR #864) built the gate script. Step s2 (PR #865, run 47677963031) ran it and survived: coverage was 1, both designs were powered, and the primary design is close races. Step s3 (task, #866, PR #871) built the main script. Step s4 (PR #873, run 47683730229) ran it and survived: no kill rule was met.

The declared reading (idea 0033, written before any run) is **against** for the primary design and for the secondary one. The campaign took 1.8 hours, with no blocks, no fix round and no repair. Nothing here is a finding.

## What ran

From the tick's ledger (`research/campaigns/0033-rp9-reversal/ledger.md`):

- s1 (task, #861, PR #864): done, merged.
- s2 (explore run, PR #865, run 47677963031): done, survived. Record: `research/explore-runs/0033/47677963031.md`.
- s3 (task, #866, PR #871): done, merged.
- s4 (explore run, PR #873, run 47683730229): done, survived. Record: `research/explore-runs/0033/47683730229.md`.

## Results and their limits

These are exploration-half results. Nothing here is a finding. Sources: the gate record `research/explore-runs/0033/47677963031.md` and the main record `research/explore-runs/0033/47683730229.md`.

Gate (s2):

- Coverage: every election has a covered share of 1 (2008, 2012, 2016, 2020); exploration-half towns 2783, 2782 with a 2020 population.
- Exposures (winsorised at the 99th percentile of positive values): `z_pre` has mean 1.475 and SD 7.975, positive in 490 of 2782 towns; `z_nat` has mean 85.49 and SD 142.4, positive in 2169 towns.
- Power (noise stand-in, Bernoulli(0.5), 200 draws): the close design has CV 5.587, effect worth knowing 0.4023, MDE 0.07262, so it is powered. The national design has CV 1.667, effect worth knowing 0.12, MDE 0.04317, so it is powered. The close design is primary.
- From the manifest notes: RP9 paid to town governments is 0.2215 of RP9 paid; RP9 agreed that matched a town is 0.7393 of RP9 agreed.

Main run (s4):

| Estimate | b | SE | 95% interval | clustered p | RI p | rows | towns | null-Y rows |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R2 close races: win x z_pre_z | 0.0392 | 0.0221 | [-0.00412, 0.0826] | 0.0761 | 0.337 | 2752 | 1376 | 4 |
| R1 national: z_nat_z x [e = 2020] | 0.00117 | 0.0128 | [-0.0239, 0.0262] | 0.927 | n/a | 10641 | 2780 | 5 |

- Holm p (over R2's randomisation p and R1's clustered p): R2 0.674, R1 0.927.
- Lead (2008): b -0.00596, SE 0.0133, p 0.654, bound 0.06; `lead_fail` 0. The event-study terms are 2008 -0.00596, 2016 -0.00165 and 2020 0.00117.
- Secondary fits, reported and not tested: R2b (`z_term`) b -0.00274, clustered p 0.942, and it is not a moderator test because `z_term` may be caused by who won; R2c (2016 races) b -0.0268, clustered p 0.56; R2 with `ln_pop_z` b 0.039, clustered p 0.0788.
- Other exposures for the primary, reported with no reading: `all_paid` b 0.0385 (p 0.218); `agreed` b -0.0146 (p 0.617). Share of the swing: 0.0325 [-0.00342, 0.0684] under a linear dose, descriptive.
- The reading: primary close supports 0, against 1, so the verdict is **against**; the secondary design also supports 0, against 1. The R2 upper bound 0.0826 is below 0.402, and the R1 upper bound 0.0262 is below 0.12.

Limits:

- One half of the municipalities, so nothing here is a finding.
- Z_pre is not random (RP9 went to allies and to small towns), so a positive R2 would say the incumbency effect is larger in RP9 towns, not that RP9 caused it. R2 itself is 0.0392 with clustered p 0.0761 and RI p 0.337.
- R1 credits to RP9 anything else that changed in 2024 with RP9 exposure, above all alignment with the president's coalition, so it is exploratory.
- RP9 not paid to town governments (about 78% of RP9 paid, mostly through recipients in the Federal District) is not in the exposures. "Against" therefore speaks only of RP9 paid to town halls. This is the argument for `parked` instead of `dead`.
- The jump of an exposure at the cutoff is 0 by construction and was not fitted.

Unexplained differences (a pair is called explained only where a record states why):

- Close rows of 2020: 2756 in `research/explore-runs/0033/47677963031.md` (gate) against 2752 in `research/explore-runs/0033/47683730229.md` (R2). The R2 record lists 4 null-Y rows, which matches the gap in size, but no record says the rows were left out for that reason. Unexplained.
- Close races of 2020: 1378 in `research/explore-runs/0033/47677963031.md` against 1376 R2 towns in `research/explore-runs/0033/47683730229.md`. No record states why. Unexplained.
- National rows: 10646 (the sum of the gate's counts 2624, 2668, 2670 and 2684, in `research/explore-runs/0033/47677963031.md`) against 10641 in `research/explore-runs/0033/47683730229.md` (R1). The R1 record lists 5 null-Y rows, which matches the gap in size, but no record says the rows were left out for that reason. Unexplained.
- Towns with a 2020 population: 2782 in `research/explore-runs/0033/47677963031.md` against 2780 R1 towns in `research/explore-runs/0033/47683730229.md`. No record states why. Unexplained.

## Kill rules applied

As the tick applied them to the run records (all outcomes match the Verdict column of the ledger, survived):

- s2: k1 (Fewer than 95% of the exploration-half race rows used (2008-2020 race rows, and 2020 rows inside h) have an rp9_panel row with a 2020 population (the smaller of the two shares)): `coverage.row_share < 0.95`, observed 1.0, not met
- s2: k2 (Neither design is powered to see RP9 explaining a third of the swing: CV(Z_pre) among 2020 rows inside h is below 1.45, and the national design's pure-noise MDE exceeds 0.072 x CV(Z_nat); no outcome read): `power.powered_designs < 1`, observed 2, not met
- s2: k3 (Some gate estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met
- s4: k1 (Pre-trend, when the national design is the primary: the 2008 lead (against 2012) per SD of Z_nat exceeds half the effect worth knowing (0.036 x CV(Z_nat)) with clustered p below 0.05): `placebo.lead_fail == 1`, observed 0, not met
- s4: k2 (Some main-run estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met

The verdict is: s2 survived and s4 survived, as in the ledger.

## Budget used

From the tick's ledger: max_explore_runs 2 of 2, max_model_jobs 6 of 10, max_pipeline_runs 0 of 0, max_tasks 2 of 2.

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

Wall-clock time from `started` (2026-12-06T16:41:11Z) to `finished` (2026-12-06T18:28:20Z): 1.8 hours.

The three longest gaps between two ledger events:

| Hours | After | Before |
| --- | --- | --- |
| 0.6 | `s3:filed` (2026-12-06T17:37:46Z) | `s3:merged`, `s4:dispatched` (2026-12-06T18:11:46Z) |
| 0.5 | `s1:filed` (2026-12-06T16:46:55Z) | `s1:merged`, `s2:dispatched` (2026-12-06T17:15:04Z) |
| 0.3 | `s1:merged`, `s2:dispatched` (2026-12-06T17:15:04Z) | `s2:verdict` (2026-12-06T17:32:07Z) |

3 shorter gaps left out.

### Stops by cause

Every friction fact above, and the reason the campaign ended, with its cause
and category (`STOP_CAUSES` in `src/terrain/campaigns/closeout.py`).
"Needed you" says whether it waited for Gabriel; hours lost run until it was
unblocked, or until the work ended.

None.

## Checks not run

- Referee R5 was marked Not applicable in the review of step s3 (PR #871).

Every step finished and every kill rule was applied. The only item is the R5 row above.

## Proposed harness changes (at most three)

### Notes added

None. No row of "Stops by cause" is agent, spec or design, so no note was added. The Scoreboard has one new row for 0033.

### Checks in code proposed

None. There is no friction fact to answer.

## Suggested next variants (not run)

None proposed. A measure of RP9 paid outside town governments (the part the exposures miss, about 78% of RP9 paid) would be a new idea with its own power check, and it is not run here.

## Decisions for Gabriel

The recommendations below are the agent's, not Gabriel's.

1. The idea's status (idea 0033). Options: `promising`, `parked`, `dead`. Recommended by the agent: `dead`. Both designs were powered and both read "against": the upper bounds (0.0826 and 0.0262) are below the effects worth knowing (0.402 and 0.12). The limit is that about 78% of RP9 paid is outside the exposures, so `parked` is the careful alternative.
2. Whether to register a confirmation-half design for idea 0033. Options: register, do not register. Recommended by the agent: do not register, because R2 had RI p 0.337 and R1 had clustered p 0.927, with Holm p 0.674 and 0.927.
3. Whether to open a follow-up on RP9 not paid to town governments. Options: open one, do not open one. Recommended by the agent: do not open one now, because it would be a new idea that needs its own power check first.
