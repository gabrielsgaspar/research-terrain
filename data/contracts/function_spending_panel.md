# function_spending_panel

Committed municipal spending in total and on each budget function, per municipality and year,
2013-2024, split by half (idea 0028, `research/ideas/0028-pix-label.md`). Build:
`src/terrain/builds/function_spending_panel.py`, script
`pipeline/build/function_spending_panel.py`.

## Inputs

- `tesouro_siconfi_dca_2013` to `tesouro_siconfi_dca_2024` (acquire, one target a year): Siconfi
  DCA Annex I-E answers and the `entes` list (`data/contracts/tesouro_siconfi_dca.md`).
- `municipalities` (build): the 7-digit IBGE codes, states and names.
- `ibge_population_annual` (acquire): population per municipality and year.
- Both exploration lists (decisions 0003 and 0011).

FINBRA (2005-2012) is not read; `culture_spending_panel` has it for culture and the total.

## Output

`town_year.parquet`, one row per municipality of `municipalities` and year 2013-2024:

| Column | Type | Meaning |
| --- | --- | --- |
| `cd_ibge` | text | 7-digit IBGE code |
| `uf` | text | state |
| `year` | int | accounts' year |
| `reported` | bool | the town declared the year to the Tesouro |
| `total_spending` | float | reais, committed, all functions, outside the intra-budget part |
| `fn_01` ... `fn_28` | float | reais, committed, on function NN (Portaria MOG 42/1999: 04 Administração, 08 Assistência Social, 10 Saúde, 12 Educação, 13 Cultura, 15 Urbanismo, 20 Agricultura, 26 Transporte, 27 Desporto e Lazer, ...) |
| `population` | int | IBGE estimate for the year (null where IBGE gives none) |
| `bad_raw` | text | a JSON object of column to the source's text, for values that did not read as a number (else null) |

- Not declared: `reported` false and every amount null, never zero.
- Declared with no line for a function (Siconfi leaves out a function with no spending): 0.
- Declared with no total line (rare: 42 towns in 2013, at most 3 a year after, in the
  `culture_spending_panel` notes): `total_spending` null.
- Amounts are nominal reais; deflate or take shares in the analysis.
- Brasília (5300108) is not in the Siconfi `entes` list of municipalities: not reported.

Derived: exploration-half rows (both exploration lists) under
`data/derived/function_spending_panel/<hash>/`. Sealed: every other row under
`sealed/outcomes/function_spending_panel/<hash>/` (created, never read). The hash covers the
input files' SHA-256s, the exploration lists, this build's code,
`terrain.builds.culture_spending_panel` (whose matching and number rules it reuses) and
`terrain.siconfi`.

## Rules and stops

- **Stage.** The column `Despesas Empenhadas`.
- **Lines.** Total: as `culture_spending_panel` (letters only "DESPESASEXCETOINTRAORCAMENTARIAS").
  Function NN: the line whose name starts `NN - ` (two digits, a dash). Subfunction lines
  (`10.301 - Atenção Básica`) and the "FUNN - Demais Subfunções" lines (from about 2018) are
  not function lines. In São Paulo's answers for 2016 and 2022 (read on 2026-12-04 from the
  Siconfi API), each function line appears once, before "Despesas Intraorçamentárias", and no
  function line follows that line.
- **Lines given twice.** The town-year's amount is null; more than 1% of a year's declaring
  towns with such a line stops the build (profile `siconfi_function_duplicate`).
- **Values.** A value that is not a number becomes null, its text kept in `bad_raw`; more than
  1% of a year's declaring towns with one stops the build (profile `siconfi_function_value`).
- **Format check.** Every municipality spends on health (10) and education (12). Fewer than 90%
  of a year's declaring towns with either line stops the build (profile
  `siconfi_function_line`, `ok` with the line, `empty` without): the line format would have
  changed.
- **Codes and names.** As `culture_spending_panel` (`match_year`, with its 63 reviewed name
  variants): more than 1% of a year's declaring towns with no matching code, or with another
  name, stops the build; two rows for one town in a year stop it.

## Notes in the manifest

Per year: the declaring towns, how many matched, the name categories, rows with a bad value,
duplicated lines, towns with no total, and towns with a health and an education line; then
the towns, town-years reported, and the same for the exploration half with the town-years that
have a population. Counts only.
