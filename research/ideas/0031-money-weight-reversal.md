---
id: "0031"
title: "Does the money explain the reversal? Where a deputy's money weighs more in the town budget, did the mayor's party's re-election rise more after 2015? (post hoc)"
status: dead
created: 2026-12-05
updated: 2026-12-06
datasets:
  - mayor_incumbency_panel
  - culture_spending_panel
kill_criteria:
  - "Weak exposure measure (gate): fewer than 95% of the exploration-half race rows of 2008-2020 have the money-weight exposure E (proposed by the designer w-money, confirmed by the planner under Gabriel's delegation of 2026-12-03 (extended 2026-12-05))."
  - "No first stage (gate): E does not predict the weight of individual-amendment money in the town's budget over the term, 2016 and 2020 races: municipality-clustered F below 10 (same source)."
  - "Too little power (gate): the national design's minimum detectable effect (80% power, 5% two-sided, outcome variance at its 0/1 maximum, no outcome read) is above the effect worth knowing, 0.072 x the first-stage slope per SD of E (same source)."
  - "Pre-trend (main run): the national event study's lead (2008 against 2012, per SD of E) is larger than half the effect worth knowing (0.036 x b_fs) and its clustered p is below 0.05 (same source)."
related: ["0014", "0012"]
---

# 0031: Does the money explain the reversal?

## Claim

After amendments became mandatory (EC 86/2015) and Pix began (EC
105/2019), deputies' money is a large part of what a mayor can spend in
some towns and a small part in others. If that money is why the mayor's
party stopped losing (the incumbency curse reversed), the reversal should
be larger where a given sum of amendment money weighs more in the town's
budget. The weight is fixed by the town's budget before 2008, so it
predates every race used here.

## This idea is post hoc (R-POSTHOC)

**It was formed after exploration-half results on the same question.**
Campaign 0014 found the reversal (2020 minus 2008-2016, 0.216, SE 0.043;
`research/explore-runs/0012/45252259366.md`). Campaign 0016 then tested
an alliance exposure (seat holders' vote share S) on the same half: money
per head did not rise with S, so S did not measure access to money
(`research/campaigns/0016-budget-power-link/report.md`; L5 b 0.0417, SE
0.167, `research/explore-runs/0014/46438679466.md`). Campaign 0014's own
money link (S5, the better-connected party winning) also gave no money
jump (`research/explore-runs/0012/45252259366.md`, S5). This idea picks a
different exposure because those two failed. Its results go to the
confirmation list only; nothing it finds on the exploration half is a
finding. The campaign title says "(post hoc)".

## Prediction

**The exposure E.** For each exploration-half town, E = -ln(mean yearly
committed total spending, nominal reais, over the years of 2005, 2006 and
2007 the town declared to the Tesouro with a total above 0)
(`culture_spending_panel`, FINBRA years). Standardised over towns:
`E_z`. A large E is a small budget, where a fixed sum of amendment money
weighs more. It is an official accounting total (rule R-OFFICIAL), fixed
before the 2008 election, so it predates every race of 2008-2020.

**First stage (the gate; it reads no re-election outcome).** On the 2016
and 2020 races (one row per race), the money weight M = `amend_after_total`
(every author's individual-amendment payments, January e+1 to September
e+4) divided by the term's budget (the mean yearly `total_spending` of
the declared years e+1 to e+4, times 3.75). A Poisson fit of M on `E_z`
with state x election fixed effects, errors clustered by town, gives
b_fs: the proportional rise in the money weight per SD of E. If deputies
gave towns money in proportion to their budgets, b_fs would be 0 and E
would measure no exposure. The prediction is b_fs > 0, F >= 10.

**Main run (the reversal).**

- **R1 (primary, national event study, alpha 0.05).** One row per race
  and election (the winner's row of `mayor_incumbency_panel`, every
  margin), elections 2008, 2012, 2016, 2020. Outcome `party_wins_next`
  (the incumbent party wins at e+4). Regressor `E_z x post`, post = 2016
  and 2020; town fixed effects and state x election fixed effects; errors
  clustered by town. Predicted sign: positive.
- **R2 (close races, Holm with R1).** The brief's preferred design: all
  rows inside h = 0.135 (triangular kernel), 2016 and 2020 pooled, the
  estimator of `explore/0012_incumbency_main.py` with `win x E_z` and its
  margin terms; randomisation inference re-flipping races, 2,000 draws.
  Predicted sign: positive.
- **Descriptive:** the close-race triple difference (`win x E_z x post`,
  2008-2020); the national event study per election (2008, 2016, 2020
  against 2012); the share of the swing explained, R1 / (0.216 x b_fs);
  R1 with terciles of E (top minus bottom).

**Readings, declared before any run:**

- **Supports the money link:** R1 > 0 with Holm p < 0.05, and the lead
  did not fail.
- **Against it:** R1's 95% upper bound is below the effect worth knowing
  (0.072 x b_fs): money explains less than a third of the swing, in this
  design.
- **Anything else:** undecided, and the report says so.
- R2 counts towards "supports" only if the gate found it powered (its
  shortfall at or below 0); otherwise it is reported and kept for the
  confirmation half.

## Power pre-check (R-POWER, written before any data step)

**(a) Smallest effect worth knowing, stated first.** Money matters for
Paper 1 only if it explains at least **one third of the swing: 0.216 / 3
= 0.072** in the probability that the mayor's party wins again. One
third is the paper-wide bar (set by the planner for every Paper 1
workstream, as in W1, PR #830, and the dossier, PR #833): less than a
third would leave the reversal mostly to other causes (campaign 0017's
rivals). Economics says even this is a high bar: Litschig and Morrison
(AEJ: Applied 2013, 5(4); 2010 working-paper abstract, unverified for
the published number) found that about 20% more municipal spending per
head raised the incumbent party's re-election chance by about 10
points. Individual amendments are a few per cent of most municipal
budgets, so the money may well explain less than a third; the design
must be able to say so.

To compare towns, the bar must be put on the scale of E. If the swing
grows in proportion to the money weight, and money explains a share s of
it, a town one SD above the mean of E has a swing larger by
s x 0.216 x b_fs. The effect worth knowing per SD of E is therefore
**0.072 x b_fs**, where b_fs is the first-stage slope (log points per SD
of E) that the gate measures. Before any data step it is known only to
be at most about the SD of ln(budget) (about 1, from the spread of town
sizes), reached only if every town got the same reais.

**(b) Minimum detectable effects (80% power, 5% two-sided, MDE = 2.80 x
SE, decision 0007), from non-outcome inputs only.** Formulas as in
`src/terrain/power.py` (PR #828, not yet merged); the computation is
repeated in the campaign file. "Needs b_fs" is MDE / 0.072.

| Design | SE per SD of E | Source of the SE | MDE | Needs b_fs of at least |
| --- | --- | --- | --- | --- |
| Close races, 2016+2020, `win x E_z` (R2) | 0.0266 | the per-election SEs of the incumbency effect, 2016 0.0379 and 2020 0.0373, pooled (run 45252259366, S1); cross-check: campaign 0016's median-split contrast SE 0.0536 / 2 = 0.0268 (run 46438679466, L1) | 0.0745 | 1.03 |
| Close races, triple difference 2008-2020 (the reversal itself) | 0.0380 | as above, adding 2008 0.0398 and 2012 0.0371 | 0.106 | 1.48 |
| National event study, `E_z x post` (R1) | 0.0129 | 10,650 races of 2008-2020 on the exploration half (manifest of `mayor_incumbency_panel`: 2625, 2669, 2671, 2685); outcome SD 0.5 (the 0/1 maximum, no outcome read); post share 0.5; 30% of E's variance absorbed by state fixed effects; design effect 1.25 for clustering | 0.0363 | 0.50 |
| First stage (gate) | 0.019 | 5,356 races of 2016 and 2020; SD of log money 1.02 (campaign 0016's pre-window money per head, run 46432676397); same absorption and design effect | 0.052 | (it is the input) |

**Verdict.** The close-race version cannot reach power: the triple
difference, the estimand that tests the reversal, needs b_fs >= 1.48 and
the post-only interaction 1.03, both above what a lump-sum allocation
can give (about the SD of ln(budget), about 1). So, as the brief asks,
the design is the **national event study** (needs b_fs >= 0.50, money
weight about 65% higher per SD of E), with its weaker identification
stated below, and the close-race version is kept, reported, and saved
for the confirmation half. The gate applies the same test with the real
b_fs: it stops the campaign if the national MDE is above 0.072 x b_fs
(k3), before any re-election outcome is read.

**R-RULES.** No number the gate's rules read (coverage of E, F, b_fs,
the national MDE) has been computed on any run: no record holds money or
re-election by budget size (searched `research/explore-runs/` and every
report, 2026-12-05). Two things were seen first and are flagged **set
after seeing**: (1) the bar 0.072 is a third of the swing already seen
(0.216); (2) the choice of a budget-size exposure was made after two
alliance exposures failed to predict money (campaigns 0014 S5 and 0016
L5). The lead rule of the main run reads a number never seen (no
earlier record splits 2008 and 2012 by E).

## Design and its identification

The national event study compares how often the incumbent party wins
again in small-budget and large-budget towns, before (2008, 2012) and
after (2016, 2020) the reforms, within state and election. **This is
weaker identification than the close-race design.** It is not a
regression discontinuity: it credits to money anything else that
changed after 2015 differently by town budget, such as the 2015 ban on
company donations and the public campaign fund from 2018 (small towns
may have relied on different money), the 2016 recession and the 2020
pandemic, the end of council coalitions in 2020, and FPM rules. The lead
(2008 against 2012) checks only one pre-period. The 2012 term (2013-2016)
already overlaps the first mandatory budgets (2015, 2016), which biases
R1 towards 0. The outcome is the incumbent party's re-election, not the
close-race incumbency effect; the bar assumes the two move together.

E is close to town size, so the national design cannot separate money
exposure from anything else that changed for small towns after 2016,
above all the ban on corporate campaign donations (2015) and the ban on
council coalitions (2020); its result is exploratory and goes to the
Paper 1 confirmation list. `ln_pop` is a balance covariate of the
close-race design; the triple difference and the lead are the checks.

## Data needed

`mayor_incumbency_panel` (run 44766227487,
`data/manifests/build/mayor_incumbency_panel.json`) and
`culture_spending_panel` (`data/manifests/build/culture_spending_panel.json`;
FINBRA 2005-2007 and Siconfi 2017-2024), as built. No new data, no build.

## Status

- 2026-12-05: proposed (brief w-money of the planner, 2026-12-05).
- 2026-12-05: exploring. Campaign 0032 (`research/campaigns/0032-money-weight-post-hoc/`)
  starts when this pull request merges.
- 2026-12-06: dead, the recommendation of campaign 0032's close-out report (`research/campaigns/0032-money-weight-post-hoc/report.md`); Gabriel accepts it by approving this pull request. The gate passed on coverage (0.997) and first stage (b 0.208, F 60.5) but was killed on power: the national minimum detectable effect, 0.0297, is above the effect worth knowing, 0.015.

## Log

- Campaign 0032's pull request: this file and the campaign.
