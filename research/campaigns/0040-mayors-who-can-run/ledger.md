# Campaign 0040 ledger

| Step | Kind | Status | Verdict | Links |
| --- | --- | --- | --- | --- |
| s1 | task | done | merged | #951, PR #954 |
| s2 | explore_run | done | survived | PR #958, run 47992443349, `research/explore-runs/0042/47992443349.md` |
| s3 | task | done | merged | #962, PR #966 |
| s4 | explore_run | done | killed | PR #973, run 48011014992, `research/explore-runs/0042/48011014992.md` |

Budget used: max_explore_runs 2 of 2, max_model_jobs 12 of 12, max_pipeline_runs 0 of 0, max_tasks 2 of 2.

Kill rules, as the tick applied them to the run records:

- s2: k1 (Coverage (idea 0042 k1, rows): fewer than 5,000 exploration-half linked base pair-years in 2020 or 2024 with an eligible (first-term) mayor, on the fit rows): `coverage.d_pair_years < 5000`, observed 11652, not met
- s2: k2 (Coverage (idea 0042 k1, towns): fewer than 800 exploration-half towns among those pair-years): `coverage.d_towns < 800`, observed 2686, not met
- s2: k3 (Power at the gate (idea 0042 k2): 2.8 x SD / sqrt(N x V) x 1.75 is above 0.8 x 25% of the base rate, with N the fit rows (linked pair-years 2017-2024 with a known mayor eligibility), V the residual variance of D on pair x mayor-term and deputy-year effects, and the base rate and residual SD of any payment on the same rows and effects with no D): `power.mde_share > 0.2`, observed 0.13104303235499662, not met
- s2: k4 (Some gate number (a count, a moment, an MDE, an R²) is not a finite number): `estimates.finite != True`, observed True, not met
- s4: k1 (Power at the main run (idea 0042 k3): the realised MDE of the D term, 2.8 x the larger of its deputy-clustered and town-clustered SEs, is above 25% of the base rate on the fit rows; the run is inconclusive and cannot count as a test): `power.mde_share > 0.25`, observed 0.1129753039699474, not met
- s4: k2 (Placebo (idea 0042 k4, one-sided, amended 2026-12-08): the eligible x first-year-of-term term (2017, 2021), fitted in the same model, is at least +25% of the base rate (the sign of the claim) with p below 0.05; a negative placebo term is reported, not a kill): `placebo.fail == 1`, observed 0, not met
- s4: k3 (Against the idea (idea 0042 k5): the 95% upper bound of the D term is below 25% of the base rate): `main.ci_high_share < 0.25`, observed 0.026458560513920083, met: the step is killed
- s4: k4 (Some primary estimate, standard error, p-value or share is not a finite number): `estimates.finite != True`, observed True, not met
