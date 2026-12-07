---
id: "0037"
title: "Do allied towns get their deputy's money as Pix rather than tied transfers? The close-race jump in Pix minus tied, cycles B and C (post hoc)"
status: active  # set by the planner on 2026-12-07; decided under Gabriel's delegation of 2026-12-07; post-hoc slot
idea: "0038"
owner: gabrielsgaspar
created: 2026-12-07
end_by: 2026-12-28
budget:
  max_tasks: 2
  max_explore_runs: 2
  max_pipeline_runs: 0
  max_model_jobs: 12
referee_not_applicable_ok: [R5]
self_repair: false
datasets: []
steps:
  # Gate: coverage, design counts, decision 0017 validity, pre-window placebo, realised MDE
  - id: s1
    kind: task
    type: explore
    draft: drafts/s1.md
    allowed_paths:
      - explore/0038_pixtied_gate.py
      - tests/test_explore_pixtied_gate.py
    after: []
  - id: s2
    kind: explore_run
    script: 0038_pixtied_gate
    after: [s1]
    kill_rules:
      - id: k1
        says: "Less than 95% of the post-window Pix plus tied reais on the cycle B and C rows inside h lie on rows with a population above 0 (set after seeing: records show 0 such rows without a population)"
        field: coverage.reais_share
        op: "<"
        value: 0.95
        confirmed: true
      - id: k2
        says: "Decision 0017: the omnibus randomisation p of the estimator fitted to the six predetermined covariates, cycles B and C pooled at h, is below 0.05 (set after seeing: decision 0008's balance table on these rows was seen)"
        field: validity.omnibus_p
        op: "<"
        value: 0.05
        confirmed: true
      - id: k3
        says: "The pre-window contrast jump (cycles B and C pooled, at h) is above 0.1115 in absolute value and its randomisation p is below 0.05 (set after seeing: the cycle C pre-window Pix jump alone was seen)"
        field: placebo.pre_fail
        op: "=="
        value: 1
        confirmed: true
      - id: k4
        says: "The realised MDE, 2.8016 x the municipality-clustered SE of the post-window contrast jump (cycles B and C pooled, at h), is above 0.223"
        field: power.mde
        op: ">"
        value: 0.223
        confirmed: true
      - id: k5
        says: "Some gate estimate, standard error or p-value is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
  # Main: the contrast and its readings
  - id: s3
    kind: task
    type: explore
    draft: drafts/s3.md
    allowed_paths:
      - explore/0038_pixtied_main.py
      - tests/test_explore_pixtied_main.py
    after: [s2]
  - id: s4
    kind: explore_run
    script: 0038_pixtied_main
    after: [s3]
    kill_rules:
      - id: k1
        says: "Precise null: the 95% upper bound of the post-window contrast jump (cycles B and C pooled, at h) is below 0.223 (set after seeing: both linear terms of the contrast are in record 45061701322)"
        field: contrast.ci_high
        op: "<"
        value: 0.223
        confirmed: true
      - id: k2
        says: "Some main-run estimate, standard error or p-value is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: stop
---

# 0037: Do allied towns get their deputy's money as Pix rather than tied transfers? (post hoc)

## Question

Idea 0038 (`research/ideas/0038-pix-allies-instrument.md`). In close
mayoral races of 2020 and 2024 on the exploration half, does a federal
deputy send a town his party narrowly won a larger part of his individual
amendment money as Pix (cash to the town treasury, no agreed object) and
a smaller part as tied transfers (agreements for a stated object, outside
health)? The estimand is the jump at the cutoff of
ln(1 + Pix reais per inhabitant) - ln(1 + tied reais per inhabitant),
post window, cycles B and C pooled, h = 7.5%, the linear estimator of
idea 0010. The smallest effect worth knowing is 0.223 log points
(ln 1.25).

**Post hoc (R-POSTHOC).** The idea was formed after campaign 0015 found
that allies get more Pix, and more Pix than tied money (Poisson, Holm p
0.0458, `research/explore-runs/0013/45061701322.md`), on the same rows.
That record also holds both linear terms of this contrast. Every result
of this campaign goes to the confirmation list only; none is a finding or
a test. The campaign adds the contrast's own standard error (its two terms
share rows), a pre-window placebo, decision 0017's validity test and a
fixed specification to register.

**Purpose: validity and a fixed line for a confirmation-half
registration, not a test.**

## Already known

Repository scan (`novelty_scan.py`, 2026-12-07: Pix minus tied,
transferências especiais, instrument), Consensus and web searches the same
day (idea 0038, "Literature and what is new").

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| Allies get more amendment money (this design) | explored on this half | `research/explore-runs/0010/44538371996.md`; Baião and Couto (2017) before Pix |
| Allies get more Pix; Pix minus tied in the Poisson scale | explored on this half | `research/explore-runs/0013/45061701322.md`, `research/explore-runs/0013/46428349852.md` |
| Pix minus tied as one linear contrast, with its own SE, placebo and validity test | new (post hoc) | the two terms only, separately, in record 45061701322 |
| Who receives Pix | explored, descriptive | Barbosa (2025); Transparência Brasil (web, unverified) |
| Close-race study of the instrument mix in the Pix era | new as far as found | searches of 2026-12-07 |

## Read before this runs

- **Baião and Couto (2017)**, "A eficácia do pork barrel", *Opinião
  Pública* 23(3) (abstract read via Consensus): the closest paper, the
  amount premium for co-partisan mayors before Pix. Not asked (planner
  run).
- **Barbosa (2025)**, "Transferências especiais: 'PIX' para quem?",
  *Cadernos de Finanças Públicas* (as cited in idea 0028 and the idea
  screen): descriptive. Not asked.
- **Brollo and Nannicini (2012)**, *APSR* (abstract read via Consensus):
  close races and the federal executive's transfers. Not asked.

## Steps and why

- **s1** (explore task): `explore/0038_pixtied_gate.py`. Coverage of the
  money on usable rows, design counts, decision 0017's validity test (the
  estimator on six predetermined covariates, one omnibus p), the
  pre-window contrast jump, and the realised MDE of the post-window
  contrast. It writes the post-window contrast's SE and MDE only, never
  its estimate, interval or p-value. Decision 0008's table is computed and
  shown, as decision 0017 asks, and decides nothing.
- **s2** (run): the gate. Any rule met skips s3 and s4.
- **s3** (explore task): `explore/0038_pixtied_main.py`. The declared
  contrast, its reading, and the reported lines (each cycle, 5% and 10%,
  the two terms, Pix minus health, Pix minus all non-Pix money, the
  extensive margin), with one figure.
- **s4** (run): the main run. Its rule k1 is the idea's "against"
  reading.

Common design (idea 0038, "Design"): exploration half only; cycles B and C;
h = 7.5% read by code from `research/explore-runs/0010/44484340952.json`
(the reader of `explore/0013_objects_gate.py`), uniform kernel; robustness
bandwidths 5% and 10%, declared now, all reported; the estimator of
`explore/0010_amendments_main.py` (`full_fit`: local linear, deputy fixed
effects, errors clustered by municipality, randomisation inference
re-flipping races, 2,000 draws, seed 20261115), loaded with importlib.

## Kill rules and why

Power pre-check (idea 0038): smallest effect worth knowing 0.223 log
points (Gabriel's 25% rule of 2026-11-18, `research/ideas/0010-amendments-share-of-quota.md`);
MDE 0.133 (independent terms) to 0.183 (perfectly opposed terms) from the
SEs in `research/explore-runs/0013/45061701322.md`. Single cycles are not
powered (0.18-0.26), so only the pooled contrast is tested.

s2 (`on_kill: skip_dependents`):

- **k1** `coverage.reais_share < 0.95`: weighted by reais, as the
  measurement rule of the campaign-design skill asks. A guard against a
  broken read or join: records show no row inside h without a population.
- **k2** `validity.omnibus_p < 0.05`: decision 0017, points 2 and 3. A
  valid design is stopped 1 time in 20.
- **k3** `placebo.pre_fail == 1`: decision 0017's lagged-outcome gate,
  with the size stated now: |pre-window jump| above 0.1115 (half of 0.223)
  and randomisation p below 0.05. The pre window ends in September of the
  election year (B: 2019-01 to 2020-09; C: 2023-01 to 2024-09). Cycle B's
  pre window has little Pix (66 rows inside h with any), so the pooled
  placebo leans on cycle C; both cycles are reported.
- **k4** `power.mde > 0.223`: R-POWER on the real rows (the planner's
  brief). It is expected to pass (bounds 0.133-0.183); it fails only if
  the two terms covary far more than opposite-and-perfect would allow, or
  the read is broken.
- **k5** `estimates.finite != true`: the library rule `finite`.

s4 (`on_kill: stop`):

- **k1** `contrast.ci_high < 0.223`: the "against" reading of idea 0038.
  A precise null below the smallest effect worth knowing kills the idea.
- **k2** `estimates.finite != true`.

**R-RULES.** Every rule and threshold is set before the contrast, its SE,
its pre-window jump or the covariate fits of decision 0017 have been
computed. But related numbers on the same rows have been seen, so k1, k2
and k3 of s2 and k1 of s4 are flagged **set after seeing** in their text
(each says what was seen), and no step of this campaign can count as
passing a test. Only k4 of s2 reads a number with no seen counterpart
beyond the bounds above. No p-value rule other than decision 0017's: k2
of s2 stops a valid design 5% of the time (the card's count), and k3,
which joins a p-value to a size condition, adds at most 5% more, so under
10% in all.

## Budget and why

`budget.py` (2026-12-07) suggests 2 tasks, 2 runs and 10 model jobs.

- `max_tasks` 2, `max_explore_runs` 2: the four steps.
- `max_pipeline_runs` 0: no data step; both datasets are built.
- `max_model_jobs` 12: two tasks at about 5 jobs each, and one fix round.
- `end_by` 2026-12-28: 21 days, ample for four steps.

Forks: none, by the planner's brief (2026-12-07): a post-hoc line is
useful only as one specification fixed in advance, and the robustness
bandwidths (5% and 10%) are already reported by the main run.

## New data

None. `amendments_panel` (`data/manifests/build/amendments_panel.json`)
and `amendments_objects` (`data/manifests/build/amendments_objects.json`)
are in the bucket. Neither holds a personal identifier in the columns read
(the `deputy` key is a TSE candidacy number, used only to join and as a
fixed effect).

## What would change the plan

- **s2 k2 met:** a predetermined covariate jumps at the cutoff in this
  design; the report should name the covariate, and nothing about the
  instrument mix can be read from these rows.
- **s2 k3 met:** allies already got more Pix relative to tied money before
  the election; the contrast is not a post-election choice.
- **s2 k4 met:** the terms covary so strongly that the pooled contrast is
  not powered; the report should give the SE, and the line goes to the
  confirmation list only as a pooled two-half estimate, if at all.
- **s4 k1 met:** the tilt towards Pix is below 0.223; with the Poisson
  result of campaign 0015 this would say the Pix premium is mostly a
  matter of scale, not instrument choice.
- **s4 survives:** a line for idea 0010's registration (Gabriel's step),
  which must list campaign 0015's fork f1 and this campaign as tried.
- The outcome is mostly zeros (under 11% of rows inside h have any Pix or
  tied money in a window); the extensive-margin line shows how much of the
  contrast is whether a town gets each instrument at all.

## Provenance

Decided by the planner under Gabriel's delegation of 2026-12-03 (extended
2026-12-05), brief w-pixallies of 2026-12-07:

- the idea (the screen's redesign of idea 0013), its estimand (cycles B
  and C, linear, h = 7.5%, campaign 0015's design), the smallest effect
  worth knowing (0.223) and the MDE bounds (0.133-0.183);
- the realised-MDE rule (k4 of s2, above 0.223 kills);
- a gate then a main run; forks none;
- status `active`, set by the planner on 2026-12-07 under Gabriel's
  delegation of 2026-12-07: this campaign takes the single post-hoc slot
  (campaign 0036 is not post hoc). It needs no new data, and its validity
  checks (decision 0017's covariate test and the pre-window placebo) are
  what a later confirmation-half registration needs.

Proposed by the worker (w-pixallies) within the brief, confirmed by the
planner when it merges this pull request:

- the other kill rules and their thresholds (coverage 0.95 by reais;
  decision 0017's omnibus p 0.05 on six covariates; the placebo size
  0.1115 with p 0.05; the main run's precise-null rule at 0.223);
- the robustness bandwidths 5% and 10%;
- the reported lines (each cycle, the two terms, Pix minus health, Pix
  minus all non-Pix money, the extensive margin);
- `max_model_jobs` 12 and `end_by` 2026-12-28; `self_repair: false` (no
  data step).

Design counts read by the worker on 2026-12-07 from the exploration-half
derived files (counts only, no outcome contrast, no money by side): rows,
towns and deputies inside h per cycle and side, and rows with Pix or tied
money above 0 per cycle and window (idea 0038, "Design").

Builds dry-run: none needed (no build).
