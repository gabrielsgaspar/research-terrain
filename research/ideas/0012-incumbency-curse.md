---
id: "0012"
title: "Did the incumbency curse of Brazilian mayors' parties lift in 2020?"
status: promising
created: 2026-11-22
updated: 2026-12-05
datasets:
  - mayor_incumbency_panel
kill_criteria:
  - "Unbalanced design: the omnibus randomisation p of the design's own model, fitted with fin_female, fin_age, fin_higher_ed, finalist_eligible and (2012-2020) bench_fed > 0 as outcomes, 2008-2020 pooled, is below 0.05 (decision 0017; stated by Gabriel in his brief, 2026-11-22)."
  - "Lagged-outcome jump: the jump in party_held_mayor_lag is larger than 0.05 in absolute value and its randomisation p is below 0.05 (stated by Gabriel in his brief, 2026-11-22)."
  - "Too little power: the minimum detectable H1 difference (80% power, alpha 0.05, scaled to any 0/1 outcome) is above 0.20, a swing from Klasnja and Titiunik's -0.15 to +0.05 (stated by Gabriel in his brief, 2026-11-22)."
  - "Too few races: fewer than 300 exploration-half races inside h in some election of 2008, 2012, 2016 and 2020 (stated by Gabriel in his brief, 2026-11-22)."
related: ["0011", "0010", "0009", "0003"]
---

# 0012: Did the incumbency curse of Brazilian mayors' parties lift in 2020?

## Claim

Brazilian mayors' parties used to be cursed: a party that narrowly won a
mayoralty was less likely to win it again four years later than one that
narrowly lost (Klašnja and Titiunik 2017). If money paid straight to town
halls since 2020 (individual amendments, and the "emendas Pix" among them)
helps whoever holds the office, the curse should weaken or turn into an
advantage for the 2020 election (outcome 2024), against 2008-2016.

## When and why this idea was formed

**This idea was formed after campaign 0012's gate**
(`research/explore-runs/0011/44768996266.md`), which stopped idea 0011
before any outcome at e+4 was read. It reuses idea 0011's data
(`mayor_incumbency_panel`, as campaign 0012 built it) and asks the same
first question as idea 0011's H1, on the same exploration half. What
changed, and why:

- **The design is fixed now, before any outcome is read**, under decision
  0017 (`research/decisions/0017-rd-validity.md`), not decision 0008.
  Decision 0008's rule is a local-randomisation rule (differences in
  means in nested windows), while the estimator is a local linear
  regression discontinuity. In wide windows a difference in means picks
  up slopes, and at its first window the rule stops a valid design 15% of
  the time by construction. Idea 0011's gate found no window because its
  smallest, 0.5%, failed narrowly (omnibus p 0.07 against 0.15; the 1%,
  2% and 3% windows passed), and its count, power and placebo rules were
  then computed at 0.5%, with 58 to 71 races per election.
- **The bandwidth and kernel come from the literature, not from balance**:
  Klašnja and Titiunik's triangular kernel and bandwidth, h = 0.135.
- **The power limit is set against a published effect**: their -0.15.
  Idea 0011's limit (0.10) was stricter than the hypothesis. A curse of
  that size turning into even a small advantage is a swing of 0.20 or
  more, and the re-election rate of mayors who ran went from 49% (2016) to
  64% (2020) to 82% (2024) (CNM and TSE, as stated in Gabriel's brief;
  press reports, unverified here).
- **Primary alpha 0.05**, one primary hypothesis (idea 0011 had two at
  0.025).

Idea 0011 stays dead. Idea 0012 is a new question with a new design on
data already seen at the gate stage (counts and balance only, never an
outcome at e+4); the report must say so, and count any result as a
further analysis of the same exploration half.

## Prediction

Close mayoral races, exploration half only (decision 0011), elections e
= 2004 to 2020, outcomes at e+4 (2008 to 2024).

**Estimator** (the model of `explore/0011_incumbency_gate.py`, now
weighted):

- per election an intercept, a slope in the margin and a win × margin
  slope; one `win` coefficient per group of elections;
- weighted by a triangular kernel, 1 - |margin|/h, with h = 0.135, on
  rows with |margin| < h;
- errors clustered by municipality (`cd_ibge`);
- randomisation inference re-flipping races, 2,000 draws.

**H1 (primary, alpha 0.05).** Outcome `party_wins_next` (the party wins
the mayoralty at e+4; 0 if it does not), all rows (their measure). The
effect at e = 2020 minus the effect at e in {2008, 2012, 2016} pooled is
positive.

Against the idea: a difference that is not positive, or not significant
at 0.05.

**Secondary, all declared now:**

- **S1.** Each election 2004-2020 on its own, and 2004-2012 pooled as a
  replication of Klašnja and Titiunik's -0.15.
- **S2. The personal effect.** `finalist_wins_next` (0 when the person
  does not run) on rows with `finalist_eligible` true: the H1 contrast and
  each election.
- **S3.** `party_runs_next` and `finalist_runs_next`.
- **S4. Connected parties.** The H1 contrast for `bench_fed` > 0 minus
  `bench_fed` = 0, 2020 against 2012 and 2016.
- **S5. Town money**, one row per race: races of 2016 and 2020 whose two
  finalists' parties differ in `bench_fed`, the row of the
  better-connected party. Outcomes ln(1 + `amend_after_total` /
  `population_e`) and, for 2020, the same with `amend_after_pix`; 2020
  minus 2016 for the total.

**Robustness, all reported:** uniform kernel at 5%, 7.5% and 10%;
triangular at 10% and 20%; adding `fin_female`, `fin_age`,
`fin_higher_ed` and state-by-election fixed effects.

## Design

`mayor_incumbency_panel`: two rows per race, the top two finalists of the
deciding round, elections 2004-2020. Treatment `win` (`margin` > 0).
Outcomes at e+4 follow the party through mergers and federations
(`src/terrain/parties.py`).

**Validity (decision 0017).** The design's own model with each
predetermined covariate as the outcome (`fin_female`, `fin_age`,
`fin_higher_ed`, `finalist_eligible`, and for 2012-2020 `bench_fed` > 0),
2008-2020 pooled, with an omnibus randomisation p; the lagged outcome
`party_held_mayor_lag` as a placebo. Decision 0008's table is computed
and shown, as information only.

**Bandwidth and kernel, with their source (decision 0017, point 1).**
Klašnja and Titiunik (2017) estimate the party incumbency effect for
Brazilian mayors at -0.15 (95% CI -0.21 to -0.10; elections 2000-2012;
local linear, triangular kernel, MSE-optimal bandwidth 13.55 points of
margin, with covariate and density checks), as stated in Gabriel's brief
(web, unverified here). This idea uses their kernel and h = 0.135.

**Other explanations** a change over time must face:

- the 2020 election was held in the pandemic;
- campaign finance changed: company donations were banned from 2016, and
  the public campaign fund began in 2018;
- coalitions in council elections ended in 2020.

So a change over time is not by itself the effect of Pix. S4 and S5 are
the link to the money, and they are weak: the federal bench is
predetermined but not randomised, and the money is only known after e.

## Rivals and a loose end (2026-11-30, campaign 0017)

Declared on 2026-11-30, after campaign 0014's main run
(`research/explore-runs/0012/45252259366.md`), on the same exploration
half, from Gabriel's brief: every result below is a further analysis of
data already seen. Design unchanged (decision 0017): the estimator of
`explore/0012_incumbency_main.py`, loaded with importlib; triangular
kernel, h = 0.135; errors clustered by municipality; 2,000 race re-flips.

A change over time has many possible causes. What the timing already
says, by outcome election (e+4):

| Outcome | Cohort | What changed |
| --- | --- | --- |
| 2012 | 2008 | company donations allowed; no public campaign fund |
| 2016 | 2012 | company donations banned; no public campaign fund |
| 2020 | 2016 | first municipal election with the public campaign fund (FEFC); held in the pandemic; council coalitions ended |
| 2024 | 2020 | a much larger FEFC; no pandemic |

So the pandemic election is the 2016 cohort's outcome, not the 2020
cohort's, and the campaign fund grew exactly when the curse reversed.

**Pair A, the panel already built** (`explore/0012_curse_rivals.py`):

- **R0.** Recompute campaign 0014's H1; it must equal that record's
  `h1.diff.b` to 1e-6.
- **R1, race type**, fixed before the race: a sitting-mayor race if one
  finalist has `finalist_eligible` false (that finalist won at e-4 and is
  the sitting mayor), else an open race; races with a null are counted and
  left out. The H1 contrast for each type and their difference
  (**declared**); counts of each type by election; the share of the swing
  a change in the mix of types could explain (the 2008-2016 effects by
  type, reweighted to the 2020 mix). These are Klašnja and Titiunik's
  "Incumbent sample" and "Open Seat sample", where they found the curse
  concentrated in the first.
- **R2, the pandemic cohort.** The effect for 2016 minus 2008-2012 pooled
  (**declared**, for `party_wins_next`), and 2020 minus 2016, for
  `party_wins_next` and for `finalist_wins_next` (eligible rows).
- **R3, like for like with Klašnja and Titiunik (2017).** Their -0.15 is
  the effect for the incumbent party (the party that won at t-1, its
  margin at t, its victory at t+1) for t = 2000, 2004 and 2008, outcomes
  to 2012 (their text: "all Brazilian mayoral elections between 1996 and
  2012", "the 2000-2012 period"; read by Claude Code on 2026-11-30). This
  panel has the 2004 and 2008 cohorts, not 2000. R3 pools 2004 and 2008,
  on rows with `party_held_mayor_lag` true (their unit) and on all rows
  (ours), with their kernel and bandwidth and with the uniform kernel at
  10%. The earlier "replication" (S1's 2004-2012 pooled, all rows) was
  not like for like.
- **R4, crowding** (weak): the H1 contrast for races with
  `n_mayor_cands` of 2 against 3 or more, fixed at e, a rough look at the
  end of council coalitions.
- Declared estimates (two, Holm-adjusted): R1's difference between types;
  R2's 2016 minus 2008-2012. The rest is descriptive.

**Pair B, the campaign fund** (new data: `tse_campaign_finance`,
`mayor_finance_panel`; `explore/0012_campaign_fund.py`). Outcomes at e+4,
0 where the party (or the finalist) has no candidacy: ln(1 + public-fund
reais per inhabitant of `population_e`) and ln(1 + total receipts per
inhabitant), and the same among those who ran (selected, descriptive).

- **F1** (**declared**): the jump in the party's public-fund money, 2020
  cohort minus 2016 cohort.
- **F2** (**declared**): the same for the finalist's own candidacy
  (eligible rows).
- **F3**: total receipts.
- Declared estimates (two, Holm-adjusted): F1 and F2.
- Reading, declared before the run: if winning brings clearly more public
  campaign money four years later in the 2020 cohort than in the 2016
  cohort, the campaign fund is a live rival to amendments and the paper
  must say so; if not, it is weakened but not ruled out, because party
  money can help incumbents in ways the accounts do not show.

**Not tested here:** pandemic transfers to town halls during the
2021-2024 term; the end of council coalitions beyond R4; a 2000 cohort.

## Power pre-check 2026-12-05, W1

The campaign-fund rival (Pair B above), redesigned for Paper 1 (worker
W1, planner run of 2026-12-05). Two questions: (a) does winning bring
more public campaign money (FEFC) to the party's candidacy four years
later, 2020 cohort against 2016 (the 2008 and 2012 cohorts' outcomes,
2012 and 2016, had no FEFC, so their FEFC is 0 by construction)? (b)
does the reversal scale with the FEFC the party receives per candidate?
Process rules R-POWER, R-POSTHOC and R-RULES of the planner run. Only
non-outcome inputs are used below: race counts, recorded standard
errors of the same design, counts in a build manifest, and published
numbers. No FEFC value was read.

**Smallest effect worth knowing (stated first).** The rival matters if
it could carry at least one third of the reversal: 0.216 / 3 = 0.072
in the probability that the party wins at e+4 (H1 swing,
`research/explore-runs/0012/45252259366.md`). Then amendments explain
at most two thirds, and the paper must say so. Money can plausibly move
win chances that much: in Brazil's 2016 mayoral races, a spending cap
about 25% higher raised mean spending by 8.5% to 11.7% and incumbents'
re-election by 11 percentage points (Avis, Ferraz, Finan and Varjão,
NBER WP 23508, Table 6, panel A; published in *AEJ: Applied* 14(4),
2022), about 1.1 points of win probability per 1% of spending. In the
units of each question:

- (a) A difference in the FEFC jump (2020 minus 2016 cohort) of 0.072 /
  1.1 = 0.065 log points of campaign money; at least 0.065 log points in
  Y = ln(1 + FEFC reais per inhabitant), more if FEFC is only part of
  the money (0.13 if half).
- (b) With a linear dose (the jump is c times the party's FEFC per
  candidate Z), a third of the swing needs c × (mean Z of the 2020
  cohort minus the pre-period mean) = 0.072. The 2016 cohort is 0.317 of
  the pre-period rows and its FEFC per mayoral candidacy is 0.334 of the
  2020 cohort's (R$2.03 bn over 18,110 candidacies with votes in 2020,
  R$4.96 bn over 14,766 in 2024: TSE totals; counts from
  `data/manifests/build/mayor_finance_panel.json`). So the effect of one
  within-cohort SD of Z must be 0.072 / 0.894 × CV = 0.0805 × CV, where
  CV is Z's coefficient of variation across rows inside h.

**Minimum detectable effect** (decision 0007: MDE = 2.8 × SE; 80% power,
5% two-sided). SEs are recorded ones of the same design (h = 0.135,
triangular, clustered by municipality):

- (a) The 2020-minus-2016 contrast of `party_wins_next` has SE 0.0532
  (`research/explore-runs/0012/46453391050.md`, R2), on an outcome with
  SD 0.434 (mean 0.25, `research/explore-runs/0012/45252259366.md`), so
  0.123 SD per unit of outcome SD. MDE = 0.344 × SD(Y). It meets 0.065
  only if SD(Y) is at most 0.19 log points (0.38 if FEFC is half the
  money). It cannot: Y is 0 wherever the party did not run at e+4, which
  is 53% of 2016 rows and 55% of 2020 rows (2,486 of 5,342 and 2,424 of
  5,370 ran; manifest counts), so SD(Y) is at least 0.5 × the runners'
  mean Y, and that bound stays under 0.38 only if a typical runner gets
  under about R$1.1 of FEFC per inhabitant, while a small town's mayoral
  spending cap in 2024 was R$159.8 thousand (R$16 per inhabitant at
  10,000 inhabitants; Câmara news, 2024). Pooling 2016 and 2020 (level
  jump, SE 0.0266) halves the MDE to 0.172 × SD(Y) but no longer tests
  the reversal: both cohorts are FEFC-era, and the curse turned between
  them. **(a) fails.**
- (b) Z varies within a cohort only across parties. With cohort-specific
  jumps, the 2020 cohort gives the slope (jump SE 0.0373), and the 2016
  cohort adds little (jump SE 0.0379, Z a third as large): SE of the
  effect per SD of Z = 0.0354, MDE = 0.099, before any cost of the Z
  main effect and slopes. Passing needs 0.0805 × CV ≥ 0.099, a CV of at
  least 1.23 (0.82 for half the swing, 0.41 for all of it). The fund
  goes by formula with Chamber seats and votes (PL, PT, União, PSD, PP
  and MDB held 66% of the 2024 fund; Senado news, 2024), and these
  parties also field many of the mayoral candidates and fill most rows
  inside h, so money per candidate differs across rows by a factor of a
  few, not by more than its mean; a CV above 1.2 is implausible (not
  computed here: it needs each party's candidacy count).
  Worse, Z takes about 30 values (one per party), so the effective
  number of independent units is the number of parties, and an honest
  party-level inference would widen the SE well beyond 0.0354. Splitting
  into high- and low-FEFC parties instead roughly doubles the SE
  (compare R1's split, SE 0.087). **(b) fails.**

**Redesign for power, once.** The continuous FEFC-per-candidate
interaction over all races inside h, cohorts pooled, is already the
redesign of the split version, and it fails above. The other levers do
not apply: h and the kernel are fixed by decision 0017, both FEFC-era
cohorts are already pooled, and a national design would add only the
confirmation half, which exploration may not read. **Result: R-POWER
fails; no campaign 0031 is filed.** The campaign-fund rival stays
untested on this design. It could be tested with a source of FEFC
variation across municipalities that is fixed before the race (none is
in the catalog), or on both halves at registration.

**R-POSTHOC.** The FEFC rival was declared in campaign 0017
(`research/campaigns/0017-curse-rivals/campaign.md`, 2026-11-30), after
campaign 0014's main run but before any FEFC number existed: s5 (#542,
PR #545, closed unmerged on 2026-12-02) and s6 never ran; no explore
run of `0012_campaign_fund` exists (explore-run workflow list,
2026-12-05); no record under `research/explore-runs/` holds a FEFC
value (search for "fefc" and "fund": only the regime table of
`research/explore-runs/0012/46453391050.md`); and the build manifest
holds counts only. So the FEFC questions are **not post hoc**. Question
(b)'s outcome, `party_wins_next`, and its jump by cohort were read in
campaigns 0014 and 0017; only its variation with FEFC was not.

**R-RULES.** No kill rule or threshold is set, since nothing is filed.
The lagged-outcome placebo (`party_held_mayor_lag`) was already
estimated by cohort in campaign 0014's gate
(`research/explore-runs/0012/45246860634.md`: 2016 and 2020 rows of its
placebo table), so any threshold on its 2016 or 2020 jump would be "set
after seeing". Its interaction with FEFC per candidate has never been
estimated and could be set in advance. The ln_pop placebo of 0017's s5
is dropped: it is zero by construction.

## Literature

- Klašnja and Titiunik (2017), "The Incumbency Curse: Weak Parties, Term
  Limits, and Unfulfilled Accountability", *APSR* 111(1), 129-148 (web,
  unverified; the numbers above are from Gabriel's brief).
- Avelino Filho, Biderman and Desposato (2022), *BPSR* 16(1)
  (`avelinofilhoSourcesIncumbencyDisAdvantage2022`).
- Calonico, Cattaneo and Titiunik (2014), *Econometrica* 82(6): the
  MSE-optimal bandwidth behind Klašnja and Titiunik's choice (web,
  unverified).
- Avis, Ferraz, Finan and Varjão (2022), "Money and Politics: The
  Effects of Campaign Spending Limits on Political Entry and
  Competition", *AEJ: Applied* 14(4), 167-199; numbers above from NBER
  WP 23508 (2017), Table 6, read on 2026-12-05.
- Idea 0011 (`research/ideas/0011-who-gains-from-pix.md`) and its
  literature.

## Data needed

`mayor_incumbency_panel` only, as campaign 0012 built it (run
44766227487; `data/manifests/build/mayor_incumbency_panel.json`). No new
data and no build.

## Status

- 2026-11-22: proposed (Gabriel's brief, 2026-11-22).
- 2026-11-22: exploring. Campaign 0014 (`research/campaigns/0014-incumbency-curse/`)
  starts when this pull request merges.
- 2026-11-23: promising, the recommendation of campaign 0014's close-out report (`research/campaigns/0014-incumbency-curse/report.md`); Gabriel accepts it by approving this pull request. The gate, the main run and fork f1 passed every kill rule on the exploration half; the main run's H1 difference is 0.216 (RI p 0.0005), and nothing here is a finding.
- 2026-11-30: exploring. Campaign 0017 (`research/campaigns/0017-curse-rivals/`)
  starts when this pull request merges.
- 2026-11-30: promising, the recommendation of campaign 0017's close-out report (`research/campaigns/0017-curse-rivals/report.md`); Gabriel accepts it by approving this pull request. Race type does not explain the party reversal (sitting minus open b -0.0762, RI p 0.4), the like-for-like check gives -0.163 against Klasnja and Titiunik's -0.15, and the campaign-fund rival did not run; nothing here is a finding.

## Variants tried

- f1 (parent step s2): uniform kernel with |margin| <= 0.10 instead of triangular with h = 0.135, in every gate fit; survived (fork), 1 of 1 tried at s2.
- Campaign 0017, f1 (parent step s2): R1's outcome is the finalist's own win at e+4 (`finalist_wins_next`, rows with `finalist_eligible` true) instead of the party's win; survived (fork), 1 of 1 tried at s2.

## Log

- Campaign 0014's pull request: this file, decision 0017 and the campaign.
- 2026-12-05: power pre-check for the campaign-fund rival (W1 of the planner run): R-POWER fails for both questions, so no campaign 0031 (section "Power pre-check 2026-12-05, W1").
