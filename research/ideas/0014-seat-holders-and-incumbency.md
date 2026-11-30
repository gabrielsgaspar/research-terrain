---
id: "0014"
title: "Did legislators' budget power end the incumbency curse? Seat holders' vote share and the mayor's party winning again"
status: parked
created: 2026-11-30
updated: 2026-11-30
datasets:
  - mayor_incumbency_panel
  - amendments_panel
kill_criteria:
  - "Weak join: fewer than 90% of the amendment panel's (cycle, municipality, party) cells of cycles A and B on the exploration half are found in the incumbency panel (stated by Gabriel in his brief, 2026-11-30)."
  - "Unbalanced design: the omnibus randomisation p of the high-minus-low jump in fin_female, fin_age, fin_higher_ed, finalist_eligible and ln_pop is below 0.05 (decision 0017; stated by Gabriel in his brief, 2026-11-30)."
  - "Placebo jump: for party_held_mayor_lag or ln(1 + pre-window amendment money per inhabitant), the high-minus-low jump is larger than a quarter of that variable's standard deviation and its randomisation p is below 0.05 (stated by Gabriel in his brief, 2026-11-30)."
  - "Too little power: the minimum detectable high-minus-low incumbency effect (80% power, alpha 0.05, scaled to any 0/1 outcome) is above 0.23, half the personal swing of 0.468 in run 45252259366 (stated by Gabriel in his brief, 2026-11-30)."
  - "Too few races: fewer than 300 exploration-half races inside h in the smallest of the cells 2016 low, 2016 high, 2020 low, 2020 high (stated by Gabriel in his brief, 2026-11-30)."
related: ["0012", "0010"]
---

# 0014: Did legislators' budget power end the incumbency curse?

## Claim

Mayors allied to federal deputies who hold seats get amendment money, and
that money keeps their party in office. If so, the incumbency effect of a
mayor's party should be larger where the town's federal-deputy vote went
to the party's seat holders, who hold amendment quota, than where it did
not, at the same party strength.

## When and why this idea was formed

**This idea was formed after campaign 0014's main run**
(`research/explore-runs/0012/45252259366.md`), on the same exploration
half. Everything here is a further look at data already analysed.

Two exploration-half results stand side by side and are not yet linked:

1. Campaigns 0011 and 0013 (idea 0010): when a federal deputy's party
   narrowly wins a mayoralty, the deputy sends about 19% more amendment
   money there (0.185, SE 0.036, F 26), rising by cycle, and the party's
   deputy vote share rises 2.7 points.
2. Campaign 0014 (idea 0012): the incumbency curse of mayors' parties
   reversed. The effect of narrowly winning on winning again was -0.073
   for 2008-2016 and +0.143 for 2020, a swing of 0.216 (SE 0.043). The
   personal swing (eligible finalists) is 0.468.

Campaign 0014's two tests of a link were blunt: connected parties
(`bench_fed` > 0) gave 0.111 (SE 0.096), and town money from every author
gave nothing. Both are underpowered, not clean nulls. This idea asks the
question with a sharper measure, fixed before any run.

(All numbers above are from Gabriel's brief of 2026-11-30.)

## Prediction

Close mayoral races, exploration half only (decision 0011), elections
2016 and 2020, outcomes at e+4 (2020 and 2024).

**The measure.** For a race at e, town m and finalist party p, join
`mayor_incumbency_panel` (election e) to `amendments_panel` (cycle A for
2016, B for 2020) on `cd_ibge` and the party number. `amendments_panel`
has rows exactly where the deputy's t0 party number had a finalist at m
(`data/contracts/amendments_panel.md`, "Columns"), so the numbers are
equal by construction; the gate counts the matches.

- **S** (seat-holder share) = the sum of `share_t0` over the party's
  panel deputies in that town: how much of the town's federal-deputy
  vote, two years before the mayoral race, went to deputies of this party
  who hold seats and so hold amendment quota.
- **P** = `party_share_t0`: the party's total federal-deputy share in the
  town, seat holders or not.
- A finalist party with no row in `amendments_panel` has no seat holder in
  the state: S = 0 and P is unknown.
- **high** = 1 if S is at or above the median of S among joined rows
  inside h (2016 and 2020 pooled), else 0. The gate computes the median
  and writes it to its `results.json`; the main run reads it from the
  gate's record and never recomputes it.

S and P are both fixed two years before the mayoral race. **S is not
randomised.** Conditional on P, S differs by whether the town's preferred
candidates of the party won seats, which is closer to luck than party
strength is.

**Estimator** (decision 0017): that of `explore/0012_incumbency_main.py`,
loaded with importlib. Per cell an intercept, a slope in the margin and a
win × margin slope; triangular kernel with h = 0.135 (Klašnja and
Titiunik 2017); errors clustered by municipality; randomisation inference
re-flipping races, 2,000 draws. The cell is election × high.

**Declared estimates (three, Holm-adjusted):**

- **L1 (primary, alpha 0.05).** Outcome `party_wins_next`, joined rows
  (the party has a seat holder in the state). The incumbency effect for
  high minus low, 2016 and 2020 pooled with equal weights, is positive.
- **L2.** The same model with S and P as standardised continuous terms
  (weighted least squares with the kernel weights): win, win × S, win ×
  P, S, P, and each interacted with the margin, with per-election
  intercepts and slopes. The estimate is win × S.
- **L3. The personal effect.** `finalist_wins_next` on rows with
  `finalist_eligible` true, high minus low, pooled.

**Descriptive:**

- **L4.** L1 for 2016 and for 2020, each on its own, and 2020 minus 2016.
- **L5. Does exposure predict money?** Outcome ln(1 + the party's panel
  deputies' summed `amend_post_total` / `population_m`), one row per (e,
  m, p); the jump for high minus low.
- **L6.** All rows (S = 0 where there is no seat holder): L1 with three
  cells, no seat holder, low and high.
- **Robustness, all reported:** terciles of S; the uniform kernel at 10%;
  adding `fin_female`, `fin_age`, `fin_higher_ed` and `ln_pop`.

**Readings, declared before the run:**

- L5 positive and L1 or L2 positive: supports the link.
- L5 positive, and L1 and L2 near 0 with intervals that exclude 0.23:
  speaks against it.
- Anything else: undecided, and the report says so.
- **If L5 is flat, S does not measure access to money, and L1 to L3
  cannot be read as a link.**

## Design

Data: `mayor_incumbency_panel` (two rows per race, the top two finalists
of the deciding round) and `amendments_panel` (one row per cycle, deputy
and town where the deputy's t0 party had a finalist), both as built, no
new data. Treatment: `win` (`margin` > 0). Exposure: high (S at or above
the gate's median). The comparison is the incumbency effect where S is
high against where it is low; it is credible only as far as S is close to
luck given P, which L2 tests by holding P in the model.

Validity (decision 0017): the high-minus-low jump in five predetermined
covariates, with an omnibus randomisation p; the high-minus-low jump in
the lagged outcome and in pre-window amendment money as placebos; power
against half the personal swing.

## Limits

- **Only two elections**, both after individual amendments became
  mandatory (2015), so there is no period without budget power to compare
  against.
- **The money window ends half-way through the mayor's term:**
  `amendments_panel`'s post window ends in September of e+2.
- **S may proxy for local party organisation** in ways P does not absorb.
- **Campaign 0017 tests the rival explanations.**
- S counts only deputies whose t0 party number had a finalist at m. A
  deputy whose party merged between t0 and m is in no S: 13 such deputies
  in cycle B (`data/manifests/build/amendments_panel.json`,
  `party_without_mayor_cands`), none in cycle A.
- Same exploration half as campaigns 0011, 0013 and 0014.

## Data needed

`mayor_incumbency_panel` (run 44766227487,
`data/manifests/build/mayor_incumbency_panel.json`) and
`amendments_panel` (`data/manifests/build/amendments_panel.json`), as
they are.

## Status

- 2026-11-30: proposed (Gabriel's brief, 2026-11-30).
- 2026-11-30: exploring. Campaign 0016 (`research/campaigns/0016-budget-power-link/`)
  starts when this pull request merges.

- 2026-11-30: parked, the recommendation of campaign 0016's close-out report (`research/campaigns/0016-budget-power-link/report.md`); Gabriel accepts it by approving this pull request. No kill criterion was met, but money per head did not rise with S, so the main run's reading is undecided (L1 -0.0862, randomisation p 0.112).

## Variants tried

- f1 (parent step s2): measure. High is defined by R = S / P instead of S. Verdict: survived (fork), one fork tried at s2.

## Log

- Campaign 0016's pull request: this file and the campaign.
