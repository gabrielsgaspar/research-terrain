---
id: "0047"
title: "When the money lands: is the unmonitored real spent through procurement waivers? Town-month commitments by procurement mode after Pix payments, 2020-2025"
status: active  # set by the planner on 2026-12-19; decided under Gabriel's delegation of 2026-12-03 (extended 2026-12-05 and 2026-12-07); campaign 0046 is the only other active campaign
idea: "0049"
owner: gabrielsgaspar
created: 2026-12-19
end_by: 2027-01-09
budget:
  max_tasks: 4
  max_explore_runs: 2
  max_pipeline_runs: 2
  max_model_jobs: 34
referee_not_applicable_ok: [R4, R5]
self_repair: true
datasets:
  - name: mides_mode_monthly
    source: "World Bank MiDES municipal commitments via Base dos Dados (basedosdados.world_wb_mides.empenho); counted and summed per municipality, month and procurement-mode label in BigQuery"
    licence: "Base dos Dados lists no licence for the table; MiDES is published by the World Bank; only counts and sums are stored"
    max_size_gb: 1
    identifiers: none
  - name: pix_landing_panel
    source: "built from mides_mode_monthly, cgu_amendments, municipalities, ibge_population_annual and the two exploration lists; exploration half only"
    licence: "as its sources: CGU open data, IBGE, and MiDES (World Bank) via Base dos Dados; only counts and estimates are published"
    max_size_gb: 0.5
    identifiers: none
steps:
  # The new source first (note N003): one BigQuery aggregate, dry run inside the run
  - id: s1
    kind: task
    type: build
    draft: drafts/s1.md
    allowed_paths:
      - data/catalog.yaml
      - data/contracts/mides_mode_monthly.md
      - src/terrain/mides_modes.py
      - pipeline/acquire/mides_mode_monthly.py
      - tests/test_acquire_mides_modes.py
    after: []
  - id: s2
    kind: pipeline_run
    stage: acquire
    target: mides_mode_monthly
    dataset: mides_mode_monthly
    after: [s1]
  # The panel the explore runs read (explore runs see data/derived/ only); written while s2 runs
  - id: s3
    kind: task
    type: build
    draft: drafts/s3.md
    allowed_paths:
      - data/catalog.yaml
      - data/contracts/pix_landing_panel.md
      - src/terrain/builds/pix_landing_panel.py
      - pipeline/build/pix_landing_panel.py
      - tests/test_build_pix_landing_panel.py
    after: [s1]
  - id: s4
    kind: pipeline_run
    stage: build
    target: pix_landing_panel
    dataset: pix_landing_panel
    after: [s2, s3]
  # Gate: label coverage, Pix towns and placebo power; reads no town's commitment values of 2020 or later
  - id: s5
    kind: task
    type: explore
    draft: drafts/s5.md
    allowed_paths:
      - explore/0049_landing_gate.py
      - tests/test_explore_landing_gate.py
    after: [s3]
  - id: s6
    kind: explore_run
    script: 0049_landing_gate
    after: [s4, s5]
    kill_rules:
      - id: k1
        says: "Label coverage (idea 0049): fewer than 4 states are kept, where a state is kept if in every year 2019-2025 in which its exploration-half towns report, at least 10% of their commitment value has class waiver or competitive and at least 1% has class waiver"
        field: coverage.states_kept
        op: "<"
        value: 4
        confirmed: true
      - id: k2
        says: "Treatment coverage (idea 0049): fewer than 600 exploration-half towns of the kept states have a month with a Pix payment among their reporting months of 2020-2025"
        field: coverage.towns_pix
        op: "<"
        value: 600
        confirmed: true
      - id: k3
        says: "Power at the gate (idea 0049, R-POWER): 2.8 x the town-clustered SE of D, from the planned model fitted with each town-month's excess waiver spending of 60 months earlier (2015-2019) and the real Pix and tied payments of 2020-2024, times 1.33 to bring it to 2020-2024 prices (IPCA), is above 0.08 reais per real (0.8 x 0.10)"
        field: power.mde
        op: ">"
        value: 0.08
        confirmed: true
      - id: k4
        says: "Some gate number (a count, a standard error, an MDE) is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
  # Main run: D with its reading by code; no kill rule on the realised MDE (R-READ)
  - id: s7
    kind: task
    type: explore
    draft: drafts/s7.md
    allowed_paths:
      - explore/0049_landing_main.py
      - tests/test_explore_landing_main.py
    after: [s6]
  - id: s8
    kind: explore_run
    script: 0049_landing_main
    after: [s7]
    kill_rules:
      - id: k1
        says: "Anticipation (idea 0049): the sum of the three lead terms of Pix (the three months before the money lands) is above 0.10 in absolute value with p below 0.05 (two-sided, town clusters); the timing of payments is not as good as random"
        field: lead.fail
        op: "=="
        value: 1
        confirmed: true
      - id: k2
        says: "Some primary estimate, standard error, p-value or bound is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
---

# 0047: When the money lands

## Question

What does removing oversight from a transfer do (Gabriel's question for
the planner run of 2026-12-19, issue #1034)? Pix amendments (transferências
especiais, EC 105/2019, in force 1 January 2020) reach the town hall's
account with no project and no agreement; tied transfers need one. This
campaign asks the procurement question of idea 0049
(`research/ideas/0049-when-pix-lands.md`): in the months after a Pix
payment lands, is the extra spending committed through waivers of tender
(dispensa, inexigibilidade) rather than competitive tenders, more than the
town's own usual mix?

The idea fixes the design. Unit: town x month, exploration half, nine
MiDES states, 2019-01 to 2025-12, the months in which the town reports
commitments. Treatment: Pix reais paid to the town government in the
month, per inhabitant; tied individual-amendment reais beside it. Outcome:
y* = (1 - omega) W - omega C, the waiver commitments in excess of the
town's 2015-2019 mix omega. Model: y* on twelve terms of each kind of
money (three months before to eight months after), town effects and state
x month effects, errors clustered by town. Primary estimate: D, the sum of
the nine Pix terms from the payment month on, in reais of excess waiver
spending per real of Pix. Smallest effect worth knowing: 0.10.

**Not post hoc for the primary (R-POSTHOC).** No record reads procurement
mode against Pix (idea 0049, "Not post hoc for the primary"). Campaign
0041 read annual town spending against Pix plans (1.348, lead 0.2004,
flypaper 3.644), so the total-commitment line among this campaign's
reported lines is post hoc, and the lead rule (s8 k1) was written knowing
that lead.

**Active:** set by the planner on 2026-12-19 under Gabriel's delegation of
2026-12-03 (extended 2026-12-05 and 2026-12-07). Campaign 0046 (idea 0047)
is the only other active campaign; the two share no path.

## Already known

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| Town spending by function after Pix plans | explored, underpowered | campaign 0041 (`research/campaigns/0041-pix-buys-visible-works/report.md`) |
| Who gets Pix | explored | ideas 0012, 0013, 0038, 0043 |
| MiDES as a town-month source, its coverage by state and year | explored | idea 0034, `data/manifests/acquire/mides_commitment_counts.json` |
| The MiDES procurement-mode label | new: read only to flag show rows | `data/contracts/mides_shows.md` |
| Procurement mode around the arrival of Pix money | new, as far as found | idea 0049, "Closest work" (planner's search of 2026-12-19) |
| Audit risk and procurement irregularities, the instrument fixed | explored (web, unverified) | Zamboni and Litschig (2018) |

## Read before this runs

The citations come from the planner's search digest of 2026-12-19 and are
unverified. Not asked (planner run).

- **Zamboni and Litschig (2018)**, "Audit risk and rent extraction:
  evidence from a randomized evaluation in Brazil", Journal of Development
  Economics: the closest paper and the anchor of the 0.10 bar (the number
  is to verify from the paper before any write-up).
- **Bandiera, Best, Khan and Prat (2021)**, Quarterly Journal of
  Economics, and **Coviello, Guglielmo and Spagnolo (2018)**, Management
  Science: discretion in procurement can help or hurt.
- **Dahis et al. (2023)**, MiDES, World Bank Policy Research Working Paper
  10598: the data.

## Steps and why

- **s1** (build task): the acquire `mides_mode_monthly`. A catalog entry,
  a contract, a small module that dry-runs both queries, checks the row
  count, cleans the label and writes the aggregate, the thin pipeline
  script and a test. The new source comes first (note N003).
- **s2** (pipeline run): the acquire, from a GitHub runner. A runner has
  reached this table before
  (`data/manifests/acquire/mides_commitment_counts.json`).
- **s3** (build task): the build `pix_landing_panel`, written while s2
  runs. Explore runs read only `data/derived/`, so the MiDES aggregate
  must pass through a build that keeps exploration-half towns. The same
  build makes the payments per town and month from `cgu_amendments`.
- **s4** (pipeline run): the build, once s2 is recorded and s3 merged.
- **s5** (explore task): the gate script, written while s4 runs.
- **s6** (run): the gate. It dies on k1-k4; s7 and s8 are then skipped.
- **s7** (explore task) and **s8** (run): the main run. D, its 95%
  interval and the reading by code; the leads; the reported lines.

Eight steps. One build gates the gate and the main run (note N007 would
split it); a split would make ten steps, so it stays whole and
`self_repair` is on.

Choices set here, before any procurement-mode value was read:

- **Explore half only, no sealed folder.** The planner's brief asked for
  the other half in `sealed/`. A build that writes a sealed folder needs a
  line in `tests/test_split.py`, which is code-owned, so a campaign task
  cannot add one (campaigns 0034 and 0036 met the same limit). An owner
  build adds the confirmation half before any registration.
- **One build, not a payments build alone.** The brief named a build
  `amendment_payments_town_month`. The run job of an explore run reads
  `data/derived/` and `data/explore/` only
  (`.github/workflows/explore-run.yml`), so the raw aggregate needs a
  build too; one build, `pix_landing_panel`, holds both.
- **The class mapping lives in the build,** not in the gate script, so the
  gate and the main run use one definition. Waiver words are tested first:
  a label with a waiver word and a competitive word is a waiver, and is
  counted.
- **Years 2015-2025 in the acquire,** not 2003-2025: the design reads
  nothing before 2015, and the client keeps every result row in memory.
- **A dry run inside the acquire.** The generic acquire
  (`terrain.basedosdados.acquire`) sends no dry run; only the separate
  target `mides_dry_run` does. The new module dry-runs both queries and
  stops before any real query if either is above 60 GB.
- **Town government** = `Natureza Jurídica` is the municipality or one of
  its bodies, the rule of `rp9_panel`. `amendments_panel` alone locates a
  recipient in a town but does not say it is the town hall.
- **Population of 2025 for payment months of 2026** (the lead terms of
  late 2025): the population file ends in 2025.
- **A state counts as kept only if one of its towns has a 2015-2019 mix.**
  SC reports from 2021 only (`data/contracts/mides_shows.md`), so it has no
  mix and leaves.
- **The placebo rows** are the town-months of 2020-2024 that report in the
  month and 60 months earlier, so the real fall in coverage is kept.

Forks: none (planner's brief of 2026-12-19 lists none).

Not in this campaign: the planner's later addition of a capital-against-
current family (an element aggregate). The generic acquire holds every
result row in memory, unsafe for 15 to 20 million grouped rows, and
`terrain.mides.budget_element` reads only codes of group 3.3.90. The idea
file records the declared reading for a follow-up.

## Kill rules and why

Power (idea 0049, "Power (R-POWER)"): smallest effect worth knowing D =
0.10; gate bar 0.08 with the 0.8 margin. No SE for this design is on
record and the designer cannot read data. From records only, the MDE is
between 0.084 and 0.20: idea 0028's flypaper SE 0.068, times sqrt(2,783 /
900) = 1.76 for MiDES's smaller and shrinking town count, times an assumed
quarter for the spread of y* against total spending, times 2.8016, gives
0.084; campaign 0041's realised-to-stand-in ratio 2.386 gives 0.20. So the
pre-check is inconclusive, and the gate is the R-POWER check on counts
(Gabriel's prompt of 2026-12-19: "Test every new source from a GitHub
runner first, and build only after R-POWER passes on counts"). Notes N018
and N028 ask for a profile of the numbers a power rule reads before
filing; this design's numbers do not exist until s4.

Counts from records, for k2 (no data read): MiDES had about 3,067 towns in
2019, both halves (`mides_commitment_counts`, rows / 12), so about 1,530
in the exploration half. By the coverage years in
`data/contracts/mides_shows.md` and half of each state's number of towns
(IBGE counts from the worker's memory, not a record), MG and PR (about
626 exploration towns) report to 2025, PE (92) to 2023, RJ (46) to 2022, SP, RS and CE (662) to
2021, PB (111) to 2020. With the shares of exploration towns holding a Pix
plan by year in campaign 0041's profile (0.20 in 2020, 0.46 in 2021, 0.73
in 2024), about 1,000 towns should have a Pix month among their reporting
months; with MG, PR, PE and RJ alone, about 670. The bar of 600 leaves
little room in that second case.

- **s6 k1** `coverage.states_kept < 4`: the label must be a usable
  category in at least four states. Weighted by commitment value, not by
  labels or towns (the skill's rule for measurement quality). Nobody has
  seen the labels: this rule is the first look.
- **s6 k2** `coverage.towns_pix < 600`: the treatment-side count.
- **s6 k3** `power.mde > 0.08`: the placebo MDE at 2020-2024 prices: 2.8016
  x the SE of D x 1.33, the IPCA factor from 2015-2019 to 2020-2024 prices
  that ideas 0028 and 0041 used. The planner put the factor into the rule
  in the review of PR #1041 on 2026-12-19, before any number was seen
  (R-RULES: the stricter reading wins); without it the rule would be
  lenient by a third. The gate also reports the unscaled MDE
  (`power.mde_nominal`), which no rule reads.
- **s6 k4**, **s8 k2**: the library rule `finite`. At the gate it also
  guards k3, which writes 99 for a fit that cannot be made.
- **s8 k1** `lead.fail == 1`: the sum of the three lead terms above 0.10
  in absolute value with p below 0.05. The p-value comes with a size bar,
  so a valid design is stopped less than 5% of the time.
- **No kill rule on the main run's MDE, and none "against the idea".**
  R-READ (Gabriel's rule for this run, PR #1035): the reading compares the
  95% interval with the bar; power rules belong to the gate. The script
  writes `main.reading`: "supports" if the whole interval of D is above
  0.10, "against" if the whole interval is below 0.10, "undecided"
  otherwise.

**R-RULES.** Every rule, threshold, class word and measure choice above
was set on 2026-12-19, before any MiDES procurement-mode value was read by
anyone. Seen before: campaign 0041's numbers (see "Question"), the MiDES
coverage counts by year, and idea 0028's MDEs.

## Budget and why

Rules of thumb of the skill's `references/budget.md` (its script was not
run: it needs GitHub history this session did not fetch).

- `max_tasks` 4, `max_pipeline_runs` 2, `max_explore_runs` 2: the eight
  steps.
- `max_model_jobs` 34: 7 for each of the four tasks (plan, build, review
  and two fix rounds; campaign 0036 used 18 jobs on three tasks), and 6
  for two repair tasks.
- `end_by` 2027-01-09: 21 days, as recent campaigns.
- `self_repair: true`: both pipeline steps run code that has not met the
  real files. A data step that still fails after two retries gets one
  repair task, limited to the build tasks' paths; at most one per step.

Costs. BigQuery: about 35 to 45 GB scanned by the two queries of s2 (the
designer's estimate from the 13.02 GB and 10.20 GB of the
`mides_commitment_counts` queries plus one label column), each capped at
60 GB, inside the monthly free quota; the dry run in the same run gives
the exact bytes first. Bucket: under 0.2 GB in all (caps 1 GB and 0.5 GB).
Model jobs: at most 34, plus the close-out.

## New data

- `mides_mode_monthly` (acquire, s1-s2): counts and sums of MiDES
  commitments by town, month and procurement-mode label, nine states,
  2015-2025. Licence: Base dos Dados lists none for the table; MiDES is
  published by the World Bank. No identifier: the table has no creditor
  column, the free-text description is not read, and a label cell with 11
  or more digits in a row or longer than 80 characters is blanked.
  Fallback source: none tested (the World Bank publishes MiDES itself, but
  no runner has fetched it); if Base dos Dados fails, the campaign stops
  at s2.
- `pix_landing_panel` (build, s3-s4): exploration-half towns of the nine
  states; payments to town governments per month (Pix and tied),
  commitments per month by class, each town's 2015-2019 mix, the label
  table and state x year totals. No author or recipient name or code is
  read or written.
- Read as built: `transferegov_pix_plans` (a treatment-side description in
  the gate).

Builds dry-run on real data before this pull request: none. Both are
written by tasks of this campaign and the session cannot read the bucket;
`self_repair` is the fallback.

## What would change the plan

- **s2 fails on the dry run or the row cap:** the label is not a category
  in some state (free text), or the table grew. Read the acquire's notes;
  a narrower query would be an owner change.
- **s6 k1 met:** the label is empty or a code in most states. The idea
  goes to `parked`; a design on the states that have it would be a new
  idea that says so.
- **s6 k2 met:** too few covered towns were paid Pix while they report.
- **s6 k3 met:** the design cannot see 0.10. The idea goes to `parked`;
  an annual design or a pooled outcome would be a new idea.
- **s8 k1 met:** excess waiver spending moves before the money lands. D is
  not read as the effect of Pix.
- **Reading "against" with D below 0:** Pix money is spent more
  competitively than the town's usual mix, as the 70% capital rule would
  predict. Read the W and C lines before any claim.
- **Reading "supports":** read the tied-money line first. If tied money
  shows the same D, the result is about marginal money, not oversight.

## Provenance

Decided by the planner under Gabriel's delegation of 2026-12-03 (extended
2026-12-05 and 2026-12-07), brief of 2026-12-19 for run #1034:

- the question, the unit, the months, the treatment, the outcome classes
  and their words, omega, y*, the model, D, the bar 0.10 and its anchor,
  the gate bar 0.08, the placebo (60 months earlier, its MDE scaled by
  1.33 to 2020-2024 prices: review of PR #1041), the gate's
  kill rules k1-k4 and their thresholds (4 states, 10% and 1%, 600 towns,
  0.08), the main run's kill rules (lead sum above 0.10 with p below
  0.05; finite), the reading by code, the reported lines, the eight steps,
  status `active`, `self_repair: true`, no forks;
- that the gate is the R-POWER check, with the pre-check inconclusive.

Gabriel's own words: the question of the run and "Test every new source
from a GitHub runner first, and build only after R-POWER passes on counts"
(prompt of 2026-12-19); R-READ (PR #1035). Nothing else here is his.

Changed or sharpened by the design worker, within the brief (each is
explained under "Steps and why"): exploration half only with no sealed
folder; one build `pix_landing_panel` in place of
`amendment_payments_town_month`; the class mapping in the build; acquire
years 2015-2025; the dry run and row cap in a module of the acquire; the
town-government rule of `rp9_panel`; the 2025 population for 2026 months;
a kept state needs a town with a mix; the placebo's rows; the reported
unscaled MDE; `lead.fail` as an integer field; `referee_not_applicable_ok:
[R4, R5]` (note N026: the gate estimates nothing on the outcome); the
budget and `end_by`. The capital-against-current family was not added
(see "Steps and why").

Closest paper: Zamboni and Litschig (2018), unverified. Gabriel was not
asked whether he has read it (planner run).
