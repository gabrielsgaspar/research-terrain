# Campaign 0020 report: Shows before the three-month cutoff: does the electoral timing rule move Paraná towns' show spending earlier in election years, or add to it?

What we tested: whether the electoral timing rule (Lei 9.504/1997, art. 75) moves Paraná towns' show payments earlier in municipal election years (2016 and 2024) or adds to them, on the exploration half only.
What happened: the plan's path survived its kill rules (gate s2 and main run s4), fork f1 and fork f2 were killed on power, and fork f3 survived (1 of 2 forks tried at s4).
What it means: on the exploration half, the pre-cutoff count rises and the count after the cutoff falls, but May-June alone shows no clear rise and the yearly total is not higher; nothing here is a finding.
Decisions for you: 3 decisions, the first being the idea's status, where the agent recommends `promising`.

## Summary

Step s1 was a task (#587, PR #588) and built the gate script. Step s2 ran it (PR #591, run 47188786522) and met none of its three kill rules (k1 118 towns, k2 0.1936889500265063, k3 0.7228577597893433). Step s3 was a task (#592, PR #597). Step s4 was the main run (PR #602, run 47194444515) and met neither of its kill rules (k1 0.14401289251889948, k2 all estimates finite).

Three forks of the plan's steps ran, all inside the envelope. Fork f1 (s5, s6) put the gate's power block on the ln(1 + reais) outcome and was killed on k2 (1.0964390725869262 against 0.25). Fork f2 (s7, s8) dated each payment by the month of its show and was killed on k1 (0.2867742433473941 against 0.25). Fork f3 (s9, s10) compared the election year with the two years before it and survived (k1 0.2331541672037396). Nothing here is a finding.

## What ran

From the tick's ledger (`research/campaigns/0020-show-timing/ledger.md`):

- s1 (task, #587, PR #588): done, merged.
- s2 (explore run, PR #591, run 47188786522): done, survived. Record: `research/explore-runs/0019/47188786522.md`.
- s3 (task, #592, PR #597): done, merged.
- s4 (explore run, PR #602, run 47194444515): done, survived. Record: `research/explore-runs/0019/47194444515.md`.
- s5 (f1, task, #605, PR #627): done, merged.
- s6 (f1, explore run, PR #630, run 47199828914): done, killed (fork). Record: `research/explore-runs/0019/47199828914.md`.
- s7 (f2, task, #631, PR #634): done, merged.
- s8 (f2, explore run, PR #637, run 47204268555): done, killed (fork). Record: `research/explore-runs/0019/47204268555.md`.
- s9 (f3, task, #638, PR #701): done, merged.
- s10 (f3, explore run, PR #709, run 47263869145): done, survived (fork). Record: `research/explore-runs/0019/47263869145.md`.

## Results and their limits

These are exploration-half results. Nothing here is a finding. The gate counts towns and payments and fits no model. The main run and fork f3 fit Poisson and OLS models on the exploration half only, and the fork results are not findings either. Sources: `research/explore-runs/0019/47188786522.md`, `research/explore-runs/0019/47194444515.md` and `research/explore-runs/0019/47263869145.md` (each with its `.json` record).

Gate (s2, `research/explore-runs/0019/47188786522.md`):

- Towns with a payment in both 2016 and 2024: 118 (the number k1 reads). Towns with a payment in 2016: 126, in 2020: 58, in 2024: 182.
- Town-windows 398; baseline 1.845 payments; minimum detectable effect 0.3574 payments, or 0.1937 of the baseline (the number k2 reads).
- Share of dated reais with the show within 1 month of the commitment month: 72.3% (the number k3 reads); share of reais with a show date: 57.5%.

Main run (s4, `research/explore-runs/0019/47194444515.md`, 2016 and 2024 against the neighbouring years, count, Poisson):

- Total (`year`): b -0.06364, se 0.03545, p 0.07263. The declared reading is positive if the rule adds spending and near 0 if it only moves it.
- Cutoff model: `pre` b 0.1466 (p 0.002286), `disp` b -0.3481 (p 0.0001452), `after` b -0.1339 (p 0.02679).
- Four-period model: `early` b 0.183 (p 0.005147), `bunch` b 0.08536 (se 0.07351, p 0.2455). The rise before the cutoff sits in January-April, not in May-June.
- Contrast (eligible minus term-limited): `pre` b 0.1984 (se 0.1031, p 0.05436), `year` b 0.02896 (p 0.7327). Town-windows: eligible 266, term-limited 108.
- Realised minimum detectable effect share 0.144.

Fork f3 (s10, `research/explore-runs/0019/47263869145.md`, 2016 and 2024 against the two preceding years):

- Total (`year`): b -0.07328, se 0.07076, p 0.3004. `pre` b 0.1729 (p 0.02087), `disp` b -0.356 (p 0.003839), `bunch` b 0.111 (p 0.2432), `early` b 0.2095 (p 0.01581).
- Contrast `pre` b 0.2579 (se 0.174, p 0.1383).
- Realised minimum detectable effect share 0.2332, close to the rule's 0.25.

Limits:

- One half of the municipalities. Paraná only. Reais are nominal.
- Both main fits have a yearly total that is not higher than predicted (point estimates negative), so the data do not show that the rule adds spending. The p values are not corrected for the several partitions, outcomes and forks.
- Rival explanations stay open: the fiscal rule of LRF art. 42 (from 1 May), the scope of art. 75 (inaugurations only), and the first year of a term. Fork f3 avoids the later neighbour year, which is a new mayor's first year, and its total is still negative.
- 2014, 2018 and 2022 are general-election years, to which art. 75 may also apply, which would pull the contrasts in f3 toward zero (as `research/explore-runs/0019/47263869145.md` says).
- 2020 alone gives very large coefficients (for example `bunch` b -16.03 in `research/explore-runs/0019/47194444515.md` and b -16.8 in `research/explore-runs/0019/47263869145.md`) with few payments in that year (142); the agent does not read them.
- Fork f3 is one of 2 forks tried at s4, so its pass is weaker evidence than a test set in advance.

Unexplained differences:

- Minimum detectable effect share of the pre-cutoff count: 0.1937 in the gate (`research/explore-runs/0019/47188786522.md`) and 0.144 in the main run (`research/explore-runs/0019/47194444515.md`). The gate's own text says its formula is "a little optimistic", which would make it the smaller number, but it is the larger. Not explained by these records: the two numbers use different formulas and samples, and the agent did not compare them further.
- Payments in the fitted sample: 5976 in `research/explore-runs/0019/47194444515.md`, 5102 in `research/explore-runs/0019/47263869145.md` and 2858 in `research/explore-runs/0019/47204268555.md`. Explained: the windows differ (neighbouring years against the two preceding years), and f2 leaves out payments with no show date.
- Same quantities in two records: towns with a payment in both 2016 and 2024 is 118 in `research/explore-runs/0019/47188786522.md` and in `research/explore-runs/0019/47199828914.md`, and the share within 1 month is 72.3% in both; payments are 9450 in both. These agree.
- Payments in 2016: 445 in `research/explore-runs/0019/47188786522.md`, against 454 quoted in the idea file (`research/ideas/0019-show-timing.md`) from campaign 0018's records, which the agent did not open. Not traced; it may be a different filter.

## Kill rules applied

As the tick applied them to the run records (all outcomes match the Verdict column of the ledger):

- s2: k1 (Fewer than 100 exploration-half towns have show payments in both 2016 and 2024): `k1.towns_2016_2024 < 100`, observed 118, not met
- s2: k2 (The minimum detectable January-June election-year excess, from non-election years only, is above 25% of the non-election-year January-June mean): `power.mde_share > 0.25`, observed 0.1936889500265063, not met
- s2: k3 (Less than 70% of the reais of dated non-election-year show payments have the show within one month of the commitment month): `k3.share_within_1m < 0.7`, observed 0.7228577597893433, not met
- s4: k1 (The minimum detectable effect at 80% power (5%, two-sided) is above 25% of the outcome's baseline mean): `power.mde_share > 0.25`, observed 0.14401289251889948, not met
- s4: k2 (Some estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met
- s6: k1 (Fewer than 100 exploration-half towns have show payments in both 2016 and 2024): `k1.towns_2016_2024 < 100`, observed 118, not met
- s6: k2 (The minimum detectable January-June election-year excess, from non-election years only, is above 25% of the non-election-year January-June mean): `power.mde_share > 0.25`, observed 1.0964390725869262, met: the step is killed
- s6: k3 (Less than 70% of the reais of dated non-election-year show payments have the show within one month of the commitment month): `k3.share_within_1m < 0.7`, observed 0.7228577597893433, not met
- s8: k1 (The minimum detectable effect at 80% power (5%, two-sided) is above 25% of the outcome's baseline mean): `power.mde_share > 0.25`, observed 0.2867742433473941, met: the step is killed
- s8: k2 (Some estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met
- s10: k1 (The minimum detectable effect at 80% power (5%, two-sided) is above 25% of the outcome's baseline mean): `power.mde_share > 0.25`, observed 0.2331541672037396, not met
- s10: k2 (Some estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met

The verdicts are: s2 survived, s4 survived, s6 killed (fork), s8 killed (fork), s10 survived (fork), as in the ledger.

## Forks

The variants this campaign ran inside its envelope (decision 0015), how many
were tried at each fork point, and those refused or only suggested.

### Forks table

| Fork | Parent step | Type | What changed | Why | Steps | Verdict | The numbers its kill rules read |
| --- | --- | --- | --- | --- | --- | --- | --- |
| f1 | s2 | measure | The power block's outcome: ln(1 + reais of vl_net) per town and January-June of the non-election neighbour years, with the minimum detectable effect expressed as a proportional change (exp of the MDE | Run 47188786522 computed power only for the count outcome: 398 town-windows, a baseline of 1.845 payments, an sd of the change of 2.941 and an MDE of 0.357 payments, or 0.194 of the baseline. Idea 00… | s5, s6 | killed (fork) | k1 (Fewer than 100 exploration-half towns have show payments in both 2016 and 2024): `k1.towns_2016_2024 < 100`, observed 118, not met; k2 (The minimum detectable January-June election-year excess, from non-election years only, is above 25% of the non-election-year January-June mean): `power.mde_share > 0.25`, observed 1.0964390725869262, met: the step is killed; k3 (Less than 70% of the reais of dated non-election-year show payments have the show within one month of the commitment month): `k3.share_within_1m < 0.7`, observed 0.7228577597893433, not met |
| f2 | s4 | measure | The month a payment counts in: the month of its `show_date` in place of the commitment month `ym`; payments with no show date are left out | Art. 75 applies on the date of the show, but s4 dates each payment by its commitment month. The gate record 47188786522 found that only 57.5% of non-election-year reais name a show date, and of those… | s7, s8 | killed (fork) | k1 (The minimum detectable effect at 80% power (5%, two-sided) is above 25% of the outcome's baseline mean): `power.mde_share > 0.25`, observed 0.2867742433473941, met: the step is killed; k2 (Some estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met |
| f3 | s4 | spec | The comparison window: years E-2, E-1 and E (2014-2016, 2022-2024; check 2018-2020) in place of E-1, E and E+1 | The parameter of interest is whether the rule moves show spending or adds to it, and that is read from the yearly total. Run 47194444515 found it negative, which matches neither declared reading (cou… | s9, s10 | survived (fork) | k1 (The minimum detectable effect at 80% power (5%, two-sided) is above 25% of the outcome's baseline mean): `power.mde_share > 0.25`, observed 0.2331541672037396, not met; k2 (Some estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met |

No fork adopted the plan's skipped steps.

Next to the surviving fork: f3 survived (fork), 1 of 2 forks tried at s4. A fork's result is never a finding.

### How many were tried

- s2: 1 proposed, 0 refused by the envelope check, 1 ran, 0 survived.
- s4: 2 proposed, 0 refused by the envelope check, 2 ran, 1 survived.

A pass among several variants is weaker evidence than one test set in advance: each
fork that survived is one of the number tried at its point, on the exploration half.

### Refused and suggested variants

- s2: Sample fork: gate on the 2024 window only (2023-2025), where payments are about three times as many as in 2015-2017: The library rule min_clusters, which every sample fork needs, is still confirmed: false, so no sample fork can run. It would also add little while s4 checks the realised precision.
- s2: Spec fork: gate power with the correlation between a town's two windows, i.e. the town's 2016 and 2024 windows treated a: s4's power rule already checks the realised town-clustered precision of the same contrast, so this variant would duplicate a check the plan already makes.
- s2: Measure variant for the main analysis: date payments by the show's month (where show_date exists) instead of the commitm: The gate's date-alignment rule would read a trivial value under this measure, so a gate fork cannot be judged by s2's rules. It belongs at s4's fork point, where the main estima…
- s4: The re-election contrast (eligible minus term-limited) on the pre-cutoff excess, with a power rule of its own: The contrast's `pre` count b is 0.198 (se 0.103, p 0.054) in run 47194444515, but the inherited rules read only the main pre-cutoff precision, and the library has no rule that fits an inte…
- s4: Comparing within the term-limited and eligible towns as sub-samples: A sample fork needs the library rule `min_clusters`, which is still confirmed: false, so no sample fork can run until Gabriel confirms it. Term-limited town-windows also number only 108.
- s4: An event profile of the election year by single month: It changes the model partition and the reported terms at once, and its results answer a different question. The two forks above already test the early-versus-bunching reading more directly, within the envelope.

## Budget used

From the tick's ledger: max_explore_runs 2 of 2, max_model_jobs 6 of 10, max_pipeline_runs 0 of 0, max_tasks 2 of 2.

## Stops and blocks

What slowed the campaign down, counted by the tick from the ledger, the
issues, the plan and review comments, the pull requests and the runs. A fix
round is one agent review after the first.

### Blocks

| Step | Cause | Posted | Hours until unblocked |
| --- | --- | --- | --- |
| s9 | the planner answered 'withheld' | 2026-12-03T21:31:23Z | 4.7 |
| s9 | the agent review of 8af83ed10429 ended 'failure' without a verdict (run 47252022696) | 2026-12-04T02:47:21Z | 1.2 |

### Task steps with more than one plan or a fix round

| Step | Plans posted | Fix rounds | Model jobs |
| --- | --- | --- | --- |
| s9 | 2 | 0 | 4 |

One plan and no fix round: s1, s3, s5, s7.

### Run steps that took more than one run

None.

### Repairs

None.

### Time

Wall-clock time from `started` (2026-12-03T19:29:27Z) to the end of the work (`closeout:waiting:1`, 2026-12-04T04:15:50Z): 8.8 hours. The close-out then waited 4.0 hours for another campaign's close-out to merge (one close-out at a time), not counted here.

The three longest gaps between two ledger events:

| Hours | After | Before |
| --- | --- | --- |
| 4.6 | `s8:verdict` (2026-12-03T21:40:19Z) | `s9:unblocked:88fc2ff3` (2026-12-04T02:15:41Z) |
| 1.2 | `s9:blocked:95a14f5d` (2026-12-04T02:47:21Z) | `s9:unblocked:95a14f5d` (2026-12-04T03:56:32Z) |
| 0.5 | `s9:unblocked:88fc2ff3` (2026-12-04T02:15:41Z) | `s9:blocked:95a14f5d` (2026-12-04T02:47:21Z) |

19 shorter gaps left out.

### Stops by cause

Every friction fact above, and the reason the campaign ended, with its cause
and category (`STOP_CAUSES` in `src/terrain/campaigns/closeout.py`).
"Needed you" says whether it waited for Gabriel; hours lost run until it was
unblocked, or until the work ended.

| Step | Fact | Cause | Category | Needed you | Posted | Hours lost |
| --- | --- | --- | --- | --- | --- | --- |
| s9 | block | the planner asked a question instead of planning: the planner answered 'withheld' | spec | yes | 2026-12-03T21:31:23Z | 4.7 |
| s9 | block | the agent review gave no verdict (its guard refused the branch, or it never ran): the agent review of 8af83ed10429 ended 'failure' without a verdict (run 47252022696) | plumbing | yes | 2026-12-04T02:47:21Z | 1.2 |
| s9 | extra plan | more than one plan: the first was not usable: 2 plans posted | spec | no | - | - |

## Checks not run

- Referee R5 was marked Not applicable in the review of step s1 (PR #588).
- Referee R5 was marked Not applicable in the review of step s3 (PR #597).
- Referee R5 was marked Not applicable in the review of step s5 (PR #627).
- Referee R5 was marked Not applicable in the review of step s9 (PR #701).

## Proposed harness changes (at most three)

### Notes added

N020 (planner): "When a plan must be withheld, name the draft line or file-list entry that stops it and the one change that would free it, so the second plan edits only that." It answers the first s9 row of "Stops by cause" (category spec). The extra-plan row of s9 (category spec) is already covered by N015, so it gets no new note. The issue's text does not say why the plan was withheld, so the note names no cause.

No old note was merged or removed.

### Checks in code proposed

1. Friction fact: s9, the agent review of 8af83ed10429 ended 'failure' without a verdict (run 47252022696), 1.2 hours lost. Check: when the review run ends without a verdict, post a comment on the pull request that says which guard stopped it. File: `.github/workflows/agent-review.yml`.

## Suggested next variants (not run)

These are suggestions only. None was run, and none is part of this campaign. They are the variants the tick refused or listed (see "Forks"):

- Gate on the 2024 window only (2023-2025). It needs the library rule `min_clusters`, which is not confirmed, so no sample fork can run.
- Gate power with the correlation between a town's two windows. s4's power rule already checks the realised precision of the same contrast.
- The re-election contrast (eligible minus term-limited) on the pre-cutoff excess, with a power rule of its own. The contrast's `pre` count b is 0.1984 (se 0.1031, p 0.05436) in `research/explore-runs/0019/47194444515.md`.
- Comparing within the term-limited and eligible towns as sub-samples. It needs `min_clusters` too, and term-limited town-windows number only 108.
- An event profile of the election year by single month. It changes the model partition and the reported terms at once.

## Decisions for Gabriel

The recommendations below are the agent's, not Gabriel's.

1. What status should idea 0019 take?
   - Option A: `promising`.
   - Option B: `parked`.
   - Option C: `dead`.
   - Agent's recommendation: option A, `promising`. The plan's own path survived its kill rules (s2 and s4), so `dead` does not apply, and fork f3 also survived (1 of 2 forks tried at s4). It is weak: the yearly total is not higher (b -0.06364, p 0.07263 in s4), May-June alone shows no clear rise (`bunch` p 0.2455), and f3's minimum detectable effect share is 0.2332 against a rule of 0.25. `parked` is the alternative. Nothing here is a finding.
2. Whether to register a design for the confirmation half now?
   - Option A: no.
   - Option B: yes, register one design.
   - Agent's recommendation: option A, no. The exploration results do not point to one clear design, since the total and the May-June term are not distinguishable from no effect and the rival explanations are open. If a design is registered later, its registration must list every fork tried: f1, f2 and f3 (decision 0015, F10). This campaign has not touched the confirmation half.
3. Whether to open a follow-up campaign on the January-April rise?
   - Option A: no.
   - Option B: yes, a new campaign that asks whether the rise before May is a separate pattern from the cutoff, with its own kill rules.
   - Agent's recommendation: option B, yes. `early` is positive in s4 (b 0.183, p 0.005147) and in s10 (b 0.2095, p 0.01581) while `bunch` is not, which neither declared reading predicts. This is a suggestion for a new idea; it is not run here.
