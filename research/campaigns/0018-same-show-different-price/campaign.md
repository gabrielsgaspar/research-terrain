---
id: "0018"
title: "Same show, different price: does the gap in fees Paraná towns pay for the same artist follow election incentives, unmonitored money or buyer capacity?"
status: active
idea: "0015"
owner: gabrielsgaspar
created: 2026-12-03
end_by: 2026-12-17
budget:
  max_tasks: 2
  max_explore_runs: 2
  max_pipeline_runs: 0
  max_model_jobs: 14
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
datasets:
  - name: tcepr_shows
    source: "TCE-PR (Tribunal de Contas do Estado do Paraná), Portal Informação para Todos yearly zips 2013-2025, https://pit.tce.pr.gov.br/Arquivos/<year>_PIT_TodosArquivos.zip; de-identified in the acquire (data/contracts/tcepr_shows.md)"
    licence: "TCE-PR Dados Abertos - Regras de Utilização: public data, free for any purpose within the law; no named licence"
    max_size_gb: 0.5
    identifiers: none
  - name: tcepr_shows_panel
    source: "built from tcepr_shows, municipalities, mayor_incumbency_panel, cgu_amendments and ibge_population_annual; split by half"
    licence: "as its sources (TCE-PR open data, IBGE, TSE, CGU)"
    max_size_gb: 0.5
    identifiers: none
steps:
  - id: s1
    kind: task
    type: explore
    draft: drafts/s1.md
    allowed_paths:
      - explore/0015_shows_gate.py
      - tests/test_explore_shows_gate.py
    after: []
  - id: s2
    kind: explore_run
    script: 0015_shows_gate
    after: [s1]
    kill_rules:
      - id: k1
        says: "One-show commitments hold less than 80% of the reais of exploration-half single-show attempts (artist, date and fee present)"
        field: k1.share_single
        op: "<"
        value: 0.80
        confirmed: true
      - id: k2
        says: "Fewer than 100 artists have at least 5 public shows within 12 consecutive months in the exploration half"
        field: k2.artists_5_in_12
        op: "<"
        value: 100
        confirmed: true
      - id: k3
        says: "Commitments matched to an IBGE municipality hold less than 95% of the reais"
        field: k3.matched_share
        op: "<"
        value: 0.95
        confirmed: true
      - id: k4
        says: "The design cannot detect a 10% election-year premium: MDE of D1 at sigma 1.283 above ln 1.10"
        field: power.mde_sigma_1283
        op: ">"
        value: 0.09531
        confirmed: true
    on_kill: skip_dependents
  - id: s3
    kind: task
    type: explore
    draft: drafts/s3.md
    allowed_paths:
      - explore/0015_shows_main.py
      - tests/test_explore_shows_main.py
    after: [s2]
  - id: s4
    kind: explore_run
    script: 0015_shows_main
    after: [s3]
    kill_rules:
      - id: k1
        says: "Realised power too low: 3.53 x the buyer-clustered SE of D1 is above ln 1.10"
        field: main.d1_realised_mde
        op: ">"
        value: 0.09531
        confirmed: true
      - id: k2
        says: "Some estimate, standard error or p-value of the main run is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
---

# 0018: Same show, different price

## Question

When two town halls hire the same artist in the same month, they buy the
same service, so a gap between their fees is overpayment by one of them.
This campaign asks whether such gaps, among Paraná's municipalities in
2013-2025, follow election incentives (re-election-eligible against
term-limited mayors before the vote), unmonitored money (federal Pix
transfers), middlemen and no-bid contracts (active waste), or buyer
capacity (population and revenue; passive waste), in the sense of
Bandiera, Prat and Valletti (2009). Idea 0015
(`research/ideas/0015-same-show-different-price.md`): every driver, its
sign, the windows and the measurement rules are declared there before any
fee is read. Exploration half only (decisions 0001 and 0011).

Why economists would care: a show by a named artist in a given month is
about as identical as a public purchase gets, and it is bought without a
tender (inexigibilidade), so the dispersion of fees is a clean measure of
waste in public procurement, and the drivers split it into active and
passive waste.

## Already known

Repository scan (`.claude/skills/campaign-design/scripts/novelty_scan.py`
on show, shows, artist, cache, procurement, empenho, inexigibilidade,
festividades, licitacao; 2026-12-03): no earlier record touches the idea
(only idea 0015 and this file match beyond the generic word "show"). Web
searches of the same day.

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| Active and passive waste, generic goods, Italian public bodies | explored | Bandiera, Prat and Valletti (2009), AER 99(4) |
| Price dispersion for identical items across public buyers (Russia) | explored | Best, Hjort and Szakonyi (2023), AER 113(8) |
| Re-election incentives and corruption, Brazilian mayors | explored | Ferraz and Finan (2011), AER 101(4) |
| Municipal spending on shows in Minas Gerais and Paraná | partly explored (descriptive) | TCE-MG "Shows artísticos municipais" panel and audit (2026); TCE-PR "Painel de Gastos com Eventos Municipais" (2026); De Olho nos Ruralistas, "Farras" (2026) (web, unverified) |
| Within-artist fee dispersion and its drivers | new as far as found | no study found (web, unverified) |
| Pix money and its use in this repository | explored for other outcomes | ideas 0009-0013 |

What this campaign adds: the first within-artist-and-month comparison of
public fees, with drivers declared in advance.

## Read before this runs

- **Best, Hjort and Szakonyi (2023)**, "Individuals and Organizations as
  Sources of State Effectiveness", *AER* 113(8), 2121-2167,
  https://doi.org/10.1257/aer.20191598 (closest). The October 2019
  working-paper text, extracted by Claude Code on 2026-12-03, gives the
  value the power rule reads: "After controlling for the good being
  purchased and the month of the purchase, the standard deviation of log
  unit prices is 1.283" (section 4.3); the AER version was not checked.
  Gabriel, 2026-12-03: "Yes, I have read Best, Hjort and Szakonyi".
- **Bandiera, Prat and Valletti (2009)**, "Active and Passive Waste in
  Government Spending: Evidence from a Policy Experiment", *AER* 99(4),
  1278-1308. The 2008 working-paper text gives the 90th against 10th
  percentile public body: 55% higher prices. Gabriel: not asked.
- **Ferraz and Finan (2011)**, "Electoral Accountability and Corruption:
  Evidence from the Audits of Local Governments", *AER* 101(4). Gabriel:
  not asked.

## Steps and why

- **s1** (explore task): `explore/0015_shows_gate.py`. Counts only, no
  estimate: the three measurement shares of k1 (and the bundle share), the
  artists of k2, the IBGE match of k3, and the power check of k4, all from
  `tcepr_shows_panel` on the exploration half. Cheapest kill first: every
  gate rule is in one run, before any fee comparison is written.
- **s2** (run): dies on any of k1-k4; then s3 and s4 are skipped
  (`skip_dependents`), but the run is still a fork point, so a surviving
  fork can adopt s3-s4 (decision 0015).
- **s3** (explore task): `explore/0015_shows_main.py`. The main run:
  within artist x month, the log net fee on the seven declared drivers,
  pyfixest `feols` with artist x month fixed effects and errors clustered
  by buyer municipality, Holm across the seven; the declared sensitivity
  checks as descriptive lines. Written only after the gate survives.
- **s4** (run): dies if the realised precision of D1 is too low or an
  estimate is not finite. A fork point.

No data step: `tcepr_shows` (13 yearly acquires) and `tcepr_shows_panel`
are acquired and built by owner data-pipeline runs before this PR, so
`self_repair` does not apply.

## Kill rules and why

- **s2 k1** `k1.share_single < 0.80` (Gabriel's k1, read as 'single',
  2026-12-03): one-show reais over the reais of single-show attempts
  (one_show, no_artist, multi_artist, no_show_item); bundles and
  multi-show commitments are left out. Weighted by reais (skill stage 7).
  The run also writes `k1.share_literal` and `k1.share_strict` and the
  bundle share, which no rule reads.
- **s2 k2** `k2.artists_5_in_12 < 100` (Gabriel's): artist keys with at
  least 5 one_show commitments of exploration-half buyers within some 12
  consecutive commitment months.
- **s2 k3** `k3.matched_share < 0.95` (Gabriel's): reais of
  exploration-half commitments matched to an IBGE municipality over those
  reais plus the reais of every commitment whose code matched no
  municipality (their half is unknown, so they all count against).
- **s2 k4** `power.mde_sigma_1283 > 0.09531` (Gabriel's power rule; sigma
  is the planner's decision): the minimum detectable D1 effect, 3.53 x
  sigma x sqrt(1/S_pre + 1/S_out), from counts only (formula in the idea
  file), above ln 1.10. Sigma 1.283 is cited (Best, Hjort and Szakonyi);
  the within-artist spread is probably smaller, so the rule is strict, and
  the formula ignores clustering, so it is also optimistic. The run
  reports the MDE at sigma 0.3, 0.5 and 0.7 alongside.
- **s4 k1** `main.d1_realised_mde > 0.09531` (the planner's extension of
  Gabriel's power rule): the same threshold applied to the realised
  buyer-clustered standard error of D1. It reads no estimate.
- **s4 k2** `estimates.finite != true`: a broken fit.

No p-value rule, so no rule stops a valid design by chance.

## Budget and why

`scripts/budget.py` (2026-12-03) suggests 2 tasks, 2 runs and 10 model
jobs. Proposed:

- `max_tasks` 2: the two task steps.
- `max_explore_runs` 2: the two run steps.
- `max_pipeline_runs` 0: no data step.
- `max_model_jobs` 14: two tasks at about 5 jobs each, plus one fix round
  each.
- `end_by` 2026-12-17: 14 days. The script's estimate is 5 days for the
  plan; the rest leaves room for forks and a blocked step.

Forks (the brief: `max_forks` 3, `fork_points: all`): the skill's default
envelope scaled to about 3/5: `per_point` 2, `max_new_datasets` 1,
`max_steps_per_fork` 4, all five types, one question fork; fork budget
`max_tasks` 6, `max_explore_runs` 4, `max_pipeline_runs` 4,
`max_model_jobs` 27. When a budget runs out, nothing new starts and the
tick files the close-out.

## New data

- **`tcepr_shows`** (acquire, 13 yearly targets, owner PRs #558 and #565):
  TCE-PR's yearly zips of every Paraná municipality's SIM-AM data (1.3-2.2
  GB each). The acquire keeps service commitments of at least R$ 5,000
  that the text calls a show, with the single-show verdict, artist, dates,
  values, procedure and two creditor counts, and each town's current
  revenue. The source holds CPFs (creditors, officials, descriptions):
  they are read in memory only and nothing personal is written
  (Gabriel's 'yes', 2026-12-03). Licence: public, free for any purpose
  within the law (TCE-PR's rules), no named licence. No GitHub runner had
  fetched from pit.tce.pr.gov.br before 2026-12-03; the 2024 run took about
  6 minutes. Fallback: TCE-PR's per-municipality download of the same
  files.
- **`tcepr_shows_panel`** (build, owner PR): the commitments with the
  7-digit IBGE code, the artist key, eligibility, windows, population,
  revenue per inhabitant, Pix of the year before per inhabitant and the
  middleman flag; `towns.parquet` and `coverage.parquet`. Split by half;
  the sealed path is pinned in `tests/test_split.py`.

## What would change the plan

- **Too few repeat artists.** If k2 dies, the market is too thin in Paraná
  alone; Minas Gerais (TCE-MG, 853 towns) is the natural extension.
- **Measurement.** If k1 dies, the descriptions do not name artists well
  enough; a better extraction is a build change, not a campaign step.
- **Power.** If k4 dies at sigma 1.283 but would pass at 0.5, the report
  says so: the cited spread is for Russian goods, not shows.
- **COVID and one election.** With 2020 depressed, D1 rests mostly on
  2016 and 2024.

## Provenance

Stated by Gabriel in the planner prompt of 2026-12-03: the question
(waste in public procurement, active against passive, via within-artist
fee dispersion); the drivers (election years with eligible against
term-limited mayors, Pix money, buyer capacity, no-bid contracts and
middlemen); gate rules k1, k2 and k3 (confirmed); the power rule (kill if
the design cannot detect a 10% election-year premium); exploration half
only, plain code, no model calls.

Gabriel's answers through the planner, 2026-12-03, in his words:
identifiers 'yes' (TCE-PR data with CPFs processed in memory only; nothing
personal written); k1 reads 'single'.

Decided by the planner session on Gabriel's delegation (2026-12-03):

- the source: TCE-PR's yearly zips, not the TCE-MG Power BI panel nor
  MiDES (BigQuery, ends 2021); Minas Gerais a possible later extension;
- years 2013-2025 (elections 2016, 2020 and 2024), with the COVID months
  declared in the idea file;
- the pricing date for k1 is the commitment date (`dtEmpenho`), the
  planner's reading of Gabriel's k1, with the show date from the text as a
  sensitivity check;
- value floor R$ 5,000, with R$ 20,000 as a declared check;
- k2's "public shows": one_show commitments of exploration-half buyers per
  artist key in any 12 consecutive commitment months;
- one acquire target per year (shared module `terrain.tcepr`), 2024 first
  as a speed probe;
- the middleman flag computed in memory per year; no creditor key stored,
  no `ID_SALT`;
- the artist-key rule in the panel build, declared before the gate;
- unreadable source members skipped and counted, stopping above 1% of
  Despesa files (#565; 2018: 1 town, 2025: 2 towns);
- four steps, no data step, so no `self_repair`;
- s4 k1, the realised-power rule, as the planner's extension of Gabriel's
  power rule;
- sigma 1.283 (Best, Hjort and Szakonyi), cited, kept although the
  within-artist spread is probably smaller ("a cheap kill at the gate is
  what he asked for");
- forks: `max_forks` 3 and `fork_points: all` (the brief), the rest of the
  envelope and its budget scaled to about 3/5 of the skill's defaults,
  `per_point` 2;
- `on_kill: skip_dependents` (the default) at s2 and s4, not `stop`, so a
  killed gate still opens its fork point and a surviving fork can adopt
  s3-s4 (decision 0015);
- the budget (`max_model_jobs` 14) and `end_by` 2026-12-17, suggested by
  Claude Code from `scripts/budget.py`, confirmed by the planner;
- `referee_not_applicable_ok: [R4, R5]`, as the brief says for a
  counts-only gate (the main run makes estimates, so its referee should
  still rate R4).

s4's two kill rules (k1, the realised-power rule, the planner's extension
of Gabriel's power rule; k2, a non-finite estimate) confirmed by Gabriel on
2026-12-03, through the planner, in his words: "yes to the s4 rules".

Closest paper: Best, Hjort and Szakonyi (2023). Gabriel, 2026-12-03,
through the planner: "Yes, I have read Best, Hjort and Szakonyi".

Builds dry-run: by the planner's decision (2026-12-03), no local dry run
(the planner's link to GCS read at about 20 KB/s); instead the real build
ran on a GitHub runner before this PR (owner PR #573; a build uploads
only after every check passes): data-pipeline run 47147408030, manifest
PR #574 (`data/derived/tcepr_shows_panel/10d75af97011f65f/`). Its notes,
counts only: exploration/sealed rows per year 2013 438/412, 2014 502/501,
2015 543/556, 2016 454/402, 2017 499/563, 2018 543/599, 2019 662/657,
2020 158/135, 2021 241/247, 2022 1023/945, 2023 1241/1183, 2024
1498/1340, 2025 1949/1722; no unmatched municipality code in any year; no
town without revenue; 12-15 exploration towns a year without eligibility
in 2013-2024 (none counted for 2025, which has no eligibility); one_show
artist keys, both halves, 2502 before the key rule and 2293 after;
exploration half: 9751 commitments, 3481 one_show, 1575 artists, 1479
artist keys, 199 towns. The 13 yearly acquires ran on runners
(manifests #559-#572); 2018 and 2025 each skipped unreadable Despesa
members of 1 and 2 towns (#565).

Not looked at: no fee compared across buyers, no estimate. Only counts of
commitments, verdicts, artist keys and municipalities, read from the
acquires' manifest notes and the 2024 key check.
