# mides_shows

Municipal commitments (empenhos) that may pay for shows, in nine states, from MiDES
(Microdados de Despesas de Entes Subnacionais, the World Bank's harmonised copy of state
audit courts' municipal spending data), read from Base dos Dados on BigQuery. Idea 0034
(`research/ideas/0034-show-ban-eight-states.md`). Acquired by `src/terrain/mides.py`,
target `pipeline/acquire/mides_shows.py`, catalog entry `mides_shows`. Dry run first:
`pipeline/acquire/mides_dry_run.py` (catalog entry `mides_dry_run`).

## Source

- Table `basedosdados.world_wb_mides.empenho`: 359,805,416 rows, 105 GB uncompressed,
  25 columns (Base dos Dados GraphQL metadata, 2026-12-05). Coverage by state (same
  source): MG 2014-2026, SP 2005-2021, RS 1989-2021, CE 2009-2021, PB 2003-2020,
  PE 2012-2023, RJ 2002-2022, PR 2013-2025, SC 2021-2024, DF 2009-2025 (DF has no
  municipalities and is not read). ES has no description column and is not in the table.
- Columns read: `sigla_uf`, `id_municipio` (7-digit IBGE), `ano`, `mes`, `data` (the
  commitment date), `id_empenho_bd` (Base dos Dados' commitment id), `orgao`,
  `id_unidade_gestora`, `elemento_despesa`, `funcao`, `subfuncao`, `modalidade`,
  `modalidade_licitacao`, `valor_inicial`, `valor_final`, `valor_anulacao`, `descricao`.
  Not read: `acao`, `programa`, `numero`, `id_empenho`, `id_licitacao`,
  `id_licitacao_bd`, `valor_ajuste`, `valor_reforco`.
- `elemento_despesa`, `funcao` and `subfuncao` are labels ("Descrição da natureza de
  despesa"), not always codes: depending on the state they hold a dotted code with a
  name, bare digits, a name only, or nothing. Element, item and subfunction are parsed
  from them (below) and the labels are kept as received.
- Licence: Base dos Dados lists none for the table; MiDES is published by the World Bank.
  Only counts and estimates are published.

## The query (one query, no separate count)

Built by `terrain.bigquery.build_query` from the catalog block:

- states CE, MG, PB, PE, PR, RJ, RS, SC, SP; `ano` 2003-2025;
- `descricao`, upper-cased and with accents removed (NFKD, marks dropped, as
  `terrain.showtext.normalise` does), contains
  `SHOW|APRESENTAC|CACHE|ARTISTIC|ESPETACUL|CONTRATACAO\s+D[AEO]S?\s+(CANTOR|DUPLA|BANDA|GRUPO|ARTISTA|CONJUNTO|TRIO)`.
  This is a superset of the rule's show words (`showtext.SHOW_WORDS`): every text the
  rule could keep is fetched (a test checks it on the rule's own word forms);
- the larger of `valor_inicial` and `valor_final` (nulls as 0) is at least R$ 5,000 (a
  superset of the floor below);
- `maximum_bytes_billed` 100 GB. The dry run records the bytes before any real query.

The client checks the rows received against BigQuery's `totalRows`; there is no separate
count query, which would scan the description a second time.

## Identifiers: nothing personal is written

The table has no creditor document or name column. `descricao` is free text and may name
people or hold document numbers. Decided by the planner under Gabriel's delegation of
2026-12-03 (extended 2026-12-05), as for `tcepr_shows`: the description is read in memory
only.

- Rows are typed and classified one page at a time (`run_query(keep=...)`); the
  description is dropped from each row before the page is stored, and never written,
  logged or raised.
- `terrain.showtext.classify` returns only an artist key, a show date and fixed
  category names.
- Before upload, any label cell (`elemento_despesa`, `funcao`, `subfuncao`, `modalidade`,
  `modalidade_licitacao`) or artist key with 11 or more digits in a row is blanked and
  counted per state (`id_shaped_blanked`); the run stops if they are more than 1% of the
  written rows (profile `mides_id_shaped`).

## The rule

For each row received:

1. `value` = `valor_inicial` (gross committed reais, as `vlEmpenho` in `tcepr_shows`),
   or `valor_final` when it is null. Below R$ 5,000: dropped, counted `below_floor`.
2. Element and item from `elemento_despesa` (`terrain.mides.budget_element`): a code of
   group 3.3.90 gives the element (digits 5-6) and item (digits 7-8, if present),
   `element_from` = `code`; a name with "serviços de terceiros" and "pessoa jurídica"
   (or "física") gives element 39 (or 36), `element_from` = `name`; else empty, `none`.
3. Subfunction from `subfuncao`: its leading three digits, or 392 for the name "Difusão
   Cultural".
4. `no_bid`: `modalidade_licitacao` names an inexigibilidade.
5. `terrain.showtext.classify` (the single-show rule of `data/contracts/tcepr_shows.md`)
   on the description with these codes and `ano`. `not_show` rows are dropped and
   counted; every other verdict is written.

Unlike `tcepr_shows`, rows are not first restricted to elements 36 and 39: the element
label is missing or a name in some states, so the build decides on `element`,
`element_from` and `subfunction`, profiled per state.

## Output

Under `data/raw/mides/shows/<YYYY-MM-DD>/`: `mides_shows.parquet`, one row per written
commitment, sorted by `sigla_uf`, `id_municipio`, `ano`, `mes`, `id_empenho_bd`.

| column | type | meaning |
| --- | --- | --- |
| the columns read, except `descricao` | as BigQuery | as received; label cells with an ID shape are blanked |
| `value` | float | `valor_inicial`, or `valor_final` when null |
| `element`, `item` | str | parsed from `elemento_despesa`, or empty |
| `element_from` | str | `code`, `name` or `none` |
| `subfunction` | str | parsed from `subfuncao`, or empty |
| `no_bid` | bool | the procedure is an inexigibilidade |
| `verdict` | str | one of `terrain.showtext.VERDICTS` except `not_show` |
| `artist` | str | artist key for `one_show` and `no_show_item`, else empty |
| `show_date` | date | from the text, or null |
| `includes_travel`, `tabular_text` | bool | as in `tcepr_shows` |

## Checks (nothing is uploaded unless all pass)

- At least `min_rows` (20,000) rows received; else profile `mides_rows`.
- Every listed state has at least one row received; else profile `mides_states`.
- ID-shaped label cells at most 1% of written rows, as above.
- The rows received equal BigQuery's `totalRows`; the result's columns equal the
  catalog's list.
- Manifest notes: rows received and written; per state the counts received,
  `below_floor`, per verdict, per `element_from`, `id_shaped_blanked` and written; rows
  written per `ano`. Counts only, no reais.

A run is `unchanged` when the query, the SHA-256 of `terrain.mides` and
`terrain.showtext`, and the rows received all equal the last manifest's.
