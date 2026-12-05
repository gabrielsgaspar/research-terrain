---
id: "0027"
title: "Shows in January-April of an election year: Carnival, or spending moved ahead of the May fiscal rule?"
status: parked
created: 2026-12-04
updated: 2026-12-05
datasets:
  - tcepr_shows_panel
kill_criteria:
  - "Power (gate): the minimum detectable January-April election-year excess in show payments, from non-election years only, is above 25% of the non-election-year January-April mean (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Measure (gate): among non-election-year show payments that name a show date, less than 70% of their reais have the show in the commitment month or the month either side, as in campaign 0020 (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Main run: the minimum detectable effect at 80% power of the January-April term is above 25% of the baseline (library rule power_mde_share), or an estimate is not finite (library rule finite) (decided by the planner under Gabriel's delegation of 2026-12-03)."
related: ["0019"]
---

# 0027: Shows in January-April of an election year: Carnival, or spending moved ahead of the May fiscal rule?

## Claim

Idea 0019 (`research/ideas/0019-show-timing.md`) asked whether the
electoral timing rule for shows (Lei 9.504/1997, art. 75: no paid shows
at inaugurations in the three months before the vote) moves Paraná towns'
show payments into May-June of municipal election years. Campaign 0020
(`research/campaigns/0020-show-timing/report.md`) found, on the
exploration half, that the rise before the cutoff sat in January-April,
not in May-June, in the main run and in fork f3. Neither declared reading
predicted that. Its report recommends a new idea (decision 3, option B).

This idea asks whether the January-April rise is a pattern of its own,
with two candidate explanations that make different predictions:

- **Carnival.** Election-year Carnivals are bigger: a mayor up for a vote
  buys more visible festivities in February-March.
- **Front-loading ahead of LRF art. 42.** From 1 May of the last year of
  a term, a mayor may not take on an obligation that cannot be paid
  within the term (Lei Complementar 101/2000, art. 42). Town halls may
  commit the year's show payments before May.

## Prediction

Declared before any monthly outcome of this design was read (campaign
0020's partition estimates were read; see Provenance).

- **Carnival reading.** The election-year excess is in February-March,
  larger than in January and April, and larger where the mayor may run
  again (`eligible`) than where the mayor is term-limited.
- **Front-loading reading.** The excess is spread over January-April
  (or rises towards April), and is about as large under term-limited
  mayors: art. 42 binds every outgoing mayor, whether or not he can run.
- **Against both:** no January-April excess in this design (the 0020
  result does not hold up in a monthly profile).

The parameter of interest is the January-April election-year excess,
and how it splits between the Carnival months and the other early
months, and between eligible and term-limited mayors.

## Why economists would care

- **Political budget cycles and their timing.** Rogoff (1990), Drazen
  and Eslava (2010); Ferraz and Finan (2011) on re-election incentives.
  Whether a cycle sits at the visible peak (Carnival) or at a fiscal
  deadline tells whether it is electoral or administrative.
- **Fiscal rules that bind on a date.** A rule like LRF art. 42 may move
  spending ahead of its date, like bunching at a notch (Kleven 2016).

## Closest work (novelty check, 2026-12-04)

Repository scan (`.claude/skills/campaign-design/scripts/novelty_scan.py`
on Carnival, carnaval, LRF, art. 42, January, shows, election year): only
idea 0019, campaign 0020 and their scripts and records. Web searches of
the same day (unverified):

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| Show spending in election years | partly explored (here, press) | campaign 0020; Agência Pública (May 2026) on São Paulo's show spending in September 2024; O Povo (February 2026) on Carnival show prices in an election year |
| End-of-term fiscal rules moving spending earlier | partly explored | Ferreira (2024, UnB thesis, with Bugarin): spending concentrated in the election year, partly to avoid the end-of-term rules of the LRF and electoral law; TCE and Senate guides on art. 42 (Senado, Nota Técnica 50/2026) |
| Political budget cycles in Brazilian towns, by year | explored | Meneguin; Revista Ambiente Contábil (2020): no change in committed spending around the election period |
| Monthly show payments in January-April of election years, Carnival against other months, eligible against term-limited | new, as far as found | no study found |

Closest paper: Ferreira (2024, UnB doctoral thesis), as for idea 0019.

## Scores

The planner gave no new scores for this follow-up. Idea 0019's (w-ideas
vetting, 2026-12-03), copied for reference: (1) economic question 3,
(2) reach 2, (3) novelty 4, (4) data 5, (5) speed to a first gate 5.
**Total 19.** The follow-up uses the same built panel and needs no data.

## Design

Decided by the planner under Gabriel's delegation of 2026-12-03 (the
brief w-next of 2026-12-04), except where marked.

- **Data.** `tcepr_shows_panel` only (`commitments.parquet`,
  `towns.parquet`), exploration half only. No new data, no labels.
- **Payments.** As idea 0019: every show-type commitment not fully
  reversed (`vl_net` > 0), dated by its commitment month `ym`.
- **Windows.** As idea 0019: each election year E in 2016 and 2024
  against its neighbours E-1 and E+1 (2015-2017, 2023-2025). 2020 is left
  out (the vote moved to November; COVID from March 2020).
- **Outcome.** Payments per town and month, Poisson
  (`terrain.poisson.fepois`), fixed effects town x window and calendar
  month x window, a linear year trend per window, errors clustered by
  town (idea 0019's model).
- **Election-year terms** (months of E):
  - `early` (January-April), the term of the kill rules, with `bunch`
    (May-June), `disp` (July-September), `after` (October-December):
    campaign 0020's four-period model;
  - the Carnival split: the same model plus `carn` = February-March of E.
    Its coefficient is the Carnival months against January and April;
  - the monthly profile: twelve terms, one per month of E.
- **Re-election contrast.** As idea 0019: every term and trend
  interacted with `eligible` (the mayor of E may run again); the
  interaction on `early` and on `carn` is the contrast.
- **Gate (counts and design only).** Power of the January-April term
  from the non-election years 2015, 2017, 2023 and 2025 only, with
  campaign 0020's gate formula (MDE = 2.8 x sqrt(0.75 x s^2 / N), over
  the non-election January-April mean); and campaign 0020's
  date-alignment measure. No election-year month is compared with
  anything at the gate.

## Rival explanations and limits

- **Forking paths.** The idea was formed after campaign 0020 saw the
  January-April rise on the exploration half, so a rise here is the same
  data seen again, not a test. Only the confirmation half can test it.
- **Carnival months move.** Carnival Tuesday fell in February in 2015,
  2016, 2017, 2023 and 2024, and on 4 March in 2025; payments may be
  committed in the month before. February-March is the brief's
  definition; the monthly profile shows the rest.
- **Commitment month, not the show's.** Campaign 0020's fork f2 (show
  month) was killed on power: only 57.5% of reais name a show date.
- **The first year of a term** (E+1) is a new mayor's first year, as in
  idea 0019.
- Paraná only; nominal reais (not used here: counts only).

## Data needed

- `tcepr_shows_panel` (built; `data/contracts/tcepr_shows_panel.md`).
  Nothing new.

## Provenance

- From the brief w-next (2026-12-04), decided by the planner under
  Gabriel's delegation of 2026-12-03: the question (is the January-April
  rise separate, Carnival or LRF art. 42), the data (`tcepr_shows_panel`
  only), the monthly profile by election year against neighbour years,
  the Carnival (February-March) against other early months contrast, the
  eligible against term-limited contrast, and the gate rules (power of
  the January-April term at 0.25, date alignment at 70% as in campaign
  0020).
- Suggested by the designer (w-next): the two readings and their
  predictions (Carnival with the eligible contrast against front-loading
  for every outgoing mayor); the `carn` parameterisation (one extra term
  on top of the four-period model, so its coefficient is the contrast);
  2020 left out; counts only (campaign 0020's reais fork was killed on
  power); the main-run rules from the library.
- **What was seen before this design.** Campaign 0020's report and run
  records, which hold idea 0019's exploration-half partition estimates
  (`early` positive in s4 and f3, `bunch` not distinguishable from zero,
  the eligible contrast on the pre-cutoff term) and its gate's counts and
  date alignment (72.3%). No monthly profile, nothing by Carnival month
  and nothing on the January-April term by eligibility was seen.

## Variants tried

- f1 (parent step s4): the comparison windows moved to E in 2018 and 2022
  (windows 2017-2019 and 2021-2023), in place of 2016 and 2024. Verdict:
  killed (fork).

## Status

- 2026-12-04: exploring. Campaign 0028
  (`research/campaigns/0028-show-early-rise/`), as draft until a slot
  frees.
- 2026-12-05: parked, the recommendation of campaign 0028's close-out report (`research/campaigns/0028-show-early-rise/report.md`); Gabriel accepts it by approving this pull request. The gate and main run passed (`early` b 0.183, p 0.005), but the excess sits in January and April, not Carnival, and a placebo in general-election years shows a similar excess.

## Log

- Campaign 0028 pull request: this file.
