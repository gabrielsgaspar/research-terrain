---
id: "0039"
title: "Credit claiming on the floor: do federal deputies name the base towns their amendment money reaches?"
status: parked
created: 2026-12-07
updated: 2026-12-08
datasets:
  - camara_speech_towns
  - camara_speeches
  - camara_deputies
  - cgu_amendments
  - amendments_panel
  - tse_general
  - rain_exposure
  - municipalities
  - mayor_incumbency_panel
kill_criteria:
  - "Power (R-POWER, gate g1): on the exploration-half build, the minimum detectable effect at 80% power, 5% two-sided (2.8 x SE), on the yearly probability that a deputy's speech metadata name a base town, is above 25% of that probability's base rate. SE = SD / sqrt(N s (1 - s)) x F x sqrt(deff), with N the pair-years 2016-2024 whose deputy-year has a speech, s the share with a payment and F = 1 / sqrt(1 - R²) of the payment on pair and deputy-year fixed effects (treatment side), and the base rate, SD and deff from the 2011-2014 speeches of the 2010 bases (a pre-period: no payment data exist before 2016); idea 0035's 2003-2010 values (base rate 4.52%, SD 0.1646, deff 1.067) if the 2010 bases are not built. Set 2026-12-07 before any number it reads was computed on the exploration half; decided by the planner under Gabriel's delegation of 2026-12-03 (extended 2026-12-05)."
  - "Link (gate g2): fewer than 80% of deputies with a base, or less than 85% of the individual amendment value paid to base towns, linked from the CGU author to the deputy's Câmara id and TSE candidacy (same source and date)."
  - "Result (main run): the 95% interval of the payment coefficient lies below 25% of the base rate (a credit-claiming response smaller than the smallest worth knowing is ruled out at the upper bound), or the lead term (payment in t+1) is at least as large as the payment term (talk before money: a request, not a claim). Set 2026-12-07 (same source)."
related: ["0009", "0010", "0011", "0012", "0035"]
---

# 0039: Credit claiming on the floor

Worker w-ideas4, planner run of 2026-12-07. Candidate C1 of
`research/papers/idea-candidates-2026-12-07.md`. Decided by the planner under
Gabriel's delegation of 2026-12-03 (extended 2026-12-05).

## Claim

Federal deputies use floor speeches to claim credit for the amendment money
they send home: in a year when a deputy's individual amendment money is paid
in one of the deputy's base towns, the deputy's speeches name that town more
often than in the same deputy's other base towns that year, and more than
before the money arrived. The parameter is how much of the money a deputy
sends is turned into public, attributable credit by the deputy, the side of
"who gets the credit" that Paper 1 could not test (dossier, section 4).

## Prediction (declared before any outcome was read)

- **Main:** the probability that the deputy's speech metadata name a base
  town in year t rises with an individual amendment payment from that deputy
  to the town in year t.
- **Claim, not request:** the payment-year term is larger than the lead
  term (a payment in t+1). Speeches that ask a ministry for money come before
  it; claims come with or after it. A lag term (payment in t-1) is reported.
- **Against the idea:** a payment-year term whose 95% interval excludes 25%
  of the base rate; or a lead term as large as the payment term (the floor
  is used to ask, not to claim).
- **Descriptive secondaries (not powered, no test):** Pix against tied
  money, 2020-2024 (Pix has no ministry and no plaque, so verbal claims may
  matter more; MDE of the difference about 0.42 of the base rate); a
  co-partisan mayor in office (shared credit predicts fewer claims; MDE 0.42
  to 0.57 of the base rate). Both are read as descriptions only.

## When and why this idea was formed (R-POSTHOC, R-RULES)

Not post hoc. No record has attached money to speeches. Idea 0035 measured
the speech base rate on 2003-2010 with no treatment attached, and used rain,
not money. Ideas 0009, 0010, 0011 and 0013 read amendment money against
mayoral races and deputies' votes, never against speeches. The treatment-side
counts below (payments on base pairs) were computed by this worker from the
public TSE and CGU files; no speech after 2010 and no vote change was read.
The kill rules, the base rule, the treatment and outcome rules are set in
this file before any number they read exists on the exploration half.

## Design

- **Unit:** deputy x base town x year, 2016-2024, exploration-half towns
  (`terrain.explore`, national lists). Rows only for deputy-years with at
  least one speech (`deputy_years.parquet`).
- **Base:** idea 0035's rule: towns where the elected deputy got at least 5%
  of the town's nominal federal-deputy votes in the election before the term
  (`tse_general`, 2014, 2018, 2022). Terms: 2014 bases for 2016-2018, 2018
  for 2019-2022, 2022 for 2023-2024.
- **Treatment:** 1 if the deputy's individual amendments (Tipo de Emenda
  "Emenda Individual", tied or Pix) paid anything to any recipient in the
  town in year t (CGU PorFavorecido, by payment month; author linked to the
  deputy as in `amendments_panel`). Reais per inhabitant as the second form.
  Recipients in the town government only (Natureza Jurídica "Município" or a
  municipal fund) as a robustness row.
- **Outcome:** 1 if any speech of the deputy in year t names the town
  (`camara_speech_towns`, idea 0035's tag rules); the count as a second form.
- **Comparison:** pair fixed effects and deputy-year fixed effects: the same
  deputy's paid against unpaid base towns in the same year, and the same
  pair over years. Lead (t+1) and lag (t-1) payment terms in the same model.
  Control: idea 0035's rain shock in t (a month above the town's own
  1981-2010 99th percentile), since a disaster raises both money and talk.
  Standard errors clustered by deputy and by mesoregion-year (two-way), as
  idea 0035.
- **Why credible:** after EC 86/2015 individual amendments must be paid, but
  the executive sets when (Baião et al. 2018; Bonfim et al. 2023), and the
  deputy-year effects absorb a deputy's yearly release. What is left is
  which base towns are paid this year, given the deputy's yearly total and
  the pair's average attention. The threat is a town-year shock that brings
  both the payment and the speech (an inauguration the deputy attends, a
  disaster, a local crisis): the rain control covers disasters; the lead
  term shows whether talk comes before the money.

## Power pre-check (R-POWER), 2026-12-07

**Smallest effect worth knowing, stated first: 25% of the base rate**, a
rise from 4.52% to 5.65% in the yearly probability of naming the town (0.0113).
Source: the planner's attention yardstick of idea 0035 (wave 6, 2026-12-05):
a response under a quarter of normal attention would not change what voters
can learn about who brought the money. No paper reports a speech response
per payment; Grimmer, Messing and Westwood (2012) measure press releases on
US grants, without a comparable rate.

Inputs, all non-outcome (formulas of `src/terrain/power.py`; MDE =
2.8016 x SE, decision 0007):

- N: base pair-years 2016-2024 with the deputy linked, national: 142,565
  (TSE bases 2014, 2018, 2022 x CGU payments, counted 2026-12-07 by this
  worker). Exploration half: 71,283; times 0.83 for deputy-years with a
  speech (idea 0035's probe): 59,164.
- s: share of those pair-years with a payment, 0.195 (by year 0.158 in 2016
  to 0.307 in 2024).
- F: R² of the payment on pair and deputy-year fixed effects 0.584, F 1.551
  (treatment side).
- SD 0.1646 and base rate 4.52% (2003-2010 residual after pair and
  deputy-year means, idea 0035); deff 1.067 (town-year, idea 0035). The
  2016-2024 town-tag share (13.4% on average, build manifest of
  `camara_speech_towns`) is close to 2003-2010's 13.6%, so no rescaling.

**MDE = 0.00767, or 0.170 of the base rate, below 0.25: passes.** It passes
for any F up to 2.28 at these counts. Gate g1 recomputes it on the
exploration-half build before any payment is attached to a speech.

| Contrast | MDE (share of base rate) | Passes? |
| --- | --- | --- |
| Payment term, 2016-2024 | 0.170 | yes |
| Pix term alone, 2020-2024 (N 31,395, s 0.137, F 1.710) | 0.295 | no (descriptive) |
| Pix minus tied, 2020-2024 (independent bound) | 0.42 | no (descriptive) |
| Co-partisan mayor interaction (share 0.10 to 0.20) | 0.42 to 0.57 | no (descriptive) |

## Paper 1

The dossier's W4 (who gets the credit) fails R-POWER in every close-race
design. This idea measures the deputy's own public claim, at power, in the
years of the reversal (2016-2024). If deputies claim loudly where their money
goes, the money does not reach voters as the mayor's alone; if they do not,
the mayor is left to take it. Either is a section of the paper. The Pix
secondary describes whether the move to direct transfers changed claiming.

## Data needed

- Built or acquired: `camara_speech_towns` (exploration half),
  `camara_speeches`, `camara_deputies`, `cgu_amendments`, `tse_general`
  (2014, 2018, 2022 by town; 2010 for gate g1's pre-period), `rain_exposure`,
  `municipalities`, `mayor_incumbency_panel` (co-partisan mayor, the
  secondary).
- New: one owner build, a deputy x base town x year panel with the Câmara
  deputy id, the TSE candidacy, the speech mention flag and count, the
  individual and Pix payments in the year, the RP9 paid to the town
  government (idea 0040) and the rain shock (idea 0035). Exploration half
  only, like `camara_speech_towns`. It serves ideas 0035, 0039 and 0040.
- The Câmara deputy id to TSE candidacy link: by ballot or civil name within
  the state, as idea 0035's probe (99.1% linked) and `amendments_panel`.

## Status

- 2026-12-07: proposed. Power pre-check passes from national treatment-side
  counts (MDE 0.170 of the base rate against 0.25). Needs the shared owner
  build before a campaign.
- 2026-12-08: exploring. Campaign 0038 (`research/campaigns/0038-credit-claiming/`)
  starts when this pull request merges.
- 2026-12-08: parked, the recommendation of campaign 0038's close-out report (`research/campaigns/0038-credit-claiming/report.md`); Gabriel accepts it by approving this pull request. The gate survived, but the main step was killed by its power rule: the realised minimum detectable effect was 0.276 of the base rate against 0.25, while the payment term was 0.243 of the base rate (95% interval 0.0497 to 0.436), exploration half only.

## Log

- Pull request "Ideas 0039 and 0040: credit claiming on the floor" (branch
  `owner/ideas-wave7`): this file and
  `research/papers/idea-candidates-2026-12-07.md`.
