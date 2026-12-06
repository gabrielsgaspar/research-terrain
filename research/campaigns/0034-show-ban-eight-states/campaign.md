---
id: "0034"
title: "The ban on paid shows before elections, in seven new states: does it cut town show payments or move them earlier, in municipal and in general election years? (post hoc)"
status: draft            # the planner activates it once mides_shows (#860) and mides_commitment_counts (#857) are recorded
idea: "0034"
owner: gabrielsgaspar
created: 2026-12-06
end_by: 2026-12-27
budget:
  max_tasks: 3
  max_explore_runs: 2
  max_pipeline_runs: 1
  max_model_jobs: 20
referee_not_applicable_ok: [R5]
self_repair: true
datasets:
  - name: mides_shows_panel
    source: "built from mides_shows and mides_commitment_counts (World Bank MiDES via Base dos Dados) and the two exploration lists; exploration half only"
    licence: "as its sources: Base dos Dados lists no licence for the table; MiDES is published by the World Bank; only counts and estimates are published"
    max_size_gb: 0.5
    identifiers: none
steps:
  - id: s1
    kind: task
    type: build
    draft: drafts/s1.md
    allowed_paths:
      - data/catalog.yaml
      - data/contracts/mides_shows_panel.md
      - src/terrain/builds/mides_shows_panel.py
      - pipeline/build/mides_shows_panel.py
      - tests/test_build_mides_shows_panel.py
    after: []
  - id: s2
    kind: pipeline_run
    stage: build
    target: mides_shows_panel
    dataset: mides_shows_panel
    after: [s1]
  - id: s3
    kind: task
    type: explore
    draft: drafts/s3.md
    allowed_paths:
      - explore/0034_showban_gate.py
      - tests/test_explore_showban_gate.py
    after: [s1]
  - id: s4
    kind: explore_run
    script: 0034_showban_gate
    after: [s2, s3]
    kill_rules:
      - id: k1
        says: "Fewer than 1,500 exploration-half municipal-election town-windows in the seven fresh states where the town reports commitments in all 36 months of its own window"
        field: coverage.town_windows_municipal
        op: "<"
        value: 1500
        confirmed: true
      - id: k2
        says: "The minimum detectable municipal-election-year January-June excess in show payments, from non-election years only (campaign 0020's gate formula), is above 10% of the non-election-year January-June mean"
        field: power.mde_share
        op: ">"
        value: 0.10
        confirmed: true
      - id: k3
        says: "In Paraná's exploration half, MiDES show payments built with idea 0034's rule number less than 80% or more than 125% of tcepr_shows_panel's in the same town-years of 2015-2017 and 2023-2025"
        field: measure.pr_outside
        op: "=="
        value: 1
        confirmed: true
      - id: k4
        says: "Among dated non-election-year show payments in the fresh states, less than 70% of their reais have the show in the commitment month or the month either side"
        field: dating.share_within_1m
        op: "<"
        value: 0.70
        confirmed: true
      - id: k5
        says: "Some gate number (power, measure or dating) is not a finite number"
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
      - explore/0034_showban_main.py
      - tests/test_explore_showban_main.py
    after: [s4]
  - id: s6
    kind: explore_run
    script: 0034_showban_main
    after: [s5]
    kill_rules:
      - id: k1
        says: "The realised minimum detectable effect of the pre-cutoff or the displacement term in municipal-election windows is above 10% of the baseline"
        field: power.mde_share
        op: ">"
        value: 0.10
        confirmed: true
      - id: k2
        says: "Some main-run estimate, standard error or p-value is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
---

# 0034: The ban on paid shows before elections, in seven new states (post hoc)

## Question

Electoral law bars publicly paid artistic shows at inaugurations in the
three months before any election (Lei 9.504/1997, art. 75). Do town halls
in seven states never read before (MG, SP, RS, CE, PB, PE, RJ) commit more
show payments before the cutoff (`pre`, January-June) and fewer after it
(`disp`, July-September) in election years, against their odd-year
neighbours? Is the year's total lower (the ban cuts spending), the same
(it only moves it) or higher? And is the pattern different in general
election years, where the ban also binds but the mayor is not on the
ballot? Idea 0034 (`research/ideas/0034-show-ban-eight-states.md`) fixes
the periods, windows, model, signs and every rule below. Exploration half
only (decisions 0001 and 0011).

**Post hoc (R-POSTHOC).** The idea was formed after campaigns 0020 and
0028 read exploration-half results on the same question in Paraná. Its
results can only become findings on the confirmation half. Paraná rows
enter only the measure check k3 (town-year totals of payments, no period,
no treatment). It takes the one post-hoc slot freed by campaign 0032.

## Already known

Repository scan (`novelty_scan.py` MiDES, "art. 75", "show ban", shows,
cutoff; 2026-12-06): idea 0034 itself; idea 0019 and campaign 0020, idea
0027 and campaign 0028 (Paraná only, the source of the post-hoc label);
idea 0015 (fees, not timing). No web find newer than the idea's check.

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| Show payments around the art. 75 cutoff, Paraná | explored (this half) | campaigns 0020 and 0028 |
| The same in seven other states, from MiDES | new | no record reads MiDES before idea 0034 |
| General election years as a second treated arm | new | idea 0034, "Does art. 75 apply in general-election years?" |
| Pre-election bans and credit claiming in Brazil | partly explored | Bueno (2023, AJPS, doi:10.1111/ajps.12688) |
| Spending brought ahead of LRF and electoral rules | partly explored | Ferreira (2024, UnB thesis, with Bugarin) |

What this campaign adds: the Paraná question on about nine times as many
town-windows, in states nobody has read, and the ban separated from the
mayor's own race by the general-election arm.

## Read before this runs

- **Bueno (2023)**, *American Journal of Political Science*,
  doi:10.1111/ajps.12688, on the same law's pre-election ban on credit
  claiming (Minha Casa Minha Vida). The closest paper and the source of the 10%
  effect worth knowing. Not asked (planner run).
- **Ferreira (2024)**, doctoral thesis, Universidade de Brasília (with
  Mauricio Bugarin),
  https://repositorio.unb.br/bitstream/10482/49437/1/2024_DeboraCostaFerreira_TESE.pdf
  (unverified). Not asked.
- **Drazen and Eslava (2010)**, "Electoral manipulation via voter-friendly
  spending", *Journal of Development Economics* 92(1). Not asked.

## Steps and why

- **s1** (build task): `mides_shows_panel`, a new build from the two MiDES
  acquires. It applies idea 0034's payment rule (show verdict, element 36
  or 39 or subfunction 392, not fully annulled), counts payments per town
  and month, marks each town-month reported or not from
  `mides_commitment_counts`, and marks each town-window (E-1, E, E+1)
  covered only if all 36 of its own months are reported. It writes only
  exploration-half rows (see "New data").
- **s2** (pipeline run): the build. `self_repair: true`: the build has not
  met the real files before this campaign (N007: the acquires are already
  split off and recorded).
- **s3** (explore task): `explore/0034_showban_gate.py`. Counts and design
  numbers only: covered town-windows (k1), the power of the municipal
  `pre` contrast from the odd neighbour years only (k2), the Paraná measure
  check against `tcepr_shows_panel` (k3) and date alignment in odd years
  (k4). It compares no election-year month with anything. It is written
  while s2 runs (both come after s1).
- **s4** (run): dies on k1-k5; s5 and s6 are then skipped.
- **s5** (explore task): `explore/0034_showban_main.py`. Campaign 0020's
  Poisson model per arm (municipal, general), the municipal-minus-general
  difference from a stacked fit, the eligible-minus-term-limited contrast
  and the Northeast split (both reported only).
- **s6** (run): dies if the realised MDE of `pre` or `disp` in the
  municipal arm is above 10% of the baseline, or an estimate is not
  finite.

Forks: none, by the planner's decision (brief w-showcamp, 2026-12-06): a
vetted single test of a post-hoc replication; a variant chosen after the
gate would be another forking path.

## Kill rules and why

Power pre-check (idea 0034, "Power pre-check"): the smallest effect worth
knowing is 10% of the baseline count, from Bueno (2023)'s pre-ban rise
under the same law. From Paraná's same-design gate scaled to 3,714
municipal town-windows, the MDE share is about 0.063 (gate formula) and
0.047 (realised); it stays at or below 0.10 only with at least 1,493
covered town-windows and a baseline of at least 0.74 payments per
town-window. k1 and k2 recompute these on the real rows.

- **s4 k1** `coverage.town_windows_municipal < 1500`: each town-window
  is judged on its own 36 months (E-1, E, E+1), so the 2024 window is
  judged on 2023-2025 coverage alone. Counted before the cell rule (a
  state-arm with fewer than 30 covered town-windows leaves the fits).
- **s4 k2** `power.mde_share > 0.10`: campaign 0020's formula, MDE =
  2.8 x sqrt(0.75 s^2 / N) / mean, from January-June payments of E-1 and
  E+1 only, municipal arm, kept cells.
- **s4 k3** `measure.pr_outside == 1`: the text rule was written on
  Paraná's TCE-PR descriptions; on Paraná's MiDES copy, the payment count
  over the same exploration town-years must be within 80%-125% of
  `tcepr_shows_panel`'s.
- **s4 k4** `dating.share_within_1m < 0.70`: as campaign 0020's k3; the
  outcome dates a payment by its commitment month, the law bites on the
  show date. Odd years only, weighted by reais.
- **s4 k5** and **s6 k2**: the library rule `finite`.
- **s6 k1** `power.mde_share > 0.10`: the library rule `power_mde_share`
  with idea 0034's threshold 0.10 (not the library's 0.25), on the larger
  of exp(2.8 x se) - 1 for `pre` and for `disp`.

No p-value rule, so no rule stops a valid design by chance.

**R-RULES.** Every threshold was set in idea 0034 before any MiDES number
was seen. Read since, non-outcome only: the two acquire manifests (record
PRs #860 and #857): rows written per state and per year, verdict and
element counts per state, and town-months per year of the commitment
counts. No payment count by month, period or town was read.

## Budget and why

`budget.py` (2026-12-06) suggests 3 tasks, 2 runs, 1 pipeline run and 15
model jobs.

- `max_tasks` 3, `max_explore_runs` 2, `max_pipeline_runs` 1: the six
  steps.
- `max_model_jobs` 20: 7 for the build (it reads new data), 5 for each
  explore task, 3 for one repair of s2 if it is needed.
- `end_by` 2026-12-27: 21 days, room to wait for a free active slot (the
  campaign starts as draft).

## New data

- `mides_shows_panel` (build, s1-s2): from `mides_shows` (185,992 rows
  written, run 47673835456, record PR #860) and `mides_commitment_counts`
  (530,196 town-months, run 47673830579, record PR #857). No identifier:
  the acquire never wrote the description, and the panel carries none of
  the label columns. **Exploration half only:** a build that writes a
  sealed folder needs a line in `tests/test_split.py`, which is
  code-owned, so a campaign task cannot add one. Confirmation-half rows
  are not written by this build; an owner build adds them (with the
  sealed line) before any registration.
- Read as built: `tcepr_shows_panel` (k3 only), `mayor_incumbency_panel`
  (the reported eligibility contrast).

Facts from the acquire notes that shape the design (counts only):

- **PE and SC have no written row:** all 34,469 (PE) and 6,832 (SC) rows
  received fell below the R$ 5,000 floor on `valor_inicial`, though the
  query kept them for `valor_final` reaching it (why is not checked). The build treats a state with no row as not
  measured, so PE leaves the municipal and general arms and SC the general
  arm. A re-acquire that falls back to `valor_final` would bring them back
  (the build reads the newest manifest), at about 87 GB of BigQuery scan.
- Every other state has a parsed element on more than half its rows, so
  all use the element rule (none falls back to the text rule alone).
- Commitment counts by year (town-months / 12): about 812 towns in
  2003-2007 (RS, PB, RJ), 1,450-1,810 in 2008-2012 (plus SP, then CE),
  about 3,070 in 2014-2020 (all nine), and about 1,250 in 2024-2025 (MG
  and PR only). So the 2024 municipal window is MG's alone, and SP's data
  start in 2008, not 2005.

## What would change the plan

- **k1 met:** too few fully reported windows; a re-acquire for PE and SC,
  or a coverage rule on fewer months, would be a new campaign.
- **k3 met:** MiDES's copy of Paraná does not match TCE-PR's own files, so
  the payment rule does not transfer; the report should say which side has
  more.
- **`disp` negative in both arms and `pre` larger in municipal years:**
  the pre-cutoff rise is the mayor's own race (or LRF art. 42), not the
  ban. Post hoc, so it goes to the confirmation list only.
- **No `disp` drop in either arm:** the ban does not bind on measured
  spending (it covers inaugurations only).
- **The World Cup** sits in the general arm only (June-July), so the
  difference near the cutoff can carry it; the four-period split shows
  where.

## Provenance

Decided by the planner under Gabriel's delegation of 2026-12-03, extended
2026-12-05 (briefs w-showban, 2026-12-05, and w-showcamp, 2026-12-06):

- the question, the states, the arms, the windows, the periods, the model,
  the payment rule and the coverage rule, as fixed in idea 0034 before any
  MiDES number was seen;
- kill rules k1-k4 of the gate and k1 of the main run, with their
  thresholds (1,500 town-windows, 0.10, 80%-125%, 0.70, 0.10), as in the
  idea's front matter; `finite` from the library;
- no forks (the brief; the idea's sketch had one spec fork at the main
  run, dropped by the planner);
- `self_repair: true` (the idea's sketch);
- status `draft` (the planner activates it once PRs #860 and #857 merge);
- k1 judged per window on each window's own 36 months (the planner's
  message of 2026-12-06, after the commitment counts fell after 2021); no
  threshold changed.

Suggested by the designer (w-showcamp), within the brief:

- the build as task s1 with exploration-half output only (the sealed line
  in `tests/test_split.py` is owned);
- a state with no row in `mides_shows` is not measured (PE and SC today);
  set after reading the acquire's per-state row counts, which hold no
  outcome;
- k3 as one 0/1 field (`measure.pr_outside`) for the two-sided band;
- k1 counted before the 30-town-window cell rule, as the idea words it;
- k2 and the main run's MDE on the municipal arm, the arm the idea's main
  rule names; the general arm and the difference reported;
- payments counted by the commitment's `ano` and `mes`, the same month key
  as the coverage counts;
- the eligibility contrast read in the main script from
  `mayor_incumbency_panel`, not carried by the build;
- `end_by` 21 days.

Builds dry-run: none possible before the campaign (s1 writes the build);
`self_repair: true` is the fallback, as the skill advises.
