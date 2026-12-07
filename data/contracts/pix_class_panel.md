# pix_class_panel

Individual Pix payments (transferências especiais, EC 105/2019) per town, author and payment
year 2020-2024, split by the official budget functions the town declared in its plans of
action. Exploration half only. Idea 0028, build 2 (`research/ideas/0028-pix-label.md`,
"Power (R-POWER)": the treatment of the pooled label premium). Build:
`src/terrain/builds/pix_class_panel.py`, script `pipeline/build/pix_class_panel.py`.

## Inputs

- `cgu_amendments` (acquire): `EmendasParlamentares_PorFavorecido.csv` of the zip, read by
  `amendments_panel.read_cgu` (`Código do Favorecido` and `Favorecido` are never read).
- `municipalities` (build): IBGE codes, states and names, for the recipient match.
- `transferegov_pix_plans` (build): the exploration-half `plans.parquet` (columns
  `amendment`, `cd_ibge`, `value`, `functions`).
- Both exploration lists (decisions 0003 and 0011).

## Rules

- **Payments.** Rows whose `Tipo de Emenda` is an individual amendment of type
  transferências especiais, payment year (`Ano/Mês`) 2020-2024. The recipient is matched to
  a municipality by `amendments_panel.match_recipients` (state and normalised name; CGU's
  placeholder and empty names have no town). Payments are nominal reais; a negative row (a
  reversal) is kept as it is.
- **Author.** `Código do Autor da Emenda`, stripped, as text (`author_code`). It is the code
  `transferegov_pix_plans` calls `author_code`. No name is written.
- **Plans.** A payment is matched to the exploration-half plans with the same 12-digit
  amendment number and town, and split over them in proportion to their `value` (a negative
  value counts as 0; by their count where the values add up to 0 or less). With no plan it
  is `pix_no_plan`.
- **Classes (official codes first, R-OFFICIAL).** A plan's part is split equally over the
  distinct functions it lists (the source does not split a plan's value). Each function goes
  to its validation class of idea 0028; a function outside the map goes to `pix_other`; a
  plan that lists no function goes to `pix_no_code`.

| Class | Functions (Portaria MOG 42/1999) |
| --- | --- |
| `saude` | 10 Saúde |
| `educ_social` | 08 Assistência Social, 12 Educação |
| `obras` | 15 Urbanismo, 26 Transporte |
| `eventos` | 13 Cultura, 27 Desporto e Lazer |
| `maquinas` | 20 Agricultura |
| `admin` | 04 Administração |

- **Model classes are not used.** `amendments_objects`' classes may refine `pix_no_code`
  only after their validation against the official codes (decision 0022; idea 0028, kill
  rule k4b). In the local dry run `pix_no_code` was at most 0.8% of a year's value.

## Output (`data/derived/pix_class_panel/<hash>/`)

`town_author_year.parquet`: one row per exploration-half town, author and payment year with
any payment.

| Column | Type | Meaning |
| --- | --- | --- |
| `cd_ibge` | text | 7-digit IBGE code |
| `author_code` | text | CGU `Código do Autor da Emenda` |
| `year` | int | payment year, 2020-2024 |
| `pix` | float | reais paid |
| `pix_saude`, `pix_educ_social`, `pix_obras`, `pix_eventos`, `pix_maquinas`, `pix_admin` | float | reais declared for the class |
| `pix_other` | float | reais declared for a function outside the map |
| `pix_no_code` | float | reais of plans that list no function |
| `pix_no_plan` | float | reais with no matched plan |
| `n_payments` | int | payment rows |

The eight split columns and `pix_no_plan` add up to `pix` (within R$ 1). A town-year with no
Pix has no row (its Pix is 0).

`author_year.parquet`: one row per author and payment year: `author_code`, `year`,
`pix_all_towns` (reais the author paid to every identified town, both halves) and
`towns_all` (how many towns). It is the national side of a shift-share instrument; it holds
no town.

**Exploration half only.** A row of a town outside both exploration lists is never written
anywhere, and there is no sealed folder (catalog: no `sealed:` line). If a design needs the
confirmation half, a registration-time build adds it. `<hash>` is `content_hash` of the
sorted input SHA-256s, the SHA-256s of the two lists, and the source of this build and of
the modules `amendments_panel` hashes (`amendments_panel`, `explore`, `parties`,
`place_outcomes`, `cell_outcomes`, `polling_place_tenure`).

## Checks the build enforces

Each raises `BuildError` with counts only, after a row-count profile, before anything is
uploaded:

1. A plan of a town outside the exploration lists (profile `pix_plan_towns`): the plans input
   is not the exploration-half file.
2. A payment year 2020-2024 with no Pix payment to an exploration-half town
   (`pix_payment_years`).
3. In a payment year, less than 80% of the exploration-half Pix value with a matched plan
   (`pix_plan_match`).
4. A row whose split does not add up to `pix` within R$ 1 (`pix_class_split`), or a town,
   author and year twice (`pix_class_key`).
5. The CGU rules of `amendments_panel`: a month in no accepted format, a value that is not a
   number, more than 2% of a year's named recipients matching no town.

## Manifest notes

Per payment year: Pix rows nationally, rows with no town or no match, exploration-half rows
and reais, the share of reais with a matched plan, towns, authors, rows, and each split
column's share of the reais. Then rows, towns, authors, rows below 0, payment rows without a
12-digit amendment, plans read and plans with no function. Counts and shares only.

## Local dry run (2026-12-07)

The same code on the real files (CGU zip of 2026-11-16, `transferegov_pix_plans`
e2293b1644f307e1, a memory store), 1.6 s: 16,049 rows, 2,695 towns, 765 authors; plan-matched
share of the value 0.910, 0.920, 0.929, 0.933, 0.895 in 2020-2024; `pix_admin` 0 in every
year (no exploration-half plan lists function 04); no row below 0. Output about 190 KB.

## Identifiers

No CPF, voter number or name of a person. `author_code` is the public code of a member of
Congress in the federal budget.
