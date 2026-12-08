---
id: "0045"
title: "Does the weather vote? Extreme rain or drought in the year before a municipal election and the mayor's party keeping the town, 2008-2024"
status: dead
created: 2026-12-08
updated: 2026-12-08
datasets:
  - mayor_incumbency_panel
  - rain_exposure
  - chirps_monthly
  - municipalities
  - politics_panel
kill_criteria:
  - "Coverage (gate): fewer than 12,000 exploration-half winner rows of the 2004-2020 cohorts have the shock and a non-null party_wins_next (counted, no value read), or fewer than 2,500 of them have shock = 1. Counts only. Set 2026-12-08 by the worker w-ideas7 before any outcome was contrasted with a shock; decided by the planner under Gabriel's delegation of 2026-12-03 (extended 2026-12-05)."
  - "Power at the gate (R-POWER with margin): 2.8016 x the town-clustered SE of the planned model fitted to the placebo outcome (the incumbent party kept the mayoralty at the cohort's own election, party_held_mayor_lag, decided before the shock) is above 0.04 (0.8 x 0.05). Computed 2026-12-08 by the worker: 0.0322. Same date and delegation."
  - "Validity (gate): in that placebo fit, the shock's coefficient has p below 0.05 and an absolute value of at least 0.025 (half the smallest effect worth knowing): rain after a vote cannot change it, so towns that get shocks differ from others. The worker's script computed this fit but printed only its SE. Same date and delegation."
  - "Power at the main run: the realised MDE, 2.8016 x the town-clustered SE of the shock term on the real outcome, is above 0.05: the run is inconclusive and cannot count as a test. Same date and delegation."
  - "Against the idea (main run): the 95% interval of the shock term lies inside (-0.05, 0.05): weather in the year before the vote moves the incumbent party's chance of keeping the town by less than 5 percentage points either way. Same date and delegation."
  - "Any gate or main-run estimate, standard error or p-value is not a finite number (the library rule `finite`)."
related: ["0012", "0018", "0020", "0030", "0035", "0036"]
---

# 0045: Does the weather vote?

Worker w-ideas7, planner run of 2026-12-08 (wave 10). Candidate C1 of
`research/papers/idea-candidates-2026-12-08c.md`. Decided by the planner
under Gabriel's delegation of 2026-12-03 (extended 2026-12-05). A seed for
a third paper, "Weather shocks and local government: the ballot and the
budget", with idea 0046 and idea 0030.

## Claim

Voters judge mayors on things mayors do not control. If a town has a month
of extreme rain, or a severe drought, in the twelve months before a
municipal election, the chance that the mayor's party keeps the town
changes: down if voters blame the incumbent for the damage ("blind
retrospection", Achen and Bartels), up if the incumbent gets credit for
relief (Healy and Malhotra 2009; Cooperman 2022 for drought relief in the
Brazilian Northeast). The weather is the only exogenous shock here: it is
measured from satellites, not from a declaration a mayor can ask for.

## Not post hoc

No record contrasts a mayoral outcome with a rain or drought shock. Rain
was read against deputies' speeches, money and votes (idea 0035, dead) and
against MUNIC instruments (idea 0036, dead); the incumbent party's
re-election was read against money, not weather (idea 0012, campaign 0014
and Paper 1). The power check below reads the incumbent-keeps outcome of
elections 2004-2020 only against the NEXT election's shock (which cannot
have moved it), and printed only standard errors and the base rate (0.30,
already in Paper 1's records). The outcome of this idea, `party_wins_next`,
was not read.

## Prediction (declared before any outcome is contrasted with a shock)

- **Primary.** In the planned model, the shock term b differs from zero.
  The sign is not predicted: punishment (b < 0) and reward for relief
  (b > 0) are both live, and the literature finds both (below).
- Readings of the main run: *effect* if p < 0.05 (sign reported, two-sided);
  *against* (kill rule) if the 95% interval lies inside (-0.05, 0.05);
  anything else *undecided*.
- Reported, not tested: extreme rain and drought as separate terms; the
  Northeast (the drought-relief region of Cooperman 2022) against the rest;
  rows where the winner of e-4 was eligible to run again
  (`finalist_eligible`) apart; each election apart (2024 includes the
  May 2024 Rio Grande do Sul floods); the count of extreme months (0-3);
  competition at the election (effective number of mayoral candidates,
  candidate C6); SE clustered by state.

## Design

- **Rows.** `mayor_incumbency_panel`, the winner row of each town and
  cohort c = 2004, 2008, 2012, 2016, 2020 (the deciding round), exploration
  half only (both lists, decision 0011).
- **Outcome.** `party_wins_next`: the winner's party (followed through
  mergers and federations, `src/terrain/parties.py`) wins the mayoralty at
  e = c + 4 (elections 2008-2024).
- **Shock (treatment side, fixed now).** From `rain_monthly.parquet`
  (`rain_exposure`, CHIRPS, area-weighted per town), in the 12 months from
  October of e-1 to September of e: `ext` = at least one month above the
  town's own 99th percentile of its 1981-2010 monthly totals (the rule of
  `rain_exposure` and ideas 0035 and 0036); `dr` = the minimum of the
  12-month standardised precipitation (`spi_like` in
  `src/terrain/builds/rain_exposure.py`, normal 1981-2010) in those months
  at or below -2.0 (severe drought). **Primary treatment `anyshock` = ext
  or dr.** Both thresholds are relative to the town's own climate, so every
  town has about the same chance of a shock; the shock is not a declaration.
- **Model.** Linear probability, `party_wins_next ~ anyshock | town +
  state x election`, SE clustered by town. pyfixest `feols`.
- **Why credible.** Weather in a 12-month window, relative to the town's
  own normal, is as good as random given the town and the state-election
  cell. The placebo (validity rule) tests the one way it could fail: towns
  that get shocks already differing in the outcome before the shock.

**Design counts (exploration half, from the derived files, no outcome
contrast):** 13,341 winner rows with the placebo outcome and the shock, in
2,780 towns; 25.0% with `anyshock` (about 3,335 rows). Share with `ext` by
election 2008-2024: 0.126, 0.048, 0.186, 0.109, 0.189; with `dr`: 0.046,
0.083, 0.115, 0.153, 0.212.

## Power pre-check (R-POWER, honest-power rule of wave 10)

**(a) Smallest effect worth knowing, stated first: 5 percentage points**
on the chance the incumbent party keeps the town (a sixth of its 0.30 base
rate). Source: Masiero and Santarossa (2021, *European Journal of Political
Economy*) find that destructive earthquakes raise Italian incumbent mayors'
re-election by about 7 points (their probit marginal effect 0.070, read on
the authors' conference slides; the article's full text was not read). A
month above the 99th percentile is a weaker shock than a destructive
earthquake, so the bar sits below 7 points. Effects under 5 points would
not change how we read local accountability for climate shocks.

**(b) MDE from the exact planned model fitted to a placebo outcome on the
same rows** (same rows, fixed effects and clustering; outcome replaced by
`party_held_mayor_lag`, whether the incumbent party kept the town at the
cohort's own election, decided before the shock). Worker scripts
`power_c1.py` and `power_cluster.py` in the scratchpad
(`/tmp/claude-1000/s/084868770828/scratchpad/w7/code/`); SEs and counts
printed, no coefficient.

| Treatment | Fixed effects | MDE (town clusters) | MDE / 0.05 |
| --- | --- | --- | --- |
| **anyshock (primary)** | town + state x election | **0.0322** | **0.64** |
| anyshock | state x election | 0.0285 | 0.57 |
| anyshock, state clusters (27) | town + state x election | 0.0220 | 0.44 |
| ext alone | town + state x election | 0.0441 | 0.88 |
| dr alone | town + state x election | 0.0438 | 0.88 |
| count of extreme months (0-3) | town + state x election | 0.0378 per month | - |
| ext alone, elections 2016-2024 only | town + state x election | 0.0584 | 1.17 |

- Binding: **0.0322, margin 0.64** (at most 0.8 passes). If the real
  outcome's base rate were 0.5 rather than 0.30, its variance would be 1.19
  times larger: MDE 0.035, margin 0.70, still passing.
- This is why the primary pools rain and drought: each alone fails the
  margin (0.88). They stay as reported terms.

**R-RULES.** Every threshold is set here, before any outcome is contrasted
with a shock. The 0.30 base rate was known from Paper 1's records.

## Main threats, stated now

- **Spatially correlated weather and politics.** Shocks come in regional
  clusters; state x election effects absorb state-wide swings, and the
  state-clustered SE is reported (the placebo's was smaller than the town
  one).
- **Relief is political.** Drought declarations go more to aligned mayors
  and in election years (Cooperman 2022; Bastos and Miller 2013). That is a
  mechanism of the reward reading, not a threat to the shock's randomness:
  the treatment is physical, never the declaration.
- **Measurement.** A month above the 99th percentile is not always a
  disaster; CHIRPS is coarse (0.05 degrees). Both bias b toward zero; the
  precise-null rule reads "smaller than 5 points", not "no effect".
- **2024.** The May 2024 floods in Rio Grande do Sul fall in the 2024
  window; idea 0018 (parked) studies them at polling places in general
  elections, a different outcome. The 2024 election alone is reported.

## Closest work (novelty, searches of 2026-12-08)

- Cooperman (2022), "(Un)Natural Disasters: Electoral Cycles in Disaster
  Relief", *Comparative Political Studies* 55(7): 1158-1197 (abstract via
  Consensus,
  https://consensus.app/papers/details/w:6362f98f-7cf2-48b3-9ddf-016f6728c5ad/):
  Northeast Brazil; drought declarations rise in election years, and
  incumbents who declare in the election year win more often, whatever the
  rainfall. Declarations, one region.
- Bastos and Miller (2013), "Politics Under the Weather: Droughts, Parties
  and Electoral Outcomes", IDB working paper 455 (abstract via Consensus,
  https://consensus.app/papers/details/w:dbefd034-28ce-48ba-8ff3-652180458d84/):
  declarations favour the president's party and help incumbents running
  again.
- Bobonis, Gertler, Gonzalez-Navarro and Nichter (NBER 2017; AER 2022),
  "Vulnerability and Clientelism" (abstract via Consensus,
  https://consensus.app/papers/details/w:d14b1239-9034-4ad5-8d76-f9947581d4d2/):
  rainfall shocks and cisterns in the Northeast; less vulnerability, fewer
  votes for incumbent mayors.
- Masiero and Santarossa (2021, *EJPE*, abstract via Consensus,
  https://consensus.app/papers/details/w:6169e597-80fc-44e8-983d-48a0fbc85bad/):
  earthquakes raise Italian incumbents' re-election. Morvan et al. (2024,
  *Public Choice*, abstract via Consensus,
  https://consensus.app/papers/details/w:5d38d754-51a8-421d-b894-0d35897c7110/):
  in France, disasters lower it.
- Vieira (2025, USP dissertation, cited in idea 0020, unverified):
  declared disasters and party vote shares in the 2012-2020 municipal
  elections.
- Not found: a national Brazilian design with physical extreme rain and
  drought, all regions, five municipal elections (2008-2024), on the
  incumbent party keeping the town. **Novelty: partly new** (the question is
  known; the national physical-shock design and the 2008-2024 span are new).

## Data needed

All on main, no build: `mayor_incumbency_panel` (cohorts 2004-2020, columns
election, cd_ibge, uf, win, party_wins_next, party_held_mayor_lag,
finalist_eligible), `rain_exposure` (`rain_monthly.parquet`, not split by
half; the explore script restricts it). The 12-month shock is computed in
the explore script with `terrain.builds.rain_exposure.spi_like` and the
p99 rule. The effective number of candidates for the reported C6 line is in
`politics_panel`.

## Status

- 2026-12-08: proposed (worker w-ideas7, wave 10; decided by the planner
  under Gabriel's delegation of 2026-12-03, extended 2026-12-05). Not post
  hoc.
- 2026-12-08: exploring. Campaign 0043 (`research/campaigns/0043-weather-mayors/`)
  starts when this pull request merges.
- 2026-12-08: dead, the recommendation of campaign 0043's close-out report (`research/campaigns/0043-weather-mayors/report.md`); Gabriel accepts it by approving this pull request. The gate survived, and the main run was killed by the against-the-idea rule: the effect of a shock was -0.58 points (95% interval -2.88 to 1.71), inside the 5 points worth knowing.

## Log

- The owner pull request that adds this file and
  `research/papers/idea-candidates-2026-12-08c.md`.
