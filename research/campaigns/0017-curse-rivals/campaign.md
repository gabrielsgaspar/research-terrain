---
id: "0017"
title: "Why did the incumbency curse reverse in 2020? Rivals to amendment money (race type, the pandemic cohort, the campaign fund) and a like-for-like Klasnja-Titiunik check"
status: active
idea: "0012"
owner: gabrielsgaspar
created: 2026-11-30
end_by: 2026-12-15
budget:
  max_tasks: 2
  max_explore_runs: 2
  max_pipeline_runs: 5
  max_model_jobs: 32
referee_not_applicable_ok: [R5]
self_repair: true
forks:
  max_forks: 2
  per_point: 1
  max_new_datasets: 0
  max_steps_per_fork: 3
  types: [spec, measure]
  max_question_forks: 0
  on: [killed, survived]
  fork_points: [s2, s6]
  budget:
    max_tasks: 2
    max_explore_runs: 2
    max_pipeline_runs: 0
    max_model_jobs: 16
datasets:
  - name: tse_campaign_finance
    source: "TSE open data (cdn.tse.jus.br), candidates' campaign accounts 2020 and 2024: prestacao_de_contas_eleitorais_candidatos zips, about 2.7 GB, stored as published (they hold candidate and donor CPF, CNPJ and names, which no code reads)"
    licence: "TSE open data: CC BY (dadosabertos.tse.jus.br)"
    max_size_gb: 4
    identifiers: none
  - name: mayor_finance_panel
    source: "built from tse_results, tse_candidates, tse_parties, mayor_incumbency_panel and tse_campaign_finance; split by half"
    licence: "public (TSE), as its sources"
    max_size_gb: 0.1
    identifiers: none
steps:
  # Pair A: rivals in the panel already built (no new data)
  - id: s1
    kind: task
    type: explore
    draft: drafts/s1.md
    allowed_paths:
      - explore/0012_curse_rivals.py
      - tests/test_explore_curse_rivals.py
    after: []
  - id: s2
    kind: explore_run
    script: 0012_curse_rivals
    after: [s1]
    kill_rules:
      - id: k1
        says: "The script does not reproduce campaign 0014's H1 (h1.diff.b of run 45252259366 to 1e-6)"
        field: checks.h1_reproduced
        op: "!="
        value: true
        confirmed: true
      - id: k2
        says: "Some estimate, standard error or p-value of the rivals run is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
  # Pair B: the public campaign fund (owner code in this PR; the campaign runs it)
  - id: s3
    kind: pipeline_run
    stage: acquire
    target: tse_campaign_finance
    dataset: tse_campaign_finance
    after: []
  - id: s4
    kind: pipeline_run
    stage: build
    target: mayor_finance_panel
    dataset: mayor_finance_panel
    after: [s3]
  - id: s5
    kind: task
    type: explore
    draft: drafts/s5.md
    allowed_paths:
      - explore/0012_campaign_fund.py
      - tests/test_explore_campaign_fund.py
    after: [s4]
  - id: s6
    kind: explore_run
    script: 0012_campaign_fund
    after: [s4, s5]
    kill_rules:
      - id: k1
        says: "Fewer than 90% of mayoral candidacies with votes have accounts in some year (2020 or 2024)"
        field: finance.coverage
        op: "<"
        value: 0.90
        confirmed: true
      - id: k2
        says: "Some estimate, standard error or p-value of the campaign-fund run is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: stop
---

# 0017: Why did the incumbency curse reverse in 2020?

## Question

Campaign 0014 (`research/explore-runs/0012/45252259366.md`) found, on the
exploration half, that the incumbency curse of mayors' parties reversed
for the 2020 election against 2008-2016 (the numbers are in that record
and in the idea file's Status). A change over time has
many possible causes. This campaign tests the rivals to "amendment money
did it" that the panel and one new dataset can reach, and fixes one loose
end: the "replication" of Klašnja and Titiunik (2017) was not like for
like. Idea 0012 (`research/ideas/0012-incumbency-curse.md`), design
unchanged (decision 0017), exploration half only (decision 0011).

**Everything here was declared after campaign 0014's main run, on the same
exploration half.** The report must say so and count every result as a
further analysis of data already seen.

What the timing already says, by outcome election (e+4):

| Outcome | Cohort | What changed |
| --- | --- | --- |
| 2012 | 2008 | company donations allowed; no public campaign fund |
| 2016 | 2012 | company donations banned; no public campaign fund |
| 2020 | 2016 | first municipal election with the public campaign fund (FEFC); held in the pandemic; council coalitions ended |
| 2024 | 2020 | a much larger FEFC; no pandemic |

So the pandemic election is the 2016 cohort's outcome, not the 2020
cohort's, and the campaign fund grew exactly when the curse reversed.

## Already known

Repository scan (`novelty_scan.py`, 2026-11-30: campaign fund, FEFC, fundo
especial, receitas, pandemic, campaign finance, prestacao, 0012) and two
web searches of the same day.

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| The curse 2004-2020 and its reversal for 2020, this half | explored (campaign 0014) | `research/explore-runs/0012/45252259366.md`, `research/campaigns/0014-incumbency-curse/report.md` |
| Party incumbency effect, Brazilian mayors, cohorts 2000-2008 (outcomes to 2012) | explored (-0.15) | Klašnja and Titiunik (2017), *APSR* 111(1); main text read by Claude Code on 2026-11-30 (see "Read before this runs") |
| The curse in races where the sitting mayor runs ("Incumbent sample") against open seats | explored, 2000-2012 | Klašnja and Titiunik (2017), Tables 4-5 and Figure 2: the curse is concentrated in the Incumbent sample |
| Campaign receipts by source in this repository | new | only `tse_receipts` (2004-2012, by donor sector, idea 0008); no FEFC data |
| FEFC money of incumbents' parties against challengers', 2020-2024 | new as far as found | (web, unverified) no study found; TSE publishes party totals only |
| Incumbency advantage in the 2020 (pandemic) municipal election | partly explored | (web, unverified) Mazza and Ballester Molina, UdeSA working paper (RD, 2020); "Reeleição de prefeitos e o enfrentamento à pandemia de Covid-19 em 2020", *Dados* (SciELO), not an RD |

What this campaign adds: a test of race type, the pandemic cohort and
crowding inside the panel already built; the like-for-like comparison
with Klašnja and Titiunik; and the first measure in this repository of the
public campaign fund that winners' parties and winners get four years
later.

## Read before this runs

- **Klašnja and Titiunik (2017)**, "The Incumbency Curse: Weak Parties,
  Term Limits, and Unfulfilled Accountability", *APSR* 111(1), 129-148,
  https://doi.org/10.1017/S0003055416000575 (closest). Claude Code
  extracted the main text from a public copy on 2026-11-30: "We analyze
  all Brazilian mayoral elections between 1996 and 2012"; Table 2, row
  INCUMBENT: -0.15, robust 95% CI [-0.213, -0.101], h = 13.55, 2,755
  treated and 2,547 control observations, local linear, triangular,
  MSE-optimal bandwidth; Figure 1 and the text give "the 2000-2012
  period". The incumbent party is the party that won at t-1, its margin is
  at t and the outcome at t+1, so the cohorts are t = 2000, 2004 and 2008.
  Their "Incumbent sample" (the mayor elected at t-1 runs again at t) and
  "Open Seat sample" are R1's two race types. Gabriel: not asked (his brief
  allows questions only on merges, loosened checks and large data fixes).
- **Mazza and Ballester Molina**, Universidad de San Andrés working paper
  on incumbency advantage in Brazil's 2020 municipal election and the
  pandemic (web, unverified):
  https://repositorio.udesa.edu.ar/jspui/bitstream/10908/23533/1/%5bP%5d%5bW%5d%20T.%20L.%20Eco.%20Mazza%2c%20Marcos%20y%20Ballester%20Molina%2c%20Santos.pdf.
  Gabriel: not asked.
- **"Reeleição de prefeitos e o enfrentamento à pandemia de Covid-19 em
  2020"**, *Dados* (SciELO), https://www.scielo.br/j/dados/a/rrmHDstxPX5MNTfKMJPDRXw
  (web, unverified). Gabriel: not asked.

## Steps and why

Two independent pairs (no `after` between them), so the acquire and build
run while s1 and s2 do.

- **s1** (explore task): `explore/0012_curse_rivals.py`. R0 recomputes
  campaign 0014's H1; R1 race type (sitting-mayor race or open race); R2
  the pandemic cohort; R3 like for like with Klašnja and Titiunik; R4
  crowding (weak). Two declared estimates, Holm-adjusted: R1's difference
  between types and R2's 2016 minus 2008-2012. Reads only the incumbency
  panel, as campaign 0014 did.
- **s2** (run): dies if R0 does not reproduce H1 (then nothing else in it
  can be trusted) or an estimate is not finite. Nothing depends on it.
  A fork point.
- **s3** (acquire): TSE's candidate accounts for 2020 and 2024, about 2.7
  GB. The host has served runners before (`tse_candidates`, `tse_general`);
  this path has not.
- **s4** (build): `mayor_finance_panel`, owner code in this PR, tested on
  synthetic files and on the real receipts members (see Provenance). If it
  still fails after two retries, one repair task may fix its column
  mapping (decision 0016, `self_repair: true`).
- **s5** (explore task): `explore/0012_campaign_fund.py`. F1 the jump in
  the party's public-fund money at e+4, 2020 cohort minus 2016 cohort; F2
  the same for the finalist's own candidacy; F3 total receipts; the
  "selected" versions among those who ran (descriptive). Two declared
  estimates, Holm-adjusted: F1 and F2. It waits for s4, so no script is
  written for data that does not build.
- **s6** (run): dies if fewer than 90% of candidacies with votes have
  accounts in some year, or an estimate is not finite. A fork point.

Reading of s6, declared before the run (Gabriel's brief): if winning
brings clearly more public campaign money four years later in the 2020
cohort than in the 2016 cohort, the campaign fund is a live rival to
amendments and the paper must say so; if not, it is weakened but not
ruled out, because party money can help incumbents in ways the accounts
do not show.

## Kill rules and why

All stated by Gabriel (brief, 2026-11-30), so all are confirmed.

- s2 k1 `checks.h1_reproduced != true`: the script recomputes campaign
  0014's H1 with the loaded estimator and compares its b with `h1.diff.b`
  of `research/explore-runs/0012/45252259366.json`, to 1e-6. A script
  that cannot reproduce the result it explains reports nothing usable.
- s2 k2 and s6 k2 `estimates.finite != true`.
- s6 k1 `finance.coverage < 0.90`: the smaller of the two years' shares
  of round-1 mayoral candidacies with votes (both halves) that have
  accounts. Weighted by candidacies, which is what the analysis sums (one
  candidacy per party and race). The build itself stops below 80%.

No p-value rule, so no rule stops a valid design by chance.

## Budget and why

Stated by Gabriel (brief, 2026-11-30):

- `max_tasks` 2: the two task steps.
- `max_explore_runs` 2: the two run steps.
- `max_pipeline_runs` 5: the two data steps plus retries (and the run
  after a repair).
- `max_model_jobs` 32: two tasks at about five jobs each, fix rounds and
  up to two repairs.
- `end_by` 2026-12-15: 15 days.

Forks' own budget, also his: `max_tasks` 2, `max_explore_runs` 2,
`max_pipeline_runs` 0, `max_model_jobs` 16. When a budget runs out,
nothing new starts and the tick files the close-out.

## New data

- **`tse_campaign_finance`** (acquire): TSE's candidate campaign accounts
  of 2020 and 2024 (`prestacao_de_contas_eleitorais_candidatos_<year>.zip`,
  1.38 and 1.33 GB), CC BY. One row per receipt with `SQ_CANDIDATO`,
  `SG_UE`, `CD_CARGO`, the source of funds (`CD_FONTE_RECEITA`: FEFC,
  party fund, other) and `VR_RECEITA`; facts checked from the real zips
  on 2026-11-30 (catalog notes, `data/contracts/tse_campaign_finance.md`).
  The zips also hold candidates' CPFs and donors' CPF or CNPJ and names:
  stored as TSE publishes them, like the `tse_candidates` raw files, and
  never read, written or logged. Fallback: Base dos Dados'
  `br_tse_eleicoes.receitas_candidato` in BigQuery (as `tse_receipts`
  uses), summed there, if it covers 2020 and 2024; it would need a new
  acquire.
- **`mayor_finance_panel`** (build, `data/contracts/mayor_finance_panel.md`):
  the incumbency panel's 2016 and 2020 rows with the receipts at e+4 of
  the party's and the finalist's own candidacy, and `coverage.parquet`.
  Split by half; the sealed path is pinned in `tests/test_split.py`.

## Variants in scope for forks (guidance for the ideation job)

Not binding; the envelope and decision 0015 decide what may run. From
Gabriel's brief:

1. **spec** (at s2): R1 with the personal outcome (`finalist_wins_next`,
   eligible rows).
2. **measure** (at s6): F1 as the public-fund share of receipts.

No sample, transform or question forks; no new datasets.

## Not tested here

- Pandemic transfers to town halls during the 2021-2024 term.
- The end of council coalitions beyond R4's rough look.
- A 2000 cohort (the panel starts at 2004).

## What would change the plan

- **R1 explains it.** If the swing is in one race type only and the mix
  shifted, the reversal may be about who runs, not money.
- **The pandemic cohort.** If 2016 (outcome 2020) is the odd one out, the
  pandemic, not amendments, may drive the reversal's timing; 2020 minus
  2016 then reads differently.
- **The campaign fund.** Party money flows through the accounts only in
  part; F1 cannot rule the fund out.
- **Same half, after the fact.** Any result is a further analysis of data
  already seen.

## Provenance

Stated by Gabriel (brief, 2026-11-30). His brief says: "Use this brief as
my answers in the campaign-design skill. Decide anything it leaves open
yourself and list it under 'Decided by Claude Code' in the PR. Every
threshold and kill rule below is set and confirmed by me: do not ask me to
confirm them." From it:

- campaign 0017, slug `curse-rivals`, on idea 0012, one PR with the new
  data code and the campaign; the idea set to exploring with one dated
  Status line and the hypotheses under a dated heading;
- the context, the regime table, the loose end and "not tested here";
- the design (idea 0012's, decision 0017): exploration half, the estimator
  of `explore/0012_incumbency_main.py` loaded with importlib, triangular
  kernel, h = 0.135, clustered by municipality, 2,000 race re-flips;
- pair A (s1, s2): R0 to R4, the two declared estimates with Holm, the
  three figures, k1 and k2, `skip_dependents`;
- pair B (s3 to s6): the acquire and the build as owner code (columns,
  checks, the identifier rule and its test), F1 to F3, the fields, the
  two declared estimates with Holm, the reading declared before the run,
  the figures, k1 and k2, `stop`;
- the forks envelope (2 forks, 1 per point, fork points s2 and s6, on
  killed and survived, types spec and measure, 0 new datasets, 3 steps per
  fork), its budget and the two non-binding variants;
- the budget and `end_by`; opening the PR as `active`.

Decided by Claude Code, not asked (Gabriel approves them with the card and
the PR's list):

- `self_repair: true`: the brief asks for a build a repair can fix
  (decision 0016).
- s5 waits for s4 (`after: [s4]`), so no model jobs go to a script whose
  data does not build; s6 waits for s4 and s5.
- `max_question_forks` 0: question is not among the brief's fork types.
- `identifiers: none` for `tse_campaign_finance`: the only values the
  campaign may name; the raw zips hold TSE's identifiers as published and
  nothing reads them (said in its `source` and in the PR).
- The drafts' and the build's own choices are listed in the PR under
  "Decided by Claude Code".

Probe: not recommended separately; pair A needs no new data and runs
first.

Closest paper: not asked, for the reason under "Read before this runs".

Builds dry-run: `mayor_finance_panel` could not be dry-run whole before
this PR, because its raw input is acquired by s3 and the session has no
GCS access. Its receipts reading was dry-run on 2026-11-30 on TSE's real
national receipts members, fetched from cdn.tse.jus.br, with the build's
own `read_receipts`, `parse_receipts` and `candidacy_money` (counts
printed only). 2020: 2,339,086 rows read, 260,820 mayoral receipt rows
(8,102 of round 2, 641 no-receipt rows), 19,517 mayoral candidacies with
accounts; 2024: 2,041,161, 297,291 (16,801, 344), 15,623. Every source
pair was in the table, every value was read, no sum was below 0 and the
sources added up: every check passed. The joins to the candidacies with
votes and the coverage check need the bucket and were not run; the
incumbency panel counts 18,110 (2020) and 14,766 (2024) such
candidacies. The rest of the build is the incumbency panel's own code,
which has met the real files (run 44766227487). The fallback is the
repair (`self_repair: true`).

Not looked at: no outcome at e+4, no receipt value and no estimate of
this campaign. Only counts, codes and labels from the TSE files, the key
names of campaign 0014's record, and the paper's text.
