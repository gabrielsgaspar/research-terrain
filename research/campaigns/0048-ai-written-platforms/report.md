# Campaign 0048 close-out report

What we tested: whether language models wrote at least a tenth of the text of the 2024 mayoral platforms, and whether the gap between candidates narrowed (idea 0050, 2016, 2020 and 2024, exploration half).
What happened: the gate survived every kill rule, and the main run found a 2024 mixture share alpha of 0.006 (95% interval 0.005 to 0.007), below the bar of 0.1, so it was killed by its rule k1.
What it means: on the exploration half, language models wrote very little of the 2024 platforms as this measure sees them, and nothing here is a finding.
Decisions for you: 2 decisions, each with the agent's recommendation first.

## Summary

Campaign 0048 ran one build, a gate and a main run on the platforms of 2016, 2020 and 2024, exploration half only (`research/ideas/0050-ai-written-platforms.md`, decision 0010 in `research/decisions/0010-campaigns.md`). The gate (`research/explore-runs/0050/50516518214.md`) passed all seven of its rules: the placebo share alpha was 0.004 and recall on the held-out reference was 1.000. The main run (`research/explore-runs/0050/50519013484.md`) gave a 2024 alpha of 0.006 with upper end 0.006822056805010993, below the bar of 0.1, so step s3's rule k1 (the idea's k7) was met and the step was killed. All 3 steps finished, in 1.2 hours.

## What ran

- s1 (pipeline run, PR #1058, run 50513998827): the build of the platform texts. Recorded.
- s2 (explore run 50516518214, PR #1061): the gate, which reads 2016, 2020 and the model-written reference only. Survived.
- s3 (explore run 50519013484, PR #1063): the main run, which reads 2024. Killed by k1.

The full table is in `research/campaigns/0048-ai-written-platforms/ledger.md`.

## Results and their limits

These are exploration-half results. Nothing here is a finding.

- A. Share (`research/explore-runs/0050/50519013484.md`): alpha 0.006 (95% interval 0.005 to 0.007); placebo 0.004. Reading against the bar of 0.1: "against". Flagged platforms 0.031 of 6941; placebo 0.028; recall 1.000; corrected share 0.003. Excess words: 221 against the trend, 293 against 2020 flat, placebo 190.
- B. Who (descriptive): flagged shares were lower, not higher, for no college degree (0.025 against 0.034), women (0.021 against 0.032), aged 50 or more (0.028 against 0.033), the five largest parties (0.028 against 0.034) and the smaller half of towns (0.028 against 0.034). Candidates chose, so none of this is causal.
- C. Levelling: the term was 0.018 (SE 0.026; 95% interval -0.033 to 0.068) against a 2020 gap of 0.297 log points. Not powered (gate MDE 0.073). Reading: "untested".
- D. Sameness and local content (descriptive): similarity to other towns' platforms had a 2024 break of -0.0202, and the town's own name per 1,000 words a break of -0.0609 (95% interval -0.2256 to 0.1039).
- E. Votes: reduced form -0.0128 (95% interval -0.0319 to 0.0062); the implied effect is n/a. Reading: "untested".
- Gate (`research/explore-runs/0050/50516518214.md`): 6232 scored platforms in 2016 and 7394 in 2020; 240 usable reference documents; placebo alpha 0.004 (limit 0.05); flagged 0.028 (limit 0.05); largest known-mixture error 0.022 (limit 0.05).

Limits, as the records and the idea file state them:

- The reference was written by Claude models. Candidates most likely used other chat models, so the share may be a lower bound.
- Light edits are missed: the share is of text substantially written by a model.
- The interval of the share redraws towns only, so it is somewhat too narrow.
- The levelling and vote questions had no power, so they read "untested". Only the share was tested.
- The gate's placebo term for levelling was -0.056 (SE 0.026, p 0.032), not near zero.

Unexplained differences:

- Platforms with text in 2016 and 2020. The kill rule k1 text in the ledger (`research/campaigns/0048-ai-written-platforms/ledger.md`) gives 6,324 and 7,636, counts of platforms with text when the rule was set. The gate record (`research/explore-runs/0050/50516518214.md`) gives 6712 and 7685. The idea file (`research/ideas/0050-ai-written-platforms.md`) says the earlier counts were candidacies with votes. The difference is not explained by the records.
- The levelling bar. The gate record (`research/explore-runs/0050/50516518214.md`) says "MDE 0.073 against 0.059 (0.8 x a quarter of the gap)". The main record (`research/explore-runs/0050/50519013484.md`) says "smallest effect worth knowing 0.074; gate MDE 0.073". The two records give different bars (0.059 and 0.074) for the same question. Either way the term is not powered and reads "untested".
- Size of the 2024 sample. The main record gives 6941 platforms in A. The two Ns in each row of B add to 6938 for three groups, 6941 for the party row and 6617 for the town-size row (`research/explore-runs/0050/50519013484.md`). This is inside one record, not between two.

## Kill rules applied

All 9 rules were applied to the run records. One was met.

- s2 k1 (`coverage.docs_min < 4500`): observed 6232, not met. Survived.
- s2 k2 (`reference.docs_usable < 200`): observed 240, not met. Survived.
- s2 k3 (`placebo.alpha > 0.05`): observed 0.004027245011638671, not met. Survived.
- s2 k4 (`placebo.flag_share > 0.05`): observed 0.02772518258047065, not met. Survived.
- s2 k5 (`validation.recall < 0.8`): observed 1.0, not met. Survived.
- s2 k6 (`validation.mixture_max_error > 0.05`): observed 0.022431082261485602, not met. Survived.
- s2 k7 (`estimates.finite != True`): observed True, not met. Survived.
- s3 k1 (`adoption.alpha_hi < 0.1`): observed 0.006822056805010993, met: the step is killed.
- s3 k2 (`estimates.finite != True`): observed True, not met.

## Budget used

Budget used: max_explore_runs 2 of 2, max_model_jobs 0 of 0, max_pipeline_runs 1 of 1, max_tasks 0 of 0.

## Stops and blocks

What slowed the campaign down, counted by the tick from the ledger, the
issues, the plan and review comments, the pull requests and the runs. A fix
round is one agent review after the first.

### Blocks

None.

### Task steps with more than one plan or a fix round

None.

### Run steps that took more than one run

None.

### Repairs

None.

### Time

Wall-clock time from `started` (2026-12-19T16:56:07Z) to `finished` (2026-12-19T18:06:43Z): 1.2 hours.

The three longest gaps between two ledger events:

| Hours | After | Before |
| --- | --- | --- |
| 0.4 | `s1:recorded`, `s2:dispatched` (2026-12-19T17:19:57Z) | `s2:verdict`, `s3:dispatched` (2026-12-19T17:43:55Z) |
| 0.4 | `s1:dispatched`, `started` (2026-12-19T16:56:07Z) | `s1:recorded`, `s2:dispatched` (2026-12-19T17:19:57Z) |
| 0.4 | `s2:verdict`, `s3:dispatched` (2026-12-19T17:43:55Z) | `finished`, `s3:verdict` (2026-12-19T18:06:43Z) |

### Stops by cause

Every friction fact above, and the reason the campaign ended, with its cause
and category (`STOP_CAUSES` in `src/terrain/campaigns/closeout.py`).
"Needed you" says whether it waited for Gabriel; hours lost run until it was
unblocked, or until the work ended.

None.

## Checks not run

None.

## Proposed harness changes (at most three)

### Notes added

None.

### Checks in code proposed

None.

## Suggested next variants (not run)

Any variant formed after seeing this result is post hoc (R-POSTHOC): its file must say so, and its result goes to the confirmation list, never into evidence as a test.

- A reference made by rewriting old platforms (true share one, same content), an owner step under decision 0018, to check whether the share is a lower bound.
- A reference written by other model families than Claude, to see whether the 2024 share moves.
- Levelling with a design that has power, since the gate MDE of 0.073 was above the bar.

## Decisions for Gabriel

The recommendations are the agent's, not yours.

1. The idea's status (`research/ideas/0050-ai-written-platforms.md`). Options: `promising`, `parked`, `dead`. Recommended: `dead`, because the whole 95% interval of alpha (0.005 to 0.007) lies below the bar of 0.1 and the gate showed the measure works (recall 1.000, placebo 0.004). This close-out sets `dead` in the idea file; you accept it by approving the pull request.
2. Whether to open a follow-up campaign on a different reference or a rewrite reference. Options: open it, or do not. Recommended: do not, because the measure recovered known mixtures within 0.022 and the share is far below the bar; a lower bound from one model family is unlikely to close a gap of that size.
