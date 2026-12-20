# town_individual_amendments

Per town and payment year, for the exploration-half towns of every state: the reais of
individual amendments paid to the town government and to every recipient located in the town,
Pix ("Transferências Especiais") and other apart, with the payment rows behind each sum. Idea
0052 (`research/ideas/0052-audit-memory.md`), decisions 0001 and 0011 (national: both
exploration lists apply). Built by `src/terrain/builds/town_individual_amendments.py`, run by
`pipeline/build/town_individual_amendments.py`.

Why it exists: no exploration account can read `data/raw/` (decision 0011), so an explore
script cannot open the CGU file. This table is how an exploration reads these payments.

**Exploration half only**, handled exactly as `pix_landing_panel` handles it. The towns are
the rows of `municipalities` with `cd_ibge` in an exploration list. The Pix share is an
outcome of idea 0052, so a row of any other town is never written anywhere, and the build
creates no sealed folder. An owner build adds the confirmation half later. Every reais column
is nominal (never deflated).

## Inputs

Each is read through its newest manifest on main; a missing manifest, file or column stops the
build.

- `cgu_amendments` (acquire): `EmendasParlamentares.zip`, member
  `emendasparlamentares_porfavorecido.csv`, exactly the columns `Tipo de Emenda`, `Ano/Mês`,
  `Natureza Jurídica`, `UF Favorecido`, `Município Favorecido`, `Valor Recebido`. `Código do
  Favorecido`, `Favorecido`, `Código do Autor da Emenda` and `Nome do Autor da Emenda` are
  never read. See `data/contracts/cgu_amendments.md`.
- `municipalities` (build): `cd_ibge`, `uf`, `name_ibge`.
- The two exploration lists (`data/derived/split/`).

## Constants

`YEARS` = 2015 to 2026, the years of `pix_landing_panel`'s `PAY_MONTHS` (2015-01 to 2026-06:
2026 holds six months). The window is 2020 to 2024.

## Definitions

**Payment rows.** `pix_landing_panel.payment_rows`, unchanged (see "Payments" in
`data/contracts/pix_landing_panel.md`): `ap.parse_payments` on the CGU rows, then
`ap.check_payment_stats`; the individual-amendment rows (type starts with "EMENDA
INDIVIDUAL") whose month is in `PAY_MONTHS`; recipients matched to a `cd_ibge` by state and
municipality name with `ap.match_recipients` (its 2% rule unchanged); rows with a `cd_ibge`
among the towns are kept. A row is **Pix** when its type contains "TRANSFERENCIAS ESPECIAIS",
else **other**. `gov` (paid to the town government): the normalised `Natureza Jurídica` is
`MUNICIPIO` or ends in `MUNICIPAL` (the rule of `rp9_panel`).

**Sums.** Per town and year: `gov_pix`, `gov_other` = the sum of `value` of the rows with
`gov`; `all_pix`, `all_other` = the sum over every recipient located in the town, the
government included. Negative rows (refunds) are summed with the rest and **nothing is
floored**: a sum can be below 0, and the analysis decides what to do with it. `n_*` count the
rows, negative ones included.

**Period.** `before_pix` for 2015-2019 (Pix did not exist), `window` for 2020-2024,
`after_window` for 2025 and 2026 (2026 is partial).

## Output

To `data/derived/town_individual_amendments/<hash>/`. `<hash>` is `content_hash` of the sorted
input SHA-256s, the SHA-256s of the two lists, the constants above, and the source of this
build, of `pix_landing_panel` and of every module that build hashes (`amendments_panel`,
`showtext`, `parties`, `explore`, `place_outcomes`, `cell_outcomes`, `polling_place_tenure`).

`town_year.parquet`, sorted by `cd_ibge`, `year`: one row per town and year of `YEARS`.

| Column | Type | Meaning |
| --- | --- | --- |
| `cd_ibge` | text | 7-digit IBGE code |
| `uf` | text | state letters |
| `year` | int | payment year |
| `period` | text | `before_pix`, `window` or `after_window` |
| `gov_pix` | float | reais paid to the town government, Pix; 0 where none |
| `gov_other` | float | reais paid to the town government, other individual amendments |
| `all_pix` | float | reais paid to every recipient located in the town, Pix |
| `all_other` | float | reais paid to every recipient located in the town, other |
| `n_gov_pix`, `n_gov_other`, `n_all_pix`, `n_all_other` | int | payment rows behind them |

## Checks the build enforces

Each raises `BuildError` with counts only, before anything is uploaded.

1. A missing input manifest or file; an input that lacks a column listed above; no
   exploration town in `municipalities`.
2. `ap.check_payment_stats` on the CGU file (first month at or before 2015-01, last month at
   or after 2026-09, an individual Pix payment from 2020-01 on), and the 2% recipient rule
   inside `ap.match_recipients`.
3. No town-year of the window with `gov_pix` above 0 (profile `town_amendments_pix`:
   town-years per year).
4. Output columns or types that differ from this contract; a (`cd_ibge`, `year`) twice; rows
   other than towns x 12; a `cd_ibge` outside the towns; a `period` outside the three; more
   town-government rows than rows; a null cell.

## Manifest notes

Counts, and sums of reais per year only; no reais per town. Towns written and towns per
state; per year and kind the reais and the rows, **summed over the exploration towns only**;
the individual-amendment rows of the file in and outside `PAY_MONTHS`; Pix rows dated before
2020-01; the share of those rows that name a municipality matching nothing
(`unmatched_row_share`), and the rows dropped per year for that or for naming no municipality.
Nothing is said about confirmation-half towns: no count of them, no sum, no name.

## Identifiers

No name, CPF, CNPJ, author code or recipient code is read or written. The CGU columns
`Código do Favorecido`, `Favorecido`, `Código do Autor da Emenda` and `Nome do Autor da
Emenda` are never selected. The notes name no recipient and no municipality.
