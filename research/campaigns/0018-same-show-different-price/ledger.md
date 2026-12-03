# Campaign 0018 ledger

| Step | Kind | Status | Verdict | Links |
| --- | --- | --- | --- | --- |
| s1 | task | done | merged | #577, PR #579 |
| s2 | explore_run | done | killed | PR #580, run 47175180511, `research/explore-runs/0015/47175180511.md` |
| s3 | task | skipped | step s2 was killed |  |
| s4 | explore_run | skipped | step s3 was skipped |  |

Budget used: max_explore_runs 1 of 2, max_model_jobs 7 of 14, max_pipeline_runs 0 of 0, max_tasks 1 of 2.

Kill rules, as the tick applied them to the run records:

- s2: k1 (One-show commitments hold less than 80% of the reais of exploration-half single-show attempts (artist, date and fee present)): `k1.share_single < 0.8`, observed 0.690873416963615, met: the step is killed
- s2: k2 (Fewer than 100 artists have at least 5 public shows within 12 consecutive months in the exploration half): `k2.artists_5_in_12 < 100`, observed 50, met: the step is killed
- s2: k3 (Commitments matched to an IBGE municipality hold less than 95% of the reais): `k3.matched_share < 0.95`, observed 1.0, not met
- s2: k4 (The design cannot detect a 10% election-year premium: MDE of D1 at sigma 1.283 above ln 1.10): `power.mde_sigma_1283 > 0.09531`, observed 3.660077832969231, met: the step is killed
