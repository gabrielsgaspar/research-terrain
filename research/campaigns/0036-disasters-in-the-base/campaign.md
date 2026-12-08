---
id: "0036"
title: "Disasters in the base: do federal deputies name, pay and win votes in their base towns after extreme rain?"
status: done             # set by the planner on 2026-12-07; decided under Gabriel's delegation of 2026-12-07
idea: "0035"
owner: gabrielsgaspar
created: 2026-12-07
end_by: 2026-12-28
budget:
  max_tasks: 3
  max_explore_runs: 2
  max_pipeline_runs: 1
  max_model_jobs: 24
referee_not_applicable_ok: [R4, R5]
self_repair: true
datasets:
  - name: deputy_base_panel
    source: "built from tse_general, camara_deputies, camara_speeches (legislatures 54-57), camara_speech_towns, cgu_amendments, rain_exposure, municipalities, ibge_municipalities (DTB 2024) and the two exploration lists; exploration half only"
    licence: "as its sources: TSE, Câmara and CGU open data, CHIRPS public domain, IBGE; only counts and estimates are published"
    max_size_gb: 0.5
    identifiers: none
steps:
  - id: s1
    kind: task
    type: build
    draft: drafts/s1.md
    allowed_paths:
      - data/catalog.yaml
      - data/contracts/deputy_base_panel.md
      - src/terrain/builds/deputy_base_panel.py
      - pipeline/build/deputy_base_panel.py
      - tests/test_build_deputy_base_panel.py
    after: []
  - id: s2
    kind: pipeline_run
    stage: build
    target: deputy_base_panel
    dataset: deputy_base_panel
    after: [s1]
  - id: s3
    kind: task
    type: explore
    draft: drafts/s3.md
    allowed_paths:
      - explore/0035_base_gate.py
      - tests/test_explore_base_gate.py
    after: [s1]
  - id: s4
    kind: explore_run
    script: 0035_base_gate
    after: [s2, s3]
    kill_rules:
      - id: k1
        says: "Power (idea 0035 g1 on the real rows): 2.8 x SD_pre x F x sqrt(deff) / sqrt(N s (1 - s)), with N, s and F measured on the exploration-half 2015-2024 pair-years with a deputy speech and a known shock, and the base rate, residual SD and town-year ICC (in deff) from the 2011-2014 pre-period, is above 25% of the pre-period base rate; no 2015-2024 mention read"
        field: power.mde_share
        op: ">"
        value: 0.25
        confirmed: true
      - id: k2
        says: "Link: in some term, fewer than 90% of the speeches of the legislature's deputies are by deputies linked to their TSE candidacy"
        field: link.speech_share_min
        op: "<"
        value: 0.90
        confirmed: true
      - id: k3
        says: "Rain coverage: fewer than 95% of the exploration-half pair-years with a deputy speech have a known yearly shock"
        field: coverage.shock_known_share
        op: "<"
        value: 0.95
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
      - explore/0035_base_main.py
      - tests/test_explore_base_main.py
    after: [s4]
  - id: s6
    kind: explore_run
    script: 0035_base_main
    after: [s5]
    kill_rules:
      - id: k1
        says: "The realised minimum detectable effect on attention, 2.8 x the larger of the two clustered SEs, is above 25% of the base rate (mean of mention on the fitted rows)"
        field: power.mde_share
        op: ">"
        value: 0.25
        confirmed: true
      - id: k2
        says: "Against the idea (precise null): the 95% upper bound of the attention effect, as a share of the base rate, is below 0.25"
        field: main.ci_high_share
        op: "<"
        value: 0.25
        confirmed: true
      - id: k3
        says: "Some attention estimate, standard error, p-value or share is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
---

# 0036: Disasters in the base

## Question

Federal deputies are elected statewide but draw their votes from a few
towns, their base. When extreme rain hits a base town, does the deputy
name the town in floor speeches (attention), send it individual amendment
money the next year (money), and gain votes there at the next general
election (votes), against the same deputy's unshocked base towns in the
same year? Idea 0035 (`research/ideas/0035-disasters-in-the-base.md`)
fixes the unit (deputy x base town x year, 2015-2024), the base rule (at
least 5% of the town's nominal federal-deputy votes), the shock (a month
above the town's own 1981-2010 99th percentile), the outcomes and the
comparison (pair and deputy-year fixed effects). Attention is the primary
outcome and the only one the kill rules read; money and votes follow, each
labelled a test only if its own power pre-check passes. Exploration half
only (decisions 0001 and 0011).

**Not post hoc (R-POSTHOC).** The idea was formed from the literature and
PEC 44/2023 in the planner's wave 6 list (2026-12-05); no record has read
a deputy's speeches, money or votes against a rain shock (idea 0035,
"When and why this idea was formed").

## Already known

Repository scan (`novelty_scan.py` speech, discursos, deputy, rain,
disaster, base town; 2026-12-07): only idea 0035 and the records it
names. Ideas 0018 (flood blame, parked), 0020 (adaptation in platforms,
parked), 0030 (where towns grow after rain) and campaign 0035 (MUNIC
instruments after rain, done) use `rain_exposure` for other outcomes;
ideas 0009-0011 read amendments and votes against mayoral races, never
against rain.

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| Legislators' speech after disasters in their district | partly explored outside | Gagliarducci, Paserman and Patacchini (2019, NBER w25835): members from hurricane-hit districts sponsor more green bills. Kaplan, Spenkuch and Yuan (2025, AEJ: Economic Policy) study news attention and House roll calls after disasters, not legislators' talk (corrected 2026-12-08: an earlier version said they found no rise in US Congress disaster talk) |
| Voters and disaster relief | explored outside | Healy and Malhotra (2009, APSR); Bechtel and Hainmueller (2011, AJPS) |
| Open-list deputies, base towns, speech metadata, amendments and votes after rain, Brazil | new, as far as found | idea 0035, "Literature" |

## Read before this runs

- **Kaplan, Spenkuch and Yuan (2025)**, "Pandering in the shadows: how
  natural disasters affect special interest politics", AEJ: Economic
  Policy 17(3): 441-470, doi:10.1257/pol.20230783 (working paper: CESifo
  WP 7408, 2018, "Natural disasters, moral hazard, and special interests
  in Congress"; published abstract checked on RePEc/IDEAS): disasters
  anywhere in the US draw news attention away from politics; news
  coverage of politics and of individual legislators falls, and House
  members vote with their special-interest donors' positions more often.
  It does not measure legislators' speech about disasters, nor disasters
  in their own districts, so it is not a null this campaign answers. Its
  relevance: a disaster can also lower voters' attention to what their
  deputy does. (Corrected 2026-12-08, as in idea 0035's "Literature": an
  earlier version called it the closest paper and the null this campaign
  answers.) Not asked (planner run).
- **Healy and Malhotra (2009)**, "Myopic voters and natural disaster
  policy", APSR 103(3). Not asked.
- **Ames (2001)**, *The Deadlock of Democracy in Brazil*: the base
  (dominance) idea behind the 5% rule. Not asked.
- **Bechtel and Hainmueller (2011)**, "How lasting is voter gratitude?",
  AJPS 55(4) (unverified here): the electoral return to flood relief,
  behind the 1 point bar for votes. Not asked.

## Steps and why

- **s1** (build task): `deputy_base_panel`. It links each deputy who sat
  in legislature 55, 56 or 57 to the TSE candidacy of the election before
  the term (civil name, then ballot name), finds the base towns with the
  5% rule, and writes one row per deputy, exploration-half base town and
  term year (2015-2024) with the speech mention (`camara_speech_towns`),
  the deputy's individual amendment payments in the year and the next
  (`cgu_amendments`, authors linked as in `amendments_panel`), the
  town's rain shock and drought (`rain_exposure`), the town's
  intermediate region (DTB 2024), and per pair the vote shares at t0 and
  t1 (CPF link in memory). Exploration-half rows only (see "New data").
- **s2** (pipeline run): the build. `self_repair: true`: the build has not
  met the real files before this campaign.
- **s3** (explore task): `explore/0035_base_gate.py`, written while s2
  runs. It recomputes idea 0035's g1 on the real rows (N, the shock share,
  F from the two fixed effects, the design effect from base deputies per
  town-year), with the base rate, spread and town-year ICC taken from the
  2011-2014 pre-period (legislature 54 deputies who ran in 2014, with
  their 2014 bases), so no 2015-2024 mention is read. It checks the deputy link and rain coverage, and
  computes the money and vote pre-checks for the report.
- **s4** (run): dies on k1-k4; s5 and s6 are then skipped.
- **s5** (explore task): `explore/0035_base_main.py`. Attention first
  (linear probability of a mention on the shock, pair and deputy-year
  fixed effects, two-way clustered), then money (any payment in t + 1),
  then votes (change in the deputy's town share on any shock in the term,
  deputy-term fixed effects). Reported only: the count form, intensity,
  drought, a lead placebo, the two declared splits (running again; top
  vote-getter towns), and for votes a descriptive split by whether the
  deputy responded.
- **s6** (run): dies if the attention design's realised MDE is above 25%
  of the base rate, if the 95% upper bound is below 25% of the base rate
  (a precise null: the idea's "against"), or if a number is not finite.

The `camara_speech_towns` build ran on 2026-12-07 (run 47922291993);
its record PR #903 has merged, so s2 can read its manifest on main.

## Kill rules and why

Power pre-check (idea 0035, "Power pre-check" and "Result of the power
gate"): smallest effect worth knowing, **25% of the base rate** of naming
a base town in a year (planner's wave 6 list, 2026-12-05: a quarter of
normal attention; corrected 2026-12-08: an earlier version added "the
size at which a null answers Kaplan, Spenkuch and Yuan for Brazil", but
that paper reports no null on legislators' talk, and the bar does not
rest on it). MDE at 80% power, 5% two-sided (2.8 x SE), from
non-outcome inputs: 0.167 of the base rate on national bases, F measured
at 1.536 (g1 passed, PR #882).

Profile of the gate's numbers before filing (note N018; 2026-12-07, run
by the designer on the bucket; treatment side, link counts and deputy-year
speech totals only, no 2015-2024 mention, money or vote read; the
2011-2014 pre-period mentions were read after k1's switch to them was
written):

- Deputy link: legislatures 55, 56 and 57 list 623, 613 and 648 distinct
  deputies; 619, 607 and 641 link (civil name, then ballot name), holding
  99.66%, 99.57% and 99.25% of their speeches. k2's bar is 90%.
- k1 on the exploration-half rows, with the link and base rules of s1:
  10,547, 9,581 and 8,920 base pairs (terms 2014, 2018, 2022); 98,352
  pair-years, 98,320 with a known shock; 82,156 with a deputy speech.
  On those: shock share 0.141, R² of the shock on pair and deputy-year
  fixed effects 0.596 (F 1.573), 3.03 base deputies per town-year.
- k1's pre-period inputs: 455 of the 671 legislature-54 deputies ran for
  deputy in 2014 and link; 7,489 exploration-half pairs, 26,370
  pair-years with a speech; base rate 0.0345, residual SD 0.1190 (ratio
  3.45; 2003-2010: 0.0452, 0.1646, ratio 3.64), town-year ICC 0.092 (deff
  1.186). **MDE 0.166 of the base rate** against k1's 0.25 (the idea's
  national projection: 0.167). k1 would kill only if the build's rows
  differ from this profile (F above about 2.37).
- k3 on the same rows: 98,320 of 98,352 pair-years (99.97%) have a known
  shock, before the speech filter; the bar is 95%.

- **s4 k1** `power.mde_share > 0.25`: the idea's g1 rule (front matter,
  first kill criterion) on the real rows; the library rule
  `power_mde_share` with its own threshold 0.25. N counts only pair-years
  whose deputy made a speech that year (the idea's base rate counts only
  those), which is stricter than the idea's N. **Changed 2026-12-07, before
  any outcome was read (planner's message):** the idea's 2003-2010 base
  rate, spread and ICC came from the worker w-speech's probe and no
  manifest-backed dataset on main holds 2003-2010 speeches
  (`camara_speeches` starts in 2011). k1 now reads them from the earliest
  pre-period on main, 2011-2014 (`pre_pair_years.parquet` of s1:
  legislature 54 deputies who ran for deputy in 2014, with their 2014
  bases). Those years precede every outcome year the main run reads
  (2015-2025). The idea's 2003-2010 numbers are reported beside them, for
  comparison only.
- **s4 k2** `link.speech_share_min < 0.90`: weighted by speeches, the unit
  the attention outcome sums (skill: measurement rules weigh what the
  analysis sums). The smallest of the three terms.
- **s4 k3** `coverage.shock_known_share < 0.95`: `rain_exposure` allows at
  most 5 towns without data, so a failure means a join problem.
- **s4 k4**, **s6 k3**: the library rule `finite`. At the gate it also
  guards k1, which writes 99 for an undefined MDE.
- **s6 k1** `power.mde_share > 0.25`: the library rule `power_mde_share`,
  realised: 2.8 x the larger of the two clustered SEs (deputy and
  intermediate-region-year, the idea's; deputy and town, referee R4) over
  the observed base rate.
- **s6 k2** `main.ci_high_share < 0.25`: the idea's "against" ("a rise in
  mentions near zero at a power that detects 25% of the base rate"): the
  effect is precisely below the size worth knowing.

The idea's second kill criterion, measurement g2 (at least 90% of speeches
with a town and state matched to an IBGE code), passed in the
`camara_speech_towns` build (run 47922291993, record PR #903): 0.9631 over
2011-2024, every year 0.943-0.988. Known limit, not changed: the exact-name
rule misses spelling variants of real towns (Cachoeiro do Itapemirim,
Campos de Goytacazes, São João do Meriti, Eldorado dos Carajás among the
most frequent unmatched strings), so mentions of those towns are
undercounted in every year alike.

Money and votes have no kill rule: attention is the primary outcome. Their
pre-checks (idea 0035: "from pre-period spread") are set now:

- **Money:** smallest effect worth knowing, 25% of the base rate of any
  payment in t + 1 (the same quarter-of-normal reasoning as attention).
  Spread from `paid_now_any`, the shock year's own payments, never split
  by shock; F and the design effect as for attention. Powered if the MDE
  share is at most 0.25.
- **Votes:** smallest effect worth knowing, 1 percentage point of the
  deputy's town vote share (a seventh of the roughly 7 point return to the
  incumbent party in flooded districts after the 2002 Elbe flood,
  Bechtel and Hainmueller 2011, unverified here). Spread: sqrt(2) times
  the within-deputy spread of the t0 share (the election before the term).
  Powered if the MDE is at most 1 point.

A money or vote result whose pre-check fails is reported as
"underpowered, reported only", never as a test.

**R-RULES.** Every rule, threshold and measure choice above was set
before any number it reads was computed; k1's switch to the 2011-2014
pre-period (above) was made before any 2011-2014 number was seen. Read
before filing: the idea's 2003-2010 probe numbers, the `camara_speech_towns` manifest notes (match
counts over all speeches, no shock), and the profile above (link counts,
pair-year counts, the shock's share and R², no outcome). No mention,
payment or vote of 2015-2026 was read. No p-value rule.

Choices set now, before any outcome (flagged so the reviewer sees them):
the term shock for votes runs January t0 + 1 to September t0 + 4 (the month
before the election), and for t0 = 2022 only to December 2024, where
`rain_monthly` ends; the intermediate region (DTB 2024) stands in for the
mesoregion, which DTB 2024 no longer lists; the money outcome is any
payment (reais and Pix reported).

## Budget and why

`budget.py` timed out on 2026-12-07 (it reads the GitHub history); sized
from campaign 0034, the same shape (a build, its run, a gate and a main
run).

- `max_tasks` 3, `max_explore_runs` 2, `max_pipeline_runs` 1: the six
  steps.
- `max_model_jobs` 24: 9 for the build (seven inputs, three links), 5 for
  each explore task, 3 for one repair of s2 if it is needed, 2 spare.
- `end_by` 2026-12-28: 21 days, room to wait for a free active slot (the
  campaign starts as draft).

Forks: none. Idea 0035 lists no variants; the drought shock, intensity,
the count form and the two splits are reported in s5 instead.

## New data

- `deputy_base_panel` (build, s1-s2): from public TSE, Câmara, CGU, IBGE
  and CHIRPS files already acquired or built (`tse_general`,
  `camara_deputies`, `camara_speeches_54` to `_57`, `camara_speech_towns`,
  `cgu_amendments`, `rain_exposure`, `municipalities`,
  `ibge_municipalities`). Under 0.5 GB. **No identifier is written:**
  names (Câmara, TSE, CGU authors) and CPFs are used in memory only for the
  links (AGENTS.md, "Personal identifiers"); the output holds the Câmara's
  numeric deputy id of public officials, as `camara_speech_towns` does.
  **Exploration half only:** a build that writes a sealed folder needs a
  line in `tests/test_split.py`, which is code-owned, so a campaign task
  cannot add one. An owner build adds the confirmation half before any
  registration.

## What would change the plan

- **k1 met:** the real shocks are more clustered within bases than the
  national probe found (F above about 2.37), or fewer deputy-years have a
  speech. The idea's one redesign (2011-2014 added, 2010 bases) needs the
  2010 munzona file and would be a new campaign.
- **k2 met:** the name link fails for a term; a link by the Câmara API's
  state field would need a re-acquire.
- **s6 k2 met (precise null):** counts against the idea (corrected
  2026-12-08: an earlier version added "as Kaplan, Spenkuch and Yuan found
  for the US"; they report no such result); the idea goes to `dead` or `parked`
  for attention, whatever money and votes show.
- **Attention rises but money and votes do not:** talk without money;
  the report should say whether money was powered.
- **The lead placebo is as large as the effect:** deputies were already
  naming towns that were about to be hit (persistent rain regions); the
  result is not usable.

## Provenance

Decided by the planner under Gabriel's delegation of 2026-12-03, extended
2026-12-05 (briefs w-speech, 2026-12-06, and w-speechcamp, 2026-12-07):

- the question, the unit, the base rule, the shock, the outcomes and their
  order, the comparison and clustering, the 25% bar and the two kill
  criteria g1 and g2, all as fixed in idea 0035;
- the gate as g1 recomputed on the real rows plus coverage; no forks;
  the build as task s1 with exploration-half output only;
- k1's base rate, spread and ICC from the 2011-2014 pre-period, because
  the 2003-2010 rows are not on main (planner, 2026-12-07);
- status `active`, set by the planner on 2026-12-07 under Gabriel's
  delegation of 2026-12-07, after #903 merged and with a slot free.

Suggested by the designer (w-speechcamp), within the brief:

- N of k1 restricted to deputy-years with a speech (stricter);
- the deputy link (civil name, then ballot name) and the 90% speech-share
  bar of k2; the 95% rain-coverage bar of k3;
- the realised-MDE rule (s6 k1) and the precise-null rule (s6 k2) from the
  idea's "against", both with the larger of two clustered SEs;
- the money and vote pre-checks: their smallest effects (25% of the base
  rate; 1 point), their spreads and their report-only status;
- the vote term window, the intermediate region for the mesoregion, and
  any payment as the money outcome;
- `self_repair: true`, the budget and `end_by` 21 days.

Builds dry-run: none possible before the campaign (s1 writes the build);
`self_repair: true` is the fallback, as the skill advises. The link rule
and the k1 inputs were profiled on the real files instead (above).
