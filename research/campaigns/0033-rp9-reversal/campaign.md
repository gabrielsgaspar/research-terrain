---
id: "0033"
title: "Paper 1 W4: did rapporteur (RP9) money end the incumbency curse? The 2020 cohort's jump against the RP9 money its town hall got"
status: draft
idea: "0033"
owner: gabrielsgaspar
created: 2026-12-06
end_by: 2026-12-27
budget:
  max_tasks: 2
  max_explore_runs: 2
  max_pipeline_runs: 0
  max_model_jobs: 10
referee_not_applicable_ok: [R5]
self_repair: false
forks:
  max_forks: 3
  per_point: 3
  max_new_datasets: 0
  max_steps_per_fork: 4
  types: [transform, spec, measure, question]
  max_question_forks: 1
  on: [killed, survived]
  fork_points: all
  budget:
    max_tasks: 6
    max_explore_runs: 4
    max_pipeline_runs: 0
    max_model_jobs: 27
datasets: []
steps:
  - id: s1
    kind: task
    type: explore
    draft: drafts/s1.md
    allowed_paths:
      - explore/0033_rp9_gate.py
      - tests/test_explore_rp9_gate.py
    after: []
  - id: s2
    kind: explore_run
    script: 0033_rp9_gate
    after: [s1]
    kill_rules:
      - id: k1
        says: "Fewer than 95% of the exploration-half race rows used (2008-2020 race rows, and 2020 rows inside h) have an rp9_panel row with a 2020 population (the smaller of the two shares)"
        field: coverage.row_share
        op: "<"
        value: 0.95
        confirmed: true
      - id: k2
        says: "Neither design is powered to see RP9 explaining a third of the swing: CV(Z_pre) among 2020 rows inside h is below 1.45, and the national design's pure-noise MDE exceeds 0.072 x CV(Z_nat); no outcome read"
        field: power.powered_designs
        op: "<"
        value: 1
        confirmed: true
      - id: k3
        says: "Some gate estimate, standard error or p-value is not a finite number"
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
      - explore/0033_rp9_main.py
      - tests/test_explore_rp9_main.py
    after: [s2]
  - id: s4
    kind: explore_run
    script: 0033_rp9_main
    after: [s3]
    kill_rules:
      - id: k1
        says: "Pre-trend, when the national design is the primary: the 2008 lead (against 2012) per SD of Z_nat exceeds half the effect worth knowing (0.036 x CV(Z_nat)) with clustered p below 0.05"
        field: placebo.lead_fail
        op: "=="
        value: 1
        confirmed: true
      - id: k2
        says: "Some main-run estimate, standard error or p-value is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
---

# 0033: Paper 1 W4: did rapporteur (RP9) money end the incumbency curse?

## Question

On the exploration half, the mayor's party's incumbency effect went from
-0.07 (2008-2016) to +0.14 (2020 cohort, re-run in 2024), a swing of 0.216
(SE 0.043; `research/explore-runs/0012/45252259366.md`). From the 2020 to
the 2022 budget the rapporteur-general allocated a large discretionary pot
(RP9, "emendas de relator", the "orçamento secreto"), mostly to the
government's allies, until the Supreme Court struck it down in December
2022. If money that reaches the town hall helps whoever holds it, the
2020 cohort's jump should be larger where the town hall got more RP9
money. This campaign tests that rival on the exploration half (idea 0033,
`research/ideas/0033-rp9-reversal.md`). The gate reads only RP9 exposures
and design numbers (coverage, two coefficients of variation, a pure-noise
MDE); the main run reads the re-election outcome.

**Not post hoc (R-POSTHOC).** No RP9 number had been read on any row
before the idea was written (idea 0033, "When and why this idea was
formed"). The bar (a third of a swing already seen) is flagged "set after
seeing" there and below.

## Already known

Repository scan (`novelty_scan.py` relator, rapporteur, RP9, 2026-12-06):
only idea 0033 itself, and two lines in idea and campaign 0009 that name
the end of RP9 as context. A web search on 2026-12-06 found nothing that
isolates RP9 and the mayoral incumbency effect.

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| The reversal | explored (this half) | campaign 0014, run 45252259366 |
| Individual amendments and the reversal | explored, no link | campaign 0014 S5, campaign 0016 L5; campaign 0032 (active) |
| RP9 money and mayors' re-election | new here; partly explored outside | Insper study (amendments reduce competition rather than raise re-election, unverified); a UFPE undergraduate thesis (RP9 and federal deputies' re-election in 2022, unverified). None isolates RP9 and the mayoral incumbency effect |

## Read before this runs

- **Klašnja and Titiunik (2017)**, APSR: the curse this campaign tries to
  explain. Not asked (planner run).
- **Insper, "Emendas parlamentares ajudam prefeitos a se reeleger?"**
  (https://www.insper.edu.br/pt/conteudos/politicas-publicas/emendas-parlamentares-ajudam-prefeitos-a-se-reeleger-estudo-sugere-outro-efeito0,
  unverified): the closest outside result. Not asked.
- **Senado, Nota Técnica 151/2022**, the history of the RP9 identifier
  (https://www12.senado.leg.br/orcamento/documentos/estudos/tipos-de-estudos/notas-tecnicas-e-informativos/nota-tecnica-151-2022-historico-dos-dispositivos-relacionados-ao-identificador-de-resultado-primario-rp-9-como-classificador-das-emendas-de-relator-geral,
  unverified): what RP9 was and when it ran. Not asked.
- **Litschig and Morrison (2013)**, AEJ: Applied 5(4): the
  money-to-re-election benchmark behind the bar. Not asked.

## Steps and why

- **s1** (explore task): `explore/0033_rp9_gate.py`. Builds the three RP9
  exposures per town (Z_pre, Z_term, Z_nat), their coverage on the race
  rows, CV(Z_pre) among 2020 rows inside h = 0.135, CV(Z_nat) among the
  2008-2020 race rows, the pure-noise MDE of the national design (and of
  the close-race design, reported), and picks the primary design by the
  rule fixed in idea 0033. It fits no jump of an exposure at the cutoff:
  both rows of a race carry the same town exposure at +margin and -margin,
  so that jump is 0 by construction (campaign 0017's `ln_pop` placebo).
  It never reads a `*_next` column. Cheapest kill first: if
  RP9 is too even across towns, nothing else runs.
- **s2** (run): dies on k1-k3; s3 and s4 are then skipped.
- **s3** (explore task): `explore/0033_rp9_main.py`. R2 (close races,
  2020 cohort, `win x Z_pre_z`, randomisation inference), R2b (Z_term),
  R2c (2016 cohort), R1 (national, `Z_nat_z x [e = 2020]` with the 2016
  term and the 2008 lead), Holm over the two when both are powered, and
  the readings of idea 0033, with the primary read from s2's record.
- **s4** (run): dies on a pre-trend in the national lead (only when the
  national design is primary) or a non-finite number.

No data step: `rp9_panel` (run 47645392707, record PR #845) and
`mayor_incumbency_panel` are built. Activate this campaign only after
PR #845 merges: s1's script reads `data/manifests/build/rp9_panel.json`.

## Kill rules and why

Power pre-check (idea 0033, "Power pre-check"): the smallest effect worth
knowing is the paper-wide third of the swing, 0.216 / 3 = 0.072, which per
SD of an exposure Z is 0.072 x CV(Z). MDEs at 80% power, 5% two-sided
(2.80 x SE): close races 2020 0.104 per SD (needs CV(Z_pre) >= 1.45);
national 0.045 per SD from the pre-check (needs CV(Z_nat) >= 0.63; the gate
replaces it with a pure-noise MDE on the real rows).

- **s2 k1** `coverage.row_share < 0.95`: rows, because the analysis sums
  rows. The build has 2,783 exploration-half towns, 5 rows (of 13,915)
  without a population, so a failure means a join or a read problem.
- **s2 k2** `power.powered_designs < 1`: R-POWER applied to the real
  exposures. The close design is powered if CV(Z_pre) >= 1.45; the national
  design if its noise MDE <= 0.072 x CV(Z_nat). k2 kills only if neither
  is (the planner's gate rule, idea 0033).
- **s2 k3** and **s4 k2**: the library rule `finite`.
- **s4 k1** `placebo.lead_fail == 1`: the national design's only
  pre-period check, applied only when it is the primary; it fails when
  |lead| > 0.036 x CV(Z_nat) and its clustered p < 0.05.

**R-RULES.** No number these rules read has been computed. The build's
manifest notes (non-outcome totals only) were read: 2,172 of 2,783
exploration-half towns got some RP9 payment to the town government in
2020-2024, 2,301 any RP9 payment, 1,663 an RP9 agreement. No per-town
value and no CV was seen. Set after seeing (flagged): the bar 0.072 is a
third of a swing already seen. No p-value rule beyond the lead's.

## Budget and why

`budget.py` (2026-12-06) suggests 2 tasks, 2 runs and 10 model jobs.

- `max_tasks` 2, `max_explore_runs` 2: the four steps.
- `max_pipeline_runs` 0: no data step.
- `max_model_jobs` 10: two tasks at about 3 jobs each, plus a fix round each.
- `end_by` 2026-12-27: 21 days, room to wait for a free active slot (the
  campaign starts as draft) and for forks.

Forks (decision 0015; the brief: envelope and fork points per decision
0015 and the template; the planner's default `max_forks` 3,
`fork_points: all`): s2 and s4 both have a rule other than finite, so both
open a point. No new data (`max_new_datasets` 0, fork `max_pipeline_runs`
0). `sample` is left out of `types` because the library's `min_clusters`
is not confirmed, so no sample fork could run (decision 0015, F6). The
fork budget is campaign 0030's for three forks. Natural forks are the
reported exposures (RP9 to every recipient in the town, RP9 agreements)
as `measure` forks; none is a finding.

## New data

None. `rp9_panel` (`data/contracts/rp9_panel.md`) is built from public CGU
and IBGE files and reads no recipient name or code; `mayor_incumbency_panel`
as built (run 44766227487). No personal identifier is read.

## What would change the plan

- **k2 met:** RP9 paid to town halls is too even across towns for either
  design to see a third of the swing. The report should say RP9 cannot be
  tested this way on this half, not that it is ruled out; the agreements
  measure (a fork) is the one remaining try.
- **Only the national design is powered:** its result credits to RP9
  anything else that changed in 2024 with RP9 exposure, above all
  alignment with the president's coalition. Exploratory only; it goes to
  the Paper 1 confirmation list only if it survives.
- **R2b differs from R2:** Z_term is paid after the 2020 election and may
  follow who won, so R2b reads as money that came with winning (a
  mechanism), not as a moderator; this design cannot test whether winning
  brought RP9 (see s1).
- **"Against" on the primary:** RP9 paid to town halls explains less than
  a third of the swing in this design; RP9 not paid to town governments
  (about 78% of the paid value, most of it to recipients in the Federal
  District) stays untested.
- **The lead fails:** high- and low-RP9 towns were already diverging in
  2008; the national design is not usable.

## Provenance

Decided by the planner under Gabriel's delegation of 2026-12-03, extended
2026-12-05 (briefs w-rp9, 2026-12-05, and w-rp9camp, 2026-12-06):

- the question, the exposures, the two designs and the rule that picks
  the primary, the gate's kill rules and thresholds (coverage 0.95, CV
  1.45, noise MDE against 0.072 x CV(Z_nat), finite), the lead rule of the
  main run, all as fixed in idea 0033 before any RP9 number per town was
  read;
- the gate kills only if neither design is powered;
- forks per decision 0015 (`max_forks` 3, `fork_points: all`); status
  `draft` (the planner activates it once campaign 0027's close-out, #843,
  and the rp9_panel record, #845, have merged).

Suggested by the designer (w-rp9camp), within the brief:

- `coverage.row_share` as the smaller of the two row shares the idea's
  coverage rule names;
- `types` without `sample` (see "Budget and why"); the fork budget of
  campaign 0030; `end_by` 21 days;
- the main run checks that its recomputed CVs equal the gate's record;
- the jumps of Z_pre and Z_term at the cutoff that idea 0033 lists are not
  fitted, because they are 0 by construction in the party-row design
  (both rows of a race share the town's exposure); no rule reads them.

Idea 0033's own draft of this campaign said "no forks"; the planner's
brief for this PR asks for an envelope per decision 0015, and this file
follows the brief.

Builds dry-run: none needed (no build). `rp9_panel` met the real files in
run 47645392707.
