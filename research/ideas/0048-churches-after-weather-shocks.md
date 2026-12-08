---
id: "0048"
title: "Acts of God in Brazil: are more religious organizations founded in a town after extreme rain or drought? Religious head offices opened, 2010-2024"
status: proposed
created: 2026-12-08
updated: 2026-12-08
datasets:
  - religious_org_panel
  - rain_exposure
  - chirps_monthly
  - municipalities
kill_criteria:
  - "Coverage (gate, k1): fewer than 35,000 exploration-half covered town-years of 2010-2024 with a known shock, or fewer than 5,000 of them with shock_t = 1 (counted 2026-12-08: 41,670 covered town-years in 2,778 towns; shock share 0.239). Counts only. Set 2026-12-08 by the worker w-ideas8 before any opening of 2010-2024 was contrasted with a shock; decided by the planner under Gabriel's delegation of 2026-12-03 (extended 2026-12-05)."
  - "Power at the gate (k2, R-POWER with margin): 2.8016 x the SE of the sum of the two shock terms of the planned model fitted to the pre-period placebo (1996-2009 rows, the shocks of t+3 and t+2 in place of t and t-1), the larger of the town-clustered and state-clustered SEs, is above 0.0390 (0.8 x 0.0488). Computed 2026-12-08: 0.0325 (state clusters; 0.0223 with town clusters). Same date and delegation."
  - "Validity (gate, k3): in that placebo fit, the t+3 shock's coefficient has p below 0.05 (town clusters) and an absolute value of at least 0.0244 (half the smallest effect worth knowing): future weather cannot found churches, so shocked towns differ from others. The worker's script fitted it but printed only its SE. Same date and delegation."
  - "Power at the main run (k4): the realised MDE of b (b_t + b_{t-1}), 2.8016 x the larger of its town-clustered and state-clustered SEs, is above 0.0488: the run is inconclusive and cannot count as a test. Same date and delegation."
  - "Against the idea (k5): the 95% interval of b (town clusters) lies inside (-0.0488, 0.0488): a weather shock changes religious head offices opened in that year and the next by less than 5% either way. Same date and delegation."
  - "Any gate or main-run estimate, standard error or p-value is not a finite number (the library rule `finite`)."
related: ["0022", "0036", "0045", "0046"]
---

# 0048: Acts of God in Brazil

Worker w-ideas8, planner run of 2026-12-08 (wave 11). Candidate C6 of
`research/papers/idea-candidates-2026-12-08d.md`. Decided by the planner
under Gabriel's delegation of 2026-12-03 (extended 2026-12-05).

## Claim

People turn to religion after disasters (religious coping: Bentzen 2019, on
earthquakes and stated religiosity across the world), and in Brazil
churches, Pentecostal ones above all, are the organizations that grow where
people are under stress (Costa et al. 2022: economic
downturns raised Pentecostal affiliation and the vote of church-linked
candidates). If weather disasters work the same way, more religious
organizations are founded in a town in the year of an extreme-rain month or
a severe drought and the year after. The supply side, founding, has never
been measured against a physical shock: the US evidence on stated
religiosity after disasters is near zero (Frijters et al. 2023).

For the weather paper (ideas 0045, 0046; 0036 and 0035 recorded nulls) this
is the civil-society side: the town government does not adopt new tools
(0036) and voters do not punish or reward the mayor's party (0045); do
churches step in? For idea 0022 (churches and political power, parked) it
gives a shock to church supply that is not political, which a later
political-entry design could use.

## Not post hoc

No record contrasts religious organizations with rain or drought.
`religious_org_panel` was read only by campaign 0023 (close races of
Pentecostal-party mayors, killed on power before any post-election opening
was read). The power check below fitted 1996-2009 openings against FUTURE
shocks (t+3, t+2) and printed only SEs, counts and pre-period means. The test
window, 2010-2024, has not been contrasted with weather.

## Prediction (declared before any 2010-2024 opening is contrasted with a shock)

- **Primary.** b = b_t + b_{t-1} > 0.
- Readings of the main run: *consistent* if b > 0 with p < 0.05 (town
  clusters); *against* (k5) if the 95% interval lies inside (-0.0488,
  0.0488); anything else *undecided*. A significant b < 0 is reported as
  *opposite* (disasters cut founding, for example by destroying the money
  or places to found them).
- Reported, not tested: ext and dr separately; b_t alone; any head office
  opened (linear probability); natureza 3220 (religious organization) and
  CNAE 9491 openings; openings per 10,000 inhabitants; towns above and
  below the median 2022 evangelical share (the share is measured after the
  window, so this split is descriptive only); closures (`closed_all`).

## Design

- **Unit:** town x year, 2010-2024, exploration half, `covered` towns of
  `religious_org_panel` (2,778 towns, 41,670 town-years).
- **Outcome:** y = ln(1 + `opened_matriz`), religious establishments opened
  in the year that are head offices (`matriz_filial` 1): new organizations,
  not new branches of existing ones. Pre-period (1996-2009) mean 0.922 a
  town-year, SD 8.50; 21.2% of town-years have one.
- **Do not use `opened_all`.** In the build (hash `bff7e1e31e0b6931`,
  `src/terrain/builds/religious_org_panel.py`, `town_year`) `opened_all` is
  `pl.lit(True).sum()` inside a group-by, which polars returns as 1 for any
  group: the column is 1 where a town opened anything and 0 otherwise, not
  a count (its pre-period mean is 0.27 against 0.92 for its own subset
  `opened_matriz`). The other `opened_*` columns sum row conditions and are
  counts. Reported to the planner; a fix is a separate owner PR.
- **Shock:** shock_t = 1 if a month of calendar year t is above the town's
  own 1981-2010 99th percentile (the rule of `rain_exposure`) or the lowest
  12-month standardised precipitation ending in t (`spi_like`, normal
  1981-2010) is at most -2.0. Computed in the explore script from
  `rain_monthly.parquet`. Shares in 2010-2024: any 0.239, extreme rain 0.127,
  drought 0.118.
- **Model:** `y ~ shock_t + shock_{t-1} | town + state x year`, clustered by
  town (state clusters reported; k4 reads the larger). Primary b = b_t +
  b_{t-1}: founding a church and registering it takes months.
- **Why credible:** the shock is physical and measured against each town's
  own climate, so its share is about the same everywhere; town effects keep
  the level of founding, state x year effects the national and state
  trends (the 2003 civil-code change that created natureza 3220, the
  growth of Pentecostal networks).

## Power (R-POWER), stated first: the smallest effect worth knowing

**5% more head offices opened over the shock year and the next (ln 1.05 =
0.0488 log points).** Source: judgement. No study measures founding after
a disaster. The US stated-religiosity effects are near zero (Frijters et
al. 2023), so a positive effect smaller than 5% of founding would not
change the reading that weather does not grow churches, and an interval
inside +/-5% is informative. The bar is stricter than the 10% used for
town spending (idea 0046) and shows (idea 0034).

**MDE, 80% power, 5% two-sided (decision 0007), from the exact planned
model on the pre-period placebo (computed 2026-12-08):**

- Rows 1996-2009: 38,892 town-years, 2,778 towns; t+3 shock share 0.138
  (lower than the test window's 0.239, so this is conservative).
- Cumulative (b_t + b_{t-1} position): SE 0.0080 (town), 0.0116 (state):
  MDE 0.0223 and **0.0325** (binding). Single year: SE 0.0051 / 0.0055,
  MDE 0.0144 / 0.0153.
- **Margin 0.0325 / 0.0488 = 0.67**: passes R-POWER with margin.
- Reported lines: any head office, MDE 0.0249-0.0263 (single 0.0169-0.0215)
  on a base of 0.27 (no anchored bar); extreme rain alone SE 0.0046,
  drought alone SE 0.0094 (single year, town clusters, on the
  `opened_all` indicator; the same split on `opened_matriz` is for the gate).
- Script (outside the repository):
  `/tmp/claude-1000/s/084868770828/scratchpad/w8/code/power_church.py`
  (and `shocks_cal.py` for the shocks).

## Data needed

- `religious_org_panel` (on main, exploration half, `town_year.parquet`),
  `rain_exposure` (`rain_monthly.parquet`), `municipalities`. No build, no
  model labels. A campaign: a gate (k1-k3, reads 1996-2009 only) and a main
  run (k4, k5).

## Main threats, stated now

1. **Registration, not founding.** After a disaster, existing congregations
   may register a CNPJ to receive donations or public relief money. The
   natureza 3220 and CNAE 9491 lines and closures help read it; the
   estimate is formal founding either way.
2. **The registry is a 2026 snapshot.** Organizations closed and removed
   before it are not seen (`data/contracts/religious_org_panel.md`, Known
   limits); removals would have to track shocks to bias b.
3. **Spatial correlation.** Shocks are regional; state clusters are
   reported and bind k4.
4. **A month above p99 is not always a disaster**, so b is the effect of a
   physical shock, diluted toward zero (as in ideas 0045 and 0046).
5. **One half of the towns.**

## Closest work (novelty, 2026-12-08)

- Bentzen (2019, *Economic Journal*): earthquakes raise stated religiosity,
  world districts; beliefs, not organizations.
- Frijters et al. (2023, *Journal for the Scientific Study of
  Religion*): US disasters, near-zero effects on importance and attendance.
- Costa et al. (2022, *JEEA*): economic downturns raised
  Pentecostal affiliation and votes in Brazil; economic, not weather
  shocks, and census affiliation, not founding.
- Komatsu (2019, USP thesis): Universal Church temples raise its
  affiliation (CNPJ data); entry as a cause, not a response.
- Not found: founding of religious organizations after weather shocks, in
  Brazil or elsewhere. Verdict: new.

URLs are in `research/papers/idea-candidates-2026-12-08d.md` ("Sources").

## Status

- 2026-12-08: proposed (worker w-ideas8). Passes R-POWER with margin (0.0325
  against the 0.0390 bar). Not post hoc. No campaign file written.

## Log

- Candidate table: `research/papers/idea-candidates-2026-12-08d.md` (C6).
