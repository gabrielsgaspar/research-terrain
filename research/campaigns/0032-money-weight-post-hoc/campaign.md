---
id: "0032"
title: "Paper 1 W2 (post hoc): does the money explain the reversal? Where amendment money weighs more in the town budget, did the mayor's party's re-election rise more after 2015?"
status: active
idea: "0031"
owner: gabrielsgaspar
created: 2026-12-05
end_by: 2026-12-19
budget:
  max_tasks: 2
  max_explore_runs: 2
  max_pipeline_runs: 0
  max_model_jobs: 10
referee_not_applicable_ok: [R5]
self_repair: false
datasets: []
steps:
  - id: s1
    kind: task
    type: explore
    draft: drafts/s1.md
    allowed_paths:
      - explore/0031_money_gate.py
      - tests/test_explore_money_gate.py
    after: []
  - id: s2
    kind: explore_run
    script: 0031_money_gate
    after: [s1]
    kill_rules:
      - id: k1
        says: "Fewer than 95% of the exploration-half race rows of 2008-2020 have the money-weight exposure E (2005-2007 budget)"
        field: coverage.e_row_share
        op: "<"
        value: 0.95
        confirmed: true
      - id: k2
        says: "E does not predict the weight of amendment money in the term's budget (2016 and 2020 races): municipality-clustered F below 10"
        field: first_stage.f_cluster
        op: "<"
        value: 10
        confirmed: true
      - id: k3
        says: "The national design cannot detect money explaining a third of the swing: its MDE (pure-noise stand-in, no outcome read) exceeds 0.072 x the first-stage slope"
        field: power.shortfall_national
        op: ">"
        value: 0
        confirmed: true
      - id: k4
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
      - explore/0031_money_main.py
      - tests/test_explore_money_main.py
    after: [s2]
  - id: s4
    kind: explore_run
    script: 0031_money_main
    after: [s3]
    kill_rules:
      - id: k1
        says: "Pre-trend: the national event study's lead (2008 against 2012, per SD of E) exceeds half the effect worth knowing with clustered p below 0.05"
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

# 0032: Paper 1 W2 (post hoc): does the money explain the reversal?

## Question

On the exploration half, the mayor's party's incumbency effect went from
-0.07 (2008-2016) to +0.14 (2020), a swing of 0.216 (SE 0.043;
`research/explore-runs/0012/45252259366.md`). Paper 1 asks whether
legislators' control of local money (mandatory individual amendments
from EC 86/2015, Pix from EC 105/2019) explains it. This campaign uses
an exposure that is fixed before every race and that should predict the
money: how much a given sum of amendment money weighs in the town's
budget, from its 2005-2007 accounts (idea 0031,
`research/ideas/0031-money-weight-reversal.md`). The gate tests only
that the exposure predicts money (the first stage) and that the design
can see a third of the swing; the main run reads the reversal.

**Post hoc (R-POSTHOC).** The idea was formed after campaigns 0014 and
0016 looked at the reversal and at two alliance exposures on this half.
Its results can only become findings on the confirmation half.

## Already known

Repository scan (`novelty_scan.py` on amendments, incumbency, budget
size, transfer dependence, reelection, Pix; 2026-12-05): ideas 0011,
0012 and 0014 and their campaigns. What they hold:

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| The reversal itself | explored (this half) | campaign 0014, run 45252259366 |
| Alliance exposure (bench, seat holders) and money | explored, no first stage | campaign 0014 S5 (better-connected party wins: no money jump); campaign 0016 L5 (flat in S, b 0.0417, SE 0.167) |
| Rivals: race type, pandemic cohort | partly explored | campaign 0017 (race type does not explain it) |
| Exposure by the weight of money in the town budget, first stage and reversal | new here | no record splits money or re-election by budget size (searched 2026-12-05) |

Literature (web, unverified): Litschig and Morrison (2013, AEJ: Applied
5(4)): about 20% more spending per head raised the incumbent party's
re-election chance by about 10 points (2010 working-paper abstract).
Firpo, Ponczek and Sanfelice (2015, JDE 116): amendments and deputies'
local votes, close races. Klašnja and Titiunik (2017, APSR): the curse.

## Read before this runs

- **Litschig and Morrison (2013)**, AEJ: Applied 5(4), 206-240: the
  money-to-re-election benchmark behind the bar of 0.072. Not asked
  (four steps).
- **Klašnja and Titiunik (2017)**, APSR: the curse this campaign tries
  to explain.
- **Campaign 0016's report** (`research/campaigns/0016-budget-power-link/report.md`).

## Steps and why

- **s1** (explore task): `explore/0031_money_gate.py`. Builds E, counts
  its coverage, fits the first stage (Poisson of amendment money on
  `E_z` with the term budget as offset, 2016 and 2020 races), and
  computes the MDEs of the national design and of the close-race design
  with a pure-noise stand-in outcome. It reads no re-election outcome.
  Cheapest kill first.
- **s2** (run): dies on k1-k4; s3 and s4 are then skipped.
- **s3** (explore task): `explore/0031_money_main.py`. R1 (national event
  study, primary), R2 (close races, Holm with R1), the descriptive lines
  and the readings of idea 0031, reading b_fs from the gate's record.
- **s4** (run): dies on a pre-trend in the lead or a non-finite number.

No data step: both panels are built.

## Kill rules and why

Power pre-check (idea 0031, "Power pre-check"): the smallest effect
worth knowing is the paper-wide third of the swing, 0.216 / 3 = 0.072
(as in W1, PR #830, and the dossier, PR #833), put on E's scale as
0.072 x b_fs. MDEs at 80% power, 5% two-sided (2.80 x SE): close races
2016+2020 0.0745 (needs b_fs >= 1.03), close-race triple difference
0.106 (needs 1.48), national event study 0.0363 (needs 0.50), first
stage 0.052. The close-race version cannot reach power (a lump-sum
allocation gives b_fs of about 1 at most), so the national event study
is the primary, as the brief allows.

- **s2 k1** `coverage.e_row_share < 0.95`: rows, because the analysis
  sums rows. FINBRA declares 5,245-5,536 of 5,571 towns a year in
  2005-2007 (manifest of `culture_spending_panel`), so a failure means a
  join or a read problem.
- **s2 k2** `first_stage.f_cluster < 10`: the usual weak-instrument
  floor, as campaigns 0011, 0013 and 0015 used it.
- **s2 k3** `power.shortfall_national > 0`: R-POWER applied to the real
  b_fs. Shortfall = MDE - 0.072 x max(b_fs, 0).
- **s2 k4** and **s4 k2**: the library rule `finite`.
- **s4 k1** `placebo.lead_fail == 1`: the national design's only
  pre-period check. It fails when |lead| > 0.036 x b_fs and its clustered
  p < 0.05.

**R-RULES.** No number these rules read has been computed. Set after
seeing (flagged): the bar 0.072 is a third of a swing already seen, and the
budget-size exposure was chosen after two alliance exposures gave no
first stage. No p-value rule beyond the lead's.

## Budget and why

`budget.py` (2026-12-05) suggests 2 tasks, 2 runs and 10 model jobs.

- `max_tasks` 2, `max_explore_runs` 2: the four steps.
- `max_pipeline_runs` 0: no data step.
- `max_model_jobs` 10: two tasks at about 3 jobs each, plus a fix round each.
- `end_by` 2026-12-19: 14 days, room for waiting on a free active slot.

Forks: none. The idea is post hoc; a variant search on top of it would
add forking paths that a confirmation-list idea should not have.

## New data

None. `mayor_incumbency_panel` and `culture_spending_panel` as built;
no identifiers are read.

## What would change the plan

- **k2 or k3 met:** budget size does not shift amendment money enough
  for this design to see a third of the swing; the report should say that
  money is unlikely to explain the reversal through the budget channel
  (Litschig and Morrison's benchmark points the same way).
- **R1 "against":** money explains less than a third of the swing in the
  national design; the paper's money link would rest on alliances only,
  which two campaigns could not tie to money.
- **R1 "supports":** only a reason to register the close-race version
  (R2 and the triple difference) on the confirmation half; the national
  design credits to money any post-2015 change that differs by budget
  size (the campaign-finance reform, the pandemic, the end of council
  coalitions).
- **The lead fails:** small and large towns were already diverging
  before the reforms; the national design is not usable.

## Provenance

Decided by the planner under Gabriel's delegation of 2026-12-03,
extended 2026-12-05 (brief w-money, 2026-12-05):

- the question (does the money explain the reversal), a predetermined
  exposure that predicts money, the first stage as the gate reading no
  reversal outcome, a continuous interaction pooled over 2016 and 2020,
  and the national event study if the close-race version cannot reach
  power, with the close-race version kept for the confirmation half;
- idea 0031 and campaign 0032, post hoc, status `active`.

Proposed by the designer (w-money), confirmed by the planner under
Gabriel's delegation of 2026-12-03 (extended 2026-12-05), with one change
by the planner: the bar is the paper-wide third of the swing (0.072), not
half (0.108):

- the exposure E (2005-2007 budget, FINBRA) out of the brief's three
  candidates, because the two alliance candidates already failed to
  predict money (campaigns 0014 S5, 0016 L5) and the budget weight is
  the brief's "size of Pix relative to revenue" fixed before 2008;
- the bar (a third of the swing), its scaling by b_fs, and the four gate
  rules, the lead rule and their thresholds;
- R1 national primary, R2 close races Holm with R1, the descriptive
  lines and the readings;
- no forks; the budget from `budget.py`; `end_by` 2026-12-19.

Seen before this design: campaign 0014's main run (the swing, the S4 and
S5 links), campaign 0016's gate and main run, campaign 0017's report.
No money or re-election by budget size was seen.

Builds dry-run: none needed (no build).
