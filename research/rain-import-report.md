# Rain import of research-terrain's records

Written by `scripts/rain_import.py`. Every entry's actor is `{kind: kernel, name: terrain-import}`. Its envelope's `origin` holds the source file's path and SHA-256 and, where the record has one, the record's own date and what that date is. The map from source to entry id is `research/rain-import-map.json`.

The first import (PR #1017) kept the source in the body. Each entry written again here supersedes the first import's entry for the same source (`supersedes` in the envelope, and in the map).

## Entries by type

| Type | Written this run | Of these, superseding a first-import entry | From this import, in total |
| --- | --- | --- | --- |
| agent_failure | 0 | 0 | 23 |
| decision | 0 | 0 | 25 |
| idea | 0 | 0 | 48 |
| run | 0 | 0 | 96 |
| status_change | 0 | 0 | 115 |

## First-import entries not superseded (0)

Their source no longer gives the same key (a file changed or was removed). They stay in the ledger as they were written.


## Fields left out (597 in all)

| Field | Times |
| --- | --- |
| agent_failure.how_caught | 23 |
| agent_failure.role | 23 |
| decision.by (registration) | 2 |
| decision.by (terrain-decision) | 22 |
| idea.related | 2 |
| run.campaigns (run in no campaign ledger) | 16 |
| run.ended_at (not in terrain's run records) | 96 |
| run.links.idea (no idea file for the run's folder) | 1 |
| run.rows (not in terrain's run records) | 96 |
| run.seed (not in terrain's run records) | 96 |
| run.started_at (not in terrain's run records) | 96 |
| status_change.triggered_by | 115 |
| status_change: dated status line without a status word | 9 |

## Run outputs

A file is hashed only if the run record names it (the results JSON, the summary, or a file the summary links to under the run's folder) and Git shows it unchanged since the commit that recorded the run. Any other file is kept by path only, under `outputs_unhashed`, with the reason.

| Output | Files |
| --- | --- |
| hashed | 232 |

## Run results: where each top-level key went

Diagnostics hold only keys from a fixed list (counts, sample, coverage, design, thresholds, seed, draws, elections) with no leaf named like an estimate, p-value, mean, share, rate, MDE or power. Everything else is under estimates.

| Field | Key | Runs |
| --- | --- | --- |
| diagnostics | `counts` | 21 |
| diagnostics | `coverage` | 9 |
| diagnostics | `design` | 19 |
| diagnostics | `draws` | 5 |
| diagnostics | `elections` | 7 |
| diagnostics | `sample` | 12 |
| diagnostics | `seed` | 5 |
| estimates | `0.25%` | 1 |
| estimates | `0.50%` | 1 |
| estimates | `2008` | 4 |
| estimates | `2012` | 4 |
| estimates | `2016` | 4 |
| estimates | `2020` | 4 |
| estimates | `2024` | 4 |
| estimates | `a` | 2 |
| estimates | `access` | 1 |
| estimates | `all_pass` | 1 |
| estimates | `all_recipients` | 1 |
| estimates | `all_years` | 1 |
| estimates | `april_june` | 1 |
| estimates | `at_5pct` | 1 |
| estimates | `attention` | 1 |
| estimates | `attention_extra` | 1 |
| estimates | `b` | 2 |
| estimates | `balance` | 10 |
| estimates | `balance_covariates` | 1 |
| estimates | `benchmark` | 1 |
| estimates | `by_class` | 1 |
| estimates | `by_cycle` | 1 |
| estimates | `by_election` | 3 |
| estimates | `by_eligible` | 1 |
| estimates | `by_period` | 1 |
| estimates | `by_region` | 1 |
| estimates | `by_state` | 2 |
| estimates | `by_year` | 3 |
| estimates | `candidates` | 1 |
| estimates | `candidates_without_ibge` | 1 |
| estimates | `carnival` | 1 |
| estimates | `cells` | 7 |
| estimates | `check_5pct` | 7 |
| estimates | `checks` | 11 |
| estimates | `cms` | 1 |
| estimates | `competition` | 1 |
| estimates | `composition` | 2 |
| estimates | `computed_not_reported` | 1 |
| estimates | `contrast` | 6 |
| estimates | `controls` | 1 |
| estimates | `count` | 3 |
| estimates | `count_fit` | 2 |
| estimates | `counts` | 21 |
| estimates | `coverage` | 12 |
| estimates | `cumulative` | 2 |
| estimates | `dating` | 1 |
| estimates | `decision_0008` | 3 |
| estimates | `declared` | 8 |
| estimates | `density` | 1 |
| estimates | `deputy` | 2 |
| estimates | `descriptive` | 4 |
| estimates | `descriptive_covariates` | 1 |
| estimates | `design` | 1 |
| estimates | `differences` | 2 |
| estimates | `effect` | 2 |
| estimates | `effect_size_pct` | 1 |
| estimates | `estimates` | 74 |
| estimates | `event` | 2 |
| estimates | `event_study` | 1 |
| estimates | `exp2` | 1 |
| estimates | `exploration_half` | 1 |
| estimates | `exposure` | 5 |
| estimates | `family` | 1 |
| estimates | `figures` | 5 |
| estimates | `first_mismatches` | 1 |
| estimates | `first_stage` | 9 |
| estimates | `first_term` | 1 |
| estimates | `flypaper` | 1 |
| estimates | `fork` | 1 |
| estimates | `gate` | 3 |
| estimates | `general_election` | 1 |
| estimates | `h1` | 2 |
| estimates | `h2` | 1 |
| estimates | `halves` | 2 |
| estimates | `holm` | 1 |
| estimates | `idea` | 1 |
| estimates | `implied_power` | 1 |
| estimates | `incumbency` | 1 |
| estimates | `instruments` | 4 |
| estimates | `k1` | 9 |
| estimates | `k2` | 3 |
| estimates | `k2_jan_apr` | 1 |
| estimates | `k2a` | 2 |
| estimates | `k3` | 5 |
| estimates | `k4` | 1 |
| estimates | `kill_criterion_1` | 1 |
| estimates | `l1` | 1 |
| estimates | `l2` | 1 |
| estimates | `l3` | 1 |
| estimates | `l4` | 1 |
| estimates | `l5` | 1 |
| estimates | `l6` | 1 |
| estimates | `lagged` | 1 |
| estimates | `lead` | 1 |
| estimates | `legal_amazon` | 1 |
| estimates | `levels` | 5 |
| estimates | `link` | 4 |
| estimates | `linked_only` | 1 |
| estimates | `main` | 7 |
| estimates | `max_relative_difference` | 1 |
| estimates | `means` | 5 |
| estimates | `measure` | 5 |
| estimates | `mismatches` | 1 |
| estimates | `money` | 3 |
| estimates | `monthly` | 2 |
| estimates | `months` | 5 |
| estimates | `n_checks` | 1 |
| estimates | `n_fail` | 1 |
| estimates | `no_2023` | 1 |
| estimates | `no_own` | 1 |
| estimates | `northeast` | 1 |
| estimates | `numbers_compared` | 1 |
| estimates | `other_actors` | 1 |
| estimates | `outcome` | 1 |
| estimates | `outcome_cells_dropped` | 2 |
| estimates | `outcome_years` | 2 |
| estimates | `outcomes` | 1 |
| estimates | `pairs` | 2 |
| estimates | `parent_run` | 1 |
| estimates | `party` | 2 |
| estimates | `pc` | 1 |
| estimates | `per_capita` | 2 |
| estimates | `per_election` | 3 |
| estimates | `persistence` | 1 |
| estimates | `pix` | 1 |
| estimates | `pix_groups` | 2 |
| estimates | `pix_tied` | 1 |
| estimates | `placebo` | 34 |
| estimates | `poisson_diff` | 2 |
| estimates | `pooled` | 1 |
| estimates | `pooled_2008_2020` | 1 |
| estimates | `pooled_2008_2024` | 1 |
| estimates | `power` | 56 |
| estimates | `power_all` | 3 |
| estimates | `power_alt` | 1 |
| estimates | `power_carn` | 1 |
| estimates | `power_difference` | 1 |
| estimates | `power_fallback` | 1 |
| estimates | `power_general` | 1 |
| estimates | `power_idea` | 1 |
| estimates | `power_jan_apr_other` | 1 |
| estimates | `power_lead` | 1 |
| estimates | `power_same_year` | 1 |
| estimates | `power_strict` | 3 |
| estimates | `pre` | 2 |
| estimates | `pre_years` | 3 |
| estimates | `price` | 2 |
| estimates | `r1` | 2 |
| estimates | `r1f` | 1 |
| estimates | `r2` | 2 |
| estimates | `r2_robust` | 1 |
| estimates | `r2b` | 1 |
| estimates | `r2c` | 1 |
| estimates | `r3` | 1 |
| estimates | `r4` | 1 |
| estimates | `reading` | 5 |
| estimates | `readings` | 1 |
| estimates | `reais` | 1 |
| estimates | `reduced_form` | 1 |
| estimates | `regimes` | 1 |
| estimates | `reported` | 3 |
| estimates | `reported_exposures` | 1 |
| estimates | `reporting` | 1 |
| estimates | `reproduced` | 1 |
| estimates | `ring2` | 1 |
| estimates | `ring5` | 1 |
| estimates | `robust` | 2 |
| estimates | `robustness` | 2 |
| estimates | `rule` | 1 |
| estimates | `s1` | 1 |
| estimates | `s2` | 1 |
| estimates | `s2_sample` | 2 |
| estimates | `s3` | 1 |
| estimates | `s4` | 1 |
| estimates | `s5` | 1 |
| estimates | `same_year` | 1 |
| estimates | `sample` | 1 |
| estimates | `schools` | 1 |
| estimates | `secondary` | 3 |
| estimates | `secret_public` | 1 |
| estimates | `services` | 1 |
| estimates | `share_of_swing` | 1 |
| estimates | `shock` | 1 |
| estimates | `smallest_effect` | 3 |
| estimates | `sorting` | 2 |
| estimates | `spec` | 2 |
| estimates | `split_election` | 1 |
| estimates | `split_mayor` | 1 |
| estimates | `split_types` | 1 |
| estimates | `sturdy` | 1 |
| estimates | `thresholds` | 7 |
| estimates | `titles` | 1 |
| estimates | `type_counts` | 2 |
| estimates | `validity` | 8 |
| estimates | `verdict` | 1 |
| estimates | `verdicts` | 1 |
| estimates | `votes` | 2 |
| estimates | `wald` | 1 |
| estimates | `window` | 24 |
| estimates | `windows` | 3 |
| estimates | `y3_years` | 1 |
| estimates | `years` | 2 |

## Files skipped (48)

- `research/ideas/README.md`: not an idea record (template or readme)
- `research/ideas/TEMPLATE.md`: not an idea record (template or readme)
- `research/decisions/TEMPLATE.md`: not a decision record (template)
- `research/campaigns/0004-enforcement-shielding/ledger.md s2`: pipeline_run step: not an explore run
- `research/campaigns/0004-enforcement-shielding/ledger.md s3`: pipeline_run step: not an explore run
- `research/campaigns/0004-enforcement-shielding/ledger.md s5`: pipeline_run step: not an explore run
- `research/campaigns/0005-geography-of-representation`: no ledger.md (campaign not run yet, or ledger not written)
- `research/campaigns/0006-geography-of-representation/ledger.md s2`: pipeline_run step: not an explore run
- `research/campaigns/0006-geography-of-representation/ledger.md s3`: pipeline_run step: not an explore run
- `research/campaigns/0006-geography-of-representation/ledger.md s4`: pipeline_run step: not an explore run
- `research/campaigns/0006-geography-of-representation/ledger.md s5`: pipeline_run step: not an explore run
- `research/campaigns/0006-geography-of-representation/ledger.md s7`: pipeline_run step: not an explore run
- `research/campaigns/0006-geography-of-representation/ledger.md s8`: pipeline_run step: not an explore run
- `research/campaigns/0006-geography-of-representation/ledger.md s10`: pipeline_run step: not an explore run
- `research/campaigns/0006-geography-of-representation/ledger.md s12`: pipeline_run step: not an explore run
- `research/campaigns/0006-geography-of-representation/ledger.md s13`: pipeline_run step: not an explore run
- `research/campaigns/0006-geography-of-representation/ledger.md s15`: pipeline_run step: not an explore run
- `research/campaigns/0007-gold-and-the-ballot/ledger.md s2`: pipeline_run step: not an explore run
- `research/campaigns/0007-gold-and-the-ballot/ledger.md s4`: pipeline_run step: not an explore run
- `research/campaigns/0007-gold-and-the-ballot/ledger.md s5`: pipeline_run step: not an explore run
- `research/campaigns/0007-gold-and-the-ballot/ledger.md s7`: pipeline_run step: not an explore run
- `research/campaigns/0007-gold-and-the-ballot/ledger.md s11`: pipeline_run step: not an explore run
- `research/campaigns/0007-gold-and-the-ballot/ledger.md s13`: pipeline_run step: not an explore run
- `research/campaigns/0008-gold-ballot-yes-no/ledger.md s4`: pipeline_run step: not an explore run
- `research/campaigns/0008-gold-ballot-yes-no/ledger.md s5`: pipeline_run step: not an explore run
- `research/campaigns/0008-gold-ballot-yes-no/ledger.md s7`: pipeline_run step: not an explore run
- `research/campaigns/0008-gold-ballot-yes-no/ledger.md s8`: pipeline_run step: not an explore run
- `research/campaigns/0009-amendments-ballot-box/ledger.md s2`: pipeline_run step: not an explore run
- `research/campaigns/0009-amendments-ballot-box/ledger.md s3`: pipeline_run step: not an explore run
- `research/campaigns/0009-amendments-ballot-box/ledger.md s5`: pipeline_run step: not an explore run
- `research/campaigns/0010-amendments-second-attempt/ledger.md s1`: pipeline_run step: not an explore run
- `research/campaigns/0011-amendments-share-of-quota/ledger.md s1`: pipeline_run step: not an explore run
- `research/campaigns/0011-amendments-share-of-quota/ledger.md s2`: pipeline_run step: not an explore run
- `research/campaigns/0012-who-gains-from-pix/ledger.md s1`: pipeline_run step: not an explore run
- `research/campaigns/0012-who-gains-from-pix/ledger.md s2`: pipeline_run step: not an explore run
- `research/campaigns/0012-who-gains-from-pix/ledger.md s3`: pipeline_run step: not an explore run
- `research/campaigns/0012-who-gains-from-pix/ledger.md s4`: pipeline_run step: not an explore run
- `research/campaigns/0015-amendment-objects/ledger.md s1`: pipeline_run step: not an explore run
- `research/campaigns/0017-curse-rivals/ledger.md s3`: pipeline_run step: not an explore run
- `research/campaigns/0017-curse-rivals/ledger.md s4`: pipeline_run step: not an explore run
- `research/campaigns/0030-landowner-sorting`: no ledger.md (campaign not run yet, or ledger not written)
- `research/campaigns/0034-show-ban-eight-states/ledger.md s2`: pipeline_run step: not an explore run
- `research/campaigns/0036-disasters-in-the-base/ledger.md s2`: pipeline_run step: not an explore run
- `research/campaigns/0039-claiming-the-secret-budget/ledger.md s2`: pipeline_run step: not an explore run
- `research/campaigns/0044-rebuilding-after-rain`: no ledger.md (campaign not run yet, or ledger not written)
- `research/campaigns/0045-allied-pix-rerun`: no ledger.md (campaign not run yet, or ledger not written)
- `confirm/pap/README.md`: not a registration (readme or template); not opened
- `confirm/specs/TEMPLATE.yaml`: not a registration (readme or template); not opened

## Files read (302)

- `research/ideas/0001-electoral-strongholds.md`
- `research/ideas/0002-indigenous-councilors.md`
- `research/ideas/0003-mayoral-close-races.md`
- `research/ideas/0004-mayor-alignment.md`
- `research/ideas/0005-enforcement-shielding.md`
- `research/ideas/0006-geography-of-representation.md`
- `research/ideas/0007-gold-and-the-ballot.md`
- `research/ideas/0008-gold-ballot-yes-no.md`
- `research/ideas/0009-amendments-ballot-box.md`
- `research/ideas/0010-amendments-share-of-quota.md`
- `research/ideas/0011-who-gains-from-pix.md`
- `research/ideas/0012-incumbency-curse.md`
- `research/ideas/0013-what-allies-get.md`
- `research/ideas/0014-seat-holders-and-incumbency.md`
- `research/ideas/0015-same-show-different-price.md`
- `research/ideas/0016-strategic-vagueness.md`
- `research/ideas/0017-landowner-mayors.md`
- `research/ideas/0018-flood-blame.md`
- `research/ideas/0019-show-timing.md`
- `research/ideas/0020-disasters-adaptation-ballot.md`
- `research/ideas/0021-brokers-on-the-ballot.md`
- `research/ideas/0022-churches.md`
- `research/ideas/0023-smoke-green-platforms.md`
- `research/ideas/0024-culture-war-normalisation.md`
- `research/ideas/0025-pentecostal-mayors-culture.md`
- `research/ideas/0026-brokers-neighbours.md`
- `research/ideas/0027-show-early-rise.md`
- `research/ideas/0028-pix-label.md`
- `research/ideas/0029-landowner-sorting.md`
- `research/ideas/0030-flood-learning.md`
- `research/ideas/0031-money-weight-reversal.md`
- `research/ideas/0032-what-the-money-buys.md`
- `research/ideas/0033-rp9-reversal.md`
- `research/ideas/0034-show-ban-eight-states.md`
- `research/ideas/0035-disasters-in-the-base.md`
- `research/ideas/0036-munic-adaptation-after-rain.md`
- `research/ideas/0037-fiscal-cycle-curse.md`
- `research/ideas/0038-pix-allies-instrument.md`
- `research/ideas/0039-credit-claiming-floor.md`
- `research/ideas/0040-claiming-the-secret-budget.md`
- `research/ideas/0041-pix-buys-visible-works.md`
- `research/ideas/0042-money-for-mayors-who-can-run.md`
- `research/ideas/0043-allied-pix-before-the-rerun.md`
- `research/ideas/0044-allied-pix-before-the-deputy-runs.md`
- `research/ideas/0045-weather-and-the-mayors-party.md`
- `research/ideas/0046-rebuilding-after-rain.md`
- `research/ideas/0047-lame-duck-money.md`
- `research/ideas/0048-churches-after-weather-shocks.md`
- `research/decisions/0001-split-sample.md`
- `research/decisions/0002-repo-and-storage.md`
- `research/decisions/0003-confirmation-rows.md`
- `research/decisions/0004-exposure.md`
- `research/decisions/0005-displacement-exposure.md`
- `research/decisions/0006-outcome-deforestation.md`
- `research/decisions/0007-effect-size.md`
- `research/decisions/0008-close-race-window.md`
- `research/decisions/0009-pap-kill-criteria.md`
- `research/decisions/0010-campaigns.md`
- `research/decisions/0011-national-scope.md`
- `research/decisions/0012-closeout-approval.md`
- `research/decisions/0013-agent-notes.md`
- `research/decisions/0014-self-repair.md`
- `research/decisions/0015-forks.md`
- `research/decisions/0016-repairs-see-the-failure.md`
- `research/decisions/0017-rd-validity.md`
- `research/decisions/0018-model-labelled-measures.md`
- `research/decisions/0019-build-fix-round.md`
- `research/decisions/0020-plumbing-lane.md`
- `research/decisions/0021-contradictions.md`
- `research/decisions/0022-validation-without-hand-labels.md`
- `research/campaigns/0001-smoke-test/ledger.md`
- `research/campaigns/0002-registered-new-paths/ledger.md`
- `research/campaigns/0003-one-incumbent-pairs/ledger.md`
- `research/campaigns/0004-enforcement-shielding/ledger.md`
- `research/campaigns/0006-geography-of-representation/ledger.md`
- `research/campaigns/0007-gold-and-the-ballot/ledger.md`
- `research/campaigns/0008-gold-ballot-yes-no/ledger.md`
- `research/campaigns/0009-amendments-ballot-box/ledger.md`
- `research/campaigns/0010-amendments-second-attempt/ledger.md`
- `research/campaigns/0011-amendments-share-of-quota/ledger.md`
- `research/campaigns/0012-who-gains-from-pix/ledger.md`
- `research/campaigns/0013-amendments-mechanisms/ledger.md`
- `research/campaigns/0014-incumbency-curse/ledger.md`
- `research/campaigns/0015-amendment-objects/ledger.md`
- `research/campaigns/0016-budget-power-link/ledger.md`
- `research/campaigns/0017-curse-rivals/ledger.md`
- `research/campaigns/0018-same-show-different-price/ledger.md`
- `research/campaigns/0019-landowner-mayors/ledger.md`
- `research/campaigns/0020-show-timing/ledger.md`
- `research/campaigns/0022-brokers-on-the-ballot/ledger.md`
- `research/campaigns/0023-churches/ledger.md`
- `research/campaigns/0024-smoke-green-platforms/ledger.md`
- `research/campaigns/0026-pentecostal-culture/ledger.md`
- `research/campaigns/0027-brokers-neighbours/ledger.md`
- `research/campaigns/0028-show-early-rise/ledger.md`
- `research/campaigns/0032-money-weight-post-hoc/ledger.md`
- `research/campaigns/0033-rp9-reversal/ledger.md`
- `research/campaigns/0034-show-ban-eight-states/ledger.md`
- `research/campaigns/0035-munic-adaptation/ledger.md`
- `research/campaigns/0036-disasters-in-the-base/ledger.md`
- `research/campaigns/0037-pix-allies-post-hoc/ledger.md`
- `research/campaigns/0038-credit-claiming/ledger.md`
- `research/campaigns/0039-claiming-the-secret-budget/ledger.md`
- `research/campaigns/0040-mayors-who-can-run/ledger.md`
- `research/campaigns/0041-pix-buys-visible-works/ledger.md`
- `research/campaigns/0042-allied-pix-deputy-year/ledger.md`
- `research/campaigns/0043-weather-mayors/ledger.md`
- `research/explore-runs/0000/41524034429.json`
- `research/explore-runs/0000/41524034429.md`
- `research/explore-runs/0001/41719271978.json`
- `research/explore-runs/0001/41719271978.md`
- `research/explore-runs/0001/41839642406.json`
- `research/explore-runs/0001/41839642406.md`
- `research/explore-runs/0001/41913964880.json`
- `research/explore-runs/0001/41913964880.md`
- `research/explore-runs/0001/41949908031.json`
- `research/explore-runs/0001/41949908031.md`
- `research/explore-runs/0001/42193625417.json`
- `research/explore-runs/0001/42193625417.md`
- `research/explore-runs/0001/42265146230.json`
- `research/explore-runs/0001/42265146230.md`
- `research/explore-runs/0001/42298466207.json`
- `research/explore-runs/0001/42298466207.md`
- `research/explore-runs/0001/42366460941.json`
- `research/explore-runs/0001/42366460941.md`
- `research/explore-runs/0001/42384056410.json`
- `research/explore-runs/0001/42384056410.md`
- `research/explore-runs/0001/42476480500.json`
- `research/explore-runs/0001/42476480500.md`
- `research/explore-runs/0001/42514591508.json`
- `research/explore-runs/0001/42514591508.md`
- `research/explore-runs/0001/42681937536.json`
- `research/explore-runs/0001/42681937536.md`
- `research/explore-runs/0003/42367009833.json`
- `research/explore-runs/0003/42367009833.md`
- `research/explore-runs/0003/42494552921.json`
- `research/explore-runs/0003/42494552921.md`
- `research/explore-runs/0004/42384829937.json`
- `research/explore-runs/0004/42384829937.md`
- `research/explore-runs/0005/42796832006.json`
- `research/explore-runs/0005/42796832006.md`
- `research/explore-runs/0006/42935501189.json`
- `research/explore-runs/0006/42935501189.md`
- `research/explore-runs/0006/42939196149.json`
- `research/explore-runs/0006/42939196149.md`
- `research/explore-runs/0007/43181711849.json`
- `research/explore-runs/0007/43181711849.md`
- `research/explore-runs/0007/43438404852.json`
- `research/explore-runs/0007/43438404852.md`
- `research/explore-runs/0008/43493015138.json`
- `research/explore-runs/0008/43493015138.md`
- `research/explore-runs/0008/43605456014.json`
- `research/explore-runs/0008/43605456014.md`
- `research/explore-runs/0009/44394848609.json`
- `research/explore-runs/0009/44394848609.md`
- `research/explore-runs/0010/44484340952.json`
- `research/explore-runs/0010/44484340952.md`
- `research/explore-runs/0010/44538371996.json`
- `research/explore-runs/0010/44538371996.md`
- `research/explore-runs/0010/45034178304.json`
- `research/explore-runs/0010/45034178304.md`
- `research/explore-runs/0010/45036043356.json`
- `research/explore-runs/0010/45036043356.md`
- `research/explore-runs/0010/45038011532.json`
- `research/explore-runs/0010/45038011532.md`
- `research/explore-runs/0010/45040009981.json`
- `research/explore-runs/0010/45040009981.md`
- `research/explore-runs/0010/45248303745.json`
- `research/explore-runs/0010/45248303745.md`
- `research/explore-runs/0010/45255609706.json`
- `research/explore-runs/0010/45255609706.md`
- `research/explore-runs/0011/44768996266.json`
- `research/explore-runs/0011/44768996266.md`
- `research/explore-runs/0012/45246860634.json`
- `research/explore-runs/0012/45246860634.md`
- `research/explore-runs/0012/45252259366.json`
- `research/explore-runs/0012/45252259366.md`
- `research/explore-runs/0012/45261184634.json`
- `research/explore-runs/0012/45261184634.md`
- `research/explore-runs/0012/46453391050.json`
- `research/explore-runs/0012/46453391050.md`
- `research/explore-runs/0012/46475091439.json`
- `research/explore-runs/0012/46475091439.md`
- `research/explore-runs/0013/45058610219.json`
- `research/explore-runs/0013/45058610219.md`
- `research/explore-runs/0013/45061701322.json`
- `research/explore-runs/0013/45061701322.md`
- `research/explore-runs/0013/46428349852.json`
- `research/explore-runs/0013/46428349852.md`
- `research/explore-runs/0014/46432676397.json`
- `research/explore-runs/0014/46432676397.md`
- `research/explore-runs/0014/46438679466.json`
- `research/explore-runs/0014/46438679466.md`
- `research/explore-runs/0014/46442455893.json`
- `research/explore-runs/0014/46442455893.md`
- `research/explore-runs/0015/47175180511.json`
- `research/explore-runs/0015/47175180511.md`
- `research/explore-runs/0017/47309255719.json`
- `research/explore-runs/0017/47309255719.md`
- `research/explore-runs/0017/47314039292.json`
- `research/explore-runs/0017/47314039292.md`
- `research/explore-runs/0017/47318793209.json`
- `research/explore-runs/0017/47318793209.md`
- `research/explore-runs/0017/47325630668.json`
- `research/explore-runs/0017/47325630668.md`
- `research/explore-runs/0017/47336808265.json`
- `research/explore-runs/0017/47336808265.md`
- `research/explore-runs/0019/47188786522.json`
- `research/explore-runs/0019/47188786522.md`
- `research/explore-runs/0019/47194444515.json`
- `research/explore-runs/0019/47194444515.md`
- `research/explore-runs/0019/47199828914.json`
- `research/explore-runs/0019/47199828914.md`
- `research/explore-runs/0019/47204268555.json`
- `research/explore-runs/0019/47204268555.md`
- `research/explore-runs/0019/47263869145.json`
- `research/explore-runs/0019/47263869145.md`
- `research/explore-runs/0021/47213147293.json`
- `research/explore-runs/0021/47213147293.md`
- `research/explore-runs/0021/47222098152.json`
- `research/explore-runs/0021/47222098152.md`
- `research/explore-runs/0021/47230836851.json`
- `research/explore-runs/0021/47230836851.md`
- `research/explore-runs/0021/47265270333.json`
- `research/explore-runs/0021/47265270333.md`
- `research/explore-runs/0022/47310231147.json`
- `research/explore-runs/0022/47310231147.md`
- `research/explore-runs/0022/47317401432.json`
- `research/explore-runs/0022/47317401432.md`
- `research/explore-runs/0023/47383172440.json`
- `research/explore-runs/0023/47383172440.md`
- `research/explore-runs/0025/47315732714.json`
- `research/explore-runs/0025/47315732714.md`
- `research/explore-runs/0025/47323875245.json`
- `research/explore-runs/0025/47323875245.md`
- `research/explore-runs/0026/47395777638.json`
- `research/explore-runs/0026/47395777638.md`
- `research/explore-runs/0026/47404692973.json`
- `research/explore-runs/0026/47404692973.md`
- `research/explore-runs/0026/47411876177.json`
- `research/explore-runs/0026/47411876177.md`
- `research/explore-runs/0026/47545792756.json`
- `research/explore-runs/0026/47545792756.md`
- `research/explore-runs/0027/47401418880.json`
- `research/explore-runs/0027/47401418880.md`
- `research/explore-runs/0027/47410230417.json`
- `research/explore-runs/0027/47410230417.md`
- `research/explore-runs/0027/47418374413.json`
- `research/explore-runs/0027/47418374413.md`
- `research/explore-runs/0031/47649816528.json`
- `research/explore-runs/0031/47649816528.md`
- `research/explore-runs/0033/47677963031.json`
- `research/explore-runs/0033/47677963031.md`
- `research/explore-runs/0033/47683730229.json`
- `research/explore-runs/0033/47683730229.md`
- `research/explore-runs/0034/47910587974.json`
- `research/explore-runs/0034/47910587974.md`
- `research/explore-runs/0035/47956958485.json`
- `research/explore-runs/0035/47956958485.md`
- `research/explore-runs/0035/47986457836.json`
- `research/explore-runs/0035/47986457836.md`
- `research/explore-runs/0036/47772199383.json`
- `research/explore-runs/0036/47772199383.md`
- `research/explore-runs/0036/47779462578.json`
- `research/explore-runs/0036/47779462578.md`
- `research/explore-runs/0038/47944482031.json`
- `research/explore-runs/0038/47944482031.md`
- `research/explore-runs/0038/47959494013.json`
- `research/explore-runs/0038/47959494013.md`
- `research/explore-runs/0039/47962844695.json`
- `research/explore-runs/0039/47962844695.md`
- `research/explore-runs/0039/47971748030.json`
- `research/explore-runs/0039/47971748030.md`
- `research/explore-runs/0040/47981207586.json`
- `research/explore-runs/0040/47981207586.md`
- `research/explore-runs/0040/47989412184.json`
- `research/explore-runs/0040/47989412184.md`
- `research/explore-runs/0041/48002623822.json`
- `research/explore-runs/0041/48002623822.md`
- `research/explore-runs/0041/48014369348.json`
- `research/explore-runs/0041/48014369348.md`
- `research/explore-runs/0042/47992443349.json`
- `research/explore-runs/0042/47992443349.md`
- `research/explore-runs/0042/48011014992.json`
- `research/explore-runs/0042/48011014992.md`
- `research/explore-runs/0043/48078892555.json`
- `research/explore-runs/0043/48078892555.md`
- `research/explore-runs/0044/48036879711.json`
- `research/explore-runs/0044/48036879711.md`
- `research/explore-runs/0044/48049798562.json`
- `research/explore-runs/0044/48049798562.md`
- `research/explore-runs/0045/48045835354.json`
- `research/explore-runs/0045/48045835354.md`
- `research/explore-runs/0045/48057534355.json`
- `research/explore-runs/0045/48057534355.md`
- `research/explore-runs/0046/48053554656.json`
- `research/explore-runs/0046/48053554656.md`
- `research/explore-runs/0046/48074363475.json`
- `research/explore-runs/0046/48074363475.md`
- `harness/failure-log.md`
- `confirm/pap/0018-flood-blame.md`
- `confirm/specs/0018-flood-blame.yaml`
