# rp9_panel

One row per municipality and year 2020-2024 with the money of the rapporteur-general's
amendments (RP9, "emendas de relator", budget years 2020-2022) that reached the town: paid to
the town government, paid to any recipient in the town, and committed to the town in
agreements. Idea 0033 (`research/ideas/0033-rp9-reversal.md`), decisions 0003 and 0011. Built by
`src/terrain/builds/rp9_panel.py` (owner PR "RP9 panel").

## Inputs

- `cgu_amendments` (acquire): `EmendasParlamentares.zip`, three members (`;`, quoted; UTF-8,
  then Latin-1, as `amendments_panel` reads them). See `data/contracts/cgu_amendments.md`.
  - `EmendasParlamentares.csv`: `Código da Emenda`, `Ano da Emenda`, `Tipo de Emenda`,
    `Código do Autor da Emenda`.
  - `EmendasParlamentares_PorFavorecido.csv`: `Código da Emenda`, `Tipo de Emenda`,
    `Ano/Mês`, `Natureza Jurídica`, `UF Favorecido`, `Município Favorecido`,
    `Valor Recebido`. `Código do Favorecido` and `Favorecido` are never read.
  - `EmendasParlamentares_Convenios.csv`: `Código da Emenda`, `Localidade do gasto`,
    `Data Publicação Convênio`, `Número Convênio`, `Valor Convênio`. `Convenente` and
    `Objeto Convênio` are never read.
- `municipalities` (build): `cd_ibge`, `uf`, `name_ibge`.
- `ibge_population_annual` (acquire): `ano`, `id_municipio`, `populacao`.
- The two exploration lists (`data/derived/split/`).

## RP9 rows (the file's own fields)

An amendment code is RP9 when it is a number, its `Tipo de Emenda` (upper case, no accents,
letters and spaces) is `EMENDA DE RELATOR` and its `Ano da Emenda` is 2020, 2021 or 2022.
Rapporteur amendments of other years (the file has some for 2016-2019) are not RP9. CGU's
author code of the rapporteur-general, `8100`, is counted as a cross-check only. A payment or
agreement row is RP9 when its `Código da Emenda` is an RP9 code.

**Town government.** A payment goes to the town government when its `Natureza Jurídica`,
normalised, is `MUNICIPIO` or ends in `MUNICIPAL` (the municipality, its funds, agencies,
foundations and bodies). Inter-municipal consortia, state bodies and firms are not.

**Recipient town.** Payments: (`UF Favorecido`, `Município Favorecido`) matched to
municipalities with `amendments_panel.match_recipients` (the same rules, counts and 2% stop).
Agreements: `Localidade do gasto` of the form `NAME - UF`; `Nacional`, `STATE (UF)` and
`MÚLTIPLO` name no municipality. A recipient in Brasília is the municipality 5300108 (the
Federal District, which has no mayor); most of its RP9 value is paid to banks, Caixa and
federal bodies that pass it on, so it does not measure money for Brasília.

**Agreements.** One per `Número Convênio`: an agreement listed under several RP9 codes counts
once (its first row by place). `Valor Convênio` is the agreement's whole value; it is not split
when an agreement also has money from another amendment (counted in the notes).

## Output and split

`town_year.parquet`, sorted by `cd_ibge`, `year`: every municipality of `municipalities` in
every year 2020-2024. Rows of exploration-half municipalities (either list) go to
`data/derived/rp9_panel/<hash>/`; every other row goes only to `sealed/outcomes/rp9_panel/<hash>/`,
which the build creates in and never reads. `<hash>` is `content_hash` of the sorted input
SHA-256s, the SHA-256s of the two lists, the budget years, the years and the type, and the
source of this build and of the `terrain` modules it imports (`amendments_panel`, `parties`,
`explore`, `place_outcomes`, `cell_outcomes`, `polling_place_tenure`).

## Columns

| Column | Type | Meaning |
| --- | --- | --- |
| `cd_ibge` | text | 7-digit IBGE code |
| `uf` | text | state letters |
| `year` | int | payment year (paid columns) or publication year (agreed columns), 2020-2024 |
| `population` | int | `populacao` of the year; null if missing |
| `rp9_gov_paid` | float | reais, nominal: RP9 paid in the year to the town government |
| `rp9_gov_paid_jan_sep` | float | the same, payment months January to September |
| `n_pay_gov` | int | payment rows behind `rp9_gov_paid`, negative ones included |
| `rp9_all_paid`, `rp9_all_paid_jan_sep`, `n_pay_all` | float, float, int | the same for every recipient located in the town (town government, firms, associations, people) |
| `rp9_agreed` | float | reais: value of RP9 agreements published in the year whose place of spending is the town |
| `rp9_agreed_jan_sep` | float | the same, published January to September |
| `n_agreements` | int | agreements behind `rp9_agreed` |
| `rp9_gov_paid_pc`, `rp9_all_paid_pc`, `rp9_agreed_pc` | float | the yearly sum / `population`; null if the population is null or 0 |

Sums are 0 where nothing was paid or agreed. Refunds (negative `Valor Recebido`) are summed
with the rest; a town-year sum below 0 is set to 0 and counted per column. Payments in 2025
and later, and agreements published before 2020, are left out and counted.

## Checks the build enforces

Each raises `BuildError` with counts only, before anything is uploaded.

1. A budget year 2020, 2021 or 2022 with no RP9 code, an RP9 code with two budget years, or a
   rapporteur row whose `Ano da Emenda` is not a four-digit year.
2. More than 1% of the RP9 payment rows whose own `Tipo de Emenda` is not the rapporteur's.
3. An `Ano/Mês` in none of the three formats of `amendments_panel`, a value that is not a
   Brazilian decimal number, or a publication date not DD/MM/YYYY.
4. RP9 payments ending before 2024-09.
5. More than 2% of the payment or agreement rows that name a municipality failing to match,
   in any year (`amendments_panel` rule).
6. A duplicate (`cd_ibge`, `year`), rows other than municipalities x 5 years, a sum or
   per-head value below 0, or a January-September sum above its year's sum.
7. More than 1% of the municipalities without a population in a year, or a duplicate
   (municipality, year) in the population file.

It also stops if an input lacks a column it needs or does not match its manifest SHA-256, or
if two municipalities share a state and a normalised name.

## Manifest notes

The RP9 codes per budget year, those with author code 8100, and rapporteur codes of other
years; RP9 payment rows, rows of another type, rows without a month, the first and last
payment month, and the rows and value outside 2020-2024; agreement rows, agreements, rows
listed twice, and agreements published outside 2020-2024; per year and source (`paid_`,
`agreed_`): rows, value (BRL), the value matched to a municipality and its share, the value in
the Federal District, and for payments the value to town governments; dropped rows per year
(no municipality, unmatched) and the 10 most frequent unmatched (UF, name) pairs of the
payments; the town-years set to 0 per column; exploration-half rows, towns, towns with any
RP9 money of each kind, and rows without a population. Notes name municipalities only.

## Real-file profile (before the first run)

The build was run locally on the CGU zip as downloaded on 2026-12-05 (file dated 2026-12-02;
the bucket holds the 2026-11-16 one), with IBGE's municipality list, a made-up population and
a made-up split (not the project's), on 2026-12-06. Whole file, both halves; counts only:
331 RP9 codes (2020: 277, 2021: 31, 2022: 23), all with author code 8100; 172,680 RP9 payment
rows, none of another type; RP9 paid 2020-2024 R$ 34.2 billion, of which 96-100% a year names a
municipality, but 48-73% a year in 2020-2022 goes to recipients in the Federal District;
paid to town governments R$ 7.6 billion; RP9 agreements published 2020-2022 R$ 10.1 billion,
54-82% a year with a town as place of spending; unmatched rows at most 0.6% a year.
