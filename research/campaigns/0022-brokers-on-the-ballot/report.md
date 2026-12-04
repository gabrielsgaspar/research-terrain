# Campaign 0022 report: Brokers on the ballot: do health-service-claim candidacies ('Zé da Ambulância') fall after a SAMU 192 ambulance is based in town?

What we tested: whether the share of candidacies whose ballot name claims a health service ("Zé da Ambulância") falls after the first SAMU 192 ambulance is based in a town, against other-service claims in the same town, on the exploration half only.
What happened: the gate and the main run survived their kill rules, and fork f1 and fork f2 survived too (2 forks tried at s4), but the health-claim share rose after the first unit instead of falling.
What it means: on the exploration half the declared fall is not seen, and a pre-trend in the treated towns may explain the rise; nothing here is a finding.
Decisions for you: 3 decisions, the first being the idea's status, where the agent recommends `promising`.

## Summary

Step s1 was a task (#643, PR #645) and built the gate script. Step s2 ran it (PR #646, run 47213147293) and met none of its three kill rules (k1 2304, k3 0.9988501616960115, k4 943). Step s3 was a task (#648, PR #652). Step s4 was the main run (PR #660, run 47222098152) and met neither of its kill rules (k1 0.12047085778922177, k2 all estimates finite).

Two forks of step s4 ran, both inside the envelope. Fork f1 (s5, s6) left the word POSTO out of the health count and survived (k1 0.13226292554508892). Fork f2 (s7, s8) added a linear trend for the treated towns and survived (k1 0.1694728598615239). Nothing here is a finding.

## What ran

From the tick's ledger (`research/campaigns/0022-brokers-on-the-ballot/ledger.md`):

- s1 (task, #643, PR #645): done, merged.
- s2 (explore run, PR #646, run 47213147293): done, survived. Record: `research/explore-runs/0021/47213147293.md`.
- s3 (task, #648, PR #652): done, merged.
- s4 (explore run, PR #660, run 47222098152): done, survived. Record: `research/explore-runs/0021/47222098152.md`.
- s5 (f1, task, #666, PR #671): done, merged.
- s6 (f1, explore run, PR #677, run 47230836851): done, survived (fork). Record: `research/explore-runs/0021/47230836851.md`.
- s7 (f2, task, #678, PR #680): done, merged.
- s8 (f2, explore run, PR #712, run 47265270333): done, survived (fork). Record: `research/explore-runs/0021/47265270333.md`.

## Results and their limits

These are exploration-half results. Nothing here is a finding. The gate counts names and towns and fits no model. The main run and both forks fit stacked difference-in-differences models on the exploration half only, and the fork results are not findings either. Sources: `research/explore-runs/0021/47213147293.md`, `research/explore-runs/0021/47222098152.md`, `research/explore-runs/0021/47230836851.md` and `research/explore-runs/0021/47265270333.md` (each with its `.json` record).

Gate (s2, `research/explore-runs/0021/47213147293.md`):

- Health-claim candidacies in the smallest cycle of 2008-2024: 2304 (the number k1 reads). Without the word POSTO the cycle counts run from 1911 (2008) to 4324 (2024).
- Town-years of the panel: 55660; with the unit in CNES: 55596 (99.9%, the number k3 reads).
- Towns with a unit in 2005-2011: 236. First unit 2012-2023: 943 (the number k4 reads). First vote after the first unit: 2016: 646, 2020: 122, 2024: 175. Never treated through 2024: 1545.

Main run (s4, `research/explore-runs/0021/47222098152.md`, share of councillor candidacies, 2546 towns, 27838 observations):

- `share_health`: coef 0.001429, se 0.000647, p 0.02726. `share_other`: coef 0.0007998, se 0.0002579, p 0.001946.
- Main estimate `diff` (health minus other): coef 0.0006294, se 0.0006678, p 0.346. Without the towns first treated in 2012: coef 0.0003251, se 0.0008021, p 0.6853 (2243 towns).
- Council vote: `vote_health` coef 0.00205 (p 0.04087), `vote_diff` coef 0.001347 (p 0.1997).
- Event study, `share_health`: e_m12 coef -0.001435 (p 0.03945) and e_m8 coef -0.00143 (p 0.0311), against the reference e = -4.
- Baseline share 0.01552; minimum detectable effect 0.00187, or 0.1205 of the baseline.

Fork f1 (s6, `research/explore-runs/0021/47230836851.md`, POSTO not counted):

- `share_health`: coef 0.001571, se 0.0006113, p 0.01023. `diff`: coef 0.0007713, se 0.0006395, p 0.2279.
- `vote_health`: coef 0.001889 (p 0.04946). Baseline share 0.01354; minimum detectable effect share 0.1323.

Fork f2 (s8, `research/explore-runs/0021/47265270333.md`, with a linear trend for the treated towns):

- `share_health`: coef -0.000244, se 0.0008641, p 0.7777. `diff`: coef -0.0006705, se 0.0009394, p 0.4755.
- `vote_health`: coef 0.002253 (p 0.08476).
- Trend coefficient `trend_treated` on `share_health`: coef 0.0006892, se 0.0003151, p 0.02883.
- Minimum detectable effect share 0.1695.

Limits:

- One half of the municipalities. A ballot name is a public claim, not the practice (all three main records).
- The declared prediction is a fall in health claims after the first unit. The main run shows a rise in `share_health` (p 0.02726), and the difference against other-service claims (`diff`, p 0.346) is not distinguishable from zero. So the prediction is not supported on these records.
- The pre-period coefficients of `share_health` are negative at e = -12 and e = -8 (p 0.03945 and 0.0311), and the trend coefficient in f2 is positive (p 0.02883). The treated towns were rising before the unit, so the rise after it may be that trend. With the trend in, the effect is -0.000244 (p 0.7777).
- Towns served from a neighbour's base sit among the controls (`research/explore-runs/0021/47222098152.md`).
- SAMU vehicles entered CNES in a wave in 2012. The check without the 2012 cohort gives a smaller `diff` coefficient (0.0003251, p 0.6853).
- The p values are not corrected for the several outcomes and forks. Each fork is one of 2 tried at s4.

Unexplained differences:

- Baseline share of health claims in treated towns at e = -4: 0.01552 in `research/explore-runs/0021/47222098152.md` and `research/explore-runs/0021/47265270333.md`, and 0.01354 in `research/explore-runs/0021/47230836851.md`. Explained: f1 does not count POSTO as a health claim.
- Towns in the main fit: 2546 in `research/explore-runs/0021/47222098152.md`, `research/explore-runs/0021/47230836851.md` and `research/explore-runs/0021/47265270333.md`; towns with at least one candidacy: 2782 in `research/explore-runs/0021/47213147293.md`. Not computed further here: the main fit leaves out the early towns (236 in the gate, "early (left out) 236" in the main record), which is the likely reason, but the agent did not check it against the data.
- Towns never treated: 1545 ("never through 2024") in `research/explore-runs/0021/47213147293.md`, and 1604 ("never treated within the data") in `research/explore-runs/0021/47222098152.md`, which both fork records repeat. The gap is 59, the same as the gate's "in 2024: 59" towns. That is the likely reason: the main run counts towns first treated in 2024 as not treated within its data. The agent did not check it against the data.
- `share_other` is 0.0007998 (p 0.001946) in both `research/explore-runs/0021/47222098152.md` and `research/explore-runs/0021/47230836851.md`. These agree: POSTO is not an other-service word.
- The pre-period event-study coefficients are the same in `research/explore-runs/0021/47222098152.md` and `research/explore-runs/0021/47265270333.md` (for example `share_health` e_m12 -0.001435). These agree: f2 adds the trend to the ATTs only, and the f1 record gives different pre-period values because of the POSTO change.

## Kill rules applied

As the tick applied them to the run records (all outcomes match the Verdict column of the ledger):

- s2: k1 (Fewer than 1,000 exploration-half candidacies (councillor and mayor) with a health-service-claim ballot name in some cycle 2008-2024): `k1.min_health_2008_2024 < 1000`, observed 2304, not met
- s2: k3 (The SAMU panel covers less than 80% of exploration-half town-years 2005-2024): `k3.coverage_share < 0.8`, observed 0.9988501616960115, not met
- s2: k4 (Fewer than 300 exploration-half towns get their first SAMU unit in 2012-2023 (towns with a unit by December 2011 left out)): `k4.towns_first_2012_2023 < 300`, observed 943, not met
- s4: k1 (The minimum detectable effect at 80% power (5%, two-sided) is above 25% of the outcome's baseline mean): `power.mde_share > 0.25`, observed 0.12047085778922177, not met
- s4: k2 (Some estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met
- s6: k1 (The minimum detectable effect at 80% power (5%, two-sided) is above 25% of the outcome's baseline mean): `power.mde_share > 0.25`, observed 0.13226292554508892, not met
- s6: k2 (Some estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met
- s8: k1 (The minimum detectable effect at 80% power (5%, two-sided) is above 25% of the outcome's baseline mean): `power.mde_share > 0.25`, observed 0.1694728598615239, not met
- s8: k2 (Some estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met

The verdicts are: s2 survived, s4 survived, s6 survived (fork), s8 survived (fork), as in the ledger.

## Forks

The variants this campaign ran inside its envelope (decision 0015), how many
were tried at each fork point, and those refused or only suggested.

### Forks table

| Fork | Parent step | Type | What changed | Why | Steps | Verdict | The numbers its kill rules read |
| --- | --- | --- | --- | --- | --- | --- | --- |
| f1 | s4 | measure | The health-claim measure: a candidacy counts as a health claim only when its health word is not in terrain.servicenames.AMBIGUOUS_WORDS (the gate's health_strict). This applies everywhere the parent u | The campaign file says "do Posto" may be a petrol station and that "a fork may use it"; the idea's design asks for the count with and without it. The gate's record (run 47213147293) shows POSTO accou… | s5, s6 | survived (fork) | k1 (The minimum detectable effect at 80% power (5%, two-sided) is above 25% of the outcome's baseline mean): `power.mde_share > 0.25`, observed 0.13226292554508892, not met; k2 (Some estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met |
| f2 | s4 | spec | The specification of the ATT fits: add one regressor, treated x (cycle - G)/4 within each stack (a linear trend for the treated towns of that stack). The fixed effects, clustering and everything else | In run 47222098152 the event study on share_health has pre-period coefficients of -0.001435 (p 0.039) at e=-12 and -0.00143 (p 0.031) at e=-8, against the reference e=-4. That is as large as the heal… | s7, s8 | survived (fork) | k1 (The minimum detectable effect at 80% power (5%, two-sided) is above 25% of the outcome's baseline mean): `power.mde_share > 0.25`, observed 0.1694728598615239, not met; k2 (Some estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met |

No fork adopted the plan's skipped steps.

Next to the surviving forks: f1 survived (fork) and f2 survived (fork), 2 forks tried at s4. A fork's result is never a finding.

### How many were tried

- s2: 0 proposed, 0 refused by the envelope check, 0 ran, 0 survived.
- s4: 2 proposed, 0 refused by the envelope check, 2 ran, 2 survived.

A pass among several variants is weaker evidence than one test set in advance: each
fork that survived is one of the number tried at its point, on the exploration half.

### Refused and suggested variants

- s2: At fork point s4: the main triple difference with health claims that exclude the word POSTO (measure): This belongs at s4, not s2. It varies the main run's outcome, and the s2 rules cannot judge that. The gate shows it has enough mass (minimum 1911 per cycle 2008-2024), and the campaign file alread…
- s2: At fork point s4: the main ATT on the difference without the 2012 cohort as the headline (sample on years of first treat: s3 already reports this as a check (estimates.att_no2012), so a fork would duplicate it. A sample fork also needs the library rule min_clusters, which is still confirmed: false …
- s2: At fork point s4: a service-wide question (any service claim against no claim) with power_mde_share: This is a related question with its own outcome, so it is a question fork judged by library rules. It only makes sense after the s4 result is known, and the gate passed on health claims, so nothing …
- s4: Sample fork: drop towns that border a town with a SAMU base, so the controls are less contaminated by neighbours' bases: Sample forks need the library rule min_clusters, which still says confirmed: false, so no sample fork can run until Gabriel confirms it. Defining neighbours also needs a contigui…
- s4: Count outcome (number of health-claim candidacies per town-cycle) instead of shares, to separate fewer brokers from more: There is room for only two forks at this point. The POSTO measure and the pre-trend spec answer the two open points the record shows, so this ranks third.

## Budget used

From the tick's ledger: max_explore_runs 2 of 2, max_model_jobs 8 of 10, max_pipeline_runs 0 of 0, max_tasks 2 of 2.

## Stops and blocks

What slowed the campaign down, counted by the tick from the ledger, the
issues, the plan and review comments, the pull requests and the runs. A fix
round is one agent review after the first.

### Blocks

| Step | Cause | Posted | Hours until unblocked |
| --- | --- | --- | --- |
| s7 | the agent review of f79c9dcf686e ended 'failure' without a verdict (run 47233885033) | 2026-12-04T00:35:23Z | 3.4 |

### Task steps with more than one plan or a fix round

| Step | Plans posted | Fix rounds | Model jobs |
| --- | --- | --- | --- |
| s3 | 1 | 1 | 5 |

One plan and no fix round: s1, s5, s7.

### Run steps that took more than one run

None.

### Repairs

None.

### Time

Wall-clock time from `started` (2026-12-03T21:37:49Z) to the end of the work (`closeout:waiting:1`, 2026-12-04T04:51:41Z): 7.2 hours. The close-out then waited 4.3 hours for another campaign's close-out to merge (one close-out at a time), not counted here.

The three longest gaps between two ledger events:

| Hours | After | Before |
| --- | --- | --- |
| 3.4 | `s7:blocked:9e71c763` (2026-12-04T00:35:23Z) | `s7:unblocked:9e71c763` (2026-12-04T03:56:32Z) |
| 0.6 | `s2:ideate:none` (2026-12-03T22:15:25Z) | `s3:merged`, `s4:dispatched` (2026-12-03T22:53:47Z) |
| 0.6 | `s6:verdict` (2026-12-03T23:58:09Z) | `s7:blocked:9e71c763` (2026-12-04T00:35:23Z) |

15 shorter gaps left out.

### Stops by cause

Every friction fact above, and the reason the campaign ended, with its cause
and category (`STOP_CAUSES` in `src/terrain/campaigns/closeout.py`).
"Needed you" says whether it waited for Gabriel; hours lost run until it was
unblocked, or until the work ended.

| Step | Fact | Cause | Category | Needed you | Posted | Hours lost |
| --- | --- | --- | --- | --- | --- | --- |
| s7 | block | the agent review gave no verdict (its guard refused the branch, or it never ran): the agent review of f79c9dcf686e ended 'failure' without a verdict (run 47233885033) | plumbing | yes | 2026-12-04T00:35:23Z | 3.4 |
| s3 | fix round | a fix round: the first build or review did not pass: 1 fix round(s) | agent | no | - | - |

## Checks not run

- Referee R4 was marked Not applicable in the review of step s1 (PR #645).
- Referee R5 was marked Not applicable in the review of step s1 (PR #645).
- Referee R5 was marked Not applicable in the review of step s3 (PR #652).
- Referee R5 was marked Not applicable in the review of step s5 (PR #671).
- Referee R5 was marked Not applicable in the review of step s7 (PR #680).

## Proposed harness changes (at most three)

### Notes added

N021 (builder): "Before the first commit of a task that adds a fork script, list each rule the issue states for it and test each one, then run ruff and pytest, because a fix round cost one extra review." It answers the s3 row of "Stops by cause" (category agent, 1 fix round). The s7 block is plumbing, so it gives no note and goes to `harness/failure-log.md`.

No old note was merged or removed.

### Checks in code proposed

1. Friction fact: s7, the agent review of f79c9dcf686e ended 'failure' without a verdict (run 47233885033), 3.4 hours lost. Check: when the agent review run ends without a verdict, count it as a plumbing block that names the guard that stopped it and restarts the review once. File: `src/terrain/campaigns/closeout.py`. Proposed only.

## Suggested next variants (not run)

These are suggestions only. None was run, and none is part of this campaign. They are the variants the tick refused or listed (see "Forks"):

- Drop towns that border a town with a SAMU base, so the controls are less contaminated by neighbours' bases. It needs the library rule `min_clusters`, which is not confirmed, and a definition of neighbours.
- A count outcome (number of health-claim candidacies per town-cycle) instead of shares, to separate fewer brokers from more. It ranked third at s4 and had no room.
- A service-wide question (any service claim against no claim). It is a question fork, and it only makes sense after the s4 result is known.

## Decisions for Gabriel

The recommendations below are the agent's, not Gabriel's.

1. What status should idea 0021 take?
   - Option A: `promising`.
   - Option B: `parked`.
   - Option C: `dead`.
   - Agent's recommendation: option A, `promising`. The plan's own path survived its kill rules (s2 and s4), so `dead` does not apply, and both forks survived (2 forks tried at s4). It is weak: the health-claim share rose after the first unit (s4 `share_health` coef 0.001429, p 0.02726), which is the opposite of the declared fall, and with a trend for the treated towns it is -0.000244 (p 0.7777). `parked` is the alternative. Nothing here is a finding.
2. Whether to prepare one design for the confirmation half?
   - Option A: no, not yet.
   - Option B: yes, prepare one design on the main triple difference with the trend.
   - Agent's recommendation: option A, no. The sign is opposite to the prediction and the pre-period coefficients are negative (p 0.03945 and 0.0311), so no clear design stands out. If a design is registered later, its registration must list every fork tried: f1 and f2 (decision 0015, F10). This campaign has not touched the confirmation half.
3. Whether to open a follow-up task or campaign?
   - Option A: no.
   - Option B: yes, a follow-up that drops towns bordering a SAMU base, once `min_clusters` is confirmed, and adds the count outcome.
   - Agent's recommendation: option B, yes, as a suggestion for a new campaign, with its own kill rules. The neighbour contamination is a stated limit of every run here. It is not run here.
