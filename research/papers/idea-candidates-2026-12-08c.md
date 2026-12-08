# Idea candidates, wave 10, 2026-12-08: a third paper from data outside the deputies and Pix cluster

Worker w-ideas7, planner run of 2026-12-08 (decided by the planner under
Gabriel's delegation of 2026-12-03, extended 2026-12-05). The task: 6-10
candidates for a third paper that is not about federal deputies' money,
using data on main, preferring an exogenous shock or rule and many units,
each with an honest-power MDE (the exact planned model fitted to a
pre-period or placebo outcome on the same units, 2.8 x SE) and a margin
MDE / smallest effect of at most 0.8. Two pass, are not post hoc and look
new for Brazil: they became ideas 0045 and 0046.

## The third paper these seed

**Weather shocks and local government: the ballot and the budget.** Extreme
rain and drought, measured from satellites relative to each town's own
1981-2010 climate, hit about 11-25% of towns in any year. They are the one
large exogenous shock on main that reaches all 5,570 towns in every year.
The paper asks what local democracy does with them: do voters punish or
reward the mayor's party (0045), and does the town budget respond (0046)?
Idea 0030 (where cities grow after floods, exploring) is its land-use
chapter; ideas 0036 (MUNIC instruments, a precise null) and 0035 (deputies'
attention, a precise null) are recorded nulls it can cite as context.

## What was read, and what was not

- Records: `data/catalog.yaml` and the build manifests, every idea's title
  and status, `research/papers/idea-screen-2026-12-07.md`, the candidate
  files of 2026-12-07, 2026-12-08 and 2026-12-08b, the last 15 lessons,
  `research/agent-notes.md`, idea 0020's file, and a search of
  `research/explore-runs/` and `explore/` for rain, drought and the
  spending functions used here (no record contrasts a mayoral outcome or
  town spending with rain or drought).
- Bucket, exploration half only (derived files): `rain_exposure`
  (`rain_monthly.parquet`, treatment side, not split by half),
  `mayor_incumbency_panel` cohorts 2004-2020 (columns election, cd_ibge,
  uf, win, party_held_mayor_lag; **`party_wins_next` was not read**),
  `politics_panel` 2004-2016 (mayoral candidates and their effective
  number, as a placebo), `function_spending_panel` 2013-2018 only, and
  `mides_shows_panel` town-months up to 2018. Only SEs, counts, shares of
  treated units and pre-period means were printed; no coefficient of any
  fit. Nothing sealed, nothing of the confirmation half.
- Scripts (outside the repository):
  `/tmp/claude-1000/s/084868770828/scratchpad/w7/code/` (`shocks.py`,
  `power_c1.py`, `power_c2.py`, `power_c3.py`, `power_cluster.py`). Every
  number below is copied from their output.
- How each placebo avoids the test window: C1 fits the incumbent-keeps
  outcome of the cohort's own election (decided before the shock) against
  the next election's shock; C2 and C3 fit pre-period years (2013-2018)
  against the shocks of t+3 and t+2, which cannot have moved them.

## Shocks (treatment side, exploration half, 2,783 towns)

`ext` = a month above the town's own 1981-2010 99th percentile (the rule of
`rain_exposure`); `dr` = the minimum 12-month standardised precipitation
(`spi_like`, normal 1981-2010) at or below -2.0.

| Window | 2008 | 2012 | 2016 | 2020 | 2024 |
| --- | --- | --- | --- | --- | --- |
| Oct(e-1) to Sep(e), winner rows: `ext` share | 0.126 | 0.048 | 0.186 | 0.109 | 0.189 |
| Same rows: `dr` share | 0.046 | 0.083 | 0.115 | 0.153 | 0.212 |

Calendar-year `ext` share, all towns, 2013-2024: 0.108 to 0.222 a year
(2019-2024: 2,306 shocked town-years of 16,698). At -1.5 instead of -2.0,
drought would mark 22-38% of rows, too common to call a shock.

## Table

MDE = 2.8016 x SE (80% power, 5% two-sided; decision 0007). Margin = MDE /
smallest effect worth knowing; it must be at most 0.8.

| # | Claim | Design | Main threat | Smallest effect worth knowing (source) | Honest-power MDE (exact model, placebo, same units) | Margin | Post hoc | Novelty (closest) | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C1 | Extreme rain or drought in the 12 months before a municipal election changes the chance the mayor's party keeps the town | Winner rows of cohorts 2004-2020 (13,341 rows, 2,780 towns), outcome `party_wins_next` at 2008-2024; `anyshock` = ext or dr (25%); town + state x election FE; town clusters | Relief is political (declarations go to allies, Cooperman 2022): a mechanism, not a threat to the physical shock; spatial correlation (state-cluster SE reported) | 5 pp, below the 7 pp earthquake effect on Italian incumbents (Masiero and Santarossa 2021); a sixth of the 0.30 base rate | Placebo outcome `party_held_mayor_lag`: 0.0322 (state clusters 0.0220; no town FE 0.0285); ext alone 0.0441, dr alone 0.0438 | **0.64** (0.70 if the real outcome's base rate were 0.5) | No | Partly new: Cooperman (2022, *CPS*) and Bastos and Miller (2013, IDB): drought declarations, Northeast; Bobonis et al. (2022, *AER*); none national with physical rain and drought, 2008-2024 | **Idea 0045** |
| C2 | Extreme rain raises town spending on public safety (civil defence), urban works, housing, sanitation and transport in the shock year | Town-years 2019-2024, ln(1 + R$ per inhabitant on functions 06, 15, 16, 17, 26); ext_t and ext_{t-1}; town + state x year FE | A p99 month is often no disaster (bias to zero); reporting gaps after a disaster | 10% of these functions' spending (judgement: about R$ 38 per inhabitant on a mean of R$ 380; no Brazilian estimate found) | 2013-2018 rows, shocks of t+3 and t+2: 0.0554 (town), **0.0679 (state, binding)**; cumulative 0.0931 | **0.71** (cumulative 0.98, so reported only) | No | New for Brazil: Italy (Lodi et al. 2023; Bellocchi et al. 2025), US (Miao et al. 2022); Brazil descriptive only (Tonetto et al. 2025; Marchezini et al. 2020) | **Idea 0046** |
| C3 | Drought cancels São João shows (state prosecutors ask towns in emergency to cancel paid festivals) | MiDES show payments May-July, town-years with all three months reported; dr (Oct-Sep); town + state x year FE | Only CE and PB (and PE, no rows) of the measured states are semi-arid; few treated years; the recommendation is not on main | 25% of payments (judgement: a binding recommendation should cut many shows) | Years up to 2018, shock of t+3: semi-arid states 0.192 (2,655 rows, 203 towns, 1.8% treated); all measured states 0.061 (14,084 rows, 1,445 towns) | 0.77 in the semi-arid states, on 48 treated town-years | No (shows read in campaigns 0028 and 0034, not by drought) | Not found | Not filed: the margin rests on 48 treated town-years in 203 towns, and campaign 0034 showed that show counts have heavier tails than a pre-period suggests (realised MDE above the forecast) |
| C4 | Homicide surges (the 2016-2017 gang war) bring police and military candidates onto town councils | Town x election 2008-2024, share of council candidates with a police or military occupation (`tse_candidates`), homicide change (`politics_panel`) | Homicide trends are not exogenous | - | Not computed (dropped on novelty and design) | - | No | Done or close: Novaes (2023, *APSR*, law-and-order councillors raise homicides); Geliski et al. (2025, *BPSR*); Lima (2019, USP, Rio shootings and tough-on-crime votes) | Not filed |
| C5 | More FPM formula money (population brackets, Decreto-Lei 1.881/1981) builds local health supply (CNES establishments, SAMU) | RD at the 17 bracket thresholds, pooled years 2005-2024, `samu_panel` counts | Population sorting at brackets (known in the FPM literature; not re-read) | - | Not computed. Wave 9 fitted the same bracket design to re-election: MDE 0.130-0.168 against 0.052 (`idea-candidates-2026-12-08b.md`, C5) | - | No | Known design: Litschig and Morrison (2013, *AEJ: Applied*), Brollo et al. (2013, *AER*) | Not filed: low novelty, and the bracket design was weak at the town counts we have |
| C6 | Extreme rain or drought before an election brings more mayoral candidates (challenger entry) | C1's rows and model; outcomes: number of mayoral candidates, their effective number (ENC) | As C1 | No source for a size worth knowing | Placebo (the cohort's own election, before the shock), 2004-2016 cohorts: 0.0707 candidates (mean 2.79), ENC 0.0363 (mean 2.20) | - (no anchored bar) | No | Not found | Kept as a reported line of idea 0045 |
| C7 | Mayors rebuild more after rain in a municipal election year (relief buys votes; Healy and Malhotra 2009, Cooperman 2022) | C2's model plus ext_t x election year | As C2 | 10% (as C2) | 0.154 (2013-2018 rows, one election year in six; the test window has two in six, roughly 0.11) | 1.62 | No | Partly explored (Cooperman 2022, declarations) | Fails R-POWER; a reported line of idea 0046 |
| C8 | Federal disaster declarations (S2ID) open the door to non-competitive procurement (dispensa by emergency), more in election years; rain as the instrument for a declaration | Town-month, MiDES commitments by procurement mode; S2ID declarations | Declarations are political (that is the point; rain instruments them) | - | Not computed: needs two acquisitions (S2ID declarations from the federal civil-defence atlas, and a MiDES count by procurement mode, a BigQuery aggregate the planner must dry-run) | - | No | Partly new (Cooperman 2022 on declarations; no procurement link found) | Not filed: data first. The first stage for C2 and the natural next chapter of the paper |

## Why C1 and C2

- **Exogenous shock, all towns.** Both use the physical shock relative to
  each town's own climate, so the treated share is about the same
  everywhere, and both use 2,780 exploration towns over five elections
  (C1) or six years (C2). Neither needs a build: every input is a derived
  file on main.
- **Honest power with margin.** Each MDE comes from the exact planned model
  (rows, fixed effects, clustering) fitted to an outcome the shock cannot
  have moved, on the same units; the larger of the town- and
  state-clustered SEs binds. C1's margin is 0.64, C2's 0.71.
- **Not post hoc.** No record contrasts a mayoral outcome or town spending
  with rain or drought; the outcomes of their test windows were not read.
- **A paper, not two loose ideas.** Ballot (0045) and budget (0046) answer
  the two halves of the accountability question: are mayors judged for
  weather, and do they respond to it? A precise null in both is itself a
  result worth a section: Brazilian local democracy absorbs climate shocks
  without punishing, rewarding or rebuilding.
- **What they cannot say.** The physical shock is not always a disaster, so
  both estimate the effect of a shock, diluted. C8 (declarations) is the
  first stage that would turn them into effects of a disaster; it needs
  data first.

## What failed, in one line each

C3 (drought and festivals) passes only on 48 treated town-years; C4
(homicides and police candidates) and C5 (FPM brackets and health supply)
are done or weak by design; C6 has no anchored size and stays a line of
0045; C7 fails by 1.6x; C8 needs two acquisitions first.

## Sources

- Cooperman (2022), "(Un)Natural Disasters: Electoral Cycles in Disaster
  Relief", *Comparative Political Studies* 55(7): 1158-1197 (abstract):
  https://consensus.app/papers/details/w:6362f98f-7cf2-48b3-9ddf-016f6728c5ad/
- Bastos and Miller (2013), "Politics Under the Weather: Droughts, Parties
  and Electoral Outcomes", IDB working paper 455 (abstract):
  https://consensus.app/papers/details/w:dbefd034-28ce-48ba-8ff3-652180458d84/
- Bobonis, Gertler, Gonzalez-Navarro and Nichter, "Vulnerability and
  Clientelism" (NBER 2017; *AER* 2022) (abstract):
  https://consensus.app/papers/details/w:d14b1239-9034-4ad5-8d76-f9947581d4d2/
- Masiero and Santarossa, "Natural disasters and electoral outcomes",
  *European Journal of Political Economy* (abstract; the 0.070 marginal
  effect from the authors' conference slides,
  https://aisberg.unibg.it/bitstream/10446/151130/1/presentazione_SIEP_2019.pdf):
  https://consensus.app/papers/details/w:6169e597-80fc-44e8-983d-48a0fbc85bad/
- Morvan et al. (2024), "Natural disasters and voter gratitude", *Public
  Choice* (abstract):
  https://consensus.app/papers/details/w:5d38d754-51a8-421d-b894-0d35897c7110/
- Lodi et al. (2023), *Journal of Environmental Management* (abstract):
  https://consensus.app/papers/details/w:6af098cf-045a-464f-af80-da90ca85cad8/
- Bellocchi et al., "Floods, Public Budgets and Fiscal Resilience" (FEEM
  2025.32, https://ideas.repec.org/p/fem/femwpa/2025.32.html; abstract):
  https://consensus.app/papers/details/w:1e5216d8-d46c-4cfe-95fc-a9acdad04f52/
- Miao et al. (2022), *Economics of Disasters and Climate Change*
  (abstract):
  https://consensus.app/papers/details/w:31f7c690-d031-4dca-bf0e-e142947ddecf/
- Capuno et al. (2024), *Journal of Economic Behavior & Organization*
  (abstract):
  https://consensus.app/papers/details/w:81260121-1a71-4e22-81db-2aae9dc7478d/
- Tonetto et al. (2025), *Sustainability* (abstract):
  https://consensus.app/papers/details/w:197c7c56-1deb-47b0-a7b2-7771a40d6084/
- Marchezini et al. (2020), *Sustainability in Debate* (abstract):
  https://consensus.app/papers/details/w:cbce141e-7a64-4020-b4ee-43db07e1adb1/
- Novaes (2023), "The Violence of Law-and-Order Politics", *APSR*
  (abstract):
  https://consensus.app/papers/details/w:8e118c27-ad75-4577-979b-ac2dc0d7817f/
- Geliski et al. (2025), *Brazilian Political Science Review* (abstract):
  https://consensus.app/papers/details/w:e82b5be2-bcc3-4316-97e6-ce7ef73385c3/
- Lima (2019), "Rally round the gun?", USP dissertation (abstract):
  https://consensus.app/papers/details/w:53d3b193-2d71-42c8-b8df-ffe804088f2a/
- Healy and Malhotra (2009), *APSR*; Litschig and Morrison (2013), *AEJ:
  Applied*; Brollo, Nannicini, Perotti and Tabellini (2013), *AER* (known;
  not re-read in this wave).
