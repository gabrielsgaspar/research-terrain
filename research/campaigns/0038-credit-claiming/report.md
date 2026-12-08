# Campaign 0038 report: Credit claiming on the floor: do federal deputies name the base towns their amendment money reaches?

What we tested: whether a federal deputy's speeches name a base town more in the years the deputy's individual amendment money is paid there, on the exploration half only.
What happened: the gate survived (MDE share 0.1968), but the main run was killed by its power rule (realised MDE share 0.276 against 0.25), with a payment term of 0.243 of the base rate (95% interval 0.0497 to 0.436).
What it means: on the exploration half the payment term is small and positive and the lead term is smaller, but the design was less powered than the gate showed, and nothing here is a finding.
Decisions for you: 3 decisions, the first being the idea's status, where the agent recommends `parked`.

## Summary

All four steps finished. Step s1 (task, #925, PR #927) built the gate script. Step s2 (PR #932, run 47962844695) ran it and survived: no kill rule was met. Step s3 (task, #934, PR #936) built the main script. Step s4 (PR #939, run 47971748030) ran it and was killed by k1, the power rule: the realised minimum detectable effect was 0.27582223934128 of the base rate, above 0.25.

The campaign took 2.4 hours, with no blocks, no fix round and no repair. Nothing here is a finding.

## What ran

From the tick's ledger (`research/campaigns/0038-credit-claiming/ledger.md`):

- s1 (task, #925, PR #927): done, merged.
- s2 (explore run, PR #932, run 47962844695): done, survived. Record: `research/explore-runs/0039/47962844695.md`.
- s3 (task, #934, PR #936): done, merged.
- s4 (explore run, PR #939, run 47971748030): done, killed. Record: `research/explore-runs/0039/47971748030.md`.

## Results and their limits

These are exploration-half results. Nothing here is a finding. Sources: the gate record `research/explore-runs/0039/47962844695.md` and the main record `research/explore-runs/0039/47971748030.md`.

Gate (s2):

- Primary rows: N = 54469, MDE share of the base rate 0.1968 (the idea's own projection was 0.17; k1 reads the 0.25 bar).
- Reported only: with other regressors in R2, MDE share 0.2153; with the lag not required, N = 69484 and MDE share 0.1639.
- Author link: the smallest deputy share is 0.8686 (bar 0.8) and the smallest money share is 0.9114 (bar 0.85).

Main run (s4):

- The payment-year term is 0.243 of the base rate (95% interval 0.0497 to 0.436); the record calls this below the 25% worth knowing. b = 0.00787, SE 0.00319, n = 54469. The base rate of `mention` is 0.0324.
- Lead (money next year): b = 0.00249; lag (money last year): b = 0.000204. `pay_minus_lead` is 0.00538; lead share 0.0769, lag share 0.0063.
- Reported only: count b = 0.0037; reais per valid vote b = 5.45e-05; all years, no lag, b = 0.00207 (n = 69484); Pix in the year, from 2020, b = 0.011 (n = 27381); tied payments in the year, from 2020, b = 0.00338; Pix minus tied 0.00764 (SE 0.00753). The Pix split is descriptive, not powered.
- The "other actors" check of the payment term failed (Forbidden), so it has no result.

Limits:

- One half of the municipalities, so nothing here is a finding.
- The interval for the payment term is wide: its upper end (0.436) is well above 0.25 of the base rate, so a precise null is not shown (k2 not met).
- The step was killed on power, so it cannot count as passing a test.

Unexplained differences:

- MDE share of the base rate: 0.1968 in `research/explore-runs/0039/47962844695.md` (gate) against 0.276 in `research/explore-runs/0039/47971748030.md` (main). The gate record says it used the idea's fallback base rate; the main record says its own base rate is 0.0324. That is a likely cause, but no record states that it explains the whole gap. Unexplained.
- Base rate: 0.0452 (the idea's fallback, used by k1) in `research/explore-runs/0039/47962844695.md` against 0.0324 (mean of `mention` over the fitted rows) in `research/explore-runs/0039/47971748030.md`. The records say which source each used. They do not say why the two differ by this much. Unexplained.
- Row count: N = 54469 in both records. No difference.

## Kill rules applied

As the tick applied them to the run records (all outcomes match the Verdict column of the ledger: s2 survived, s4 killed):

- s2: k1 (Power (idea 0039 g1 on the real rows): 2.8 x SD x F x sqrt(deff) / sqrt(N s (1 - s)), with N, s and F measured on the exploration-half 2016-2024 pair-years of the main run (deputy linked, deputy spoke that year, rain shock known, lag known) and the idea's fallback base rate 4.52%, SD 0.1646 and deff 1.067, is above 25% of the base rate; no mention read): `power.mde_share > 0.25`, observed 0.19678873601122204, not met
- s2: k2 (Link (idea 0039 g2, deputies): in some term, fewer than 80% of the deputies with an exploration-half base town have their CGU author linked to their Câmara id and TSE candidacy): `link.deputy_share_min < 0.8`, observed 0.8685714285714285, not met
- s2: k3 (Link (idea 0039 g2, money): in some term, less than 85% of the individual amendment reais of the legislature's authors (senators' excluded) are paid by authors linked to a deputy id): `link.money_share_min < 0.85`, observed 0.9114047181652953, not met
- s2: k4 (Some gate number (an MDE, an R², a share) is not a finite number): `estimates.finite != True`, observed True, not met
- s4: k1 (The realised minimum detectable effect of the payment term, 2.8 x the larger of the two clustered SEs, is above 25% of the base rate (mean of mention on the fitted rows)): `power.mde_share > 0.25`, observed 0.27582223934128, met: the step is killed
- s4: k2 (Against the idea (precise null): the 95% upper bound of the payment-year term, as a share of the base rate, is below 0.25): `main.ci_high_share < 0.25`, observed 0.43563088599266314, not met
- s4: k3 (Against the idea (talk before money): the lead term (payment in t + 1) is at least as large as the payment-year term): `main.pay_minus_lead <= 0`, observed 0.00537551429091929, not met
- s4: k4 (Some primary estimate, standard error, p-value or share is not a finite number): `estimates.finite != True`, observed True, not met

Only s4 k1 was met.

## Budget used

Budget used: max_explore_runs 2 of 2, max_model_jobs 6 of 12, max_pipeline_runs 0 of 0, max_tasks 2 of 2.

## Stops and blocks

What slowed the campaign down, counted by the tick from the ledger, the
issues, the plan and review comments, the pull requests and the runs. A fix
round is one agent review after the first.

### Blocks

None.

### Task steps with more than one plan or a fix round

None.

One plan and no fix round: s1, s3.

### Run steps that took more than one run

None.

### Repairs

None.

### Time

Wall-clock time from `started` (2026-12-08T00:30:12Z) to `finished` (2026-12-08T02:56:32Z): 2.4 hours.

The three longest gaps between two ledger events:

| Hours | After | Before |
| --- | --- | --- |
| 0.6 | `s3:filed` (2026-12-08T01:58:02Z) | `s3:merged`, `s4:dispatched` (2026-12-08T02:33:11Z) |
| 0.5 | `s1:filed` (2026-12-08T00:36:20Z) | `s1:merged` (2026-12-08T01:05:10Z) |
| 0.4 | `s2:dispatched` (2026-12-08T01:28:26Z) | `s2:verdict` (2026-12-08T01:52:13Z) |

4 shorter gaps left out.

### Stops by cause

Every friction fact above, and the reason the campaign ended, with its cause
and category (`STOP_CAUSES` in `src/terrain/campaigns/closeout.py`).
"Needed you" says whether it waited for Gabriel; hours lost run until it was
unblocked, or until the work ended.

None.

## Checks not run

- Referee R4 was marked Not applicable in the review of step s1 (PR #927).
- Referee R5 was marked Not applicable in the review of step s1 (PR #927).
- Referee R5 was marked Not applicable in the review of step s3 (PR #936).

Every step finished and every kill rule was applied. The only items are the three referee rows above, each marked "Not applicable" in the review named there; the campaign file allows R4 and R5.

## Proposed harness changes (at most three)

### Notes added

None. No row of "Stops by cause" is agent, spec or design, so no note was added. The Scoreboard has one new row for 0038.

### Checks in code proposed

None. There is no friction fact to answer.

## Suggested next variants (not run)

- A measure with a higher base rate than the yearly mention of a base town (for example, any mention of the deputy's base region), so the same standard error is a smaller share of it. It would need its own power check first.
- Pooling the payment term across terms or towns, to narrow the interval. It would need its own power check first.

These are suggestions and were not run.

## Decisions for Gabriel

The recommendations below are the agent's, not Gabriel's.

1. The idea's status (idea 0039). Options: `promising`, `parked`, `dead`. Recommended by the agent: `parked`. The main step was killed on power (realised MDE share 0.276 against 0.25), because the realised base rate (0.0324) is below the fallback (0.0452). The payment term (0.243 of the base rate, interval 0.0497 to 0.436) was not ruled out, so `dead` is too strong; the step was killed, so `promising` is too strong.
2. Whether to register a confirmation-half design for idea 0039. Options: register, do not register. Recommended by the agent: do not register, because a killed step cannot count as passing a test.
3. Whether to open a follow-up campaign aimed at power. Options: open one, do not open one. Recommended by the agent: do not open one now; a new measure or pooled design would need its own power check before a campaign.
