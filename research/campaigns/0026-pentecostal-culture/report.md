# Campaign 0026 report: Pentecostal mayors and culture: close races of PRB/Republicanos or PSC finalists and the culture share of municipal spending over the term

What we tested: whether close mayoral races with one PRB/Republicanos or PSC finalist (idea 0025) have enough races, a valid design and enough power to study the culture share of municipal spending, on the exploration half only.
What happened: the gate was killed on power (minimum detectable effect 0.565 SD against a limit of 0.25), and the one fork (a change-form power stand-in) was killed too (0.721 SD); no spending of a term was read.
What it means: on the exploration half the design cannot detect an effect of a useful size with 456 races, and nothing here is a finding.
Decisions for you: 2 decisions, the first being the idea's status, where the agent recommends `dead`.

## Summary

Step s1 was a task (#741, PR #747) and built the gate script. Step s2 ran it (PR #754, run 47315732714) and was killed by k2 (`power.mde_sd` 0.565348180720861). Steps s3 and s4 were skipped because s2 was killed.

One fork of step s2 ran inside the envelope. Fork f1 (s5, s6) replaced the power stand-in with the change in the culture share inside the pre-period. Its run (PR #766, run 47323875245) was killed by the same rule (killed (fork)). Nothing here is a finding.

## What ran

From the tick's ledger (`research/campaigns/0026-pentecostal-culture/ledger.md`):

- s1 (task, #741, PR #747): done, merged.
- s2 (explore run, PR #754, run 47315732714): done, killed. Record: `research/explore-runs/0025/47315732714.md`.
- s3 (task): skipped, step s2 was killed.
- s4 (explore run): skipped, step s3 was skipped.
- s5 (f1, task, #761, PR #764): done, merged.
- s6 (f1, explore run, PR #766, run 47323875245): done, killed (fork). Record: `research/explore-runs/0025/47323875245.md`.

## Results and their limits

These are exploration-half results. Nothing here is a finding. The gate counts races, tests validity and the placebo, and computes power from the pre-period spread only; it estimates no effect of a term. Sources: `research/explore-runs/0025/47315732714.md` and `research/explore-runs/0025/47323875245.md`.

Gate (s2, `research/explore-runs/0025/47315732714.md`):

- Counts: 456 races inside h (841 in total); PRB/Republicanos 252, PSC 204. By election: 2008 76, 2012 103, 2016 103, 2020 174.
- Validity: omnibus p 0.251; smallest p 0.049 (`party_held_mayor_lag`).
- Placebo on `share_lag`: b 0.00326, SE 0.00254, randomisation p 0.229, SD 0.012; placebo.fail 0.
- Power: `pre_share` stands in for the term outcome. MDE 0.00595, which is 0.565 SD against a limit of 0.25 SD; mean 0.0113.

Fork f1 (s6, `research/explore-runs/0025/47323875245.md`, `pre_change` as the stand-in):

- Counts, validity and placebo are the same as in s2.
- Power: MDE 0.00759, which is 0.721 SD against a limit of 0.25 SD.

Limits:

- One half of the municipalities. `pre_share` and `pre_change` (the culture share before the election) stand in for the term outcome, so the real outcome was never read.
- Function 13 is a budget line, not a festival (both records, "Caveats").
- A balance test that passes is not proof of balance. The smallest validity p, 0.049, is on `party_held_mayor_lag`.
- The fork's result is not a finding.

Unexplained differences:

- None found. Both records give the same counts (456 races inside h, 841 in total), the same validity (omnibus p 0.251) and the same placebo (randomisation p 0.229). Only the power numbers differ, by design: fork f1 changed the stand-in from `pre_share` to `pre_change`, so the SD of the re-flip draws is 0.00212 in `research/explore-runs/0025/47315732714.md` and 0.00271 in `research/explore-runs/0025/47323875245.md`, the MDE is 0.00595 and 0.00759, and the MDE in SD is 0.565 and 0.721.

## Kill rules applied

As the tick applied them to the run records (all outcomes match the Verdict column of the ledger):

- s2: k1 (Fewer than 300 exploration-half mayoral races inside h = 0.135 (2008-2020) with exactly one PRB/Republicanos or PSC finalist): `counts.races_h < 300`, observed 456, not met
- s2: k2 (The minimum detectable effect on the culture share of spending (80% power, 5% two-sided, pre-period stand-in) is above 0.25 SD of that share): `power.mde_sd > 0.25`, observed 0.565348180720861, met: the step is killed
- s2: k3 (The decision 0017 validity omnibus randomisation p is below 0.05): `validity.omnibus_p < 0.05`, observed 0.25087456271864067, not met
- s2: k4 (The jump in the culture share of the year before the election is larger than 0.25 SD of that share and its randomisation p is below 0.05 (decision 0017 point 3)): `placebo.fail == 1`, observed 0, not met
- s2: k5 (Some gate estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met
- s6: k1 (Fewer than 300 exploration-half mayoral races inside h = 0.135 (2008-2020) with exactly one PRB/Republicanos or PSC finalist): `counts.races_h < 300`, observed 456, not met
- s6: k2 (The minimum detectable effect on the culture share of spending (80% power, 5% two-sided, pre-period stand-in) is above 0.25 SD of that share): `power.mde_sd > 0.25`, observed 0.720811984854524, met: the step is killed
- s6: k3 (The decision 0017 validity omnibus randomisation p is below 0.05): `validity.omnibus_p < 0.05`, observed 0.25087456271864067, not met
- s6: k4 (The jump in the culture share of the year before the election is larger than 0.25 SD of that share and its randomisation p is below 0.05 (decision 0017 point 3)): `placebo.fail == 1`, observed 0, not met
- s6: k5 (Some gate estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met

The verdicts are: s2 killed, s6 killed (fork), as in the ledger.

## Forks

The variants this campaign ran inside its envelope (decision 0015), how many
were tried at each fork point, and those refused or only suggested.

### Forks table

| Fork | Parent step | Type | What changed | Why | Steps | Verdict | The numbers its kill rules read |
| --- | --- | --- | --- | --- | --- | --- | --- |
| f1 | s2 | transform | Power stand-in: the change in the culture share inside the pre-period (share of years e-2 to e-1 minus the share of year e-3) in place of the level share of e-3 to e-1, still divided by the SD of the | Run 47315732714 meets every gate rule except power. The MDE is 0.00595 in share points: 2.80 x the re-flip SD of 0.00212, divided by the SD of 0.0105 of pre_share, gives 0.565 SD. That is more than t… | s5, s6 | killed (fork) | k1 (Fewer than 300 exploration-half mayoral races inside h = 0.135 (2008-2020) with exactly one PRB/Republicanos or PSC finalist): `counts.races_h < 300`, observed 456, not met; k2 (The minimum detectable effect on the culture share of spending (80% power, 5% two-sided, pre-period stand-in) is above 0.25 SD of that share): `power.mde_sd > 0.25`, observed 0.720811984854524, met: the step is killed; k3 (The decision 0017 validity omnibus randomisation p is below 0.05): `validity.omnibus_p < 0.05`, observed 0.25087456271864067, not met; k4 (The jump in the culture share of the year before the election is larger than 0.25 SD of that share and its randomisation p is below 0.05 (decision 0017 point 3)): `placebo.fail == 1`, observed 0, not met; k5 (Some gate estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met |

No fork adopted the plan's skipped steps.

No fork survived, so no result is marked as surviving. A fork's result is never a finding.

### How many were tried

- s2: 1 proposed, 0 refused by the envelope check, 1 ran, 0 survived.

A pass among several variants is weaker evidence than one test set in advance: each
fork that survived is one of the number tried at its point, on the exploration half.

### Refused and suggested variants

- s2: Gate at the wider declared bandwidth h = 0.20: The MDE in SD units here depends mainly on the number of races. At h = 0.20 it would fall roughly with the square root of the race count, from 0.565 to about 0.45-0.5, still far above the rule, so it cannot change the decision. It would also depart fro…
- s2: Power on culture reais per inhabitant (or log) instead of the share: The rule's MDE is in SD units of the outcome itself, so changing the measure without removing noise leaves it near the same ratio. Campaign 0020's ln(1 + reais) fork got worse on power (1.0964). It is unlikely to change the decisi…
- s2: Add function 23 (tourism, 23.695 shows) to the culture outcome: The campaign file names this as a possible fork. It needs a rebuild of culture_spending_panel with a new column (a pipeline build task and run). It changes what the outcome means but does not address the power kill, so it should wait f…
- s2: Broaden the treated party set to other evangelical-linked parties: It would raise the race count, but the party set is not one of the allowed sample axes (geography, biome, baseline, years). It also changes the idea's declared treatment, which needs a new campaign approved by Gabriel.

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

Wall-clock time from `started` (2026-12-04T09:49:16Z) to the end of the work (`closeout:waiting:1`, 2026-12-04T11:27:30Z): 1.6 hours. The close-out then waited 1.2 hours for another campaign's close-out to merge (one close-out at a time), not counted here.

The three longest gaps between two ledger events:

| Hours | After | Before |
| --- | --- | --- |
| 0.5 | `s5:filed` (2026-12-04T10:48:21Z) | `s5:merged`, `s6:dispatched` (2026-12-04T11:17:30Z) |
| 0.4 | `s1:filed` (2026-12-04T09:50:12Z) | `s1:merged` (2026-12-04T10:14:32Z) |
| 0.2 | `s2:dispatched` (2026-12-04T10:25:07Z) | `s2:ideate`, `s2:verdict`, `s3:skipped`, `s4:skipped` (2026-12-04T10:35:45Z) |

6 shorter gaps left out.

### Stops by cause

Every friction fact above, and the reason the campaign ended, with its cause
and category (`STOP_CAUSES` in `src/terrain/campaigns/closeout.py`).
"Needed you" says whether it waited for Gabriel; hours lost run until it was
unblocked, or until the work ended.

| Step | Fact | Cause | Category | Needed you | Posted | Hours lost |
| --- | --- | --- | --- | --- | --- | --- |
| s3 | skip | skipped because a kill rule stopped an earlier step: step s2 was killed | design | no | 2026-12-04T10:35:45Z | - |
| s4 | skip | skipped because a kill rule stopped an earlier step: step s3 was skipped | design | no | 2026-12-04T10:35:45Z | - |

## Checks not run

- Step s3 (task) did not finish (skipped: step s2 was killed).
- Step s4 (explore_run) did not finish (skipped: step s3 was skipped).
- Kill rule k1 of step s4 (Some main-run estimate, standard error or p-value is not a finite number) was never applied: step s4 did not run to a result.
- Referee R5 was marked Not applicable in the review of step s1 (PR #747).
- Referee R5 was marked Not applicable in the review of step s5 (PR #764).

## Proposed harness changes (at most three)

### Notes added

N023 (design): "Before declaring a power fork, check that its stand-in can lower the detectable effect at the race count the design has, so the fork is not a repeat of the stop." It answers the s3 and s4 rows of "Stops by cause" (category design). No old note was merged or removed.

### Checks in code proposed

None.

## Suggested next variants (not run)

These are suggestions only. None was run, and none is part of this campaign. They are the variants the tick refused or listed (see "Forks"):

- Gate at the wider declared bandwidth h = 0.20. The tick judged that it cannot change the decision.
- Power on culture reais per inhabitant (or log) instead of the share. It is unlikely to change the decision.
- Add function 23 (tourism, 23.695 shows) to the culture outcome. It needs a rebuild of `culture_spending_panel` and does not address the power problem.
- Broaden the treated party set to other evangelical-linked parties. It changes the idea's declared treatment and needs a new campaign.

## Decisions for Gabriel

The recommendations below are the agent's, not Gabriel's.

1. What status should idea 0025 take?
   - Option A: `promising`.
   - Option B: `parked`.
   - Option C: `dead`.
   - Agent's recommendation: option C, `dead`. The plan's path and the only fork both met the power rule (0.565 SD and 0.721 SD against a limit of 0.25 SD), and the number of races is fixed at 456. Validity and the placebo passed, so the design is not wrong, but it cannot detect an effect of a useful size. Nothing here is a finding. No design is proposed for the confirmation half.
2. Whether to open a follow-up for the tourism-function variant?
   - Option A: no.
   - Option B: yes, a new campaign that adds function 23 to the culture outcome, with its own kill rules.
   - Agent's recommendation: option A, no. That variant changes what the outcome means and does not address the power problem, since the race count stays 456. If it is opened later, its registration must list every fork tried: f1 (decision 0015, F10). This campaign has not touched the confirmation half.
