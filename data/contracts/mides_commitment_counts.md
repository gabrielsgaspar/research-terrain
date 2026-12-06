# mides_commitment_counts

Every MiDES municipal commitment of the `mides_shows` states and years, counted per
year, month, state and municipality in BigQuery. Idea 0034. Acquired by the generic
`src/terrain/basedosdados.py`, target `pipeline/acquire/mides_commitment_counts.py`,
catalog entry `mides_commitment_counts`.

Why: a town-month with no show row may have no show, or no data. These counts tell the
two apart (coverage), per state and year, before any show count is read.

## Query

`SELECT ano, mes, sigla_uf, id_municipio, COUNT(*) AS n_empenhos,
SUM(CAST(valor_final AS FLOAT64)) AS sum_valor_final FROM
basedosdados.world_wb_mides.empenho WHERE sigla_uf IN (CE, MG, PB, PE, PR, RJ, RS, SC,
SP) AND ano BETWEEN 2003 AND 2025 GROUP BY ...`, and the generic acquire's count of the
grouped rows. No text column is read. `maximum_bytes_billed` 40 GB per query.

## Output

Under `data/raw/mides/commitment_counts/<YYYY-MM-DD>/`: `mides_commitment_counts.parquet`,
columns `ano`, `mes`, `sigla_uf`, `id_municipio`, `n_empenhos`, `sum_valor_final`, sorted
by the first four. No identifiers.

## Checks

As for every `terrain.basedosdados` target: the rows equal the count query's, at least
`min_rows` (100,000), and the notes give rows per `ano`.
