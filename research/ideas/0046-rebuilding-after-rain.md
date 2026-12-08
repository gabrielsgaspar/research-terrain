---
id: "0046"
title: "Do towns rebuild after extreme rain? Spending on public safety, urban works, housing, sanitation and transport in the year of the shock, 2019-2024"
status: dead
created: 2026-12-08
updated: 2026-12-08
datasets:
  - function_spending_panel
  - rain_exposure
  - chirps_monthly
  - municipalities
kill_criteria:
  - "Coverage (gate): fewer than 14,000 exploration-half town-years of 2019-2024 are declared (reported) and have the shock, or fewer than 1,500 of them have ext_t = 1. Counts only. Set 2026-12-08 by the worker w-ideas7 before any 2019-2024 spending was contrasted with a shock; decided by the planner under Gabriel's delegation of 2026-12-03 (extended 2026-12-05)."
  - "Power at the gate (R-POWER with margin): 2.8016 x the SE of the ext_t-position term of the planned model fitted to the pre-period placebo (2013-2018 rows, the shocks of t+3 and t+2 in place of t and t-1), the larger of the town-clustered and state-clustered SEs, is above 0.0762 (0.8 x 0.0953). Computed 2026-12-08 by the worker: 0.0679 (state clusters; 0.0554 with town clusters). Same date and delegation."
  - "Validity (gate): in that placebo fit, the t+3 shock's coefficient has p below 0.05 (town clusters) and an absolute value of at least 0.0477 (half the smallest effect worth knowing): future rain cannot move spending, so towns that get shocks differ from others. The worker's script computed this fit but printed only its SEs. Same date and delegation."
  - "Power at the main run: the realised MDE of b (the ext_t term), 2.8016 x the larger of its town-clustered and state-clustered SEs, is above 0.0953: the run is inconclusive and cannot count as a test. Same date and delegation."
  - "Against the idea (main run): the 95% interval of b (town clusters) lies inside (-0.0953, 0.0953): extreme rain moves the town's spending on these functions in the shock year by less than 10% either way. Same date and delegation."
  - "Any gate or main-run estimate, standard error or p-value is not a finite number (the library rule `finite`)."
related: ["0030", "0035", "0036", "0041", "0045"]
---

# 0046: Do towns rebuild after extreme rain?

Worker w-ideas7, planner run of 2026-12-08 (wave 10). Candidate C2 of
`research/papers/idea-candidates-2026-12-08c.md`. Decided by the planner
under Gabriel's delegation of 2026-12-03 (extended 2026-12-05). With idea
0045 (the ballot) it is the budget half of a third paper, "Weather shocks
and local government".

## Claim

When a town has a month of extreme rain, its government spends more, in
the same calendar year, on what floods and landslides break: public safety
(function 06, which holds civil defence, subfunction 182), urban works (15),
housing (16), sanitation (17) and transport (26). If it does, the money
either comes from outside (federal and state disaster aid: total spending
rises) or from other functions (the five functions' share rises, total
spending does not). If it does not, Brazilian towns absorb rain shocks
without a budget response, which fits the null of idea 0036 (no new
disaster instruments after rain) and tells us where the cost of climate
shocks falls.

## Not post hoc

No record contrasts town spending with rain. Spending by function was
read against Pix money (idea 0041, campaign 0041: functions 13, 15, 20, 26
and 27, 2020-2024) and, for power only, in 2013-2019 by waves 8 and 9.
This idea's power check reads 2013-2018 spending only against FUTURE rain
(t+3 and t+2), and printed standard errors and the pre-period mean level
(R$ 380 per inhabitant on the five functions) only. The test window,
2019-2024, has not been contrasted with rain.

## Prediction (declared before any 2019-2024 spending is contrasted with rain)

- **Primary.** b > 0: the ext_t term of the planned model.
- Readings of the main run: *consistent* if b > 0 with p < 0.05; *against*
  (kill rule) if the 95% interval lies inside (-0.0953, 0.0953); anything
  else *undecided*. A significant b < 0 is reported as *opposite*.
- Reported, not tested: b + b_lag (the cumulative response, t and t+1);
  the five functions' share of total spending and ln total spending per
  inhabitant (where the money comes from); each function apart; drought
  (minimum 12-month standardised precipitation at or below -2.0) as its own
  term; the interaction of ext_t with a municipal election year (2020,
  2024; candidate C7, not powered); SE clustered by state.

## Design

- **Rows.** `function_spending_panel` town-years 2019-2024 with `reported`
  true, exploration half (both lists, decision 0011).
- **Outcome.** y = ln(1 + committed spending on functions 06, 15, 16, 17
  and 26 / population), from `fn_06`, `fn_15`, `fn_16`, `fn_17`, `fn_26`
  (Siconfi DCA Annex I-E, official function codes, R-OFFICIAL).
- **Shock (treatment side, fixed now).** From `rain_monthly.parquet`
  (`rain_exposure`): `ext_t` = at least one month of calendar year t above
  the town's own 99th percentile of its 1981-2010 monthly totals (the rule
  of `rain_exposure` and ideas 0035, 0036 and 0045); `ext_lag` = the same
  for t-1.
- **Model.** `y ~ ext_t + ext_lag | town + state x year`, SE clustered by
  town; b = the ext_t coefficient. pyfixest `feols`.
- **Why credible.** The shock is relative to the town's own climate and
  measured from satellites; given the town and the state-year cell it is as
  good as random. The validity rule checks that future rain does not
  "predict" spending.

**Design counts (exploration half, no 2019-2024 outcome read):** 16,698
town-years of 2019-2024 with the shock, 2,306 with ext_t = 1 (13.8%).
Placebo rows 2013-2018: 16,257 declared town-years in 2,780 towns, 11.2%
with the t+3 shock.

## Power pre-check (R-POWER, honest-power rule of wave 10)

**(a) Smallest effect worth knowing, stated first: 10% (0.0953 log
points)** of the town's yearly spending on the five functions, about R$ 38
per inhabitant on a pre-period mean of R$ 380. Source: judgement, as no
Brazilian estimate was found. Studies of Italian and US local governments
report that floods raise capital spending and transfers "substantially"
(Lodi et al. 2023; Bellocchi et al. 2025; Miao et al. 2022; sizes not
read), and Brazil's federal emergency money is small (about R$ 800 million
for all towns in 2013-2017, Marchezini et al. 2020). A response under a
tenth of these functions' budget would be too small to rebuild after a
flood, so a null below it says the town does not rebuild from its budget.

**(b) MDE from the exact planned model fitted to a placebo on the same
units** (2013-2018 declared town-years of the same towns, the same fixed
effects and clustering, the shocks of t+3 and t+2 in the places of ext_t
and ext_lag). Worker script `power_c2.py` in the scratchpad
(`/tmp/claude-1000/s/084868770828/scratchpad/w7/code/`); SEs printed, no
coefficient.

| Term | Town clusters | State clusters | MDE / 0.0953 (binding) |
| --- | --- | --- | --- |
| **b, the ext_t-position term (primary)** | 0.0554 | **0.0679** | **0.71** |
| b + b_lag (cumulative, reported) | 0.0931 | - | 0.98 (fails, so reported only) |
| Share of total spending (reported) | 0.0034 (share points) | - | - |
| ln total spending per inhabitant (reported) | 0.0120 | - | - |
| ext_t x election year (C7, reported) | 0.154 | - | 1.62 (fails) |

- Binding: **0.0679, margin 0.71** (at most 0.8 passes).
- The placebo uses six years and the test six years, with the same towns,
  so the counts match. 2020 and 2021 (the pandemic) may make the test
  years noisier; the main-run power rule reads the realised SE.

**R-RULES.** Every threshold is set here, before any 2019-2024 spending is
contrasted with rain.

## Main threats, stated now

- **The shock is often not a disaster.** A month above the 99th percentile
  does not always flood a town. This biases b toward zero; the kill rule
  reads "smaller than 10%", not "no effect". Federal disaster declarations
  (S2ID) are a better first stage but are political (Cooperman 2022) and not
  on main; candidate C8 keeps that for later.
- **Timing.** Rain late in the year may move spending into t+1; the
  cumulative term is reported.
- **Reporting.** A town hit hard may fail to declare its accounts. The gate
  counts declared shares by shock status (reported, no rule).
- **Spatial correlation.** State-year effects absorb state-wide swings; the
  binding MDE uses the state-clustered SE.

## Closest work (novelty, searches of 2026-12-08)

- Lodi et al. (2023), "The public finance response to floods of local
  governments in Italy", *Journal of Environmental Management* (abstract
  via Consensus,
  https://consensus.app/papers/details/w:6af098cf-045a-464f-af80-da90ca85cad8/):
  more capital spending and transfers after floods.
- Bellocchi, Lodi, Marin, Travaglini and Zavalloni (FEEM working paper
  2025.32; *Environmental and Resource Economics* 2026, abstract via
  Consensus,
  https://consensus.app/papers/details/w:1e5216d8-d46c-4cfe-95fc-a9acdad04f52/):
  Italian emergency declarations raise investment-led spending, mostly civil
  protection.
- Miao et al. (2022), *Economics of Disasters and Climate Change* (abstract
  via Consensus,
  https://consensus.app/papers/details/w:31f7c690-d031-4dca-bf0e-e142947ddecf/):
  US county finances after flood and hurricane declarations. Capuno et al.
  (2024, *JEBO*): Typhoon Haiyan, local spending mostly unchanged.
- Brazil: Tonetto et al. (2025, *Sustainability*, abstract via Consensus,
  https://consensus.app/papers/details/w:197c7c56-1deb-47b0-a7b2-7771a40d6084/):
  fiscal capacity of Rio Grande do Sul towns after the 2024 floods,
  descriptive; Marchezini et al. (2020, *Sustainability in Debate*, abstract
  via Consensus,
  https://consensus.app/papers/details/w:cbce141e-7a64-4020-b4ee-43db07e1adb1/):
  federal emergency funding 2013-2017, descriptive.
- Not found: a national Brazilian design of town spending by official
  function after physical rain shocks. **Novelty: new for Brazil**; the
  question is known elsewhere.

## Data needed

All on main, no build: `function_spending_panel` (`town_year.parquet`,
2013-2024; the main run reads 2019-2024 only) and `rain_exposure`
(`rain_monthly.parquet`, not split by half; the explore script restricts
it). The shock is computed in the explore script with the p99 rule.

## Status

- 2026-12-08: proposed (worker w-ideas7, wave 10; decided by the planner
  under Gabriel's delegation of 2026-12-03, extended 2026-12-05). Not post
  hoc.
- 2026-12-08: exploring. Campaign 0044
  (`research/campaigns/0044-rebuilding-after-rain/`) starts when this pull
  request merges.
- 2026-12-08: dead, the recommendation of campaign 0044's close-out report (`research/campaigns/0044-rebuilding-after-rain/report.md`); Gabriel accepts it by approving this pull request. The gate survived and the main run was killed by the against-the-idea rule: b was -0.0225 with a 95% interval of -0.0546 to 0.00966, inside -0.0953 to 0.0953, at a realised MDE of 0.0459.

## Log

- The owner pull request that adds this file and
  `research/papers/idea-candidates-2026-12-08c.md`.
