---
id: "0040"
title: "Money for mayors who can run: do federal deputies pay their base towns more in the municipal election year when the mayor is eligible for re-election?"
status: active  # set by the planner on 2026-12-08; decided under Gabriel's delegation of 2026-12-07; slot freed by campaign 0038's close-out (#944)
idea: "0042"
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
      - explore/0042_mayor_gate.py
      - tests/test_explore_mayor_gate.py
    after: []
  - id: s2
    kind: explore_run
    script: 0042_mayor_gate
    after: [s1]
    kill_rules:
      - id: k1
        says: "Coverage (idea 0042 k1, rows): fewer than 5,000 exploration-half linked base pair-years in 2020 or 2024 with an eligible (first-term) mayor, on the fit rows"
        field: coverage.d_pair_years
        op: "<"
        value: 5000
        confirmed: true
      - id: k2
        says: "Coverage (idea 0042 k1, towns): fewer than 800 exploration-half towns among those pair-years"
        field: coverage.d_towns
        op: "<"
        value: 800
        confirmed: true
      - id: k3
        says: "Power at the gate (idea 0042 k2): 2.8 x SD / sqrt(N x V) x 1.75 is above 0.8 x 25% of the base rate, with N the fit rows (linked pair-years 2017-2024 with a known mayor eligibility), V the residual variance of D on pair x mayor-term and deputy-year effects, and the base rate and residual SD of any payment on the same rows and effects with no D"
        field: power.mde_share
        op: ">"
        value: 0.20
        confirmed: true
      - id: k4
        says: "Some gate number (a count, a moment, an MDE, an R²) is not a finite number"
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
      - explore/0042_mayor_main.py
      - tests/test_explore_mayor_main.py
    after: [s2]
  - id: s4
    kind: explore_run
    script: 0042_mayor_main
    after: [s3]
    kill_rules:
      - id: k1
        says: "Power at the main run (idea 0042 k3): the realised MDE of the D term, 2.8 x the larger of its deputy-clustered and town-clustered SEs, is above 25% of the base rate on the fit rows; the run is inconclusive and cannot count as a test"
        field: power.mde_share
        op: ">"
        value: 0.25
        confirmed: true
      - id: k2
        says: "Placebo (idea 0042 k4, one-sided, amended 2026-12-08): the eligible x first-year-of-term term (2017, 2021), fitted in the same model, is at least +25% of the base rate (the sign of the claim) with p below 0.05; a negative placebo term is reported, not a kill"
        field: placebo.fail
        op: "=="
        value: 1
        confirmed: true
      - id: k3
        says: "Against the idea (idea 0042 k5): the 95% upper bound of the D term is below 25% of the base rate"
        field: main.ci_high_share
        op: "<"
        value: 0.25
        confirmed: true
      - id: k4
        says: "Some primary estimate, standard error, p-value or share is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
---

# 0040: Money for mayors who can run

## Question

A federal deputy decides which of her base towns get her fixed yearly
quota of individual amendments. In the municipal election years (2020 and
2024), does she pay base towns whose mayor can run again (first term)
more often than base towns whose mayor is term-limited, against the same
pair in the other years of that mayor's term and the same deputy's other
base towns that year? If she expects the incumbent mayor to get the
credit for the money, and wants that mayor (a broker for her own race two
years later) to win, she should. Idea 0042
(`research/ideas/0042-money-for-mayors-who-can-run.md`) fixes the unit
(deputy x base town x year, 2017-2024, linked authors), the base rule (at
least 5% of the town's federal-deputy valid votes), the treatment (D =
eligible mayor x municipal election year), the outcome (any individual
amendment payment by the deputy to the town in the year, `paid_now_any`),
the model (pair x mayor-term and deputy-year effects, a placebo term for
the first year of the term, errors clustered by deputy and by town) and
the five kill criteria. Exploration half only (decisions 0001 and 0011).

**Not post hoc (R-POSTHOC).** No record compares deputies' payments by
the mayor's eligibility or by municipal election year (idea 0042, "When
and why this idea was formed"). Campaign 0038 used `paid_now_any` as a
treatment for speeches, and campaign 0039 uses it as a control; neither
splits it by the mayor's eligibility. The idea's base rate (0.1966) and
residual spread (0.2063) of `paid_now_any` on the fit rows are moments
with no contrast.

**Active:** set by the planner on 2026-12-08 under Gabriel's delegation
of 2026-12-07, in the slot freed by campaign 0038's close-out (#944);
campaigns 0036 and 0039 are the other two active campaigns.

## Already known

Repository: ideas 0010-0013 read amendment money against mayoral races
and the mayor's party; idea 0039 (campaign 0038) read the deputy's own
payments against her speeches; ideas 0035 and 0040 (campaigns 0036 and
0039) use the same panel. None splits payments by the mayor's
eligibility. The candidate file
(`research/papers/idea-candidates-2026-12-08.md`, C2) holds the novelty
check and its sources.

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| First-term mayors' budgets and grants in election years | explored (mayors' side) | Klein and Sakurai (2015), EJPE (abstract); Klein (2012), FGV (abstract) |
| Discretionary transfers favour aligned mayors before elections | explored (the president's side) | Brollo and Nannicini (2012), APSR |
| Amendments proposed and paid to co-partisan mayors' towns | partly explored, no timing by eligibility | Baião and Couto (2017), Opinião Pública (abstract) |
| Mayors as brokers for deputies | explored | Novaes (2017), AJPS (abstract) |
| Deputies' own payments to base towns by the mayor's eligibility, within deputy and year | new, as far as found | idea 0042, "Closest work" |

## Read before this runs

- **Klein and Sakurai (2015)**, "Term limits and political budget cycles
  at the local level", European Journal of Political Economy (abstract
  read): the closest work, on the mayors' side. Not asked (planner run).
- **Brollo and Nannicini (2012)**, "Tying Your Enemy's Hands in Close
  Races", APSR 106(4): the executive's side. Not asked.
- **Baião and Couto (2017)**, "A eficácia do pork barrel", Opinião
  Pública 23(3) (abstract read). Not asked.

## Steps and why

- **s1** (explore task): `explore/0042_mayor_gate.py`. On the real fit
  rows (linked pair-years 2017-2024 of `deputy_base_panel`, joined to
  the winner of the town's mayor term in `mayor_incumbency_panel`, with
  a known eligibility), it counts the treated pair-years and towns (the
  idea's k1) and recomputes the idea's power check with the 1.75 factor
  and the 0.8 margin (the idea's k2). It reads `paid_now_any` only for
  its mean and residual spread on all fit rows, as the idea's k2 names
  them; it compares no payment by eligibility or year.
- **s2** (run): dies on k1-k4; s3 and s4 are then skipped.
- **s3** (explore task): `explore/0042_mayor_main.py`. The idea's model:
  `paid_now_any` on D and the placebo term, pair x mayor-term and
  deputy-year effects, clustered by deputy and, separately, by town.
  Reported only (the idea's declared secondaries): the 2020 and 2024
  elections apart; Pix in the year against tied payments (2017-2022);
  reais per inhabitant; the general-election years 2018 and 2022.
- **s4** (run): dies if the realised MDE is above 25% of the base rate
  (inconclusive), if the placebo term is at least +25% of the base rate
  with p below 0.05 (one-sided), if the 95% upper bound is below 25% of the base
  rate (against the idea), or if a number is not finite.

**No new build.** Both panels are on main (manifests
`data/manifests/build/deputy_base_panel.json` and
`data/manifests/build/mayor_incumbency_panel.json`). The join of the
mayor's eligibility onto the pairs is done inside the two explore
scripts, so no build path and no `data/catalog.yaml` entry is touched
(campaigns 0036 and 0039 are active and list `data/catalog.yaml` and
`deputy_base_panel`'s code).

Choices set now, before any outcome (flagged so the reviewer sees them):

- **The pair.** A pair is a `deputy_base_panel` pair, keyed by its base
  election `t0` (2014, 2018 or 2022), as the idea's power numbers use it.
  Its rows in 2017-2024 fall in four two-year cells of pair x mayor term:
  2014 bases in 2017-2018, 2018 bases in 2019-2020 and 2021-2022, 2022
  bases in 2023-2024 (step-0 profile: 34,389 cells, every one of two
  rows). So D compares 2020 with 2019 and 2024 with 2023, and the placebo
  compares 2017 with 2018 and 2021 with 2022.
- **The placebo's reference year.** Because each cell holds two years,
  the placebo term (first year of the term) is read against the
  general-election year in its cell (2018 or 2022), the deputy's own
  race. A placebo term then also carries any tilt of money toward
  eligible mayors in the deputy's own election year, with a negative
  sign: the claim's broker logic predicts more money to eligible mayors
  in that year. So k4 is one-sided (idea 0042, amended 2026-12-08 by the
  planner before any payment was compared by eligibility or year): only a
  placebo term of at least +25% of the base rate with p below 0.05 kills;
  a negative one is reported. s3 reports the `general_election` model, with
  (deputy, town) x mayor-term cells, where pairs that are a base in two
  consecutive terms have four-year cells and the general-election term
  is identified beside the placebo (24,040 rows in four-year cells), so
  a reader can tell the two apart.
- **The mayor.** The winner of the 2016 election holds 2017-2020 and the
  winner of 2020 holds 2021-2024 (`win` in `mayor_incumbency_panel`), as
  the idea says; a mayor removed during the term is not followed (towns
  with a supplementary election keep the regular winner). Towns with no
  race row (one candidate, or finalists without a party or of one party)
  have no known eligibility and leave the fit rows.
- **Base rate.** The mean of `paid_now_any` over the fit rows, the same
  number at the gate (`outcome.base`) and at the main run (`main.base`),
  so campaign 0038's gap between a gate base rate and a realised one
  cannot recur.
- **Pix in the year.** The idea reads it from the previous row's
  `pix_next`. A 2023 row has no earlier row in its term, so the
  Pix-against-tied rows are 2017-2022, with Pix set to 0 before 2020
  (special transfers were first paid in 2020): the 2020 election only.

Declared in the idea, not run (set before any outcome was read):

- **Co-partisan mayors: declared in the idea, not run: the deputy's party
  is not in `deputy_base_panel`; set before any outcome was read.**

## Kill rules and why

Power (idea 0042, "Power (R-POWER)"): smallest effect worth knowing,
**25% of the base rate** of any payment (campaign 0036's money
yardstick for idea 0035). MDE at 80% power, 5% two-sided (2.8 x SE,
decision 0007), from the treatment's residual variance and the payment's
base rate and residual spread with no treatment term: 0.0147, and 0.0258
with campaign 0038's realised-to-projected factor 1.75, against a gate
bar of 0.8 x 0.25 x 0.1966 = 0.0393.

Profile before filing (note N018; 2026-12-08, run by the designer on the
exploration-half files `deputy_base_panel/faff4c7370835611` and
`mayor_incumbency_panel/ca9d009aa3ce9e02`, SHA-256 checked against the
manifests; treatment side only: pair keys, years, `author_linked`, and
the winners' `win`, `finalist_eligible` and `population_e`; no payment
column and no `amend_after_*` column read):

- Linked pair-years 2017-2024: 71,544. Without a winner row for their
  town and term: 2,766. Winners with a null eligibility: 0 (2,670
  winners in 2016, 2,684 in 2020; share eligible 0.773 and 0.636).
- **Fit rows: 68,778** (2,774 towns, 933 deputies), the idea's N. Share
  eligible 0.712; D share s 0.1694.
- **k1 and k2 (coverage): 11,652 pair-years with D = 1** (2020: 6,513 in
  2,023 towns; 2024: 5,139 in 1,661 towns), **in 2,686 towns**. Bars
  5,000 and 800.
- **k3 (power):** V = 0.02241 (R² of D on the two effects 0.8407); with
  the idea's base rate 0.1966 and residual SD 0.2063 (not recomputed
  here), MDE 0.0147, inflated 0.0258, **0.131 of the base rate against
  the bar of 0.20**. With the placebo term also held, V is the same
  (D and P never vary in the same two-year cell). Deputy clusters 933,
  town clusters 2,774.

The rules:

- **s2 k1** `coverage.d_pair_years < 5000` and **s2 k2**
  `coverage.d_towns < 800`: the idea's k1, its two bars, counted on the
  fit rows.
- **s2 k3** `power.mde_share > 0.20`: the idea's k2 on the real rows,
  as a share of the base rate (0.8 x 25% = 0.20; the idea's "MDE above
  0.0393" with its base 0.1966). The base rate and residual SD are the
  gate's own, on the fit rows.
- **s2 k4**, **s4 k4**: the library rule `finite`. At the gate it also
  guards k3, which writes 99 for an undefined MDE.
- **s4 k1** `power.mde_share > 0.25`: the idea's k3, the library rule
  `power_mde_share`, realised: 2.8 x the larger of the deputy-clustered
  and town-clustered SEs over the base rate on the fit rows.
- **s4 k2** `placebo.fail == 1`: the idea's k4. The script writes 1 when
  the placebo term is at least +25% of the base rate (the sign of the
  claim) and its two-sided p-value (from the larger SE) is below 0.05.
  Under a valid design it stops at most 2.5% of the time, and far less
  with the size bar: at the projected SE, 25% of the base rate is about
  five SEs. One-sided because its reference year is the general-election
  year (above); amended in the idea on 2026-12-08 by the planner, before
  any payment was compared by eligibility or year.
- **s4 k3** `main.ci_high_share < 0.25`: the idea's k5, the 95% upper
  bound of the D term (larger SE) over the base rate.

**R-RULES.** Every rule, threshold and measure choice above was set
before any number it reads was computed: the idea's kill criteria on
2026-12-08, before any payment was compared by eligibility or election
year; the pair, the cells, the mayor rule, the base-rate definition, the
two clusterings, the reported rows and the Pix rule here, on 2026-12-08,
with no payment read by the designer. Read before filing: the idea's
moments of `paid_now_any` (base rate and residual SD on all fit rows, no
contrast) and the treatment-side profile above. No p-value rule stands
alone: k4's p-value comes with a size bar.

**Overlap with campaigns 0036 and 0039.** All three read
`deputy_base_panel`. 0036 reads `mention`, payments and votes against
rain; 0039 reads `mention`
against RP9 with `paid_now_any` as a control. This campaign reads
`paid_now_any` as the outcome against the mayor's eligibility. No
campaign's scripts read another's run records, and no rules can change
after another runs. A reader should not pool them as independent
evidence: they share the payment column and its base rate.

## Budget and why

Sized from campaign 0038, the same shape (gate task, gate run, main
task, main run).

- `max_tasks` 2, `max_explore_runs` 2, `max_pipeline_runs` 0: the four
  steps.
- `max_model_jobs` 12: 5 for each explore task (plan, build, review, a
  fix round), 2 spare. 0038 used 6.
- `end_by` 2026-12-29: 21 days.
- `self_repair: false`: there is no pipeline step.

Forks: none (planner's brief, 2026-12-08). The idea lists no variants;
the 2020-against-2024 split, Pix against tied payments, reais per
inhabitant and the general-election model are reported in s3 instead.

## New data

None. Both panels are built and on main; the eligibility join is done
inside the explore scripts. No identifier is read: `mayor_incumbency_panel`
holds no CPF or título (they never leave its build's memory), and
`deputy_base_panel` holds the Câmara's numeric deputy id of public
officials only.

## What would change the plan

- **s2 k1 or k2 met:** a join failed (the profile has 11,652 pair-years
  in 2,686 towns); fix the script.
- **s2 k3 met:** the payment's residual spread on the fit rows is wider
  than the idea's 0.2063, or its base rate lower than 0.1966. The design
  cannot be rescued by more rows on this half; the idea goes to
  `parked`.
- **s4 k1 met (inconclusive):** the realised SE is more than about 1.9
  times the projection (the inflated gate share is 0.131 against 0.25).
  Pooling the 2012 mayors (the 2015-2016 rows, with `panel_2012`) adds one
  election; it would need its own power check.
- **s4 k2 met (placebo):** eligible mayors' towns get more in the first
  year of the term than in the general-election year: eligibility moves
  money outside elections, and the election-year term is not read as
  electoral. Read the `general_election` row beside it; redesign with
  longer cells, as a new campaign.
- **A large negative placebo term (no kill):** deputies tilt money to
  eligible mayors in their own election year too; the
  `general_election` row shows how much. The D term is then a
  municipal-election effect over a general-election one, not over a
  quiet year.
- **s4 k3 met (against the idea):** deputies do not tilt election-year
  money toward mayors who can run; the credit for amendments, if any,
  does not shape where deputies send money in the mayor's race. The idea
  goes to `dead` or `parked`.
- **Large D term, demand side.** A first-term mayor may ask for more in
  the election year (Klein 2012); the design cannot say whose initiative
  the money is. A positive result needs the Pix-against-tied row and a
  demand test (plans filed by the town) before any claim about deputies'
  intent.

## Provenance

Decided by the planner under Gabriel's delegation of 2026-12-03, extended
2026-12-05 and 2026-12-07 (brief w-mayorcamp, 2026-12-08):

- the claim, prediction, unit, base rule, treatment, outcome, model,
  clustering, the 25% bar, the 0.8 margin, the 1.75 factor and the five
  kill criteria (k1-k5), all as fixed in idea 0042 on 2026-12-08;
- a gate step (k1 coverage and k2 power with margin on the real fit
  rows, finite) then the main run (k3 realised MDE, k4 placebo, k5
  against the idea, finite); thresholds exactly as in the idea;
  declared secondaries reported only;
- not post hoc; no new build (the eligibility join inside the explore
  scripts); forks: none;
- status `active`, set by the planner on 2026-12-08 under Gabriel's
  delegation of 2026-12-07, in the slot freed by campaign 0038's
  close-out (#944).

Decided by the planner on 2026-12-08 under Gabriel's delegation of
2026-12-07 (message on PR #948), before any payment was compared by
eligibility or year:

- k4 one-sided: a kill only if the placebo term is at least +25% of the
  base rate with p below 0.05; a negative placebo term is reported, not a
  kill, with the `general_election` four-year-cell model beside it.
  Written as a dated amendment in idea 0042's kill criteria and "When and
  why"; reason: two-year pair x mayor-term cells make the placebo year's
  reference the deputy's general-election year.

Suggested by the designer (w-mayorcamp), within the brief:

- the treatment-side profile before filing (above);
- the pair keyed by `t0` (the idea's power recipe), the two-year cells
  and the note on the placebo's reference year, with the
  `general_election` model as a reported row;
- the base rate on the fit rows at both steps; the mayor rule (the
  regular winner holds the whole term); the Pix rows 2017-2022 with Pix
  0 before 2020; reais per inhabitant from the winner row's
  `population_e`;
- `placebo.fail` as an integer field, the shape of campaigns 0013-0016;
- `referee_not_applicable_ok: [R4, R5]` (the gate estimates nothing,
  note N026), the budget and `end_by` 21 days.

Builds dry-run: none needed (no pipeline step).
