---
id: "0034"
title: "The ban on paid shows before elections, in eight states (post hoc, replication in new states): does it cut town show spending or move it earlier?"
status: parked
created: 2026-12-06
updated: 2026-12-07
datasets:
  - mides_shows
  - mides_commitment_counts
  - tcepr_shows_panel
kill_criteria:
  - "Coverage (gate, k1): fewer than 1,500 exploration-half municipal-election town-windows in the seven fresh states (MG, SP, RS, CE, PB, PE, RJ) where the town reports commitments in all 36 months of the window (decided by the planner under Gabriel's delegation of 2026-12-03, extended 2026-12-05; set before any MiDES count was seen)."
  - "Power (gate, k2): the minimum detectable election-year January-June excess in show payments, from non-election years only, with campaign 0020's gate formula, is above 10% of the non-election-year January-June mean (same source and date)."
  - "Measure (gate, k3): in Paraná's exploration half, MiDES show payments built with this idea's rule number less than 80% or more than 125% of tcepr_shows_panel's in the same town-years 2015-2017 and 2023-2025 (same source and date)."
  - "Dating (gate, k4): among non-election-year show payments in the fresh states that name a show date, less than 70% of their reais have the show in the commitment month or the month either side, as in campaign 0020 (same source and date)."
  - "Main run: the realised minimum detectable effect of the pre-cutoff or the displacement term in municipal-election windows is above 10% of the baseline, or an estimate is not finite (same source and date)."
related: ["0019", "0027"]
---

# 0034: The ban on paid shows before elections, in eight states (post hoc): does it cut town show spending or move it earlier?

## Claim

Electoral law bars publicly paid artistic shows at inaugurations in the
three months before an election (Lei 9.504/1997, art. 75). If town halls
use shows to win votes, the ban either cuts show spending in those months
for good (a reduction) or only moves it before the cutoff (a displacement).
Campaign 0020 saw, in Paraná alone, a rise before the cutoff and a fall
after it, with a yearly total that was not higher. This idea asks the same
question in seven other states, from one national source (MiDES), with
about nine times as many town-windows, and adds general-election years,
where the ban also binds but the mayor is not on the ballot.

## Post hoc (R-POSTHOC)

- Formed after campaign 0020 (`research/campaigns/0020-show-timing/report.md`)
  and campaign 0028 (close-out PR #832, `research/campaigns/0028-show-early-rise/report.md`
  on its branch) read exploration-half results on the same question in
  Paraná. So it is post hoc: the label is "post hoc (replication in new
  states)", and its results can only become findings on the confirmation
  half.
- Paraná rows were seen. They stay out of every contrast here. They are
  used only for the measure check k3 (MiDES against `tcepr_shows_panel`,
  counts of payments per town-year, never by period or treatment).
- The seven other states (MG, SP, RS, CE, PB, PE, RJ) are fresh: no number
  from them has been read. Santa Catarina (2021-2024) enters the
  general-election arm only (one window, 2021-2023).

## Does art. 75 apply in general-election years? Yes. (Settles the placebo)

- The law's text has no sphere limit: "Nos três meses que antecederem as
  eleições, na realização de inaugurações é vedada a contratação de shows
  artísticos pagos com recursos públicos" (art. 75; parágrafo único added
  by Lei 12.034/2009). The only sphere limit in arts. 73-77 is art. 73
  §3, which confines art. 73 VI b and c (publicity, broadcasts) to "agentes
  públicos das esferas administrativas cujos cargos estejam em disputa"
  (planalto.gov.br, Lei 9.504/1997, read 2026-12-05).
- For the 2026 general election, the Goiás state attorney's technical
  note (PGE-GO, Nota Técnica 1/2026, items 83-84) reads art. 75 as applying
  "a todos os agentes públicos, de qualquer Poder ou esfera federativa",
  to federal, state or municipal money, "desde 4/7/2026 até a realização
  do pleito", and cites art. 21 of Resolução TSE 23.735/2024 for the
  sanction. TSE's own page for the 2024 calendar describes the same ban
  (tse.jus.br, "Calendário Eleitoral: Realização de Shows Artísticos",
  June 2024). The TSE resolution text itself (tse.jus.br) refused the
  fetch (HTTP 403); not read.
- So the general-election years (2006, 2010, 2014, 2018, 2022) are **not a
  placebo** for the ban: the ban binds in every even year. They are a
  second treated arm in which the ban binds, but (a) the mayor is not a
  candidate, so the cassation sanction (for the "candidato beneficiado")
  falls on others; (b) LRF art. 42 (the mayor's last eight months) does
  not bind; (c) art. 73 VI b (publicity) does not bind town halls.
- Consequence for campaign 0028: its fork f1 used 2018 and 2022 as a
  placebo "where no mayor faces a vote". The ban still bound there, so
  that fork did not test the ban's absence. Recorded here; no number is
  re-read.
- The only window without the ban is an odd year. The design compares
  each even year with its odd neighbours, separately for municipal and
  general elections; their difference removes the ban's common part and
  leaves the mayor's own vote and LRF art. 42.

## Prediction

Declared before any MiDES number was seen.

- **Municipal-election years** (2004, 2008, 2012, 2016, 2024; 2020 left
  out): more show payments in January-June than the odd neighbours
  predict (`pre`), fewer in July-September (`disp`).
- **Reduction or displacement.** If the ban only moves spending, the
  year's total (`year`) is as predicted; if it cuts spending, the total is
  lower; if shows are a campaign tool beyond the ban, higher.
- **General-election years** (2006, 2010, 2014, 2018, 2022): the ban binds,
  so `disp` is negative there too. If the pre-cutoff rise is the mayor's
  own campaign (or LRF art. 42), `pre` is smaller in general years than in
  municipal years.
- Against the idea: no `disp` drop in either arm (the ban does not bind on
  measured spending), or identical patterns in both arms with no
  pre-cutoff rise (only seasonality).

## Why economists would care

- Rules that restrict public acts in the months before a vote exist in
  many democracies (Brazil's arts. 73-78, India's Model Code of Conduct).
  Whether they cut electoral spending or only reshape its timing is a
  basic question for political budget cycles (Rogoff 1990; Drazen and
  Eslava 2010).
- Closest: Bueno (2023, American Journal of Political Science,
  doi:10.1111/ajps.12688), on the same Brazilian pre-election ban on
  credit claiming: new Minha Casa Minha Vida beneficiaries rise by about
  five, "a percentage increase of 10%", in June of local election years,
  before the ban. Ferreira (2024, UnB thesis, with Bugarin): spending
  concentrated in the election year, partly ahead of LRF and electoral
  rules. No study found of shows, of the reduction-versus-displacement
  total, or of separating the ban from the mayor's own vote with general
  years.
- Reach: TCE-MG reported R$ 940 million on shows in Minas Gerais,
  2020-2024 (press, cited in `research/ideas/0019-show-timing.md`).

## Data

- `mides_shows` (new; this PR): MiDES commitments of CE, MG, PB, PE, PR,
  RJ, RS, SC and SP, 2003-2025, whose description names a show word and
  whose value reaches R$ 5,000, classified by the single-show rule
  (`terrain.showtext`, no model). Contract `data/contracts/mides_shows.md`.
- `mides_commitment_counts` (new; this PR): every commitment counted per
  town-month (coverage).
- `tcepr_shows_panel` (built): Paraná, for the measure check only.
- Payments: as idea 0019, every show-type verdict except `not_show`, with
  element 36 or 39 where the state reports a parsed element, or
  subfunction 392; reais at least R$ 5,000. A state whose written rows have
  no parsed element in more than half the rows uses the text rule alone
  (set now). R-OFFICIAL: the official codes (element, item, subfunction,
  procedure) are used wherever MiDES carries them; the text rule is
  deterministic and was declared for idea 0015.
- Coverage years by state (Base dos Dados metadata, 2026-12-05): MG
  2014-2026, SP 2005-2021, RS 1989-2021, CE 2009-2021, PB 2003-2020, PE
  2012-2023, RJ 2002-2022, PR 2013-2025, SC 2021-2024.

## Power pre-check (R-POWER)

**(a) Smallest effect worth knowing: 10% of the baseline count.** Source:
Bueno (2023, AJPS), whose pre-ban June rise in new beneficiaries is "a
percentage increase of 10%" under the same law's credit-claiming ban. A
shift in show payments smaller than the best-documented pre-ban response
to the same rule would not change how the rule is judged. The same 10%
applies to `pre`, `disp` and the yearly total.

**(b) Minimum detectable effect, from non-outcome inputs only.** MDE = 2.8
x SE (decision 0007). Inputs: Paraná's same-design gate
(`research/explore-runs/0019/47188786522.md`): 398 town-windows, a
non-election January-June baseline of 1.845 payments and an sd of the
change of 2.941, so MDE share 0.1937 (campaign 0020's formula, MDE = 2.8 x
sqrt(0.75 s^2 / N) / mean); and its main run's realised MDE share 0.144
(`research/explore-runs/0019/47194444515.md`). The town counts are the
exploration half (about half of each state's towns; the split is
stratified by state) times the usable windows (E-1, E, E+1 inside the
state's years; 2020 left out):

| State | Exploration towns (approx.) | Municipal windows | Town-windows | General windows | Town-windows |
| --- | --- | --- | --- | --- | --- |
| MG | 426 | 2016, 2024 | 852 | 2018, 2022 | 852 |
| SP | 322 | 2008, 2012, 2016 | 966 | 2006, 2010, 2014, 2018 | 1,288 |
| RS | 248 | 2004, 2008, 2012, 2016 | 992 | 2006, 2010, 2014, 2018 | 992 |
| CE | 92 | 2012, 2016 | 184 | 2010, 2014, 2018 | 276 |
| PB | 111 | 2004, 2008, 2012, 2016 | 444 | 2006, 2010, 2014, 2018 | 444 |
| PE | 92 | 2016 | 92 | 2014, 2018, 2022 | 276 |
| RJ | 46 | 2004, 2008, 2012, 2016 | 184 | 2006, 2010, 2014, 2018 | 184 |
| SC | 147 | none | 0 | 2022 | 147 |
| **Total** | | | **3,714** | | **4,459** |

- If per-town counts and spread are like Paraná's, the MDE share scales
  with sqrt(398 / N):
  - municipal arm: 0.1937 x sqrt(398 / 3,714) = **0.063** (gate formula),
    0.144 x 0.328 = **0.047** (realised);
  - general arm: 0.1937 x sqrt(398 / 4,459) = **0.058**;
  - municipal minus general (independent arms): sqrt(0.063^2 + 0.058^2) =
    **0.086**.
- All are below 0.10, so the design **passes**, with little margin for the
  difference between arms.
- The assumption that breaks it: fewer show payments per town than in
  Paraná. With Paraná's overdispersion (s^2 / mean of 4.69), MDE share =
  2.8 x sqrt(0.75 x 4.69 / (N x mean)); for N = 3,714 it stays at or below
  0.10 only if the non-election January-June baseline is at least **0.74
  payments per town-window** (40% of Paraná's 1.845). Coverage gaps lower N
  the same way: with Paraná's baseline, N must be at least 398 x
  (0.1937 / 0.10)^2 = **1,493** covered town-windows. These are k1 and k2:
  the gate recomputes both from the real counts before any election-year
  month is compared.
- Town counts above are an assumption (state totals: MG 853, SP 645, RS
  497, CE 184, PB 223, PE 185, RJ 92, SC 295 municipalities); the gate
  counts the real exploration half and its coverage.

## Design

Decided by the planner under Gabriel's delegation of 2026-12-03 (extended
2026-12-05), except where marked; every rule set before any MiDES number.

- **Unit.** Town x month of the commitment date, exploration half only,
  the seven fresh states (SC in the general arm only). A town-window
  enters only if the town reports commitments in all 36 of its months
  (`mides_commitment_counts`); months without data are never zeros.
- **Windows.** Each election year E with its odd neighbours E-1 and E+1,
  separately for municipal (2004, 2008, 2012, 2016, 2024) and general
  (2006, 2010, 2014, 2018, 2022) elections. 2020 (vote moved to 15
  November, COVID) is left out of both arms. A town-window belongs to one
  arm; windows of the two arms share odd years (2005, 2007, ...), so the
  fits are separate and the difference uses town-clustered errors from a
  stacked fit.
- **Periods of E.** As idea 0019: `early` January-April, `bunch` May-June,
  `disp` July-September, `after` October-December; `pre` = early + bunch.
  The cutoff falls in early July in every year used (3 months before the
  first-Sunday-of-October vote).
- **Model.** Campaign 0020's: Poisson (`terrain.poisson.fepois`),
  fixed effects town x window and calendar month x window, a linear year
  trend per window, election-year x period dummies, errors clustered by
  town. Three partitions, each its own fit: total (`year`), cutoff (`pre`,
  `disp`, `after`), four periods.
- **Contrasts.** (1) Municipal arm: `pre`, `disp`, `year`. (2) General
  arm: the same. (3) Municipal minus general (stacked, every term
  interacted with the arm). (4) Within the municipal arm, re-election
  eligible minus term-limited mayors (`mayor_incumbency_panel`), as idea
  0019, reported only.
- **Heterogeneity reported, not tested:** the Northeast June festivals
  (PB, PE, CE), whose peak sits just before the cutoff.
- **Gate (counts and design only):** k1-k4 in the front matter. k2 reads
  the non-election years only. k3 reads Paraná town-year totals of
  payments only (no period, no treatment). No election-year month is
  compared with anything at the gate. Cells (N016, N022): the gate counts
  covered town-windows per state, arm and window; a state-arm with fewer
  than 30 covered town-windows is left out of the fits (set now).
- **Main run rules:** the realised MDE of `pre` and of `disp` in the
  municipal arm at most 10% of the baseline (`power_mde_share` with this
  idea's threshold 0.10, not the library's 0.25), and every estimate
  finite (`finite`).

## Campaign sketch (not filed: it needs the acquire merged and run)

- s1 (owner, outside the campaign; this PR): `mides_dry_run`, then the
  `mides_shows` and `mides_commitment_counts` acquires.
- s2 task: build `mides_shows_panel` (town-month counts, coverage flags,
  arm and window, eligibility, the split), a new build in
  `src/terrain/builds/` with tests on the real-file shape (N006).
- s3 pipeline run: the build.
- s4 task: gate script `explore/0034_showban_gate.py`.
- s5 explore run: the gate (k1-k4).
- s6 task: main script `explore/0034_showban_main.py`.
- s7 explore run: main (rules above).
- Forks (envelope): at s7 only, one spec fork: windows E-2, E-1, E in
  place of E-1, E, E+1 (campaign 0020's f3), inherited rules. No sample
  forks (`min_clusters` is unconfirmed).
- Budget: 4 tasks (2 plan + 2 fork), 1 pipeline run, 3 explore runs, 12
  model jobs. `self_repair: true` for s3 (N007: the build is one step;
  the acquires are already split).

## Rival explanations

- **Other even-year events**: every election year is even, and so are
  the World Cups (general-election years, June-July) and the Olympics
  (municipal years). Each arm's odd neighbours remove what is common to
  even years; the World Cup sits in the general arm only, so it can bias
  the municipal-minus-general contrast near the cutoff. The four-period
  split reports June-July inside `bunch` and `disp`.
- **LRF art. 42** binds only in municipal years, from 1 May; it is part of
  what the municipal-minus-general contrast measures, not separated from
  the mayor's own vote.
- **Scope of art. 75**: inaugurations only; festival shows stay legal, so
  the ban may bind on a small part of show spending.
- **Measure:** the text rule was written on Paraná's descriptions;
  descriptions differ by state. k3 checks it on Paraná's MiDES copy; the
  gate's notes give verdict and element-parsing counts per state.
- **Coverage:** MiDES's state sources start and stop in different years;
  the coverage rule keeps only fully reported windows.

## Data needed

- `mides_shows`, `mides_commitment_counts` (catalog entries in this PR;
  acquires not run). Dry run first: `pipeline/acquire/mides_dry_run.py`.
- `tcepr_shows_panel`, `mayor_incumbency_panel` (built).

## Provenance

- Question, MiDES source, the 8 states, the 10% smallest effect from Bueno
  (2023) and the power sketch: the planner's idea list
  (`_local/planner/ideas.md`, wave 6, idea A, 2026-12-05) and brief
  w-showban (2026-12-05).
- Verified here (w-showban, 2026-12-06): the Bueno quote (paper PDF); art.
  75's text and art. 73 §3 (planalto.gov.br); PGE-GO Nota Técnica 1/2026
  items 83-84; MiDES columns, types, row count and coverage (Base dos Dados
  GraphQL API).
- Changed from the planner's sketch, by the designer: the general-election
  years are a second treated arm, not a placebo (art. 75 binds there);
  Santa Catarina added to the general arm; the WHERE clause is the rule's
  show words and the value floor only (elements and subfunctions are names
  in some states, so filtering on codes in BigQuery would drop them); a
  separate coverage acquire. Kill rules k1-k4 and the main-run thresholds:
  decided by the planner under Gabriel's delegation of 2026-12-03
  (extended 2026-12-05).
- What was seen before this design: campaign 0020's and 0028's reports
  and run records (Paraná, exploration half). No MiDES row, count or sum.

## Status

- 2026-12-06: proposed. The acquire PR (this file) comes first; the
  campaign is filed after the acquires have run.
- 2026-12-06: exploring. Campaign 0034 (`research/campaigns/0034-show-ban-eight-states/`)
  activated by the planner in campaign 0032's slot.
- 2026-12-07: parked, the recommendation of campaign 0034's close-out report (`research/campaigns/0034-show-ban-eight-states/report.md`); Gabriel accepts it by approving this pull request. The gate stopped on power (municipal minimum detectable effect 0.1314 of the baseline against 0.1, 3127 town-windows), so the claim was never tested.

## Log

- Owner PR "MiDES show acquire, BigQuery dry run and idea 0034": this file.
