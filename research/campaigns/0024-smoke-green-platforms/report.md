# Campaign 0024 report: Smoke and green platforms: did candidates with environmental platforms filed before the September 2024 smoke gain votes where the smoke was thicker?

What we tested: whether the 2024 mayoral races of the exploration half have enough one-green-candidate races, enough spread in smoke and enough power to ask if candidates with environmental platforms gained votes where the September 2024 smoke was thicker (idea 0023), counts only, with no 2024 vote read.
What happened: the gate (s2) was killed by k3, because the minimum detectable effect was 7.062 percentage points against a limit of 3; k1 and k2 were not met, and s3, s4 and s5 never ran.
What it means: on the exploration half the design has the races and the smoke spread but not the power, so it cannot detect an effect of plausible size, and nothing here is a finding.
Decisions for you: 2 decisions, the first being the idea's status, where the agent recommends `dead`.

## Summary

Step s1 was a task (#774, PR #776) that built the gate script. Step s2 ran the gate (PR #780, run 47383172440) and was killed by k3 (power). Steps s3 (a task), s4 and s5 (explore runs) were skipped because s2 was killed. No fork was declared. Nothing here is a finding.

## What ran

From the tick's ledger (`research/campaigns/0024-smoke-green-platforms/ledger.md`):

- s1 (task, #774, PR #776): done, merged.
- s2 (explore run, PR #780, run 47383172440): done, killed. Record: `research/explore-runs/0023/47383172440.md`.
- s3 (task): skipped, step s2 was killed.
- s4 (explore run): skipped, step s3 was skipped.
- s5 (explore run): skipped, step s4 was skipped.

## Results and their limits

These are exploration-half results. Nothing here is a finding. The gate counts races, measures the spread of smoke and computes power from 2020 races; it reads no 2024 vote and fits no model. Source: `research/explore-runs/0023/47383172440.md`.

- Scale (k1): 2139 races of 2024 in analysis towns with at least 2 candidacies. 689 of them have exactly one green candidacy by the keyword measure (the number the rule reads; 261 under the "any segment" rule). The cutoff is 0.0630, the 75th percentile of 2020 shares.
- Exposure (k2): 2208 towns in the analysis sample (2783 exploration towns, 575 with local fire). The mean AOD difference is 0.0129 in the bottom tercile and 0.2329 in the top, a gap of 0.2200 AOD (0.3208 on the base measure).
- Power (k3): 845 races of 2020 have exactly one green candidacy, and the spread of the green candidate's lead is 27.135 percentage points. In 2024, the top tercile has 221 one-green races and the bottom 243. The minimum detectable effect is 7.062 percentage points, against the 3 the design needs.

Limits:

- One half of the municipalities, and counts only. No test of the idea's claim was run.
- The power rests on 2020 spread, used as a stand-in for 2024. The record does not say how much the 2024 spread would differ.
- The keyword measure reads platform text only where a platform has text. In 2020, 1283 candidacies have no PDF and 731 no text; in 2024, 127 have no PDF and 530 no text (record, "Green platforms").
- The tick's refused variants (see "Forks") say that even pooling all 2,139 races of 2024 gives an MDE near 4.0 pp under the 2020 spread, so more races of this kind would not reach the limit.

Unexplained differences:

- None found. The ledger's observed values 0.22000685854203997 (k2) and 7.06224953679426 (k3) round to the record's 0.2200 and 7.062 in `research/explore-runs/0023/47383172440.md`; k1's 689 is the same in both.

## Kill rules applied

As the tick applied them to the run record (all outcomes match the Verdict column of the ledger):

- s2: k1 (Fewer than 400 exploration-half 2024 mayoral races in the analysis sample with exactly one green-platform candidacy (keyword measure)): `k1.races_one_green < 400`, observed 689, not met
- s2: k2 (The mean 2024-minus-2020 AOD difference of the top tercile of analysis-sample towns exceeds the bottom tercile's by less than 0.1 AOD): `k2.tercile_gap < 0.1`, observed 0.22000685854203997, not met
- s2: k3 (The minimum detectable green x top-tercile effect on vote share (80% power, 5% two-sided, from 2020 races' spread) is above 3 percentage points): `k3.mde_pp > 3`, observed 7.06224953679426, met: the step is killed

The verdict is: s2 killed, as in the ledger.

## Forks

The variants this campaign ran inside its envelope (decision 0015), how many
were tried at each fork point, and those refused or only suggested.

### Forks table

None: no fork was declared.

No fork adopted the plan's skipped steps.

### How many were tried

- s2: 0 proposed, 0 refused by the envelope check, 0 ran, 0 survived.

A pass among several variants is weaker evidence than one test set in advance: each
fork that survived is one of the number tried at its point, on the exploration half.

### Refused and suggested variants

- s2: Smoke and incumbent blame: did the 2020 mayor's party lose more 2020-2024 vote share in smokier towns? (idea 0023's seco: This does not vary s2. It is a different question, and its answer cannot revive the green-platform design that k3 killed. Running it now would read 2024 votes on a side question…
- s2: Pool the 2020 and 2024 municipal elections (or add 2016 smoke years) to raise the number of one-green races for the gree: This changes the shock, the window and the design, not one dimension. On the exploration half, even all 2,139 races of 2024 give an MDE near 4.0 pp under the 2020 spread, so a p…
- s2: A lower-variance outcome for the within-race comparison (for example the green candidate's vote share net of the same pa: The k3 kill needs the outcome spread to fall from 27.1 pp to about 11.5 pp. That would mean a new outcome and a new MDE computation, which the inherited k3 does not cover, so th…

## Budget used

From the tick's ledger: max_explore_runs 1 of 3, max_model_jobs 3 of 12, max_pipeline_runs 0 of 0, max_tasks 1 of 2.

## Stops and blocks

What slowed the campaign down, counted by the tick from the ledger, the
issues, the plan and review comments, the pull requests and the runs. A fix
round is one agent review after the first.

### Blocks

None.

### Task steps with more than one plan or a fix round

None.

One plan and no fix round: s1.

### Run steps that took more than one run

None.

### Repairs

None.

### Time

Wall-clock time from `started` (2026-12-04T16:38:46Z) to the end of the work (`closeout:waiting:1`, 2026-12-04T17:24:13Z): 0.8 hours. The close-out then waited 0.7 hours for another campaign's close-out to merge (one close-out at a time), not counted here.

The three longest gaps between two ledger events:

| Hours | After | Before |
| --- | --- | --- |
| 0.4 | `s1:filed` (2026-12-04T16:40:13Z) | `s1:merged`, `s2:dispatched` (2026-12-04T17:05:23Z) |
| 0.2 | `s1:merged`, `s2:dispatched` (2026-12-04T17:05:23Z) | `s2:ideate`, `s2:verdict`, `s3:skipped`, `s4:skipped`, `s5:skipped` (2026-12-04T17:19:06Z) |
| 0.1 | `s2:ideate`, `s2:verdict`, `s3:skipped`, `s4:skipped`, `s5:skipped` (2026-12-04T17:19:06Z) | `closeout:waiting:1`, `s2:ideate:none` (2026-12-04T17:24:13Z) |

1 shorter gap left out.

### Stops by cause

Every friction fact above, and the reason the campaign ended, with its cause
and category (`STOP_CAUSES` in `src/terrain/campaigns/closeout.py`).
"Needed you" says whether it waited for Gabriel; hours lost run until it was
unblocked, or until the work ended.

| Step | Fact | Cause | Category | Needed you | Posted | Hours lost |
| --- | --- | --- | --- | --- | --- | --- |
| s3 | skip | skipped because a kill rule stopped an earlier step: step s2 was killed | design | no | 2026-12-04T17:19:06Z | - |
| s4 | skip | skipped because a kill rule stopped an earlier step: step s3 was skipped | design | no | 2026-12-04T17:19:06Z | - |
| s5 | skip | skipped because a kill rule stopped an earlier step: step s4 was skipped | design | no | 2026-12-04T17:19:06Z | - |

## Checks not run

- Step s3 (task) did not finish (skipped: step s2 was killed).
- Step s4 (explore_run) did not finish (skipped: step s3 was skipped).
- Step s5 (explore_run) did not finish (skipped: step s4 was skipped).
- Kill rule k4 of step s4 (idea 0020's classifier: cross-validated F1 of the merged GREEN class (ADAPT_SPECIFIC, ADAPT_GENERIC or ENV_OTHER) below 0.80. FORKING-PATHS FLAG: set by the planner on 2026-12-04 AFTER idea 0020's group F1s were seen; under the four-group reading (macro-F1 0.689) the measure fails) was never applied: step s4 did not run to a result.
- Kill rule k5 of step s4 (idea 0020's labels: two-pass Cohen's kappa on the codebook's classes below 0.70) was never applied: step s4 did not run to a result.
- Kill rule k6 of step s4 (Fewer than 400 exploration-half 2024 mayoral races in the analysis sample with exactly one green-platform candidacy (classifier measure)) was never applied: step s4 did not run to a result.
- Kill rule k7 of step s5 (Some estimate, standard error or p-value is not a finite number) was never applied: step s5 did not run to a result.
- Referee R4 was marked Not applicable in the review of step s1 (PR #776).
- Referee R5 was marked Not applicable in the review of step s1 (PR #776).

## Proposed harness changes (at most three)

### Notes added

None. The only stop rows are design stops (s3 to s5, skipped after s2 was killed), and notes N018 and N022 already advise counting the pairs and the power a design gets before it is filed. A third note would repeat them. No old note was merged or removed.

### Checks in code proposed

None.

## Suggested next variants (not run)

These are suggestions only. None was run, and none is part of this campaign. They are the variants the tick refused or listed (see "Forks"):

- Smoke and incumbent blame: did the 2020 mayor's party lose more 2020-2024 vote share in smokier towns (idea 0023's secondary question)? It is a different question and would need its own gate.
- Pool the 2020 and 2024 elections, or add 2016 smoke years, to raise the number of one-green races. It changes the shock, the window and the design, and the tick estimated an MDE near 4.0 pp even with all 2,139 races of 2024.
- A lower-variance outcome for the within-race comparison. It needs the outcome spread to fall from 27.1 pp to about 11.5 pp, a new outcome and a new MDE computation.

## Decisions for Gabriel

The recommendations below are the agent's, not Gabriel's.

1. What status should idea 0023 take?
   - Option A: `promising`.
   - Option B: `parked`.
   - Option C: `dead`.
   - Agent's recommendation: option C, `dead`. The plan's path was killed at its gate (k3: MDE 7.062 pp against a limit of 3), no fork was declared, and the tick's own estimate says even all 2,139 races of 2024 give an MDE near 4.0 pp, still above 3. More data of this kind cannot fix it. The reasons to choose `parked` instead: the exposure and the count passed (k1 689, k2 0.2200), and a different outcome could lower the spread. Nothing here is a finding. This report proposes no design for the confirmation half.
2. Whether to open a follow-up for the incumbent-blame question (idea 0023's secondary: did the 2020 mayor's party lose more vote share where the smoke was thicker)?
   - Option A: no.
   - Option B: yes, as a new idea with its own gate and kill rules, counts and power first.
   - Agent's recommendation: option A, no. The question is a different design with no power computed, and its answer cannot revive the green-platform design that k3 killed. If Gabriel chooses option B, it needs its own idea file and campaign, on the exploration half only.
