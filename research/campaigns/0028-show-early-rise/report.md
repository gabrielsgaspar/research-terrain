# Campaign 0028 report: Shows in January-April of an election year: is Paraná towns' early rise in show payments Carnival, or spending moved ahead of the May fiscal rule?

What we tested: whether the January-April rise in Paraná towns' show payments in municipal election years (idea 0027) is a Carnival effect or spending moved ahead of the May fiscal rule, on the exploration half only.
What happened: the gate and the main run passed their kill rules (`early` b 0.183, se 0.065, p 0.005), the shape fits neither reading, and the one fork (a placebo in general-election years) was killed on power (0.25371517673231514 against a limit of 0.25).
What it means: on the exploration half the January-April excess is there, but it is not clearly tied to a municipal vote, and nothing here is a finding.
Decisions for you: 2 decisions, the first being the idea's status, where the agent recommends `parked`.

## Summary

Step s1 was a task (#793, PR #797) and built the gate script. Step s2 ran it (PR #800, run 47401418880) and survived. Step s3 was a task (#802, PR #806) and built the main run, after one fix round. Step s4 ran it (PR #811, run 47410230417) and survived.

One fork of step s4 ran inside the envelope. Fork f1 (s5, s6) moved the comparison windows to the general-election years 2018 and 2022, as a placebo. Its run (PR #821, run 47418374413) was killed by k1 (killed (fork)). No fork survived. Nothing here is a finding.

## What ran

From the tick's ledger (`research/campaigns/0028-show-early-rise/ledger.md`):

- s1 (task, #793, PR #797): done, merged.
- s2 (explore run, PR #800, run 47401418880): done, survived. Record: `research/explore-runs/0027/47401418880.md`.
- s3 (task, #802, PR #806): done, merged.
- s4 (explore run, PR #811, run 47410230417): done, survived. Record: `research/explore-runs/0027/47410230417.md`.
- s5 (f1, task, #815, PR #819): done, merged.
- s6 (f1, explore run, PR #821, run 47418374413): done, killed (fork). Record: `research/explore-runs/0027/47418374413.md`.

## Results and their limits

These are exploration-half results. Nothing here is a finding. The idea was formed after campaign 0020 saw the January-April rise on this half, so a rise here is the same data seen again, not a test. Sources: `research/explore-runs/0027/47401418880.md`, `research/explore-runs/0027/47410230417.md` and `research/explore-runs/0027/47418374413.md`.

Gate (s2, `research/explore-runs/0027/47401418880.md`), non-election years only:

- Power, January-April: 398 town-windows, baseline 1.136 payments per town-window, minimum detectable effect 0.2414 payments, or 0.2125 of the baseline.
- Date alignment: share of dated reais with the show within 1 month of the commitment month 72.3%. Only 57.5% of reais have a date.
- Eligibility of the mayor: 2016 eligible 140, term-limited 47, unknown 12; 2024 eligible 126, term-limited 61, unknown 12.

Main run (s4, `research/explore-runs/0027/47410230417.md`), windows 2015-2017 and 2023-2025:

- `early` (January-April): b 0.183, se 0.06541, p 0.005147; realised minimum detectable change 0.201.
- Carnival: `carn` (February-March) b -0.238, se 0.1266, p 0.06012. `early` (January and April) b 0.2818, se 0.08978, p 0.001695. The Carnival months are not above January and April; the sign is the other way.
- Monthly profile: January b 0.4077 (p 0.01268) and April b 0.2155 (p 0.02974) are positive; February b -0.07622 (p 0.6218) and March b 0.148 (p 0.3296) are not distinguishable from zero. August (b -0.5246) and September (b -0.558) are negative.
- Eligible against term-limited: `early` eligible minus term-limited b 0.02765, se 0.1332, p 0.8356; `carn` eligible minus term-limited b 0.1432, se 0.3175, p 0.652. Town-windows: eligible 266, term-limited 108.
- Reading against idea 0027: the excess is in January and April, not in February-March (against the Carnival reading), and it is as large under term-limited mayors (as the front-loading reading predicts). But it is not spread evenly over January-April, since February and March show none, so front-loading does not fit cleanly either.

Fork f1 (s6, `research/explore-runs/0027/47418374413.md`), placebo windows 2017-2019 and 2021-2023, where no mayor faces a vote:

- `early`: b 0.1828, se 0.08075, p 0.02363. Both readings predicted none. Realised minimum detectable change 0.2537.
- `carn` b -0.5578, se 0.2081, p 0.007363; `early` (January and April) b 0.4, se 0.1093, p 0.0002526.
- Most months of the placebo profile are positive (for example April b 0.5243, June b 0.5679, November b 0.6181), so the placebo does not look like a flat zero.
- The fork's own precision is too low for the rule (0.25371517673231514 against a limit of 0.25), so a null or a positive here says little.

Limits:

- One half of the municipalities, Paraná only, counts of payments by commitment month (not show dates), no reais outcome.
- 2022 had cancelled Carnivals in many towns and 2021 was a COVID year (`research/explore-runs/0027/47418374413.md`, "Limits").
- Carnival months move: Carnival Tuesday fell on 4 March in 2025 and in February in the other window years (`research/explore-runs/0027/47410230417.md`, "Limits").
- The gate's power formula ignores that each town appears in both windows, so it is a little optimistic (`research/explore-runs/0027/47401418880.md`).
- The fork's result is not a finding.

Unexplained differences:

- None found that the design does not explain. Quantities that differ between the records, with both values and both paths:
  - Power of the January-April term: 0.2125 of the baseline in `research/explore-runs/0027/47401418880.md` (the gate's formula) and a realised minimum detectable change of 0.201 in `research/explore-runs/0027/47410230417.md`. The records state the cause: the gate formula is a little optimistic and the main run reads realised precision. In the fork the realised value is 0.2537 in `research/explore-runs/0027/47418374413.md`.
  - Payments in the window years: 5976 in `research/explore-runs/0027/47410230417.md` (2015-2017 and 2023-2025) and 4097 in `research/explore-runs/0027/47418374413.md` (2017-2019 and 2021-2023). Different windows by design; the yearly counts in `research/explore-runs/0027/47401418880.md` match.
  - Town-windows with no payment: 23 in `research/explore-runs/0027/47410230417.md` and 27 in `research/explore-runs/0027/47418374413.md`. Different windows by design.
  - Eligible and term-limited town-windows: 266 and 108 in `research/explore-runs/0027/47410230417.md`; 268 and 103 in `research/explore-runs/0027/47418374413.md`. Eligibility is for the next municipal vote and the windows differ, by design.
  - Towns: 199 in all three records. Town-months: 14328 in `research/explore-runs/0027/47410230417.md` and `research/explore-runs/0027/47418374413.md`; the gate record `research/explore-runs/0027/47401418880.md` gives no town-month count.

## Kill rules applied

As the tick applied them to the run records (all outcomes match the Verdict column of the ledger):

- s2: k1 (The minimum detectable January-April election-year excess, from non-election years only, is above 25% of the non-election-year January-April mean): `power.mde_share > 0.25`, observed 0.21253623576690378, not met
- s2: k2 (Less than 70% of the reais of dated non-election-year show payments have the show within one month of the commitment month): `k2.share_within_1m < 0.7`, observed 0.7228577597893433, not met
- s4: k1 (The minimum detectable effect at 80% power (5%, two-sided) is above 25% of the outcome's baseline mean): `power.mde_share > 0.25`, observed 0.20098806593009777, not met
- s4: k2 (Some estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met
- s6: k1 (The minimum detectable effect at 80% power (5%, two-sided) is above 25% of the outcome's baseline mean): `power.mde_share > 0.25`, observed 0.25371517673231514, met: the step is killed
- s6: k2 (Some estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met

The verdicts are: s2 survived, s4 survived, s6 killed (fork), as in the ledger.

## Forks

The variants this campaign ran inside its envelope (decision 0015), how many
were tried at each fork point, and those refused or only suggested.

### Forks table

| Fork | Parent step | Type | What changed | Why | Steps | Verdict | The numbers its kill rules read |
| --- | --- | --- | --- | --- | --- | --- | --- |
| f1 | s4 | spec | The comparison windows: E in 2018 and 2022 (windows 2017-2019 and 2021-2023), in place of E in 2016 and 2024 (2015-2017 and 2023-2025) | Run 47410230417 found the January-April election-year excess again (`early` b 0.183, se 0.065, p 0.005). Its shape matches neither reading in idea 0027. Carnival goes the wrong way (`carn` b -0.238, … | s5, s6 | killed (fork) | k1 (The minimum detectable effect at 80% power (5%, two-sided) is above 25% of the outcome's baseline mean): `power.mde_share > 0.25`, observed 0.25371517673231514, met: the step is killed; k2 (Some estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met |

No fork adopted the plan's skipped steps.

### How many were tried

- s2: 1 proposed, 1 refused by the envelope check, 0 ran, 0 survived.
- s4: 1 proposed, 0 refused by the envelope check, 1 ran, 0 survived.

A pass among several variants is weaker evidence than one test set in advance: each
fork that survived is one of the number tried at its point, on the exploration half.

### Refused and suggested variants

- s2: January-April commitments for later shows: is the election-year excess in payments committed ahead of the show?: research/campaigns/0028-show-early-rise/forks/f1.md step s6: needs a kill rule other than 'finite' (F4); this variant can only be a suggestion
- s2: Placebo in general-election years: the January-April term of campaign 0020's model in 2018 and 2022 (neighbours 2017, 20: The envelope allows one question fork, and the ahead/near fork uses the gate's own side result. The 2022 window is also weak: 2021 is a pandemic year with 235 payments and no Ca…
- s2: Sample fork: the gate or main run on towns above or below the baseline (2013-2014) median of show payments: Every sample fork gets the library rule min_clusters, which is still confirmed: false, so no sample fork can run until Gabriel confirms it.
- s2: Gate power with a town-clustered variance (each town in both windows): The gate record itself calls its formula a little optimistic. But s4 already checks the realised precision of the same term, so this variant cannot change a decision and would only use fork budget.
- s4: Carnival dated by its real week: count the Carnival month and the month before it (January-February in 2016 and 2024) in: Only the carn term would change. The inherited rules read the `early` term of the four-period model, so they would give exactly s4's number and test nothing. As a question fork …
- s4: Sub-sample by baseline Carnival tradition (towns with February-March show payments in 2013-2014) or by baseline populati: Sample forks need the library rule min_clusters, which is still confirmed: false, so no sample fork can run until Gabriel confirms it.
- s4: Prior-years window (E-2, E-1, E) for the Carnival split and the monthly profile: Campaign 0020's fork f3 already ran this window on the four-period model. The inherited rules would read exactly that run's early-term precision, so it is a near duplicate.
- s4: 2020 municipal election as a third window, with COVID controls: It changes both the sample and the specification (the vote moved to November, COVID from March 2020), so it is more than one difference. The plan left 2020 out on purpose.
- s4: Other municipal spending categories in January-April of the last year of a term, as a direct test of LRF art. 42 front-l: It needs a new spending dataset, and the 2-week window, the steps per fork and the one new dataset are not enough to acquire and build it. Better as a new idea.

No fork survived, so no result is marked as surviving. A fork's result is never a finding.

## Budget used

From the tick's ledger: max_explore_runs 2 of 2, max_model_jobs 8 of 10, max_pipeline_runs 0 of 0, max_tasks 2 of 2.

## Stops and blocks

What slowed the campaign down, counted by the tick from the ledger, the
issues, the plan and review comments, the pull requests and the runs. A fix
round is one agent review after the first.

### Blocks

None.

### Task steps with more than one plan or a fix round

| Step | Plans posted | Fix rounds | Model jobs |
| --- | --- | --- | --- |
| s3 | 1 | 1 | 5 |

One plan and no fix round: s1, s5.

### Run steps that took more than one run

None.

### Repairs

None.

### Time

Wall-clock time from `started` (2026-12-04T18:18:10Z) to the end of the work (`closeout:waiting:1`, 2026-12-05T00:19:29Z): 6.0 hours. The close-out then waited 16.8 hours for another campaign's close-out to merge (one close-out at a time), not counted here.

The three longest gaps between two ledger events:

| Hours | After | Before |
| --- | --- | --- |
| 3.9 | `s5:merged`, `s6:dispatched` (2026-12-04T20:25:04Z) | `closeout:waiting:1`, `s6:verdict` (2026-12-05T00:19:29Z) |
| 0.6 | `s2:ideate:none` (2026-12-04T19:01:46Z) | `s3:merged`, `s4:dispatched` (2026-12-04T19:37:26Z) |
| 0.5 | `s1:filed` (2026-12-04T18:19:06Z) | `s1:merged`, `s2:dispatched` (2026-12-04T18:47:15Z) |

9 shorter gaps left out.

### Stops by cause

Every friction fact above, and the reason the campaign ended, with its cause
and category (`STOP_CAUSES` in `src/terrain/campaigns/closeout.py`).
"Needed you" says whether it waited for Gabriel; hours lost run until it was
unblocked, or until the work ended.

| Step | Fact | Cause | Category | Needed you | Posted | Hours lost |
| --- | --- | --- | --- | --- | --- | --- |
| s3 | fix round | a fix round: the first build or review did not pass: 1 fix round(s) | agent | no | - | - |

## Checks not run

- Referee R5 was marked Not applicable in the review of step s1 (PR #797).
- Referee R5 was marked Not applicable in the review of step s3 (PR #806).
- Referee R5 was marked Not applicable in the review of step s5 (PR #819).

## Proposed harness changes (at most three)

### Notes added

N024 (builder): "Before the first commit of a task that adds an explore script, list each rule the issue states for it and test each one, then run ruff and pytest, so no fix round is needed." It answers the s3 row of "Stops by cause" (category agent). No old note was merged or removed.

### Checks in code proposed

None.

## Suggested next variants (not run)

These are suggestions only. None was run, and none is part of this campaign. They are the variants the tick refused or listed (see "Forks"):

- January-April commitments for later shows (the ahead against near-show split). It needs a kill rule other than "finite" (F4).
- A placebo with a longer pre-period or without 2021-2022, so that it has the power the rule asks for. Fork f1 missed the rule by a small margin (0.25371517673231514 against 0.25).
- A direct test of LRF art. 42 front-loading on other municipal spending categories in January-April of the last year of a term. It needs a new spending dataset, so it is better as a new idea.
- Sample forks by baseline show payments or Carnival tradition. They wait until the library rule `min_clusters` is confirmed.

## Decisions for Gabriel

The recommendations below are the agent's, not Gabriel's.

1. What status should idea 0027 take?
   - Option A: `promising`.
   - Option B: `parked`.
   - Option C: `dead`.
   - Agent's recommendation: option B, `parked`. The plan's path survived (the gate and the main run passed their rules, with `early` b 0.183, se 0.065, p 0.005), so `dead` does not fit. But the excess fits neither reading cleanly: Carnival goes the wrong way (`carn` b -0.238), and the placebo in general-election years shows a similar `early` excess (b 0.1828, p 0.02363), when both readings predicted none. That weakens the tie to a municipal vote. The placebo was killed on power (0.25371517673231514 against 0.25), so it is not conclusive either way. Nothing here is a finding, and the idea was formed after campaign 0020 saw the same half.
2. Whether to register a design for the confirmation half?
   - Option A: no.
   - Option B: yes, a design on the January-April term.
   - Agent's recommendation: option A, no. Without a tie to the election, a registered test would not separate the two readings. If a design is registered later, its registration must list every fork tried: f1 (decision 0015, F10). This campaign has not touched the confirmation half.
