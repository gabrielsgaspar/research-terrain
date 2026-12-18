# Campaign 0045 report: Do allied towns get more of the deputy's Pix before the mayor's re-run? The close-race jump in January 2023 to September 2024 Pix, cycle B (post hoc)

What we tested: whether towns whose mayoralty the deputy's party narrowly won in 2020 got more of that deputy's Pix in January 2023 to September 2024, at the close-race cutoff, cycle B, on the exploration half only.
What happened: both run steps survived, and the declared jump was 0.386 (95% interval 0.253 to 0.519, randomisation p 0.0005), above the smallest effect worth knowing, 0.223.
What it means: on the exploration half the data are consistent with the idea, but the idea is post hoc and its rules were set after seeing related numbers, so nothing here is a finding and the numbers go to the confirmation list only.
Decisions for you: 3 decisions, the first being the idea's status, where the agent recommends `promising`.

## Summary

All four steps finished. Step s1 (task, #1013, PR #1020) built the gate script, after one fix round. Step s2 (PR #1024, run 48078892555) ran the gate and survived: no kill rule was met. Step s3 (task, #1026, PR #1028) built the main script. Step s4 (PR #1029, run 48094828505) ran it and survived: no kill rule was met, and the record's reading is "consistent".

The campaign took 2.9 hours from start to the end of the work, with no blocks and no repair. The idea is post hoc (R-POSTHOC). Nothing here is a finding.

## What ran

From the tick's ledger (`research/campaigns/0045-allied-pix-rerun/ledger.md`):

- s1 (task, #1013, PR #1020): done, merged.
- s2 (explore run, PR #1024, run 48078892555): done, survived. Record: `research/explore-runs/0043/48078892555.md`.
- s3 (task, #1026, PR #1028): done, merged.
- s4 (explore run, PR #1029, run 48094828505): done, survived. Record: `research/explore-runs/0043/48094828505.md`.

## Results and their limits

These are exploration-half results, and the idea is post hoc (R-POSTHOC). Nothing here is a finding. The numbers go to the confirmation list only. Sources: the gate record `research/explore-runs/0043/48078892555.md` and the main record `research/explore-runs/0043/48094828505.md`.

Gate (s2):

- Rows inside h = 7.5% with a population: 3971 in 806 races, 806 towns, 438 deputies (2058 on the win side, 1913 on the lose side).
- Rows with any Pix in January 2023 to September 2024 (both sides together): 467, against the floor of 150. Pix in 2023: 419; in January-September 2024: 137; Pix of budget years 2023-2024: 361; any individual money in the late window: 578.
- Validity (decision 0017): omnibus randomisation p 0.856, smallest p 0.283 (party_held_mayor).
- Lagged outcome, all individual money, January 2019 to September 2020: b 0.0469 (SE 0.0477), randomisation p 0.37, 3971 units, 806 races. `lagged.pre_fail` was 0.
- Power: lagged-outcome SE 0.0477, MDE 0.134 against the limit 0.178 (margin 0.599); 2021-2022 Pix SE 0.0515, MDE 0.144 (margin 0.646).

Main run (s4):

- Declared jump, Pix per inhabitant, January 2023 to September 2024: b 0.386 (SE 0.0678), 95% interval 0.253 to 0.519, randomisation p 0.0005, normal p 1.27e-08, 3971 units, 806 races. The record's reading is "consistent".
- Realised MDE 0.19 against the smallest effect worth knowing 0.223 (margin 0.852). The run is therefore not inconclusive on power.
- Reported, not tested: h = 5% b 0.415 (p 0.0005); h = 10% b 0.386 (p 0.0005); all individual money 0.353 (p 0.0005); new money (budget years 2023-2024) 0.267 (p 0.0005); Pix 2023 0.347 (p 0.0005); Pix January-September 2024 0.0823 (p 0.0275); extensive margin, late 0.107 (p 0.0005), 2023 0.101 (p 0.0005), 2024 0.0236 (p 0.029); early Pix (2021-01 to 2022-09) 0.226 (p 0.0005); late minus early 0.159 (SE 0.0656, p 0.014).
- Deputies seen in office in 2023-2024 (a proxy): in office 0.409 (SE 0.107, p 0.001) on 1733 rows; not in office 0.373 (SE 0.0835, p 0.0005) on 2238 rows.

Limits:

- One half of the municipalities, and a post-hoc idea: campaigns 0037 and 0042 read allied Pix jumps of 2021-2022 on these rows (records 47959494013 and 48049798562). Kill rules k2, k3, k4 and k5 of s2 and k2 of s4 were set after seeing (campaign file), so no step can count as passing a test.
- The outcome is mostly zeros: the share of rows inside h with no Pix in the late window is 0.882. The extensive-margin lines show that much of the jump is whether a town gets any Pix at all.
- The premium sits mostly in 2023 (0.347) rather than in January-September 2024 (0.0823). The record says the in-office split uses a proxy that misses some re-elected deputies.
- The early-window jump on the same rows is also positive (0.226), so part of the late jump may be carry-over of the same premium, not new targeting; the late-minus-early contrast is 0.159.

Unexplained differences:

- None found. `research/explore-runs/0043/48078892555.md` and `research/explore-runs/0043/48094828505.md` agree on every quantity they share: 3971 rows in 806 races and 438 deputies; in office 1733 rows, 147 deputies, 637 races; not in office 2238 rows, 291 deputies, 745 races; the 2021-2022 Pix SE 0.0515 in the gate's power table and the main run's early-Pix line; and `checks.gate_rows_gap` 0 in the main run.

## Kill rules applied

As the tick applied them to the run records (all outcomes match the Verdict column of the ledger: s2 survived, s4 survived):

- s2: k1 (Coverage: fewer than 150 cycle B rows inside h = 7.5% (win and lose sides pooled) have any Pix from the row's deputy in January 2023 to September 2024): `coverage.rows_late_pix < 150`, observed 467, not met
- s2: k2 (Decision 0017: the omnibus randomisation p of the estimator fitted to the six predetermined covariates, cycle B at h, is below 0.05 (set after seeing: campaign 0037's gate ran this test on rows that include these, p 0.956)): `validity.omnibus_p < 0.05`, observed 0.856071964017991, not met
- s2: k3 (Lagged outcome (decision 0017): the jump in ln(1 + amend_pre_total / population_m), cycle B at h, is above 0.1115 in absolute value and its randomisation p is below 0.05 (set after seeing: campaign 0011's gate read a pre-window money placebo on rows that include cycle B)): `lagged.pre_fail == 1`, observed 0, not met
- s2: k4 (Power at the gate (R-POWER with margin): 2.8016 x the municipality-clustered SE of that lagged-outcome fit (cycle B, h = 7.5%, deputy fixed effects) is above 0.178 (0.8 x 0.223) (set after seeing: the idea's pre-check computed it, 0.134)): `power.mde > 0.178`, observed 0.13357179614030354, not met
- s2: k5 (Honest power (wave 9: the larger MDE binds): 2.8016 x the municipality-clustered SE of the same model fitted to ln(1 + Pix of January 2021 to September 2022 / population_m), cycle B at h, is above 0.178 (set after seeing: record 45061701322 gives it on these rows, 0.144)): `power.mde_post_pix > 0.178`, observed 0.14415071170245025, not met
- s2: k6 (Some gate estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met
- s4: k1 (Power at the main run: the realised MDE, 2.8016 x the municipality-clustered SE of the late-window jump (cycle B, at h), is above 0.223; the run is inconclusive): `power.mde > 0.223`, observed 0.1898987028832637, not met
- s4: k2 (Against the idea: the 95% upper bound of the late-window jump (cycle B, at h) is below 0.223 (set after seeing: campaigns 0037 and 0042 read allied Pix jumps of 2021-2022 on these rows, records 47959494013 and 48049798562)): `contrast.ci_high < 0.223`, observed 0.5185277007775073, not met
- s4: k3 (Some main-run estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met

No rule was met, so s2 and s4 survived. Surviving is not a test: the rules that read numbers seen before were set after seeing.

## Budget used

Budget used: max_explore_runs 2 of 2, max_model_jobs 8 of 14, max_pipeline_runs 0 of 0, max_tasks 2 of 2.

## Stops and blocks

What slowed the campaign down, counted by the tick from the ledger, the
issues, the plan and review comments, the pull requests and the runs. A fix
round is one agent review after the first.

### Blocks

None.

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

Wall-clock time from `started` (2026-12-08T13:02:05Z) to the end of the work (`closeout:waiting:1`, 2026-12-08T15:56:58Z): 2.9 hours. The close-out then waited 245.2 hours for another campaign's close-out to merge (one close-out at a time), not counted here.

The three longest gaps between two ledger events:

| Hours | After | Before |
| --- | --- | --- |
| 1.1 | `s1:filed` (2026-12-08T13:07:58Z) | `s1:merged`, `s2:dispatched` (2026-12-08T14:13:31Z) |
| 0.8 | `s3:filed` (2026-12-08T14:43:31Z) | `s3:merged`, `s4:dispatched` (2026-12-08T15:32:33Z) |
| 0.4 | `s3:merged`, `s4:dispatched` (2026-12-08T15:32:33Z) | `closeout:waiting:1`, `s4:verdict` (2026-12-08T15:56:58Z) |

3 shorter gaps left out.

### Stops by cause

Every friction fact above, and the reason the campaign ended, with its cause
and category (`STOP_CAUSES` in `src/terrain/campaigns/closeout.py`).
"Needed you" says whether it waited for Gabriel; hours lost run until it was
unblocked, or until the work ended.

| Step | Fact | Cause | Category | Needed you | Posted | Hours lost |
| --- | --- | --- | --- | --- | --- | --- |
| s1 | fix round | a fix round: the first build or review did not pass: 1 fix round(s) | agent | no | - | - |

## Checks not run

- Referee R5 was marked Not applicable in the review of step s3 (PR #1028).

Every step finished and every kill rule was applied. The only item is the referee row above, marked "Not applicable" in the review named there.

## Proposed harness changes (at most three)

### Notes added

- [N036] (builder) Before the first commit of a gate script, test each key the campaign's rules read and each reported line the issue lists, then run ruff and pytest, so no fix round is needed. From: campaign 0045, s1 fix round. Added 2026-12-18.

To stay within the limit of 30 notes, N024 was removed: its text is word for word the text of N027 (the same advice for an explore script, from a later campaign), so N027 keeps it. The Scoreboard has one new row for 0045.

### Checks in code proposed

None. The one fix round (s1) is answered by note N036, and the campaign had no block, retry or repair.

## Suggested next variants (not run)

- A variant that keeps only new money (Pix of budget years 2023-2024, 0.267) and the 2023 year apart, with its rules set before reading, to separate new targeting from carry-over of 2021-2022 commitments. The late-minus-early contrast (0.159) and the early jump (0.226) point to some carry-over.
- A party-level variant (the party's 2022 deputies, not the 2018 deputy), as the idea names in its threats, since the deputy who wrote the Pix may have left office.

These are suggestions and were not run. The idea is post hoc, so any result would go to the confirmation list only.

## Decisions for Gabriel

The recommendations below are the agent's, not Gabriel's.

1. The idea's status (idea 0043). Options: `promising`, `parked`, `dead`. Recommended by the agent: `promising`. The main run survived with a power margin of 0.852 (realised MDE 0.19 against 0.223), and the jump (0.386) is above the smallest effect worth knowing. `parked` is defensible because the idea is post hoc, the rules were set after seeing related numbers, and the outcome is mostly zeros. `dead` is not supported: the upper bound (0.519) is far above 0.223.
2. Whether to prepare a registration for the confirmation half of this declared jump (cycle B, h = 7.5%, listing campaigns 0037, 0042 and 0045 as tried). Options: prepare it, do not prepare it. Recommended by the agent: prepare it, since the idea is post hoc and only the confirmation half can test it. This is yours alone: agents never write a registration under `confirm/`.
3. Whether to open a follow-up campaign on the new-money and 2023 lines (the first suggested variant). Options: open one, do not open one. Recommended by the agent: do not open one yet, until decision 2 is made, because the registration would fix the line and a variant on the exploration half adds forking paths.
