---
id: "0037"
title: "Does the incumbency curse follow the town's fiscal cycle? Formula transfers during the term and the mayor's party winning again (post hoc)"
status: parked
created: 2026-12-07
updated: 2026-12-07
datasets:
  - mayor_incumbency_panel
  - tesouro_transfers_2007
  - tesouro_transfers_2008
  - tesouro_transfers_2009
  - tesouro_transfers_2010
  - tesouro_transfers_2011
  - tesouro_transfers_2012
  - tesouro_transfers_2013
  - tesouro_transfers_2014
  - tesouro_transfers_2015
  - tesouro_transfers_2016
  - tesouro_transfers_2017
  - tesouro_transfers_2018
  - tesouro_transfers_2019
  - tesouro_transfers_2020
  - tesouro_transfers_2021
  - tesouro_transfers_2022
  - tesouro_transfers_2023
  - tesouro_transfers_2024
  - municipalities
  - ibge_population_annual
kill_criteria:
  - "No windfall to explain (profile, no outcome read): the 2020 cohort's mean dose is not above the 2008-2016 cohorts' mean (delta_Zbar <= 0); a positive dose cannot then carry any of the positive swing (set 2026-12-07 before the profile was computed; decided by the planner's worker under Gabriel's delegation of 2026-12-03, extended 2026-12-05)."
  - "Too little power (profile, no outcome read): SD_w / delta_Zbar < 0.739, so a windfall carrying a third of the swing (0.072) is a slope per within-cohort SD below the close-race MDE of 0.0532 (same source; the MDE is recomputed by the gate from its own noise draws and replaces 0.0532 if larger)."
  - "Coverage (gate): fewer than 95% of exploration-half race rows inside h (2008-2020) have a dose (same source)."
  - "Against (main run): the 95% upper bound of b x delta_Zbar is below 0.072: formula money explains less than a third of the swing in this design (same source)."
  - "Any gate or main-run estimate, standard error or p-value not finite (same source)."
related: ["0012", "0031", "0033"]
---

# 0037: Does the incumbency curse follow the town's fiscal cycle? (post hoc)

## Claim

Brazilian mayors are cursed when the office cannot deliver what voters
expect; when untied money surges, the curse lifts (Schiumerini 2025). The
reversal of the mayor's party incumbency effect in the 2020 cohort
(+0.143, against -0.0726 for 2008-2016) may then reflect the fiscal boom
of the 2021-2024 term in formula money that no deputy controls (the
municipal revenue-sharing fund FPM and royalties), not the budget power of
federal deputies. If so, the incumbency effect should be larger, within
each cohort, in towns whose formula transfers grew more during the term,
and the 2020 cohort's larger average growth should carry a real share of
the swing.

This is a rival to Paper 1's mechanism. If it holds, the paper's story is
"money in the town hall, whoever sends it", and the amendment channel has
no special role; if it fails at power, a main alternative to budget power
is closed.

## When and why this idea was formed (R-POSTHOC)

**Post hoc.** Formed on 2026-12-07 after reading campaign 0014's main run
(`research/explore-runs/0012/45252259366.md`), including the per-cohort
effects (S1: 2004 -0.00564, 2008 -0.0701, 2012 -0.123, 2016 -0.0192, 2020
0.143), and after the literature scan
(`research/papers/budget-power-incumbency-lit-2026-12-07.md`). The idea
came from seeing that the cohort pattern lines up with the terms' fiscal
conditions (boom 2005-2008, recession 2013-2016, boom 2021-2024) and from
Schiumerini's account. So its results can only become findings on the
confirmation half, and its campaign title must end "(post hoc)". No
transfer number per town had been read when this section, the design, the
power rule and the kill criteria were written (the profile below came
after, in a separate commit).

## Prediction

Close mayoral races, exploration half only, cohorts e = 2008, 2012, 2016,
2020 (outcome `party_wins_next` at e+4), the estimator of
`explore/0012_incumbency_main.py` (triangular kernel, h = 0.135, errors
clustered by municipality, randomisation inference re-flipping races,
2,000 draws), with cohort-specific intercepts, margin slopes, win jumps
and win x margin slopes, plus `Z_w`, `Z_w x margin`, `win x Z_w` and
`win x Z_w x margin`, where `Z_w` is the dose standardised within cohort
(among that cohort's rows inside h).

- **Primary estimate b**: `win x Z_w`, one slope for all four cohorts:
  the change in the incumbency effect per within-cohort SD of the dose.
  Predicted sign: positive.
- **Share of the swing**: b x delta_Zbar / SD_w, where delta_Zbar is the
  2020 cohort's mean dose minus the 2008-2016 cohorts' mean (rows inside
  h) and SD_w the pooled within-cohort SD. This assumes the slope learned
  within cohorts holds across cohorts (stated as an assumption, not
  tested).
- **Balance**: the jump of the dose at the cutoff, per cohort and pooled
  (predicted 0: the dose is set by formulas, not by who won).
- **Secondary, descriptive**: the five cohort jumps of S1 next to the five
  cohort means of the dose (a plot, no test); b for each cohort; the
  same with FPM only.

**Readings, declared before any run:**

- **Supports the fiscal-cycle rival**: b > 0 with RI p < 0.05, and the
  share's 95% interval excludes 0.072 from below (formula money carries
  at least a third).
- **Against it**: the 95% upper bound of b x delta_Zbar / SD_w is below
  0.072.
- **Anything else**: undecided, and the report says so.

## Power pre-check (R-POWER, written before the profile)

**(a) Smallest effect worth knowing, stated first.** The rival matters for
Paper 1 if formula money explains **a third of the swing, 0.216 / 3 =
0.072** in the probability that the mayor's party wins again (the
paper-wide bar: `research/papers/budget-power-incumbency.md`, section 3;
flagged "set after seeing", as in ideas 0031 and 0033). With a linear dose
and one slope, a third of the swing is b_level x delta_Zbar = 0.072, so
**per within-cohort SD of the dose the effect worth knowing is 0.072 x
SD_w / delta_Zbar**. Economics says such effects are plausible: more
formula transfers raised incumbents' re-election by about 4 points
(Brollo et al. 2013, working-paper number, unverified) and about 10
points for about 20% more spending (Litschig and Morrison 2013,
abstract); one SD more oil royalties raised it by 16 points in 2000
(Monteiro and Ferraz, 2010 draft).

**(b) MDE (80% power, 5% two-sided, 2.80 x SE, decision 0007), from
recorded SEs only.** The SE of the win x moderator slope per SD of the
moderator is about the SE of that cohort's jump (the dossier's rule,
`research/papers/budget-power-incumbency.md`, section 3). Pooling four
cohorts with one slope:

| Cohort | Jump SE | Source |
| --- | --- | --- |
| 2008 | 0.0398 | `research/explore-runs/0012/45252259366.md` (S1), via the dossier |
| 2012 | 0.0371 | same |
| 2016 | 0.0379 | `research/ideas/0012-incumbency-curse.md` (W1 pre-check) |
| 2020 | 0.0373 | `research/explore-runs/0012/45252259366.md` (S1) |

SE(b) = 1 / sqrt(sum of 1/SE^2) = 1 / sqrt(631.3 + 726.5 + 696.2 + 718.8)
= **0.0190**, so **MDE = 0.0532 per within-cohort SD** (before any cost
of the extra terms; the gate recomputes it from noise draws).

**(c) The rule.** The design passes R-POWER only if 0.072 x SD_w /
delta_Zbar >= 0.0532, that is **SD_w / delta_Zbar >= 0.739**, and only if
delta_Zbar > 0. Both are non-outcome numbers: the dose and the race rows
inside h (margin only). If the profile fails, no campaign is filed and
the idea is parked with the numbers.

Other designs, not chosen: the 2020 cohort alone (MDE 0.104 per SD, the
dossier's rule) is weaker; a national design over all races identifies
the slope from towns far from the cutoff and is confounded with town size
(as in idea 0031, whose exposure tracked town size), so it is kept only
as a suggestion.

## Profile of the dose (added 2026-12-07, after the rules above; no outcome read)

Computed by the worker from the raw Tesouro files on the bucket (all 133
files of `tesouro_transfers_2007`-`2026` but the differing 2023-03 copy
`1e7f22f4`, which the contract names), `municipalities` and only the
`election`, `cd_ibge`, `uf`, `margin` and `win` columns of
`mayor_incumbency_panel` (exploration half, build `ca9d009aa3ce9e02`).
Script kept outside the repository (scratchpad `profile_0037.py`); a build
would redo it with tests. Rows inside h are race rows with |margin| <
0.135.

| Cohort | Rows inside h (races) | Rows with a dose | Mean Z | SD of Z | 10th / 50th / 90th percentile |
| --- | --- | --- | --- | --- | --- |
| 2008 | 3,034 (1,517) | 3,008 | 0.0897 | 0.0643 | 0.048 / 0.078 / 0.177 |
| 2012 | 3,200 (1,600) | 3,172 | 0.0270 | 0.0496 | 0.002 / 0.020 / 0.081 |
| 2016 | 2,894 (1,447) | 2,870 | 0.0634 | 0.0582 | 0.034 / 0.058 / 0.101 |
| 2020 | 2,756 (1,378) | 2,730 | 0.3351 | 0.0686 | 0.293 / 0.309 / 0.404 |

Z is the real log growth of untied formula money (FPM, royalties, LC
176/2020, IOF-Ouro) from the window before the election to the term.
Coverage inside h 0.9912. **delta_Zbar = 0.2757, pooled SD_w = 0.0603,
SD_w / delta_Zbar = 0.219** against the rule's 0.739. FPM alone: 0.2657,
0.0426, 0.160.

**Verdict: R-POWER fails (kill criterion 2 met; criterion 1 is not:
the 2020 cohort's term did bring far more formula money, a mean of 0.34 log points (about 40%) of real
growth against 3-9% for earlier terms).** A windfall that carries a third
of the swing is 0.072 x 0.219 = **0.0157 per within-cohort SD**, against
an MDE of 0.0532: the design would need about 11 times as many races.
Redesign, tried once on paper: both halves (MDE 0.0532 / sqrt 2 =
0.0376) still fail; a national all-race design (SE per SD about 0.009,
from the count rule of idea 0033 over four cohorts, MDE about 0.025)
fails and is confounded with town size; a dose in reais per head is town
size again (idea 0031). The fiscal boom is almost a pure cohort shift:
within a cohort, towns differ by 0.06 log points, while the 2020 cohort
as a whole moved by 0.28. So it cannot be told apart from anything else
that changed for the 2020 cohort, amendments included, with close races
on this half.

Four cohort means next to the recorded cohort jumps (S1, 2008-2020:
-0.0701, -0.123, -0.0192, 0.143) fit loosely (the 2012 cohort had the
least growth and the largest curse; the 2020 cohort the most growth and
the only positive jump; 2008 and 2016 are in the other order). Four
points test nothing; this is description for the paper, post hoc.

Facts for a future build (counts only): the file holding 2024-09
(`Transferencia_Mensal_Municipios_202410_91cf135e.csv`) writes amounts in
centavos with no decimal point (its FPM total is about 100 times the
neighbouring months; the profile divided that month by 100); no FPM rows
for 2019-10 and no rows at all for 2022-10, so the 2020 cohort's pre
window lacks one FPM month and its delta_Zbar may be overstated by up to
ln(21/20) = 0.049 (the ratio would rise to at most 0.27, still failing);
one month (5,569 cells) still has two differing values after the
`1e7f22f4` copy is dropped (the profile took the larger); 49 of 5,600
(UF, name) pairs did not match an IBGE name.

## Design

**Dose Z (fixed now, R-OFFICIAL: official items of the Tesouro file).**
For each exploration-half town and cohort e:

- untied formula money = rows of `tesouro_transfers_<year>` with
  `Transferência` = "FPM" (item FPM), every row with `Transferência` =
  "Royalties" (ANP, FEP, CFM, CFH, ITA, PEA), LC 176/2020 (ADO 25) and
  IOF-Ouro; never the "FUNDEB" rows (earmarked to education) and never
  ITR (a town that signs the ITR collection agreement gets more, which is
  the mayor's choice); amounts are the sum of the three ten-day columns;
- T_pre = monthly mean in January of e-1 to September of e (21 months,
  the window before the election); T_term = monthly mean in January of
  e+1 to September of e+4 (45 months, the term before the re-run);
- Z = ln(T_term) - ln(T_pre) - ln(P_term / P_pre), where P is the IPCA
  price index at each window's middle month (IBGE), so Z is real growth
  of formula money between the window before the election and the term;
- per inhabitant is not used: the dose is the growth of the town's own
  formula money (population enters FPM only through its brackets);
- winsorised at the 1st and 99th percentiles within cohort among
  exploration-half towns.

The 2004 cohort is left out: the Tesouro files on main start in 2007.

**Identification and what it cannot do.** Within a cohort, Z varies
through FPM population brackets (the Brollo et al. 2013 thresholds),
state shares and royalties; none depends on who won the race, but
royalty towns and towns that change bracket differ from others, so a
positive b says the curse is weaker where formula money grew more, not
that the money caused it. The share of the swing extrapolates a
within-cohort slope to the national surge of 2021-2024. FPM growth is
mostly common within a cohort, so the identifying variation may be thin:
that is exactly what the power rule checks.

## Rivals ranked (Paper 1, task of 2026-12-07)

Smallest effect worth knowing for every rival: a third of the swing,
0.072 (section "Power pre-check"). MDEs from recorded SEs (dossier rules);
no outcome read. Value: to the paper's main claim (3 high). Novelty: 3 if
no paper tests it for this reversal (lit file). Every rival below was
formed after campaign 0014's result, so all are post hoc except the
campaign fund (declared before any FEFC number) and RP9 (idea 0033).

| Rank | Rival | Test our data can run | R-POWER pre-check | Post hoc | Value x power x novelty |
| --- | --- | --- | --- | --- | --- |
| 1 | Municipal fiscal cycle (formula transfers; this idea) | Pooled close races 2008-2020, win x within-cohort dose; needs a build from `tesouro_transfers_2007`-`2024` | MDE 0.0532 per within-cohort SD against 0.0157 worth knowing (SD_w / delta_Zbar = 0.219, profile above): fails | Yes | 3 x 0 x 3 |
| 2 | Party consolidation of 2022-2024 (performance threshold of EC 97/2017, mergers, federations) and its coding | `mayor_incumbency_panel` only: (a) the 2020 jump on rows whose party did not merge or federate by 2024 against the rest; (b) H1 with federation partners not counted as the party | (a) contrast MDE 2.8 x 0.0373 x sqrt(1/0.47 + 1/0.53) = 0.209 (1,299 of 2,756 rows of 2020 inside h touched): fails for a third; the whole swing on untouched rows has MDE 0.154 (post SE 0.0512, pre SE 0.0204) < 0.216, so "the reversal is all coding" can be detected. (b) paired recode, MDE unknown until the count of recoded rows (an outcome count) is read | Yes | 3 x 1 x 1: a robustness check for the registration, not a campaign |
| 3 | End of council coalitions (EC 97/2017) | Recorded: 2020 minus 2016, 0.162 (SE 0.0532) nets it out; dose = size of the 2016 council coalition (build from `tse_candidates`) | Contrast MDE 0.149; dose needs CV >= 1.45 (dossier) | Yes | 2 x 1 x 2 |
| 4 | Public campaign fund (FEFC) | `mayor_finance_panel` | Fails both ways (W1, `research/ideas/0012-incumbency-curse.md`) | No | 2 x 0 x 3 |
| 5 | Alignment with the federal government (Brollo and Nannicini 2012) | Winner's party in the president's coalition at e+4; about 30 party values | Party-level variation only; fails (as W1 (b)) | Yes | 2 x 0 x 1 |
| 6 | Pandemic cohort | Recorded R2: 2016 minus 2008-2012, 0.0784 (SE 0.0475) | MDE 0.133; fails. Timing and Ballester Molina and Mazza (2023) point away | Yes | 1 x 0 x 1 |
| 7 | 2015 reform: donation ban, spending caps, 45-day campaign | Recorded S1: 2012 minus 2004-2008 | MDE 0.130; fails. Timing points away: the first cohort under it (2012) is the most cursed | Yes | 1 x 0 x 1 |
| - | Amendment money, RP9 (the mechanism, not rivals) | Done | W2 killed on power (campaign 0032); RP9 read "against" (campaign 0033) | - | - |

**No rival is testable at power on the exploration half.** The fiscal
cycle ranked first on value and novelty, and its profile fails R-POWER by
a factor of 3.4. Party consolidation can be checked for "all of the
reversal" (MDE 0.154 against the 0.216 swing), not for a third; that
check belongs in the registration's robustness list, not in a campaign.
What the paper can say: the 2020 cohort's term brought a formula-money
boom (a mean of 0.34 log points of real growth, about 40%, against 0.03-0.09 before) that no deputy
controlled, and close races cannot separate it from budget power; it
joins the campaign fund and the coalition ban as named, untestable
rivals.

## Data needed

- A new owner build, `formula_transfers_panel` (not in the catalog yet):
  from `tesouro_transfers_2007` to `tesouro_transfers_2024` (raw files on
  main, acquired 2026-12-03) and `municipalities`, one row per
  exploration-half town and month with the untied formula items above,
  keyed on `ANO` and `Mês` inside the files and matched to IBGE codes as
  `src/terrain/builds/landowner_mayor_panel.py` already does for ITR;
  sealed half as usual. No personal identifiers; under 50 MB.
- `mayor_incumbency_panel` (cohorts 2008-2020; `margin`, `win` for the
  gate, `party_wins_next` only in the main run).
- IPCA index values (IBGE), fixed in the build's code with their source.

## Status

- 2026-12-07: proposed (planner run, worker w-paperscout; decided by the
  planner under Gabriel's delegation of 2026-12-03, extended 2026-12-05).
  The dose profile meets kill criterion 2 (too little power), so the
  worker recommends `parked`, with no build and no campaign; the planner
  decides.
- 2026-12-07: parked: fails R-POWER, kill criterion 2; decided by the
  planner under Gabriel's delegation of 2026-12-07.

## Log

- 2026-12-07: idea, power rule and kill criteria written before any
  transfer number per town was read (commit "rules before profile");
  literature in `research/papers/budget-power-incumbency-lit-2026-12-07.md`.
- 2026-12-07: dose profile (section above): SD_w / delta_Zbar = 0.219
  against 0.739; R-POWER fails.
