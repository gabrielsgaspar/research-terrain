---
id: "0039"
title: "Claiming the secret budget: do federal deputies name the base towns whose town hall got rapporteur (RP9) money?"
status: done    # set by the planner on 2026-12-08; decided under Gabriel's delegation of 2026-12-07; slot freed by campaign 0037's close-out (#933)
idea: "0040"
owner: gabrielsgaspar
created: 2026-12-08
end_by: 2026-12-29
budget:
  max_tasks: 3
  max_explore_runs: 2
  max_pipeline_runs: 1
  max_model_jobs: 24
referee_not_applicable_ok: [R4, R5]
self_repair: true
datasets:
  - name: deputy_base_rp9
    source: "built from deputy_base_panel, rp9_panel, camara_speech_towns, rain_exposure and the two exploration lists; exploration half only"
    licence: "as its sources: TSE, Câmara and CGU open data, CHIRPS public domain, IBGE; only counts and estimates are published"
    max_size_gb: 0.1
    identifiers: none
steps:
  - id: s1
    kind: task
    type: build
    draft: drafts/s1.md
    allowed_paths:
      - data/contracts/deputy_base_rp9.md
      - src/terrain/builds/deputy_base_rp9.py
      - pipeline/build/deputy_base_rp9.py
      - tests/test_build_deputy_base_rp9.py
    after: []
  - id: s2
    kind: pipeline_run
    stage: build
    target: deputy_base_rp9
    dataset: deputy_base_rp9
    after: [s1]
  - id: s3
    kind: task
    type: explore
    draft: drafts/s3.md
    allowed_paths:
      - explore/0040_rp9_gate.py
      - tests/test_explore_rp9_gate.py
    after: [s1]
  - id: s4
    kind: explore_run
    script: 0040_rp9_gate
    after: [s2, s3]
    kill_rules:
      - id: k1
        says: "Power (idea 0040 g1 on the real rows): 2.8 x SD_pre x F x sqrt(deff) / sqrt(N s (1 - s)), with N, s and F measured on the exploration-half 2018-base pair-years 2020-2023 with a deputy speech and a known shock, and the base rate, residual SD and town-year ICC (in deff) from the 2015-2018 speeches of the 2014 bases, divided by the base rate and by the square root of the town-tag ratio, is above 0.25; no 2019-2023 mention read"
        field: power.mde_share
        op: ">"
        value: 0.25
        confirmed: true
      - id: k2
        says: "Coverage (idea 0040 g2, rows): fewer than 1,000 of those pair-years have RP9 paid to the town government in the year"
        field: coverage.rp9_pair_years
        op: "<"
        value: 1000
        confirmed: true
      - id: k3
        says: "Coverage (idea 0040 g2, towns): fewer than 300 exploration-half towns of those pair-years have RP9 paid to the town government in some year 2020-2023"
        field: coverage.rp9_towns
        op: "<"
        value: 300
        confirmed: true
      - id: k4
        says: "Some gate number (an MDE, an R², a share) is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
  - id: s5
    kind: task
    type: explore
    draft: drafts/s5.md
    allowed_paths:
      - explore/0040_rp9_main.py
      - tests/test_explore_rp9_main.py
    after: [s4]
  - id: s6
    kind: explore_run
    script: 0040_rp9_main
    after: [s5]
    kill_rules:
      - id: k1
        says: "The realised minimum detectable effect of the RP9 term, 2.8 x the larger of the two clustered SEs, is above 25% of the base rate (mean of mention on the fitted rows)"
        field: power.mde_share
        op: ">"
        value: 0.25
        confirmed: true
      - id: k2
        says: "Against the idea (precise null): the 95% upper bound of the RP9 term, as a share of the base rate, is below 0.25"
        field: main.ci_high_share
        op: "<"
        value: 0.25
        confirmed: true
      - id: k3
        says: "Against the idea (talk before money): the lead term (RP9 paid to the town government in t + 1) is at least as large as the RP9 term"
        field: main.rp9_minus_lead
        op: "<="
        value: 0
        confirmed: true
      - id: k4
        says: "Some primary estimate, standard error, p-value or share is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
---

# 0039: Claiming the secret budget

## Question

Rapporteur amendments (RP9, budget years 2020-2022) carried large sums
with no public author in the CGU record. When RP9 money is paid to a
town's government in a year, do the speeches of that town's base
deputies name the town more often that year than the same deputy's other
base towns, and more than the same pair in other years? And does the
naming come with the money (a claim) rather than before it (a request)?
Idea 0040 (`research/ideas/0040-claiming-the-secret-budget.md`) fixes the
unit (deputy x 2018 base town x year, 2019-2023), the base rule (at least
5% of the town's nominal federal-deputy votes), the treatment (RP9 of
budget years 2020-2022 paid to the town government or a municipal fund in
the year, `rp9_panel`), the outcome (any speech of the deputy that year
whose metadata name the town), the comparison (pair and deputy-year fixed
effects, lead and lag terms, controls for the deputy's own individual
payments and the rain shock, two-way clustering) and the three kill
criteria. Its redesign check of 2026-12-08 (official RP9 sponsor lists)
kept the design as it is. Exploration half only (decisions 0001 and 0011).

**Not post hoc (R-POSTHOC).** Idea 0033 read RP9 against mayors'
re-election, never against speeches; no record has attached RP9 to
speeches (idea 0040, "When and why this idea was formed"). No main run
of the sibling campaigns 0036 and 0038 had run when this file was
written (2026-12-08): no 2015-2024 mention has been read against any
treatment.

**Active:** set by the planner on 2026-12-08 under Gabriel's delegation
of 2026-12-07, in the slot freed by campaign 0037's close-out (#933);
campaigns 0036 and 0038 are the other two active campaigns.

**The gate's power rule is close.** The step-0 profile puts s4 k1 at
about 0.234 of the base rate against the bar of 0.25 (passing for F up
to about 1.50; the strict F is 1.499). A gate kill on power is a likely
and acceptable outcome (planner, 2026-12-08): it stops the campaign
before any 2019-2023 mention is read against RP9.

## Already known

Repository: idea 0033 (campaign 0033) read RP9 paid to town halls against
the mayor's party's re-election (the RP9 rival of Paper 1, dead); ideas
0035 (campaign 0036) and 0039 (campaign 0038) read the same speech
outcome against rain and against the deputy's own payments. The Paper 2
dossier (`research/papers/deputies-and-their-bases.md`, section 5d) lists
the RP9 literature.

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| RP9 went to the government's allies and paid off in 2022 votes | explored | Schaefer et al. (2024), Revista Uruguaya de Ciencia Política (abstract); Costa (2024), UFPE thesis (abstract) |
| Where RP9 went (allocation) | explored | Nascimento, dos Reis and Faria (2025), conference paper (search summary); Leal et al. (2025), RBCP (abstract) |
| RP9 as co-optation, legal accounts | explored | Linhares Neto (2023); Gouvêa and Castelo Branco (SSRN 3967248); Bartoluzzio et al. (2025) |
| Credit claimed on the floor for anonymous money | new, as far as found | dossier, section 5d, verdict for 0040 |
| Official lists of RP9 sponsors by town | exist for the 2022 budget only | idea 0040, "Redesign check (2026-12-08)": a sponsor-level treatment fails R-POWER (0.265-0.358 of the base rate) |

## Read before this runs

- **Schaefer et al. (2024)**, Revista Uruguaya de Ciencia Política
  (abstract read): the closest work on RP9 and deputies' electoral
  returns; votes, not speech. Not asked (planner run).
- **Grimmer, Messing and Westwood (2012)**, "How Words and Money
  Cultivate a Personal Vote", APSR 106(4) (abstract read): the
  credit-claiming design, US press releases. Not asked.
- **Samuels (2002)**, "Pork Barreling Is Not Credit Claiming or
  Advertising", Journal of Politics 64(3) (abstract read): the direct
  challenge. Not asked.

## Steps and why

- **s1** (build task): `deputy_base_rp9`, a new build target that reads
  the output of `deputy_base_panel` and never changes its code
  (campaigns 0036 and 0038 are active on it). It writes one row per
  2018 base pair (exploration half) and year 2019-2023. The 2019-2022
  rows copy the panel's term-2018 rows; the 2023 rows, which the panel
  does not hold (its 2023 rows are of the 2022 bases), take the speech
  columns from `camara_speech_towns`, the rain shock from
  `rain_exposure` (the panel's own functions, imported) and the
  deputy's own 2023 payment from the 2022 row's `paid_next`. To every
  row it joins RP9 from `rp9_panel` by town and year: paid to the town
  government and to any recipient in the town, in reais, any, and per
  inhabitant, in t, t + 1 and t - 1. Exploration half only, no sealed
  folder.
  Its `data/catalog.yaml` entry is added by this campaign's owner pull
  request, because campaign 0036 (active) lists `data/catalog.yaml` among
  its paths and two active campaigns may not share one.
- **s2** (pipeline run): the build. `self_repair: true`: s1 writes the
  build, so it cannot be dry-run before this campaign (skill, stage
  10.4).
- **s3** (explore task): `explore/0040_rp9_gate.py`, written while s2
  runs. It recomputes the idea's g1 on the real rows (N, the RP9 share,
  F from the two fixed effects, the design effect from base deputies per
  town-year), with the base rate, spread and town-year ICC from the
  2015-2018 speeches of the 2014 bases (`deputy_base_panel`, before any
  RP9), scaled by the town-tag shares; and the idea's g2 coverage counts.
  It reads no 2019-2023 mention.
- **s4** (run): dies on k1-k4; s5 and s6 are then skipped.
- **s5** (explore task): `explore/0040_rp9_main.py`. The idea's model:
  `mention` on RP9 to the town government in t, t + 1 and t - 1, the
  deputy's own individual payment in t and the rain shock, pair and
  deputy-year fixed effects, two-way clustered. Reported only: the
  count form, reais per inhabitant, RP9 to any recipient in the town,
  the model without the own-payment control, the model without the
  2023 rows, the model on deputies with a linked author only, and the
  secret-against-public comparison (RP9 term against the own-payment
  term on deputies with a linked author).
- **s6** (run): dies if the realised MDE is above 25% of the base rate,
  if the 95% upper bound is below 25% of the base rate (a precise null),
  if the lead term is at least as large as the RP9 term, or if a number
  is not finite.

Choices set now, before any outcome (flagged so the reviewer sees them):

- **2023 rows.** The idea's unit is the 2018 bases in 2019-2023; the
  panel stops the 2018 bases in 2022. The 2023 rows of a 2018 pair
  count only where the deputy spoke in 2023 (in practice, deputies who
  sat again in legislature 57; 295 of the 525 deputies with a 2018
  exploration-half base). The deputy-year effects compare such a
  deputy's 2018 bases with each other in 2023. They stay in the main
  model (planner, 2026-12-08), but they are a selected set: re-election
  in 2022 may itself depend on claiming credit, so the 2023 rows can be
  selected on the outcome's cause. s5 reports the main model without the
  2023 rows (`no_2023`, no kill rule) to show how much the estimate
  rests on them.
- **The lag.** RP9 of budget years 2020-2022 cannot be paid before
  2020, so the lag (t - 1) is 0 for 2019 and 2020 rows, not missing;
  every year 2019-2023 enters the primary model. The lead of a 2023 row
  is the town's 2024 RP9 (`rp9_panel` holds 2024).
- **Own payments.** The idea's control is the deputy's own individual
  payment in t (`paid_now_any`). It is null for a deputy with no linked
  CGU author; the main run sets it to 0 there. `author_linked` is fixed
  per deputy and term, so the deputy-year effects absorb the fill, and
  the control's coefficient comes from linked deputies only. No row is
  dropped for the link. s5 reports the main model on deputies with a
  linked author only (`linked_only`, no kill rule).
- **k1's N follows the idea:** pair-years 2020-2023 (the RP9 years),
  with a speech and a known shock. The main model also holds 2019.
- **Town-tag scaling (the idea's "each year's term scaled by its
  town-tag share").** The yearly share of speeches with a town and state
  tag, from the `camara_speech_towns` manifest (all speeches, both
  halves, no town): 2015 0.1351, 2016 0.1372, 2017 0.1734, 2018 0.1713,
  2019 0.1488, 2020 0.0614, 2021 0.0727, 2022 0.1065, 2023 0.1717.
  `tag_ratio` = the mean of the year's share over k1's rows over its mean
  over the pre-period rows (each row weighted once). The base rate is
  scaled by it and the spread by its square root, so the MDE share is
  divided by sqrt(`tag_ratio`), the idea's own step.
- **Region:** IBGE's intermediate region (DTB 2024) for the mesoregion,
  as in campaigns 0036 and 0038.

Declared in the idea, not run (set before any outcome was read):

- **Coalition split: declared in the idea, not run: no deputy party in
  the data; set before any outcome was read.** (The party at the 2018
  election would also be a poor marker of the 2020-2022 government base:
  many deputies changed party in the 2022 window.)

## Kill rules and why

Power pre-check (idea 0040, "Power pre-check"): smallest effect worth
knowing, **25% of the base rate** of naming a base town in a year (the
planner's attention yardstick of idea 0035, wave 6, 2026-12-05). MDE at
80% power, 5% two-sided (2.8 x SE, decision 0007), from non-outcome
inputs: 0.201 of the base rate in the idea's national projection.

Profile before filing (step 0 of the brief, note N018; 2026-12-08, run by
the designer on the bucket; treatment side only: `rp9_panel`,
`deputy_base_panel`'s pairs, payment, link and shock columns, and the
deputy ids of `camara_speeches_57`; no mention, mention count, speech
flag or vote read):

- **RP9 can be placed in towns in every year the idea needs.**
  `rp9_panel` (built, `data/manifests/build/rp9_panel.json`) holds every
  exploration-half town (2,783) in 2020-2024; 96-100% of RP9 paid each
  year names a municipality. RP9 payment rows and reais paid to the town
  government of an exploration-half 2018 base town (2,746 towns): 2020
  2,864 rows, R$ 395.6 million; 2021 2,214, R$ 367.6 million; 2022 2,209,
  R$ 896.0 million; 2023 2,627, R$ 1,524.1 million; 2024 1,017, R$ 721.0
  million (all exploration-half towns: R$ 400.4, 378.4, 908.1, 1,545.4
  and 726.6 million). Towns paid: 714, 936, 1,076, 1,333 (2020-2023);
  2,024 ever in 2020-2023.
- **Pair-years with RP9 to the town government** (2018 bases, 9,581
  exploration-half pairs of 525 deputies): 2019 0; 2020 2,504 (share
  0.261); 2021 3,314 (0.346); 2022 3,779 (0.394); 2023 3,048 of the 6,228
  rows whose deputy sat in legislature 57 (0.489). 12,645 in 2020-2023,
  before the speech filter. k2's bar is 1,000 and k3's 300 towns.
- **k1's inputs.** On the 34,971 pair-years 2020-2023 (2023: deputies
  in legislature 57): s 0.362, R² of the RP9 indicator on pair and
  deputy-year effects 0.495 (F 1.407); with lead, lag and own payment
  also held, F 1.499 (reported as `power_strict`). Speech filter
  estimated from the build manifest's per-term counts (0.791 of the
  2018 term's pair-years, 0.799 of the 2022 term's; the `spoke` column
  was not read): N about 27,700. With the idea's 2003-2010 spread (SD
  0.1646, base rate 4.52%, deff 1.067): 0.185 of the base rate before the
  tag scaling, **0.234 after it** (tag ratio 0.626 against 2015-2018),
  0.220 against the idea's 13.6% reference. 3.23 base deputies per
  town-year. The idea's projection was 0.201. **The margin is thin:** k1
  passes for F up to about 1.50 at these counts, and the strict F is
  1.499. All 2019-2023 rows: 0.207.
- The 2015-2018 spread is not read here (it is a mention). Campaign
  0036's profile found the 2011-2014 ratio SD / base rate x sqrt(deff)
  equal to the idea's 2003-2010 one to two decimals (3.756 against
  3.762); if 2015-2018 differs, k1 moves with it.

The rules:

- **s4 k1** `power.mde_share > 0.25`: the idea's g1 (first kill
  criterion) on the real rows, with the base rate, SD and deff from the
  2015-2018 speeches of the 2014 bases, as the idea names them, and the
  idea's tag scaling; the library rule `power_mde_share` with its
  threshold 0.25. N counts only pair-years with a speech and a known
  shock.
- **s4 k2** `coverage.rp9_pair_years < 1000` and **s4 k3**
  `coverage.rp9_towns < 300`: the idea's g2 (second kill criterion), its
  two bars, counted on k1's rows (stricter than all pair-years).
- **s4 k4**, **s6 k4**: the library rule `finite`. At the gate it also
  guards k1, which writes 99 for an undefined MDE.
- **s6 k1** `power.mde_share > 0.25`: the library rule `power_mde_share`,
  realised: 2.8 x the larger of two two-way clustered SEs (deputy and
  intermediate-region-year, the idea's; deputy and town, referee R4) over
  the observed base rate. As in campaign 0038.
- **s6 k2** `main.ci_high_share < 0.25`: the idea's third kill
  criterion, first half: "the 95% interval of the RP9 coefficient lies
  below 25% of the base rate".
- **s6 k3** `main.rp9_minus_lead <= 0`: the idea's third kill criterion,
  second half: "the lead term (RP9 in t+1) is at least as large as the
  RP9 term". Point estimates, as the idea words it.

**R-RULES.** Every rule, threshold and measure choice above was set
before any number it reads was computed: the idea's kill criteria on
2026-12-07; the 2023 rows, the lag rule, the own-payment fill, k1's rows,
the tag ratio, the intermediate region and the two clusterings here, on
2026-12-08, before any 2015-2024 mention was read against a treatment
(campaign 0036's gate read the 2011-2014 pre-period only; 0038's gate
reads no mention; neither main run has run). Read before filing: the
idea's probe numbers, the build manifests' notes, and the step-0 profile
above (RP9, payments, link and shock counts, no outcome). No p-value
rule.

**Overlap with campaigns 0036 and 0038.** All three read `mention` of
`deputy_base_panel` on overlapping exploration-half pair-years, and ask
different questions of it:

| Campaign | Idea | Treatment on the right | Rows |
| --- | --- | --- | --- |
| 0036 | 0035 | the town's rain shock in t | 2014, 2018 and 2022 bases, 2015-2024 |
| 0038 | 0039 | the deputy's own individual payment in t, t + 1, t - 1; shock as a control | linked deputies, 2016-2024, lag known |
| 0039 | 0040 | RP9 paid to the town government in t, t + 1, t - 1; own payment and shock as controls | 2018 bases, 2019-2023 |

0039's 2019-2022 rows are a subset of 0036's rows (and, for linked
deputies, of 0038's 2020-2022 rows); its 2023 rows (2018 bases) are in
neither. Its gate reads the 2015-2018 mention of the 2014 bases, rows
that are in 0036's and 0038's main samples, for a base rate and spread
only. RP9 is a town-year variable, so it is shared by the town's base
deputies; 0038's treatment is the deputy's own. No campaign's scripts
read another's run records or results, and no campaign's rules can change
after another runs: this file's rules are fixed when it merges, 0036's
and 0038's are fixed on main. A reader should not pool the three as
independent evidence on attention: they share the outcome, its tags and
its base rate, and 0039's own-payment control is 0038's treatment.

## Budget and why

Sized from campaign 0036, the same shape (a build, its run, a gate and a
main run).

- `max_tasks` 3, `max_explore_runs` 2, `max_pipeline_runs` 1: the six
  steps.
- `max_model_jobs` 24: 7 for the build (four inputs, one join), 5 for
  each explore task, 3 for one repair of s2 if it is needed, 4 spare.
- `end_by` 2026-12-29: 21 days, room to wait for a free active slot (the
  campaign starts as draft).

Forks: none. Idea 0040 lists no variants; the count form, reais per
inhabitant, RP9 to any recipient, the model without the own-payment
control, the model without the 2023 rows, the linked-deputies model and
the secret-against-public comparison are reported in s5 instead.

## New data

- `deputy_base_rp9` (build, s1-s2): from `deputy_base_panel` (record PR
  #920), `rp9_panel`, `camara_speech_towns` and `rain_exposure`, all
  built and on main. Under 0.1 GB (the panel's `pair_years.parquet` is
  0.6 MB). **No identifier:** the output holds the Câmara's numeric
  deputy id of public officials, as `deputy_base_panel` does, and no
  name, CPF or author code. **Exploration half only:** no sealed folder,
  no line in `tests/test_split.py`; an owner build adds the confirmation
  half before any registration. It is a new target, so the code and
  output of `deputy_base_panel` under the active campaigns 0036 and 0038
  do not change.

## What would change the plan

- **s4 k1 met:** RP9 clusters more within pairs and deputy-years on the
  speech rows than the profile shows (F above about 1.50), or the
  2015-2018 spread is wider than 2003-2010's. Redesign: all 2019-2023
  rows in N (0.207 in the profile), as a new campaign; the sponsor-level
  treatment does not rescue power (idea 0040, redesign check).
- **s4 k2 or k3 met:** a join failed (the profile has 12,645 pair-years
  and 2,024 towns); fix the build.
- **s6 k2 met (precise null):** RP9 was not claimed on the floor; the
  anonymity left the credit to the mayor who spent it, or deputies
  claimed it locally. The idea goes to `dead` or `parked`.
- **s6 k3 met (lead as large as the RP9 term):** deputies named the
  town before the money: a request, not a claim; publishable as a
  description only.
- **Only the lag is large:** claims follow the money by a year; the
  confirmation-half design should say so.
- **The health shock (dossier, threat 3):** RP9 to town halls in
  2020-2022 was mostly health money in the pandemic. A large RP9 term
  with a large lead is the pattern of a crisis that brought both money
  and speeches, not a claim.

## Provenance

Decided by the planner under Gabriel's delegation of 2026-12-03, extended
2026-12-05 and 2026-12-07 (brief w-rp9camp, 2026-12-08):

- the claim, prediction, unit, base rule, treatment, outcome, comparison,
  controls, clustering, the 25% bar and the three kill criteria (g1, g2
  and the result rule), all as fixed in idea 0040 on 2026-12-07 and kept
  by its redesign check of 2026-12-08;
- reuse of `deputy_base_panel` through a new build target
  (`deputy_base_rp9`) that reads its output and never changes its code;
  exploration half only, no sealed folder; a gate step (g1 on the real
  rows, coverage, finite) then the main run; kill rules from the idea's
  text; no forks;
- step 0 (RP9 rows and reais by year in exploration-half base towns,
  pair-years with RP9, the MDE share from the idea's recipe on the built
  panel) before filing, with a stop if the MDE share was above 0.25 or
  RP9 could not be placed in towns for a year the idea needs. Neither
  happened (profile above).

Decided by the planner on 2026-12-08 under Gabriel's delegation of
2026-12-07 (message on PR #935):

- the 2023 rows stay in the main model, with the model without them as a
  reported check (no kill rule), because re-election may depend on
  claiming and the 2023 rows can be selected on the outcome's cause;
- the own-payment fill with 0 for unlinked deputies is accepted, with the
  model on linked deputies only as a reported check (no kill rule);
- the coalition split declared in the idea, not run: no deputy party in
  the data; set before any outcome was read;
- status `active`, set by the planner on 2026-12-08 under Gabriel's
  delegation of 2026-12-07, in the slot freed by campaign 0037's
  close-out (#933); the s4 power rule is close (about 0.234 against
  0.25), and a gate kill on power is a likely, acceptable outcome.

Suggested by the designer (w-rp9camp), within the brief:

- the 2023 rows of the 2018 bases built from `camara_speech_towns` and
  `rain_exposure` with the panel's own functions, and the 2023 own
  payment from the 2022 row's `paid_next`;
- the lag as 0 before 2020, the own-payment fill with 0 for unlinked
  deputies, k1's rows (2020-2023, speech, shock known), the row-weighted
  tag ratio against the pre-period rows, and the town-year ICC with base
  deputies per town-year in deff (campaign 0036's recipe);
- the coverage rules counted on k1's rows;
- the realised-MDE rule (s6 k1) with the larger of two clustered SEs, as
  campaign 0038;
- the coalition split left out (no deputy party in the panel); accepted
  by the planner (above);
- the reported rows of s5, `self_repair: true`, the budget and `end_by`
  21 days.

Builds dry-run: none possible before the campaign (s1 writes the build);
`self_repair: true` is the fallback, as the skill advises. The gate's
treatment-side inputs were profiled on the real files instead (above).
