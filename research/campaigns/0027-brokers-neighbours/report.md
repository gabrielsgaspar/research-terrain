# Campaign 0027 report: Brokers on the ballot, follow-up: do health-claim candidacies fall after a SAMU base, once towns served from next door are dropped, in shares and in counts?

What we tested: whether health-claim candidacies fall after a town's first SAMU base once towns served from a neighbour's earlier base are dropped, in shares and in counts, on the exploration half only (idea 0026).
What happened: both plan steps (the gate s2 and the main run s4) were killed on power (0.44943892849459366 and 0.2565173500617798 against a limit of 0.25), and both forks survived (f1 at 0.24140550718636875, f2 at 0.1677197357333413).
What it means: the idea as first written met its kill criterion, the estimates on the exploration half are near zero or imprecise, and nothing here is a finding.
Decisions for you: 2 decisions, the first being the idea's status, where the agent recommends `promising`.

## Summary

Step s1 was a task (#786, PR #788) and built the gate script. Step s2 ran it (PR #791, run 47395777638) and was killed by k2 on power. Step s3 was a task (#807, PR #808) and built the main run for fork f1 of s2. Step s4 ran it (PR #813, run 47411876177) and was killed by k1 on power.

Two forks ran inside the envelope. Fork f1 (s5, s6) dropped the treated trend from the gate's placebo fit (run 47404692973) and survived (fork). Fork f2 (s7, s8) read the power from the Poisson count of health-claim candidacies (run 47545792756) and survived (fork). One fork was tried at s2 and one at s4. Nothing here is a finding.

## What ran

From the tick's ledger (`research/campaigns/0027-brokers-neighbours/ledger.md`):

- s1 (task, #786, PR #788): done, merged.
- s2 (explore run, PR #791, run 47395777638): done, killed. Record: `research/explore-runs/0026/47395777638.md`.
- s3 (task, #807, PR #808): done, merged.
- s4 (explore run, PR #813, run 47411876177): done, killed. Record: `research/explore-runs/0026/47411876177.md`.
- s5 (f1, task, #798, PR #801): done, merged.
- s6 (f1, explore run, PR #805, run 47404692973): done, survived (fork). Record: `research/explore-runs/0026/47404692973.md`.
- s7 (f2, task, #818, PR #822): done, merged.
- s8 (f2, explore run, PR #826, run 47545792756): done, survived (fork). Record: `research/explore-runs/0026/47545792756.md`.

## Results and their limits

These are exploration-half results. Nothing here is a finding. Idea 0026 was designed after campaign 0022's results were read (`research/ideas/0026-brokers-neighbours.md`, "Provenance"), so a pattern here is not a clean test. Sources: `research/explore-runs/0026/47395777638.md`, `research/explore-runs/0026/47411876177.md`, `research/explore-runs/0026/47404692973.md` and `research/explore-runs/0026/47545792756.md`.

Gate (s2, `research/explore-runs/0026/47395777638.md`), pre-period cycles only:

- Treated towns kept after the neighbour drop: 309 of 943 (stack 2016: 255 of 646; stack 2020: 21 of 122; stack 2024: 33 of 175).
- Placebo `placebo_post`: coef 0.0009193, se 0.002452, p 0.7079; n_obs 2958, towns 595. Placebo fail: 0.
- Power: baseline share of health claims 0.01528; minimum detectable effect 0.006866, or 0.4494 of the baseline. Too little power for the rule.

Main run (s4, `research/explore-runs/0026/47411876177.md`), without the treated trend:

- `diff`: coef -0.0001419, se 0.0014, p 0.9193, n_obs 4718, towns 595. Without the towns first treated in 2012: coef -3.658e-05, se 0.001741, p 0.9832.
- `share_health`: coef 0.0007447, se 0.001329, p 0.5755. `share_other`: coef 0.0008866, se 0.0005041, p 0.07913.
- Health count (Poisson): coef 0.07399, se 0.07806, p 0.3432. Other count: coef 0.3602, se 0.1615, p 0.02578. Triple difference: coef -0.2862, se 0.1733, p 0.09862.
- Minimum detectable effect 0.003919, or 0.2565 of the baseline: just over the limit of 0.25.

Fork f1 (s6, `research/explore-runs/0026/47404692973.md`), gate placebo without the treated trend:

- `placebo_post`: coef 0.001711, se 0.001317, p 0.1945; same 309 treated towns and n_obs 2958. Minimum detectable effect 0.003688, or 0.2414 of the baseline. It passed the rule (0.25) by a small margin.

Fork f2 (s8, `research/explore-runs/0026/47545792756.md`), power from the health count:

- Health count ATT: coef 0.08356, se 0.05538, p 0.1313, n_obs 8399. Detectable proportional change 0.1677.
- `diff`: coef 0.0005038, se 0.0009458, p 0.5944, n_obs 11348, towns 1192. `share_health`: coef 0.001413, p 0.1153. `share_other`: coef 0.0009092, p 0.008706.
- Other count: coef 0.2878, p 0.00797. Triple difference: coef -0.2042, se 0.117, p 0.081.

Reading: no estimate of a fall in health-claim candidacies after a SAMU base shows up. The main estimates on `diff` are near zero (p 0.9193 and p 0.5944), the health share goes up rather than down in both main runs (0.0007447 and 0.001413), and the triple difference in counts is negative but not clear (p 0.09862 and p 0.081). Only the power rule moved between runs: 0.4494, 0.2565, 0.2414, 0.1677.

Limits:

- Only the first ring of neighbours is dropped, the kept towns are not all towns, there are three pre-period points, and a ballot name is a public claim, not the practice (both main-run records, "Limits").
- Each fork is one of the forks tried at its point. A pass among forks is weaker evidence than one test set in advance.
- A fork's result is not a finding.

Unexplained differences:

- Sample of the main run and its fork f2. The records say f2 differs from the parent only in the power block, but the samples differ:
  - Kept treated towns: cohort 2016 255, 2020 21, 2024 33 (309 in the gate) in `research/explore-runs/0026/47411876177.md`; cohort 2016 399, 2020 46, 2024 69 in `research/explore-runs/0026/47545792756.md`.
  - Clusters in the main fit: 595 in `research/explore-runs/0026/47411876177.md`; 1192 in `research/explore-runs/0026/47545792756.md`.
  - `diff` n_obs: 4718 and 11348; towns: 595 and 1192. Without the towns first treated in 2012: n_obs 4023 and 10338, towns 456 and 990. Same two paths.
  - Neither record states the cause. This report does not know it.
- Baseline share of health claims in kept treated towns at e = -4: 0.01528 (mean count 1.354) in `research/explore-runs/0026/47411876177.md`; 0.01498 (mean count 1.415) in `research/explore-runs/0026/47545792756.md`. It follows from the sample difference above, but the records do not say so.
- Health count Poisson fit: coef 0.07399, se 0.07806, n_obs 3679 in `research/explore-runs/0026/47411876177.md`; coef 0.08356, se 0.05538, n_obs 8399 in `research/explore-runs/0026/47545792756.md`. The other count (n_obs 1683 and 3960) and the triple difference (n_obs 5362 and 12359) differ the same way, in the same two paths.
- Standard error of the placebo: 0.002452 in `research/explore-runs/0026/47395777638.md` and 0.001317 in `research/explore-runs/0026/47404692973.md`. Explained: fork f1 drops the treated trend, and the records give the same sample (309 treated towns, n_obs 2958, towns 595).
- Minimum detectable effect as a share of the baseline: 0.4494 (gate) and 0.2565 (main run) in `research/explore-runs/0026/47395777638.md` and `research/explore-runs/0026/47411876177.md`. The gate reads the placebo's se, the main run reads the main ATT's se, so they are two different standard errors by design.

## Kill rules applied

As the tick applied them to the run records (all outcomes match the Verdict column of the ledger):

- s2: k1 (Fewer than 300 exploration-half towns first treated 2012-2023 are left after towns that border a town with an earlier SAMU unit are dropped): `k1.towns_treated_clean < 300`, observed 309, not met
- s2: k2 (The minimum detectable effect at 80% power (5%, two-sided) is above 25% of the outcome's baseline mean): `power.mde_share > 0.25`, observed 0.44943892849459366, met: the step is killed
- s2: k3 (The placebo coefficient of the main specification (false treatment at e = -4, pre-period cycles only, with the treated trend) is larger in absolute value than the minimum detectable effect and its p is below 0.05): `placebo.fail == 1`, observed 0, not met
- s2: k4 (Some estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met
- s4: k1 (The minimum detectable effect at 80% power (5%, two-sided) is above 25% of the outcome's baseline mean): `power.mde_share > 0.25`, observed 0.2565173500617798, met: the step is killed
- s4: k2 (Some estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met
- s6: k1 (Fewer than 300 exploration-half towns first treated 2012-2023 are left after towns that border a town with an earlier SAMU unit are dropped): `k1.towns_treated_clean < 300`, observed 309, not met
- s6: k2 (The minimum detectable effect at 80% power (5%, two-sided) is above 25% of the outcome's baseline mean): `power.mde_share > 0.25`, observed 0.24140550718636875, not met
- s6: k3 (The placebo coefficient of the main specification (false treatment at e = -4, pre-period cycles only, with the treated trend) is larger in absolute value than the minimum detectable effect and its p is below 0.05): `placebo.fail == 1`, observed 0, not met
- s6: k4 (Some estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met
- s8: k1 (The minimum detectable effect at 80% power (5%, two-sided) is above 25% of the outcome's baseline mean): `power.mde_share > 0.25`, observed 0.1677197357333413, not met
- s8: k2 (Some estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met

The verdicts are: s2 killed, s4 killed, s6 survived (fork), s8 survived (fork), as in the ledger.

## Forks

The variants this campaign ran inside its envelope (decision 0015), how many
were tried at each fork point, and those refused or only suggested.

### Forks table

| Fork | Parent step | Type | What changed | Why | Steps | Verdict | The numbers its kill rules read |
| --- | --- | --- | --- | --- | --- | --- | --- |
| f1 | s2 | spec | The specification of the gate's placebo fit: the regressor trend_treated is dropped, so the fit is diff ~ placebo_post \| stack^cd_ibge + stack^cycle; the sample, the neighbour drop, the outcome, the f | Run 47395777638 killed s2 on power alone: minimum detectable effect 0.006866, or 0.4494 of the baseline share 0.01528, from a placebo se of 0.002452. The other rules held: 309 towns kept, placebo coe… | s5, s6 | survived (fork) | k1 (Fewer than 300 exploration-half towns first treated 2012-2023 are left after towns that border a town with an earlier SAMU unit are dropped): `k1.towns_treated_clean < 300`, observed 309, not met; k2 (The minimum detectable effect at 80% power (5%, two-sided) is above 25% of the outcome's baseline mean): `power.mde_share > 0.25`, observed 0.24140550718636875, not met; k3 (The placebo coefficient of the main specification (false treatment at e = -4, pre-period cycles only, with the treated trend) is larger in absolute value than the minimum detectable effect and its p is below 0.05): `placebo.fail == 1`, observed 0, not met; k4 (Some estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met |
| f2 | s4 | measure | The outcome on which the main run's power is computed: the Poisson count of health-claim candidacies (the parent's existing count fit on n_health, coefficient of treat_post, as a proportional effect) | Run 47411876177 killed s4 only on power: 2.8 x se 0.0014 on diff = 0.003919, or 0.2565 of the baseline health share 0.01528, just over the rule's limit. The same record reports the health count by Po… | s7, s8 | survived (fork) | k1 (The minimum detectable effect at 80% power (5%, two-sided) is above 25% of the outcome's baseline mean): `power.mde_share > 0.25`, observed 0.1677197357333413, not met; k2 (Some estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met |

Fork f1 adopted s3 to s4 after s2 was killed.

### How many were tried

- s2: 1 proposed, 0 refused by the envelope check, 1 ran, 1 survived.
- s4: 1 proposed, 0 refused by the envelope check, 1 ran, 1 survived.

A pass among several variants is weaker evidence than one test set in advance: each
fork that survived is one of the number tried at its point, on the exploration half.

### Refused and suggested variants

- s2: Gate with controls kept unless a neighbour had a unit before the stack's cohort vote G (rather than by the window's last: Moving from 320 to up to 1,779 controls in stack 2016 lowers the placebo se by only about 20% (1/255 + 1/320 against 1/255 + 1/1779), which leaves the detectable effect near 0.3…
- s2: Sample fork: the 2016 stack only, or towns by baseline size: The library rule min_clusters is still confirmed: false, so no sample fork can run (decision 0015, F6). Restricting the sample would also lower precision, and precision is what killed the step.
- s2: Gate on the count outcome: a Poisson placebo of the long-frame triple difference: The baseline is about one health claim per town and cycle. With a second-difference placebo on 309 treated towns, the log-point se would be near 0.18, a detectable effect above 0.5, so it cannot change the decision. T…
- s2: Second-ring neighbour drop, or a coverage-radius drop: It would drop more towns, below the 309 left now and near the 300 floor, and lower power further. A radius needs base coordinates that the CNES files do not give.
- s4: Main run with the health-claim share (share_health) as the outcome the power rule reads: Run 47411876177 already shows its se (0.001329, about 0.244 of the baseline). A second fork on the same data would be another foreseeable pass that adds forking paths and no information beyond the count fork, s…
- s4: Drop towns two borders from an earlier SAMU base (second ring): The record names this limit, but a second ring would shrink the sample further below where the main run already lacks power. It needs a new neighbour build (a pipeline task and run), which is not worth spending at a point killed on pow…

Next to each fork that survived: f1 is 1 fork tried at s2, and f2 is 1 fork tried at s4. A fork's result is never a finding.

## Budget used

From the tick's ledger: max_explore_runs 2 of 2, max_model_jobs 6 of 10, max_pipeline_runs 0 of 0, max_tasks 2 of 2.

## Stops and blocks

What slowed the campaign down, counted by the tick from the ledger, the
issues, the plan and review comments, the pull requests and the runs. A fix
round is one agent review after the first.

### Blocks

| Step | Cause | Posted | Hours until unblocked |
| --- | --- | --- | --- |
| s7 | the agent review of 32c08de0823e ended 'failure' without a verdict (run 47419731102) | 2026-12-05T00:12:03Z | 16.9 |

### Task steps with more than one plan or a fix round

None.

One plan and no fix round: s1, s3, s5, s7.

### Run steps that took more than one run

None.

### Repairs

None.

### Time

Wall-clock time from `started` (2026-12-04T17:53:08Z) to the end of the work (`closeout:waiting:1`, 2026-12-05T17:23:29Z): 23.5 hours. The close-out then waited 14.0 hours for another campaign's close-out to merge (one close-out at a time), not counted here.

The three longest gaps between two ledger events:

| Hours | After | Before |
| --- | --- | --- |
| 16.9 | `s7:blocked:0f75852e` (2026-12-05T00:12:03Z) | `s7:merged`, `s7:unblocked:0f75852e`, `s8:dispatched` (2026-12-05T17:05:36Z) |
| 3.9 | `s7:filed` (2026-12-04T20:15:35Z) | `s7:blocked:0f75852e` (2026-12-05T00:12:03Z) |
| 0.5 | `s5:filed` (2026-12-04T18:37:31Z) | `s5:merged`, `s6:dispatched` (2026-12-04T19:05:52Z) |

15 shorter gaps left out.

### Stops by cause

Every friction fact above, and the reason the campaign ended, with its cause
and category (`STOP_CAUSES` in `src/terrain/campaigns/closeout.py`).
"Needed you" says whether it waited for Gabriel; hours lost run until it was
unblocked, or until the work ended.

| Step | Fact | Cause | Category | Needed you | Posted | Hours lost |
| --- | --- | --- | --- | --- | --- | --- |
| s7 | block | the agent review gave no verdict (its guard refused the branch, or it never ran): the agent review of 32c08de0823e ended 'failure' without a verdict (run 47419731102) | plumbing | yes | 2026-12-05T00:12:03Z | 16.9 |

## Checks not run

- Referee R5 was marked Not applicable in the review of step s1 (PR #788).
- Referee R5 was marked Not applicable in the review of step s5 (PR #801).

## Proposed harness changes (at most three)

### Notes added

None. The only stop by cause is the s7 block, whose category is plumbing: it is the harness's fault and goes to `harness/failure-log.md`, not to a note. No old note was merged or removed.

### Checks in code proposed

- Friction fact: s7 blocked for 16.9 hours because the agent review of 32c08de0823e ended 'failure' without a verdict (run 47419731102). Check: when the agent review ends without a verdict, it should be re-run once by code before the step blocks. File it would touch: `.github/workflows/agent-review.yml`.

## Suggested next variants (not run)

These are suggestions only. None was run, and none is part of this campaign. They are the variants the tick refused or listed (see "Forks"):

- Gate with controls kept unless a neighbour had a unit before the stack's cohort vote G. The record expects it to lower the placebo se by only about 20%.
- A sample fork (the 2016 stack only, or towns by baseline size). It waits until the library rule `min_clusters` is confirmed.
- A Poisson placebo of the long-frame triple difference. The record expects a detectable effect above 0.5, so it cannot change the decision.
- A second-ring neighbour drop or a coverage-radius drop. It would leave fewer than the 309 treated towns now kept, and a radius needs base coordinates the CNES files do not give. A second ring also needs a new neighbour build (a pipeline task and run).
- The main run with the health-claim share as the outcome the power rule reads. The record sees it as a foreseeable pass that adds forking paths.

## Decisions for Gabriel

The recommendations below are the agent's, not Gabriel's.

1. What status should idea 0026 take?
   - Option A: `promising`.
   - Option B: `parked`.
   - Option C: `dead`.
   - Agent's recommendation: option A, `promising`. The idea as first written met its kill criterion; the surviving variants are f1 and f2. Both plan steps were killed on power (0.44943892849459366 and 0.2565173500617798), and both forks passed it (0.24140550718636875 and 0.1677197357333413), so `dead` does not fit. The evidence is weak: the main estimates are near zero (`diff` p 0.9193 and p 0.5944), the health share goes up rather than down, the samples of the main run and fork f2 differ for a reason the records do not give (see "Unexplained differences"), and each fork is one of one tried at its point. Nothing here is a finding.
2. Whether to register a design for the confirmation half?
   - Option A: no.
   - Option B: yes, one design, the main run with the health count as the power measure (fork f2).
   - Agent's recommendation: option A, no, until the sample difference between the main run and fork f2 is explained. At most one design is recommended for the confirmation half, and if one is registered later, its registration must list every fork tried: f1 and f2 (decision 0015, F10). This campaign has not touched the confirmation half.
