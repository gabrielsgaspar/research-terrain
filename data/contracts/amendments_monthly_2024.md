# amendments_monthly_2024

One row per cycle, federal deputy, municipality, month and budget year, for cycle B's rows
of `amendments_panel`, from January 2019 to October 2024: the deputy's individual amendment
payments to the municipality in that month, split by the amendment's budget year (`Ano da
Emenda`). Idea 0043 (the months up to the 2024 mayoral re-run, and new money apart from old
commitments). Built by `src/terrain/builds/amendments_monthly_2024.py` (owner PR
"amendments_monthly_2024").

`amendments_monthly` (`data/contracts/amendments_monthly.md`) is unchanged; this is a new
target that reads the same inputs and uses the same code for the rows and the payments.

## Inputs

The same as `amendments_monthly`: `tse_general` (`consulta_cand_2014.zip` and
`consulta_cand_2018.zip`), `cgu_amendments` (`EmendasParlamentares.zip`: the payment member
and `EmendasParlamentares.csv` for `Ano da Emenda`), `tse_results` (2020),
`tse_candidates`, `municipalities`, `camara_deputies` and the two exploration lists.

## Rows

The keys of cycle B are exactly the panel's (`deputy`, `cd_ibge`) in exploration-half
municipalities: the same deputies (elected in 2018 or linked as authors), the same author
link and the same municipalities (in the deputy's state, where the deputy's party had a 2020
mayoral finalist), computed by the same code (`amendments_panel.cycle_link` and
`amendments_panel.panel_keys`). Each key appears in every month from 2019-01 to 2024-10
(70 months):

- one row per budget year with at least one payment row in the month;
- one row with a null `budget_year` and zeros if the month has no payment row.

A month whose payment rows have an amendment code with no year in `EmendasParlamentares.csv`
(CGU's `Sem informação`, or a code missing from that file) has a row with a null
`budget_year` and `n_pay` above 0. So: `n_pay` = 0 marks a month without payments; a null
`budget_year` with `n_pay` above 0 marks payments of unknown budget year.

| cycle | first month | last month | months |
| --- | --- | --- | --- |
| B | 2019-01 | 2024-10 | 70 |

Expected size: about 12,800 exploration keys (`amendments_monthly` cycle B note) times 70
months, a little under 0.9 million rows, plus one row per extra budget year in a paid month.

## Output

`monthly_B.parquet`, sorted by `deputy`, `cd_ibge`, `ym`, `budget_year` (null last), in
`data/derived/amendments_monthly_2024/<hash>/`. Rows of municipalities outside the
exploration lists are never written anywhere: there is no sealed folder (an owner build adds
the confirmation half later). `<hash>` is `content_hash` of the sorted input SHA-256s, the
SHA-256s of the two lists, the cycle with its month range and the source of this build and
of the `terrain` modules it imports (`amendments_panel`, `parties`, `explore`,
`place_outcomes`, `cell_outcomes`, `polling_place_tenure`).

## Columns

| Column | Type | Meaning |
| --- | --- | --- |
| `cycle` | text | `B` |
| `deputy` | text | t0 (2018) `sq_candidato`, as in `amendments_panel` |
| `cd_ibge` | text | 7-digit IBGE code |
| `ym` | int | the payment month, YYYYMM |
| `budget_year` | int, null | `Ano da Emenda` of the payments' amendments; null for a month without payments or for payments whose amendment has no year |
| `amend_total` | float | reais, nominal: the deputy's individual payments to the municipality in the month, of that budget year |
| `amend_pix` | float | the same, Pix (`TRANSFERENCIAS ESPECIAIS`) only |
| `n_pay` | int | payment rows, negative ones included |

Payments follow `amendments_panel` and `amendments_monthly`: individual amendments by
payment month, the recipient matched to a municipality, the author linked to the deputy by
cycle B's author link (a linked author's payments in every month count, also after 2022:
a re-elected deputy keeps her CGU author code). The budget year comes from the payment's
`Código da Emenda` in `EmendasParlamentares.csv`; a code listed with several years takes the
earliest (counted). Negative rows are summed with the rest of their month and budget year; a
row whose sum is below 0 is set to 0 and counted. Summed over budget years, the months
2019-01 to 2022-10 equal `amendments_monthly` cycle B, except where a row was set to 0
(`amendments_monthly` floors the month, this table the month and budget year).

## Checks the build enforces

Each raises `BuildError` with counts only, before anything is uploaded, and writes its
profile first (`terrain.profile.write_profile`, decision 0016):

1. Fewer than 5,000 or more than 300,000 panel rows in the cycle, both halves counted (the
   panel's bounds). Profile `monthly_panel_rows`.
2. A duplicate (`cycle`, `deputy`, `cd_ibge`, `ym`, `budget_year`). Profile `monthly_key`.
3. Key-months other than the exploration keys times the 70 months. Profile `monthly_grid`.
4. A month without payments that has a budget year or money, or a month with both an empty
   and a paid row. Profile `monthly_empty_months`.
5. A payment column below 0 (after the floor, as a guard), or a row with more Pix than
   total. Profile `monthly_money`, per year.
6. The recipient rule of `amendments_panel` (in a year, more than 2% of the rows that name a
   municipality match none), on the months the build reads. Profile
   `recipient_municipality`, per year: matched, unmatched, placeholder, no municipality.
7. A CGU file whose last payment month is before 2024-10 (profile `payment_months`), a
   repeated `cd_tse` (profile `municipality_tse_code`), and the CGU input checks of
   `amendments_panel` (month range, Pix, formats, years).

## Manifest notes

`B`: exploration rows, keys, months, deputy authors and `money_share` of the author link
(the panel's, as a cross-check); rows with and without payments; payment rows per budget
year (counts, no money); rows set to 0 per column; amendment codes with several years and
amendment rows without a code. Then the recipient notes of `amendments_panel` for the months
read and the file's first and last payment month. No CPF, name, author code or favorecido
code, and no hash of one, in any column, note, profile or message.
