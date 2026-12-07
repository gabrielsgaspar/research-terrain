# Campaign 0034 ledger

| Step | Kind | Status | Verdict | Links |
| --- | --- | --- | --- | --- |
| s1 | task | done | merged | #869, PR #874 |
| s2 | pipeline_run | done | recorded | repair #879, PR #896, run 47908666836 |
| s3 | task | done | merged | #877, PR #878 |
| s4 | explore_run | done | killed | PR #899, run 47910587974, `research/explore-runs/0034/47910587974.md` |
| s5 | task | skipped | step s4 was killed |  |
| s6 | explore_run | skipped | step s5 was skipped |  |

Budget used: max_explore_runs 1 of 2, max_model_jobs 12 of 20, max_pipeline_runs 1 of 1, max_tasks 2 of 3.

Kill rules, as the tick applied them to the run records:

- s4: k1 (Fewer than 1,500 exploration-half municipal-election town-windows in the seven fresh states where the town reports commitments in all 36 months of its own window): `coverage.town_windows_municipal < 1500`, observed 3127, not met
- s4: k2 (The minimum detectable municipal-election-year January-June excess in show payments, from non-election years only (campaign 0020's gate formula), is above 10% of the non-election-year January-June mean): `power.mde_share > 0.1`, observed 0.13139722021565078, met: the step is killed
- s4: k3 (In Paraná's exploration half, MiDES show payments built with idea 0034's rule number less than 80% or more than 125% of tcepr_shows_panel's in the same town-years of 2015-2017 and 2023-2025): `measure.pr_outside == 1`, observed 0, not met
- s4: k4 (Among dated non-election-year show payments in the fresh states, less than 70% of their reais have the show in the commitment month or the month either side): `dating.share_within_1m < 0.7`, observed 0.7916306573087628, not met
- s4: k5 (Some gate number (power, measure or dating) is not a finite number): `estimates.finite != True`, observed True, not met
