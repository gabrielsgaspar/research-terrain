---
id: "0026"
title: "Brokers on the ballot, follow-up: health-claim candidacies after a SAMU base, without towns served from next door, in shares and counts"
status: parked
created: 2026-12-04
updated: 2026-12-06
datasets:
  - tse_candidates
  - municipalities
  - samu_panel
  - ibge_boundaries_2024
  - municipal_neighbours
kill_criteria:
  - "Treated towns (gate): fewer than 300 exploration-half towns first treated 2012-2023 are left after towns that border a town with an earlier SAMU unit are dropped (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Power (gate): the minimum detectable effect at 80% power is above 25% of the baseline health-claim share (library rule power_mde_share), computed on the pre-period placebo of the main specification (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Pre-trend placebo (gate, decision 0017 point 3 style): the placebo coefficient of the main specification at a false treatment date one cycle before the unit is larger in absolute value than the minimum detectable effect and its p is below 0.05 (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Main run: the minimum detectable effect at 80% power is above 25% of the baseline health-claim share (library rule power_mde_share), or an estimate is not finite (library rule finite) (decided by the planner under Gabriel's delegation of 2026-12-03)."
related: ["0021"]
---

# 0026: Brokers on the ballot, follow-up: without towns served from next door, in shares and counts

## Claim

Idea 0021 (`research/ideas/0021-brokers-on-the-ballot.md`) asks whether
the arrival of SAMU 192, the federal mobile emergency service, shrinks
the market for council candidates who claim a health service in their
ballot name ("Zé da Ambulância"). Campaign 0022 tested it on the
exploration half and named two limits of its own design
(`research/campaigns/0022-brokers-on-the-ballot/report.md`, "Limits"
and decision 3):

1. A SAMU base also serves the towns around it. Towns served from a
   neighbour's base sat among the controls, and treated towns may have
   been served from next door before their own base arrived.
2. The outcome was a share of candidacies. A share can fall because
   fewer brokers run or because more other candidates run.

This idea asks the same question with both limits fixed: towns that
border a town with an earlier SAMU unit are dropped, and the count of
health-claim candidacies is a second outcome. Since campaign 0022 found
a pre-trend in the treated towns, the main specification keeps the
triple difference against other-service claims and adds a linear trend
for the treated towns of each stack.

## Prediction

Declared before any outcome of this idea was read (campaign 0022's
results were read; see Provenance).

- After the first SAMU unit is based in a town that no neighbour served
  first, the health-claim share falls relative to the other-service
  share in the same town (the triple difference, with the treated
  trend), and the count of health-claim candidacies falls relative to
  the count of other-service claims.
- Against the idea: no fall, or the same fall in other-service claims.

## Why economists would care

As idea 0021: whether universal public provision crowds out clientelist
brokers (Stokes, Dunning, Nazareno and Brusco 2013; Bobonis, Gertler,
Gonzalez-Navarro and Nichter 2022, AER), on the supply of candidates.
The follow-up adds what a referee would ask first: is the control group
already treated by a neighbour's base, and is the pattern in who runs or
only in how many run?

## Closest work (novelty check, 2026-12-04)

Repository scan (`.claude/skills/campaign-design/scripts/novelty_scan.py`
on SAMU, neighbour, contiguity, spillover, ballot name, ambulância,
broker): only idea 0021, campaign 0022 and their scripts and records. No
record builds a municipal neighbour list. Web searches of the same day
(unverified) add nothing on ballot names; on SAMU they find:

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| Service-broker ballot names against SAMU arrival | partly explored (here) | campaign 0022 (`research/campaigns/0022-brokers-on-the-ballot/report.md`) |
| SAMU 192 staggered rollout and health | explored (health outcomes) | Rocha et al., FGV thesis "Mobile emergency care system and population health: a study of SAMU-192 in Brazil" (repositorio.fgv.br): staggered DiD; patients move to other towns' hospitals |
| SAMU regional coverage (units serve nearby towns) | explored (descriptive) | SciELO, *Ciência & Saúde Coletiva* 2022, 27(7), 2921-2934: towns covered regionally against towns with a base |
| Spatial DiD with neighbour spillovers in Brazil | explored (method) | Chagas and Andrade, spatial difference-in-differences (method reference) |
| Neighbour-clean SAMU treatment and broker candidacies, shares and counts | new, as far as found | no study found |

Closest paper: Bobonis et al. (2022), as for idea 0021.

## Scores

The planner gave no new scores for this follow-up. Idea 0021's (w-ideas
vetting, 2026-12-03), copied for reference: (1) economic question 4,
(2) reach 3, (3) novelty 4, (4) data 3, (5) speed to a first gate 4.
**Total 18.** The follow-up needs no new outside data (only a build from
boundaries already in the bucket), so its data and speed are at least
as good.

## Design

Decided by the planner under Gabriel's delegation of 2026-12-03 (the
brief w-next of 2026-12-04), except where marked.

- **Measure.** As idea 0021: `terrain.servicenames.classify` on the
  ballot name of councillor candidacies (`cd_cargo` 13), main election,
  2004-2024. No new word list.
- **Treatment.** As idea 0021, option A: `first` = the first December
  2012-2024 with a type-42 unit (`samu_panel`); towns with a unit in any
  December 2005-2011 (`early`) are left out; cohort G = the first vote
  after `first` (2016, 2020, 2024).
- **Neighbours** (new). `municipal_neighbours`
  (`data/contracts/municipal_neighbours.md`): municipalities whose 2024
  IBGE polygons come within 0.0001 degrees (about 11 m), a shared edge
  or corner. A neighbour's SAMU years are a treatment-side fact (decision
  0003), read for neighbours of either half; no outcome of a
  confirmation-half town is read. For each town, `nbr_first` = the first
  December 2005-2024 in which any neighbour has a type-42 unit.
- **The neighbour drop** (new):
  - a treated town (cohort G) is dropped when `nbr_first` < its own
    `first` (a neighbour had a unit in an earlier December); a neighbour
    whose unit came the same December does not drop it;
  - a control town of stack G is dropped from that stack when
    `nbr_first` <= the December before the window's last vote,
    min(G+4, 2024) - 1 (it was served from next door within the window).
- **Outcomes.** Town x cycle, councillors: `share_health`,
  `share_other`, `diff` = `share_health` - `share_other` (as idea 0021);
  and the counts `n_health`, `n_other` (new).
- **Main specification.** Stacked difference-in-differences (Cengiz,
  Dube, Lindner and Zipperer 2019), one stack per cohort, window G-12 to
  min(G+4, 2024), clean controls only, fixed effects town x stack and
  cycle x stack, errors clustered by town. The regressors are
  `treat_post` and `trend_treated` = treated x (cycle - G)/4 within each
  stack (campaign 0022's fork f2). Main estimate: the ATT on `diff`.
- **Count outcome.** Poisson (`terrain.poisson.fepois`) on a long frame
  with one row per town x cycle x claim type (health, other): fixed
  effects town x type x stack and cycle x type x stack, regressors
  `treat_post`, `treat_post` x health, `trend_treated` and
  `trend_treated` x health. The coefficient on `treat_post` x health is
  the triple difference in counts. Also reported: the Poisson ATT on
  `n_health` alone and on `n_other` alone, with the treated trend.
- **Gate (no post-treatment outcome).** Counts, and the main
  specification on pre-period cycles only (e <= -4) with a false
  treatment at e = -4 (`placebo_post` = treated x (e = -4)) and the
  treated trend. Its coefficient is the placebo; its standard error
  gives the gate's power (2.8 x se over the baseline share). It reads
  no outcome at or after a town's own first unit.

## Limitations stated in advance

- **Only the first ring.** A base may serve towns two borders away; the
  drop sees only touching towns.
- **Fewer, different towns.** The drop keeps towns that got their own
  unit before (or with) any neighbour, often regional centres, and
  controls far from any base, often remote. The estimate is for them.
- **Three pre-period points.** With cycles e = -12, -8, -4, the placebo
  fits a trend on two points and a jump on the third; it has little
  power to see a curved pre-trend.
- As idea 0021: registration before about 2012; a name is a public
  claim, not the practice.

## Data needed

- `tse_candidates`, `municipalities`, `samu_panel` (built).
- `municipal_neighbours`: a new build from `ibge_boundaries_2024`
  (acquired 2026-11-04) and `municipalities`; owner pull request
  "Idea 0026: municipal neighbours build". No new outside data, no
  labels, no BigQuery.

## Provenance

- From the brief w-next (2026-12-04), decided by the planner under
  Gabriel's delegation of 2026-12-03: the follow-up's two fixes (the
  neighbour drop from `ibge_boundaries_2024`, the Poisson count outcome
  with `terrain.poisson.fepois`), the triple difference with the treated
  trend as the main specification, and the gate rules (power at 0.25,
  the pre-trend placebo, at least 300 treated towns after the drop).
- Suggested by the designer (w-next): contiguity within 0.0001 degrees
  rather than a coverage radius (no base coordinates exist in the CNES
  files); the exact drop rule for treated towns (strictly earlier
  neighbour unit) and for controls (by the window's last vote); the
  long-frame Poisson triple difference; the placebo at e = -4 on
  pre-period cycles.
- **What was seen before this design.** Campaign 0022's report and run
  records, which hold idea 0021's exploration-half estimates (the
  health-claim share rose after the first unit; pre-period coefficients
  at e = -12 and -8 were negative; with the treated trend the effect was
  near zero). This follow-up is designed because of them, and says so.
  No neighbour-based count, no count outcome and nothing after the drop
  was seen.

## Variants tried

- f1 (parent step s2, spec): the gate's placebo fit drops the regressor
  `trend_treated`; sample, neighbour drop and outcome unchanged. Survived
  (fork). One fork tried at s2.
- f2 (parent step s4, measure): the outcome on which the main run's power
  is computed is the Poisson count of health-claim candidacies, as a
  proportional effect. Survived (fork). One fork tried at s4.

## Status

- 2026-12-04: exploring. Owner data pull request first
  (`municipal_neighbours`); then campaign 0027
  (`research/campaigns/0027-brokers-neighbours/`), as draft until a slot
  frees.
- 2026-12-06: parked, by the planner under Gabriel's delegation (2026-12-03, extended 2026-12-05), instead of the close-out's recommendation (`promising`). Campaign 0027 (`research/campaigns/0027-brokers-neighbours/report.md`): both plan steps were killed on power; the two forks only changed what power is read from. Where power was enough (fork f2, detectable change 0.168 of the baseline) the health count went up, not down (coef 0.08356, se 0.05538), so a fall of that size is not seen. Fork f2's sample (1192 towns) differs from the main run's (595) for a reason the records do not give. The idea is post hoc (designed after campaign 0022's results), so under the 2026-12-05 rule R-POSTHOC it carries no evidence. No registration.

## Log

- Owner pull request "Idea 0026: municipal neighbours build": this file,
  the build, its contract and tests (#775; build run 47381728623,
  manifest pull request #777).
- Campaign 0027 pull request (draft): gate (k1 towns after the drop, k2
  power, k3 placebo, k4 finite), then the main run.
