---
id: "0042"
title: "Money for mayors who can run: do federal deputies pay their base towns more in the municipal election year when the mayor is eligible for re-election?"
status: dead
created: 2026-12-08
updated: 2026-12-08
datasets:
  - deputy_base_panel
  - mayor_incumbency_panel
  - cgu_amendments
  - municipalities
kill_criteria:
  - "Coverage (k1): fewer than 5,000 exploration-half linked base pair-years in 2020 or 2024 with an eligible (first-term) mayor, or fewer than 800 such towns (counted 2026-12-08: about 11,650 pair-years with D = 1 among 68,778 linked pair-years in 2,774 towns). Set 2026-12-08 before any payment was compared by eligibility or election year; decided by the planner under Gabriel's delegation of 2026-12-03 (extended 2026-12-05 and 2026-12-07)."
  - "Power at the gate (k2, R-POWER with margin): 2.8 x SD / sqrt(N x V) x 1.75 is above 0.8 x 25% of the base rate, with N the linked pair-years 2017-2024 with a known mayor eligibility, V the residual variance of D (eligible mayor x municipal election year) on pair x mayor-term and deputy-year effects, and the base rate and residual SD of any payment (paid_now_any) on the same rows with the same effects and no D; 1.75 is campaign 0038's realised-to-projected SE factor. Computed 2026-12-08: 0.0258 against 0.0393. Same date and delegation."
  - "Power at the main run (k3): the realised MDE of the D term, 2.8 x the larger of its deputy-clustered and town-clustered SEs, is above 25% of the base rate on the fitted rows: the run is inconclusive and cannot count as a test. Same date and delegation."
  - "Placebo (k4), one-sided: the eligible x first-year-of-term term (2017, 2021), fitted in the same model, is at least +25% of the base rate (the same sign as the claim) with p below 0.05: eligibility moves money in years with no election, so the election-year term is not read as electoral. A negative placebo term is reported, not a kill, with the four-year-cell general-election model beside it. Set 2026-12-08 and amended 2026-12-08 by the planner before any payment was compared by eligibility or year; reason: two-year pair x mayor-term cells make the placebo year's reference the deputy's general-election year; decided by the planner under Gabriel's delegation of 2026-12-03 (extended 2026-12-05 and 2026-12-07)."
  - "Against the idea (k5): the 95% upper bound of the D term is below 25% of the base rate: deputies do not tilt election-year money toward mayors who can run. Same date and delegation."
related: ["0010", "0012", "0013", "0035", "0038", "0039"]
---

# 0042: Money for mayors who can run

Worker w-ideas5, planner run of 2026-12-08. Candidate C2 of
`research/papers/idea-candidates-2026-12-08.md`. Decided by the planner under
Gabriel's delegation of 2026-12-03 (extended 2026-12-05 and 2026-12-07).

## Claim

A federal deputy picks which of her base towns get her fixed yearly quota of
individual amendments. If she expects the town's incumbent mayor to get the
credit for that money at the municipal election, and wants that mayor (a
broker for her own campaign two years later) to win, she moves money in the
municipal election year toward base towns whose mayor can run again (first
term) and away from towns whose mayor is term-limited. The parameter is how
much of a legislator's discretionary money follows the local incumbent's
electoral incentive. For Paper 1 it is the supply side of "does the local
incumbent get the credit" (W4, which fails R-POWER on votes); for Paper 2 it
is a link between deputies and their bases that runs through the mayor.

## Prediction (declared before any payment is compared by the treatment)

- **Main:** in 2020 and 2024, the probability that the deputy pays the town
  (any individual amendment payment in the year, `paid_now_any`) is higher
  where the mayor is eligible for re-election than where the mayor is
  term-limited, against the same pair in other years of the mayor's term and
  the same deputy's other base towns that year, by at least 25% of the base
  rate.
- **Placebo:** no positive gap of that size in the first year of the mayor's
  term (k4, one-sided; amended 2026-12-08, see below).
- **Against the idea:** a 95% upper bound below 25% of the base rate (k5).
- **Declared secondaries (descriptive, no test):** Pix in the year (from
  2020; the previous row's `pix_next`) against tied payments; 2020 against
  2024; reais per inhabitant; the general-election years 2018 and 2022 (the
  deputy's own race; not a placebo, since a deputy may also reward mayors who
  will campaign for her); co-partisan mayors, if the deputy's party is added
  later (not in `deputy_base_panel`).

## When and why this idea was formed (R-POSTHOC, R-RULES)

- Not post hoc. No record compares deputies' payments by the mayor's
  eligibility or by municipal election year. Campaign 0037 read the
  instrument of money in allied close races (Pix minus tied); campaign 0038
  used `paid_now_any` as a treatment for speeches. Neither split it by the
  mayor's eligibility.
- The base rate (0.1966) and residual SD (0.2063) below are moments of
  `paid_now_any` on the exact fit rows with the design's fixed effects and no
  treatment term; the same column's share was already recorded as idea 0039's
  treatment share (0.195 nationally). No contrast of it was computed. They
  follow the lesson of campaign 0038 (base rate on the fitted rows, not from
  other years).
- Every rule above was set on 2026-12-08, before any payment was compared by
  eligibility or year.
- k4 made one-sided: amended 2026-12-08 by the planner before any payment was compared by eligibility or year; reason: two-year pair x mayor-term cells make the placebo year's reference the deputy's general-election year. In those cells the broker logic of the
  claim predicts more money to eligible mayors in the general-election year,
  so a valid design can give a negative placebo term; only a positive one of
  at least 25% of the base rate with p below 0.05 kills.

## Design

- **Unit:** deputy x base town x year, 2017-2024, exploration half, the
  `deputy_base_panel` pairs (bases of 2014, 2018 and 2022: towns where the
  deputy had at least 5% of the federal-deputy valid votes) whose CGU author
  is linked (`author_linked`). 68,778 pair-years, 2,774 towns, 1,057
  deputies.
- **Mayor's eligibility (treatment side):** the winner of the 2016 election
  (term 2017-2020) and of the 2020 election (term 2021-2024) in
  `mayor_incumbency_panel`, `finalist_eligible` (a first-term mayor may run
  again). Share eligible: 0.711 of pair-years; 0.78 of 2020 rows and 0.64 of
  2024 rows.
- **Treatment:** D = eligible x (year is 2020 or 2024). Share 0.169.
- **Model:** paid_now_any on D and the placebo term eligible x (year is 2017
  or 2021), with pair x mayor-term effects (each pair's level in each mayor's
  term) and deputy-year effects (each deputy's quota and calendar); errors
  clustered by deputy and, separately, by town (k3 reads the larger).
- **Why credible:** within a deputy-year the quota is fixed, so the estimate is
  a reallocation across the deputy's own base towns. Pair x mayor-term
  effects remove that a town with a term-limited mayor (one re-elected last
  time) may always get more or less. What is left is the election-year shift.
- **Limit:** the estimate is an equilibrium flow. A first-term mayor may ask
  for more in the election year (Klein 2012 finds first-term mayors' grants
  rise in election years); a Pix transfer needs the mayor's plan. The design
  cannot say whose initiative it is, only that the deputy's fixed money goes
  there. The art. 73 ban on voluntary transfers in the three months before
  the vote applies to both kinds of towns alike, so it shifts timing within
  the year, not the yearly contrast (whether it covers Pix is not verified
  here).

## Power (R-POWER), stated first: the smallest effect worth knowing

**25% of the base rate of any payment.** Source: campaign 0036's money
pre-check for idea 0035 (`research/campaigns/0036-disasters-in-the-base/campaign.md`),
the planner's yardstick for a money response in the deputy x base town
panel: a shift under a quarter of normal payment would not change what a
mayor can show voters. On the fitted rows, 0.25 x 0.1966 = 0.0492; the gate
bar with the 0.8 margin is 0.0393.

**MDE, 80% power, 5% two-sided (decision 0007), computed 2026-12-08 on the
exploration half:**

- N = 68,778; s = 0.1694; R² of D on pair x mayor-term and deputy-year effects
  0.8407, so V = s (1 - s)(1 - R²) = 0.0224 (treatment side).
- Base rate 0.1966 and residual SD 0.2063 of `paid_now_any` on the same rows
  and effects, no D.
- SE = 0.2063 / sqrt(68,778 x 0.0224) = 0.00526; **MDE 0.0147**, margin 0.30.
- With campaign 0038's realised-to-projected factor 1.75 (see the candidate
  file): **MDE 0.0258, margin 0.52**, under the 0.0393 bar.
- Clustering check: the treatment varies by town and year, and each town-year
  holds 2.8 base pairs on average (3.3 weighted). Even an intraclass
  correlation of 0.3 gives a design effect of 1.70 (SE x 1.30), less than the
  1.75 already applied.
- Sensitivity: with the lowest yearly national payment share on record
  (0.132 in 2019, `research/papers/idea-candidates-2026-12-07.md`) as the
  base, the inflated margin is 0.78: still under 0.8.

**Passes R-POWER with margin.**

## Data needed

- `deputy_base_panel` (on main, exploration half): pairs, years,
  `author_linked`, `paid_now_any`, `paid_now`, `pix_next`.
- `mayor_incumbency_panel` (on main, exploration half): 2016 and 2020
  winners' `finalist_eligible`.
- No new build and no model labels. A campaign would be an explore gate (k1,
  k2, no contrast read) and a main run (k3-k5). The 2015-2016 rows (mayors of
  2012) could be added with `panel_2012`; not needed for power.

## Main threats, stated now

1. **Demand, not supply** (above).
2. **Who is term-limited.** Term-limited mayors were re-elected, so their
   towns differ (pair x mayor-term effects absorb levels, not trends within
   the term).
3. **Successors.** A term-limited mayor may run a successor of the same party,
   so deputies may also pay those towns: this biases the contrast toward
   zero.
4. **Base selection.** Bases are fixed at the election before the term (5%
   rule), so they are not chosen after the mayor's term began, but they lean
   to small towns.
5. **One half of the towns; two municipal elections (2020 in the pandemic).**

## Closest work (novelty, 2026-12-08)

- Klein and Sakurai (2015, *EJPE*) and Klein (2012, FGV): first-term mayors
  shift spending to capital and make up lost taxes with grants in election
  years; mayors, not deputies.
- Brollo and Nannicini (2012, *APSR*): the president's discretionary
  transfers favour aligned mayors before elections; executive, not
  legislators.
- Baião and Couto (2017, *Opinião Pública*): more amendments are proposed and
  paid to co-partisan mayors' towns, and only money paid to town halls brings
  deputies votes; no timing by eligibility.
- Novaes (2017, *AJPS*): mayors are brokers who switch allegiance; motivates
  why deputies would invest in mayors who stay in office.
- Insper and consultancy notes on amendments and the 2024 re-election record
  (web, 2026-12-08): amendments and mayors' re-election, not deputies' timing
  by eligibility.
- Not found: deputies' own amendment payments to their base towns by the
  mayor's re-election eligibility, within deputy and year. Verdict: partly
  new.

URLs are in `research/papers/idea-candidates-2026-12-08.md` ("Sources").

## Status

- 2026-12-08: proposed (worker w-ideas5). Passes R-POWER with margin (0.0258
  inflated against 0.0393). No campaign file written.
- 2026-12-08: exploring. Campaign 0040 (`research/campaigns/0040-mayors-who-can-run/`)
  starts when this pull request merges.
- 2026-12-08: dead, the recommendation of campaign 0040's close-out report (`research/campaigns/0040-mayors-who-can-run/report.md`); Gabriel accepts it by approving this pull request. The gate survived (11652 treated pair-years in 2686 towns); the main run was killed by the precise-null rule: the D term was -0.0526 of the base rate, 95% upper bound 0.0265, below 0.25.

## Log

- Candidate table: `research/papers/idea-candidates-2026-12-08.md` (C2).
