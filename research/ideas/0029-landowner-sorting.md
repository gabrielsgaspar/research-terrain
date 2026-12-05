---
id: "0029"
title: "Landowner mayors: is the pre-election jump in rural land tax sorting or noise?"
status: parked
created: 2026-12-04
updated: 2026-12-05
datasets:
  - landowner_mayor_panel
kill_criteria:
  - "Sorting (gate): the mean of the jumps at the cutoff in three lagged outcomes (log ITR per hectare of year e-1, of the mean of e-3 to e, and of year e-5) is larger than 0.15 log points in absolute value and its randomisation p is below 0.05 (decision 0017 point 3; decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Main run: an estimate, standard error or p-value is not a finite number (library rule finite; decided by the planner under Gabriel's delegation of 2026-12-03)."
related: ["0017"]
---

# 0029: Landowner mayors: is the pre-election jump in rural land tax sorting or noise?

## Claim

Idea 0017 (`research/ideas/0017-landowner-mayors.md`) asks whether a mayor who holds rural
land makes the town collect less rural land tax (ITR). Campaign 0019
(`research/campaigns/0019-landowner-mayors/report.md`) passed every kill rule on the
exploration half, but its placebo jumped: log ITR per hectare of year e-1 is 0.233 log points
higher where the landholder narrowly won (randomisation p 0.064), more than the 0.15 effect the
design is built to detect. The town's `at_risk` flag (no ITR agreement yet) also jumped
(randomisation p 0.0325). The report leaves this as the one open validity question (decision 3,
option B).

This idea asks only that question. Two readings:

- **Sorting.** Landholders win close races in towns that were already on a different ITR path.
  Then the close-race comparison is not as good as random, and H1 of idea 0017 is biased.
- **Noise.** The e-1 jump is chance: one of several pre-election tests run by campaign 0019
  came out near 5%.

## Prediction

Declared before any lagged outcome other than year e-1 was estimated (see Provenance).

- **Sorting:** the jump is there in other years before the election too (the mean of e-3 to e,
  and e-5), in the same direction, and the mean jump over the three is large and significant.
  If towns differ in their path rather than their level, the e-1 jump is larger than the e-5
  jump (the trend from e-5 to e-1 jumps too).
- **Noise:** the other years show no jump of the same size; the mean jump is small or not
  significant; narrower bandwidths and a donut (dropping races decided by less than 0.5
  percentage points) do not show a growing jump.
- **What this cannot say.** The placebo's standard error in campaign 0019 was 0.123 log
  points, so a test of size 5% has little power against a true jump of 0.15. A pass is not
  proof of no sorting.

## Why economists would care

- Close-race designs rest on the claim that narrow winners and losers come from similar places.
  Eggers et al. (2015, AJPS) find no sorting in close races outside the US House (whether
  Brazilian mayors are among their cases was not checked). A sorting result for one kind of
  candidate (landholders) in one kind of town would be a warning for every close-race study of
  candidate types in Brazil (farmer mayors, business mayors).
- It decides whether idea 0017's H1 can ever go to the confirmation half.

## Closest work (novelty check, 2026-12-04)

Repository scan (`.claude/skills/campaign-design/scripts/novelty_scan.py` on sorting, donut,
pre-election, lagged outcome, placebo, ITR, landholder, pre-trend): idea 0017 and campaign 0019
(the source of this question), and idea 0010's sorting checks for amendments (another design).
Nothing on the pre-election ITR path. Web searches of the same day (unverified unless noted):

| Paper | What it does | Verdict |
| --- | --- | --- |
| Eggers, Fowler, Hainmueller, Hall and Snyder (2015), "On the Validity of the Regression Discontinuity Design for Estimating Electoral Effects", *AJPS* 59(1), 259-274 (journal and pages seen on RePEc, 2026-12-04) | Over 40,000 close races in many countries: the sorting of US House races is not found elsewhere | closest on method; general, not landholders or ITR |
| Caughey and Sekhon (2011), "Elections and the Regression Discontinuity Design: Lessons from Close U.S. House Races, 1942-2008", *Political Analysis* 19(4) | Pre-election imbalance in close House races | method background (unverified) |
| Barreca, Guldi, Lindo and Waddell (2011), *QJE* 126(4) | The donut RD: drop units next to the cutoff | method background (unverified) |
| Pal et al. (IZA DP 18659) | Donut RD in Brazilian local close races, citing vote buying near the zero margin | related check (unverified) |
| Caldeira, Moreira and Silva (2023), *Revista Brasileira de Ciência Política* 42 | Ruralist mayors and ITR, DiD | idea 0017's closest paper; no close-race validity check |
| Farmer mayors and environmental spending (Cadernos de Finanças Públicas, Tesouro); CPI WP004 (2021) farmer mayors and deforestation; Socorro Martinez (JMP), business mayors and revenue | Close races on mayor types in Brazil | related designs that a sorting result would concern (unverified) |

No study found tests whether landholding candidates sort into close wins by the town's prior
land-tax path. The question is new as far as found, and narrow: a validity check of one design.

## Scores

The planner gave no new scores for this follow-up. Idea 0017's (w-ideas, wave 1, 2026-12-03,
novelty lowered by the planner), copied for reference:

| Economic question | Reach | Novelty | Data | Speed to a first gate | Total |
| --- | --- | --- | --- | --- | --- |
| 4 | 4 | 3 | 4 | 3 | 18 |

The follow-up uses the built panel only and needs no new data.

## Design

Decided by the planner under Gabriel's delegation of 2026-12-03 (brief w-next2 of 2026-12-04),
except where marked "suggested by the designer".

- **Data.** `landowner_mayor_panel` only (`data/contracts/landowner_mayor_panel.md`),
  exploration half only. No new data, no labels.
- **Races and model.** Idea 0017's, unchanged: close mayoral races of 2012, 2016 and 2020 with
  exactly one rural finalist under the main rule (`n_rural` 1), the landholder's margin, h =
  0.135 with a triangular kernel, local linear with one intercept and slopes per election,
  errors clustered by municipality, randomisation inference by re-flipping races (2,000 draws,
  seed 20261203, the same draws as campaign 0019).
- **The lagged outcomes (suggested by the designer).** The brief asked for the placebo at e-1,
  e-2 and e-3. The panel holds the ITR of year e-1 (`ln_itr_ha_pre`), the mean of e-3 to e
  (`ln_itr_ha_lag`) and the ITR of year e-5 (`ln_itr_ha_lag_control`), not e-2 and e-3 one by
  one; adding them would need a rebuild, which the brief rules out. So the three lagged
  outcomes are e-1, the mean of e-3 to e, and e-5: they cover the five years before the vote.
  Year e is before the term (the mayor takes office on 1 January of e+1).
- **Gate (kill rule).** The joint placebo: the mean of the three jumps, with its randomisation
  p from the same re-flips. It fails if the mean jump is larger than 0.15 log points in
  absolute value and its p is below 0.05 (decision 0017 point 3; 0.15 is idea 0017's k2 effect
  size).
- **Gate (reported only).** Each of the three jumps; the min-p omnibus of the three (decision
  0017 point 2's method); the jump in the trend from e-5 to e-1 (`ln_itr_ha_pre` minus
  `ln_itr_ha_lag_control`); the jump in `at_risk` at h = 0.135, 0.10 and 0.075; and the same
  joint block at h = 0.10, h = 0.075 and in a donut (h = 0.135 without races decided by less
  than 0.005, half a percentage point).
- **Main run (only if the gate survives).** H1 of idea 0017 again (log ITR per hectare, mean of
  e+1 to e+4), with the lagged-outcome-trend control: the level control `ln_itr_ha_pre` and the
  trend `ln_itr_ha_pre` minus `ln_itr_ha_lag_control`, each with one coefficient per election.
  Reported next to it: H1 with the level control only on the same rows, and the trend model at h
  = 0.10, h = 0.20 and in the donut. Kill rule: finite.

## Rival explanations and limits

- **The e-1 result is already known.** Its jump (0.233, p 0.064) is one of the three in the
  joint test, and it was seen before this design. The mean-jump rule was chosen without seeing
  the other two years, but a fail or a pass is partly decided by the known part.
- **Little power.** See Prediction. A pass means "no evidence of sorting at this power", not
  "no sorting".
- **The three lagged outcomes overlap.** The mean of e-3 to e contains e-1, and ITR levels
  persist, so the three are strongly correlated; the randomisation p of their mean accounts for
  that, because each draw re-fits all three.
- **A second look at H1.** The main run re-estimates an outcome campaign 0019 already read on
  the exploration half. It is not a new test; only the confirmation half can test it.

## Data needed

- `landowner_mayor_panel` (built, run 47230520439). Nothing new.

## Provenance

- From the brief w-next2 (2026-12-04), decided by the planner under Gabriel's delegation of
  2026-12-03: the question (sorting or noise), the data (`landowner_mayor_panel` only), a joint
  placebo over several pre-election years with size 0.15 and p below 0.05, `at_risk` at h =
  0.10 and 0.075, the donut at 0.5 percentage points, the kill rules (joint placebo and
  finite), the main run with a lagged-outcome-trend control, and the draft status.
- Suggested by the designer (w-next2): the three lagged outcomes (e-1, mean of e-3 to e, e-5)
  in place of e-1, e-2 and e-3, which the panel does not hold; the mean of the three jumps as
  the joint statistic (one number with a size, as decision 0017 point 3 asks; a min-p omnibus
  would rarely fall below the e-1 p already seen); the trend jump and the min-p omnibus as
  reported-only numbers; the same seed and draws as campaign 0019.
- **What was seen before this design.** Campaign 0019's report and run records: the e-1
  placebo (b 0.233, SE 0.123, p 0.064), `ln_itr_pc_pre` (b 0.303, p 0.0625), `at_risk` (b
  -0.0986, p 0.0325; 0.019 at h = 0.10), the forks' placebos, H1 (b 0.066, p 0.191) and the
  other main-run estimates. No jump in the mean of e-3 to e, in e-5 or in the e-5 to e-1 trend
  was ever estimated.

## Status

- 2026-12-04: exploring. Campaign 0030 (`research/campaigns/0030-landowner-sorting/`), as draft
  until the planner activates it.
- 2026-12-05: parked; campaign 0030 stopped before it ran (R-POWER, decided by the planner
  under Gabriel's delegation of 2026-12-03, extended 2026-12-05). Power pre-check: the
  smallest effect worth knowing is the 0.15 log-point jump this idea's gate tests (idea 0017's
  k2 effect size); the minimum detectable jump at 80% power, 5% two-sided, is 2.8016 x 0.123 =
  0.345 log points, from the e-1 placebo's SE of 0.123 in
  `research/campaigns/0019-landowner-mayors/report.md`, over twice 0.15. Averaging three
  correlated lags cannot close that gap. The idea is also post hoc (formed after campaign
  0019's placebo), and the parent H1 had the wrong sign.

## Log

- Campaign 0030 pull request: this file.
