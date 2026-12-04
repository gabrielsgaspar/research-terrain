# Campaign 0020 ledger

| Step | Kind | Status | Verdict | Links |
| --- | --- | --- | --- | --- |
| s1 | task | done | merged | #587, PR #588 |
| s2 | explore_run | done | survived | PR #591, run 47188786522, `research/explore-runs/0019/47188786522.md` |
| s3 | task | done | merged | #592, PR #597 |
| s4 | explore_run | done | survived | PR #602, run 47194444515, `research/explore-runs/0019/47194444515.md` |
| s5 (f1) | task | done | merged | #605, PR #627 |
| s6 (f1) | explore_run | done | killed (fork) | PR #630, run 47199828914, `research/explore-runs/0019/47199828914.md` |
| s7 (f2) | task | done | merged | #631, PR #634 |
| s8 (f2) | explore_run | done | killed (fork) | PR #637, run 47204268555, `research/explore-runs/0019/47204268555.md` |
| s9 (f3) | task | done | merged | #638, PR #701 |
| s10 (f3) | explore_run | done | survived (fork) | PR #709, run 47263869145, `research/explore-runs/0019/47263869145.md` |

Budget used: max_explore_runs 2 of 2, max_model_jobs 6 of 10, max_pipeline_runs 0 of 0, max_tasks 2 of 2.

Kill rules, as the tick applied them to the run records:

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
