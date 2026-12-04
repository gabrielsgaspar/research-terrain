# Campaign 0023 report: Does political power grow churches? Close races of Pentecostal-party mayors and religious-titled councillors, and religious establishments opened in the term

What we tested: whether the two close-race designs of idea 0022 (mayoral races with one PRB/Republicanos or PSC finalist, and council pairs with one religious-titled candidate) have enough races, a valid design and enough power to study religious establishments opened in the term, on the exploration half only.
What happened: the gate was killed on power and on the number of usable designs, and the one fork (design B with a 1.00% window) was killed too; no step read an opening of a year after an election.
What it means: on the exploration half neither design can be judged on the declared question, and nothing here is a finding.
Decisions for you: 3 decisions, the first being the idea's status, where the agent recommends `parked`.

## Summary

Step s1 was a task (#734, PR #737) and built the gate script. Step s2 ran it (PR #743, run 47310231147) and was killed by k3 (`power.best_mde_share` 0.6188376170226638) and k6 (`design.n_usable` 0). Steps s3 and s4 were skipped because s2 was killed.

One fork of step s2 ran inside the envelope. Fork f1 (s5, s6) widened design B's window to 1.00% of valid votes. Its run (PR #756, run 47317401432) was killed by the same two rules (killed (fork)). Nothing here is a finding.

## What ran

From the tick's ledger (`research/campaigns/0023-churches/ledger.md`):

- s1 (task, #734, PR #737): done, merged.
- s2 (explore run, PR #743, run 47310231147): done, killed. Record: `research/explore-runs/0022/47310231147.md`.
- s3 (task): skipped, step s2 was killed.
- s4 (explore run): skipped, step s3 was skipped.
- s5 (f1, task, #750, PR #753): done, merged.
- s6 (f1, explore run, PR #756, run 47317401432): done, killed (fork). Record: `research/explore-runs/0022/47317401432.md`.

## Results and their limits

These are exploration-half results. Nothing here is a finding. The gate counts races and pairs, tests validity and the placebo, and computes power from the pre-period spread only; it estimates no effect of the term. Sources: `research/explore-runs/0022/47310231147.md` and `research/explore-runs/0022/47317401432.md`.

Gate (s2, `research/explore-runs/0022/47310231147.md`):

- Design A, mayors: 456 races (282 in 2008-2016); PRB/Republicanos 252, PSC 204. Validity omnibus p 0.286 (smallest p 0.054, `party_held_mayor_lag`). Placebo on `pre_open`: b -0.241, SE 0.205, randomisation p 0.309, mean 1.06. Power: MDE 0.657, MDE share of the mean 0.619.
- Design B, councillors, 0.50% window: 641 pairs (455 in 2008-2016); evangelical titles 345, occupation only 26. Validity omnibus p 0.587. Placebo: b -0.092, SE 0.0566, randomisation p 0.129, mean 0.651. Power: MDE 0.169, MDE share 0.259. Its count is below 1,000, so it was not usable.
- k2a: Pearson 0.492 (Spearman 0.519, Catholic share -0.505) over 2777 towns.
- Usable designs: A False, B False, number usable 0.

Fork f1 (s6, `research/explore-runs/0022/47317401432.md`, design B at 1.00%):

- Design B: 901 pairs (626 in 2008-2016); evangelical titles 476, occupation only 32. Validity omnibus p 0.524. Placebo: b -0.121, SE 0.0482, randomisation p 0.0195, mean 0.68; placebo.fail 0. Power: MDE 0.146, MDE share 0.215. Its count is still below 1,000, so it was not usable.
- Design A and k2a are the same as in s2.

Limits:

- One half of the municipalities. `pre_open` (openings in the four years before the election) stands in for the term outcome, so the real outcome was never read.
- The stock of establishments includes Catholic parishes and Afro-Brazilian houses, and the 2019 branch rule may bias later years (both records, "Caveats").
- A balance test that passes is not proof of balance.
- The wider window may lean towards incumbents (`research/explore-runs/0022/47317401432.md`, "Caveats"), so the fork's numbers need that reading.
- The placebo p of 0.0195 in the fork is a randomisation p on one of several tests and the variants tried; it is not corrected.

Unexplained differences:

- Design B pairs: 641 in `research/explore-runs/0022/47310231147.md` and 901 in `research/explore-runs/0022/47317401432.md`; 2008-2016 pairs 455 and 626; MDE share 0.259 and 0.215; placebo mean 0.651 and 0.68. Explained: fork f1 changed the window from 0.50% to 1.00%, so these differ by design.
- Design A (456 races, MDE share 0.619, omnibus p 0.286) and k2a (Pearson 0.492 over 2777 towns) are the same in both records. No other difference found.

## Kill rules applied

As the tick applied them to the run records (all outcomes match the Verdict column of the ledger):

- s2: k1 (Fewer than 300 exploration-half mayoral races inside h = 0.135 (2008-2020) with exactly one PRB/Republicanos or PSC finalist AND fewer than 1,000 exploration-half council pairs within 0.50% (2008-2020) with exactly one religious-titled candidate): `k1.both_below == 1`, observed 0, not met
- s2: k2 (Across exploration-half towns, the correlation of the 2022 stock of religious establishments per head with the 2022 Census evangelical share is below 0.3): `k2a.corr < 0.3`, observed 0.4920764884603971, not met
- s2: k3 (For every design that meets its count, the minimum detectable effect on openings per 10,000 inhabitants (80% power, 5% two-sided, from pre-period spread only) is above 25% of the pre-period mean): `power.best_mde_share > 0.25`, observed 0.6188376170226638, met: the step is killed
- s2: k4 (For every design that meets its count, the decision 0017 validity omnibus randomisation p is below 0.05): `validity.best_omnibus_p < 0.05`, observed 0.2863568215892054, not met
- s2: k5 (For every design that meets its count, the jump in pre-period openings per 10,000 is larger than 25% of their mean and its randomisation p is below 0.05 (decision 0017 point 3)): `placebo.all_fail == 1`, observed 0, not met
- s2: k6 (No design passes its count, validity, placebo and power rules together): `design.n_usable < 1`, observed 0, met: the step is killed
- s2: k7 (Some gate estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met
- s6: k1 (Fewer than 300 exploration-half mayoral races inside h = 0.135 (2008-2020) with exactly one PRB/Republicanos or PSC finalist AND fewer than 1,000 exploration-half council pairs within 0.50% (2008-2020) with exactly one religious-titled candidate): `k1.both_below == 1`, observed 0, not met
- s6: k2 (Across exploration-half towns, the correlation of the 2022 stock of religious establishments per head with the 2022 Census evangelical share is below 0.3): `k2a.corr < 0.3`, observed 0.4920764884603971, not met
- s6: k3 (For every design that meets its count, the minimum detectable effect on openings per 10,000 inhabitants (80% power, 5% two-sided, from pre-period spread only) is above 25% of the pre-period mean): `power.best_mde_share > 0.25`, observed 0.6188376170226638, met: the step is killed
- s6: k4 (For every design that meets its count, the decision 0017 validity omnibus randomisation p is below 0.05): `validity.best_omnibus_p < 0.05`, observed 0.2863568215892054, not met
- s6: k5 (For every design that meets its count, the jump in pre-period openings per 10,000 is larger than 25% of their mean and its randomisation p is below 0.05 (decision 0017 point 3)): `placebo.all_fail == 1`, observed 0, not met
- s6: k6 (No design passes its count, validity, placebo and power rules together): `design.n_usable < 1`, observed 0, met: the step is killed
- s6: k7 (Some gate estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met

The verdicts are: s2 killed, s6 killed (fork), as in the ledger.

## Forks

The variants this campaign ran inside its envelope (decision 0015), how many
were tried at each fork point, and those refused or only suggested.

### Forks table

| Fork | Parent step | Type | What changed | Why | Steps | Verdict | The numbers its kill rules read |
| --- | --- | --- | --- | --- | --- | --- | --- |
| f1 | s2 | spec | Design B's window: council pairs within 1.00% of valid votes (threshold 0.010) instead of 0.50% (strongholds HEADLINE 0.005), for the count, validity, placebo and power of design B. Design A, the meas | In run 47310231147, design B has 641 close pairs within 0.50% (455 in 2008-2016), below its count of 1,000, so it was never judged on power or validity. Yet its MDE share is 0.259 (SD of re-flips 0.0… | s5, s6 | killed (fork) | k1 (Fewer than 300 exploration-half mayoral races inside h = 0.135 (2008-2020) with exactly one PRB/Republicanos or PSC finalist AND fewer than 1,000 exploration-half council pairs within 0.50% (2008-2020) with exactly one religious-titled candidate): `k1.both_below == 1`, observed 0, not met; k2 (Across exploration-half towns, the correlation of the 2022 stock of religious establishments per head with the 2022 Census evangelical share is below 0.3): `k2a.corr < 0.3`, observed 0.4920764884603971, not met; k3 (For every design that meets its count, the minimum detectable effect on openings per 10,000 inhabitants (80% power, 5% two-sided, from pre-period spread only) is above 25% of the pre-period mean): `power.best_mde_share > 0.25`, observed 0.6188376170226638, met: the step is killed; k4 (For every design that meets its count, the decision 0017 validity omnibus randomisation p is below 0.05): `validity.best_omnibus_p < 0.05`, observed 0.2863568215892054, not met; k5 (For every design that meets its count, the jump in pre-period openings per 10,000 is larger than 25% of their mean and its randomisation p is below 0.05 (decision 0017 point 3)): `placebo.all_fail == 1`, observed 0, not met; k6 (No design passes its count, validity, placebo and power rules together): `design.n_usable < 1`, observed 0, met: the step is killed; k7 (Some gate estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met |

No fork adopted the plan's skipped steps.

No fork survived, so no result is marked as surviving. A fork's result is never a finding.

### How many were tried

- s2: 1 proposed, 0 refused by the envelope check, 1 ran, 0 survived.

A pass among several variants is weaker evidence than one test set in advance: each
fork that survived is one of the number tried at its point, on the exploration half.

### Refused and suggested variants

- s2: Rescue design A (mayors) on power, for example with a yes/no 'any opening in the term' outcome or a wider bandwidth: Design A's MDE share is 0.619. A wider bandwidth would need about six times the races to reach 0.25. A yes/no outcome changes what the power threshold means relative to its mean, so …
- s2: Evangelical-only outcome (the stage 2 denomination labels of decision 0018): It needs the owner's labelling stage (up to 15,000 names, a classifier and its own kill rule), which the campaign places outside itself and after a surviving gate. That is more than the envelope's 4 steps and 1 dataset all…
- s2: Design B with evangelical titles only: It filters on a treatment trait and leaves 345 of 641 pairs at 0.50%, moving further from the count. It cannot change the decision unless it is combined with a wider window, which would be two changes in one fork.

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

One plan and no fix round: s1, s5.

### Run steps that took more than one run

None.

### Repairs

None.

### Time

Wall-clock time from `started` (2026-12-04T09:18:05Z) to `finished` (2026-12-04T10:43:40Z): 1.4 hours.

The three longest gaps between two ledger events:

| Hours | After | Before |
| --- | --- | --- |
| 0.4 | `s1:filed` (2026-12-04T09:19:32Z) | `s1:merged` (2026-12-04T09:45:29Z) |
| 0.3 | `s5:filed` (2026-12-04T10:13:21Z) | `s5:merged` (2026-12-04T10:32:42Z) |
| 0.2 | `s2:dispatched` (2026-12-04T09:50:10Z) | `s2:ideate`, `s2:verdict`, `s3:skipped`, `s4:skipped` (2026-12-04T10:00:53Z) |

7 shorter gaps left out.

### Stops by cause

Every friction fact above, and the reason the campaign ended, with its cause
and category (`STOP_CAUSES` in `src/terrain/campaigns/closeout.py`).
"Needed you" says whether it waited for Gabriel; hours lost run until it was
unblocked, or until the work ended.

| Step | Fact | Cause | Category | Needed you | Posted | Hours lost |
| --- | --- | --- | --- | --- | --- | --- |
| s3 | skip | skipped because a kill rule stopped an earlier step: step s2 was killed | design | no | 2026-12-04T10:00:53Z | - |
| s4 | skip | skipped because a kill rule stopped an earlier step: step s3 was skipped | design | no | 2026-12-04T10:00:53Z | - |

## Checks not run

- Step s3 (task) did not finish (skipped: step s2 was killed).
- Step s4 (explore_run) did not finish (skipped: step s3 was skipped).
- Kill rule k1 of step s4 (Some estimate, standard error or p-value of a usable design is not a finite number) was never applied: step s4 did not run to a result.
- Referee R5 was marked Not applicable in the review of step s1 (PR #737).
- Referee R5 was marked Not applicable in the review of step s5 (PR #753).

## Proposed harness changes (at most three)

### Notes added

N022 (design): "Before filing, count the pairs each design gets at the widest window the idea allows, so a count that falls short is found before the run." It answers the s3 and s4 rows of "Stops by cause" (category design). No old note was merged or removed.

### Checks in code proposed

None.

## Suggested next variants (not run)

These are suggestions only. None was run, and none is part of this campaign. They are the variants the tick refused or listed (see "Forks"):

- Rescue design A (mayors) on power, for example with a yes/no outcome or a wider bandwidth. Its MDE share is 0.619, so this is a long way off.
- An evangelical-only outcome (the stage 2 denomination labels of decision 0018). It needs the owner's labelling stage and a surviving gate.
- Design B with evangelical titles only. It leaves 345 of 641 pairs at 0.50%, further from the count.

## Decisions for Gabriel

The recommendations below are the agent's, not Gabriel's.

1. What status should idea 0022 take?
   - Option A: `promising`.
   - Option B: `parked`.
   - Option C: `dead`.
   - Agent's recommendation: option B, `parked`. The plan's path and fork f1 both failed, so `dead` is allowed, but design B was never judged on power or validity at its 0.50% window, and at 1.00% it reached 901 pairs, still below its count of 1,000, with an MDE share of 0.215. Design A is far from the power rule (MDE share 0.619). The measure rule (k2a, 0.492) passed. `promising` does not fit: no design passed. Nothing here is a finding.
2. Whether to register a design for the confirmation half?
   - Option A: no.
   - Option B: yes, design B at 1.00%.
   - Agent's recommendation: option A, no. No design passed its count rule, and nothing was read on the term outcome. If a design is registered later, its registration must list every fork tried: f1 (decision 0015, F10). This campaign has not touched the confirmation half.
3. Whether to open a follow-up campaign?
   - Option A: no, leave the idea parked.
   - Option B: yes, a new campaign with its own kill rules for design B with a count it can meet, for example a different window or more cycles.
   - Agent's recommendation: option A, no. Both runs were killed and the idea is parked; a new campaign can be filed if more cycles or data make design B reach its count. It is not run here.
