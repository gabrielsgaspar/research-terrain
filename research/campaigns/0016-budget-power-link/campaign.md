---
id: "0016"
title: "Did legislators' budget power end the incumbency curse? Seat holders' vote share and the mayor's party winning again, 2016 and 2020"
status: active
idea: "0014"
owner: gabrielsgaspar
created: 2026-11-30
end_by: 2026-12-15
budget:
  max_tasks: 2
  max_explore_runs: 2
  max_pipeline_runs: 0
  max_model_jobs: 26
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
  fork_points: [s2]
  budget:
    max_tasks: 2
    max_explore_runs: 2
    max_pipeline_runs: 0
    max_model_jobs: 16
datasets: []
steps:
  # The gate: the join, the median of S, balance, two placebos and power; no outcome at e+4, no post-window money
  - id: s1
    kind: task
    type: explore
    draft: drafts/s1.md
    allowed_paths:
      - explore/0014_link_gate.py
      - tests/test_explore_link_gate.py
    after: []
  - id: s2
    kind: explore_run
    script: 0014_link_gate
    after: [s1]
    kill_rules:
      - id: k1
        says: "Fewer than 90% of the amendment panel's party-town cells are found in the incumbency panel"
        field: counts.join_rate
        op: "<"
        value: 0.90
        confirmed: true
      - id: k2
        says: "The omnibus randomisation p of the high-minus-low jump in the five predetermined covariates is below 0.05"
        field: balance.omnibus_p
        op: "<"
        value: 0.05
        confirmed: true
      - id: k3
        says: "For the lagged party win or pre-window money per inhabitant, the high-minus-low jump exceeds a quarter of its SD with randomisation p below 0.05"
        field: placebo.fail
        op: "=="
        value: 1
        confirmed: true
      - id: k4
        says: "The design cannot detect 0.23, half the personal swing of 0.468 in run 45252259366"
        field: power.mde_link
        op: ">"
        value: 0.23
        confirmed: true
      - id: k5
        says: "Fewer than 300 races inside h in the smallest of the cells 2016 low, 2016 high, 2020 low, 2020 high"
        field: counts.min_cell_races
        op: "<"
        value: 300
        confirmed: true
      - id: k6
        says: "Some gate estimate, standard error or p-value is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: stop
  # The main run: L1-L6, robustness, the declared reading and four figures, with the gate's design and median
  - id: s3
    kind: task
    type: explore
    draft: drafts/s3.md
    allowed_paths:
      - explore/0014_link_main.py
      - tests/test_explore_link_main.py
    after: [s2]
  - id: s4
    kind: explore_run
    script: 0014_link_main
    after: [s3]
    kill_rules:
      - id: k1
        says: "Some main-run estimate, standard error or p-value is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: stop
---

# 0016: Did legislators' budget power end the incumbency curse?

## Question

Two exploration-half results stand side by side and are not yet linked.
When a federal deputy's party narrowly wins a mayoralty, the deputy sends
more amendment money there (campaigns 0011 and 0013, idea 0010). And the
incumbency curse of mayors' parties reversed in 2020 (campaign 0014, idea
0012). The paper's claim would be that legislators' budget power ended
the curse: mayors allied to deputies who hold seats get money, and that
money keeps them in office. Campaign 0014's two tests of this were blunt
and underpowered. This campaign asks the question with a sharper measure
fixed in advance: the seat-holder share S, the part of the town's
federal-deputy vote two years before the race that went to the party's
deputies who hold seats. Is the incumbency effect larger where S is high
than where it is low? Idea 0014
(`research/ideas/0014-seat-holders-and-incumbency.md`), decision 0017,
exploration half only (decision 0011).

**Formed after campaign 0014's main run**
(`research/explore-runs/0012/45252259366.md`), on the same exploration
half. Everything here is a further look at data already analysed, and
the report must say so. **S is not randomised**: conditional on the
party's share P, S differs by whether the town's preferred candidates of
the party won seats, which is closer to luck than party strength is.

## Already known

Repository scan (`novelty_scan.py`, 2026-11-30: seat holder, `share_t0`,
`party_share_t0`, incumbency, `amendments_panel`, `bench_fed`, budget
power, `mayor_incumbency_panel`) and two web searches of the same day.

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| Deputies send more money where their party narrowly won the mayoralty | explored here (exploration half) | campaigns 0011 and 0013, idea 0010 (`research/ideas/0010-amendments-share-of-quota.md`) |
| The incumbency curse of mayors' parties reversed in 2020 | explored here (exploration half) | campaign 0014, `research/explore-runs/0012/45252259366.md` |
| A link through the party's federal bench (`bench_fed` > 0) and town money from every author | explored here, underpowered | campaign 0014, S4 and S5 of `research/explore-runs/0012/45252259366.md` |
| Deputies' amendments and voters, Brazil | explored | (web, unverified) Firpo, Ponczek and Sanfelice (2015), *J. Dev. Econ.* 116; Baião and Couto (2017), *Opinião Pública* 23(3) |
| Do amendments help mayors win re-election? | partly explored, descriptive or not by close races | (web, unverified) Insper, "Emendas parlamentares ajudam prefeitos a se reeleger? Estudo sugere outro efeito"; *Cadernos de Saúde Pública* (2025), health amendments and 2024 re-election, https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12091854/ |
| The seat-holder share S against the party share P, as a moderator of the party incumbency effect in close races | new | no record or paper found |

What this campaign adds: a measure of access to amendment quota that is
fixed two years before the race and, given P, closer to luck than party
strength; the incumbency effect by that measure; and a check (L5) that
the measure predicts money at all.

## Read before this runs

- **Insper**, "Emendas parlamentares ajudam prefeitos a se reeleger?
  Estudo sugere outro efeito",
  https://www.insper.edu.br/pt/conteudos/politicas-publicas/emendas-parlamentares-ajudam-prefeitos-a-se-reeleger-estudo-sugere-outro-efeito0
  (closest; web, unverified). Gabriel: not asked (his brief allows
  questions only on merges, loosened checks and large data fixes; the
  campaign has four steps).
- **Klašnja and Titiunik (2017)**, *APSR* 111(1), 129-148 (the bandwidth;
  web, unverified). Gabriel: not asked.
- **Firpo, Ponczek and Sanfelice (2015)**, *J. Dev. Econ.* 116 (web,
  unverified). Gabriel: not asked.

## Steps and why

- **s1** (explore task): the gate script `explore/0014_link_gate.py`. It
  joins the two panels, builds S and P, fixes the median of S that
  defines "high" and the terciles, and reads no column measured at e+4
  and no post-window money. It loads the estimator of
  `explore/0012_incumbency_main.py` with importlib.
- **s2** (gate run): the join rate, races per cell, balance with the
  design's own model (decision 0017), two placebos (the lagged party win
  and pre-window money) and the minimum detectable L1 contrast. Any rule
  met stops the campaign. The fork point.
- **s3** (explore task): the main script `explore/0014_link_main.py`:
  L1 to L6, the robustness list, the declared reading and four figures,
  with the gate's design and the median from the gate's record. It waits
  for s2, so no code is written for a design the gate stops.
- **s4** (main run): the only step that reads outcomes at e+4 and
  post-window money.

## Kill rules and why

All stated by Gabriel (brief, 2026-11-30), so all are confirmed.

s2 (`on_kill: stop`):

- **k1** `counts.join_rate < 0.90`: fewer than 90% of the amendment
  panel's (cycle, town, party) cells of cycles A and B on the exploration
  half are found in the incumbency panel. The cell is the unit the
  analysis uses (one row per election, town and party), so the rate is
  weighted by the rows the analysis sums.
- **k2** `balance.omnibus_p < 0.05` (decision 0017, point 3): the
  high-minus-low jump in `fin_female`, `fin_age`, `fin_higher_ed`,
  `finalist_eligible` and `ln_pop`. A p-value rule: it stops a valid
  design 1 time in 20.
- **k3** `placebo.fail == 1`: for `party_held_mayor_lag` or ln(1 +
  pre-window money per inhabitant), the jump is larger than a quarter of
  that variable's SD **and** its randomisation p is below 0.05. A valid
  design meets it less than 1 time in 10 (two p-value tests at 0.05, each
  needing the size condition too).
- **k4** `power.mde_link > 0.23`: the design cannot detect 0.23, half the
  personal swing of 0.468 in run 45252259366. MDE = 2.80 × the SD of the
  re-flip draws of the L1 contrast with `party_held_mayor_lag` as a
  stand-in, scaled by sqrt(0.25 / the stand-in's variance), as the 0012
  gate does.
- **k5** `counts.min_cell_races < 300`: races inside h in the smallest of
  the four cells.
- **k6** `estimates.finite != true`.

The card counts only k2 as a p-value rule (5%), because k3 reads a 0/1
field. k3 holds two p-value tests, each also needing the size condition,
so together the rules stop a valid design at most about 15 times in 100,
and less in practice.

s4 (`on_kill: stop`): `estimates.finite != true`.

Feasibility, Gabriel's arithmetic, recomputed by the gate: about 2,800
exploration-half races inside h over the two elections (campaign 0014's
gate counted 1,447 in 2016 and 1,378 in 2020); expected
`power.mde_link` 0.16 to 0.20.

## Budget and why

Stated by Gabriel (brief, 2026-11-30):

- `max_tasks` 2: exactly the two task steps.
- `max_explore_runs` 2: exactly the two run steps.
- `max_pipeline_runs` 0: no new data and no build.
- `max_model_jobs` 26: two tasks at about 5 jobs each leave about 16 for
  fix rounds.
- `end_by` 2026-12-15: 15 days. Campaign 0014, the same shape, took 30
  hours.

The forks' own budget is also his: `max_tasks` 2, `max_explore_runs` 2,
`max_pipeline_runs` 0, `max_model_jobs` 16.

When a budget runs out, nothing new starts and the tick files the
close-out.

## New data

None. Inputs, as they are: `mayor_incumbency_panel` (run 44766227487,
`data/derived/mayor_incumbency_panel/ca9d009aa3ce9e02/`,
`data/manifests/build/mayor_incumbency_panel.json`) and
`amendments_panel` (`data/derived/amendments_panel/dd3d052b58494477/`,
`data/manifests/build/amendments_panel.json`).

## Variants in scope for forks (guidance for the ideation job)

Not binding; the envelope and decision 0015 decide what may run. From
Gabriel's brief:

1. **measure**: S / P (the seat-holding fraction of the party's vote) as
   the measure.
2. **measure**: the largest single deputy's `share_t0` instead of the
   sum.

No sample, transform or question forks; no new datasets.

## What would change the plan

- **If k4 kills the gate**, the close-out report must say that the
  question is undecided, not answered, and what sample would decide it:
  the races per cell that would bring `power.mde_link` to 0.23 (the MDE
  falls about as one over the square root of the races), and whether the
  confirmation half or the 2024 election (cycle C, outcome 2028) could
  give them.
- **L5 is the hinge.** If L5 is flat, S does not measure access to money,
  and L1 to L3 cannot be read as a link, whatever their sign.
- **Only two elections, both after amendments became mandatory (2015)**:
  there is no period without budget power to compare against.
- **The money window ends half-way through the mayor's term**
  (`amendments_panel`'s post window ends in September of e+2).
- **S may proxy for local party organisation** in ways P does not absorb.
  Campaign 0017 tests the rival explanations.
- **Mergers.** S counts only deputies whose t0 party number had a
  finalist at m: 13 cycle-B deputies whose parties merged before 2020 are
  in no S.
- **Same exploration half** as campaigns 0011, 0013 and 0014. Any result
  is a further analysis of the same data.

## Provenance

Stated by Gabriel (brief, 2026-11-30). His brief says: "Use this brief as
my answers in the campaign-design skill. Decide anything it leaves open
yourself and list it under 'Decided by Claude Code' in the PR. Every
threshold and kill rule below is set and confirmed by me: do not ask me to
confirm them." From it:

- campaign 0016, slug `budget-power-link`, on new idea 0014, in one PR;
  no new data and no build;
- the context: the two exploration-half results and campaign 0014's two
  blunt tests; that the idea file says when it was formed and that
  everything is a further look at data already analysed;
- the measure (S, P, no seat holder, high at the median of joined rows
  inside h, the gate writing the median and the main run reading it), and
  that S is not randomised;
- the design: the estimator of `explore/0012_incumbency_main.py` loaded
  with importlib, triangular kernel at h = 0.135, clustered by
  municipality, 2,000 race re-flips, cell election × high; L1 to L6, the
  robustness list, the three declared estimates with Holm, the readings,
  and the limits;
- the four steps and their contents (gate fields, tests and figures),
  `self_repair: true`;
- every kill rule above and each step's `on_kill`, so all are confirmed;
- the forks envelope (2 forks, 1 per point, on killed and survived, types
  spec and measure, 0 new datasets, 3 steps per fork), its budget and the
  two non-binding variants;
- the budget and `end_by`; the feasibility figures; what the report must
  say if k4 kills it; opening the PR as `active`.

Decided by Claude Code, not asked (Gabriel approves them with the card):

- **Fork points: s2 only.** The brief lists [s2, s4], but s4's only kill
  rule is "finite", and the validator refuses a fork point whose only rule
  is "finite" (decision 0015, F4; `src/terrain/campaigns/forks.py`,
  `check_envelope`). Adding a rule to s4 would change the brief's kill
  rules, so the envelope is narrowed instead.
- **Panel deputies include substitutes** who served (`deputy_elected`
  false): they held the seat and its quota. The gate counts the rows.
- **The join compares party numbers as integers**; values that do not
  parse are counted and do not join. P is the first row's
  `party_share_t0` per cell; cells where it varies are counted.
- **Rows inside h** are |margin| < h (the triangular support), for the
  median, the terciles and the counts.
- **The terciles of S** are fixed by the gate (`measure.tercile_cuts`)
  and read by the main run, like the median, so the main run computes no
  cut of S.
- **The S and P bins** have fixed edges 0, 0.02, 0.05, 0.10, 0.15, 0.20,
  0.30, 0.40, 0.50, 0.75, 1.0.
- **Placebo SD**: unweighted, ddof 1, over the joined rows inside h.
  Pre-window money is the cell's summed `amend_pre_total` (January of e-1
  to September of e).
- **Seed and draws**: the 0012 gate's (20261122, 2,000), one sign matrix
  over every 2016 and 2020 race.
- **L2's terms**: per election an intercept, margin, win × margin and
  win; pooled win × S, win × P, S, P and each of these × margin; S and P
  standardised over the fit's rows; RI p by re-flipping races.
- **Holm** on the three two-sided RI p's; a declared estimate counts as
  positive when b > 0 and its Holm p < 0.05.
- **The reading is computed by code**: L5 positive = b > 0 and RI p <
  0.05; "near 0 with intervals that exclude 0.23" = neither L1 nor L2
  positive and both upper 95% bounds below 0.23.
- **L6** pools each of none, low and high over the elections with equal
  weights and reports the three contrasts with RI p's.
- **Robustness** applies to L1's contrast and reports clustered errors
  only, as in campaign 0014; the controls enter as pooled linear terms.
- **Figures**: four PNGs (binned party wins, L6 cell effects, terciles,
  L5 by cell); bins h/10 wide.
- **Test file names** `tests/test_explore_link_gate.py` and
  `tests/test_explore_link_main.py`.
- **`max_question_forks` 0**, because question is not among the brief's
  fork types.
- **`tests/test_forks.py`**: "0016" added to `WITH_ENVELOPE`, the list of
  campaigns that carry a fork envelope.

Probe: not recommended separately. The campaign is already probe-sized
(four steps, no new data), and its gate is the probe.

Closest paper: not asked, for the reason under "Read before this runs".

Builds dry-run: none needed; no build runs.

Not looked at: no outcome at e+4, no post-window money and no other
outcome of this campaign. Only counts from the two build manifests and
campaign 0014's gate record (races inside h per election). The numbers in
"Question" and the idea file are from Gabriel's brief.
