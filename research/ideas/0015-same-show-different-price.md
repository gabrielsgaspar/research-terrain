---
id: "0015"
title: "Same show, different price: active and passive waste in municipal hiring of artists"
status: dead
created: 2026-12-03
updated: 2026-12-03
datasets:
  - tcepr_shows
  - mayor_incumbency_panel
  - cgu_amendments
  - ibge_population_annual
  - municipalities
kill_criteria:
  - "Measurement: artist, date and fee are present for less than 80% of exploration-half show reais (stated by Gabriel in the planner prompt, 2026-12-03)."
  - "Scale: fewer than 100 artists have at least 5 public shows within 12 months (stated by Gabriel in the planner prompt, 2026-12-03)."
  - "Geography: municipalities matched to an IBGE code hold less than 95% of show reais (stated by Gabriel in the planner prompt, 2026-12-03)."
  - "Power: the design, computed from counts only, cannot detect a 10% election-year premium (stated by Gabriel in the planner prompt, 2026-12-03)."
related: ["0009", "0011"]
---

# 0015: Same show, different price: active and passive waste in municipal hiring of artists

## Claim

When two town halls hire the same artist in the same month, they buy the
same service: one show by one artist on one night. So any gap between the
fees they pay is overpayment by one of them. These gaps measure waste in
public procurement cleanly. The drivers declared below tell whether that
waste is active (rents for officials or their allies) or passive
(buyers who cannot bargain).

## Why economists would care

- **A clean measure of price dispersion in public procurement.** Studies of
  overpayment struggle because governments buy goods that differ in
  quality, quantity and terms. Bandiera, Prat and Valletti (2009, AER) used
  generic goods bought by Italian public bodies; Best, Hjort and Szakonyi
  (2023, AER) used identical items in Russian procurement. A show by a
  named artist in a given month is about as identical as a public purchase
  gets, and it is bought without a tender (inexigibilidade, Lei
  14.133/2021, art. 74, II), so the price is set by the buyer and the
  seller alone.
- **Active versus passive waste.** Bandiera, Prat and Valletti split waste
  into active waste, which benefits the official who decides, and passive
  waste, which benefits nobody (lack of skill or effort). The drivers below
  each point to one kind: election incentives, unmonitored money and
  middlemen to active waste, and buyer capacity to passive waste.
- **Political cycles and monitoring.** Ferraz and Finan (2011, AER) showed
  that Brazilian mayors who can run again steal less than term-limited
  ones. Shows are also a campaign tool. The same comparison, eligible
  against term-limited mayors, shows whether election incentives raise or
  lower what town halls pay. Federal Pix transfers (transferências
  especiais) arrive with no agreed object and little local scrutiny
  (ideas 0009-0013), so they test whether unmonitored money is spent less
  carefully.
- **Policy.** Paraná's municipalities spent about R$ 1.2 billion on shows in
  2021 to mid-2026 (TCE-PR, as reported in the press), and TCE-MG and
  TCE-PR have opened audits on fees. A within-artist measure gives the
  audit courts a benchmark for a fair price.

## When and why this idea was formed

Formed on 2026-12-03 from Gabriel's planner prompt. The source (TCE-PR's
yearly open-data files of municipal commitments) was profiled on 2026-12-03
with counts only, on 16 of 399 Paraná municipalities in 2024: the share
of show reais with an artist name, a date and a procurement link, and the
share of creditors that are firms. No fee was compared across buyers and
no outcome was read. Everything below is declared before any fee
difference is computed.

## Prediction

The outcome is the log fee of one show (`ln vlEmpenho`), compared within
artist x month (pyfixest `feols`, artist x month fixed effects, errors
clustered by buyer municipality). Seven declared drivers, Holm-adjusted
together; everything else is descriptive.

1. **D1 Election incentive (active waste).** Re-election-eligible mayor
   x pre-election window. The window is 1 January to 30 June of a
   municipal election year (2016, 2020, 2024). It ends where electoral law
   starts to bar publicly paid shows at inaugurations, three months before
   the vote (Lei 9.504/1997, art. 75). Municipal elections are on the same
   day across Brazil, so an election-year dummy alone is absorbed by the
   artist x month effects. The driver is identified from eligible and
   term-limited mayors hiring the same artist in the same month.
   Hypothesis: **positive** (shows are a campaign tool; a mayor who can
   run again pays more to get the artist in time).
2. **D2 Term limit (active waste).** Term-limited mayor (all months).
   Hypothesis: **positive** (no re-election incentive, more rents:
   Ferraz and Finan 2011).
3. **D3 Pix money (active waste).** Pix reais the municipality received in
   the calendar year before the commitment, per inhabitant
   (`ln(1 + reais per inhabitant)`), from `cgu_amendments` for every
   Paraná town, zero where it received none (not only towns in
   `amendments_panel`'s rows). Pix began in 2020, so D3 is zero for all
   commitments before 2021. Hypothesis: **positive** (unmonitored money is
   spent less carefully).
4. **D4 Population (passive waste).** `ln` population of the buyer.
   Hypothesis: **negative** (larger towns have more capable buyers and
   more bargaining power).
5. **D5 Revenue per inhabitant (passive waste).** `ln` of the buyer's
   current revenue per inhabitant in the year. Hypothesis: **negative**
   for capacity. A positive sign would instead fit a richer town's higher
   willingness to pay; the report says which.
6. **D6 No-bid contract.** The commitment is linked to an inexigibilidade
   procedure (against dispensa, pregão or no link). Hypothesis:
   **positive**.
7. **D7 Middleman.** The creditor was paid for at least two distinct
   artists in the commitment's year, across all Paraná municipalities
   (an empresário or agency, not the artist's own firm). Computed in
   memory by the acquire; no creditor key is stored (planner decision,
   2026-12-03). Hypothesis: **positive** (an intermediary's markup).

Against the idea as a whole: the kill criteria above (measurement, scale,
geography, power). A design that survives them but finds no driver after
Holm is a valid result: dispersion is then not explained by these
channels, and the report says how large the within-artist dispersion
is (a count-free design number, not an outcome test).

## Declared before any data

- **"Show reais" in the measurement rule (Gabriel, 'single', 2026-12-03).**
  Single-show attempts: the numerator is the reais of `one_show`
  commitments (artist, commitment date and fee all present); the
  denominator is the reais of `one_show`, `no_artist`, `multi_artist` and
  `no_show_item` commitments. Bundles and multi-show commitments are left
  out of both. The gate also writes the bundle share of reais as a
  declared descriptive field, which no rule reads.
- **Identifiers (Gabriel, 'yes', 2026-12-03).** TCE-PR data holding CPFs
  may be processed in memory only; nothing personal is written
  (`data/contracts/tcepr_shows.md`).
- **Pricing date and cell (the planner's reading of Gabriel's k1,
  2026-12-03).** The fee is set when the town commits the money, so the
  commitment date (`dtEmpenho`) is the pricing date, and a show's artist x
  month cell uses the commitment month. The show date, when the text gives
  one, is kept as a second field. Sensitivity check: the main run again on
  rows with a show date in the text, cells by show month.
- **COVID.** Shows stopped for most of 2020 and 2021. Commitments from
  March 2020 to December 2021 are left out of the main run. The 2020
  pre-election window is then January to February 2020 only, and it is
  reported apart. Sensitivity check: the main run without the 2020
  election (2016 and 2024 only).
- **Mayor eligibility** comes from `mayor_incumbency_panel`
  (`finalist_eligible` of the winner of the election that started the
  term: 2012 for 2013-2016, 2016 for 2017-2020, 2020 for 2021-2024).
  2025 (term from 2024) has no eligibility in that panel and is used for
  D3-D7 only.
- **One show.** A commitment is one show only if: one artist is named; no
  infrastructure, transport, lodging or food words; no count of more than
  one show; and a show item (element 3.3.90.39, item 23, 05 or 99, or
  subfunction 392) or an inexigibilidade link. The rule is fixed in
  `data/contracts/tcepr_shows.md` before any fee is read. Commitments
  that say the fee includes the artist's transport or lodging are kept
  and flagged; sensitivity check: drop them.
- **Value floor.** R$ 5,000 per commitment (below it, small local acts and
  partial payments dominate). TCE-PR's own panel uses R$ 20,000; the main
  run uses R$ 5,000 and reports the R$ 20,000 version as a check.
- **Artist key (planner decision, 2026-12-03).** Artists are compared by
  `artist_key`, built by the panel build from the acquire's artist text
  with one rule applied to every year and town: accents, case and spacing
  folded; leading articles and "e banda"-type tails dropped; and a key
  whose first words are another key of at least two words merged into the
  shortest such key. The rule and its counts before and after are in
  `data/contracts/tcepr_shows_panel.md`. It was fixed from counts of the
  2024 keys only (604 keys; 100 word-prefix pairs), with no fee read.
- **Sample.** Exploration-half municipalities only, as buyers. Paraná is
  outside the Legal Amazon, so its exploration half is in the non-Amazon
  list of decision 0011 (all 399 Paraná municipalities are in that split);
  scripts call `exploration_municipalities(store, national=True)`. An
  artist x month cell needs at least two buyers.
- **Missing eligibility.** `mayor_incumbency_panel` has no row for a town
  whose mayoral election had one candidate; such towns have no D1 and D2
  value and are counted, not imputed.

## Design

Unit: one commitment (empenho) that pays one show. Buyer: the municipality
(`cdIBGE`), all its entities. Years: commitments of 2013 to 2025 (three
municipal elections: 2016, 2020, 2024). Paraná only (399 municipalities);
Minas Gerais is a possible later extension (TCE-MG's open-data portal was
unreachable on 2026-12-03).

Within artist x month, every buyer faces the same seller and the same
season, so differences in quality and demand timing are held fixed. What
is left is who buys and how. The drivers are measured before the
commitment or do not depend on the fee (mayor eligibility, last year's
Pix money, population, revenue, the procedure, the creditor's other
clients).

Power, from counts only (no fee read), declared here before the gate:

- **Cells.** Artist key x commitment month, over `one_show` commitments of
  exploration-half buyers with a known eligibility, not fully reversed,
  outside the COVID months. In cell c, n_E buyers have an eligible mayor
  and n_T a term-limited one (n = n_E + n_T).
- **Information.** S = sum over cells of n_E x n_T / n: the precision of a
  binary regressor with cell fixed effects. S_pre sums the cells in the
  pre-election window, S_out the other cells (D1 is a difference of the
  two contrasts).
- **Minimum detectable effect.** MDE = 3.53 x sigma x sqrt(1/S_pre +
  1/S_out), where 3.53 = 2.69 (two-sided, alpha 0.05/7, the strictest
  Holm step over the seven drivers) + 0.84 (80% power). With S_pre or
  S_out zero, MDE is written as 99.
- **sigma**, the standard deviation of log fees within artist x month:
  1.283, the standard deviation of log unit prices after controlling for
  the good and the month of purchase in Russian public procurement (Best,
  Hjort and Szakonyi, October 2019 working paper, section 4.3: "After
  controlling for the good being purchased and the month of the purchase,
  the standard deviation of log unit prices is 1.283"; the AER 2023
  version was not checked). Bandiera, Prat and Valletti (2008 working
  paper) give only unconditional spreads in levels ("for all goods the
  standard deviation is at least half the mean"). The gate also reports
  MDE at sigma 0.3, 0.5 and 0.7. Caveat: one artist's shows in one month
  are probably more alike than Russian items within a good and month, so
  the spread of log fees is probably smaller than 1.283 and the rule
  strict; the cited value is kept because thresholds come from the
  literature, and a cheap kill at the gate is what Gabriel asked for
  (planner's decision, 2026-12-03).
- **Rule (Gabriel's, 2026-12-03).** The gate dies if MDE at sigma 1.283 is
  above ln 1.10 (a 10% election-year premium).
- **Optimistic.** The formula ignores clustering by buyer: errors are
  clustered by municipality in the main run, so its real precision is
  lower. The rule can pass a design that the main run then finds
  underpowered.
- **Main run (the planner's extension of Gabriel's power rule,
  2026-12-03).** The main run dies if the realised MDE of D1, 3.53 x its
  buyer-clustered standard error, is above ln 1.10: the same threshold,
  applied to the realised standard error. It reads no estimate.

## Literature

- Bandiera, Prat and Valletti (2009), "Active and Passive Waste in
  Government Spending: Evidence from a Policy Experiment", AER 99(4).
- Best, Hjort and Szakonyi (2023), "Individuals and Organizations as
  Sources of State Effectiveness", AER 113(8): price variation for
  identical items across public buyers. Closest paper (web, unverified).
- Ferraz and Finan (2011), "Electoral Accountability and Corruption:
  Evidence from the Audits of Local Governments", AER 101(4).
- TCE-MG, "Shows artísticos municipais" panel and audit report (2026);
  TCE-PR, "Painel de Gastos com Eventos Municipais" (2026); De Olho nos
  Ruralistas, "Farras" dossier (2026): descriptive, no within-artist
  comparison (web, unverified).
- Ideas 0009-0013 on Pix money in this repository.

## Data needed

- `tcepr_shows` (new): TCE-PR yearly open-data files, 2013-2025, commitments
  for services with their procedure link and liquidation dates, and
  municipal current revenue. Not yet in the catalog.
- `mayor_incumbency_panel` (in the bucket): mayor eligibility.
- `cgu_amendments` (in the bucket): Pix reais per municipality and year.
- `ibge_population_annual`, `municipalities` (in the bucket).

## Status

- 2026-12-03: proposed (Gabriel's planner prompt, 2026-12-03).
- 2026-12-03: exploring. Campaign 0018 (`research/campaigns/0018-same-show-different-price/`)
  starts when this pull request merges.
- 2026-12-03: dead, the recommendation of campaign 0018's close-out report (`research/campaigns/0018-same-show-different-price/report.md`); Gabriel accepts it by approving this pull request. The gate run met three of four kill rules on the exploration half: one-show reais were 69.1% of single-show attempts, 50 artists had 5 shows in 12 months, and the minimum detectable effect was 3.66 ln points against 0.09531.

## Variants tried

None: no fork was declared (campaign 0018).

## Log

- Step 1 source report: TCE-PR chosen over the TCE-MG panel and MiDES
  (planner decision, 2026-12-03).
- 2026-12-03: Gabriel's answers, through the planner: identifiers 'yes';
  the measurement rule reads 'single'.
