---
id: "0046"
title: "Lame-duck money: do federal deputies who lost re-election stop paying their base towns in the year after the vote, 2014 and 2018 terms?"
status: active  # set by the planner on 2026-12-08; decided under Gabriel's delegation of 2026-12-07; regular slot
idea: "0047"
owner: gabrielsgaspar
created: 2026-12-08
end_by: 2026-12-29
budget:
  max_tasks: 2
  max_explore_runs: 2
  max_pipeline_runs: 0
  max_model_jobs: 14
referee_not_applicable_ok: [R5]
self_repair: false
datasets: []
steps:
  # Gate: coverage, the two pre-vote placebo terms (validity) and their MDE; no payment of t0 + 5 is read
  - id: s1
    kind: task
    type: explore
    draft: drafts/s1.md
    allowed_paths:
      - explore/0047_lameduck_gate.py
      - tests/test_explore_lameduck_gate.py
    after: []
  - id: s2
    kind: explore_run
    script: 0047_lameduck_gate
    after: [s1]
    kill_rules:
      - id: k1
        says: "Coverage (idea 0047 k1, deputy-terms): fewer than 600 exploration-half deputy-terms (t0 2014 and 2018) with a linked CGU author, a base pair and a run at t1 on the gate rows (set knowing treatment-side counts only: the idea counted 736)"
        field: coverage.deputy_terms
        op: "<"
        value: 600
        confirmed: true
      - id: k2
        says: "Coverage (idea 0047 k1, losers): fewer than 150 of those deputy-terms lost at t1 (set knowing treatment-side counts only: the idea counted 273)"
        field: coverage.lost_terms
        op: "<"
        value: 150
        confirmed: true
      - id: k3
        says: "Power at the gate (idea 0047 k2, R-POWER with margin): 2.8016 x the larger of the deputy-term-clustered and town-clustered SEs of the placebo term (lost x year t0 + 3, and separately lost x year t0 + 4) of the planned model on rows t0 + 2 to t0 + 4, the larger of the two placebo MDEs, is above 0.0339 (0.8 x 0.0424) (set after seeing: the idea's pre-check computed it, 0.0310)"
        field: power.mde
        op: ">"
        value: 0.0339
        confirmed: true
      - id: k4
        says: "Validity (idea 0047 k3): in either placebo fit, the placebo term has a deputy-term-clustered p below 0.05 and an absolute value of at least 0.0212 (half of 0.0424): deputies who will lose already paid their bases differently before the vote"
        field: placebo.validity_fail
        op: "=="
        value: 1
        confirmed: true
      - id: k5
        says: "Some gate estimate, standard error or p-value is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
  # Main: the lost x (year = t0 + 5) term b, its realised MDE and its reading
  - id: s3
    kind: task
    type: explore
    draft: drafts/s3.md
    allowed_paths:
      - explore/0047_lameduck_main.py
      - tests/test_explore_lameduck_main.py
    after: [s2]
  - id: s4
    kind: explore_run
    script: 0047_lameduck_main
    after: [s3]
    kill_rules:
      - id: k1
        says: "Power at the main run (idea 0047 k4): the realised MDE of b (the lost x year t0 + 5 term), 2.8016 x the larger of its deputy-term-clustered and town-clustered SEs, is above 0.0424; the run is inconclusive and cannot count as a test"
        field: power.mde
        op: ">"
        value: 0.0424
        confirmed: true
      - id: k2
        says: "Against the idea (idea 0047 k5): the 95% interval of b (deputy-term clusters) lies inside (-0.0424, 0.0424): losing re-election changes the chance a deputy pays a base town in the year after the vote by less than 25% of the base rate either way"
        field: contrast.inside_band
        op: "=="
        value: 1
        confirmed: true
      - id: k3
        says: "Some main-run estimate, standard error or p-value is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: stop
---

# 0046: Lame-duck money

## Question

Idea 0047 (`research/ideas/0047-lame-duck-money.md`). Each year's budget
amendments are written in October to December of the year before, so the
individual amendments paid in t0 + 5 (2019, 2023) are written by the
outgoing Câmara after the October election of t0 + 4 (2018, 2022), by
deputies who already know whether they won. Since EC 86/2015 those
amendments must be paid. If a deputy pays her base towns to win votes
there, a deputy who has just lost has no reason to keep paying them: her
base towns' chance of a payment in t0 + 5 should fall against the same
towns' payments from deputies who won. The unit is deputy x base town x
payment year (`deputy_base_panel` pairs of t0 = 2014 and 2018, linked
authors, deputies who ran at t1); the outcome is any individual amendment
payment in the year (t0 + 2 to t0 + 4 from `paid_now_any`, t0 + 5 from
`paid_next_any` of the t0 + 4 row); the model is `paid_any ~ D | pair +
town x year` with D = lost x (year = t0 + 5), errors clustered by
deputy-term, town clusters beside them. Prediction: b < 0. The smallest
effect worth knowing is 25% of the re-elected deputies' pre-vote base rate
(0.1695), 0.0424. Exploration half only (decisions 0001 and 0011). For
Paper 2 it is the cleanest test of the electoral motive behind base-town
money; for Paper 1 it asks whether the money that reaches allied mayors is
an electoral investment of the deputy.

**Not post hoc (R-POSTHOC).** No record compares deputies' payments by
whether they won at t1 (idea 0047, "Not post hoc"). Idea 0035's main run
split speeches by `ran_t1`, not money and not by winning; idea 0042 read
`paid_now_any` in 2017-2024 by the mayor's eligibility. The idea's power
check read payments of t0 + 2 to t0 + 4 only and printed their base rates
and the placebo SEs, no coefficient. `paid_next` of the last term year has
never been read by re-election status, and this design reads it only in
s4.

**Active:** set by the planner on 2026-12-08 under Gabriel's delegation
of 2026-12-07, in a regular slot, once campaign 0043's close-out (#1012)
merged; campaigns 0044 (idea 0046, rebuilding after rain) and 0045 (idea
0043, post hoc) are the other two active campaigns. The three share no
path.

## Already known

Idea 0047, "Closest work" (searches of 2026-12-08), the candidate file
(`research/papers/idea-candidates-2026-12-08d.md`, C3) and the records:

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| Deputies' payments to base towns after losing re-election, against re-elected colleagues paying the same towns | new, as far as found | idea 0047; candidate file C3 |
| Term-limited legislators still submit amendments, steered by future careers (Mexico) | published, other design | Kerevel (2015), *Legislative Studies Quarterly* |
| Lame-duck mayors raise less grant money (Portugal) | published, mayors | Veiga et al. (2019), *JLEO* |
| Lame-duck roll-call voting (US House) | published, votes | Rothenberg et al. (2000); Goodman et al. (2004) |
| Amendments as a cause of deputies' votes in Brazil | published, other direction | Baião and Couto (2017); Santos et al. (2023) |
| Base-town money not timed to the mayor's eligibility or the deputy's own race | explored on this half, precise nulls | campaigns 0040 and 0042 (`research/explore-runs/0042/48011014992.md`, `research/explore-runs/0044/48049798562.md`) |

## Read before this runs

- **Kerevel (2015)**, "Pork-Barreling without Reelection? Evidence from
  the Mexican Congress", *Legislative Studies Quarterly* (abstract via
  Consensus, unverified): the closest legislator design. Not asked
  (planner run).
- **Veiga et al. (2019)**, *Journal of Law, Economics and Organization*
  (abstract, unverified): lame-duck mayors and grants. Not asked.
- **Bonfim et al. (2023)**, "Mandatory Individual Amendments", *Brazilian
  Political Science Review* (abstract, unverified): EC 86/2015 and
  execution. Not asked.

## Steps and why

- **s1** (explore task): `explore/0047_lameduck_gate.py`. It classifies
  each deputy-term (won, lost, did not run at t1), counts the design (the
  idea's k1) and fits the planned model twice to the pre-vote rows t0 + 2
  to t0 + 4, once with the placebo lost x (year = t0 + 3) and once with
  lost x (year = t0 + 4). Their SEs give the MDE (k3, the idea's k2) and
  their coefficients the validity test (k4, the idea's k3). It never reads
  a payment of t0 + 5: `paid_next`, `paid_next_any` and `pix_next` are not
  loaded, and `paid_now_any` is loaded only for t0 + 2 to t0 + 4.
- **s2** (run): the gate. Any rule met skips s3 and s4.
- **s3** (explore task): `explore/0047_lameduck_main.py`. The declared b
  on t0 + 2 to t0 + 5, its realised MDE, its reading, and the idea's
  reported lines: deputies who did not run against those who won,
  ln(1 + reais), t0 = 2018 with Pix only, t0 = 2014 alone.
- **s4** (run): the main run. Its k1 is the idea's main-run power rule
  (k4), its k2 the idea's "against" reading (k5).

Design counts (exploration half, `deputy_base_panel/faff4c7370835611`,
SHA-256 checked against the manifest; profile of 2026-12-08 in the
worker's scratchpad, `profile.py` and `profile2.py`; treatment side and
row keys only, no payment of t0 + 5 read, not even as a mean; no
coefficient or SE computed):

- Linked deputy-terms (t0 2014 / 2018): 495 / 456; ran at t1 360 / 376;
  of those won 214 / 249 and lost 146 / 127 (**736 and 273**, as the idea
  counted); did not run 135 / 80 (215). `ran_t1`, `author_linked` and
  `elected_t0` are constant within every deputy-term.
- Gate rows (t0 + 2 to t0 + 4): **43,206** in 14,402 pairs and 2,770
  towns. t0 + 5 rows (from the t0 + 4 rows, every one with a non-null
  `paid_next_any` flag): 14,402, 4,020 of them lost; main rows 57,608.
- Identifying cells (note N016): 2,512 of the 5,328 town-years of t0 + 5
  hold both a lost and a won pair (8,203 rows, 3,352 lost); the same 2,512
  of 5,328 for t0 + 3 and t0 + 4; 875 town-years of t0 + 5 hold one row
  (singletons, dropped by the fit).
- Did-not-run rows (t0 + 2 to t0 + 4): 12,897.
- Pix line (t0 = 2018, source rows 2019-2022): 29,108 rows, 7,172 lost.

**Who counts as won.** Won = the deputy id is among the elected
federal deputies (`elected_t0`) of the t0 + 4 pairs, as the idea fixes it.
Those pairs are exploration-half towns where the deputy has at least 5% of
the vote, so a deputy re-elected at t1 with no such town would be read as
lost. The profile finds 462, 448 and 449 elected deputy ids in the 2014,
2018 and 2022 pairs (513 seats each). Among the 273 lost deputy-terms, 47
have no t0 base town with a t1 share of at least 5% (the group a missed
winner would fall in; 11 of the 463 winners look the same) and 45 sat in
the next legislature as substitutes without being elected. So at most
about 47 of the 273 can be winners read as lost; such errors pull b
toward zero. The gate writes these counts; no rule reads them.

No data on main gives national t1 elected status by Câmara deputy id
(checked 2026-12-08 at the planner's request on PR #1016):
`camara_deputies` (`deputados.csv`) has the first and last legislature but
no election result, and its `cpf` is empty for legislatures 55-57;
`camara_speeches` lists who sat in each legislature, substitutes included,
not who was elected; `tse_general` has `CD_SIT_TOT_TURNO` for every
candidacy, but only in the raw zips, and the link from a t0 candidacy to
its t1 candidacy is by CPF inside the `deputy_base_panel` build, which
writes `elected_t0` for exploration-half pairs only; `tse_candidates` is
municipal elections only. A national won/lost flag needs a build change
(a `won_t1` column of `pairs`), outside this campaign (no build). So the
idea's rule stays and the bound above is reported.

## Kill rules and why

Power pre-check (idea 0047): smallest effect worth knowing **25% of the
base rate of any payment**, campaign 0036's money yardstick for idea 0035
(`research/campaigns/0036-disasters-in-the-base/campaign.md`), used again
by idea 0042; 0.25 x 0.1695 = 0.0424, stated first. MDE of the exact
planned model on the two placebo terms (rows t0 + 2 to t0 + 4, 40,581
fitted after singletons): lost x (t0 + 3) 0.0263, lost x (t0 + 4) 0.0310
(binding; deputy-term SE 0.0111, town SE 0.0089); margin 0.73 against the
0.8 bar of 0.0339. The main run adds a fourth year per pair.

s2 (`on_kill: skip_dependents`):

- **k1** `coverage.deputy_terms < 600` and **k2** `coverage.lost_terms <
  150`: the idea's k1, its two bars, counted on the gate rows. Rows, not
  money: every pair-year is one row of an unweighted fit, and the rule
  counts the deputies the clusters are made of. The profile shows 736 and
  273.
- **k3** `power.mde > 0.0339`: the idea's k2, R-POWER with the wave's 0.8
  margin, the larger of the two placebo MDEs, each from the larger of its
  two SEs. Expected to pass (0.0310).
- **k4** `placebo.validity_fail == 1`: the idea's k3. Two p-value tests
  joined to a size bar (|term| at least 0.0212): a valid design is stopped
  at most about 10% of the time (5% per term), less with the size bar; at
  the pre-check's SEs, 0.0212 is about two deputy-term SEs.
- **k5** `estimates.finite != true`: the library rule `finite`.

s4 (`on_kill: stop`):

- **k1** `power.mde > 0.0424`: the realised MDE of b, the larger of the
  two clusterings; above 0.0424 the run is inconclusive.
- **k2** `contrast.inside_band == 1`: the idea's "against" reading, b's
  95% interval (deputy-term clusters, b -/+ 1.959964 SE) inside (-0.0424,
  0.0424). A significant b < 0 smaller than 0.0424 reads "consistent" but
  still meets k2: the idea asks for a drop worth knowing.
- **k3** `estimates.finite != true`.

**R-RULES.** Every threshold is the idea's, set on 2026-12-08 before any
payment of t0 + 5 was compared by re-election status. Two numbers they read
were seen in some form: k3's placebo SEs (the idea's pre-check) and k1-k2's
treatment-side counts (the idea's and this profile's). Those rules are
flagged in their text. They are gate rules, not tests of the claim; the
placebo coefficients k4 reads were fitted by the idea's script but never
printed, and the main-run rules (s4 k1, k2) read numbers no one has seen.
The p-value rule is s2 k4, at most about 10% false stops.

## Budget and why

`budget.py` (2026-12-08) suggests 2 tasks, 2 runs and 14 model jobs
(2 tasks x 7, the 90th percentile).

- `max_tasks` 2, `max_explore_runs` 2: the four steps.
- `max_pipeline_runs` 0: no data step; the panel is built.
- `max_model_jobs` 14: as suggested; two tasks with a fix round each.
- `end_by` 2026-12-29: 21 days, as campaigns 0040, 0042 and 0044.

Forks: none. The idea lists no fork, and the planner's brief (2026-12-08)
names none; its variants are reported lines of s3.

## New data

None. `deputy_base_panel` (`data/manifests/build/deputy_base_panel.json`,
`pairs.parquet` and `pair_years.parquet`, exploration-half rows only) is in
the bucket. It holds the Câmara's numeric deputy id of public officials
only; no name, CPF, voter id or CGU author code.

Campaigns 0044 and 0045 run at the same time on other data and scripts;
this campaign's paths are only the four files above. Campaigns 0036, 0038,
0039 and 0040 read the same panel (all done): a reader should not pool
them as independent evidence, since they share the payment columns.

## What would change the plan

- **s2 k1 or k2 met:** a read or join failed (the profile has 736 and
  273); fix the script.
- **s2 k3 met:** the placebo SE is far above the pre-check's; the read or
  the row rule differs from the idea's.
- **s2 k4 met:** deputies who will lose already paid their bases
  differently before the vote (anticipation, or different deputies); the
  year after cannot be read as the end of the electoral motive. The report
  names which placebo year failed.
- **s4 k1 met:** inconclusive, `parked`. Pooling t0 = 2010 would need
  the money of 2011-2015, which the panel does not hold.
- **s4 k2 met:** defeated deputies keep paying their base towns; with
  campaigns 0040 and 0042 it says base-town money follows something other
  than the next election (mayors, party, a later career, or the town's
  own requests). Read with the "who counts as won" bound above: errors
  there pull b toward zero.
- **s4 consistent (b < 0, p < 0.05) and k2 not met:** a line for a
  confirmation-half registration (Gabriel's step). A drop may still come
  from lost pull in the ministries after 1 February of t0 + 5 rather than
  the choice of towns; the Pix line (town fixed when written) is the
  closest read of the choice, and a build reading the town named in each
  amendment of budget year t0 + 5 would separate them (a suggestion, not
  a step).
- **s4 opposite (b > 0, p < 0.05):** defeated deputies pay their bases
  more, for example to keep a local career (a mayoral run in t0 + 6).

## Provenance

Decided by the planner under Gabriel's delegation of 2026-12-03 (extended
2026-12-05 and 2026-12-07), brief w-lameduckcamp of 2026-12-08:

- the idea, its claim, prediction, unit, base rule, treatment, outcome,
  model, clustering, the smallest effect worth knowing (0.0424), every
  kill rule of the idea and its threshold (coverage 600 and 150, the gate
  power rule 0.0339, validity p 0.05 with size 0.0212, the main power rule
  0.0424, the "against" band 0.0424, `finite`), all as fixed in idea 0047
  on 2026-12-08;
- a gate (coverage, power with the idea's margin on the exact planned
  model's placebo terms, validity of the pre-vote placebo terms, finite),
  then the main run (power, against, finite); the idea's reported lines
  reported only; forks none;
- not post hoc; no build; no catalog edit;
- status `active`, set by the planner on 2026-12-08 under Gabriel's
  delegation of 2026-12-07, in a regular slot.

Proposed by the worker (w-lameduckcamp) within the brief, confirmed by
the planner when it merges this pull request:

- the coverage rule as two fields (k1, k2); the validity and "against"
  rules as 0/1 fields (`placebo.validity_fail`, `contrast.inside_band`);
- the two placebo fits as separate fits, each with one placebo term, as
  the idea's power script fitted them (so the gate reproduces 0.0263 and
  0.0310); p-values from the normal distribution, as earlier campaigns;
- the row rule: the gate loads `paid_now_any` only for t0 + 2 to t0 + 4
  and never loads `paid_next`, `paid_next_any` or `pix_next`;
- the "who counts as won" counts at the gate (reported, no rule);
- the reading precedence ("consistent" and "opposite" before "against",
  as campaign 0044) and the flags on k1, k2 and k3 of s2;
- the idea's fifth reported line, the deputy's t1 base towns that were
  not t0 bases, is declared in the idea, not run: `deputy_base_panel`
  holds a deputy's towns only where she had at least 5% at t0, and a
  deputy who lost at t1 has no pairs of the next term, so a loser's new
  t1 bases have no rows; set before any outcome was read;
- `max_model_jobs` 14, `end_by` 2026-12-29, `self_repair: false` (no data
  step), `referee_not_applicable_ok: [R5]` (both steps estimate).

Design counts read by the worker on 2026-12-08 from the exploration-half
derived files (`profile.py` and `profile2.py` in the worker's scratchpad:
counts on the treatment side and row keys; no payment of t0 + 5, no
coefficient, no SE).

Builds dry-run: none needed (no build).
