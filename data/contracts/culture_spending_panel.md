# culture_spending_panel

Committed municipal spending on culture and in total, per municipality and year, 2005-2024,
split by half (idea 0025). Build: `src/terrain/builds/culture_spending_panel.py`, script
`pipeline/build/culture_spending_panel.py`.

## Inputs

- `tesouro_finbra` (acquire): FINBRA Access databases 2005-2012, table `DSubFuncao`, read
  with `access-parser` (`data/contracts/tesouro_finbra.md`).
- `tesouro_siconfi_dca_2013` to `tesouro_siconfi_dca_2024` (acquire, one target a year): Siconfi
  DCA Annex I-E answers and the `entes` list (`data/contracts/tesouro_siconfi_dca.md`).
- `municipalities` (build): the 7-digit IBGE codes, states and names.
- `ibge_population_annual` (acquire): population per municipality and year.
- Both exploration lists (decisions 0003 and 0011).

## Output

`town_year.parquet`, one row per municipality of `municipalities` and year 2005-2024:

| Column | Type | Meaning |
| --- | --- | --- |
| `cd_ibge` | text | 7-digit IBGE code |
| `uf` | text | state |
| `year` | int | accounts' year |
| `source` | text | `finbra` (2005-2012) or `siconfi` (2013-2024) |
| `reported` | bool | the town declared the year to the Tesouro |
| `total_spending` | float | reais, committed, all functions, outside the intra-budget part |
| `culture` | float | reais, committed, function 13 "Cultura" |
| `difusao_cultural` | float | reais, committed, subfunction 13.392 "Difusão Cultural" |
| `population` | int | IBGE estimate for the year (null where IBGE gives none) |
| `total_spending_raw`, `culture_raw`, `difusao_cultural_raw` | text | the source's text when it did not read as a number (else null) |

- Not declared: `reported` false and every amount null, never zero.
- Declared with no culture line (Siconfi leaves out a function with no spending; FINBRA gives
  0.00): `culture` and `difusao_cultural` are 0.
- Declared with no total line (Siconfi, rare: 2 of 148 towns in a 2013 sample): total null.
- Amounts are nominal reais; deflate or take shares in the analysis.
- Brasília (5300108) is not in the Siconfi `entes` list of municipalities: not reported from
  2013.

Derived: exploration-half rows (both exploration lists) under
`data/derived/culture_spending_panel/<hash>/`. Sealed: every other row under
`sealed/outcomes/culture_spending_panel/<hash>/` (created, never read). The hash covers the
input files' SHA-256s, the exploration lists, this build's code and `terrain.siconfi`.

## Rules and stops

- **Stage.** Committed spending (despesa empenhada) in both sources: FINBRA's function table
  equals `Despesas Orçamentárias` of its committed table (checked on 2012); Siconfi's column
  `Despesas Empenhadas`.
- **Siconfi lines.** Total: the line whose name, in letters only, is
  "DESPESASEXCETOINTRAORCAMENTARIAS" ("Despesas Exceto Intraorçamentárias" from 2014,
  "Despesas (Exceto Intra-Orçamentárias)" in 2013). Culture: the line starting `13 - `.
  Difusão Cultural: the line starting `13.392 - `. A sample of 28 towns in 2013, 2018 and
  2022 (2026-12-04) had at most one of each and no function lines in the intra-budget part.
  A line given twice makes the town-year's amount null; more than 1% of a year's declaring
  towns with such a line stops the build.
- **Codes.** FINBRA: state code and 4-digit IBGE number, matched to the first six digits of
  the IBGE code. Siconfi: the 7-digit code. More than 1% of a year's declaring rows with no
  matching code stops the build. On 2026-12-04, every FINBRA row 2005-2012 matched.
- **Names.** The source's name is compared with the IBGE name (no accents, case, hyphens or
  apostrophes), allowing the 63 reviewed pairs in `NAME_VARIANTS` (older spellings and
  renamed towns, listed by the designer on 2026-12-04: 62 from FINBRA 2005-2012, one more from
  the Siconfi `entes` list). More than 1% of a year's matched rows with another name stops
  the build: that would mean a shifted code. Two rows for one town in a year stop it.
- **Money cells.** A FINBRA cell reads as a number with thousands commas and a decimal point.
  A cell that does not becomes null with its text in `_raw`; more than 1% of a year's
  declaring rows with such a cell stops the build. On 2026-12-04 no cell failed, 2005-2012.
- Each stop writes a profile first (`terrain.profile.write_profile`: per year, counts by fixed
  category): `finbra_municipality`, `siconfi_municipality`, `*_municipality_name`,
  `*_money_cell`, `siconfi_duplicate_line`.

## Notes in the manifest

Per year: the declaring rows, how many matched, the name categories, bad money rows,
duplicated lines and towns with no total; then the towns, town-years reported, and the same
for the exploration half with the town-years that have a population. Counts only.

## Checked on the real files (2026-12-04, from outside GitHub)

FINBRA, every year, through the build's own functions (against IBGE's current list of 5,571
municipalities): declaring rows 5,245 (2005), 5,536, 5,522, 5,482, 5,520, 5,495, 5,384 and
5,175 (2012); all matched; all names OK with the reviewed pairs; no bad money cell. Siconfi,
150 towns sampled in 2013, 2014, 2017, 2021 and 2024: 138-150 declaring, all matched, no
duplicated line, no bad value.
