# landowner_mayor_panel

Mayoral races with a finalist who holds rural land or cattle, and the rural land tax (ITR) the
municipality received after them. One row per two-finalist mayoral race of 2008, 2012, 2016,
2020 and 2024. Idea 0017, campaign 0019; decisions 0003, 0011 and 0017. Built by
`src/terrain/builds/landowner_mayor_panel.py`; the ITR rules are in `src/terrain/itr.py`. All
rules were fixed before any ITR value was read (decided by the planner under Gabriel's
delegation of 2026-12-03).

## Inputs

- `tse_results` (build): `candidate_votes_<e>.parquet` and `turnout_<e>.parquet` of each
  election.
- `tse_candidates` (build): the incumbency panel's columns (CPF and título in memory only, as
  that build's code reads them; never used here).
- `candidate_rural_assets` (build): `rural_assets.parquet` (`n_items`, `rural`,
  `cms_ruralist` by candidacy).
- `mayor_incumbency_panel` (build): the derived `panel_<e>.parquet` (`cd_ibge`, `party`) of
  2008 to 2020 and the race counts in its manifest notes, for the checks only.
- `municipalities` (build): `cd_ibge`, `uf`, `name_ibge`, `name_tse`.
- `ibge_population_annual` (acquire): the population of year e.
- `ibge_farm_area_2017` (acquire): `censo_agro_2017_area.json`
  (`data/contracts/ibge_farm_area_2017.md`).
- `tesouro_transfers_2007` to `tesouro_transfers_2026` (acquire): every CSV file
  (`data/contracts/tesouro_transfers.md`).
- The two exploration lists (`data/derived/split/`).

## Output and split

`panel_<e>.parquet`, sorted by `cd_ibge`. Rows of exploration-half municipalities (either list)
go to `data/derived/landowner_mayor_panel/<hash>/`; every other row goes only to
`sealed/outcomes/landowner_mayor_panel/<hash>/`, which the build creates in and never reads.
`<hash>` is `content_hash` of the sorted input SHA-256s, the two lists' SHA-256s, the elections
and ITR years, and the code of this build, `terrain.itr`, `mayor_finance_panel` and every module
the incumbency panel hashes.

## Races

The races are the incumbency panel's: `mayor_incumbency_panel.mayor_year` of e, recomputed with
its code (the two candidacies with most votes in the deciding round, different parties, valid
votes known). The finalists' `sg_ue` and `sq_candidato`, which that code drops, are found again
with the same functions (`deciding_round`, `candidacy_votes`, `attributes`,
`amendments_panel.races`) and joined on (`cd_ibge`, `party`); every finalist must be found once
with the same margin. Each finalist's flags come from `candidate_rural_assets`, rows of e's main
election and its run-off code, joined on `sg_ue` and `sq_candidato` without leading zeros. A
(unit, `sq_candidato`) key can be held under both codes (the third real build, run
47218688726, stopped on such a key in 2008): the same candidacy listed for the run-off (the
run-off code is the main one in some years' files and the next in others), or, before 2012,
when the TSE numbered candidates within each municipality (`research/lessons.md`, 2026-11-02),
another candidacy of a supplementary election in the same town. Every finalist is a candidate of
the main election, so the row under the main code is read, and the one under the run-off code
only when there is none.

## Columns

| Column | Type | Meaning |
| --- | --- | --- |
| `election` | int | e |
| `cd_ibge` | text | 7-digit IBGE code |
| `uf` | text | state |
| `northeast` | bool | `uf` in MA, PI, CE, RN, PB, PE, AL, SE, BA (the one pre-stated heterogeneity cut) |
| `main_cycle` | bool | e is 2012, 2016 or 2020 (the main estimate; 2008 and 2024 are descriptive) |
| `round` | int | 1, or 2 when a run-off decided the race |
| `n_in_assets` | int | finalists found in `candidate_rural_assets` (0-2) |
| `n_declaring` | int | finalists with at least one asset item |
| `n_rural` | int | finalists rural under the main rule; null unless both are in the table |
| `n_cms` | int | the same under Caldeira, Moreira and Silva's rule |
| `margin_rural` | float | when `n_rural` is 1: the rural finalist's votes minus the other's, over the valid votes; else null |
| `rural_wins` | bool | `margin_rural` > 0; null with it |
| `party_rural`, `party_other` | text | when `n_rural` is 1: the two finalists' party numbers (to join the incumbency panel's covariates); else null |
| `margin_cms`, `cms_wins` | float, bool | as `margin_rural` and `rural_wins`, under the CMS rule (`n_cms` 1) |
| `population_e` | int | population of year e; null if missing |
| `farm_ha` | float | area of the agricultural establishments, Censo Agropecuário 2017 (hectares); null where IBGE suppressed it |
| `n_farms` | int | agricultural establishments, 2017 |
| `itr_pre` | float | gross ITR of year e-1 (reais, nominal) |
| `itr_post` | float | mean gross ITR of years e+1 to e+4 (the term), without 2022 (below); null unless each of the years used is known |
| `itr_lag` | float | mean gross ITR of e-3 to e, without 2022: the stand-in outcome for the power check, read before the term |
| `itr_lag_control` | float | gross ITR of e-5: the stand-in's control |
| `ln_itr_ha_pre`, `ln_itr_ha_post`, `ln_itr_ha_lag`, `ln_itr_ha_lag_control` | float | natural log of the ITR column over `farm_ha`; null when either is 0, below 0 or null |
| `ln_itr_pc_pre`, `ln_itr_pc_post` | float | natural log of the ITR column over `population_e` (the per-capita check); null likewise |
| `agreement_year` | int | the first year the municipality's ITR doubled and stayed (below); null if none |
| `at_risk` | bool | no agreement year up to e (the municipality still kept 50% at the election); null without an ITR series |
| `agree_in_term` | bool | for a municipality at risk: the agreement year is in e+1 to e+4. True when it is; false when it is not and every year e+1 to e+5 except 2022 is known (e+5 is the rule's confirming year); null otherwise and when not at risk |

## ITR (`terrain.itr`)

- **Gross ITR of a month:** for each municipality, sum the three ten-day columns over every row
  whose `Item transferência` is exactly `ITR`. Its sub-labels `ITR` (the transfer), `FUNDEB`
  (the share withheld for FUNDEB) and `AJUSTE FUNDEB` (an adjustment of that share; found by
  the first real build, run 47208329364, in the 2020-01 file) are all included; the 2018-05 file
  has no sub-label column. A month's amounts may be below 0 (adjustments).
- **Gross ITR of a year:** the sum of its 12 months. A municipality in a month's file with no ITR
  row got 0 that month; one in no file of the year has no value. A yearly total below 0 is null.
  Only 2007 to 2025 are used: every month of those years must be in some file, except
  October 2022.
- **2022 is an unknown year for every municipality.** The source never published October 2022:
  none of the 146 resources of the CKAN dataset holds it (checked 2026-12-03, second real build,
  run 47210365545). ITR money comes in around the September due date, so a 2022 of 11 months
  would understate towns by their own October shares, which differ between towns; a year unknown
  for every town is the same for all. So 2022 has no yearly value (`itr.UNKNOWN_YEARS`); a
  window's mean uses its other years (the 2020 term: 2021, 2023 and 2024); `agree_in_term` asks
  for the term's other years; the agreement rule skips 2022 (below). Filling October from
  another source (CGU's Portal da Transparência) was weighed and not taken: another source and a
  check of it. Decided by the planner under Gabriel's delegation of 2026-12-03.
- **Keys:** the year and month columns inside each file (`ANO` or `Ano`, `Mês`, padded or not),
  never the file's name. A month in two files is kept once if the two have the same ITR per
  municipality (within R$ 0.01) and the same municipalities; else the build stops.
- **Files left out (`EXCLUDED_FILES`):** a file is left out only when the publisher's own later
  copies show it is superseded, with the reason in the code. One so far: the early copy of
  2023-03 (CKAN resource `1e7f22f4`, created 2023-03-30, 57,255 rows), which differs from the
  copies published 2023-04-04 (`e3a5dd79`) and re-published 2025-01-14 (`7aadd080`), 76,727 rows
  each, which agree with each other (second real build, run 47210365545; the choice used row
  counts, publication dates and the copies' agreement, never an amount).
- **Amounts:** a decimal comma (dots then group thousands) or a decimal point; empty or a lone
  `-` is 0 (the 2021-08 file writes `-`).
- **Municipalities:** the files name them (and the UF), with no code. A name is matched within
  its state to the normalised IBGE name or the latest TSE name (upper case, no accents, signs as
  spaces); then to that name with its spaces removed (`SAO JOAO DALIANCA` for `SAO JOAO D
  ALIANCA`); then to a reviewed variant in `NAME_VARIANTS`. Names of one code are summed.
- **Agreement year:** the first year t from 2008 whose yearly ITR and that of the next year
  are both at least 1.8 times the median of the known yearly ITR of the three years before t
  (at least one known, median above 0). 2022 is skipped: it is never t, the year after 2021 is
  2023, and the three years before 2023 are 2019 to 2021. Under the agreement (Lei 11.250/2005) a municipality keeps 100% of the ITR instead of
  50%, so the transfer about doubles; 1.8 leaves room for noise and the second year rules out a
  one-year spike. A return to 50% is not looked for. An agreement year of exactly e is confirmed
  by e+1, a year of the term.

Amounts are nominal; the estimate compares races of one election (election fixed effects).

## Checks the build enforces

Each raises `BuildError` before anything is uploaded (profiles with counts where named). The
Tesouro checks are all run over every file first, and one error lists every problem found.

- Every finalist of `mayor_year` is found once, with the same margin (to 1e-9).
- 2008-2020: the exploration half's (`cd_ibge`, `party`) are the incumbency panel's rows and the
  race count of both halves is its manifest's (`panel_rows`).
- Races per election between 5,000 and 5,600 (both halves).
- At most 1% of an election's finalists missing from `candidate_rural_assets`
  (`finalists_in_assets`); a candidacy key twice under one election code stops.
- Tesouro: a readable year and month in every row; a readable amount in every ITR row; no ITR
  sub-label other than `ITR`, `FUNDEB` and `AJUSTE FUNDEB`; no conflicting copies of a month;
  every month of 2007-2025 present; no name that fits two codes; at most 1% of the files' (UF,
  name) pairs without a code (`tesouro_names`; the stop names up to 300, the notes up to
  10).
- Farm area: 7-digit codes, variables 183 and 184 only, at least 5,500 numeric areas.
- The contract's columns and types; one row per municipality and election; no 11-, 12- or
  14-digit number in a text column.

## Manifest notes

Counts only, never an amount or an outcome:

- `farm_area`: municipalities, numeric areas, missing areas.
- `itr`: files, files left out, rows, ITR rows, ITR rows per sub-label (`(no column)` for the 2018-05
  layout), first and last month, the complete years, months found in two
  files, name pairs, unmatched names (up to 10, as `UF:NAME`), names matched with the spaces
  removed (all, for review), names matched by variant,
  code-years with two names, code-years below 0, municipalities with a series; and the
  municipalities per year in the files.
- `E<e>`: exploration-half races, races in both halves, asset keys held under both election
  codes (and how many of those have rows that differ), finalists not in the asset table (both
  halves), races with one, two and no rural finalist, one CMS finalist, Northeast races, and
  the races with a farm area, population, `itr_pre`, `itr_post`, `itr_lag`,
  `itr_lag_control`, and at risk.

## Personal data

No CPF, título, name, asset text, item value or `sq_candidato` is written to a column, a note
or a message. The party numbers are not personal data.
