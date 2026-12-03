---
id: "0020"
title: "Shows before the three-month cutoff: does the electoral timing rule move Paraná towns' show spending earlier in election years, or add to it?"
status: active
idea: "0019"
owner: gabrielsgaspar
created: 2026-12-03
end_by: 2026-12-17
budget:
  max_tasks: 2
  max_explore_runs: 2
  max_pipeline_runs: 0
  max_model_jobs: 10
referee_not_applicable_ok: [R4, R5]
self_repair: false
forks:
  max_forks: 3
  per_point: 2
  max_new_datasets: 1
  max_steps_per_fork: 4
  types: [transform, sample, spec, measure, question]
  max_question_forks: 1
  on: [killed, survived]
  fork_points: all
  budget:
    max_tasks: 6
    max_explore_runs: 4
    max_pipeline_runs: 4
    max_model_jobs: 27
datasets: []
steps:
  - id: s1
    kind: task
    type: explore
    draft: drafts/s1.md
    allowed_paths:
      - explore/0019_timing_gate.py
      - tests/test_explore_timing_gate.py
    after: []
  - id: s2
    kind: explore_run
    script: 0019_timing_gate
    after: [s1]
    kill_rules:
      - id: k1
        says: "Fewer than 100 exploration-half towns have show payments in both 2016 and 2024"
        field: k1.towns_2016_2024
        op: "<"
        value: 100
        confirmed: true
      - id: k2
        says: "The minimum detectable January-June election-year excess, from non-election years only, is above 25% of the non-election-year January-June mean"
        field: power.mde_share
        op: ">"
        value: 0.25
        confirmed: true
      - id: k3
        says: "Less than 70% of the reais of dated non-election-year show payments have the show within one month of the commitment month"
        field: k3.share_within_1m
        op: "<"
        value: 0.70
        confirmed: true
    on_kill: skip_dependents
  - id: s3
    kind: task
    type: explore
    draft: drafts/s3.md
    allowed_paths:
      - explore/0019_timing_main.py
      - tests/test_explore_timing_main.py
    after: [s2]
  - id: s4
    kind: explore_run
    script: 0019_timing_main
    after: [s3]
    kill_rules:
      - id: k1
        says: "The minimum detectable effect at 80% power (5%, two-sided) is above 25% of the outcome's baseline mean"
        field: power.mde_share
        op: ">"
        value: 0.25
        confirmed: true
      - id: k2
        says: "Some estimate, standard error or p-value is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
---

# 0020: Shows before the three-month cutoff

## Question

Electoral law bars publicly paid shows at inaugurations in the three
months before the vote (Lei 9.504/1997, art. 75). Do Paraná town halls
commit more show payments just before that cutoff in municipal election
years (2016 and 2024), fewer after it, and more over the whole year? And
is the pattern larger where the mayor may run again than where the mayor
is term-limited (Ferraz and Finan 2011)? Idea 0019
(`research/ideas/0019-show-timing.md`) declares the periods, the
comparison and the signs before any outcome is read. Exploration half
only (decisions 0001 and 0011).

Why economists would care: it tests whether a legal timing rule removes a
political budget cycle or only moves it in time, like bunching at a notch,
on the most visible kind of local spending.

## Already known

Repository scan (`.claude/skills/campaign-design/scripts/novelty_scan.py`
on budget cycle, electoral cycle, election year, bunching, 9.504, cutoff,
shows, political budget; 2026-12-03): no record studies the timing of
spending around the cutoff. Idea 0015 and campaign 0018 use the same panel
for fee gaps within artist, a different question. Web searches of the same
day (unverified):

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| Political budget cycles in Brazilian municipalities | explored | Meneguin (Cadernos de Finanças Públicas); Revista Ambiente (UFRN), municipalities above 50,000 people, 2000-2016 |
| Spending brought forward ahead of end-of-term and electoral rules | partly explored | Ferreira (2024, UnB doctoral thesis, with Bugarin) |
| Show spending in election years | partly explored (press) | TCE-MG reports (2024); Agência Pública (May 2026) on São Paulo in September 2024 |
| Monthly show payments around the art. 75 cutoff, eligible against term-limited mayors | new, as far as found | no study found |

What this campaign adds: a monthly test of bunching, displacement and the
yearly excess around the cutoff, with the re-election contrast.

## Read before this runs

- **Ferreira (2024)**, doctoral thesis, Universidade de Brasília
  (with Mauricio Bugarin),
  https://repositorio.unb.br/bitstream/10482/49437/1/2024_DeboraCostaFerreira_TESE.pdf
  (closest; unverified). Spending brought forward ahead of the end-of-term
  rules of the LRF and the Electoral Law. Gabriel: not asked (four steps).
- **Ferraz and Finan (2011)**, "Electoral Accountability and Corruption:
  Evidence from the Audits of Local Governments", *AER* 101(4). The
  re-election contrast. Gabriel: not asked.
- **Kleven (2016)**, "Bunching", *Annual Review of Economics* 8. Gabriel:
  not asked.

## Steps and why

- **s1** (explore task): `explore/0019_timing_gate.py`. Counts and
  design numbers only: towns with show payments in 2016 and 2024 (k1), the
  power of the pre-cutoff contrast from non-election years only (k2), and
  how close the show date is to the commitment month in non-election years
  (k3). Cheapest kill first: every gate rule in one run, before the main
  script is written.
- **s2** (run): dies on any of k1-k3; then s3 and s4 are skipped
  (`skip_dependents`), but the run is still a fork point, so a surviving
  fork can adopt s3-s4 (decision 0015).
- **s3** (explore task): `explore/0019_timing_main.py`. Each election
  year against its neighbouring years (2015-2017, 2023-2025), town x month
  counts by Poisson and ln(1 + reais) by OLS, three partitions of the
  election year (total; pre-cutoff, displacement, after; early, bunching,
  displacement, after), errors clustered by town; the eligible against
  term-limited contrast; single-show payments and 2020 as checks, never
  pooled.
- **s4** (run): dies if the realised precision of the pre-cutoff excess is
  too low or an estimate is not finite. A fork point.

No data step: `tcepr_shows_panel` was built before this campaign (run
47147408030, manifest PR #574), so `self_repair` does not apply.

## Kill rules and why

- **s2 k1** `k1.towns_2016_2024 < 100` (the planner's): exploration-half
  towns with at least one show payment (`vl_net` > 0, any verdict)
  committed in 2016 and at least one in 2024. With fewer, the within-town
  comparison rests on too few towns for clustered errors. About 200
  exploration-half towns are in the panel.
- **s2 k2** `power.mde_share > 0.25` (the planner's threshold; formula
  suggested by the designer): from the January-June counts of the
  non-election years 2015, 2017, 2023 and 2025 only, the MDE of the
  window estimator, 2.8 x sqrt(0.75 x s^2 / N), over the non-election
  January-June mean (formula in `drafts/s1.md`). It ignores that a town
  appears in both windows, so it is a little optimistic; s4 k1 checks the
  realised precision.
- **s2 k3** `k3.share_within_1m < 0.70` (the planner's, replacing the
  brief's first k3; see Provenance): the outcome dates a payment by its
  commitment month, but the law bites on the show's date. If most dated
  payments are committed far from the show, the monthly outcome does not
  measure timing. Read on non-election years only, weighted by reais.
- **s4 k1** `power.mde_share > 0.25`: the library rule `power_mde_share`,
  applied to the realised town-clustered standard error of the
  pre-cutoff count coefficient: exp(2.8 x se) - 1. It reads no estimate.
- **s4 k2** `estimates.finite != true`: the library rule `finite`.

No p-value rule, so no rule stops a valid design by chance.

## Budget and why

`scripts/budget.py` (2026-12-03) suggests 2 tasks, 2 runs and 10 model
jobs.

- `max_tasks` 2: the two task steps.
- `max_explore_runs` 2: the two run steps.
- `max_pipeline_runs` 0: no data step.
- `max_model_jobs` 10: two tasks at about 3 jobs each (the median), plus
  one fix round (2 jobs) each. The brief said about 8; 10 leaves room for
  one fix round in each task.
- `end_by` 2026-12-17: 14 days. The script's estimate is 5 days; the rest
  leaves room for waiting on a free active slot, forks and a blocked step.

Forks (the brief: `max_forks` 3, `fork_points: all`): the same envelope as
campaign 0018, the skill's defaults scaled to about 3/5: `per_point` 2,
`max_new_datasets` 1, `max_steps_per_fork` 4, all five types, one question
fork; fork budget `max_tasks` 6, `max_explore_runs` 4, `max_pipeline_runs`
4, `max_model_jobs` 27. When a budget runs out, nothing new starts and the
tick files the close-out.

## New data

None. `tcepr_shows_panel` (`data/contracts/tcepr_shows_panel.md`), built
from TCE-PR open data, holds no identifier.

## What would change the plan

- **The cutoff binds only part of show spending.** Art. 75 bars shows at
  inaugurations; festival shows stay legal after the cutoff. A null on
  displacement may mean the rule rarely binds, not that there is no cycle.
- **The LRF's art. 42** bars obligations that cannot be paid within the
  term from 1 May of the election year, the start of the bunching window.
  A drop in May-June would point to it rather than to the electoral rule.
- **First year of a term.** The later neighbour (2017, 2025) is a new
  mayor's first year; if new mayors spend less on shows, the yearly excess
  is overstated. The report should say so.
- **COVID and 2020.** 2020's window is inside the COVID months; its check
  is descriptive only.

## Provenance

Decided by the planner under Gabriel's delegation of 2026-12-03 (the
brief for this campaign and the planner's answer to the designer's
question of the same day):

- the data (`tcepr_shows_panel` only, no new data, no BigQuery, no
  labels), the outcomes (count of show payments per town and month by
  Poisson with `terrain.poisson.fepois`, ln(1 + reais)), the commitment
  month (`dt_empenho`), errors clustered by town;
- the periods: bunching the two months before the cutoff, displacement
  the three months after it to the vote, and the yearly excess;
- the second contrast, re-election-eligible against term-limited mayors;
- every payment of any verdict, with single-show payments as a stated
  second check;
- the main estimate on 2016 and 2024 (cutoffs 2 July and 6 July); 2020
  (cutoff 15 August, COVID months) reported separately and never pooled;
- k1 (fewer than 100 towns with shows in both 2016 and 2024), k2 (MDE
  above 25% of the non-election January-June mean, from non-election
  spread only), and k3 as replaced (below); the main run's rules from the
  kill-rule library (`power_mde_share`, `finite`);
- four steps, `fork_points: all`, `max_forks` 3, `end_by` 2026-12-17;
- the change to k3. The brief's k3 (stop if campaign 0018's gate kills
  the show measure) fired on record #580: the single-show share of reais
  was 69.1% against 80%. That rule was a proxy for fee comparisons within
  artist; this idea counts every show-type payment. The planner replaced
  it, before any outcome of idea 0019 was read, with the measure check
  above (70% of dated non-election-year reais within one month).

Suggested by the designer (w-timing), confirmed by the planner under
Gabriel's delegation of 2026-12-03:

- each election year compared with its two neighbouring years, with a
  linear trend per window in place of the brief's year fixed effects,
  because year fixed effects absorb the yearly total the brief asks for;
- nominal reais (the panel has no price index; the trend within a window
  takes out inflation);
- the 2020 periods (early January-May, bunching June-July, displacement
  August-October, after November-December);
- the k2 formula and the k3 window of one month either side;
- the fork envelope and its budget copied from campaign 0018;
  `max_model_jobs` 10; `referee_not_applicable_ok: [R4, R5]`, as in
  campaign 0018, because the gate makes no estimate (the main run's
  referee should still rate R4).

Seen before this design: campaign 0018's records (#574, #580) list
exploration-half show rows per year, election years included. The
designer and the planner saw these yearly totals. No monthly count, no
reais by period and nothing by eligibility was seen.

Closest paper: Ferreira (2024), unverified. The campaign has four steps,
so Gabriel was not asked whether he has read it (skill, stage 3).

Builds dry-run: none needed. The campaign builds nothing; the panel it
reads was built on a GitHub runner (run 47147408030) and read by campaign
0018's gate (run 47175180511).
