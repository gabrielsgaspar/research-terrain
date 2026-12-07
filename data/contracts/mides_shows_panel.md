# mides_shows_panel

Show payments per exploration-half town and month in the nine MiDES states, with which
town-months report any commitment at all and which election windows are fully reported.
Idea 0034 (`research/ideas/0034-show-ban-eight-states.md`, "Data" and "Design"); campaign
0034, step s1. Decisions 0001 and 0011 (all nine states are outside the Legal Amazon, so
both exploration lists apply). Built by `src/terrain/builds/mides_shows_panel.py`
(`pipeline/build/mides_shows_panel.py`).

Exploration half only. A row of a town outside both exploration lists is never written
anywhere, and the build creates no sealed folder; an owner build adds the confirmation half
later.

## Inputs

- `mides_shows` (acquire): `mides_shows.parquet`. Columns used: `sigla_uf`, `id_municipio`
  (7-digit IBGE code), `ano`, `mes`, `id_empenho_bd`, `value` (reais), `valor_anulacao`
  (may be null), `element`, `item`, `element_from` (`code`, `name` or `none`),
  `subfunction`, `verdict`, `show_date`. No other column is read or written, and no label
  column. See `data/contracts/mides_shows.md`.
- `mides_commitment_counts` (acquire): `mides_commitment_counts.parquet`: `ano`, `mes`,
  `sigla_uf`, `id_municipio`, `n_empenhos`. See `data/contracts/mides_commitment_counts.md`.
- The two exploration lists (`data/derived/split/`), read with `read_lists`.

Each acquire is read through its newest manifest on main; a missing manifest or file, or a
file without one of the columns above, stops the build.

## Definitions (idea 0034, "Data"; fixed)

- `cd_ibge` = `id_municipio`; `ym` = `ano` x 100 + `mes`.
- **`bad_key`:** a row with a null `ano` or `mes`, `mes` outside 1-12, `ano` outside
  2003-2025, a `cd_ibge` that is not 7 digits, or no state. It is dropped and counted per
  state.
- **Annulment rows:** MiDES gives some commitments one row per annulment: rows of one
  (`sigla_uf`, `id_empenho_bd`) that agree on every column read except `valor_anulacao`,
  each with `valor_anulacao` > 0 (that annulment). They are merged into one row whose
  `valor_anulacao` is their sum, and counted per state (`annulment_rows_merged`). Rows
  with no annulment (null or 0) and rows without an id are not merged. Found on campaign
  0034's run 47905138669: in RJ's exploration rows, 22 ids of one commitment each had 2-4
  such rows, and in 9 of them the annulments sum exactly to `value`, none above it.
- **Net value:** `vl_net` = `value` - `valor_anulacao` (null as 0); `fully_reversed` if
  `vl_net` <= 0.
- **Element rule** (`element_rule`), per state: `text` if more than half of the state's
  rows have `element_from` = `none`, else `code`. The rule counts all of the state's
  `mides_shows` rows left after `bad_key`, the annulment merge, the `shared_id_annulments`
  rule and the duplicate drop, before the exploration-half
  restriction. Only the resulting word (`text` or `code`) is written.
- **`payment`:** not `fully_reversed` and (`element_rule` = `text`, or `element` in
  ("36", "39"), or `subfunction` = "392").
- **Measured states:** the states with at least one row in `mides_shows.parquet`. A state
  of the commitment counts with no show row is unmeasured: its towns get no rows in any
  output, and the manifest notes list it (`unmeasured: PE, SC` on today's files).
- **`reported`:** a town-month with `n_empenhos` > 0 in the counts. A town-month with no
  row there is not reported.
- **Towns:** per measured state, the exploration-half `cd_ibge` with at least one row in
  that state's commitment counts.
- **Windows:** election years E = 2004, 2006, ..., 2024 (11 values); `arm` = `municipal`
  if E is divisible by 4, else `general`. A town-window's months are January of E-1 to
  December of E+1 (36). `months_reported` = its reported months; `covered` = 36 of 36;
  `in_design` = `covered` and E != 2020.

## Output and split

`<hash>` is `content_hash` of the sorted input SHA-256s, the SHA-256s of the two lists, the
years, elections, excluded year, elements, subfunction, share limit and window length, and
the source of this build and of the modules it takes helpers from (`place_outcomes`,
`polling_place_tenure`, `cell_outcomes`). The files go to
`data/derived/mides_shows_panel/<hash>/`.

- `payments.parquet`: one row per `mides_shows` row (after `bad_key`, the annulment merge,
  the `shared_id_annulments` rule and the exact-duplicate drop) of an exploration-half town
  of a measured state: `sigla_uf`,
  `cd_ibge`, `ano`, `mes`, `ym`, `id_empenho_bd`, `value`, `vl_net`, `fully_reversed`,
  `element`, `item`, `element_from`, `subfunction`, `element_rule`, `verdict`,
  `show_date`, `payment`. Sorted by `cd_ibge`, `ym`, `id_empenho_bd`.
- `town_month.parquet`: one row per town and month of 2003-2025 (276 months): `sigla_uf`,
  `cd_ibge`, `year`, `month`, `ym`, `n_empenhos` (0 if no row), `reported`, `payments`
  (rows with `payment` true), `payments_one_show` (of those, `verdict` = `one_show`),
  `reais` (sum of `vl_net` of payments, 0 if none). Sorted by `cd_ibge`, `ym`. Counts rows
  outside 2003-2025 or months 1-12 join nothing.
- `windows.parquet`: one row per town and E: `sigla_uf`, `cd_ibge`, `election`, `arm`,
  `months_reported`, `covered`, `in_design`.
- `coverage.parquet`, per measured state and year: `sigla_uf`, `year`, `towns`,
  `town_months_reported`, `rows` (rows of `payments.parquet`), `payments`.

Column types are in `SCHEMA` constants of the build module (`PAYMENTS_SCHEMA`,
`TOWN_MONTH_SCHEMA`, `WINDOWS_SCHEMA`, `COVERAGE_SCHEMA`).

Manifest notes (counts only, no reais): rows read; per state: rows, `bad_key`, annulment
rows merged, commitments dropped by `shared_id_annulments`, exact duplicates dropped, rows outside the exploration half, `element_rule`, rows per
`element_from`, `fully_reversed`, payments, towns; the unmeasured states; count rows
outside the grid; covered town-windows (`in_design`) per state, arm and E; the lines of
the data rules `counts_no_town` and `shared_id_annulments`.

## Checks the build enforces

Each raises `BuildError` with counts only, before anything is uploaded. Where a check reads
rows it first writes its profile with `terrain.profile.write_profile` (decision 0016):
period = year, category from the fixed list of `terrain.profile` (`out_of_range`,
`duplicate` or `ok`), counts only. A profile cannot name a state (the categories are
fixed), so the error line names it.

1. A missing input manifest or file; an input whose columns lack one listed above; a cell
   of the counts that does not cast, or a `value` that is null.
2. `bad_key` rows above 1% of a state's rows (profile `mides_shows_panel_key`).
3. A (`sigla_uf`, `id_empenho_bd`) pair twice among non-null ids, rows beyond the first
   above 1% of a state's rows (profile `mides_shows_panel_dup`). Below that, exact
   duplicate rows are dropped and counted. The check reads the rows after two steps:
   - annulment rows are merged (Definitions);
   - then the bounded data rule `shared_id_annulments` (decision 0016) drops every row of
     an id that still holds more than one commitment when any of them has an annulment:
     MiDES repeats each annulment row of such an id on every commitment of the id (in
     RJ's exploration rows: 3 ids, 2 x 179, 5 x 20 and 5 x 10 rows), so no annulment can be
     attributed. Weight: rows (commitments, after the merge), per year of 2003-2025 over
     all states; above 1% in any year the build stops; the rule's line goes in the
     manifest notes. An id held by several commitments with no annulment is kept and
     counts in this check.
4. A town-month twice in the commitment counts (profile `mides_shows_panel_counts`).
   Before this check, count rows with a null `id_municipio` (commitments MiDES gives no
   town) are dropped under the bounded data rule `counts_no_town` (decision 0016, weight
   `n_empenhos`, per year of 2003-2025 over all states): above 1% in any year the build
   stops; the rule's line goes in the manifest notes. Any other null count cell still stops.
5. Output columns that differ from this contract; a town-month or a town-window twice.

Nothing is uploaded unless every check passes.
