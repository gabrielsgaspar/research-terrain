# deputy_base_panel

The base towns of federal deputies, per year of the term, with the speech mentions, the
individual amendment payments, the town's extreme-rain shock and the vote shares before and
after the term. Exploration half only. Idea 0035 (`research/ideas/0035-disasters-in-the-base.md`,
sections "Design", "Speech data" and "Power pre-check"), campaign 0036 step s1, decisions 0001
and 0011. Built by `src/terrain/builds/deputy_base_panel.py` through
`pipeline/build/deputy_base_panel.py`; written to `data/derived/deputy_base_panel/<hash>/`,
where `<hash>` is `content_hash` of the input SHA-256s (sorted), the two exploration lists'
SHA-256s, the constants of the design and the code of the build and of every module it takes
code from (`amendments_panel`, `rain_exposure`, `municipalities`, `ods`, `place_outcomes`,
`polling_place_tenure`, `cell_outcomes`).

No name, CPF, voter id or CGU author code is written to any output, note, profile or error
message. They are used in memory only.

## Inputs

- `tse_general`: `votacao_candidato_munzona_<y>.zip` for y = 2014, 2018, 2022, 2026 and
  `consulta_cand_<y>.zip` for y = 2010, 2014, 2018, 2022, 2026.
- `camara_deputies`: `deputados.csv` (`uri`, `nome`, `nomeCivil`; the deputy id is the number
  at the end of `uri`).
- `camara_speeches_54` to `camara_speeches_57`: `deputies.parquet` (`deputy_id`,
  `legislature`, `speeches`): the deputies who sat in each legislature.
- `camara_speech_towns`: `towns.parquet` (`deputy_id`, `cd_ibge`, `year`, `speeches`) and
  `deputy_years.parquet` (`deputy_id`, `year`, `speeches`).
- `cgu_amendments`: `EmendasParlamentares.zip`.
- `rain_exposure`: `rain_monthly.parquet` (`cd_ibge`, `year`, `month`, `precip_mm`) and
  `rain_exposure.parquet` (`cd_ibge`, `p99_mm`).
- `municipalities`: `municipalities.parquet` (`cd_ibge`, `cd_tse`, `uf`, `name_ibge`).
- `ibge_municipalities`: `DTB_2024.zip`, member `RELATORIO_DTB_BRASIL_2024_MUNICIPIOS.ods`,
  columns `Código Município Completo` and `Região Geográfica Intermediária` (the header row
  is the one holding `Código Município Completo`).
- The two exploration lists (`terrain.explore`); their union is the exploration half.

## Terms

t0 = 2014, 2018, 2022; legislature L = 55, 56, 57; t1 = t0 + 4; term years t0 + 1 to t0 + 4,
cut at 2024 (2023-2024 for t0 = 2022).

## The deputy link

For each term, the Câmara deputies of legislature L (every row of `deputies.parquet`) are
linked to a t0 federal-deputy candidacy (`CD_CARGO` 6):

1. `normalise_name(nomeCivil)` equal to `normalise_name(NM_CANDIDATO)` of exactly one
   candidacy;
2. if none or several, any `author_keys` of `nome` equal to any `author_keys` of
   `NM_URNA_CANDIDATO` of exactly one candidacy;
3. otherwise unlinked.

A candidacy linked to two deputy ids unlinks both (`double_links`). A low link share does
not stop the build: the gate reads `speech_share`.

## Votes and bases

From `votacao_candidato_munzona_<t0>` (round 1, summed over zones and over each town's TSE
code; `QT_VOTOS_NOMINAIS_VALIDOS` where the file has it, else `QT_VOTOS_NOMINAIS`): `valid_t0`
is the town's sum over every deputy candidacy, `share_t0` the linked candidacy's votes over
it. **A base town has `share_t0` >= 0.05** (tested on the exact ratio, `votes * 20 >=
valid`). `top_t0`: the candidacy has the most votes in the town (every tied candidacy is
top). `elected_t0`: `CD_SIT_TOT_TURNO` 1, 2 or 3.

## The next election

The t0 candidacy is linked to a t1 federal-deputy candidacy in the same state by CPF
(`link_to_t1`; the CPF stays in memory). `ran_t1`: linked, with statewide votes above 0.
`share_t1`: the t1 candidacy's votes in the town over the town's t1 valid votes (same rule as
t0); `d_share` = `share_t1` - `share_t0`. `share_t1` and `d_share` are null if `ran_t1` is
false (including a CPF that is empty or not 11 digits) or the town has no t1 votes;
`votes_t1` is null if `ran_t1` is false.

## Speech outcome

`spoke`: the deputy has a row in `deputy_years.parquet` that year; `speeches_deputy`: its
`speeches` (0 if none); `mentions`: `speeches` of `towns.parquet` for (deputy, town, year),
0 if no row; `mention`: `mentions` > 0.

## Rain

`p99_mm` per town from `rain_exposure.parquet` (one value per town; two values stop the
build). For a year t: `months_above_p99` = months of t with `precip_mm` > `p99_mm` (a month
exactly at it is not above); `shock` = `months_above_p99` > 0; `max_ratio` = the largest
`precip_mm / p99_mm` of t; `drought` = the longest run of consecutive months of t whose
12-month anomaly (`spi_like`, the 1981-2010 normal, `rain_exposure`) is below `DROUGHT_Z` is
at least `DROUGHT_MONTHS`. A town-year with a missing or null `precip_mm` month or a null
`p99_mm` has all four null. A town with a missing month inside 1981-2010 has no anomaly, so
its `drought` is false where the year is complete.

For the term (pair rows): `shock_term` = any month from January t0 + 1 to September t0 + 4
(the month before the October election) above `p99_mm`; for t0 = 2022 from January 2023 to
December 2024 (rain ends there). `term_months` = the months of that window with a
`precip_mm`; `drought_term` = the drought rule over the window. `shock_term` and
`drought_term` are null where a month of the window is missing or `p99_mm` is null.

## Money

Individual amendments only (`parse_payments`); recipients matched with `match_recipients`.
For each term, authors (code and normalised name) with a payment in the years t0 + 1 to
t0 + 5 and an individual amendment of the legislature (`Ano da Emenda` t0 + 2 to t0 + 5) are
linked as `amendments_panel` links them (`author_link`: `top_uf`, senators from the elected
senate candidacies at t0 and t0 - 4 and their substitutes, the Câmara `nome` of the linked
deputy added to the names of its candidacy) against every t0 federal-deputy candidacy. An
author linked to a candidacy that has a deputy id gives that deputy id its payments; one
linked to a candidacy with no deputy id is counted (`authors_no_deputy`) and its payments are
not used. `author_linked`: the deputy id has at least one linked author in the term.

Per (deputy, town, calendar year) the sum of `value` (refunds included) is floored at 0.
`paid_now` is that sum in year t, `paid_next` the sum in year t + 1 (2016 to 2025), 0 where
none, null where `author_linked` is false. `paid_now_any` and `paid_next_any`: the sum > 0.
`pix_next`: as `paid_next` for Pix rows only. `money_share`: reais of payments in the years
t0 + 1 to t0 + 5 by authors linked to a deputy id over the reais of current-legislature
authors less the senators' reais.

## Pre-period (2011-2014)

The deputies of legislature 54 are linked to a 2014 federal-deputy candidacy by the same
rule (one who did not run in 2014 has no link). Their bases are their 2014 base towns; the
years are 2011 to 2014. No rain, money or vote column.

## Region

`rgint`: `Região Geográfica Intermediária` of the town in DTB 2024 (IBGE's 2017 successor of
the mesoregions).

## `pairs.parquet`

One row per (`t0`, `deputy_id`, `cd_ibge`) with `cd_ibge` in an exploration list and
`share_t0` >= 0.05. Sorted by `t0`, `deputy_id`, `cd_ibge`.

| Column | Type | Meaning |
| --- | --- | --- |
| `t0` | int | 2014, 2018 or 2022 |
| `deputy_id` | int | the Câmara's deputy id |
| `cd_ibge` | text | 7-digit IBGE code |
| `uf` | text | state |
| `rgint` | text | intermediate region |
| `votes_t0`, `valid_t0` | int | the candidacy's votes and the town's valid votes at t0 |
| `share_t0` | float | `votes_t0 / valid_t0`, 0.05 to 1 |
| `top_t0`, `elected_t0` | bool | as above |
| `ran_t1` | bool | as above |
| `votes_t1`, `valid_t1` | int | null where not `ran_t1` (`valid_t1`: null where the town has no t1 votes) |
| `share_t1`, `d_share` | float | as above |
| `shock_term`, `drought_term` | bool | as above |
| `term_months` | int | months read of the term window |
| `author_linked` | bool | as above |

## `pair_years.parquet`

One row per pair and term year. Sorted by `t0`, `deputy_id`, `cd_ibge`, `year`. Columns: `t0`,
`deputy_id`, `cd_ibge`, `year`, `uf`, `rgint`, `spoke`, `speeches_deputy`, `mentions`,
`mention`, `shock`, `months_above_p99`, `max_ratio`, `drought`, `author_linked`, `paid_now`,
`paid_now_any`, `paid_next`, `paid_next_any`, `pix_next` (types: ints and floats as above,
booleans for `spoke`, `mention`, `shock`, `drought`, `author_linked`, `paid_now_any`,
`paid_next_any`; payments in reais, Float64).

## `pre_pair_years.parquet`

One row per (`deputy_id`, `cd_ibge`, `year`) of the pre-period. Sorted by `deputy_id`,
`cd_ibge`, `year`. Columns: `deputy_id`, `cd_ibge`, `year`, `uf`, `spoke`, `speeches_deputy`,
`mentions`, `mention`.

## `link.parquet`

One row per term (2014, 2018, 2022); counts only, no name, CPF or author code. Columns: `t0`,
`deputies`, `linked_civil`, `linked_ballot`, `unlinked`, `double_links`, `speeches_all`,
`speeches_linked`, `speech_share` (= `speeches_linked / speeches_all`), `authors`,
`authors_linked`, `authors_no_deputy`, `senators`, `ambiguous`, `unmatched`, `money_share`,
`t1_unlinked_cpfs`.

## Checks the build enforces

Each check that reads rows writes its counts with `terrain.profile.write_profile` before it
raises `BuildError` with counts only.

1. A missing input manifest or file; a missing column listed above.
2. `check_payment_stats` on the CGU file.
3. A town with more than one `p99_mm`, or a town of `pairs` with no `rgint`.
4. Output columns that differ from this contract; a pair or a pair-year twice; a `cd_ibge`
   outside the exploration lists; `share_t0` below 0.05 or above 1; a negative payment column.

Nothing is uploaded unless every check has passed. No sealed folder is created or read: rows
of towns outside the exploration lists are never written anywhere. An owner build adds the
confirmation half later.

## Manifest notes

Counts only, no reais per town: per term, the link counts (with the speeches of each group),
base pairs (all towns and exploration half), mean base towns per deputy, pair-years,
pair-years with `spoke`, with `shock` known and with `shock` true, town-years with a null
shock, and the author counts; then the pre-period counts (legislature-54 deputies, linked to
a 2014 candidacy, pairs, pair-years, with `spoke`) and the recipient-match counts of
`match_recipients`.
