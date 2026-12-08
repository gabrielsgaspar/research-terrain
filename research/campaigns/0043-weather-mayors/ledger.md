# Campaign 0043 ledger

| Step | Kind | Status | Verdict | Links |
| --- | --- | --- | --- | --- |
| s1 | task | done | merged | #993, PR #996 |
| s2 | explore_run | done | survived | PR #999, run 48045835354, `research/explore-runs/0045/48045835354.md` |
| s3 | task | done | merged | #1000, PR #1004 |
| s4 | explore_run | done | killed | PR #1007, run 48057534355, `research/explore-runs/0045/48057534355.md` |

Budget used: max_explore_runs 2 of 2, max_model_jobs 6 of 14, max_pipeline_runs 0 of 0, max_tasks 2 of 2.

Kill rules, as the tick applied them to the run records:

- s2: k1 (Coverage (idea 0045 k1, rows): fewer than 12,000 exploration-half winner rows of the 2004-2020 cohorts have the shock and a non-null party_wins_next (counted, no value read)): `coverage.rows < 12000`, observed 13336, not met
- s2: k2 (Coverage (idea 0045 k1, shocked rows): fewer than 2,500 of those rows have anyshock = 1): `coverage.shock_rows < 2500`, observed 3327, not met
- s2: k3 (Power at the gate (idea 0045 k2, R-POWER with margin): 2.8016 x the town-clustered SE of anyshock in the planned model fitted to the placebo outcome party_held_mayor_lag, on the same rows, is above 0.04 (0.8 x 0.05)): `power.mde > 0.04`, observed 0.03216991861258062, not met
- s2: k4 (Validity (idea 0045 k3): in that placebo fit, the anyshock coefficient has p below 0.05 (town clusters) and an absolute value of at least 0.025 (half the smallest effect worth knowing)): `validity.fail == 1`, observed 0, not met
- s2: k5 (Some gate count, estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met
- s4: k1 (Power at the main run (idea 0045 k4): the realised MDE, 2.8016 x the town-clustered SE of anyshock on party_wins_next, is above 0.05; the run is inconclusive and cannot count as a test): `power.mde > 0.05`, observed 0.032830172147343295, not met
- s4: k2 (Against the idea (idea 0045 k5): the 95% interval of the anyshock term (town clusters) lies inside (-0.05, 0.05), that is, the larger of its two ends in absolute value is below 0.05): `main.ci_abs_max < 0.05`, observed 0.02880139036079718, met: the step is killed
- s4: k3 (Some primary estimate, standard error, p-value or interval end is not a finite number): `estimates.finite != True`, observed True, not met
