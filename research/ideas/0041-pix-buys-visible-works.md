---
id: "0041"
title: "Does Pix money buy the works it declares? Town spending on the official functions of visible Pix plans, 2020-2024"
status: parked
created: 2026-12-08
updated: 2026-12-08
datasets:
  - transferegov_pix_plans
  - function_spending_panel
  - municipalities
kill_criteria:
  - "Coverage (k1): fewer than 1,500 exploration-half towns with an accepted (CIENTE) Pix plan listing function 13, 15, 20, 26 or 27 in plan years 2020-2024 (counted 2026-12-08: 2,603), or fewer than 95% of the exploration towns with a reported Siconfi year in 2020-2024. Set 2026-12-08 before any 2020-2024 spending was read; decided by the planner under Gabriel's delegation of 2026-12-03 (extended 2026-12-05 and 2026-12-07)."
  - "Power at the gate (k2, R-POWER with margin): the MDE of the primary estimate (2.8 x the town-clustered SE of beta_0 + beta_1), computed on the real 2020-2024 rows and real treatment with each town's 2015-2019 spending x 1.33 in place of its 2020-2024 spending, is above 0.20 (0.8 x 0.25). Computed 2026-12-08: 0.165. Same date and delegation."
  - "Power at the main run (k3): the realised MDE of the primary estimate, 2.8 x its town-clustered SE on the real outcome, is above 0.25: the run is inconclusive and cannot count as a test. Same date and delegation."
  - "Anticipation (k4): the lead term (plan value of year t+1 on spending of year t) is above 0.25 with p below 0.05: spending rises before the money, so the design does not separate Pix from the town's own plans. Same date and delegation."
  - "Against the idea (k5): the 95% upper bound of beta_0 + beta_1 is below 0.42 (the fungibility benchmark 0.17 plus 0.25): visible Pix money does not raise spending on its declared functions by a quarter of a real more than the town's own marginal share. Same date and delegation."
related: ["0028", "0032", "0013", "0012", "0010"]
---

# 0041: Does Pix money buy the works it declares?

Worker w-ideas5, planner run of 2026-12-08. Candidate C1 of
`research/papers/idea-candidates-2026-12-08.md`. Decided by the planner under
Gabriel's delegation of 2026-12-03 (extended 2026-12-05 and 2026-12-07).

## Claim

Pix transfers (transferências especiais, art. 166-A of the Constitution, EC
105/2019) are cash a federal deputy sends to a town hall. The town lists the
budget functions the money is for in a plan of action, but the money enters
its general budget. If the money buys what voters can see, a real declared
for urbanism, transport, culture and sport, or farm machinery raises the
town's committed spending on those functions by much more than the town's
own marginal budget share for them. If it is fungible, spending on those
functions rises only by that share and the rest goes elsewhere. For Paper 1
(`research/papers/budget-power-incumbency.md`, link W3) this is the link
"the money buys something voters see", moved from votes, where it cannot be
powered (idea 0032), to the town's own accounts.

## Prediction (declared before any 2020-2024 spending is read)

- **Main (visible works):** the cumulative pass-through beta_0 + beta_1,
  spending on a visible class's functions in years t and t+1 per real of Pix
  declared for that class in plan year t, is above the fungibility benchmark
  0.17 by at least 0.25.
- **Label sticks fully:** beta_0 + beta_1 near 1.
- **Against the idea:** a 95% upper bound below 0.42 (k5): the declared
  function does not bind the town's spending.
- **Declared secondaries (descriptive, no test):** each visible class alone
  (obras, eventos, maquinas); the services classes (health; education and
  social assistance) whose same-year MDEs are 0.565 and 0.972, far above any
  useful bar; flypaper on total spending (MDE 0.242 against a judgement bar
  of 0.5); 2020-2022 against 2023-2024 (after EC 126/2022 raised the
  amendment quota); towns with a first-term mayor in 2024 against the rest.

## When and why this idea was formed (R-POSTHOC, R-RULES)

- Not post hoc on outcomes. No record has read town spending of 2020-2024
  against Pix money: idea 0028 computed MDEs only, on 2013-2019 spending and
  the 2020-2024 population, and was parked on power (its own k3: beta_saude
  MDE 0.55 against 0.5).
- The estimand was chosen after seeing idea 0028's MDEs (its "Power" section
  lists per-class and pooled MDEs) and this worker's MDEs below, which are
  all non-outcome numbers. The planner's note in idea 0028 says a pooled
  revival must be a new idea that says so: this is it. The difference from
  0028: official codes only (no model classes, R-OFFICIAL), the visible
  classes pooled as the primary estimand, accepted plans by plan year as the
  treatment (no new build), and a cumulative two-year pass-through.
- Every kill rule above was set on 2026-12-08, before any 2020-2024 spending
  was read by anyone. k2's number (0.165) is a design number, not an outcome.

## Design

- **Unit:** town x visible class x year, 2020-2024, exploration half
  (2,781 towns with spending rows; 41,274 rows).
- **Classes (official functions, fixed now):** obras = 15 Urbanismo and 26
  Transporte; eventos = 13 Cultura and 27 Desporto e Lazer; maquinas = 20
  Agricultura. The same map as idea 0028's validation classes (`v_obras`,
  `v_eventos`, `v_maquinas`).
- **Treatment X_cit:** value of the town's accepted Pix plans
  (`plan_status` CIENTE) of plan year t whose listed functions fall in class
  c, a plan's value split equally over its listed functions, per inhabitant
  (population of year t from `function_spending_panel`). Plans of 2025-2026
  are not used. X of 2019 is 0 (Pix began in 2020), so the lag exists for
  every row.
- **Outcome Y_cit:** committed spending (empenhada, outside the intra-budget
  part) on class c's functions per inhabitant, `function_spending_panel`,
  towns that reported the year.
- **Model:** Y_cit = beta_0 X_cit + beta_1 X_ci,t-1 + town x class + class x
  year effects; town-clustered errors. Primary estimate: beta_0 + beta_1. The
  lead model adds X_ci,t+1 (rows 2020-2023).
- **Fungibility benchmark (fixed now, pre-period only):** the within-town
  slope of a class's spending on total spending, town and year effects,
  2013-2019: obras 0.2236, eventos 0.0296, maquinas 0.0395. Weighted by the
  classes' mean Pix per inhabitant 2020-2024 (obras 28.7, eventos 5.4,
  maquinas 6.7 reais; treatment side), the benchmark is 0.17.
- **Why the comparison is credible, and its limit:** town x class effects
  remove each town's normal spending on each class; class x year effects
  remove national shocks (the pandemic, inflation). What is left is the
  year-to-year timing of Pix within a town and class, which deputies choose
  and the federal executive pays. It is not random: a town that plans a work
  may ask for Pix and commit its own money in the same years. The lead term
  (k4) tests the most direct version of this. Idea 0028's shift-share
  instrument had a first-stage F of 8.4 and is not used.

## Power (R-POWER), stated first: the smallest effect worth knowing

**0.25 reais of extra spending on the declared functions per real declared,
above the fungibility benchmark.** Source: idea 0028's "Power" section names
this smaller gap ("half the label sticks, beta 0.5 against 0.25"), anchored on
the partial, temporary substitution of own funds that IPEA (2025) reports for
health amendments (5,523 towns, 2015-2024: total health spending up 11.8% in
towns where amendments exceed 21.1% of the health floor, with own effort cut
for a time and no full, permanent substitution). A pass-through within a
quarter of a real of the marginal share would mean the declared use does not
bind; one of a quarter or more is a real share of the money buying what it
says.

**MDE, 80% power, 5% two-sided (decision 0007), computed 2026-12-08 on the
exploration half, from non-outcome inputs only.** The real 2020-2024 rows and
the real treatment; each town's spending of year t-5 (2015-2019) x 1.33 (IPCA
2020-2024) stands in for its spending of year t; the estimator is run as
designed and only its town-clustered SE is kept (the time-shift stand-in of
idea 0028; no 2020-2024 spending was read).

| Estimate | Rows | SE | MDE | Margin (MDE / 0.25) |
| --- | --- | --- | --- | --- |
| **Primary: visible classes pooled, beta_0 + beta_1** | 41,274 | 0.0587 | **0.165** | **0.66** |
| Visible pooled, same year only | 41,274 | 0.042 | 0.118 | 0.47 |
| Lead term (k4) | 32,931 | 0.0295 | 0.083 | 0.33 |
| obras alone, same year | 13,758 | 0.0551 | 0.154 | 0.62 |
| eventos alone | 13,758 | 0.0337 | 0.095 | 0.38 |
| maquinas alone | 13,758 | 0.0479 | 0.134 | 0.54 |
| health alone (secondary) | 13,758 | 0.2016 | 0.565 | 2.3 |
| education and social (secondary) | 13,758 | 0.347 | 0.972 | 3.9 |
| total spending, flypaper (secondary) | 13,758 | 0.0863 | 0.242 | 0.48 of a 0.5 bar |

Treatment counts: share of town-years with visible-class Pix: obras 0.461,
eventos 0.178, maquinas 0.154; 2,603 of 2,783 exploration towns have a visible
plan in 2020-2024 (560, 1,277, 1,751, 1,909, 2,030 by plan year). The
per-class MDEs agree with idea 0028's (obras 0.13, eventos 0.09, maquinas
0.14, health 0.55, from CGU payments rather than plans).

The SE is the design's own, on the units and years the main model fits, so
the base-rate failure of campaign 0038 (`research/campaigns/0038-credit-claiming/report.md`)
cannot recur; the stand-in keeps each town's serial correlation. **The
primary passes R-POWER with margin: 0.165 against 0.20 (0.8 x 0.25).**

## Data needed

- `transferegov_pix_plans` (on main; exploration half in derived): plan year,
  status, value, listed functions, `cd_ibge`.
- `function_spending_panel` (on main; exploration half in derived): committed
  spending by function 2013-2024, `reported`, population.
- No new build and no model labels. A campaign would be an explore gate (k1,
  k2, from the stand-in, no 2020-2024 spending read) and a main run (k3-k5).
- Not used: `amendments_objects` (model classes; R-OFFICIAL), the CGU payment
  file (plans by plan year replace payments; idea 0028 found 90-93% of Pix
  paid value matched to a plan each year).

## Main threats, stated now

1. **Endogenous timing** (above). The lead term and, as a descriptive check,
   the town's own capital spending are the only defences; there is no
   instrument at power.
2. **Booking.** A town may book a Pix-funded paving under 15 Urbanismo or 26
   Transporte, which is why they share a class; a sports court can sit under
   27 or 12. Misbooking across classes biases each class toward zero; the
   pooled estimate counts any booking inside the visible functions.
3. **Timing of commitment.** Money paid late in the year may be committed the
   next year: hence the two-year sum.
4. **Plans are declarations.** Accepted plans need not be paid in the plan
   year. Idea 0028's match of CGU payments to plans (90-93% of value)
   supports plans as the treatment; impeded plans are left out.
5. **External validity.** One half of the towns; small towns get the most
   Pix per inhabitant, so the estimate leans on them.

## Closest work (novelty, 2026-12-08)

- IPEA (2025), health amendments and municipal health spending, 2015-2024
  (news release and repository entry): partial, temporary substitution.
- Ulinski et al. (2024, *Cadernos de Saúde Pública*): amendments for primary
  care, inverse association with own primary-care spending.
- Souza et al. (2026, *Public and Municipal Finance*): flypaper of health
  amendments, 140 towns of Mato Grosso, fixed effects.
- Nascimento and Gadelha (2026, *Cadernos de Finanças Públicas*): Pix and the
  HDI, state level.
- Klein and Sakurai (2015, *EJPE*): first-term mayors shift to capital
  spending before elections (the visible-spending motive).
- Not found: any study of Pix money by its official function codes against
  town spending by function, for any class. Verdict: partly new (health
  amendments studied; Pix by declared function not).

URLs are in `research/papers/idea-candidates-2026-12-08.md` ("Sources").

## Status

- 2026-12-08: proposed (worker w-ideas5). Passes R-POWER with margin (0.165
  against 0.20). No campaign file written.
- 2026-12-08: exploring. Campaign 0041 (`research/campaigns/0041-pix-buys-visible-works/`)
  starts when this pull request merges.
- 2026-12-08: parked, the recommendation of campaign 0041's close-out report (`research/campaigns/0041-pix-buys-visible-works/report.md`); Gabriel accepts it by approving this pull request. The gate survived, but the main run was killed on power (realised MDE 0.3936 against 0.25), so its estimate of 1.348 (95% interval 1.073 to 1.623) cannot count as a test.

## Log

- Candidate table: `research/papers/idea-candidates-2026-12-08.md` (C1).
- Parent: idea 0028 (parked 2026-12-07 on its own power rule).
