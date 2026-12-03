# Campaign 0018 report: Same show, different price: does the gap in fees Paraná towns pay for the same artist follow election incentives, unmonitored money or buyer capacity?

What we tested: whether the gap in fees that Paraná towns pay for the same artist follows election incentives, unmonitored money or buyer capacity, starting with a gate on the exploration half that counts rows and shares and compares no fee.
What happened: the gate (s2) met three of its four kill rules (k1, k2 and k4), so the main-run task (s3) and the main run (s4) did not run, and no fork was declared.
What it means: on the exploration half, the Paraná show data are too thin to detect a 10% election-year premium (minimum detectable effect 3.66 ln points against 0.09531); nothing here is a finding.
Decisions for you: 3 decisions, the first being the idea's status, where the agent recommends `dead`.

## Summary

Step s1 was a task (#577, PR #579) and built the gate script. Step s2 ran it (PR #580, run 47175180511). It met k1 (one-show reais are 69.1% of single-show attempts, against a rule of 80%), k2 (50 artist keys with 5 one-show commitments in 12 consecutive months, against 100) and k4 (minimum detectable effect 3.66 ln points, against 0.09531). It did not meet k3 (matched share 100.0%). Step s3 and step s4 were skipped because s2 was killed, and no fork was declared. Nothing here is a finding.

## What ran

From the tick's ledger (`research/campaigns/0018-same-show-different-price/ledger.md`):

- s1 (task, #577, PR #579): done, merged.
- s2 (explore run, PR #580, run 47175180511): done, killed. Record: `research/explore-runs/0015/47175180511.md`.
- s3 (task): skipped, step s2 was killed.
- s4 (explore run): skipped, step s3 was skipped.

## Results and their limits

These are exploration-half results. Nothing here is a finding. The gate counts rows and shares and compares no fee, and it fits no model. Source: `research/explore-runs/0015/47175180511.md` (and its `.json` record).

Gate run (s2, `research/explore-runs/0015/47175180511.md`):

- Measurement (k1): one-show reais over single-show attempts 69.1% (the number the rule reads). Strict reading, one-show reais over all reais: 51.3%. Rows with artist, date and fee over all rows (literal reading): 51.5%. Bundles over all reais (descriptive): 17.3%.
- Scale (k2): 50 artist keys with at least 5 one-show commitments within 12 consecutive months, of 1479 keys and 3481 one-show rows.
- Geography (k3): reais matched to an exploration-half municipality 100.0%.
- Power (k4): information S_pre 1.667 and S_out 18.83; cells with both kinds of buyer: 3 before elections and 37 otherwise; mean buyers per cell 1.044. Minimum detectable effect of D1: 3.66 ln points at sigma 1.283 (the number the rule reads), 0.8558 at 0.3, 1.426 at 0.5 and 1.997 at 0.7. The rule's limit is 0.09531.
- Counts: 9751 rows, 3481 one-show rows, 199 buyers.

Limits:

- One half of the municipalities. Paraná only. The gate compares no fee, so it says nothing about whether fees differ.
- The power formula ignores clustering by buyer, so it is optimistic: the main run's real precision would be lower.
- Sigma 1.283 is cited from Best, Hjort and Szakonyi (October 2019 working paper, section 4.3). The spread within one artist and month is probably smaller. Even at sigma 0.3 the minimum detectable effect (0.8558 ln points) is above 0.09531, so the rule would not pass at the smaller sigma either.
- k1 reads the share over single-show attempts. The strict reading (51.3%) is lower still.

Unexplained differences: None found. There is one run record for this campaign. Its `research/explore-runs/0015/47175180511.md` file says "buyers 199", and the `.json` record's `towns` field is 199: the same quantity under two names, not a difference.

## Kill rules applied

As the tick applied them to the run records (all outcomes match the Verdict column of the ledger):

- s2: k1 (One-show commitments hold less than 80% of the reais of exploration-half single-show attempts (artist, date and fee present)): `k1.share_single < 0.8`, observed 0.690873416963615, met: the step is killed
- s2: k2 (Fewer than 100 artists have at least 5 public shows within 12 consecutive months in the exploration half): `k2.artists_5_in_12 < 100`, observed 50, met: the step is killed
- s2: k3 (Commitments matched to an IBGE municipality hold less than 95% of the reais): `k3.matched_share < 0.95`, observed 1.0, not met
- s2: k4 (The design cannot detect a 10% election-year premium: MDE of D1 at sigma 1.283 above ln 1.10): `power.mde_sigma_1283 > 0.09531`, observed 3.660077832969231, met: the step is killed

The verdict is: s2 killed, as in the ledger. The kill rules of s4 were never applied (see "Checks not run").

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

- s2: Extend the market to Minas Gerais (TCE-MG SICOM open data, 853 towns) and pool it with Paraná, so more artists repeat ac: TCE-MG is not in data/approved-publishers.yaml, so a fork cannot bring it in (F7). It would also need new acquire and build steps beyond the 4-step limit per fork. The campaign …
- s2: A better artist extraction in the tcepr_shows_panel build (resolve multi_artist and no_artist commitments), then rerun t: This is a change to a plan-owned build, and the campaign file calls it 'a build change, not a campaign step'. Even if k1 rose above its threshold, k2 (50 artists) and k4 (MDE 3.…
- s2: Coarser comparison cells (artist x quarter or artist x year) for the election-year premium: A one-change spec fork inheriting s2's rules. It would raise S_pre from 1.67, but the 3 pre-election cells with both kinds of buyer and the 1.044 buyers per cell suggest the MDE would stay many times above l…
- s2: A separate idea: do pre-election years raise show spending per inhabitant more among re-election-eligible mayors (town-y: That is a different outcome and a different design (spending volume, not price dispersion within an artist), so it is not a fork of this step. It belongs in the close-out report…

## Budget used

From the tick's ledger: max_explore_runs 1 of 2, max_model_jobs 7 of 14, max_pipeline_runs 0 of 0, max_tasks 1 of 2.

## Stops and blocks

What slowed the campaign down, counted by the tick from the ledger, the
issues, the plan and review comments, the pull requests and the runs. A fix
round is one agent review after the first.

### Blocks

None.

### Task steps with more than one plan or a fix round

| Step | Plans posted | Fix rounds | Model jobs |
| --- | --- | --- | --- |
| s1 | 1 | 2 | 7 |

### Run steps that took more than one run

None.

### Repairs

None.

### Time

Wall-clock time from `started` (2026-12-03T16:28:14Z) to `finished` (2026-12-03T18:50:55Z): 2.4 hours.

The three longest gaps between two ledger events:

| Hours | After | Before |
| --- | --- | --- |
| 2.1 | `s1:filed` (2026-12-03T16:29:02Z) | `s1:merged`, `s2:dispatched` (2026-12-03T18:33:40Z) |
| 0.2 | `s1:merged`, `s2:dispatched` (2026-12-03T18:33:40Z) | `s2:ideate`, `s2:verdict`, `s3:skipped`, `s4:skipped` (2026-12-03T18:48:25Z) |
| 0.0 | `s2:ideate`, `s2:verdict`, `s3:skipped`, `s4:skipped` (2026-12-03T18:48:25Z) | `finished`, `s2:ideate:none` (2026-12-03T18:50:55Z) |

1 shorter gap left out.

### Stops by cause

Every friction fact above, and the reason the campaign ended, with its cause
and category (`STOP_CAUSES` in `src/terrain/campaigns/closeout.py`).
"Needed you" says whether it waited for Gabriel; hours lost run until it was
unblocked, or until the work ended.

| Step | Fact | Cause | Category | Needed you | Posted | Hours lost |
| --- | --- | --- | --- | --- | --- | --- |
| s3 | skip | skipped because a kill rule stopped an earlier step: step s2 was killed | design | no | 2026-12-03T18:48:25Z | - |
| s4 | skip | skipped because a kill rule stopped an earlier step: step s3 was skipped | design | no | 2026-12-03T18:48:25Z | - |
| s1 | fix round | a fix round: the first build or review did not pass: 2 fix round(s) | agent | no | - | - |

## Checks not run

- Step s3 (task) did not finish (skipped: step s2 was killed).
- Step s4 (explore_run) did not finish (skipped: step s3 was skipped).
- Kill rule k1 of step s4 (Realised power too low: 3.53 x the buyer-clustered SE of D1 is above ln 1.10) was never applied: step s4 did not run to a result.
- Kill rule k2 of step s4 (Some estimate, standard error or p-value of the main run is not a finite number) was never applied: step s4 did not run to a result.
- Referee R4 was marked Not applicable in the review of step s1 (PR #579).
- Referee R5 was marked Not applicable in the review of step s1 (PR #579).

## Proposed harness changes (at most three)

### Notes added

N018 (design): "Profile the count that each scale or power rule reads before the campaign is filed, so a gate that cannot pass is found without a run." It answers the s3 and s4 rows of "Stops by cause" (category design).

N019 (builder): "Before the first commit of a script task, list each rule the issue states and test each one, then run ruff and pytest, because s1 needed 2 fix rounds." It answers the s1 row of "Stops by cause" (category agent). The review threads of PR #579 were not read, so the note names no cause for the 2 fix rounds.

No old note was merged or removed; the file held 12 notes and now holds 14.

### Checks in code proposed

None.

## Suggested next variants (not run)

These are suggestions only. None was run, and none is part of this campaign. They are the variants the tick refused or listed (see "Forks"):

- Extend the market to Minas Gerais (TCE-MG SICOM open data, 853 towns) and pool it with Paraná, so more artists repeat across towns. TCE-MG is not in `data/approved-publishers.yaml`, so a fork could not bring it in.
- A better artist extraction in the `tcepr_shows_panel` build (resolve multi_artist and no_artist commitments), then rerun the gate. This is a change to a plan-owned build, not a campaign step.
- Coarser comparison cells (artist x quarter or artist x year) for the election-year premium. It would raise S_pre from 1.667, but the 3 pre-election cells with both kinds of buyer and the 1.044 buyers per cell suggest the minimum detectable effect would stay far above 0.09531.
- A separate idea: do pre-election years raise show spending per inhabitant more among re-election-eligible mayors? That is a different outcome and design (spending volume, not price dispersion within an artist).

## Decisions for Gabriel

The recommendations below are the agent's, not Gabriel's.

1. What status should idea 0015 take?
   - Option A: `promising`.
   - Option B: `parked`.
   - Option C: `dead`.
   - Agent's recommendation: option C, `dead`. The plan's path failed (s2 killed on k1, k2 and k4) and no fork was declared, so no variant survived. k2 is 50 against 100, and the minimum detectable effect (3.66 ln points) is about 38 times 0.09531. `parked` is the alternative, if a source with more repeat artists, such as TCE-MG, is ever approved. Nothing here is a finding.
2. Whether to file a new idea on pre-election show spending per inhabitant (spending volume, not price dispersion)?
   - Option A: no.
   - Option B: yes, a new idea that uses the same show data with a different outcome.
   - Agent's recommendation: option B, yes. The campaign's data hold 9751 rows and 199 buyers, and this question does not need repeat artists.
3. Whether to register a design for the confirmation half now?
   - Option A: no.
   - Option B: yes, register one design.
   - Agent's recommendation: option A, no. The plan's step was killed and no design was tested. If a design is registered later, its registration must list every fork tried (decision 0015, F10): none were tried here. This campaign has not touched the confirmation half.
