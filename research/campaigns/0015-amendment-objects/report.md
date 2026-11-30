# Campaign 0015 report: What allied towns get: amendment money by instrument and by the declared use of Pix

What we tested: whether, in close mayoral races on the exploration half, deputies send allied towns more amendment money by instrument (Pix, health, tied) and by the declared use of Pix (visible, services, fungible), using a gate run, a main run and one fork of the main run.
What happened: the gate (s3) survived, the main run (s5) was killed because one estimate was not finite (k2), and fork f1 (s7), which dropped that line, survived with every rule not met.
What it means: on the exploration half the Pix premium is large and the Pix first stage is strong in the visible group only, but the idea as first written met its kill rule and nothing here is a finding.
Decisions for you: 3 decisions, the first being the idea's status, where the agent recommends `promising`.

## Summary

Step s1 built the data (PR #474, run 45054817886). Step s2 and s4 were tasks (#473, PR #475 and #478, PR #479). Step s3 ran the gate (PR #477, run 45058610219). It passed every kill rule: kappa on groups 0.9501, cross-validated macro-F1 on groups 0.8019 (limit 0.8), 0.9113 of Pix value with a plan, Pix first-stage F 43.4, and no pre-trend failure. Step s5 ran the main run (PR #480, run 45061701322) and was killed by k2: the no_plan Poisson fit in cycle C had 0 rows, so b, se and p were null. Fork f1 (s6 and s7, PR #513 and #517, run 46428349852) fitted the no_plan line by the linear fit only and survived. The first-written idea met its kill rule; only the fork survived. A fork's result is never a finding, and nothing here is a finding.

## What ran

From the tick's ledger (`research/campaigns/0015-amendment-objects/ledger.md`):

- s1 (pipeline run, PR #474, run 45054817886): done, recorded.
- s2 (task, #473, PR #475): done, merged.
- s3 (explore run, PR #477, run 45058610219): done, survived. Record: `research/explore-runs/0013/45058610219.md`.
- s4 (task, #478, PR #479): done, merged.
- s5 (explore run, PR #480, run 45061701322): done, killed. Record: `research/explore-runs/0013/45061701322.md`.
- s6 (f1, task, #482, PR #513): done, merged.
- s7 (f1, explore run, PR #517, run 46428349852): done, survived (fork). Record: `research/explore-runs/0013/46428349852.md`.

## Results and their limits

These are exploration-half results. Nothing here is a finding. A result from the exploration half is a reason to register a design, not a conclusion. The idea was formed after campaign 0011's gate and main run and uses the same exploration half and the same 7.5% window, so this is a further look at data already analysed. Sources: `research/explore-runs/0013/45058610219.md`, `research/explore-runs/0013/45061701322.md` and `research/explore-runs/0013/46428349852.md`.

Gate (s3, `research/explore-runs/0013/45058610219.md`), h = 7.5%:

- Rows at h: 8371 in 1429 races (B 3971, C 4400).
- Measure: kappa on groups 0.95; cross-validated macro-F1 on groups 0.802; share of Pix reais with a plan 0.911 for the smaller of B and C (B 0.911, C 0.961).
- Pix first stage, B and C pooled: b 0.27 (se 0.0409), randomisation p 0.0005, F 43.4. At 5%: b 0.275 (se 0.0504), F 29.9.
- Placebo, cycle C: pre window b 0.018 (se 0.0529), randomisation p 0.745; post window b 0.317 (se 0.0638). The ratio of pre to post is 0.0569.

Main run (s5, `research/explore-runs/0013/45061701322.md`), 13809 rows in 2300 races (A 5438, B 3971, C 4400):

- Declared estimates (Poisson, Holm over three): Pix minus tied b 1.04 (se 0.427), 182%, raw p 0.0153, Holm p 0.0458, 8408 rows; visible minus fungible b -0.805 (se 1.13), -55.3%, raw p 0.474, Holm p 0.474, 5355 rows; health C minus A b 1.29 (se 0.632), 263%, raw p 0.0414, Holm p 0.0829, 5126 rows.
- The point estimates lean toward broker payment (visible minus fungible below 0 and Pix minus tied above 0). The interval of visible minus fungible is 4.41 log points wide and that of Pix minus tied 1.68.
- Pix by declared use, linear first stage F, pooled B and C: visible 41.5, services 1.75, fungible 3.72. One group has F of at least 10.
- The run was killed by k2: `pix_groups.no_plan.poisson.C` has n 0 and b, se and p null. The pooled no_plan fit shows a premium of 2.75e+65 percent and B shows p 0 with n 119: these are degenerate fits, not results.

Fork f1 (s7, `research/explore-runs/0013/46428349852.md`): the same declared estimates as the main run (Pix minus tied b 1.04, Holm p 0.0458; visible minus fungible b -0.805, Holm p 0.474; health C minus A b 1.29, Holm p 0.0829), with `estimates.finite` True and `first_stage.n_strong` 1. The no_plan line is linear only: pooled b 0.0117 (se 0.00759), F 2.37. It is one of one tried at s5 (see "Forks").

Limits:

- One half of the municipalities and one run per step.
- The classes are declared use, not spending (decision 0018), and many plans were filed after the Supreme Court's order. The classifier is imperfect, and its errors are not corrected on the exploration half.
- The classifier's macro-F1 (0.802) passes its limit of 0.8 by 0.002.
- The cycle C pre window spans the Supreme Court Pix rulings of August and December 2024.
- The services and fungible groups are thin: their Poisson intervals are very wide (for example services pooled [3.04, 3.69e+03] percent), so only the visible group supports any reading.
- Three declared estimates were tested together; health C minus A (Holm p 0.0829) does not pass the 0.05 mark after adjustment. The fork is one of one tried at its point.

Unexplained differences (each pair is from the run records; none is resolved here):

- Rows in the pooled B and C sample: 8371 in the gate (`research/explore-runs/0013/45058610219.md`, B 3971 and C 4400) against 8408 rows for pix_minus_tied in the main run (`research/explore-runs/0013/45061701322.md`) and in the fork (`research/explore-runs/0013/46428349852.md`). The main run and fork both give B 3971 and C 4400 at h, which adds to 8371. The records do not say why the Poisson estimate uses 8408 rows. A difference in definitions (stacked Pix and tied rows) is possible; no record says so.
- The no_plan line differs between the main run and the fork by design: the main run has Poisson fits (pooled n 294, B n 119, C n 0) and the fork has the linear fit only. Both records give the same linear numbers (pooled b 0.0117, B 0.00264, C 0.0217).

## Kill rules applied

As the tick applied them to the run records (all outcomes match the Verdict column of the ledger):

- s3: k1 (Cohen's kappa on groups between the two labelling passes is below 0.70): `measure.kappa_groups < 0.7`, observed 0.9501, not met
- s3: k2 (The classifier's cross-validated macro-F1 on groups is below 0.80): `measure.cv_macro_f1_groups < 0.8`, observed 0.8019185766590397, not met
- s3: k3 (Less than 85% of exploration-half post-window Pix value has a matched work plan, in cycle B or C (the smaller of the two)): `measure.pix_value_with_plan < 0.85`, observed 0.9112505084201729, not met
- s3: k4 (The Pix first stage (ln(1 + reais per inhabitant), post window, cycles B and C pooled, at h) has a municipality-clustered F below 10): `first_stage.f_cluster < 10`, observed 43.427727995907844, not met
- s3: k5 (In cycle C the pre-window Pix jump is more than half the post-window one and its randomisation p is below 0.05): `placebo.pre_fail == 1`, observed 0, not met
- s3: k6 (Some estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met
- s5: k1 (None of the three Pix groups (visible, services, fungible) has a municipality-clustered F of at least 10): `first_stage.n_strong < 1`, observed 1, not met
- s5: k2 (Some estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed False, met: the step is killed
- s7: k1 (None of the three Pix groups (visible, services, fungible) has a municipality-clustered F of at least 10): `first_stage.n_strong < 1`, observed 1, not met
- s7: k2 (Some estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met

The verdicts are: s3 survived, s5 killed, s7 survived (fork), as in the ledger.

## Forks

The variants this campaign ran inside its envelope (decision 0015), how many
were tried at each fork point, and those refused or only suggested.

### Forks table

| Fork | Parent step | Type | What changed | Why | Steps | Verdict | The numbers its kill rules read |
| --- | --- | --- | --- | --- | --- | --- | --- |
| f1 | s5 | spec | models fitted: the descriptive pix_groups.no_plan line is estimated by the linear log_pc fit only; its three Poisson fits (B, C, pooled_bc) are not run | Run 45061701322 was killed by k2 alone. The only non-finite value is pix_groups.no_plan.poisson.C: n_obs 0, with b, se and p written as null. The other no_plan Poisson fits are degenerate: B has b 19… | s6, s7 | survived (fork) | k1 (None of the three Pix groups (visible, services, fungible) has a municipality-clustered F of at least 10): `first_stage.n_strong < 1`, observed 1, not met; k2 (Some estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met |

No fork adopted the plan's skipped steps.

### How many were tried

- s3: 0 proposed, 0 refused by the envelope check, 0 ran, 0 survived.
- s5: 1 proposed, 0 refused by the envelope check, 1 ran, 1 survived.

A pass among several variants is weaker evidence than one test set in advance: each
fork that survived is one of the number tried at its point, on the exploration half.

Fork f1 survived (fork): 1 fork tried at s5. A fork's result is never a finding.

### Refused and suggested variants

- s3: Keep the whole fork envelope for fork point s5: the brief's variants (specificity 0 vs 2 as the measure, plans filed bef: s3 makes no class or group estimate, so these variants cannot be posed at this point. A fork here would also use up the campaign-wide fork budget that s5 needs.
- s3: Firm up the classifier: label a third sample so cross-validated macro-F1 on groups no longer passes by 0.002: This changes the committed labels in data/reference/ and the amendments_objects build. That is an owner PR (the campaign file says so), not a fork: forks get no pipeline runs and cannot cha…
- s5: Pix by predicted specificity (spec0, spec1, spec2) instead of visible, services and fungible (Gabriel's non-binding vari: With the parent's no_plan Poisson line kept unchanged, it would be killed by the same empty cycle C cell (n_obs 0 in run 45061701322), so the run would say nothing about specifi…
- s5: Plans filed before against after the Supreme Court's order (Legado against regular): Same empty-cell problem as above. Also, legacy_share_rows is 0.97-1.00 for 2020-2024 and 0.0 for 2025-2026 in run 45061701322, so filing type almost coincides with cycle (B against C). The cycle split is already re…
- s5: Each plan class on its own (nine classes): Same empty-cell problem. Several classes hold only 1-3% of plan value (eventos, saude, educ_social), so their Poisson fits would probably hit the same separation as no_plan. Better as a descriptive table in a later campaign.
- s5: Fungible without no_plan (custeio_admin + vago + misto) in visible_minus_fungible: The cleaner measure of fungible use, but it changes a declared estimate, and the parent's no_plan Poisson line would still be fitted on the same rows. That is two differences, or a guaranteed k2 kill. A suggestion fo…

## Budget used

From the tick's ledger: max_explore_runs 2 of 2, max_model_jobs 6 of 30, max_pipeline_runs 1 of 2, max_tasks 2 of 2.

## Stops and blocks

What slowed the campaign down, counted by the tick from the ledger, the
issues, the plan and review comments, the pull requests and the runs. A fix
round is one agent review after the first.

### Blocks

| Step | Cause | Posted | Hours until unblocked |
| --- | --- | --- | --- |
| s6 | an agent stopped and labelled it needs-human | 2026-11-22T20:29:05Z | 22.4 |
| s6 | PR #483 was closed without merging | 2026-11-23T18:55:31Z | 13.2 |

### Task steps with more than one plan or a fix round

| Step | Plans posted | Fix rounds | Model jobs |
| --- | --- | --- | --- |
| s6 | 2 | 0 | 2 |

One plan and no fix round: s2, s4.

### Run steps that took more than one run

None.

### Repairs

None.

### Time

Wall-clock time from `started` (2026-11-22T18:23:36Z) to `finished` (2026-11-30T13:32:51Z): 187.2 hours.

The three longest gaps between two ledger events:

| Hours | After | Before |
| --- | --- | --- |
| 149.3 | `s6:unblocked:e47b9136` (2026-11-24T08:07:55Z) | `s6:merged`, `s7:dispatched` (2026-11-30T13:26:03Z) |
| 22.4 | `s6:blocked:8179481b` (2026-11-22T20:29:05Z) | `s6:blocked:e47b9136`, `s6:unblocked:8179481b` (2026-11-23T18:55:31Z) |
| 13.2 | `s6:blocked:e47b9136`, `s6:unblocked:8179481b` (2026-11-23T18:55:31Z) | `s6:unblocked:e47b9136` (2026-11-24T08:07:55Z) |

13 shorter gaps left out.

### Stops by cause

Every friction fact above, and the reason the campaign ended, with its cause
and category (`STOP_CAUSES` in `src/terrain/campaigns/closeout.py`).
"Needed you" says whether it waited for Gabriel; hours lost run until it was
unblocked, or until the work ended.

| Step | Fact | Cause | Category | Needed you | Posted | Hours lost |
| --- | --- | --- | --- | --- | --- | --- |
| s6 | block | an agent stopped and asked for a person (needs-human): an agent stopped and labelled it needs-human | agent | yes | 2026-11-22T20:29:05Z | 22.4 |
| s6 | block | a pull request was closed without merging: PR #483 was closed without merging | plumbing | yes | 2026-11-23T18:55:31Z | 13.2 |
| campaign | end | a kill rule ended the campaign: a kill rule stopped it | design | no | 2026-11-30T13:32:51Z | - |
| s6 | extra plan | more than one plan: the first was not usable: 2 plans posted | spec | no | - | - |

## Checks not run

- Referee R5 was marked Not applicable in the review of step s2 (PR #475).
- Referee R5 was marked Not applicable in the review of step s4 (PR #479).

Every step finished and every kill rule was applied. The tick's list gives no reason beyond the row being marked "Not applicable" in the review of each task step.

## Proposed harness changes (at most three)

### Notes added

Three notes were added to `research/agent-notes.md`. No old note was merged or removed (the file now holds 11 of at most 30).

- [N014] (builder) When a task stops, post the one input a person must give, so the first stop is not followed by a second plan. From: campaign 0015, s6 stopped for a person for 22.4 hours. Added 2026-11-30.
- [N015] (planner) For a task whose first plan was not usable, name in the second plan what changed from the first, so the build starts from one clear list. From: campaign 0015, s6 had 2 plans. Added 2026-11-30.
- [N016] (design) Before a run step, check that every cell a fit needs has rows in the data; an empty cell gives a non-finite value and ends the step. From: campaign 0015, s5 ended on one empty cell (no_plan, cycle C). Added 2026-11-30.

The plumbing stop (PR #483 closed without merging, 13.2 hours) goes to `harness/failure-log.md`, not to a note.

### Checks in code proposed

None.

## Suggested next variants (not run)

These are suggestions only. None was run, and none is part of this campaign. They are the variants the tick refused or listed (see "Forks"):

- Pix by predicted specificity (spec0, spec1, spec2) instead of visible, services and fungible, with the no_plan Poisson line replaced by the linear fit as in f1.
- Plans filed before against after the Supreme Court's order (Legado against regular). The filing type almost coincides with the cycle, so it adds little.
- Each plan class on its own (nine classes), as a descriptive table.
- Fungible without no_plan in visible minus fungible. It changes a declared estimate, so it is a new design, not a fork.
- Firm up the classifier with a third labelled sample. This changes `data/reference/` and the build, so it is an owner PR.

## Decisions for Gabriel

The recommendations below are the agent's, not Gabriel's.

1. What status should idea 0013 take?
   - Option A: `promising`.
   - Option B: `parked`.
   - Option C: `dead`.
   - Agent's recommendation: option A, `promising`. The idea as first written met its kill criterion; the surviving variant is f1. `dead` does not apply, because the fork survived. Nothing here is a finding. `parked` is the close alternative: only the visible group has a strong Pix first stage, and the classifier passed its limit by 0.002.
2. Whether to register one design for the confirmation half?
   - Option A: no, not yet.
   - Option B: yes, register the design of fork f1 (the main run with the no_plan line fitted by the linear fit only).
   - Agent's recommendation: option B, if Gabriel accepts `promising`. Its registration must list every fork tried (decision 0015, F10): f1, one fork tried at s5. Registering is Gabriel's step, not an agent's, and this campaign has not touched the confirmation half. Option A is reasonable if he wants the classifier firmed up first.
3. Whether to open a follow-up campaign for the suggested variants?
   - Option A: no.
   - Option B: yes, a short campaign for Pix by predicted specificity and for the classifier's third labelled sample.
   - Agent's recommendation: option A, until decisions 1 and 2 are settled. The variants are not needed for a registration, and the classifier change needs an owner PR first.
