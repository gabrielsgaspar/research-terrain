# Campaign 0041 ledger

| Step | Kind | Status | Verdict | Links |
| --- | --- | --- | --- | --- |
| s1 | task | done | merged | #965, PR #967 |
| s2 | explore_run | done | survived | PR #969, run 48002623822, `research/explore-runs/0041/48002623822.md` |
| s3 | task | done | merged | #971, PR #972 |
| s4 | explore_run | done | killed | PR #975, run 48014369348, `research/explore-runs/0041/48014369348.md` |

Budget used: max_explore_runs 2 of 2, max_model_jobs 6 of 12, max_pipeline_runs 0 of 0, max_tasks 2 of 2.

Kill rules, as the tick applied them to the run records:

- s2: k1 (Coverage (idea 0041 k1, plans): fewer than 1,500 exploration-half towns of the fit rows with an accepted (CIENTE) Pix plan of plan year 2020-2024 that puts value on function 13, 15, 20, 26 or 27): `coverage.visible_towns < 1500`, observed 2601, not met
- s2: k2 (Coverage (idea 0041 k1, accounts): fewer than 95% of the exploration-half towns have a reported Siconfi year in 2020-2024): `coverage.reported_share < 0.95`, observed 0.9992813510600072, not met
- s2: k3 (Power at the gate (idea 0041 k2): 2.8 x the town-clustered SE of beta_0 + beta_1, from the primary model run on the real fit rows and real treatment with each town's class spending of year t-5 x 1.33 per inhabitant of year t in place of its spending of year t, is above 0.20 (0.8 x 0.25)): `power.mde > 0.2`, observed 0.1645135923327154, not met
- s2: k4 (Some gate number (a count, a share, a standard error, an MDE) is not a finite number): `estimates.finite != True`, observed True, not met
- s4: k1 (Power at the main run (idea 0041 k3): the realised MDE of beta_0 + beta_1, 2.8 x its town-clustered SE on the real outcome, is above 0.25 reais per real; the run is inconclusive and cannot count as a test): `power.mde > 0.25`, observed 0.39361562647854503, met: the step is killed
- s4: k2 (Anticipation (idea 0041 k4): the lead term (Pix of plan year t+1 on spending of year t) is above 0.25 with p below 0.05 (two-sided, town-clustered); spending rises before the money): `lead.fail == 1`, observed 0, not met
- s4: k3 (Against the idea (idea 0041 k5): the 95% upper bound of beta_0 + beta_1 is below 0.42 (the fungibility benchmark 0.17 plus 0.25)): `main.ci_high < 0.42`, observed 1.6233360780460906, not met
- s4: k4 (Some primary estimate, standard error, p-value or bound is not a finite number): `estimates.finite != True`, observed True, not met
