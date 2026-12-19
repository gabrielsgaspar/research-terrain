# mides_mode_monthly

MiDES municipal commitments of nine states, 2015-2025, counted and summed per year,
month, state, municipality and procurement-mode label (`modalidade_licitacao`) in
BigQuery. Idea 0049, campaign 0047 (step s1). Acquired by `src/terrain/mides_modes.py`,
target `pipeline/acquire/mides_mode_monthly.py`, catalog entry `mides_mode_monthly`.

Why: idea 0049 compares how towns buy (waiver or competitive procedure) month by month.
The build of the next step classifies the label; this file only stores it cleaned.

## Query

Built by `terrain.bigquery` from the catalog block, from `basedosdados.world_wb_mides.empenho`:
`SELECT ano, mes, sigla_uf, id_municipio, modalidade_licitacao, COUNT(*) AS n_empenhos,
SUM(CAST(valor_final AS FLOAT64)) AS sum_valor_final ... WHERE sigla_uf IN (CE, MG, PB, PE,
PR, RJ, RS, SC, SP) AND ano BETWEEN 2015 AND 2025 GROUP BY ... ORDER BY ...`, and a count
query of the grouped rows (`SELECT COUNT(*) AS n FROM (` the same without ORDER BY `)`).

No identifier is read: the table has no creditor document or name column, and
`descricao` is not selected.

## Dry run and row cap

Both queries are dry-run first (`dryRun` true: no rows, no cost). If either would scan more
than `maximum_bytes_billed` (60 GB), the run stops and no real query is sent. The count
query then runs; above `MAX_ROWS` (5,000,000) or below `min_rows` (300,000) the run stops
before the main query. The main query's rows must equal the count.

## Label cleaning

A null label becomes "" (`null_label`). A label with 11 or more digits in a row, or longer
than 80 characters, becomes "" (`blanked`). Any other label is written as received (the build
normalises it). A null sum becomes 0.0 (`null_value`). Rows with the same five keys are then
added up (counts and sums), so the keys are unique.

## Output

Under `data/raw/mides/mode_monthly/<YYYY-MM-DD>/`: `mides_mode_monthly.parquet`, columns
`ano` (Int64), `mes` (Int64), `sigla_uf` (text), `id_municipio` (text),
`modalidade_licitacao` (text, "" for none), `n_empenhos` (Int64), `sum_valor_final`
(Float64, never null), sorted by the first five.

## Checks

- A null `ano`, `mes`, `sigla_uf` or `id_municipio` in more than 1% of the rows received
  stops the run (profile `mides_modes_key`); at or below 1% the rows are dropped and counted
  (`bad_key`).
- `blanked` rows above 1% of the rows received stop the run (profile `mides_modes_blanked`).
- A listed state with no row stops the run (profile `mides_modes_states`).
- Profiles hold rows per `ano` in the fixed categories (`ok`, `empty`, `other`), counts only.
- A repeat with the same query, count and rows per `ano` reports `unchanged`.

## Notes in the manifest

Counts only, no label text: rows received and written, the two dry-run byte counts in GB,
rows per `ano`, and per state the rows, distinct labels written, `null_label`, `blanked`,
`null_value` and `bad_key`. The source also holds `rows_per_year` and `dry_run_bytes`.
