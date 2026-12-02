# Campaign 0017 report: Why did the incumbency curse reverse in 2020? Rivals to amendment money (race type, the pandemic cohort, the campaign fund) and a like-for-like Klasnja-Titiunik check

What we tested: whether race type (sitting-mayor against open races), the pandemic cohort and the end of council coalitions explain why the incumbency curse of mayors' parties reversed in 2020, and whether our estimator gives Klasnja and Titiunik's -0.15 like for like, on the exploration half.
What happened: the rivals run (s2) and fork f1 (s8) survived every kill rule, but the campaign-fund task (s5) ended in a contradiction between two instructions of equal rank, so s5 and the campaign-fund run (s6) did not run; race type did not explain the party reversal (sitting minus open b -0.0762, RI p 0.4).
What it means: on the exploration half, race type is not the rival that explains the reversal, the like-for-like check gives -0.163 against their -0.15, and the campaign-fund rival is still untested; nothing here is a finding.
Decisions for you: 3 decisions, the first being the idea's status, where the agent recommends `promising`.

## Summary

Step s1 was a task (#534, PR #538) and built the rivals script. Step s2 ran it (PR #541, run 46453391050). It reproduced campaign 0014's H1 (0.21589807, absolute difference 6.94e-16) and met neither kill rule. Steps s3 and s4 were pipeline runs (PR #535, run 46445769518; PR #537, run 46447273677) recorded for the campaign-fund data. Step s5 was the task for the campaign-fund script (#542, PR #545). It was skipped (decision 0021): two instructions of equal rank asked for different things and neither was stricter. Step s6, the campaign-fund run, was skipped with it. Fork f1 (s7 and s8, PR #550 and PR #551, run 46475091439) re-ran R1 with the finalist's own win as the outcome and also met neither kill rule. Nothing here is a finding.

## What ran

From the tick's ledger (`research/campaigns/0017-curse-rivals/ledger.md`):

- s1 (task, #534, PR #538): done, merged.
- s2 (explore run, PR #541, run 46453391050): done, survived. Record: `research/explore-runs/0012/46453391050.md`.
- s3 (pipeline run, PR #535, run 46445769518): done, recorded.
- s4 (pipeline run, PR #537, run 46447273677): done, recorded.
- s5 (task, #542, PR #545): skipped (decision 0021): neither instruction is stricter.
- s6 (explore run): skipped, step s5 was skipped.
- s7 (f1, task, #547, PR #550): done, merged.
- s8 (f1, explore run, PR #551, run 46475091439): done, survived (fork). Record: `research/explore-runs/0012/46475091439.md`.

## Results and their limits

These are exploration-half results. Nothing here is a finding. A result from the exploration half is a reason to register a design, not a conclusion. Every estimate was declared after campaign 0014's main run, on the same exploration half, so this is a further look at data already analysed. Sources: `research/explore-runs/0012/46453391050.md` and `research/explore-runs/0012/46475091439.md`.

Rivals run (s2, `research/explore-runs/0012/46453391050.md`), h = 0.135, triangular kernel, Holm over two declared estimates:

- R0: H1's difference recomputed 0.21589807, the same in the record of run 45252259366; reproduced: True.
- R1, race type (declared): sitting minus open b -0.0762 (SE 0.087, 95% interval [-0.247, 0.0942], RI p 0.4, Holm p 0.4), 11872 rows in 5936 races. Open b 0.253 (RI p 0.0005); sitting b 0.177 (RI p 0.0085). The mix of types moved from open 0.549 and sitting 0.451 to open 0.506 and sitting 0.494; the shift is -0.00109, and its share of H1's swing is -0.00505.
- R2, the pandemic cohort (declared): party, 2016 minus 2008-2012, b 0.0784 (SE 0.0475, RI p 0.0925, Holm p 0.185). Descriptive: party 2020 minus 2016 b 0.162 (RI p 0.0025); finalist (eligible rows) 2016 minus 2008-2012 b 0.206 (RI p 0.0015) and 2020 minus 2016 b 0.327 (RI p 0.0005).
- R3, like for like with Klasnja and Titiunik (2017), descriptive, elections 2004 and 2008 pooled: incumbent party, triangular 0.135, b -0.163 (SE 0.046, RI p 0.0005, 1710 rows); uniform 0.10, b -0.178 (SE 0.0488, 1367 rows). Their headline is -0.15 (robust 95% CI -0.213 to -0.101). All rows: triangular 0.135 b -0.0368 (RI p 0.187); uniform 0.10 b -0.043 (RI p 0.139). Missing from the comparison: the 2000 cohort, the confirmation half and their robust bias-corrected inference.
- R4, crowding (weak, descriptive): two against three or more candidates, diff b -0.153 (SE 0.0901, RI p 0.0975).

Fork f1 (s8, `research/explore-runs/0012/46475091439.md`), R1 with the finalist's own win at e+4 on rows with `finalist_eligible` true (R0 reproduced again, difference 6.94e-16):

- R1f (one declared estimate): sitting minus open b 0.00185 (SE 0.111, 95% interval [-0.216, 0.22], RI p 0.989), 9138 rows in 5936 races. Open b 0.462 (RI p 0.0005); sitting b 0.464 (RI p 0.0005).
- The mix shift is -0.00172, and its share of the H1 difference on the finalist outcome (0.468) is -0.00368. In sitting-mayor races only one row per race is eligible, so that type's standard errors are larger.
- It is one of 1 fork tried at s2 (see "Forks"). A fork's result is never a finding.

Limits:

- One half of the municipalities, and the same half campaign 0014 used. Only R1 and R2 were declared, and neither is significant after Holm (p 0.4 and 0.185); the rest is descriptive.
- R2's 2016 minus 2008-2012 is the closest to a signal (RI p 0.0925); it does not clear 0.05.
- The campaign-fund rival (Pair B) was not tested: s5 and s6 did not run. It stays open.
- R3 lacks the 2000 cohort and their robust bias-corrected inference, so it matches their size, not their method.
- A change over time is not by itself an effect of the campaign fund or of Pix.

Unexplained differences (each pair is from the run records):

- Mix shift: -0.00109 (`research/explore-runs/0012/46453391050.md`) against -0.00172 (`research/explore-runs/0012/46475091439.md`). Explained: the shares of types are the same (open 0.549 to 0.506), but the shift reweights effects by type, and the outcome differs (party win against the finalist's own win). Share of the swing: -0.00505 against -0.00368, for the same reason.
- Rows and races for R1: 11872 rows in 5936 races (`research/explore-runs/0012/46453391050.md`) against 9138 rows in 5936 races (`research/explore-runs/0012/46475091439.md`). Explained: the fork keeps only rows with `finalist_eligible` true.
- Null-Y rows: 4 against 2, in the same two records. Explained by the same eligible-row filter.
- Races with a null type in 2012, whole half: 9 against 6; inside h: 4 against 3. Explained by the same filter, as the fork's table counts eligible races.
- R2's finalist rows: 9141 in 5939 races (`research/explore-runs/0012/46453391050.md`) against 9138 in 5936 races for the fork (`research/explore-runs/0012/46475091439.md`). Not resolved here: the fork's record says it leaves out races with a null type (9 races), but R2's record does not say how it treats them, so the records do not show why the difference is 3 races.
- No other quantity differs between the two records.

## Kill rules applied

As the tick applied them to the run records (all outcomes match the Verdict column of the ledger):

- s2: k1 (The script does not reproduce campaign 0014's H1 (h1.diff.b of run 45252259366 to 1e-6)): `checks.h1_reproduced != True`, observed True, not met
- s2: k2 (Some estimate, standard error or p-value of the rivals run is not a finite number): `estimates.finite != True`, observed True, not met
- s8: k1 (The script does not reproduce campaign 0014's H1 (h1.diff.b of run 45252259366 to 1e-6)): `checks.h1_reproduced != True`, observed True, not met
- s8: k2 (Some estimate, standard error or p-value of the rivals run is not a finite number): `estimates.finite != True`, observed True, not met

The verdicts are: s2 survived, s8 survived (fork), as in the ledger. The kill rules of s6 were never applied (see "Checks not run").

## Forks

The variants this campaign ran inside its envelope (decision 0015), how many
were tried at each fork point, and those refused or only suggested.

### Forks table

| Fork | Parent step | Type | What changed | Why | Steps | Verdict | The numbers its kill rules read |
| --- | --- | --- | --- | --- | --- | --- | --- |
| f1 | s2 | measure | R1's outcome: the finalist's own win at e+4 (finalist_wins_next, rows with finalist_eligible true, via main.eligible_rows) instead of the party's win (party_wins_next, all rows); race types, groups, c | Run 46453391050 fitted R1 on the party outcome only: sitting minus open b = -0.076 (SE 0.087, RI p 0.40), so race type does not explain the party reversal. The same record's R2 shows the personal out… | s7, s8 | survived (fork) | k1 (The script does not reproduce campaign 0014's H1 (h1.diff.b of run 45252259366 to 1e-6)): `checks.h1_reproduced != True`, observed True, not met; k2 (Some estimate, standard error or p-value of the rivals run is not a finite number): `estimates.finite != True`, observed True, not met |

No fork adopted the plan's skipped steps.

### How many were tried

- s2: 1 proposed, 0 refused by the envelope check, 1 ran, 1 survived.

A pass among several variants is weaker evidence than one test set in advance: each
fork that survived is one of the number tried at its point, on the exploration half.

Fork f1 survived (fork): 1 of 1 tried at s2. A fork's result is never a finding.

### Refused and suggested variants

- s2: R4 (crowding) with the finalist's own win at e+4: Only one fork is allowed at s2, and R4 is labelled weak. The R1 split ranks first: R1 is a declared estimate and the campaign file names this variant.
- s2: R3 like-for-like at Klasnja and Titiunik's bandwidth (uniform or triangular at 0.1355) with robust bias-corrected infere: Only one fork is allowed at s2. It would also change the inference method as well as the window, which is more than one dimension.

## Budget used

From the tick's ledger: max_explore_runs 1 of 2, max_model_jobs 6 of 32, max_pipeline_runs 2 of 5, max_tasks 2 of 2.

## Stops and blocks

What slowed the campaign down, counted by the tick from the ledger, the
issues, the plan and review comments, the pull requests and the runs. A fix
round is one agent review after the first.

### Blocks

None.

### Task steps with more than one plan or a fix round

None.

One plan and no fix round: s1, s5, s7.

### Run steps that took more than one run

None.

### Repairs

None.

### Time

Wall-clock time from `started` (2026-11-30T15:02:54Z) to the end of the work (`closeout:waiting:1`, 2026-11-30T17:44:35Z): 2.7 hours. The close-out then waited 0.1 hours for another campaign's close-out to merge (one close-out at a time), not counted here.

The three longest gaps between two ledger events:

| Hours | After | Before |
| --- | --- | --- |
| 1.3 | `s2:ideate:merged` (2026-11-30T15:59:41Z) | `s5:skipped`, `s6:skipped` (2026-11-30T17:16:30Z) |
| 0.4 | `s4:recorded` (2026-11-30T15:18:37Z) | `s1:merged`, `s2:dispatched` (2026-11-30T15:42:20Z) |
| 0.3 | `s7:filed` (2026-11-30T17:17:58Z) | `s7:merged`, `s8:dispatched` (2026-11-30T17:35:55Z) |

9 shorter gaps left out.

### Stops by cause

Every friction fact above, and the reason the campaign ended, with its cause
and category (`STOP_CAUSES` in `src/terrain/campaigns/closeout.py`).
"Needed you" says whether it waited for Gabriel; hours lost run until it was
unblocked, or until the work ended.

| Step | Fact | Cause | Category | Needed you | Posted | Hours lost |
| --- | --- | --- | --- | --- | --- | --- |
| s5 | skip | two instructions contradicted each other (decision 0021): skipped (decision 0021): neither instruction is stricter | spec | no | 2026-11-30T17:16:30Z | - |
| s6 | skip | two instructions contradicted each other (decision 0021): step s5 was skipped | spec | no | 2026-11-30T17:16:30Z | - |

## Checks not run

- Step s5 (task) was skipped (decision 0021): neither instruction is stricter (#542). Text 1: "Quote 1. Source: issue. Level: 3. ~~~~text true only if every number above is finite ~~~~ Quote 2. Source: issue. Level: 3. ~~~~text Y = `ln_pop` and Y = `party_held_mayor_lag` ~~~~"
- Step s6 (explore_run) did not finish (skipped: step s5 was skipped).
- Kill rule k1 of step s6 (Fewer than 90% of mayoral candidacies with votes have accounts in some year (2020 or 2024)) was never applied: step s6 did not run to a result.
- Kill rule k2 of step s6 (Some estimate, standard error or p-value of the campaign-fund run is not a finite number) was never applied: step s6 did not run to a result.
- Referee R5 was marked Not applicable in the review of step s1 (PR #538).
- Referee R5 was marked Not applicable in the review of step s7 (PR #550).

## Proposed harness changes (at most three)

### Notes added

N017 (design): "Before filing a task draft, check that no two of its lines ask for different things of one output, because lines of equal rank that differ cannot be ranked." It answers the s5 row of "Stops by cause" (category spec). No old note was merged or removed; the file holds 12 notes.

### Checks in code proposed

1. Friction fact: s5 ended in a contradiction between two instructions of equal rank, and s6 waited on it. The check: when a campaign draft is filed, compare the outcome and the check lines of the draft and refuse a draft in which two lines name different outputs for the same fit. File it would touch: `src/terrain/campaigns/spec.py`.

## Suggested next variants (not run)

These are suggestions only. None was run, and none is part of this campaign. They are the variants the tick refused or listed (see "Forks"):

- R4 (crowding) with the finalist's own win at e+4.
- R3, like for like at Klasnja and Titiunik's bandwidth, with robust bias-corrected inference.
- The campaign-fund pair (the skipped s5 and s6), with its draft reworded so that its two instructions no longer contradict each other.

## Decisions for Gabriel

The recommendations below are the agent's, not Gabriel's.

1. What status should idea 0012 take?
   - Option A: `promising`.
   - Option B: `parked`.
   - Option C: `dead`.
   - Agent's recommendation: option A, `promising`. No kill rule of s2 or s8 was met, and the plan's own step s2 survived, so `dead` does not apply. Race type does not explain the party reversal (R1 sitting minus open b -0.0762, RI p 0.4), and the fork f1 on the finalist's own win gives the same answer (b 0.00185, RI p 0.989); f1 is one of 1 tried at s2. The campaign-fund rival is still untested, so `parked` would close the question early. Nothing here is a finding.
2. Whether to open a follow-up campaign for the campaign-fund rival (Pair B), which did not run?
   - Option A: no.
   - Option B: yes, a short campaign that reuses the recorded finance data (runs 46445769518 and 46447273677) with a draft whose instructions do not contradict each other.
   - Agent's recommendation: option B, yes. It is the one rival named in the idea that this campaign could not test.
3. Whether to register a design for the confirmation half now?
   - Option A: no, wait for decision 2.
   - Option B: yes, register one design.
   - Agent's recommendation: option A, no. R2's declared estimate does not clear 0.05 after Holm (Holm p 0.185), and the campaign-fund rival is open. If Gabriel registers one design later, its registration must list every fork tried (decision 0015, F10): f1, one fork tried at s2. This campaign has not touched the confirmation half.
