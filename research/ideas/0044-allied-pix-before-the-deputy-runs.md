---
id: "0044"
title: "Paying the broker before the deputy runs: is allied towns' extra Pix paid in the deputy's own election year rather than the year before? (post hoc)"
status: dead
created: 2026-12-08
updated: 2026-12-08
datasets:
  - amendments_panel
  - amendments_monthly
kill_criteria:
  - "Power at the gate (R-POWER with margin): 2.8016 x the municipality-clustered SE of the primary model (cycle B rows only, h = 7.5%, uniform kernel, local linear, deputy fixed effects) fitted to the pre-window timing placebo ln(1 + all individual money, January-September 2020 / population_m) - ln(1 + all individual money, 2019 / population_m) is above 0.178 (0.8 x 0.223). Computed 2026-12-08 by the worker: 0.109. Proposed by the worker w-ideas6, decided by the planner under Gabriel's delegation of 2026-12-03 (extended 2026-12-05 and 2026-12-07)."
  - "Placebo timing (gate, decision 0017 lagged outcome): the jump of that pre-window timing placebo on cycle B rows at h is larger than 0.1115 in absolute value and its randomisation p is below 0.05: allied money was already back-loaded before the alliance existed. Same date and delegation; set after seeing (corrected 2026-12-08 by campaign 0042's drafting: campaign 0013 s6 and fork f2 recorded the allied jump by month for all money and for Pix in cycles B and C)."
  - "Validity (gate, decision 0017): the omnibus randomisation p on the six predetermined covariates, cycles B and C pooled at h, is below 0.05. Set after seeing (R-RULES): campaign 0037's gate ran this test on these rows (p 0.956)."
  - "Power at the main run: the realised MDE, 2.8016 x the municipality-clustered SE of the timing jump (cycles B and C pooled), is above 0.223: inconclusive. Same date and delegation."
  - "Against the idea (main run): the 95% upper bound of the timing jump is below 0.223. Same date and delegation."
  - "Any gate or main-run estimate, standard error or p-value is not a finite number (the library rule `finite`)."
related: ["0038", "0010", "0039", "0043"]
---

# 0044: Paying the broker before the deputy runs (post hoc)

Worker w-ideas6, planner run of 2026-12-08 (wave 9). Candidate C2 of
`research/papers/idea-candidates-2026-12-08b.md`. Decided by the planner
under Gabriel's delegation of 2026-12-03 (extended 2026-12-05 and
2026-12-07).

## Claim

Mayors are federal deputies' vote brokers: a co-partisan mayor raises the
deputy's vote in the town (Baião and Couto 2017; here, the deputy's party
gains 0.0268 of the vote in narrowly allied towns,
`research/explore-runs/0010/45034178304.md`). If the allied Pix premium of
campaign 0037 (0.254 log points over 2021-2022 and 2025-2026) is payment
for brokerage, it should be paid close to the deputy's own election: in
January-September of the general-election year (2022, 2026) more than in
the year before (2021, 2025). If it is a reward for the mayor's
programme, it has no reason to bunch there.

## This idea is post hoc (R-POSTHOC)

It was formed after campaign 0037's result on the same rows and window
(the window sums were read). The campaign title ends "(post hoc)"; results
go to the confirmation list only.

(corrected 2026-12-08 by campaign 0042's drafting) Campaign 0013 s6 and
fork f2 recorded the allied jump by month for all money and for Pix in
cycles B and C (`research/explore-runs/0010/45036043356.md`,
`research/explore-runs/0010/45040009981.md`); the timing placebo and the
against rule are therefore set after seeing. Purpose, as campaign 0037:
validity and a fixed line for a confirmation-half registration.

## Prediction (declared before any year split is computed)

- Primary: the jump at the cutoff, cycles B and C pooled, of
  `d_time = ln(1 + Pix, January-September of t1 / population_m) -
  ln(1 + Pix, January-December of t1 - 1 / population_m)`, with t1 = 2022
  (B) and 2026 (C), is above 0.
- Readings: *consistent* (confirmation list only) if b > 0 with
  randomisation p < 0.05; *against* if the 95% upper bound is below
  0.223; else *undecided*.
- Reported, not tested: each cycle; the two terms apart; all individual
  money instead of Pix; tied money alone; h = 5% and 10%; months April-June
  of t1 against the same months of t1 - 1 (before the three-month ban on
  voluntary transfers).

## Design

Campaign 0037's estimator and rows (`explore/0038_pixtied_main.py`): cycles
B and C of `amendments_panel`, exploration half, population above 0;
`win` of the deputy's party's finalist; h = 7.5%, uniform kernel, local
linear, deputy fixed effects, errors clustered by municipality,
randomisation inference (2,000 re-flips, seed 20261115). The year split
comes from `amendments_monthly` (cycle B months to 2022-10, cycle C to
2026-10), both on the bucket. No build.

Design counts (no outcome): cycle B rows inside h with a population, 3,894
in 806 races (785 towns); campaign 0037's B and C rows, 8,371 in 1,429
races.

## Power pre-check (R-POWER, honest-power rule of wave 9)

**(a) Smallest effect worth knowing, stated first: 0.223 log points**
(ln 1.25): the allied premium is 25% larger in the election year than in
the year before. Gabriel's 25% rule of 2026-11-18
(`research/ideas/0010-amendments-share-of-quota.md`; campaign 0011 k3), as
idea 0038.

**(b) MDE from the exact planned model fitted to a placebo timing outcome
on the same rows** (worker script `power_rd.py`, scratchpad; SEs and counts
only): the pre-window analogue, January-September of the municipal
election year 2020 against 2019, on cycle B rows.

| Stand-in (cycle B rows, deputy FE, clustered by town) | Rows with money above 0 | SE | MDE | MDE / 0.223 |
| --- | --- | --- | --- | --- |
| Timing, all individual money, h = 7.5% | 302 | 0.0389 | 0.109 | **0.49** |
| Same, h = 5% | 211 | 0.0455 | 0.128 | 0.57 |
| Same, h = 10% | 412 | 0.0346 | 0.097 | 0.44 |
| Timing, Pix only (Pix began in 2020: 66 rows; too sparse to trust, shown only) | 66 | 0.0250 | 0.070 | 0.31 |

The binding number is cycle B alone, **0.109, margin 0.49**; the pooled B
and C fit has about twice the rows and will be smaller (the recorded
pooled-to-B ratio of the post-window Pix SE is 0.0409 / 0.0515 = 0.79).
Cycle C's own placebo (2024 against 2023) is not used, because that window
is the outcome idea 0043 would test. Pix in the post window is about as
dense as the stand-in (291 B rows with Pix against 302 with any money
here), so the stand-in's noise is a fair guide.

## Main threats, stated now

- **Plan delays.** A town that just got an allied mayor may file plans
  later, so its money arrives later for no electoral reason. The tied-money
  split (no plan needed in the same way) and the April-June line are
  reported for that reason.
- **Calendar rules.** The three-month ban on voluntary transfers and the
  2024 Supreme Court orders apply on both sides of the cutoff.
- **Post hoc**, as above.

## Closest work (novelty, searches of 2026-12-08)

- Baião and Couto (2017), *Opinião Pública* 23(3) (abstract): transfers to
  town halls bring the deputy votes, most where the mayor is a
  co-partisan; more amendments go to co-partisan mayors' towns. No timing.
- Bueno (2021), "The Timing of Public Policies", *AJPS* (abstract):
  benefits cluster before elections when politicians can claim credit.
- Firpo et al. (2015), *Journal of Development Economics*
  (abstract): deputies favour towns important to their election, and
  voters reward them.
- Ferreira et al. (2021), *The Developing Economies* (abstract):
  discretionary transfers rise in election years, federal ones most.
- Novaes (2017), "Disloyal Brokers and Weak Parties", *AJPS* (abstract read in wave 8): mayors as brokers for deputies.
- No study found that tests, in close races, whether a deputy's extra
  money to allied towns is timed to her own election. **Novelty: partly
  new.**

## Data needed

`amendments_panel` (B, C) and `amendments_monthly` (B, C), both on the
bucket. Nothing new; no personal identifier.

## Status

- 2026-12-08: proposed (worker w-ideas6, wave 9; decided by the planner
  under Gabriel's delegation of 2026-12-03, extended 2026-12-05 and
  2026-12-07). Post hoc: needs the post-hoc slot.
- 2026-12-08: exploring. Campaign 0042 (`research/campaigns/0042-allied-pix-deputy-year/`)
  starts when this pull request merges.
- 2026-12-08: dead, the recommendation of campaign 0042's close-out report (`research/campaigns/0042-allied-pix-deputy-year/report.md`); Gabriel accepts it by approving this pull request. The pooled jump in election-year minus prior-year Pix was negative (-0.121, 95% interval -0.196 to -0.0457), so its upper bound fell below 0.223 and the against-the-idea rule ended the campaign; post hoc, exploration half, not a finding.

## Log

- The owner pull request that adds this file and
  `research/papers/idea-candidates-2026-12-08b.md`.
