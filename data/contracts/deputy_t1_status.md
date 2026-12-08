# deputy_t1_status

Whether each federal deputy ran again and won at the next general election, for every
deputy of every state. Owner build for idea 0047 (`research/ideas/0047-lame-duck-money.md`,
campaign 0046): `deputy_base_panel` has the t1 status only on exploration-half base pairs,
so "lost at t1" read from the next term's `elected_t0` calls a deputy who won at t1 with no
exploration-half base at t1 a loser. Built by `src/terrain/builds/deputy_t1_status.py`
through `pipeline/build/deputy_t1_status.py`; written to
`data/derived/deputy_t1_status/<hash>/`, where `<hash>` is `content_hash` of the input
SHA-256s (sorted), the constants of the design and the code of the build and of every module
it takes code from (`deputy_base_panel`, `amendments_panel`, `municipalities`,
`polling_place_tenure`, `cell_outcomes`).

`deputy_base_panel` (code, contract, catalog line) is unchanged; this build imports its
helpers.

No name, CPF or voter id is written to any output, note, profile or error message. They are
used in memory only.

## Inputs

- `tse_general`: `consulta_cand_<y>.zip` for y = 2014, 2018, 2022, 2026 and
  `votacao_candidato_munzona_<y>.zip` for y = 2018, 2022, 2026 (the lookup is
  `deputy_base_panel.tse_entries`, so the files that build reads must be in the manifest).
- `camara_deputies`: `deputados.csv` (`uri`, `nome`, `nomeCivil`).
- `camara_speeches_55` to `camara_speeches_57`: `deputies.parquet` (`deputy_id`,
  `legislature`, `speeches`): the deputies who sat in each legislature.
- `municipalities`: `municipalities.parquet` (`cd_ibge`, `cd_tse`, `uf`, `name_ibge`), for
  the vote file's town codes (as `deputy_base_panel`).

No exploration list is read: the output has no town column.

## Terms

t0 = 2014, 2018, 2022; legislature L = 55, 56, 57; t1 = t0 + 4 (2018, 2022, 2026). t0 =
2010 is not built: `deputy_base_panel` does not link legislature 54 to 2010 candidacies.

## Rules

1. **t0 link.** The Câmara deputies of legislature L (every row of `deputies.parquet`) are
   linked to a t0 federal-deputy candidacy (`CD_CARGO` 6) by
   `deputy_base_panel.link_deputies` (civil name, then ballot name, a candidacy linked to two
   deputy ids unlinks both): the same rule and inputs as the panel, so the deputy ids and
   links are the panel's. `linked_t0`: linked; `uf` and `elected_t0` (`CD_SIT_TOT_TURNO` 1,
   2 or 3) are those of the candidacy, null where not linked.
2. **t1 link.** The t0 candidacy is linked to a t1 federal-deputy candidacy with the same CPF
   in the same state (`amendments_panel.link_to_t1`, as `deputy_base_panel`). A candidacy in
   another state is not linked.
3. `t1_unlinked`: the t1 status cannot be read: no t0 link, or the t0 CPF is empty or not
   11 digits. On these rows `ran_t1`, `won_t1` and `ran_t1_other_office` are null.
4. `ran_t1`: the linked t1 candidacy has statewide round-1 votes above 0 (as
   `deputy_base_panel`).
5. `won_t1`: `ran_t1` and the t1 candidacy's `CD_SIT_TOT_TURNO` is 1, 2 or 3 (elected,
   elected by party quotient, elected by average). A suplente (5), not elected (4) or any
   other code has not won.
6. `ran_t1_other_office`: a t1 candidacy with the same CPF (11 digits) for any office other
   than federal deputy (`CD_CARGO` other than 6), in any state. Registered candidacies; their
   votes and status are not checked.

"Lost at t1" for idea 0047 is `ran_t1` and not `won_t1`.

## `deputy_t1_status.parquet`

One row per (`t0`, `deputy_id`): every deputy of legislature L. Sorted by `t0`, `deputy_id`.

| Column | Type | Meaning |
| --- | --- | --- |
| `deputy_id` | int | the Câmara's deputy id |
| `t0` | int | 2014, 2018 or 2022 |
| `legislature` | int | 55, 56 or 57 |
| `uf` | text | state of the t0 candidacy; null if not `linked_t0` |
| `linked_t0` | bool | rule 1 |
| `elected_t0` | bool | rule 1; null if not `linked_t0` (a substitute who sat has false) |
| `t1_unlinked` | bool | rule 3 |
| `ran_t1` | bool | rule 4; null if `t1_unlinked` |
| `won_t1` | bool | rule 5; null if `t1_unlinked` |
| `ran_t1_other_office` | bool | rule 6; null if `t1_unlinked` |

## Checks the build enforces

Each check that reads rows writes its counts with `terrain.profile.write_profile` before it
raises `BuildError` with counts only.

1. A missing input manifest or file, a SHA-256 that does not match its manifest, a missing
   column listed above.
2. Two `municipalities` rows with one `cd_tse` (`deputy_t1_muni`).
3. A t0 federal-deputy candidacy (`SQ_CANDIDATO`) twice (`deputy_t1_cand`).
4. Output columns that differ from this contract; a (`t0`, `deputy_id`) twice; an
   inconsistent row: a status column set on a `t1_unlinked` row or null on another one,
   `won_t1` without `ran_t1`, `uf` or `elected_t0` set without `linked_t0`
   (`deputy_t1_output`).

Nothing is uploaded unless every check has passed. No sealed folder is created or read.

## Manifest notes

Counts only, per t0: deputies, `linked_t0`, double links, `elected_t0`, `t1_unlinked` (and of
them the t0 candidacies whose CPF is empty or not 11 digits), `ran_t1`, `won_t1`, lost (ran,
not won), `ran_t1_other_office`, and other office without `ran_t1`.
