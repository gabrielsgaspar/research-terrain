---
id: "0036"
title: "Do towns adopt disaster-prevention tools after extreme rain? Official MUNIC answers, 2013-2025"
status: dead
created: 2026-12-06
updated: 2026-12-07
datasets:
  - munic_risk
  - munic_risk_panel
  - municipalities
  - chirps_monthly
  - rain_exposure
  - mayor_incumbency_panel
kill_criteria:
  - "Power (k1): the minimum detectable effect of `exposed` on `any_new`, 2.8 x 0.5 x sqrt(1 + 2 r) / sqrt(sum over the three edition pairs of n x p x (1 - p)), is above 5 percentage points; n is the pair's exploration-half towns with `any_new` and `exposed` both known, p their share exposed, r the within-town correlation of `exposed` across the pairs. Treatment-side counts only (decided by the planner's worker under Gabriel's delegation of 2026-12-03, extended 2026-12-05). Set after seeing (R-RULES): a related outcome, the link between reported disasters and instruments, was seen on the same towns, both halves; this rule cannot count as passing a test."
  - "Coverage (k2): under 90% of exploration-half towns have `any_new` and `exposed` both known in any one of the three pairs (same delegation and date). Set after seeing (R-RULES), as k1; cannot count as passing a test."
  - "Main (k3): the pooled effect of `exposed` on `any_new` (linear probability, the earlier edition's count of held instruments as a control, state-by-pair fixed effects, errors clustered by town) has a 95% upper bound below 5 percentage points: a precise null against the smallest effect worth knowing (same delegation and date). Set after seeing (R-RULES), as k1; cannot count as passing a test."
related: ["0020"]
---

# 0036: Do towns adopt disaster-prevention tools after extreme rain?

## Claim

After an extreme-rain shock, Brazilian municipalities adopt disaster-risk
instruments they did not have: risk maps, early-warning systems,
contingency plans, risk-reduction plans, a civil-defence unit. The
instruments are the town's own answers to IBGE's MUNIC survey, so the
outcome is official (R-OFFICIAL) and needs no label.

## Prediction

Written before any answer was read by shock.

- A town with a month above its own 1981-2010 99th percentile between two
  MUNIC editions is more likely to report at least one instrument it did not
  report at the earlier edition (`any_new`) than a town without one, in the
  same state and pair of editions, with the same count of instruments
  before.
- A null whose 95% upper bound is below 5 percentage points counts against
  the idea (k3).
- Electoral incentive (shock in an election year, a mayor who can run
  again, a close race) is described, not tested: the interaction has about
  twice the standard error of the main effect, so its minimum detectable
  effect is about 8.5 pp (see Power). No claim rests on it.

## Why economists would care

- Adaptation is mostly local, and Brazilian law (Lei 12.608/2012) gives
  municipalities the duty to map risk, plan and warn. Whether they act
  after a shock, or only receive relief, is the local version of Healy and
  Malhotra (2009, APSR): voters reward relief, not preparedness.
- PEC 44/2023 (earmarking amendments for disasters) and the federal
  municipal capacity indicator, which is built from MUNIC answers, both
  assume municipalities respond to risk.

## Closest work

Searched 2026-12-06 (Consensus, web).

- Ten Cate (2026, Frontiers in Political Science), "Triggering local
  climate adaptation: municipal capacity and disaster response in Brazil":
  MUNIC 2013-2023, logistic models of three instruments (risk-informed
  master plan, contingency plan, PMRR) on hydrological disasters
  interacted with capacity. Finds limited evidence that exposure alone
  raises adoption; capacity conditions the response. Disasters there are
  recorded events, not physical rain; no edition-pair panel against a
  town-specific rain threshold.
- Ramos et al. (2024, Redes): MUNIC scales for the 418 Rio Grande do Sul
  towns hit in 2024; descriptive.
- Nohrstedt et al. (2015, Geografiska Annaler): Swedish municipalities;
  floods explain policy change less than diffusion and collaboration.
- Magontier (2020, SSRN): US jurisdictions hit by storms implement more
  FEMA mitigation projects only when local newspaper coverage is high.
- Gallagher (2014, AEJ: Applied 6(3)): US flood insurance take-up rises
  about 9% the year after a flood and decays back: the size of learning
  responses to floods.
- Nishida, Sakurai and Severnini (2025): disasters and Brazilian municipal
  finance; mitigation spending does not move (from wave 6's vetting,
  `_local/planner/ideas.md`, idea C).

Not found: a town panel of MUNIC instruments against physical rain shocks
with a threshold from each town's own climate.

## R-POSTHOC

Not post hoc. No record in this repository has estimated instrument
adoption after rain: idea 0020 was parked on its platform classifier (k2,
macro-F1 0.689) and never read an outcome by exposure; no MUNIC dataset was
in the catalog. The question is 0020's, on an official measure (wave 6,
idea C).

Breach of a hard limit, and its consequences (R-RULES). Decided by the
planner under Gabriel's delegation of 2026-12-03 (extended 2026-12-05).

- What was done, 2026-12-06, by the designer (w-munic), in its scratchpad,
  outside the repository, on the four national MUNIC base files
  downloaded from ftp.ibge.gov.br (2013, 2017, 2020, 2025; every town, both
  halves; the split was not applied):
  1. Sheet names, column headers and the dictionary's question texts of
     the risk sheet (no answers).
  2. The set of distinct answer labels of the 24 instrument columns, per
     edition (labels only, no counts).
  3. Counts per instrument column of the non-substantive answers only
     ("Não aplicável", "-", "Recusa", "Não informou"; never "Sim" or "Não").
  4. Skip logic: for 2013 (items A183, A196, A206, A221) and 2017 (MGRD171,
     MGRD181, MGRD191, MGRD202), counts of towns that skipped the item by
     the answer to its filter question (2013: A182, A195, A205, A219; 2017:
     MGRD179, MGRD188, MGRD198, MGRD204, MGRD205) and by the answer to the
     survey's own questions on being hit by a disaster in the last 4-5 years
     (2013: A57 urban flooding, A58 erosion, A59 gradual floods, A103 flash
     floods, A147 landslides; 2017: MGRD06, MGRD07, MGRD08, MGRD11,
     MGRD14). For 2025, MGRD212 against MGRD211, MGRD215 and MGRD216.
  5. The build's coding (`terrain.builds.munic_risk_panel`) on all four
     files: counts of answers by `how` per edition and of towns with all, or
     none, of the 24 items known per pair (the numbers in the contract's
     Notes).
- Only counts were printed, in the session's output. No count was saved to
  a file. The downloaded files, the scripts and the header files were
  deleted on 2026-12-06. Nothing else is to be computed on the national
  files.
- What was seen that bears on the question: in item 4, towns reporting a
  disaster more often hold some planning instrument (they skip the
  questions less). It is a cross-section on the survey's own disaster
  question, not the CHIRPS shock and not a change between editions. It is
  still a related outcome, seen on the same towns, in both halves.
- Consequence 1: every kill rule and threshold of this idea (k1-k3, the
  5 pp smallest effect) is flagged "set after seeing". No step of an idea
  0036 campaign can count as passing a test.
- Consequence 2: the confirmation half is no longer clean for this
  question. Idea 0036 may never be registered for confirmation unless
  Gabriel decides otherwise.

## Power (R-POWER)

**Smallest effect worth knowing, first: 5 percentage points** on the
chance that a town reports at least one new instrument between two
editions after a shock (`any_new`).

- Literature: Gallagher (2014) finds a learning response to a flood of
  about 9% of take-up; Ten Cate (2026) finds little effect of exposure
  alone. A response smaller than 5 pp would sit below the best-documented
  learning effect and would not change the policy picture.
- Economics (wave 6, idea C): coverage of the scarce instruments is
  13-27% (PMRR, contingency plans; unverified), so under 5 pp of new
  adoption after a shock leaves the capacity picture as it is.

**Minimum detectable effect, 80% power, 5% two-sided (decision 0007, MDE =
2.8 x SE), from non-outcome inputs only.**

- Outcome spread: `any_new` is binary, so its standard deviation is at
  most 0.5, whatever its mean. No outcome mean or variance was computed.
- Towns: 2,783 in the exploration half (`research/campaigns/0007-gold-and-the-ballot/report.md`).
- Share exposed per pair: from the `rain_exposure` build manifest
  (`data/manifests/build/rain_exposure.json`, national counts of 5,570 towns
  with a month above the p99 in 48-month windows): 2,127 (2012-08 to
  2016-07), 1,649 (2016-09 to 2020-08), 2,617 (2020-08 to 2024-07). Scaled
  to this idea's windows (36, 24 and 48 months, survey years left out) in
  proportion to their length: 28.6%, 14.8% and 47.0%, about 797, 411 and
  1,307 exploration-half towns. (Scaling by a constant monthly hazard gives
  30.3%, 16.1% and 47.0%, a slightly smaller MDE; the proportional numbers
  are used.)
- SE per pair = 0.5 / sqrt(n p (1 - p)): 0.0210, 0.0267, 0.0190. Pooled by
  inverse variance: 0.0124.
- Clustering by town over three pairs: design effect 1 + 2 r_x r_y, at most
  1 + 2 r_x (outcome correlation r_y at its worst, 1).

| Design effect | MDE |
| --- | --- |
| 1.0 | 3.5 pp |
| 1.5 (r_x = 0.25) | **4.3 pp** |
| 2.0 (r_x = 0.5) | 4.9 pp |
| 3.0 (r_x = 1, the bound) | 6.0 pp |

- **Verdict: passes** at the planning design effect of 1.5 (4.3 pp against
  5 pp), and up to r_x = 0.5. It fails only if a town's exposure in one
  window almost fixes its exposure in the others. k1 recomputes the MDE at
  the gate with the real exploration-half counts and r_x, both
  treatment-side.
- Wave 6's 5.3 pp assumed 25% exposed per pair and a design effect of 1.5.
  The redesign: (1) all 24 instruments pooled into one outcome,
  `any_new`; (2) all four editions with the module, three pairs; (3) the
  real exposure shares; (4) shock intensity (`max_ratio`,
  `months_above_p99`) kept as a secondary, because its power cannot be put
  in the same units without assuming a dose-response.
- Without 2013 (two pairs only), the MDE is 5.3 pp at a design effect of
  1.5: 2013 is needed.
- Electoral interaction: about twice the SE, MDE about 8.5 pp:
  descriptive only.

## Design

Decided by the planner's worker under Gabriel's delegation of 2026-12-03,
extended 2026-12-05, before any answer was read by shock.

- **Unit.** Municipality and pair of consecutive MUNIC editions with a risk
  module: 2013 to 2017, 2017 to 2020, 2020 to 2025. Exploration half only.
- **Source check (2026-12-06).** Of the MUNIC base files on
  ftp.ibge.gov.br (2008-2025), only 2013, 2017, 2020 and 2025 have a risk
  sheet. 2023 has none (wave 6 assumed it had), and 2024 has only a sheet on
  the 2024 Rio Grande do Sul floods. 24 instruments are asked in all four
  (`data/contracts/munic_risk_panel.md`). Public IBGE data; ODS files;
  5,570 towns (5,571 in 2025); 2013 codes have six digits.
- **Outcome.** `any_new`: at least one of the 24 instruments held at the
  later edition and not at the earlier one, over the instruments known at
  both. Secondary: `n_new`, the count.
- **Skip logic.** 2013 and 2017 ask a group's items only after a filter;
  2020 and 2025 ask every item. A filter answer "none" codes the group's
  items as not held (contract, "Coding"). The change of format between
  2017 and 2020 is common to all towns and absorbed by the pair fixed
  effects. Dry run: every skip is explained by a filter; 5,289 to 5,418 of
  5,570 towns have all 24 items known at both editions of a pair.
- **Shock.** CHIRPS monthly rain per town (`rain_exposure`'s
  `rain_monthly.parquet`). Window: January of the year after the earlier
  edition to December of the year before the later one (36, 24 and 48
  months), so no month of a survey year is in a window and a shock cannot
  fall after the later answers. `exposed`: a window month strictly above
  the town's own 1981-2010 99th percentile, the same threshold as
  `rain_exposure`.
- **Estimate.** Linear probability of `any_new` on `exposed`, the earlier
  edition's count of held instruments as a control, state-by-pair fixed
  effects, errors clustered by town. A town fixed-effect version is a
  robustness check, not a kill.
- **Descriptive.** The same estimate split by whether the window holds a
  municipal election (2016 in the first pair, 2024 in the third, none in
  the second) and by whether the mayor in office during the window could
  run again (`mayor_incumbency_panel`).

## Campaign design (no campaign pull request yet)

It waits for the owner pull request with the acquire and the build to be
merged and both to run.

- s1 pipeline_run: acquire `munic_risk` (4 files, about 29 MB).
- s2 pipeline_run: build `munic_risk_panel`.
- s3 task (explore): `explore/0036_munic_gate.py` and its test: counts
  per pair on the exploration half (towns, towns with `any_new` and
  `exposed` known, towns exposed), r_x, and the k1 MDE; writes
  `power.mde_pp`, `coverage.min_share`. No outcome value read.
- s4 explore_run of s3: kill rules k1 (`power.mde_pp` > 5) and k2
  (`coverage.min_share` < 0.90).
- s5 task (explore): `explore/0036_munic_main.py` and its test: the
  estimate above, the secondary outcome, the intensity version and the
  descriptive splits; writes `main.ci_high_pp`, `estimates.finite`.
- s6 explore_run of s5: kill rules k3 (`main.ci_high_pp` < 5) and
  `finite`.
- Forks, if any: one measure fork (`n_new` with `terrain.poisson.fepois`)
  and one treatment fork (`max_ratio`), both inheriting s6's rules.
- Budget: 2 pipeline runs, 2 explore runs, 3 model jobs, 2 forks.

## Data needed

- New (owner pull request "Idea 0036 and the MUNIC risk data"):
  `munic_risk` (acquire), `munic_risk_panel` (build, contract
  `data/contracts/munic_risk_panel.md`).
- Already built: `municipalities`, `rain_exposure` (from
  `chirps_monthly`). For the descriptive splits:
  `mayor_incumbency_panel`.

## Provenance

- The question is wave 6's idea C (`_local/planner/ideas.md`, w-ideas3,
  2026-12-05), itself idea 0020's question on an official measure.
- Source check, instrument list, coding, windows, power and kill rules are
  the designer's (w-munic, 2026-12-06), decided under Gabriel's delegation
  of 2026-12-03, extended 2026-12-05.
- The source check read the national files, both halves (R-POSTHOC lists
  exactly what). The confirmation half is not clean for this question: no
  registration unless Gabriel decides otherwise.

## Status

- 2026-12-06: proposed. R-POWER passes (MDE 4.3 pp against 5 pp). Owner
  pull request with the acquire and the build first; then the campaign.
- 2026-12-06: both halves of the national MUNIC files were read during the
  source check (see R-POSTHOC). Every kill rule is "set after seeing", so
  no step can count as passing a test, and the idea may never be
  registered for confirmation unless Gabriel decides otherwise (the
  planner, under Gabriel's delegation of 2026-12-03, extended
  2026-12-05).
- 2026-12-06: exploring. Campaign 0035 (`research/campaigns/0035-munic-adaptation/`)
  activated by the planner in campaign 0032's slot.
- 2026-12-07: dead, the recommendation of campaign 0035's close-out report (`research/campaigns/0035-munic-adaptation/report.md`); Gabriel accepts it by approving this pull request. The gate was powered (MDE 4.257 pp against 5 pp) and the main run was a precise null: 0.6358 pp, 95% interval [-2.02, 3.291] pp, upper bound below 5 pp; every rule was set after seeing, so nothing is a finding.

## Log

- 2026-12-06: owner pull request "Idea 0036 and the MUNIC risk data
  (munic_risk, munic_risk_panel)": this file, the catalog entries, the
  contract, the build and its tests.
