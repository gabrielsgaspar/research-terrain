# deputy_base_rp9

The 2018 base pairs of `deputy_base_panel` (federal deputy x exploration-half base town) per
year 2019-2023, with the panel's speech, rain and payment columns, the 2023 rows the panel does
not hold, and the rapporteur (RP9) money that `rp9_panel` holds for the town in the year, the
next year and the year before. Idea 0040 (`research/ideas/0040-claiming-the-secret-budget.md`),
campaign 0039 step s1, decisions 0001 and 0011. Built by
`src/terrain/builds/deputy_base_rp9.py` through `pipeline/build/deputy_base_rp9.py`; written to
`data/derived/deputy_base_rp9/<hash>/pair_years.parquet`, where `<hash>` is `content_hash` of
the input SHA-256s (sorted), the two exploration lists' SHA-256s, the constants of the design
(`spec()`: t0 2018, years 2019-2023, RP9 years 2020-2024, the lag rule) and the code of the
build and of every module in `deputy_base_panel.CODE_MODULES`.

Exploration half only, no sealed folder: the build never creates or reads a `sealed/` path.
No name, CPF, voter id or author code is written to any output, note, profile or error message.

## Inputs

Only the `files` of each build manifest (never `sealed_files`), each checked against its SHA-256.

- `deputy_base_panel`: `pairs.parquet` (`t0`, `deputy_id`, `cd_ibge`, `uf`, `rgint`,
  `author_linked`) and `pair_years.parquet` (every column of `PAIR_YEARS_SCHEMA`). Only rows
  with `t0` = 2018 are used. The build never changes the panel's code.
- `rp9_panel`: `town_year.parquet` (`cd_ibge`, `year`, `population`, `rp9_gov_paid`,
  `rp9_gov_paid_pc`, `rp9_all_paid`, `rp9_all_paid_pc`), years 2020-2024.
- `camara_speech_towns`: `towns.parquet` and `deputy_years.parquet`.
- `rain_exposure`: `rain_monthly.parquet` and `rain_exposure.parquet` (`cd_ibge`, `p99_mm`).
- The two exploration lists; every frame with a `cd_ibge` is cut to their union right after it
  is read.

## Rows

Every pair of `pairs.parquet` with `t0` = 2018 (after the cut) x years 2019, 2020, 2021, 2022,
2023: five rows per pair. No row of a 2014 or 2022 pair, none of a town outside the lists.

- 2019-2022: `uf`, `rgint`, `spoke`, `speeches_deputy`, `mentions`, `mention`, `shock`,
  `author_linked`, `paid_now`, `paid_now_any` are copied from the pair's `pair_years.parquet`
  row of that year.
- 2023: `uf`, `rgint`, `author_linked` from the pair; `spoke`, `speeches_deputy`, `mentions`,
  `mention` from `speech_cols` (the panel's rule: `spoke` = the deputy has a `deputy_years` row
  in 2023); `shock` from `rain_year(rain_arrays(...), [2023])` (null where a month or `p99_mm`
  is missing); `paid_now` and `paid_now_any` = `paid_next` and `paid_next_any` of the pair's 2022
  row (the deputy's own individual payments in 2023), null where `author_linked` is false.

## Columns

Sorted by `deputy_id`, `cd_ibge`, `year`.

| Column | Type | Meaning |
| --- | --- | --- |
| `t0` | int | 2018 |
| `deputy_id` | int | the Câmara's deputy id |
| `cd_ibge` | text | 7-digit IBGE code of the base town |
| `year` | int | 2019-2023 |
| `uf`, `rgint` | text | state letters; intermediate region |
| `spoke` | bool | the deputy has a `deputy_years` row that year |
| `mention` | bool | `mentions` > 0 |
| `shock` | bool | a month of the year above the town's `p99_mm`; null where a month or `p99_mm` is missing |
| `author_linked` | bool | the deputy's CGU author link exists (term 2018) |
| `paid_now_any` | bool | `paid_now` > 0; null where `author_linked` is false |
| `speeches_deputy` | int | the deputy's speeches that year |
| `mentions` | int | the deputy's speeches naming the town that year |
| `paid_now` | float | reais, the deputy's own individual payments to the town that year; null where `author_linked` is false |
| `population` | int | `rp9_panel`'s population of year t; null for 2019 (not in `rp9_panel`) |
| `rp9_gov`, `rp9_all` | float | reais, nominal: RP9 paid in year t to the town government (`gov`) or to any recipient in the town (`all`) |
| `rp9_gov_any`, `rp9_all_any` | bool | the value above is above 0 |
| `rp9_gov_pc`, `rp9_all_pc` | float | reais per inhabitant, `rp9_panel`'s; null where it is null |
| `rp9_<k>_next`, `_next_any`, `_next_pc` | float, bool, float | the same for year t + 1 (the 2023 row reads 2024) |
| `rp9_<k>_prev`, `_prev_any`, `_prev_pc` | float, bool, float | the same for year t - 1 |

That is 15 columns of the panel plus 18 RP9 columns (`k` in `gov`, `all`; 3 shifts x 3 columns).

## Lag rule

RP9 is paid from 2020 on (budget years 2020-2022, `rp9_panel` contract). A value for a year
before 2020 is 0, false and 0: this covers `rp9_<k>`, `_any` and `_pc` for t = 2019 and the
`_prev` columns for t = 2019 and 2020. `population` of 2019 is null.

## Checks

Each writes its counts per year and category with `write_profile`, then raises `BuildError` with
counts only; nothing is uploaded unless every check has passed.

1. A missing manifest (the pipeline entry), file or column, or a file that does not match its
   manifest SHA-256.
2. A pair twice in `pairs.parquet`, a pair-year twice, a pair without exactly one row in each of
   2019-2022 in the panel, a panel row of a pair the pair file lacks.
3. A pair without five rows in the output, a pair-year twice, a `cd_ibge` outside the
   exploration lists.
4. A town of the pairs with no `rp9_panel` row (or an unknown paid value) in some year
   2020-2024, a town-year twice, a negative RP9 value.
5. A negative `paid_now`.
6. A 2023 `paid_now` that differs from the 2022 row's `paid_next`.
7. The self-check: `spoke`, `mentions` and `shock` recomputed for 2019-2022 with `speech_cols`
   and `rain_year` differ from the copied value on a row where both are known.
8. Output columns that differ from this contract.

## Manifest notes

Counts only, no reais per town, no name: pairs, deputies, pair-years per year, pair-years with
`spoke` per year, rows with a null `shock` per year, rows with `author_linked`, pair-years with
`rp9_gov_any` and with `rp9_all_any` per year, towns with `rp9_gov_any` in some year 2020-2023,
and the self-check counts.
