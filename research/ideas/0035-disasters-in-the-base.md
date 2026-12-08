---
id: "0035"
title: "Disasters in the base: do federal deputies speak for, send money to and win votes in their base towns after extreme rain?"
status: dead
created: 2026-12-06
updated: 2026-12-08
datasets:
  - rain_exposure
  - tse_general
  - cgu_amendments
  - camara_deputies
  - municipalities
  - camara_speeches
  - camara_speech_towns
kill_criteria:
  - "Power (R-POWER, gate g1): the minimum detectable effect at 80% power, 5% two-sided (2.8 x SE), on the yearly probability that a deputy's speech metadata names a base town, is above 25% of that probability's 2003-2010 base rate, computed as in the section 'Power pre-check' with the treatment-side factor F measured on rain_monthly (set 2026-12-06 before F was computed; decided by the planner under Gabriel's delegation of 2026-12-03 (extended 2026-12-05))."
  - "Measurement (gate g2): in the acquired 2011-2024 speech metadata, fewer than 90% of the speeches that carry a town name with a state are matched to an IBGE code by exact name and state (same source)."
related: ["0009", "0010", "0018", "0020", "0030"]
---

# 0035: Disasters in the base

Wave 6 of the planner's idea list (2026-12-05), idea B, the top pick.
Brief w-speech (2026-12-06) counted the speech base rate that wave 6
could only assume. No outcome was attached to any shock.

## Claim

Federal deputies are elected statewide but draw their votes from a few
towns, their base. When extreme rain hits a base town, a deputy who
answers to it (a) names the town in floor speeches, (b) sends it
amendment money, and (c) gains votes there at the next general election
relative to the deputy's other base towns. The parameter is how far
open-list deputies are held to account for disasters in the towns that
elect them, and whether talk or money is what pays.

## Prediction (declared before any outcome was read)

- **Attention:** in the year of a shock, the probability that the
  deputy's speech metadata names the town rises, against the same
  deputy's unshocked base towns in the same year.
- **Money:** the deputy's individual amendment reais to the town rise in
  the next budget year.
- **Votes:** the deputy's vote share in the town at the next general
  election rises if the deputy responded (Healy and Malhotra 2009: voters
  reward relief) and falls or stays flat otherwise (blind retrospection,
  Achen and Bartels 2016).
- **Against the idea:** a rise in mentions near zero at a power that
  detects 25% of the base rate. (Corrected 2026-12-08: an earlier version
  cited Kaplan, Spenkuch and Yuan (2025) for "no rise in disaster talk in
  the US Congress after disasters". Their paper does not study
  legislators' speech about disasters; see "Literature".)

## When and why this idea was formed (R-POSTHOC, R-RULES)

Not post hoc. Formed in the planner's wave 6 list (2026-12-05) from the
literature and PEC 44/2023. No record has read a deputy's speeches,
money or votes against a rain shock: ideas 0018 (flood blame, parked at
its counts check), 0020 (adaptation in mayors' platforms) and 0030 (where
towns grow after rain) use `rain_exposure` for other outcomes; ideas 0009
and 0010 read amendments and votes against mayoral races, never against
rain. Kill rules, the base rule, the outcome rules and the F rule are set
in this file before the numbers they read exist (the 2015-2024 speeches
are not yet acquired; F is not yet measured).

## Design

Rules below were set on 2026-12-06 before any number they read was
computed, except where marked.

- **Unit:** deputy x base town x year, exploration-half towns
  (`terrain.explore`, national lists).
- **Base:** towns where the deputy got at least 5% of the town's nominal
  federal-deputy votes in the election before the term (a dominance
  base, after Ames 2001). From `tse_general` (2014, 2018, 2022). Set
  before the base rate was counted.
- **Years:** 2015-2024 (terms elected 2014, 2018 and 2022; `rain_monthly`
  ends in 2024). The one redesign allowed (below) adds 2011-2014 with
  2010 bases, which needs the 2010 munzona file in `tse_general`.
- **Shock:** a month of year t above the town's own 99th percentile of
  its 1981-2010 monthly totals, the rule of `rain_exposure` applied by
  calendar year on `rain_monthly.parquet`. Drought (12-month anomaly
  below -1.5 for 6 months) as a second shock, reported apart.
- **Outcome 1 (attention):** 1 if any speech of the deputy in year t has
  the town in its Câmara keywords or summary (exact IBGE name and state;
  `towns` rules below); the count of such speeches as a second form.
- **Outcome 2 (money):** the deputy's individual amendment payments to
  the town in t+1 (`cgu_amendments`, author linked as in
  `amendments_panel`).
- **Outcome 3 (votes):** the deputy's vote share in the town at the next
  general election against the last; shock = any shock in the term.
- **Comparison:** pair fixed effects and deputy-year fixed effects: the
  same deputy's shocked against unshocked base towns in the same year.
  Standard errors clustered by deputy and by mesoregion-year.
- **Heterogeneity, declared now:** deputies running again against not;
  towns where the deputy is the top vote-getter against the rest.

## Speech data: what the Câmara publishes (probe, 2026-12-06)

`/api/v2/deputados/{id}/discursos` returns, per speech, the date, the
session phase, the speech type, `keywords` (the Câmara's own indexing)
and `sumario` (an official one-line summary), plus the transcript. A
query may span at most 4 years. There is no bulk file of speeches
(`/arquivos/discursos/...` answers 404).

Town names appear in three official forms:
- keywords, 2003-2010: `..., MUNICÍPIO, UNAÍ, MG.` (the word, the name,
  the state code);
- keywords, recent years: `Alegrete (RS)` (wave 6's 2023 sample);
- summaries: `no Município de São Miguel do Iguaçu, Estado do Paraná`,
  `no Município gaúcho de Passo Fundo`.

A name is counted only with a state (from the code, the state's name or
its adjective, e.g. *gaúcho* = RS) and matched to IBGE by exact name
after removing accents, case and hyphens (the rule of
`terrain.builds.municipalities.normalise_name`). "MUNICÍPIO" with no
state after it is mostly a subject heading (FPM, revenue sharing) and is
not counted.

## Probe counts, 2003-2010 (counts only, no shock attached)

Why these years: `rain_exposure`'s windows run from 2012-08 to 2024-07,
and this design uses 2011-2024 at most, so 2003-2010 is a pre-period
that no treated year of the design touches. National counts (the
exploration list is in the bucket, which the worker cannot read); the
design numbers below are halved for the exploration half.

- Deputies of legislatures 52 and 53: 938 (1,262 deputy-legislatures).
  1,251 (99.1%) linked to their TSE 2002 or 2006 candidacy by ballot name,
  or civil name, within the state, in memory.
- Speeches with metadata: 180,535. By year: 2003 26,550; 2004 21,121;
  2005 22,146; 2006 16,981; 2007 27,852; 2008 22,727; 2009 26,831; 2010
  16,327. 43.1 speeches per deputy-year with at least one speech (4,193
  such deputy-years).
- Speeches naming a town with a state: 13.6% (8.4% in 2003, 13.7-15.8%
  in 2005-2010). Matched to an IBGE code: 12.9% of all speeches, so 95% of
  the speeches with a town and state match. By candidate name in a
  subsample, 88.5% of town-state strings match exactly; the misses are
  spellings (Sant'Ana do Livramento, Eldorado dos Carajás) and regions
  (Baixada Fluminense).
- Matched mentions (speech x town): 27,825; 77% in the deputy's own
  state; 41% in the deputy's dominance base.
- Dominance base: 29.9 towns per deputy-term on average; 28,714 deputy x
  base-town pairs; 122,087 pair-years.
- **Base rate:** a deputy names a given base town in at least one speech
  in 4.52% of pair-years; 0.094 speeches per pair-year (variance 0.594).
- After removing pair and deputy-year means: SD 0.1646 (any mention),
  0.4255 (count). Intra-cluster correlation of that residual: 0.036
  within town-year, 0.004 within microregion-year, about 0 within
  mesoregion-year and state-year.
- For reference only (not the design): the core base (the towns that
  make up the first half of the deputy's votes) has 6.4 towns per
  deputy-term and a base rate of 15.1%.

The metadata of 2003 tag fewer towns than later years, and wave 6's 2023
sample had a town tag in 30% of speeches. If 2015-2024 tag more, the base
rate is higher and the MDE below is conservative.

## Power pre-check (R-POWER), 2026-12-06

Formulas of `src/terrain/power.py` (PR #829): MDE = 2.8 x SE
(decision 0007); SE = SD / sqrt(N s (1 - s) (1 - R²)) x sqrt(deff).

**Smallest effect worth knowing, stated first: 25% of the base rate**
(a rise from 4.52% to 5.65% in the yearly probability of naming the
town). Source: the planner's wave 6 list (2026-12-05), on economics: an
attention response smaller than a quarter of normal attention would not
change the accountability story. (An earlier version added that this is
the size at which a null would answer a US null of Kaplan, Spenkuch and
Yuan (2025); there is no such null, see "Literature". The 25% bar does not
rest on it.) No paper reports a speech effect size for disasters in a
legislator's constituency; Gagliarducci, Paserman and Patacchini (2019, NBER w25835)
report bill sponsorship, not speeches.

Inputs, all non-outcome:
- N: the design's own bases, counted from the TSE 2014, 2018 and 2022
  munzona files (in memory, scratchpad): 19,713, 17,647 and 16,633
  deputy x base-town pairs nationally (elected deputies; 38.4, 34.4 and
  32.4 base towns per deputy). Over 2015-2024 (4, 4 and 2 years) that is
  182,706 pair-years, 91,353 on the exploration half. With 2011-2014
  (2010 bases taken as the size of 2014's): 130,779. Some of these
  deputy-years will have no speech (a deputy who left office); the
  probe's base rate counts only deputy-years with a speech.
- s: the yearly shock share. `rain_exposure`'s build manifest
  (`data/manifests/build/rain_exposure.json`) counts 2,127, 1,649 and
  2,617 of 5,570 towns exposed in its three 48-month windows: a yearly
  hazard of 11.3%, 8.4% and 14.7%, mean 11.5%.
- SD: 0.1646, the 2003-2010 residual after pair and deputy-year means.
- Treated pair-years: 10,478 (2015-2024) and 15,000 (2011-2024) on the
  exploration half.
- deff: 1.07 within town-year (1 + (2.85 - 1) x 0.036; 2.85 base
  deputies per town-year), used in the table. With the shock taken as
  perfectly correlated within a larger cluster (its worst case), deff =
  1 + (m - 1) x ICC is 1.05 for microregion-year (m = 13.7, ICC 0.0042)
  and 1.00 for mesoregion- and state-year (ICC about 0).
- F = 1 / sqrt(1 - R²): R² is the share of the shock's variance that
  pair and deputy-year fixed effects absorb. A base is a cluster of
  neighbouring towns and storms are regional, so R² may be large. Wave 6
  assumed F = 3. **Measured 2026-12-07: F = 1.536** (R² 0.5761); see
  "Result of the power gate" below.

| Years | F = 1 | F = 2 | F = 3 (wave 6) | Largest F that passes |
| --- | --- | --- | --- | --- |
| 2015-2024 | 0.109 | 0.219 | 0.328 | 2.29 (R² up to 0.81) |
| 2011-2024 (the redesign) | 0.091 | 0.183 | 0.274 | 2.74 (R² up to 0.87) |

MDE as a share of the base rate, binary outcome, deff 1.07 included in
every column. Even with shocks independent across towns and years, pair
fixed effects over 2- and 4-year terms absorb part of the shock's
variance (about R² 0.38 in a simulation with independent shocks, F =
1.27, MDE 0.139). The count outcome is weaker (about 1.3 times the
binary MDE).

**Rule, set before F is known (g1):** measure R² on the 2015-2024 design
bases (treatment side only: `rain_monthly` and the TSE bases, no
speech). Pass if 0.109 x F <= 0.25. If not, the one redesign is the
longer window: pass if 0.091 x F <= 0.25. Otherwise park with the
numbers. The money and
vote outcomes get their own pre-check in the campaign's gate, from
pre-period spread.

### Result of the power gate (g1), 2026-12-07

Probe `r2_shock_fe.py` (worker w-speech; run by Gabriel on 2026-12-07
because it reads the bucket). It reads `rain_monthly.parquet` (build
38cf32cb2cceabf5) and the 2014, 2018 and 2022 base pairs only: no speech,
amendment or vote was read, and no outcome is attached to any shock.
National bases, treatment side only, as the rule above allows.

- Towns with a 1981-2010 99th percentile: 5,570.
- Yearly share of towns with a shock, 2011-2024: 0.054 (2012) to 0.222
  (2023); 0.142 over the design's pair-years.
- Pair-years 2015-2024: 182,674 (the count above: 182,706).
- R² of the shock on deputy-year fixed effects: 0.3597 (F 1.25); on pair
  and deputy-year fixed effects: **0.5761, F = 1.536**.

**MDE = 0.109 x 1.536 = 0.167 of the base rate, below 0.25: g1 passes on
2015-2024. The redesign (2011-2024) is not needed.** With the measured
shock share (0.142 instead of the manifest's 0.115) the MDE is 0.153; the
table's 0.167 is kept as the conservative figure. In levels: about 0.76
percentage points on a base rate of 4.52%, against 1.13 points worth
knowing.

## Scores

Wave 6 (2026-12-05), updated: economic question 5; reach 4; novelty 4;
data 4 (the speech metadata exist for 2003-2024 and the town tags match
IBGE at 95%); R-POWER pass (MDE 0.167 of the base rate vs 0.25; F
measured 2026-12-07); no manual labels: pass (all three
outcomes official).

## Literature

- Healy and Malhotra (2009), "Myopic voters and natural disaster
  policy", *APSR* 103(3).
- Gagliarducci, Paserman and Patacchini (2019), "Hurricanes, climate
  change policies and electoral accountability", NBER w25835.
- Kaplan, Spenkuch and Yuan (2025), "Pandering in the shadows: how
  natural disasters affect special interest politics", *AEJ: Economic
  Policy* 17(3): 441-470, doi:10.1257/pol.20230783 (working paper: CESifo
  WP 7408, 2018, "Natural disasters, moral hazard, and special interests
  in Congress"). Checked against the published abstract (RePEc/IDEAS,
  2026-12-08): disasters anywhere in the US serve as a shock that draws
  news attention away from politics; news coverage of politics and of
  individual legislators falls, and House members vote with their
  special-interest donors' positions more often. It does not measure
  legislators' speech about disasters, nor disasters in their own
  districts. Corrected 2026-12-08; the earlier entry ("no rise in disaster
  talk after disasters") was wrong. Relevance here: a disaster can also
  lower voters' attention to what their deputy does.
- Ames (2001), *The Deadlock of Democracy in Brazil*: dominance and
  concentration of deputies' vote bases.
- Achen and Bartels (2016), *Democracy for Realists*.
- PEC 44/2023 ("PEC dos Desastres"), passed by the Câmara in July 2024:
  5% of individual and bench amendments for disaster actions (Câmara
  news; web, unverified).

## What was read

Speech metadata (date, type, phase, keywords, summary) of every speech
2003-2010 by deputies of legislatures 52 and 53; TSE federal-deputy votes
by town for 2002 and 2006, and for 2014, 2018 and 2022 (only to count
base pairs: no vote change was computed); the IBGE municipality list; the
`rain_exposure` build manifest. Transcripts were dropped in memory and
never stored. No shock was attached to any speech, and no speech after
2010 was read. Everything downloaded is in the worker's scratchpad,
outside the repository; names were used in memory only.

## Data needed

- New: Câmara speech metadata 2011-2024 (an owner acquire: keywords,
  summary, date, type, phase, deputy id; no transcript), and a town-tag
  to IBGE build.
- Existing: `rain_exposure` (`rain_monthly.parquet`), `tse_general`,
  `cgu_amendments`, `camara_deputies` (the deputy id link),
  `municipalities`.
- For the redesign only: the 2010 munzona file added to `tse_general`.
- Pull request "Idea 0035: Câmara speech metadata acquire and town-tag build" adds
  `camara_speeches` (four acquires, legislatures 54-57) and `camara_speech_towns`.

## Provenance

- The question, the 25% smallest effect, the probe years and "redesign
  once, else park" are the planner's (wave 6, 2026-12-05, and brief
  w-speech, 2026-12-06), decided by the planner under Gabriel's
  delegation of 2026-12-03 (extended 2026-12-05).
- The base rule, the town-tag rules, the F rule and the counts are the
  worker's (w-speech, 2026-12-06).

## Status

- 2026-12-06: proposed. Base rate counted (4.52% of pair-years); the
  power gate waits for one treatment-side number, F.
- 2026-12-07: g1 passes (F 1.536, MDE 0.167 of the base rate vs 0.25).
  Still proposed: the campaign needs the 2011-2024 speech metadata
  (an owner acquire) before it can be drafted.
- 2026-12-07: exploring. Campaign 0036 (`research/campaigns/0036-disasters-in-the-base/`)
  starts when this pull request merges.
- 2026-12-08: dead, the recommendation of campaign 0036's close-out report (`research/campaigns/0036-disasters-in-the-base/report.md`); Gabriel accepts it by approving this pull request. The gate survived (MDE share 0.1689); the main run on the exploration half was killed by its precise-null rule: the effect on attention is -0.04668 of the base rate (95% interval -0.1974 to 0.104), with an upper bound below 0.25.

## Log

- Pull request "Idea 0035: speech base rate counted; power gate needs F":
  this file.
- Pull request "Idea 0035: power gate passes (F 1.536)": the measured F
  and the gate result.
- Pull request "Campaign 0036: disasters in the base": status
  `exploring`.
