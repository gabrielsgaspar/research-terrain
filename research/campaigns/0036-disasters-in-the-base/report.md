# Campaign 0036 report: Disasters in the base: do federal deputies name, pay and win votes in their base towns after extreme rain?

What we tested: whether a federal deputy's speeches name a base town more in a year with extreme rain there, against the same deputy's unshocked base towns, with money and votes as secondary outcomes, on the exploration half only.
What happened: the gate survived (MDE share 0.1689), and the main run was killed by its precise-null rule, with an attention effect of -0.04668 of the base rate (95% interval -0.1974 to 0.104) against 0.25 worth knowing.
What it means: on the exploration half a shock year does not raise how often a deputy names the town, and the design could see a quarter of the base rate, but nothing here is a finding.
Decisions for you: 3 decisions, the first being the idea's status, where the agent recommends `dead`.

## Summary

All six steps finished. Step s1 (task, #910, PR #914) built the panel. Step s2 (pipeline run 47948114889, PR #920) built the data and was recorded. Step s3 (task, #917, PR #923) built the gate script. Step s4 (PR #926, run 47956958485) ran the gate and survived: no kill rule was met. Step s5 (task, #928, PR #930) built the main script. Step s6 (PR #952, run 47986457836) ran it and was killed by k2, the precise-null rule: the 95% upper bound of the attention effect was 0.10402952793469278 of the base rate, below 0.25.

The campaign took 6.3 hours, with no blocks and no repair. Three task steps needed fix rounds (s1 2, s3 1, s5 2). Nothing here is a finding.

## What ran

From the tick's ledger (`research/campaigns/0036-disasters-in-the-base/ledger.md`):

- s1 (task, #910, PR #914): done, merged.
- s2 (pipeline run, PR #920, run 47948114889): done, recorded.
- s3 (task, #917, PR #923): done, merged.
- s4 (explore run, PR #926, run 47956958485): done, survived. Record: `research/explore-runs/0035/47956958485.md`.
- s5 (task, #928, PR #930): done, merged.
- s6 (explore run, PR #952, run 47986457836): done, killed. Record: `research/explore-runs/0035/47986457836.md`.

## Results and their limits

These are exploration-half results. Nothing here is a finding. Sources: the gate record `research/explore-runs/0035/47956958485.md` and the main record `research/explore-runs/0035/47986457836.md`.

Gate (s4):

- Pair-years with speech and a known shock: 82128. Base rate of a mention in 2011-2014 (pre.base): 0.03447. MDE share of the base rate 0.1689 against 0.25 (the idea's projection was 0.167).
- Deputy link: smallest speech share 0.9925 against 0.9. Rain coverage: 0.9997 against 0.95.
- Money pre-check: base 0.1702, MDE share 0.06497 against 0.25. Vote pre-check: MDE 0.732 pp against 1.0 pp. Both are reported only.

Main run (s6):

- Attention (primary): a shock year changes the chance that the deputy mentions the town by -0.001689 (SE 0.002782, p 0.5438) on a base rate of 0.03618. N 82128 pair-years, 27051 pairs, 1001 deputies.
- As a share of the base rate: -0.04668, 95% interval -0.1974 to 0.104, against 0.25 worth knowing. The realised MDE share is 0.2153.
- Money (secondary, label test): b 0.006404 (SE used 0.005288), base 0.2195, N 91506.
- Votes (secondary, label test): change in vote share after a shocked term 0.1158 pp (SE used 0.1952 pp), N 22228.
- Drought, intensity, the count form, the lead placebo and the two splits are reported only, in `attention_extra`. The vote split by response is descriptive.

Limits:

- One half of the municipalities, so nothing here is a finding.
- The interval is not centred on a positive effect, but it is wide: its lower end (-0.1974) is not small. The precise-null rule read only the upper bound.
- The realised MDE share (0.2153) is above the gate's (0.1689), though still below 0.25.

Unexplained differences:

- MDE share of the base rate: 0.1689 in `research/explore-runs/0035/47956958485.md` (gate) against 0.2153 in `research/explore-runs/0035/47986457836.md` (main). The gate computes it from the 2011-2014 pre-period, the main run from the larger of two clustered standard errors on the fitted rows. That is a likely cause of the gap, but neither record states that it explains all of it. Unexplained.
- Base rate of attention: 0.03447 (2011-2014 pre-period rows, pre.base) in the gate record against 0.03618 (mean of mention on the fitted rows) in the main record. They are different row sets; neither record explains the size of the gap. Unexplained.
- Base rate of money: 0.1702 in the gate record against 0.2195 in the main record. The gate record says it reads the spread of the shock year's own payments, with no shock attached, and the main record says payments in the next year. Likely a difference in definition, not stated to explain the whole gap. Unexplained.
- Pair-years: 82128 in both records. No difference. Money N 91506 and vote N 22228 are the same in both records. No difference.

## Kill rules applied

As the tick applied them to the run records (all outcomes match the Verdict column of the ledger: s4 survived, s6 killed):

- s4: k1 (Power (idea 0035 g1 on the real rows): 2.8 x SD_pre x F x sqrt(deff) / sqrt(N s (1 - s)), with N, s and F measured on the exploration-half 2015-2024 pair-years with a deputy speech and a known shock, and the base rate, residual SD and town-year ICC (in deff) from the 2011-2014 pre-period, is above 25% of the pre-period base rate; no 2015-2024 mention read): `power.mde_share > 0.25`, observed 0.1688884945002919, not met
- s4: k2 (Link: in some term, fewer than 90% of the speeches of the legislature's deputies are by deputies linked to their TSE candidacy): `link.speech_share_min < 0.9`, observed 0.9924543288324067, not met
- s4: k3 (Rain coverage: fewer than 95% of the exploration-half pair-years with a deputy speech have a known yearly shock): `coverage.shock_known_share < 0.95`, observed 0.9996591849651881, not met
- s4: k4 (Some gate number (an MDE, an R², a share) is not a finite number): `estimates.finite != True`, observed True, not met
- s6: k1 (The realised minimum detectable effect on attention, 2.8 x the larger of the two clustered SEs, is above 25% of the base rate (mean of mention on the fitted rows)): `power.mde_share > 0.25`, observed 0.21530695840152844, not met
- s6: k2 (Against the idea (precise null): the 95% upper bound of the attention effect, as a share of the base rate, is below 0.25): `main.ci_high_share < 0.25`, observed 0.10402952793469278, met: the step is killed
- s6: k3 (Some attention estimate, standard error, p-value or share is not a finite number): `estimates.finite != True`, observed True, not met

Only s6 k2 was met.

## Budget used

Budget used: max_explore_runs 2 of 2, max_model_jobs 18 of 24, max_pipeline_runs 1 of 1, max_tasks 3 of 3.

## Stops and blocks

What slowed the campaign down, counted by the tick from the ledger, the
issues, the plan and review comments, the pull requests and the runs. A fix
round is one agent review after the first.

### Blocks

None.

### Task steps with more than one plan or a fix round

| Step | Plans posted | Fix rounds | Model jobs |
| --- | --- | --- | --- |
| s1 | 1 | 2 | 6 |
| s3 | 1 | 1 | 5 |
| s5 | 1 | 2 | 7 |

### Run steps that took more than one run

None.

### Repairs

None.

### Time

Wall-clock time from `started` (2026-12-07T22:27:30Z) to `finished` (2026-12-08T04:48:15Z): 6.3 hours.

The three longest gaps between two ledger events:

| Hours | After | Before |
| --- | --- | --- |
| 3.2 | `s5:filed` (2026-12-08T01:10:55Z) | `s5:merged`, `s6:dispatched` (2026-12-08T04:25:34Z) |
| 1.3 | `s1:filed` (2026-12-07T22:33:09Z) | `s1:merged`, `s2:dispatched` (2026-12-07T23:49:56Z) |
| 0.7 | `s2:recorded` (2026-12-08T00:07:14Z) | `s3:merged`, `s4:dispatched` (2026-12-08T00:47:45Z) |

6 shorter gaps left out.

### Stops by cause

Every friction fact above, and the reason the campaign ended, with its cause
and category (`STOP_CAUSES` in `src/terrain/campaigns/closeout.py`).
"Needed you" says whether it waited for Gabriel; hours lost run until it was
unblocked, or until the work ended.

| Step | Fact | Cause | Category | Needed you | Posted | Hours lost |
| --- | --- | --- | --- | --- | --- | --- |
| s1 | fix round | a fix round: the first build or review did not pass: 2 fix round(s) | agent | no | - | - |
| s3 | fix round | a fix round: the first build or review did not pass: 1 fix round(s) | agent | no | - | - |
| s5 | fix round | a fix round: the first build or review did not pass: 2 fix round(s) | agent | no | - | - |

## Checks not run

- Referee R5 was marked Not applicable in the review of step s3 (PR #923).
- Referee R5 was marked Not applicable in the review of step s5 (PR #930).

Every step finished and every kill rule was applied. The only items are the two referee rows above, each marked "Not applicable" in the review named there; the campaign file allows R4 and R5.

## Proposed harness changes (at most three)

### Notes added

- [N031] (builder) When a review sends a task back, fix every item it lists in one commit and rerun ruff and pytest before finishing, so a second fix round is not needed. From: campaign 0036, s1 and s5 had 2 fix rounds each. Added 2026-12-08.

No old note was merged or removed. One note covers all three fix-round rows (s1, s3, s5), because earlier notes N019, N021, N024 and N027 already give the first-commit advice and the causes of these rounds are not in the tick text. The Scoreboard has one new row for 0036.

### Checks in code proposed

None. The three fix rounds were handled by the automatic fix round and cost no stop for Gabriel.

## Suggested next variants (not run)

- A measure with a higher base rate than the yearly mention of a base town (for example, any mention of the deputy's base region). It would need its own power check first.
- The count form of attention, or the drought shock, which the main run reports only in `attention_extra`. Neither was powered as a primary test, so each would need its own power check first.

These are suggestions and were not run.

## Decisions for Gabriel

The recommendations below are the agent's, not Gabriel's.

1. The idea's status (idea 0035). Options: `promising`, `parked`, `dead`. Recommended by the agent: `dead`. The main run was killed by the precise-null rule: the upper bound of the attention effect was 0.104 of the base rate, below 0.25 worth knowing, on a design with a realised MDE share of 0.2153. The secondary money and vote results were not significant.
2. Whether to register a confirmation-half design for idea 0035. Options: register, do not register. Recommended by the agent: do not register, because the primary outcome shows no effect of the size worth knowing.
3. Whether to open a follow-up campaign on this idea. Options: open one, do not open one. Recommended by the agent: do not open one now; a different attention measure would need its own power check before a campaign.
