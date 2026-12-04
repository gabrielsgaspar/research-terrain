# Campaign 0019 report: Landowners in office: do mayors who own rural land collect less rural land tax? Close races 2012-2020, gate first

What we tested: whether close mayoral races of 2012, 2016 and 2020 with exactly one rural-landholding finalist (idea 0017) have enough races, a valid design and enough power to ask if a landholder's narrow win lowers the rural land tax (ITR) a town collects, and then the main estimate, on the exploration half only.
What happened: the gate (s2) and the main run (s4) both survived, and so did all three forks (f1, f2, f3); no kill rule was met in any run.
What it means: on the exploration half the design has the races and the power it needs, but the placebo shows a jump in the year before the election (b 0.233, randomisation p 0.064), and nothing here is a finding.
Decisions for you: 3 decisions, the first being the idea's status, where the agent recommends `promising`.

## Summary

Steps s1 and s3 were tasks (#732, PR #736; #742, PR #748) that built the gate and main scripts. Step s2 ran the gate (PR #739, run 47309255719) and survived. Step s4 ran the main estimate (PR #751, run 47314039292) and survived. All 10 steps finished.

Three forks of step s2 ran inside the envelope: f1 (bandwidth h = 0.10), f2 (the CMS treatment measure) and f3 (log ITR per inhabitant in the placebo and power blocks). Each survived as a fork, one of 3 tried at s2. A fork's result is never a finding. Nothing here is a finding.

## What ran

From the tick's ledger (`research/campaigns/0019-landowner-mayors/ledger.md`):

- s1 (task, #732, PR #736): done, merged.
- s2 (explore run, PR #739, run 47309255719): done, survived. Record: `research/explore-runs/0017/47309255719.md`.
- s3 (task, #742, PR #748): done, merged.
- s4 (explore run, PR #751, run 47314039292): done, survived. Record: `research/explore-runs/0017/47314039292.md`.
- s5 (f1, task, #752, PR #755): done, merged.
- s6 (f1, explore run, PR #760, run 47318793209): done, survived (fork). Record: `research/explore-runs/0017/47318793209.md`.
- s7 (f2, task, #757, PR #762): done, merged.
- s8 (f2, explore run, PR #770, run 47336808265): done, survived (fork). Record: `research/explore-runs/0017/47336808265.md`.
- s9 (f3, task, #765, PR #767): done, merged.
- s10 (f3, explore run, PR #768, run 47325630668): done, survived (fork). Record: `research/explore-runs/0017/47325630668.md`.

## Results and their limits

These are exploration-half results. Nothing here is a finding. The gate counts races, tests validity and the placebo, and computes power from the year before the election as a stand-in; it reads no outcome of a term. The main run estimates the effects once, and no estimate is a finding. Sources: the five records under `research/explore-runs/0017/`.

Gate (s2, `research/explore-runs/0017/47309255719.md`):

- Counts: 1933 races inside h = 0.135. By election: 2012 726, 2016 613, 2020 594. Northeast 672.
- Validity: omnibus p 0.156; smallest p 0.0245 (`fin_female`).
- Placebo on log ITR per hectare of year e-1: b 0.233, SE 0.123, randomisation p 0.064; placebo.fail 0. Reported only: `ln_itr_pc_pre` b 0.303 (p 0.0625); `at_risk` b -0.0986 (p 0.0325).
- Power: MDE 0.11 log points (0.352 without the control).

Main run (s4, `research/explore-runs/0017/47314039292.md`):

- H1 (log ITR per hectare, mean of e+1 to e+4): b 0.066, SE 0.0486, RI p 0.191, 1931 races. The prediction was b < 0; the sign is positive and the test does not reject.
- Per-capita check: b 0.0596, SE 0.0477, RI p 0.239.
- H2 (agreement signed in the term): b 0.0554, SE 0.0508, RI p 0.28, 1012 races.
- Northeast cut: Northeast b 0.0128, others b 0.0734; difference -0.0606, SE 0.104, RI p 0.563.
- CMS measure: b -0.0816, SE 0.071, RI p 0.25, 1003 races.
- Robustness: h = 0.10 b 0.0818 (p 0.155, 1539 races); h = 0.20 b 0.0365 (p 0.4, 2471 races); no control, h = 0.135 b 0.308 (p 0.0245, 1931 races).
- 2008, descriptive only: b -0.0884, SE 0.0799, 682 races.

Forks (gate blocks only):

- f1 (s6, `research/explore-runs/0017/47318793209.md`, h = 0.10): 1540 races; omnibus p 0.106; placebo b 0.262, p 0.0645; MDE 0.122.
- f2 (s8, `research/explore-runs/0017/47336808265.md`, CMS measure): 1004 races; omnibus p 0.0755 (smallest p 0.0115 on `ln_pop`); placebo b -0.338, p 0.053; MDE 0.141.
- f3 (s10, `research/explore-runs/0017/47325630668.md`, per inhabitant): 1933 races; omnibus p 0.156; placebo b 0.303, p 0.0625; MDE 0.108.

Limits:

- One half of the municipalities. The gate's power rests on a stand-in read before the term.
- The placebo jump of 0.233 log points is larger than the 0.15 effect the design is built to detect. It passes the kill rule only because its randomisation p, 0.064, is not below 0.05. The same holds in f1 (0.262, p 0.0645) and, with the opposite sign, in f2 (-0.338, p 0.053). The pre-election jump in `at_risk` has p 0.0325 in the gate and 0.019 in f1.
- A balance test that passes is not proof of balance. `fin_female` has p 0.0245 in the gate and 0.0165 in f1; `ln_pop` has p 0.0115 in f2.
- The 2020 term mean lacks 2022 (an unknown year for every town). `agree_in_term` is inferred from the transfer series by a fixed rule. ITR is declared by owners at their own land values, so the outcome is revenue the town receives, not effort alone.
- A fork's result is never a finding.

Unexplained differences:

- Within the gate record `research/explore-runs/0017/47309255719.md`, `races_h` is 1933, while `with_stand_in_h` is 1930 and `with_itr_pre_h` is 1931. The record does not explain the gap of 3 and 2 races. The same gap is in `research/explore-runs/0017/47325630668.md` (1933, 1930, 1931).
- `research/explore-runs/0017/47309255719.md` gives 1933 races at h = 0.135 and `research/explore-runs/0017/47314039292.md` gives 1931 races for H1 (2 null-Y rows) and 1933 for the per-capita check.
- `research/explore-runs/0017/47309255719.md` gives `cms_races_h` 1004; `research/explore-runs/0017/47314039292.md` gives 1003 races for the CMS estimate; `research/explore-runs/0017/47336808265.md` gives `races_h` 1004 and `with_stand_in_h` 1003 (`unjoined_h` 1).
- `research/explore-runs/0017/47318793209.md` gives `races_h` 1540 and `with_itr_pre_h` 1539; the h = 0.10 robustness row of `research/explore-runs/0017/47314039292.md` gives 1539 races.
- No record explains these small gaps (1 to 3 races); they are likely races dropped for a missing stand-in or outcome, which is not shown. No quantity differs between the records by more than that, except where a fork changed the design on purpose.

## Kill rules applied

As the tick applied them to the run records (all outcomes match the Verdict column of the ledger; all 21 are not met):

- s2: k1 (Fewer than 600 exploration-half races of 2012-2020 with exactly one rural finalist inside h = 0.135): `counts.races_h < 600`, observed 1933, not met
- s2: k2 (The minimum detectable effect on log ITR per hectare (80% power, 5% two-sided, stand-in outcome) is above 0.15): `power.mde > 0.15`, observed 0.11001550935649432, not met
- s2: k3 (The omnibus randomisation p of the design's own model on the seven predetermined covariates is below 0.05): `balance.omnibus_p < 0.05`, observed 0.15592203898050974, not met
- s2: k4 (The jump in log ITR per hectare of year e-1 is larger than 0.15 in absolute value and its randomisation p is below 0.05): `placebo.fail == 1`, observed 0, not met
- s2: k5 (Some gate estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met
- s4: k1 (Some main-run estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met
- s6: k1 (Fewer than 600 exploration-half races of 2012-2020 with exactly one rural finalist inside h = 0.135): `counts.races_h < 600`, observed 1540, not met
- s6: k2 (The minimum detectable effect on log ITR per hectare (80% power, 5% two-sided, stand-in outcome) is above 0.15): `power.mde > 0.15`, observed 0.12181808250497154, not met
- s6: k3 (The omnibus randomisation p of the design's own model on the seven predetermined covariates is below 0.05): `balance.omnibus_p < 0.05`, observed 0.10594702648675662, not met
- s6: k4 (The jump in log ITR per hectare of year e-1 is larger than 0.15 in absolute value and its randomisation p is below 0.05): `placebo.fail == 1`, observed 0, not met
- s6: k5 (Some gate estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met
- s8: k1 (Fewer than 600 exploration-half races of 2012-2020 with exactly one rural finalist inside h = 0.135): `counts.races_h < 600`, observed 1004, not met
- s8: k2 (The minimum detectable effect on log ITR per hectare (80% power, 5% two-sided, stand-in outcome) is above 0.15): `power.mde > 0.15`, observed 0.1412780566742707, not met
- s8: k3 (The omnibus randomisation p of the design's own model on the seven predetermined covariates is below 0.05): `balance.omnibus_p < 0.05`, observed 0.07546226886556721, not met
- s8: k4 (The jump in log ITR per hectare of year e-1 is larger than 0.15 in absolute value and its randomisation p is below 0.05): `placebo.fail == 1`, observed 0, not met
- s8: k5 (Some gate estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met
- s10: k1 (Fewer than 600 exploration-half races of 2012-2020 with exactly one rural finalist inside h = 0.135): `counts.races_h < 600`, observed 1933, not met
- s10: k2 (The minimum detectable effect on log ITR per hectare (80% power, 5% two-sided, stand-in outcome) is above 0.15): `power.mde > 0.15`, observed 0.10759721122708285, not met
- s10: k3 (The omnibus randomisation p of the design's own model on the seven predetermined covariates is below 0.05): `balance.omnibus_p < 0.05`, observed 0.15592203898050974, not met
- s10: k4 (The jump in log ITR per hectare of year e-1 is larger than 0.15 in absolute value and its randomisation p is below 0.05): `placebo.fail == 1`, observed 0, not met
- s10: k5 (Some gate estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met

The verdicts are: s2 survived, s4 survived, s6 survived (fork), s8 survived (fork), s10 survived (fork), as in the ledger.

## Forks

The variants this campaign ran inside its envelope (decision 0015), how many
were tried at each fork point, and those refused or only suggested.

### Forks table

| Fork | Parent step | Type | What changed | Why | Steps | Verdict | The numbers its kill rules read |
| --- | --- | --- | --- | --- | --- | --- | --- |
| f1 | s2 | spec | Bandwidth of the triangular kernel: h = 0.10 (the plan's own declared robustness bandwidth) in place of h = 0.135; everything else as the parent gate | Run 47309255719 shows a jump of 0.233 log points (se 0.123, RI p 0.064) in log ITR per hectare of year e-1. That is more than the 0.15 effect the design is built to detect, and it passes only because… | s5, s6 | survived (fork) (3 forks tried at s2) | k1 (Fewer than 600 exploration-half races of 2012-2020 with exactly one rural finalist inside h = 0.135): `counts.races_h < 600`, observed 1540, not met; k2 (The minimum detectable effect on log ITR per hectare (80% power, 5% two-sided, stand-in outcome) is above 0.15): `power.mde > 0.15`, observed 0.12181808250497154, not met; k3 (The omnibus randomisation p of the design's own model on the seven predetermined covariates is below 0.05): `balance.omnibus_p < 0.05`, observed 0.10594702648675662, not met; k4 (The jump in log ITR per hectare of year e-1 is larger than 0.15 in absolute value and its randomisation p is below 0.05): `placebo.fail == 1`, observed 0, not met; k5 (Some gate estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met |
| f2 | s2 | measure | Treatment measure: races with exactly one ruralist finalist under the CMS rule (n_cms 1, margin_cms) in place of the rule-based landholder measure (n_rural 1, margin_rural) | Run 47309255719 counts 1,004 CMS-rule races inside h = 0.135, against 1,933 under the main rule. Draft s3 estimates H1 on the CMS measure as the declared alternative, but the gate never checked that … | s7, s8 | survived (fork) (3 forks tried at s2) | k1 (Fewer than 600 exploration-half races of 2012-2020 with exactly one rural finalist inside h = 0.135): `counts.races_h < 600`, observed 1004, not met; k2 (The minimum detectable effect on log ITR per hectare (80% power, 5% two-sided, stand-in outcome) is above 0.15): `power.mde > 0.15`, observed 0.1412780566742707, not met; k3 (The omnibus randomisation p of the design's own model on the seven predetermined covariates is below 0.05): `balance.omnibus_p < 0.05`, observed 0.07546226886556721, not met; k4 (The jump in log ITR per hectare of year e-1 is larger than 0.15 in absolute value and its randomisation p is below 0.05): `placebo.fail == 1`, observed 0, not met; k5 (Some gate estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met |
| f3 | s2 | measure | Outcome normalisation in the placebo and power blocks: log ITR per inhabitant (the plan's per-capita check) in place of log ITR per hectare of farmland | Draft s3 estimates the per-capita check (log ITR per inhabitant) next to H1, but the gate measured power only per hectare (MDE 0.110 log points). The run's per-capita lag already jumps 0.303 log poin… | s9, s10 | survived (fork) (3 forks tried at s2) | k1 (Fewer than 600 exploration-half races of 2012-2020 with exactly one rural finalist inside h = 0.135): `counts.races_h < 600`, observed 1933, not met; k2 (The minimum detectable effect on log ITR per hectare (80% power, 5% two-sided, stand-in outcome) is above 0.15): `power.mde > 0.15`, observed 0.10759721122708285, not met; k3 (The omnibus randomisation p of the design's own model on the seven predetermined covariates is below 0.05): `balance.omnibus_p < 0.05`, observed 0.15592203898050974, not met; k4 (The jump in log ITR per hectare of year e-1 is larger than 0.15 in absolute value and its randomisation p is below 0.05): `placebo.fail == 1`, observed 0, not met; k5 (Some gate estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met |

No fork adopted the plan's skipped steps.

### How many were tried

- s2: 3 proposed, 0 refused by the envelope check, 3 ran, 3 survived.

A pass among several variants is weaker evidence than one test set in advance: each
fork that survived is one of the number tried at its point, on the exploration half.

### Refused and suggested variants

- s2: Sample fork: the gate on Northeast races only, or Legal Amazon races only (geography): Every sample fork gets the library rule min_clusters, which is still confirmed: false, so no sample fork can run in this campaign. The Northeast is also the plan's own heterogeneity cut in s4.
- s2: The gate at the other declared robustness bandwidth, h = 0.20: The forks at this point use 3 of the 4 fork explore runs. A second bandwidth fork would differ from the h = 0.10 fork only in the window, and the narrower window is the more useful test of the pre-term jump of 0.233 (p 0.064).
- s2: Bring 2008 back with model-labelled landholders (stage 2, decision 0018): It needs LLM labelling, which is an owner step outside this campaign and needs the planner's go. It is not a fork.
- s2: Pre-term jump in the agreement already signed (at_risk, b -0.099, RI p 0.0325) as a validity question for H2: at_risk is predetermined, so this is a validity issue for H2's sample, not a new question. No library rule other than finite can read it, so a question fork would have no valid kill rule.

## Budget used

From the tick's ledger: max_explore_runs 2 of 2, max_model_jobs 6 of 10, max_pipeline_runs 0 of 0, max_tasks 2 of 2.

## Stops and blocks

What slowed the campaign down, counted by the tick from the ledger, the
issues, the plan and review comments, the pull requests and the runs. A fix
round is one agent review after the first.

### Blocks

| Step | Cause | Posted | Hours until unblocked |
| --- | --- | --- | --- |
| s7 | the agent review of bdf511ac3519 ended 'failure' without a verdict (run 47320438012) | 2026-12-04T11:04:15Z | 1.5 |

### Task steps with more than one plan or a fix round

None.

One plan and no fix round: s1, s3, s5, s7, s9.

### Run steps that took more than one run

None.

### Repairs

None.

### Time

Wall-clock time from `started` (2026-12-04T09:15:41Z) to the end of the work (`closeout:waiting:1`, 2026-12-04T12:53:42Z): 3.6 hours. The close-out then waited 4.5 hours for another campaign's close-out to merge (one close-out at a time), not counted here.

The three longest gaps between two ledger events:

| Hours | After | Before |
| --- | --- | --- |
| 0.9 | `s10:verdict` (2026-12-04T11:42:32Z) | `s7:unblocked:4c3484d6` (2026-12-04T12:34:34Z) |
| 0.5 | `s1:filed` (2026-12-04T09:16:54Z) | `s1:merged`, `s2:dispatched` (2026-12-04T09:43:56Z) |
| 0.3 | `s6:verdict` (2026-12-04T11:08:07Z) | `s10:dispatched`, `s9:merged` (2026-12-04T11:29:05Z) |

17 shorter gaps left out.

### Stops by cause

Every friction fact above, and the reason the campaign ended, with its cause
and category (`STOP_CAUSES` in `src/terrain/campaigns/closeout.py`).
"Needed you" says whether it waited for Gabriel; hours lost run until it was
unblocked, or until the work ended.

| Step | Fact | Cause | Category | Needed you | Posted | Hours lost |
| --- | --- | --- | --- | --- | --- | --- |
| s7 | block | the agent review gave no verdict (its guard refused the branch, or it never ran): the agent review of bdf511ac3519 ended 'failure' without a verdict (run 47320438012) | plumbing | yes | 2026-12-04T11:04:15Z | 1.5 |

## Checks not run

- Referee R5 was marked Not applicable in the review of step s1 (PR #736).
- Referee R5 was marked Not applicable in the review of step s3 (PR #748).
- Referee R5 was marked Not applicable in the review of step s5 (PR #755).
- Referee R5 was marked Not applicable in the review of step s7 (PR #762).
- Referee R5 was marked Not applicable in the review of step s9 (PR #767).

Every step finished and every kill rule was applied.

## Proposed harness changes (at most three)

### Notes added

None. The only stop is a plumbing stop (the s7 block), which goes to `harness/failure-log.md`, not into a note. No old note was merged or removed.

### Checks in code proposed

1. Friction fact: s7 was blocked for 1.5 hours because the agent review of bdf511ac3519 ended 'failure' without a verdict (run 47320438012). Check: when a review run ends in failure with no verdict, the tick re-runs the review once before it posts a block. File it would touch: `src/terrain/campaigns/tick.py`. This is a proposal only; nothing is applied here.

## Suggested next variants (not run)

These are suggestions only. None was run, and none is part of this campaign. They are the variants the tick refused or listed (see "Forks"):

- The gate at the other declared robustness bandwidth, h = 0.20. The tick listed it as a weaker test of the pre-term jump than h = 0.10.
- Bring 2008 back with model-labelled landholders (stage 2, decision 0018). It needs an owner step and the planner's go.
- A sample fork on Northeast or Legal Amazon races. It cannot run while the library rule `min_clusters` is unconfirmed.
- The pre-term jump in the agreement already signed (`at_risk`) as a validity question for H2. No library rule can read it.

## Decisions for Gabriel

The recommendations below are the agent's, not Gabriel's.

1. What status should idea 0017 take?
   - Option A: `promising`.
   - Option B: `parked`.
   - Option C: `dead`.
   - Agent's recommendation: option A, `promising`. The plan's own path (s2, s4) survived, and so did all three forks, so no kill rule was met. The caution is the placebo: the year before the election already jumps by 0.233 log points (randomisation p 0.064), more than the 0.15 effect the design is built to detect, and H1 itself is positive (b 0.066, RI p 0.191) against a predicted negative sign. Nothing here is a finding.
2. Whether to register a design for the confirmation half?
   - Option A: not yet.
   - Option B: yes, the s4 design (h = 0.135, log ITR per hectare, the declared controls).
   - Agent's recommendation: option A, not yet. The pre-election jump in the placebo and in `at_risk` (randomisation p 0.0325) is a validity question that is still open, and the main estimate is not distinguishable from zero. If Gabriel chooses option B, the registration must list every fork tried: f1, f2 and f3 (decision 0015, F10). This campaign has not touched the confirmation half.
3. Whether to open a follow-up campaign on the pre-election jump?
   - Option A: no.
   - Option B: yes, a new campaign that studies the pre-election jump in log ITR per hectare and in `at_risk`, with its own kill rules, before any registration.
   - Agent's recommendation: option B, yes. It would answer the one open validity question that decision 2 depends on. It would run on the exploration half only. Any later registration must list f1, f2 and f3.
