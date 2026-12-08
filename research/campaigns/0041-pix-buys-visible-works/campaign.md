---
id: "0041"
title: "Does Pix money buy the works it declares? Town spending on the official functions of visible Pix plans, 2020-2024"
status: active  # set by the planner on 2026-12-08; decided under Gabriel's delegation of 2026-12-07; slot freed by campaign 0036's close-out (#957)
idea: "0041"
owner: gabrielsgaspar
created: 2026-12-08
end_by: 2026-12-29
budget:
  max_tasks: 2
  max_explore_runs: 2
  max_pipeline_runs: 0
  max_model_jobs: 12
referee_not_applicable_ok: [R4, R5]
self_repair: false
datasets: []
steps:
  - id: s1
    kind: task
    type: explore
    draft: drafts/s1.md
    allowed_paths:
      - explore/0041_pixworks_gate.py
      - tests/test_explore_pixworks_gate.py
    after: []
  - id: s2
    kind: explore_run
    script: 0041_pixworks_gate
    after: [s1]
    kill_rules:
      - id: k1
        says: "Coverage (idea 0041 k1, plans): fewer than 1,500 exploration-half towns of the fit rows with an accepted (CIENTE) Pix plan of plan year 2020-2024 that puts value on function 13, 15, 20, 26 or 27"
        field: coverage.visible_towns
        op: "<"
        value: 1500
        confirmed: true
      - id: k2
        says: "Coverage (idea 0041 k1, accounts): fewer than 95% of the exploration-half towns have a reported Siconfi year in 2020-2024"
        field: coverage.reported_share
        op: "<"
        value: 0.95
        confirmed: true
      - id: k3
        says: "Power at the gate (idea 0041 k2): 2.8 x the town-clustered SE of beta_0 + beta_1, from the primary model run on the real fit rows and real treatment with each town's class spending of year t-5 x 1.33 per inhabitant of year t in place of its spending of year t, is above 0.20 (0.8 x 0.25)"
        field: power.mde
        op: ">"
        value: 0.20
        confirmed: true
      - id: k4
        says: "Some gate number (a count, a share, a standard error, an MDE) is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
  - id: s3
    kind: task
    type: explore
    draft: drafts/s3.md
    allowed_paths:
      - explore/0041_pixworks_main.py
      - tests/test_explore_pixworks_main.py
    after: [s2]
  - id: s4
    kind: explore_run
    script: 0041_pixworks_main
    after: [s3]
    kill_rules:
      - id: k1
        says: "Power at the main run (idea 0041 k3): the realised MDE of beta_0 + beta_1, 2.8 x its town-clustered SE on the real outcome, is above 0.25 reais per real; the run is inconclusive and cannot count as a test"
        field: power.mde
        op: ">"
        value: 0.25
        confirmed: true
      - id: k2
        says: "Anticipation (idea 0041 k4): the lead term (Pix of plan year t+1 on spending of year t) is above 0.25 with p below 0.05 (two-sided, town-clustered); spending rises before the money"
        field: lead.fail
        op: "=="
        value: 1
        confirmed: true
      - id: k3
        says: "Against the idea (idea 0041 k5): the 95% upper bound of beta_0 + beta_1 is below 0.42 (the fungibility benchmark 0.17 plus 0.25)"
        field: main.ci_high
        op: "<"
        value: 0.42
        confirmed: true
      - id: k4
        says: "Some primary estimate, standard error, p-value or bound is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
---

# 0041: Does Pix money buy the works it declares?

## Question

A federal deputy sends a Pix transfer (transferência especial, art. 166-A
of the Constitution, EC 105/2019) to a town hall. The town lists, in a
plan of action, the official budget functions the money is for, but the
money enters its general budget. When a town accepts Pix money declared
for visible works (15 Urbanismo and 26 Transporte; 13 Cultura and 27
Desporto e Lazer; 20 Agricultura), does its committed spending on those
functions, in the plan year and the next, rise by much more than the
town's own marginal budget share for them? Idea 0041
(`research/ideas/0041-pix-buys-visible-works.md`) fixes the unit (town x
visible class x year, 2020-2024), the classes, the treatment (accepted
Pix plan value of plan year t per inhabitant, split equally over the
plan's listed functions), the outcome (committed spending on the class's
functions per inhabitant, `function_spending_panel`), the model (current
and lagged treatment, town x class and class x year effects, errors
clustered by town), the primary estimate (beta_0 + beta_1), the
fungibility benchmark (0.17) and the five kill criteria. Exploration half
only (decisions 0001 and 0011). For Paper 1
(`research/papers/budget-power-incumbency.md`, link W3) this is "the
money buys something voters see", moved from votes to the town's own
accounts.

**Not post hoc (R-POSTHOC), as the idea says.** No record has read town
spending of 2020-2024 against Pix money: idea 0028 computed MDEs only,
on 2013-2019 spending and the 2020-2024 population, and was parked on
its own power rule. **The estimand was chosen after seeing idea 0028's
MDEs** (its "Power" section, per class and pooled) and the idea's own
stand-in MDEs, all non-outcome numbers. Idea 0028's planner note says a
pooled revival must be a new idea that says so; idea 0041 is that idea,
and this campaign says so again. The difference from 0028: official
codes only (R-OFFICIAL), the visible classes pooled as the primary
estimand, accepted plans by plan year as the treatment, a cumulative
two-year pass-through. Its results become findings only on the
confirmation half.

**Active:** set by the planner on 2026-12-08 under Gabriel's delegation
of 2026-12-07, in the slot freed by campaign 0036's close-out (#957);
campaigns 0039 and 0040 are the other two active campaigns.

## Already known

Repository: idea 0028 (parked 2026-12-07) asked whether health Pix money
sticks to health, with a shift-share instrument (first-stage F 8.4) and
model classes; it computed MDEs only. Ideas 0013 and 0012 and campaigns
0013-0015 read what allies get, not how towns spend it. Idea 0032
(parked) could not power the money-to-votes link. The candidate file
(`research/papers/idea-candidates-2026-12-08.md`, C1) holds the novelty
check and its sources.

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| Health amendments raise municipal health spending, partial and temporary substitution | explored (health, tied and Pix amendments together) | IPEA (2025), news release and repository entry |
| Amendments for primary care and own primary-care spending | explored (health) | Ulinski et al. (2024), Cadernos de Saúde Pública (abstract) |
| Flypaper of health amendments | partly explored (140 towns, one state) | Souza et al. (2026), Public and Municipal Finance (abstract) |
| Pix and development outcomes | explored at state level, not spending by function | Nascimento and Gadelha (2026), Cadernos de Finanças Públicas |
| Pix money by its official function codes against town spending on those functions | new, as far as found | idea 0041, "Closest work" |

## Read before this runs

- **IPEA (2025)**, municipal study of health amendments, 5,523 towns,
  2015-2024 (news release and repository entry, abstract level; links in
  the candidate file's "Sources"): the anchor of the 0.25 bar. Not asked
  (planner run).
- **Ulinski et al. (2024)**, "Efeitos das emendas parlamentares no
  financiamento municipal da atenção primária à saúde", Cadernos de Saúde
  Pública (abstract). Not asked.
- **Souza et al. (2026)**, "The flypaper effect in the health area",
  Public and Municipal Finance (abstract). Not asked.

## Steps and why

- **s1** (explore task): `explore/0041_pixworks_gate.py`. On the real fit
  rows (town x visible class x year 2020-2024 of towns that reported the
  year), it counts the towns with visible Pix money and the towns with a
  reported year (the idea's k1), and recomputes the idea's power check on
  the stand-in outcome (the idea's k2): each town's class spending of
  year t-5 (2015-2019) x 1.33, per inhabitant of year t, in place of its
  spending of year t, run through the primary model with the real
  treatment; only its town-clustered SE is used. From 2020-2024 it reads
  `reported` and `population` only: no 2020-2024 spending column.
- **s2** (run): dies on k1-k4; s3 and s4 are then skipped.
- **s3** (explore task): `explore/0041_pixworks_main.py`. The idea's
  model on the real outcome: beta_0 + beta_1 with its town-clustered SE,
  the lead model (k4), and the declared secondaries, reported only: each
  visible class alone; the services classes (health; education and social
  assistance); flypaper on total spending; 2020-2022 against 2023-2024;
  towns whose 2020 mayor was in a first term against the rest; the
  same-year model.
- **s4** (run): dies if the realised MDE is above 0.25 (inconclusive),
  if the lead term is above 0.25 with p below 0.05 (anticipation), if the
  95% upper bound is below 0.42 (against the idea), or if a number is not
  finite.

**No new build.** Both inputs are on main (manifests
`data/manifests/build/transferegov_pix_plans.json` and
`data/manifests/build/function_spending_panel.json`); the treatment is
built from the plans inside the two explore scripts, so no build path
and no `data/catalog.yaml` entry is touched. Campaigns 0039 and 0040 list
only their own explore files and `deputy_base_rp9`'s build files; no path
is shared.

Choices set now, before any 2020-2024 spending was read (flagged so the
reviewer sees them):

- **Fit rows F.** Town x class x year, 2020-2024, exploration half, with
  `reported` true and `population` above 0 in year t. The main run drops
  a row whose class spending is null (a function line given twice or a
  value that did not read; the contract's rules) and counts it.
- **Treatment.** Plans with `plan_status` exactly `CIENTE` and
  `recipient` `municipality` (the 2,520 exploration plans `IMPEDIDO` or
  "Impedido por Rejeição do Plano de Trabalho" are left out). A plan's
  `value` is split equally over its `functions`; a class takes the share
  of its functions (a plan listing 15, 26 and 10 gives two thirds to
  obras). A plan with no function gives nothing. Summed by town, class and
  `plan_year`, divided by the `population` of that year: nominal reais
  per inhabitant, like the outcome. X of 2019 is 0 (no plan of 2019
  exists); the lag of 2020 is that 0. The lead of year t uses plan year
  t+1 and the population of t+1.
- **The stand-in (gate only).** The class spending of year t-5 times 1.33
  (IPCA 2020-2024), divided by the population of year t, on the rows of F
  whose town reported year t-5. This is the idea's recipe; the
  designer's profile below reproduces its SE (0.0587) to four digits. The
  idea's table says 41,274 rows: that count needs a reported year t-5
  but not a reported year t; the gate keeps the rows the main model fits
  (F) and so has 41,208.
- **Secondaries' data.** The first-term split reads
  `mayor_incumbency_panel` `panel_2020.parquet` (`cd_ibge`, `win`,
  `finalist_eligible`) only: a town whose 2020 winner is eligible had a
  first-term mayor in 2021-2024 (the idea's "first-term mayor in 2024").
- **Fungibility benchmark.** Fixed at 0.17 by the idea (pre-period
  2013-2019 only) and used only as the constant 0.42 in s4 k3. The gate
  recomputes it from 2013-2019 for the record; no rule reads the
  recomputed number.

Declared in the idea, not run: the town's own capital spending as a
check on endogenous timing (`function_spending_panel` has no capital
split by function; set before any 2020-2024 spending was read).

## Kill rules and why

Power (idea 0041, "Power (R-POWER)"): smallest effect worth knowing,
**0.25 reais of extra spending on the declared functions per real
declared, above the fungibility benchmark** (idea 0028's smaller gap,
anchored on IPEA 2025). MDE at 80% power, 5% two-sided (2.8 x SE,
decision 0007), from the design's own town-clustered SE on the stand-in
outcome: 0.165, against a gate bar of 0.8 x 0.25 = 0.20. No 1.75 factor:
the SE is the design's own, on the units and years the main model fits,
with each town's serial correlation kept (campaign 0038's base-rate gap
cannot recur: the bar is in reais per real, not a share of a base rate).

Profile before filing (note N018; 2026-12-08, run by the designer on the
exploration-half files `transferegov_pix_plans/e2293b1644f307e1` and
`function_spending_panel/9713e1be8d3666b3`, SHA-256 checked against the
manifests; treatment side and pre-period only: plan year, status, value,
functions; `reported` and `population` of 2019-2024; function and total
columns of 2013-2019 only. No 2020-2024 spending column was read):

- Exploration towns 2,783; with a reported year in 2020-2024: **2,781
  (share 0.9993)**; reported by year 2,776, 2,778, 2,775, 2,776, 2,773.
- Exploration plans 28,876: 26,356 `CIENTE`, 2,276 `IMPEDIDO`, 244
  "Impedido por Rejeição do Plano de Trabalho". **Towns with visible
  accepted Pix money in 2020-2024: 2,603** (by plan year 560, 1,277,
  1,751, 1,909, 2,030).
- Rows of F: 41,634 (2,781 towns); population null or 0 in none. Share
  of town-years with Pix of the class: obras 0.459, eventos 0.177,
  maquinas 0.154; mean reais per inhabitant 28.5, 5.4, 6.7.
- **Power (k3):** stand-in rows 41,208 (2,780 towns; 41,199 after
  singletons), SE of beta_0 + beta_1 0.0587, **MDE 0.1645 against the
  bar of 0.20**; same-year SE 0.0421; lead SE 0.0294 on 32,916 rows.
  The stand-in divided by the population of t-5 instead gives SE 0.0648
  and MDE 0.1815, still below the bar.
- Benchmark recomputed (2013-2019, 19,026 town-years, town and year
  effects): obras 0.2236, eventos 0.0296, maquinas 0.0395, as the idea.

The rules:

- **s2 k1** `coverage.visible_towns < 1500` and **s2 k2**
  `coverage.reported_share < 0.95`: the idea's k1, its two bars, counted
  on the fit rows.
- **s2 k3** `power.mde > 0.20`: the idea's k2 on the real rows (0.8 x
  0.25).
- **s2 k4**, **s4 k4**: the library rule `finite`. At the gate it also
  guards k3, which writes 99 for an undefined MDE.
- **s4 k1** `power.mde > 0.25`: the idea's k3, realised.
- **s4 k2** `lead.fail == 1`: the idea's k4. The script writes 1 when the
  lead coefficient is above 0.25 and its two-sided p-value is below 0.05.
  Under a valid design it stops at most 2.5% of the time, and far less
  with the size bar: at the profile's lead SE (0.0294), 0.25 is about 8.5
  SEs.
- **s4 k3** `main.ci_high < 0.42`: the idea's k5, the 95% upper bound of
  beta_0 + beta_1 below the benchmark 0.17 plus 0.25.

**R-RULES.** Every rule, threshold and measure choice above was set
before any number it reads was computed on the real outcome: the idea's
kill criteria on 2026-12-08, before any 2020-2024 spending was read by
anyone; the fit rows, the plan rule, the value split, the stand-in rows
and the secondaries' data here, on 2026-12-08, with no 2020-2024 spending
read by the designer. Read before filing, all non-outcome: idea 0028's
MDEs and the idea's stand-in MDEs (which the estimand was chosen after,
see "Question"), the treatment-side profile and the pre-period benchmark
above. The gate's k3 recomputes a design number the idea had already
computed (0.165); its bar (0.8 x 0.25) is the planner's margin rule of
2026-12-08 applied to the idea's 0.25, not chosen from that number. No
p-value rule stands alone: k2's p-value comes with a size bar.

**Overlap with campaigns 0039 and 0040.** Both read `deputy_base_panel`
(0040 also `mayor_incumbency_panel`); this campaign reads Pix plans and
town accounts, and `mayor_incumbency_panel` only for a reported split.
No campaign's scripts read another's run records, and no rules can
change after another runs.

## Budget and why

Sized from campaign 0040, the same shape (gate task, gate run, main
task, main run).

- `max_tasks` 2, `max_explore_runs` 2, `max_pipeline_runs` 0: the four
  steps.
- `max_model_jobs` 12: 5 for each explore task (plan, build, review, a
  fix round), 2 spare.
- `end_by` 2026-12-29: 21 days.
- `self_repair: false`: there is no pipeline step.

Forks: none (planner's brief, 2026-12-08). The idea lists no variants;
its declared secondaries are reported in s3 instead.

## New data

None. Both inputs are built and on main; the treatment is built inside
the explore scripts. No identifier is read: `transferegov_pix_plans`
holds the CNPJs of public bodies only (not read here), and
`mayor_incumbency_panel` holds no CPF or título.

## What would change the plan

- **s2 k1 or k2 met:** a join or a filter failed (the profile has 2,603
  towns and a share of 0.9993); fix the script.
- **s2 k3 met:** the stand-in's SE is far above the profile's 0.0587;
  read the script's rows before anything else. The design cannot be
  rescued on this half; the idea goes to `parked`.
- **s4 k1 met (inconclusive):** the real outcome is noisier than the
  stand-in by more than about 1.5 times. Pooling classes further (all
  mapped classes, idea 0028's 0.10) would be a new idea that says so.
- **s4 k2 met (anticipation):** spending on the class rises the year
  before the money: towns ask for Pix for works they already fund. The
  pass-through is not read as Pix money; the idea goes to `parked`.
- **s4 k3 met (against the idea):** the declared function does not bind
  the town's spending by a quarter of a real above its own marginal
  share: the money is fungible across functions. Paper 1's W3 link then
  reads "the money does not buy what it says"; the idea goes to `dead`.
- **Large pass-through.** Read the lead, the per-class rows and the
  period split before any claim: a pass-through near 1 in obras alone
  with eventos near 0 says booking, not visibility, drives it.

## Provenance

Decided by the planner under Gabriel's delegation of 2026-12-03, extended
2026-12-05 and 2026-12-07 (brief w-pixworks, 2026-12-08):

- the claim, prediction, unit, classes, treatment, outcome, model,
  clustering, the 0.25 bar, the 0.8 margin, the benchmark 0.17 and the
  five kill criteria (k1-k5), all as fixed in idea 0041 on 2026-12-08;
- a gate step (k1 coverage and k2 power with margin on the real fit
  rows, finite) then the main run (k3 realised MDE, k4 anticipation lead,
  k5 against the idea, finite); thresholds exactly as in the idea;
  declared secondaries reported only;
- not post hoc on outcomes, with the estimand chosen after seeing idea
  0028's MDEs, said in "Question" and "R-RULES" as the idea says it; no
  new build (the treatment built inside the explore scripts); forks:
  none;
- status `active`, set by the planner on 2026-12-08 under Gabriel's
  delegation of 2026-12-07, in the slot freed by campaign 0036's
  close-out (#957).

Suggested by the designer (w-pixworks), within the brief:

- the treatment-side and pre-period profile before filing (above);
- the fit rows F (reported in year t, population above 0) at both steps,
  and the gate's stand-in on F's rows with a reported year t-5; the
  stand-in per inhabitant of year t (the recipe that reproduces the
  idea's SE);
- `plan_status` exactly `CIENTE`, `recipient` `municipality`, the
  equal split of a plan's value over its functions, X of 2019 = 0;
- the k1 town count on the fit rows (towns of F with X above 0 in some
  row), the reported share over the exploration towns of the panel;
- `lead.fail` as an integer field, the shape of campaign 0040's
  `placebo.fail`; the first-term split from `mayor_incumbency_panel`
  `panel_2020.parquet`;
- `referee_not_applicable_ok: [R4, R5]` (the gate estimates nothing on
  the outcome, note N026), the budget and `end_by` 21 days.

Builds dry-run: none needed (no pipeline step).
