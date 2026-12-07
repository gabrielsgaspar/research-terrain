---
id: "0040"
title: "Claiming the secret budget: did federal deputies name on the floor the base towns that got rapporteur (RP9) money?"
status: proposed
created: 2026-12-07
updated: 2026-12-07
datasets:
  - camara_speech_towns
  - camara_speeches
  - camara_deputies
  - rp9_panel
  - cgu_amendments
  - tse_general
  - rain_exposure
  - municipalities
kill_criteria:
  - "Power (R-POWER, gate g1): on the exploration-half build, the minimum detectable effect at 80% power, 5% two-sided (2.8 x SE), on the yearly probability that a deputy's speech metadata name a base town, is above 25% of that probability's base rate. SE = SD / sqrt(N s (1 - s)) x F x sqrt(deff), with N the 2018-base pair-years 2020-2023 whose deputy-year has a speech, s the share whose town government was paid RP9 of budget years 2020-2022 in the year (rp9_panel), F = 1 / sqrt(1 - R²) of that indicator on pair and deputy-year fixed effects (treatment side), and the base rate, SD and deff from the 2015-2018 speeches of the 2014 bases (before any RP9), each year's term scaled by its town-tag share. Set 2026-12-07 before any number it reads was computed on the exploration half; decided by the planner under Gabriel's delegation of 2026-12-03 (extended 2026-12-05)."
  - "Coverage (gate g2): fewer than 1,000 exploration-half base pair-years with RP9 paid to the town government in 2020-2023, or fewer than 300 exploration-half towns ever paid (same source and date)."
  - "Result (main run): the 95% interval of the RP9 coefficient lies below 25% of the base rate, or the lead term (RP9 in t+1) is at least as large as the RP9 term (same source and date)."
related: ["0012", "0033", "0035", "0039"]
---

# 0040: Claiming the secret budget

Worker w-ideas4, planner run of 2026-12-07. Candidate C2 of
`research/papers/idea-candidates-2026-12-07.md`. Decided by the planner under
Gabriel's delegation of 2026-12-03 (extended 2026-12-05).

## Claim

Rapporteur amendments (RP9, budget years 2020-2022) carried large sums with
no public author: the record names only the rapporteur-general. A deputy who
steered RP9 money to a town could earn credit only by saying so. If deputies
did, their speeches name a base town more in the years RP9 money reaches its
town hall. The parameter is how far legislators turn anonymous money into
public credit, and so whether the "secret" budget was secret only on paper.

## Prediction (declared before any outcome was read)

- **Main:** the probability that a deputy's speech metadata name a base
  town in year t rises when the town government is paid RP9 money of budget
  years 2020-2022 in t, against the same deputy's other base towns that
  year and the same pair in other years.
- **Claim, not request:** the RP9 term is larger than the lead term (RP9 in
  t+1).
- **Against the idea:** a 95% interval that excludes 25% of the base rate:
  RP9 money was not claimed on the floor (deputies kept it off the record, or
  claimed it only locally).
- **Descriptive secondaries (no test):** the RP9 term against idea 0039's
  individual-payment term in the same model (secret against public money);
  deputies of parties in the government's coalition against the rest, with
  the party list fixed in the campaign file before any outcome is read. The
  sponsor is unknown, so the average per base pair dilutes a claim made by
  one of the town's about 2.85 base deputies (idea 0035's count).

## When and why this idea was formed (R-POSTHOC, R-RULES)

Not post hoc. Idea 0033 read RP9 money against the mayor's party's re-election
(the RP9 rival of Paper 1, dead), never against speeches. No record has
attached RP9 to speeches. The treatment-side counts below were computed by
this worker from the public CGU and TSE files; no speech after 2010 and no
vote was read. Rules are set here before the numbers they read exist on the
exploration half.

## Design

- **Unit:** deputy x base town x year, 2019-2023, 2018 bases (idea 0035's
  rule: at least 5% of the town's nominal federal-deputy votes), exploration
  half; deputy-years with at least one speech. 2019 is a year before RP9;
  2023 holds RP9 of 2020-2022 budgets paid late.
- **Treatment:** 1 if the town government (or a municipal fund) was paid RP9
  of budget years 2020-2022 in year t (`rp9_panel`, paid to the town
  government); reais per inhabitant as the second form. RP9 paid to other
  recipients in the town as a robustness row.
- **Outcome:** as idea 0039: any speech of the deputy in t names the town.
- **Comparison:** pair and deputy-year fixed effects; lead and lag terms;
  controls for the deputy's own individual payments to the town in t (idea
  0039's treatment), since the same allied deputies steered both, and for
  idea 0035's rain shock. Two-way clustering by deputy and mesoregion-year.
- **Threats:** RP9 to town halls in 2020-2022 was mostly health money in the
  pandemic; a town's health crisis could bring both RP9 and speeches. The
  lead term and the 2019 pre-year show whether attention rose before the
  money. RP9 went to the government's allies (Schaefer et al. 2024); the
  deputy-year effects absorb a deputy's alignment, not a town's.
- **Limit:** RP9 paid to town governments is 22% of RP9 paid (dossier,
  section 6); most RP9 went to federal bodies and banks in the Federal
  District and names no town.

## Power pre-check (R-POWER), 2026-12-07

**Smallest effect worth knowing, stated first: 25% of the base rate**
(0.0113 on 4.52%), the attention yardstick of idea 0035 (planner's wave 6,
2026-12-05), as in idea 0039. No paper reports a speech response to
anonymous money.

Inputs, all non-outcome (`src/terrain/power.py`; MDE = 2.8016 x SE):

- N: 2018-base pair-years 2020-2023, national 70,588 (17,647 pairs x 4
  years; no author link is needed, because the treatment is the town's).
  Exploration half 35,294; times 0.83 for deputy-years with a speech: 29,294.
- s: share with RP9 of budget years 2020-2022 paid to the town government
  in the year, 0.363 (2020 0.251, 2021 0.337, 2022 0.382, 2023 0.484), from
  the CGU file (Código da Emenda of 2020-2022, Tipo "Emenda de Relator",
  Natureza Jurídica of the recipient "Município" or a municipal fund), the
  `rp9_panel` rule.
- F: R² of that indicator on pair and deputy-year fixed effects 0.466, F
  1.368.
- SD 0.1646, base rate 4.52%, deff 1.067 (idea 0035, 2003-2010).
- Town-tag share in 2020-2023 averages 10.3% against 13.6% in 2003-2010
  (2020 6.1%, 2021 7.3%: remote sessions), so the MDE share is scaled by
  1/sqrt(0.76).

**MDE = 0.00910, or 0.201 of the base rate, below 0.25: passes**, with less
margin than idea 0039 (it passes for F up to 1.70). Gate g1 recomputes it on
the exploration-half build, with the 2015-2018 base rate.

## Paper 1

Idea 0033 found that RP9 paid to town halls does not explain a third of the
reversal. This idea asks where the credit for that money went. If deputies
claimed RP9 on the floor, the money built deputies' personal votes rather
than mayors'; if not, the anonymity left the credit to the mayor who spent
it. With idea 0039 it gives the paper a section on credit for the money:
public against secret amendments, from the deputies' own words.

## Data needed

- Built or acquired: `rp9_panel` (RP9 per town and year, 2020-2024),
  `camara_speech_towns`, `camara_speeches`, `camara_deputies`,
  `cgu_amendments`, `tse_general` (2014 and 2018 by town), `rain_exposure`,
  `municipalities`.
- New: the shared owner build of idea 0039 (deputy x base town x year, with
  the RP9 paid to the town government added from `rp9_panel`).

## Status

- 2026-12-07: proposed. Power pre-check passes from national treatment-side
  counts (MDE 0.201 of the base rate against 0.25). Needs the shared owner
  build before a campaign.

## Log

- Pull request "Ideas 0039 and 0040: credit claiming on the floor" (branch
  `owner/ideas-wave7`): this file.
