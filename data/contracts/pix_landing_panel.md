# pix_landing_panel

Per town and month, for the exploration-half towns of nine states (CE, MG, PB, PE, PR, RJ, RS,
SC, SP): the individual-amendment reais paid to the town government, Pix and tied apart
(CGU), and the reais committed by procurement-mode class, waiver, competitive and other
(MiDES). Also each town's 2015-2019 waiver mix, the label table and the state x year totals by
class. Idea 0049 (`research/ideas/0049-when-pix-lands.md`), campaign 0047 (step s3), decisions
0001 and 0011 (the nine states are outside the Legal Amazon, so both exploration lists apply).
Built by `src/terrain/builds/pix_landing_panel.py`, run by `pipeline/build/pix_landing_panel.py`.

**Exploration half only.** The towns are the rows of `municipalities` with `uf` in the nine
states and `cd_ibge` in an exploration list. A row of any other town is never written
anywhere, and the build creates no sealed folder. An owner build adds the confirmation half
later. Every reais column is nominal (never deflated).

## Inputs

Each is read through its newest manifest on main; a missing manifest, file or column stops the
build.

- `mides_mode_monthly` (acquire): `mides_mode_monthly.parquet`, columns `ano`, `mes`,
  `n_empenhos` (cast to Int64), `sigla_uf`, `id_municipio`, `modalidade_licitacao` (text),
  `sum_valor_final` (Float64). A cell that does not cast, or a null `n_empenhos` or
  `sum_valor_final`, stops the build. See `data/contracts/mides_mode_monthly.md`.
- `cgu_amendments` (acquire): `EmendasParlamentares.zip`, member
  `emendasparlamentares_porfavorecido.csv`, exactly the columns `Tipo de Emenda`, `Ano/Mês`,
  `Natureza Jurídica`, `UF Favorecido`, `Município Favorecido`, `Valor Recebido`. `Código do
  Favorecido`, `Favorecido`, `Código do Autor da Emenda` and `Nome do Autor da Emenda` are
  never read. See `data/contracts/cgu_amendments.md`.
- `municipalities` (build): `cd_ibge`, `uf`, `name_ibge`.
- `ibge_population_annual` (acquire): `ano`, `id_municipio`, `populacao`.
- The two exploration lists (`data/derived/split/`).

## Constants

`STATES` = CE, MG, PB, PE, PR, RJ, RS, SC, SP. `PAY_MONTHS` = 2015-01 to 2026-06 (138 months).
`COMMIT_MONTHS` = 2015-01 to 2025-12 (132 months). `MIX_YEARS` = 2015 to 2019. `WAIVER_WORDS`
= DISPENSA, INEXIG. `COMPETITIVE_WORDS` = PREGAO, CONCORRENCIA, TOMADA, CONVITE, CONCURSO,
LEILAO, REGIME DIFERENCIADO, and the whole word RDC (`\bRDC\b`). `MAX_LABELS_PER_STATE` = 300.
`MAX_BAD_KEY` = 0.01. `MAX_MISSING_POPULATION` = 0.01.

## Definitions

**Mode class** (idea 0049, fixed). The label is `terrain.showtext.normalise` of the acquire's
label ("" stays ""). **W** (waiver) if it contains a waiver word; else **C** (competitive) if it
contains a competitive word or the whole word RDC; else **O**. A label with both a waiver word
and a competitive word is W and has `both_words` true. The build assumes no form of the label
(a code with a name, digits only, a name only, or nothing).

**Payments.** `ap.parse_payments` (`terrain.builds.amendments_panel`) on the CGU rows, then
`ap.check_payment_stats`; the individual-amendment rows whose month is in `PAY_MONTHS`;
recipients matched with `ap.match_recipients` (its 2% rule and counts unchanged). `gov`: the
normalised `Natureza Jurídica` is `MUNICIPIO` or ends in `MUNICIPAL` (the rule of
`rp9_panel`). Kept: rows with `gov` true and a `cd_ibge` among the towns. Per town and month:
`pix` = sum of `value` of the rows of type "Transferências Especiais" (Pix); `tied` = sum of
the other rows. Negative rows are summed with the rest; a month whose sum is below 0 is set
to 0 and counted per column (`floored`). `n_pay_pix`, `n_pay_tied` count the rows, negative
ones included. `Ano/Mês` is read as YYYY/MM, MM/YYYY or YYYYMM.

**Population.** `population` of a town-month is `populacao` of the month's year; for a month
of 2026, of 2025 (the population file ends in 2025). Per-inhabitant columns are null where it
is null or 0.

**Commitments.** Acquire rows with `ano` x 100 + `mes` in `COMMIT_MONTHS`. A row with a null
`ano` or `mes`, `mes` outside 1-12 or an `id_municipio` that is not 7 digits is dropped and
counted per state (`bad_key`). `cd_ibge` = `id_municipio`. Rows of a `cd_ibge` not among the
towns are dropped and counted: `other_half` if the code is in `municipalities`, else
`unknown_town`. Per town and month: `w`, `c`, `o` = the sum of `sum_valor_final` of the rows
of each class; `n_w`, `n_c`, `n_o` = the sum of `n_empenhos`; `n_all`, `v_all` = their totals.
A town-month is written only if `n_all` > 0 (it "reports").

**Town mix** (2015-2019). `w_1519`, `c_1519` = the town's `w` and `c` summed over
`MIX_YEARS`. If both are at least 0 and their sum is above 0: `omega` = `w_1519` /
(`w_1519` + `c_1519`), `omega_from` = "town". Else, if the state has a town with `omega_from`
"town": `omega` = the sum of `w_1519` over those towns of the state / the sum of their
`w_1519` + `c_1519`, `omega_from` = "state". Else `omega` null, `omega_from` = "none".

## Outputs

To `data/derived/pix_landing_panel/<hash>/`. `<hash>` is `content_hash` of the sorted input
SHA-256s, the SHA-256s of the two lists, the constants above, and the source of this build and
of the `terrain` modules it imports for reading or transforming data (`amendments_panel` with
its imports `parties`, `explore`, `place_outcomes`, `cell_outcomes`, `polling_place_tenure`,
and `showtext`).

1. `payments.parquet`, sorted by `cd_ibge`, `ym`: one row per town and month of `PAY_MONTHS`.

   | Column | Type | Meaning |
   | --- | --- | --- |
   | `cd_ibge` | text | 7-digit IBGE code |
   | `uf` | text | state letters |
   | `ym` | int | YYYYMM |
   | `year`, `month` | int | parts of `ym` |
   | `population` | int | see Population; null if missing |
   | `pix` | float | reais paid to the town government, Pix; 0 where none |
   | `tied` | float | reais paid to the town government, other individual amendments |
   | `n_pay_pix`, `n_pay_tied` | int | payment rows behind them |
   | `pix_pc`, `tied_pc` | float | `pix`, `tied` / `population` |

2. `commitments.parquet`, sorted by `cd_ibge`, `ym`: one row per reporting town-month of
   `COMMIT_MONTHS`: `cd_ibge`, `uf`, `ym`, `year`, `month`, `population`, `n_all` (int),
   `v_all` (float), `w`, `c`, `o` (float), `n_w`, `n_c`, `n_o` (int), `w_pc`, `c_pc`, `o_pc`,
   `all_pc` (float: the sum / `population`; null if the population is null or 0).
3. `towns.parquet`, sorted by `cd_ibge`: one row per town: `cd_ibge`, `uf`, `w_1519`, `c_1519`
   (float), `omega` (float, null if none), `omega_from` ("town", "state" or "none").
4. `labels.parquet`: one row per state and distinct normalised `label` among the rows of
   reporting town-months: `uf`, `label`, `mode_class` (W, C or O), `both_words` (bool),
   `n_empenhos`, `town_months`, `first_year`, `last_year` (int); sorted by `uf`, `n_empenhos`
   descending, `label`. A state with more than `MAX_LABELS_PER_STATE` distinct labels has no
   category list: it gets one row per class with `label` = "MANY LABELS" and `both_words`
   false, and is named in the notes. Counts only, no reais.
5. `state_year.parquet`, sorted by `uf`, `year`: one row per state and year 2015-2025 with at
   least one reporting town-month: `uf`, `year`, `towns` (towns reporting in the year),
   `town_months`, `v_w`, `v_c`, `v_o` (float), `n_w`, `n_c`, `n_o` (int).

## Checks the build enforces

Each raises `BuildError` with counts only, before anything is uploaded. Where a check reads
rows and can stop the build on real data, it first writes a profile with
`terrain.profile.write_profile` (period = year; the fixed categories only, so the state is not
a category).

1. A missing input manifest or file; an input that lacks a column listed above.
2. `ap.check_payment_stats` on the CGU file (first month at or before 2015-01, last month at
   or after 2026-09, an individual Pix payment from 2020-01 on), and the 2% recipient rule
   inside `ap.match_recipients`.
3. `bad_key` rows above `MAX_BAD_KEY` of a state's acquire rows, or an acquire key (`ano`,
   `mes`, `sigla_uf`, `id_municipio`, label) twice (profile `pix_landing_key`).
4. In a year 2015-2025, more than `MAX_MISSING_POPULATION` of the towns without a population
   (profile `pix_landing_population`); also a duplicate (municipality, year) in the population.
5. No town-month with `pix` above 0 in 2020-2025.
6. Output columns or types that differ from this contract; a (`cd_ibge`, `ym`) twice in
   `payments.parquet` or `commitments.parquet`; `payments.parquet` rows other than towns x 138;
   a `cd_ibge` outside the towns in any output; `pix` or `tied` below 0; a `mode_class` other
   than W, C, O; an `omega` outside 0 to 1.

## Manifest notes

Counts, and national sums of reais per year only; no reais per town. Towns per state; per year
the individual-amendment reais paid in the nine states' exploration towns, to town
governments and to any recipient, Pix and other apart; the rows in and outside `PAY_MONTHS`;
Pix rows dated before 2020-01; `floored` months per column; the recipient notes of
`ap.match_recipients` (rows and reais of CGU's unidentified recipient, dropped rows per year,
most frequent unmatched municipality names); per state: acquire rows, `bad_key`,
`outside_months`, `other_half`, `unknown_town`, distinct labels, rows and `n_empenhos` per
class, rows with `both_words`, reporting town-months per year; towns per `omega_from`, per
state; the states with more than `MAX_LABELS_PER_STATE` labels.

## Identifiers

No name, CPF, CNPJ, author code or recipient code is read or written. The CGU columns
`Código do Favorecido`, `Favorecido`, `Código do Autor da Emenda` and `Nome do Autor da
Emenda` are never selected. The notes name no recipient. Labels are procurement-mode text
only.
