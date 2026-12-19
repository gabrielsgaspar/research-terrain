---
id: "0043"
title: "Pix to allies before the mayor's re-run: do towns whose mayoralty the deputy's party narrowly won in 2020 get more of that deputy's Pix in January 2023 to September 2024? (post hoc)"
status: promising
created: 2026-12-08
updated: 2026-12-18
datasets:
  - amendments_panel
  - amendments_monthly
  - cgu_amendments
kill_criteria:
  - "Coverage (gate): fewer than 150 cycle B rows inside h = 7.5% (win and lose sides pooled, no contrast) have any late-window Pix (January 2023 to September 2024) from the row's deputy. Set 2026-12-08 before any late-window payment was read; proposed by the worker w-ideas6, decided by the planner under Gabriel's delegation of 2026-12-03 (extended 2026-12-05 and 2026-12-07)."
  - "Power at the gate (R-POWER with margin): 2.8016 x the municipality-clustered SE of the primary model (cycle B rows, h = 7.5%, uniform kernel, local linear, deputy fixed effects) fitted to the pre-window outcome ln(1 + amend_pre_total / population_m) is above 0.178 (0.8 x 0.223). Computed 2026-12-08 by the worker: 0.134. Same date and delegation."
  - "Validity (gate, decision 0017): the omnibus randomisation p of the estimator fitted to the six predetermined covariates of idea 0038 on cycle B rows at h is below 0.05. Set after seeing (R-RULES): decision 0008's balance tables and campaign 0037's omnibus test include these rows."
  - "Lagged outcome (gate, decision 0017): the jump in ln(1 + amend_pre_total / population_m) on cycle B rows at h is larger than 0.1115 in absolute value (half the smallest effect worth knowing) and its randomisation p is below 0.05. Set after seeing (R-RULES): a pre-window money placebo on rows that include cycle B was read in campaign 0011's gate."
  - "Power at the main run: the realised MDE, 2.8016 x the municipality-clustered SE of the late-window jump, is above 0.223: the run is inconclusive and cannot count as a test. Same date and delegation."
  - "Against the idea (main run): the 95% upper bound of the late-window jump is below 0.223: allies' premium in the re-run's approach, if any, is smaller than a 25% rise. Same date and delegation."
  - "Any gate or main-run estimate, standard error or p-value is not a finite number (the library rule `finite`)."
related: ["0038", "0012", "0010", "0042"]
---

# 0043: Pix to allies before the mayor's re-run (post hoc)

Worker w-ideas6, planner run of 2026-12-08 (wave 9). Candidate C1 of
`research/papers/idea-candidates-2026-12-08b.md`. Decided by the planner
under Gabriel's delegation of 2026-12-03 (extended 2026-12-05 and
2026-12-07).

## Claim

The reversal of the incumbency curse sits in one cohort: mayors' parties
that narrowly won in 2020 and re-ran in 2024
(`research/papers/budget-power-incumbency.md`, section 2). Campaign 0037
found, post hoc, that a deputy's allied towns (her party narrowly won the
mayoralty) get more of her money as Pix in the 21 months after the election
(0.254 log points, `research/explore-runs/0038/47959494013.md`). If deputies
use Pix to keep allied mayors in office, the premium should still be there,
or grow, in the 21 months before the allied mayor's re-run: January 2023 to
September 2024. That is Paper 1's open link in its sharpest form: money to
the local incumbent's town, from her party's deputy, just before the
election where the curse reversed.

## This idea is post hoc (R-POSTHOC)

It was formed after campaign 0037's result on the same rows (cycle B is half
of 0037's sample). The campaign title ends "(post hoc)"; any result goes to
the confirmation list only, never into evidence as a test. No payment of
2023 or 2024 by a row's deputy to a cycle B town has been computed: the
derived files stop at October 2022 for cycle B
(`data/contracts/amendments_monthly.md`). Related numbers have been read:
the town's Pix from every author, January 2021 to September 2024
(`amend_after_pix` of `mayor_incumbency_panel`), entered campaign 0014's
town-money line S5 (`research/explore-runs/0012/45252259366.md`).

(added 2026-12-08) Campaign 0013 s6/f2
(`research/explore-runs/0010/45036043356.md`,
`research/explore-runs/0010/45040009981.md`) recorded the 2023-2024 allied
jump on cycle C rows (the 2024 races' pre-election window), a related
number on other rows; it is not this idea's outcome (cycle B rows,
2023-2024 payments, not in any derived file). Rules whose thresholds could
have been informed by it are flagged set after seeing: none. Every
threshold comes from the 0.223 rule (Gabriel's 25% rule; 0.178 = 0.8 x
0.223, 0.1115 = half of it) or from a count (the coverage floor of 150
rows), and none cites a cycle C magnitude. The cycle C density count in
the power pre-check (345 of 4,400 rows) comes from idea 0038, not from
these records.

## Prediction (declared before any late-window payment is read)

- **Allied premium in the re-run's approach:** the jump at the cutoff of
  `y_late = ln(1 + Pix paid by the row's deputy to the town, 2023-01 to
  2024-09, / population_m)` is above 0.
- Readings of the main run: *consistent* (confirmation list only) if b > 0
  with randomisation p < 0.05; *against* if the 95% upper bound is below
  0.223; anything else *undecided*.
- Reported, not tested: the same with all individual money (Pix, health and
  tied); Pix from amendments of budget years 2023-2024 only (new money,
  not old commitments paid late); 2024 (January-September) and 2023 apart;
  the late-minus-early contrast `y_late - ln(1 + Pix 2021-01 to 2022-09 /
  population_m)`; h = 5% and 10%; rows of deputies re-elected in 2022
  apart from the rest (a count of each is reported first).

## Design

Campaign 0037's estimator on cycle B only (`explore/0038_pixtied_main.py`,
`full_fit` of `explore/0010_amendments_main.py`):

- **Rows.** `amendments_panel` cycle B: a deputy elected in 2018 and a town
  in her state where her party had a 2020 mayoral finalist; exploration
  half only (decision 0011); population above 0.
- **Treatment.** `win`, the deputy's party's finalist won in 2020.
- **Window.** h = 7.5%, uniform kernel, as idea 0010 fixed it (decision
  0008's covariate rule); 5% and 10% reported.
- **Estimator.** Local linear in the margin, deputy fixed effects,
  municipality-clustered errors, randomisation inference re-flipping races
  (2,000 draws, seed 20261115).
- **Outcome.** `y_late` above. The money of a deputy who left office in
  2023 is mostly old commitments; the deputy effects absorb her level, and
  the re-elected split is reported.

**Design counts (exploration half, from the derived files, no late-window
money):** cycle B rows inside h with a population: 3,894 in 806 races and
785 towns (h = 5%: 2,637 rows; 10%: 5,214).

## Power pre-check (R-POWER, honest-power rule of wave 9)

**(a) Smallest effect worth knowing, stated first: 0.223 log points**
(ln 1.25), Gabriel's 25% rule of 2026-11-18 for the alliance premium
(`research/ideas/0010-amendments-share-of-quota.md`, kill criteria;
campaign 0011 k3), as idea 0038 used it.

**(b) MDE (2.8016 x SE, decision 0007) from the exact planned model fitted
to outcomes that cannot carry the treatment, on the same rows** (worker
script `power_rd.py`, kept in the worker's scratchpad; SEs and counts
printed, no coefficient):

| Stand-in outcome (cycle B rows, h = 7.5%, deputy FE, clustered by town) | Rows with money above 0 | SE | MDE | MDE / 0.223 |
| --- | --- | --- | --- | --- |
| ln(1 + all individual money, pre window 2019-01 to 2020-09 / pop) | 303 | 0.0477 | 0.134 | 0.60 |
| ln(1 + all individual money, January-September 2020 / pop) | 228 | 0.0387 | 0.109 | 0.49 |
| Same as the first, h = 10% | 414 | 0.0424 | 0.119 | 0.53 |
| Recorded: ln(1 + Pix / pop), post window 2021-01 to 2022-09, cycle B (`research/explore-runs/0013/45061701322.md`, the realised SE of a real outcome on these rows) | 291 (idea 0038) | 0.0515 | 0.144 | **0.65** |

The binding number is the largest, **0.144, margin 0.65** (at most 0.8
passes). The density check: 7.8% of cycle C rows inside h had Pix in
2023-01 to 2024-09 (345 of 4,400, a recorded count in idea 0038), against
7.3% of cycle B rows in the post window, so the late outcome should not be
much noisier than the recorded one. The gate recomputes the first row
(kill rule "Power at the gate"); the main run reads the realised SE
(kill rule "Power at the main run").

**R-RULES.** Every threshold above is set before any late-window payment
exists in a derived file. The validity and lagged-outcome rules are flagged
"set after seeing" because related numbers on these rows were read in
campaigns 0011 and 0037.

## Main threats, stated now

- **Carry-over, not targeting.** Pix committed in 2021-2022 and paid in
  2023 would show the old premium again. The reported split by amendment
  year (2023-2024 budgets only) separates new money from old.
- **The deputy changed.** Of the 2018 deputies, those not re-elected stop
  writing new amendments; the premium then comes only from re-elected
  deputies (the reported split). A party-level design (the party's 2022
  deputies) is the obvious fork, kept for the campaign's envelope.
- **Rules of 2024.** The ban on voluntary transfers in the three months
  before the election and the Supreme Court's suspension of Pix payments
  in August 2024 hit both sides of the cutoff alike; the window ends in
  September 2024.
- **Selection of rows.** Rows exist where the party had a finalist in
  2020, fixed before the late window: no post-treatment selection.
- **Post hoc.** The alliance premium was seen on half of these rows.

## Closest work (novelty, searches of 2026-12-08)

- Baião and Couto (2017), *Opinião Pública* 23(3) (abstract): a close-race
  design on the mayor's party; more amendments proposed and paid to
  co-partisan mayors' towns, and only transfers to town halls bring the
  deputy votes. Before Pix; amount, not timing toward the mayor's re-run.
- Brollo and Nannicini (2012), *APSR* 106(4): the president's coalition
  gives aligned mayors about a third more infrastructure transfers in
  pre-election years. The executive, not a deputy.
- Gainza et al. (2021), *Regional Studies* (abstract): aligned mayors in
  Brazil benefit especially ahead of elections (panel, fixed effects).
- Press counts of 2024 (GloboNews, Folha, as reported by Congresso em Foco
  and Jornal Opção; web, unverified): the towns that got the most Pix
  re-elected over 90% of their mayors. Descriptive, no design.
- No study found that estimates, in close races, whether a deputy's Pix to
  allied towns continues into the 21 months before the allied mayor's
  re-run. **Novelty: partly new.**

## Data needed

- `amendments_panel` cycle B (rows, margin, win, population, covariates;
  `amend_pre_total` for the gate).
- A small owner build: cycle B's months of `amendments_monthly` extended
  from 2022-10 to 2024-10 (the same author link and code; the contract
  already counts a linked author's payments in every month), with the
  amendment's budget year kept so that new money can be split from old.
  From `cgu_amendments` on the bucket; no new acquire, no personal
  identifier, a few MB.

## Status

- 2026-12-08: proposed (worker w-ideas6, wave 9; decided by the planner
  under Gabriel's delegation of 2026-12-03, extended 2026-12-05 and
  2026-12-07). Post hoc: needs the post-hoc slot.
- 2026-12-08: exploring. Campaign 0045 (`research/campaigns/0045-allied-pix-rerun/`)
  starts when this pull request merges.
- 2026-12-18: promising, the recommendation of campaign 0045's close-out report (`research/campaigns/0045-allied-pix-rerun/report.md`); Gabriel accepts it by approving this pull request. The gate and the main run survived: the late-window jump was 0.386 (95% interval 0.253 to 0.519, randomisation p 0.0005) with a realised MDE of 0.19, but the idea is post hoc, so nothing here is a finding.

## Log

- The owner pull request that adds this file and
  `research/papers/idea-candidates-2026-12-08b.md`.
