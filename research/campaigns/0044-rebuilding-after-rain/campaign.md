---
id: "0044"
title: "Do towns rebuild after extreme rain? Spending on public safety, urban works, housing, sanitation and transport in the shock year, 2019-2024"
status: active  # set by the planner on 2026-12-08; decided under Gabriel's delegation of 2026-12-07; regular slot
idea: "0046"
owner: gabrielsgaspar
created: 2026-12-08
end_by: 2026-12-29
budget:
  max_tasks: 2
  max_explore_runs: 2
  max_pipeline_runs: 0
  max_model_jobs: 14
referee_not_applicable_ok: [R5]
self_repair: false
datasets: []
steps:
  # Gate: coverage, the future-rain placebo (validity) and its MDE; no 2019-2024 amount is read
  - id: s1
    kind: task
    type: explore
    draft: drafts/s1.md
    allowed_paths:
      - explore/0046_rebuild_gate.py
      - tests/test_explore_rebuild_gate.py
    after: []
  - id: s2
    kind: explore_run
    script: 0046_rebuild_gate
    after: [s1]
    kill_rules:
      - id: k1
        says: "Coverage (idea 0046): fewer than 14,000 exploration-half town-years of 2019-2024 are declared (reported) and have the shock (ext_t and ext_lag known) (set knowing treatment-side counts only)"
        field: coverage.rows
        op: "<"
        value: 14000
        confirmed: true
      - id: k2
        says: "Coverage (idea 0046): fewer than 1,500 of those town-years have ext_t = 1 (set knowing treatment-side counts only)"
        field: coverage.shocked_rows
        op: "<"
        value: 1500
        confirmed: true
      - id: k3
        says: "Validity (idea 0046): in the placebo fit (the planned model on the declared 2013-2018 rows, the shocks of t+3 and t+2 in place of ext_t and ext_lag), the t+3 term has a town-clustered p below 0.05 and an absolute value of at least 0.0477 (half of 0.0953): future rain cannot move spending"
        field: placebo.validity_fail
        op: "=="
        value: 1
        confirmed: true
      - id: k4
        says: "Power at the gate (idea 0046, R-POWER with margin): 2.8016 x the larger of the town-clustered and state-clustered SEs of the t+3 term of that placebo fit is above 0.0762 (0.8 x 0.0953) (set after seeing: the idea's pre-check computed it, 0.0679)"
        field: power.mde
        op: ">"
        value: 0.0762
        confirmed: true
      - id: k5
        says: "Some gate estimate, standard error or p-value is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
  # Main: the shock-year term b, its realised MDE and its reading
  - id: s3
    kind: task
    type: explore
    draft: drafts/s3.md
    allowed_paths:
      - explore/0046_rebuild_main.py
      - tests/test_explore_rebuild_main.py
    after: [s2]
  - id: s4
    kind: explore_run
    script: 0046_rebuild_main
    after: [s3]
    kill_rules:
      - id: k1
        says: "Power at the main run (idea 0046): the realised MDE of b (the ext_t term), 2.8016 x the larger of its town-clustered and state-clustered SEs, is above 0.0953; the run is inconclusive and cannot count as a test"
        field: power.mde
        op: ">"
        value: 0.0953
        confirmed: true
      - id: k2
        says: "Against the idea (idea 0046): the 95% interval of b (town clusters) lies inside (-0.0953, 0.0953): extreme rain moves the town's spending on these functions in the shock year by less than 10% either way"
        field: contrast.inside_band
        op: "=="
        value: 1
        confirmed: true
      - id: k3
        says: "Some main-run estimate, standard error or p-value is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: stop
---

# 0044: Do towns rebuild after extreme rain?

## Question

Idea 0046 (`research/ideas/0046-rebuilding-after-rain.md`). When a town
has a month of extreme rain (a month above its own 1981-2010 99th
percentile, measured from CHIRPS), does its government spend more, in the
same calendar year, on what floods and landslides break: public safety
(function 06, which holds civil defence), urban works (15), housing (16),
sanitation (17) and transport (26)? The outcome is y = ln(1 + committed
spending on the five functions per inhabitant), from Siconfi's official
function codes (R-OFFICIAL). The model is `y ~ ext_t + ext_lag | town +
state x year`, errors clustered by town; b is the ext_t term. The test
window is 2019-2024, exploration half only (decisions 0001 and 0011). The
smallest effect worth knowing is 10% (0.0953 log points), about R$ 38 per
inhabitant on a pre-period mean of R$ 380. With idea 0045 (the ballot,
campaign 0043) it is the budget half of a paper on weather shocks and
local government.

**Not post hoc (R-POSTHOC).** No record contrasts town spending with rain
(idea 0046, "Not post hoc"). The idea's power check read 2013-2018
spending only against future rain (t+3 and t+2) and printed standard
errors and the pre-period mean level only. 2019-2024 spending has not been
contrasted with rain, and this design never reads it before s4.

## Already known

Idea 0046, "Closest work" (searches of 2026-12-08), and the records:

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| Town spending by official function after a satellite rain shock, national, Brazil | new | idea 0046; `research/papers/idea-candidates-2026-12-08c.md` (C2) |
| Towns adopt no new disaster instruments after extreme rain (MUNIC) | explored on this half, a precise null (rules set after seeing) | campaign 0035, `research/explore-runs/0036/47779462578.md` |
| Deputies do not name base towns more after extreme rain | explored on this half, a precise null | campaign 0036, `research/explore-runs/0035/47986457836.md` |
| Local public finance after floods: more capital spending and transfers | published, other countries | Lodi et al. (2023, Italy); Bellocchi et al. (2025/2026, Italy); Miao et al. (2022, US) |
| Brazilian towns' fiscal capacity after the 2024 floods; federal emergency money | descriptive | Tonetto et al. (2025); Marchezini et al. (2020) |

The shock rule is `rain_exposure`'s (the town's own 1981-2010 99th
percentile, linear interpolation, strictly above), the rule campaigns 0035
and 0036 used; here it is applied to calendar years.

## Read before this runs

- **Lodi et al. (2023)**, "The public finance response to floods of
  local governments in Italy", *Journal of Environmental Management*
  (abstract via Consensus, unverified): the closest design. Not asked
  (planner run).
- **Bellocchi, Lodi, Marin, Travaglini and Zavalloni (2025)**, FEEM
  working paper 2025.32, *Environmental and Resource Economics* 2026
  (abstract, unverified): emergency declarations raise investment, mostly
  civil protection. Not asked.
- **Miao et al. (2022)**, *Economics of Disasters and Climate Change*
  (abstract, unverified): US county finances after declarations. Not
  asked.

## Steps and why

- **s1** (explore task): `explore/0046_rebuild_gate.py`. It computes the
  calendar-year shock from `rain_monthly.parquet`, counts the 2019-2024
  design rows (reading the five function columns only as null flags, never
  an amount), and fits the planned model to the placebo: the declared
  2013-2018 rows with the shocks of t+3 and t+2 in the places of ext_t and
  ext_lag. Future rain cannot move past spending, so a large significant
  t+3 term means shocked towns differ from others (k3), and the SE of that
  term is the honest-power MDE on the same units and model (k4).
- **s2** (run): the gate. Any rule met skips s3 and s4.
- **s3** (explore task): `explore/0046_rebuild_main.py`. The declared b on
  2019-2024, its realised MDE, its reading, and the reported lines the
  idea lists (the cumulative b + b_lag, the five functions' share of total
  spending, ln total spending per inhabitant, each function apart,
  drought as its own term, the election-year interaction, state
  clusters), with one figure.
- **s4** (run): the main run. Its k1 is the idea's main-run power rule,
  its k2 the idea's "against" reading.

Design counts (exploration half, profile of 2026-12-08 in the worker's
scratchpad; counts and placebo SEs only, no amount of 2019-2024 read, no
coefficient printed): 2,783 towns; 16,698 town-years of 2019-2024, 16,649
declared, all with a population above 0, the five function lines and both
shocks known (2 have no total line); 2,781 towns; ext_t = 1 on 2,301 rows
(173 to 641 a year), ext_lag = 1 on 2,207; 156 state-year cells in 26
states, 36 of them (3,342 rows) with no variation in ext_t. Placebo:
16,285 declared rows of 2013-2018 in 2,780 towns, 1,828 with the t+3
shock, no negative sum of the five functions; SE of the t+3 term 0.0202
(town clusters) and 0.0239 (state clusters), MDE 0.0567 and 0.0668. One
exploration town (2605459) has months without rain data and gets no
shock; it is not among the declared rows.

## Kill rules and why

Power pre-check (idea 0046): smallest effect worth knowing 10% (0.0953),
judgement stated first (no Brazilian estimate found); MDE of the exact
model on the placebo, binding state clusters, 0.0679 (margin 0.71). The
worker's profile, with the campaign's row rule (16,285 rows; the idea's
check, which also needed a finite share of total spending, had 16,257),
gives 0.0668.

s2 (`on_kill: skip_dependents`):

- **k1** `coverage.rows < 14000` and **k2** `coverage.shocked_rows <
  1500`: the idea's coverage rule, in two parts. Rows, not money: every
  town-year is one row of an unweighted fit. The profile shows 16,649 and
  2,301.
- **k3** `placebo.validity_fail == 1`: the idea's validity rule. A p-value
  rule joined to a size condition (|t+3 term| of at least 0.0477): a valid
  design is stopped at most 5% of the time, less with the size condition.
- **k4** `power.mde > 0.0762`: R-POWER with the wave's 0.8 margin, on the
  same rows and model as the idea's pre-check. Expected to pass.
- **k5** `estimates.finite != true`: the library rule `finite`.

s4 (`on_kill: stop`):

- **k1** `power.mde > 0.0953`: the realised MDE of b, larger of the two
  clusterings; above 0.0953 the run is inconclusive. 2020 and 2021 (the
  pandemic) may make the test years noisier than the placebo years.
- **k2** `contrast.inside_band == 1`: the idea's "against" reading, b's
  95% interval (town clusters, b -/+ 1.959964 SE) inside (-0.0953,
  0.0953). A significant positive b smaller than 10% reads "consistent"
  but still meets k2: the idea asks for a response large enough to
  rebuild, so a small one counts against it.
- **k3** `estimates.finite != true`.

**R-RULES.** Every threshold is the idea's, set on 2026-12-08 before any
2019-2024 spending was contrasted with rain. Two numbers they read were
seen in some form: k4's placebo SE (the idea's pre-check, and this
worker's profile) and k1-k2's treatment-side counts (16,698 town-years and
2,306 shocked in the idea; the declared counts above in the profile).
Those rules are flagged in their text. They are gate rules, not tests of
the claim; the main-run rules (s4 k1, k2) read numbers no one has seen.
The only p-value rule is s2 k3, at most 5% false stops.

## Budget and why

`budget.py` (2026-12-08) suggests 2 tasks, 2 runs and 14 model jobs
(2 tasks x 7, the 90th percentile).

- `max_tasks` 2, `max_explore_runs` 2: the four steps.
- `max_pipeline_runs` 0: no data step; both datasets are built.
- `max_model_jobs` 14: as suggested; two tasks with a fix round each.
- `end_by` 2026-12-29: 21 days, as campaigns 0040 and 0042.

Forks: none. The idea lists no fork, and the planner's brief (2026-12-08)
says none unless it does; its variants are reported lines of s3.

## New data

None. `function_spending_panel` (`data/manifests/build/function_spending_panel.json`,
`town_year.parquet`, exploration-half rows) and `rain_exposure`
(`data/manifests/build/rain_exposure.json`, `rain_monthly.parquet`,
treatment side, not split by half; the scripts restrict it) are in the
bucket. Neither holds a personal identifier.

Campaign 0043 (idea 0045, the ballot) runs at the same time on the same
rain file. It has its own scripts; this campaign's paths are only the four
files above.

## What would change the plan

- **s2 k3 met:** future rain "predicts" past spending; shocked towns
  differ from others, and a shock-year contrast cannot be read as a
  response. The report names it.
- **s2 k4 met:** the placebo SE is far above the pre-check's; the read,
  the join or the row rule differs from the idea's.
- **s4 k1 met:** the test years are too noisy; inconclusive, `parked`.
- **s4 k2 met:** towns do not rebuild from their own budgets in the shock
  year by 10% or more; with campaigns 0035 and 0036 it says rain shocks
  pass through local government without a visible response. A p99 month
  is not always a disaster, so the report should say the null is for the
  satellite shock, not for declared disasters (S2ID, candidate C8).
- **s4 survives with b > 0:** a line for a confirmation-half registration
  (Gabriel's step); the reported share and total lines say whether the
  money came from outside or from other functions.

## Provenance

Decided by the planner under Gabriel's delegation of 2026-12-03 (extended
2026-12-05 and 2026-12-07), brief w-weathercamp of 2026-12-08:

- the idea, its claim, prediction, outcome, shock rule, model, test window
  and the smallest effect worth knowing (0.0953), every kill rule of the
  idea and its threshold (coverage 14,000 and 1,500, validity p 0.05 with
  size 0.0477, the gate power rule 0.0762, the main power rule 0.0953, the
  "against" band 0.0953, `finite`), all as fixed in idea 0046 on
  2026-12-08;
- a gate then a main run; declared secondaries reported only; forks none;
- not post hoc; no build;
- status `active`, set by the planner on 2026-12-08 under Gabriel's
  delegation of 2026-12-07, in a regular slot.

Proposed by the worker (w-weathercamp-0044) within the brief, confirmed by
the planner when it merges this pull request:

- the coverage rule as two fields (k1, k2); the validity and "against"
  rules as 0/1 fields (`placebo.validity_fail`, `contrast.inside_band`);
- the row rule of both steps: declared, population above 0, the five
  function lines known, both shock terms known; a negative sum of the five
  functions set to 0 and counted; the gate reads 2019-2024 function
  columns only as null flags;
- the reading precedence ("consistent" and "opposite" before "against",
  as campaign 0042) and the flags "set after seeing" on k1, k2 and k4 of
  s2;
- the gate-rows check and the figure of s3; `max_model_jobs` 14,
  `end_by` 2026-12-29, `self_repair: false` (no data step),
  `referee_not_applicable_ok: [R5]` (both steps estimate).

Design counts read by the worker on 2026-12-08 from the exploration-half
derived files (`profile.py` in the worker's scratchpad: counts, and the
placebo SEs on 2013-2018 rows; no 2019-2024 amount, no coefficient).

Builds dry-run: none needed (no build).
