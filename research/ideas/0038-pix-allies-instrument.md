---
id: "0038"
title: "Do allied towns get their deputy's money as Pix rather than as tied transfers? The close-race jump in Pix minus tied, cycles B and C (post hoc)"
status: promising
created: 2026-12-07
updated: 2026-12-08
datasets:
  - amendments_panel
  - amendments_objects
kill_criteria:
  - "Coverage (gate): less than 95% of the post-window Pix plus tied reais on the cycle B and C rows inside h lie on rows with a population above 0 (proposed by the worker w-pixallies, confirmed by the planner under Gabriel's delegation of 2026-12-03 (extended 2026-12-05)). Set after seeing (R-RULES): run records show 0 rows inside h without a population."
  - "Validity (gate, decision 0017): the omnibus randomisation p of the design's own estimator fitted to the predetermined covariates (finalist female, age, higher education, party held the mayoralty, ln population, the deputy's vote share at t0), cycles B and C pooled at h, is below 0.05 (same source). Set after seeing (R-RULES): decision 0008's balance table on these rows was seen in campaign 0011's gate."
  - "Lagged outcome (gate, decision 0017): the jump in the pre-window contrast ln(1 + Pix per inhabitant) - ln(1 + tied per inhabitant), cycles B and C pooled at h, is larger than 0.1115 in absolute value (half the smallest effect worth knowing) and its randomisation p is below 0.05 (same source). Set after seeing (R-RULES): the cycle C pre-window Pix jump alone is in record 45058610219."
  - "Power (gate, R-POWER): the realised minimum detectable effect, 2.8016 x the municipality-clustered SE of the post-window contrast jump (cycles B and C pooled, at h), is above 0.223 (the planner's brief w-pixallies, 2026-12-07, under the same delegation)."
  - "Precise null (main run): the 95% upper bound of the post-window contrast jump, cycles B and C pooled at h, is below 0.223: allied towns' tilt towards Pix, if any, is smaller than the smallest effect worth knowing (proposed by the worker w-pixallies, confirmed by the planner under the same delegation). Set after seeing (R-RULES): both linear terms of the contrast are in record 45061701322."
  - "Any gate or main-run estimate, standard error or p-value is not a finite number (the library rule `finite`)."
related: ["0013", "0010", "0032"]
---

# 0038: Do allied towns get their deputy's money as Pix rather than as tied transfers? (post hoc)

## Claim

When a federal deputy's party narrowly wins a town's mayoralty, the deputy
sends that town a larger part of the money as **Pix** (transferências
especiais, EC 105/2019: cash to the town treasury, no agreed object, no
agreement to sign, easy for the mayor and the deputy to claim credit for)
and a smaller part as **tied transfers** (agreements for a stated object,
outside the health function). The instrument, not only the amount, is what
an ally gets.

This is the redesign of idea 0013 that the idea screen of 2026-12-07 asked
for (`research/papers/idea-screen-2026-12-07.md`, section "0013:
REDESIGN"): drop the declared-use split, which cannot be powered (idea
0032's pre-check: MDE 3.17 log points against 0.17), and test the
instrument contrast in the linear scale.

## This idea is post hoc (R-POSTHOC)

**It was formed after exploration-half results on the same question, on
the same rows.**

- Campaign 0015 compared Pix, health and tied money between allied and
  other towns in these close races
  (`research/campaigns/0015-amendment-objects/report.md`). Its declared
  Poisson contrast of Pix minus tied had Holm p 0.0458
  (`research/explore-runs/0013/45061701322.md`). The same record holds the
  linear jumps of ln(1 + Pix per inhabitant) (cycles B and C pooled, and
  each cycle) and of ln(1 + tied per inhabitant) (each cycle), the two
  terms of this idea's contrast.
- The screen of 2026-12-07 then computed this design's MDE from those
  standard errors and chose it because it is powered.

So the estimand, its scale and the cycles were chosen after seeing that
allies get more Pix. Nothing this idea finds on the exploration half is a
finding or a test. A result goes to the confirmation list only (for
example as a secondary line of idea 0010's registration, as the screen
suggests); the campaign title ends "(post hoc)". What the exploration run
adds is the contrast's own standard error (the two terms share rows, so
their covariance is unknown), its pre-window placebo, the validity test of
decision 0017 and a fixed specification to register.

## Design

Idea 0010's design, as campaign 0015 ran it (`research/campaigns/0015-amendment-objects/campaign.md`,
"Common design"), restricted to the Pix era:

- **Rows.** `amendments_panel` rows (a deputy and a town where the
  deputy's party had a mayoral finalist), joined one to one with
  `amendments_objects`; exploration half only (decision 0011); cycles B
  (mayor 2020, post window 2021-01 to 2022-09) and C (mayor 2024, post
  window 2025-01 to 2026-09). Cycle A has no Pix and is not read.
- **Treatment.** `win`: the deputy's party's finalist won.
- **Bandwidth and kernel (decision 0017, point 1).** h = 7.5%, uniform
  kernel, as idea 0010 fixed it (`research/explore-runs/0010/44484340952.json`,
  chosen by decision 0008's covariate rule, no outcome read). Robustness
  bandwidths, declared now and all reported: 5% and 10%.
- **Estimator.** `full_fit` of `explore/0010_amendments_main.py`: local
  linear in the margin (win, margin, win x margin), deputy fixed effects
  (a deputy key is one t0 candidacy, so deputy by cycle), errors clustered
  by municipality, randomisation inference re-flipping races (2,000
  draws, seed 20261115).
- **Outcome (the estimand).** For each row,
  `d_post = ln(1 + obj_post_pix / population_m) - ln(1 + obj_post_tied / population_m)`.
  The estimand is the jump of `d_post` at the cutoff, cycles B and C
  pooled: how much more of the deputy's money an allied town gets as Pix
  relative to tied money, in log points. Tied is `amendments_objects`'
  `tied` (not Pix, budget function other than Saúde); health is left out
  of the declared contrast, as in campaign 0015.
- **Reported, not tested.** Each cycle; 5% and 10%; the two terms
  separately; Pix minus health; Pix minus all non-Pix money (health plus
  tied); the extensive margin (1[Pix > 0] - 1[tied > 0]).

**Design counts (exploration half, read on 2026-12-07 from the derived
files, no outcome contrast).** Rows inside h: B 3,971 (806 towns, 438
deputies; win side 2,058, lose side 1,913), C 4,400 (623 towns, 447
deputies; win 2,122, lose 2,278). Rows inside h with money above 0 in the
post window, both sides together: Pix B 291, C 433; tied B 236, C 286. In
the pre window: Pix B 66, C 345; tied B 240, C 135. No row inside h lacks
a population or an objects row. **The outcome is mostly zeros**: under 11%
of rows inside h have any Pix or any tied money in a window, so the
contrast moves mostly with whether a town gets each instrument at all.
The extensive-margin line is reported for that reason.

## Prediction

Declared before the contrast is computed (it has not been: only its two
terms have, separately):

- **Pix tilt:** the jump in `d_post` is above 0. Allies get more of the
  money as Pix than as tied transfers.
- **Readings of the main run.**
  - *Consistent with the tilt* (for the confirmation list only): b > 0
    with randomisation p < 0.05.
  - *Against it:* the 95% upper bound is below 0.223 (the main run's kill
    rule).
  - *Anything else:* undecided, and the report says so.
- Nothing here can be a finding (R-POSTHOC).

## Power pre-check (R-POWER, written before any campaign step)

**(a) Smallest effect worth knowing, stated first: 0.223 log points**,
that is ln(1.25): allied towns get a 25% larger ratio of Pix to tied money.
It is Gabriel's 25% rule of 2026-11-18 for the alliance premium on the log
scale, stated in idea 0010's kill criteria
(`research/ideas/0010-amendments-share-of-quota.md`) and in campaign 0011's
k3 (`research/campaigns/0011-amendments-share-of-quota/campaign.md`). A
smaller tilt would be a small shift inside a premium (0.19 log points of
all money, campaign 0011) that is itself near this size.

**(b) MDE at 80% power, 5% two-sided (2.8016 x SE, decision 0007,
`terrain.power.mde_from_se`), from recorded standard errors of the same
design and rows** (`research/explore-runs/0013/45061701322.md`, linear,
h = 7.5%):

| Term | SE | Source |
| --- | --- | --- |
| Pix, B and C pooled | 0.0409 | record 45061701322, (a) pix pooled |
| tied, B and C pooled | 0.0244 | inverse-variance pool of tied B 0.0409 and C 0.0304 (same record) |
| Pix minus tied, if the two are independent | 0.0476 | sqrt(0.0409² + 0.0244²) |
| Pix minus tied, if perfectly opposed (worst case) | 0.0653 | 0.0409 + 0.0244 |

**MDE 0.133 (independent) to 0.183 (worst case), under 0.223.** The
screen gives the same bounds. Only the pooled estimand is powered: cycle B
alone is 0.184-0.259 and cycle C alone 0.198-0.264 (the same formula on
each cycle's SEs), so the cycles are reported, never tested. At the 5%
robustness bandwidth: 0.157-0.210 (pooled SEs 0.0504 and 0.0246 from the
same record; the tied one pools cycles A to C, so it is approximate).

The standard errors above are outcome standard errors, not counts: the
pre-check uses no point estimate, but the SEs come from a run that also
showed the terms. That is part of why the idea is post hoc. The gate
replaces the bounds with the contrast's own SE (kill rule "Power").

**R-RULES.** Every kill rule above is set now, before the contrast, its
SE, its pre-window jump or the covariate fits of decision 0017 have been
computed. But related numbers on the same rows have been seen (the two
terms, the cycle C pre-window Pix jump, decision 0008's balance table,
the absence of rows without a population), so the rules that read them are
flagged "set after seeing" above; no step can count as passing a test.

## Literature and what is new

Searches on 2026-12-07: Consensus (Pix, transferências especiais,
alignment), web (Pix and regression discontinuity, Portuguese and
English), and the repository scan (`novelty_scan.py`: Pix minus tied,
transferências especiais, instrument). No study was found that estimates,
in close races, which instrument an allied town's money comes in.

- **Baião and Couto (2017)**, "A eficácia do pork barrel", *Opinião
  Pública* 23(3), doi 10.1590/1807-01912017233714 (abstract via
  Consensus): a regression discontinuity on the mayor's party finds more
  individual amendments proposed and paid to co-partisan mayors' towns,
  before Pix. Closest paper. It is about the amount, not the instrument.
- **Brollo and Nannicini (2012)**, *APSR* 106(4) (abstract via
  Consensus): close races; towns of the president's coalition get about a
  third more discretionary infrastructure transfers before elections. The
  federal executive's choice, not a deputy's, and before Pix.
- **Meireles (2019)**, *Revista de Administração Pública* (abstract via
  Consensus): a regression discontinuity on requests for voluntary
  transfers; the president's party's mayors ask for much more.
- **Barbosa (2025)**, "Transferências especiais: 'PIX' para quem?",
  *Cadernos de Finanças Públicas* (as cited in
  `research/ideas/0028-pix-label.md` and the screen): descriptive, who
  receives Pix, 2020-2023.
- **Nascimento and Gadelha (2026)**, *Cadernos de Finanças Públicas*,
  on Pix amendments and distributive justice
  (https://publicacoes.tesouro.gov.br/index.php/cadernos/article/download/300/378/1217;
  web, unverified: seen in a search summary only). Not a close-race
  design as far as the summary says.
- A SciELO preprint on special transfers by party and ideology, 2020-2024
  (https://preprints.scielo.org/index.php/scielo/preprint/download/17817/36653/37554;
  web, unverified, title not read): descriptive.
- Transparência Brasil, "Emendas Pix" reports for 2023 and 2024
  (web, unverified): descriptive, on how vague the plans are.
- Migueis (2013), *Economics and Politics* (abstract via Consensus): a
  close-race design in Portugal finds aligned towns get 19% more
  *targetable* transfers. The instrument matters there too, but by the
  centre's targeting, not by a choice between conditional and
  unconditional money.

**What is new:** a close-race estimate of the instrument mix (Pix against
tied money) within the deputy, in the Pix era (2021-2026). The amount
premium is known (Baião and Couto 2017; campaign 0011 here); who gets Pix
is described (Barbosa 2025, Transparência Brasil). **Novelty: partly new,
moderate.** It is a further look at rows already analysed, so its value
is a fixed, powered line for the confirmation half.

## Screen

Idea screen of 2026-12-07 (`research/papers/idea-screen-2026-12-07.md`),
row 0013: verdict REDESIGN; smallest effect 0.223; MDE 0.133-0.183;
novelty "partly new: Pix studies are descriptive (Barbosa 2025); no
close-race study of the instrument". The brief gave no five planner
scores for this idea, so none are copied here.

## Campaign

Campaign 0037 (`research/campaigns/0037-pix-allies-post-hoc/`), status
`active` (the post-hoc slot): a gate (coverage, design counts, the decision 0017 validity test,
the pre-window placebo, the realised MDE; no post-window estimate is
written) and a main run (the contrast, its readings and the reported
lines). No new data. No forks: a post-hoc line is useful only as one
specification fixed in advance.

## Data needed

`amendments_panel` (v3, `data/manifests/build/amendments_panel.json`) and
`amendments_objects` (`data/manifests/build/amendments_objects.json`), both
in the bucket. Nothing new; no personal identifier is read.

## Status

- 2026-12-07: exploring. Proposed by the worker w-pixallies from the
  idea screen of 2026-12-07, decided by the planner under Gabriel's
  delegation of 2026-12-03 (extended 2026-12-05).
- 2026-12-07: exploring. Campaign 0037 (`research/campaigns/0037-pix-allies-post-hoc/`)
  starts when this pull request merges (active, set by the planner under
  Gabriel's delegation of 2026-12-07; the post-hoc slot).
- 2026-12-08: promising, the recommendation of campaign 0037's close-out report (`research/campaigns/0037-pix-allies-post-hoc/report.md`); Gabriel accepts it by approving this pull request. The gate was valid and powered (omnibus p 0.956, MDE 0.13), and the main run's jump was 0.254 log points (95% interval 0.163 to 0.345, randomisation p 0.0005, reading "consistent"); the idea is post hoc, so this goes to the confirmation list only and is not a finding.

## Log

- The owner pull request that adds this file and campaign 0037.
