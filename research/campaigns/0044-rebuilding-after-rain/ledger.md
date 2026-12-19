# Campaign 0044 ledger

| Step | Kind | Status | Verdict | Links |
| --- | --- | --- | --- | --- |
| s1 | task | done | merged | #994, PR #997 |
| s2 | explore_run | done | survived | PR #1003, run 48053554656, `research/explore-runs/0046/48053554656.md` |
| s3 | task | done | merged | #1006, PR #1008 |
| s4 | explore_run | done | killed | PR #1022, run 48074363475, `research/explore-runs/0046/48074363475.md` |

Budget used: max_explore_runs 2 of 2, max_model_jobs 10 of 14, max_pipeline_runs 0 of 0, max_tasks 2 of 2.

Kill rules, as the tick applied them to the run records:

- s2: k1 (Coverage (idea 0046): fewer than 14,000 exploration-half town-years of 2019-2024 are declared (reported) and have the shock (ext_t and ext_lag known) (set knowing treatment-side counts only)): `coverage.rows < 14000`, observed 16649, not met
- s2: k2 (Coverage (idea 0046): fewer than 1,500 of those town-years have ext_t = 1 (set knowing treatment-side counts only)): `coverage.shocked_rows < 1500`, observed 2301, not met
- s2: k3 (Validity (idea 0046): in the placebo fit (the planned model on the declared 2013-2018 rows, the shocks of t+3 and t+2 in place of ext_t and ext_lag), the t+3 term has a town-clustered p below 0.05 and an absolute value of at least 0.0477 (half of 0.0953): future rain cannot move spending): `placebo.validity_fail == 1`, observed 0, not met
- s2: k4 (Power at the gate (idea 0046, R-POWER with margin): 2.8016 x the larger of the town-clustered and state-clustered SEs of the t+3 term of that placebo fit is above 0.0762 (0.8 x 0.0953) (set after seeing: the idea's pre-check computed it, 0.0679)): `power.mde > 0.0762`, observed 0.06683547901770369, not met
- s2: k5 (Some gate estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met
- s4: k1 (Power at the main run (idea 0046): the realised MDE of b (the ext_t term), 2.8016 x the larger of its town-clustered and state-clustered SEs, is above 0.0953; the run is inconclusive and cannot count as a test): `power.mde > 0.0953`, observed 0.04590219460918005, not met
- s4: k2 (Against the idea (idea 0046): the 95% interval of b (town clusters) lies inside (-0.0953, 0.0953): extreme rain moves the town's spending on these functions in the shock year by less than 10% either way): `contrast.inside_band == 1`, observed 1, met: the step is killed
- s4: k3 (Some main-run estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met
