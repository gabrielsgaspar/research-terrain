# audit_lottery_towns

Which towns CGU drew in its random audit lotteries (Programa de Fiscalização por Sorteios
Públicos), draws 001 to 040, 2003 to February 2015: one row per exploration-half town, drawn
or not, and one row per draw and drawn exploration town. Idea 0052
(`research/ideas/0052-audit-memory.md`), decisions 0001 and 0011 (national: both exploration
lists apply). Built by `src/terrain/builds/audit_lottery_towns.py`, run by
`pipeline/build/audit_lottery_towns.py`.

Why it exists: the audit file holds town names, not codes, and no exploration account can
read `data/raw/` (decision 0011). This table is how an exploration reads who was drawn.

**Exploration half only**, handled exactly as `town_individual_amendments` handles it. Being
drawn is a treatment assigned by lottery, not an outcome. All the same, the towns are the
rows of `municipalities` with `cd_ibge` in an exploration list, a row of any other town is
never written to a file, and the build creates no sealed folder. An owner build adds the
confirmation half later. The one place where both halves are counted is the manifest notes:
per draw, how many (state, name) pairs the public list holds and how many match a
municipality. That is a national count of a public list, made before the halves are told
apart, and it says nothing about any outcome.

**No eligibility rule is applied here.** Which towns could be drawn changed by draw (caps
on population, capitals left out) and is not verified. The build writes `is_capital` as a
fact, so that a later step can state and apply a rule. Population is not in
`municipalities`; an exploration reads the 2019 population from `function_spending_panel`,
as `explore/0052_pixshare_gate.py` does.

## Inputs

Each is read through its newest manifest on main; a missing manifest, file or column stops
the build.

- `cgu_audits` (acquire): `cgu_audits.jsonl.gz`, only the columns `uf`, `municipio` and
  `edicao_sorteio_fef`. One row is one audit report. See `data/contracts/cgu_audits.md`.
- `municipalities` (build): `cd_ibge`, `uf`, `name_ibge`.
- The two exploration lists (`data/derived/split/`).

## Definitions

**Edition.** `edicao_sorteio_fef`, spaces removed. A **draw** is one of `001` to `040`.
Every other non-empty value (`000`, `V01` to `V07`, `E01`, `E02`, `GM1`, any later number) is
an **other edition**: not a random lottery, never counted as drawn. Rows with an empty
edition are ordinary audits and are not read further.

**Towns of a row.** `municipio` is split on `;`, and so is `uf`; empty parts are dropped.
With as many states as towns they pair by position. With one state it goes with every town.
Otherwise (no state, or another number of states) the towns of the cell have no state and
count as unmatched. A row with an empty `municipio` names no town (counted per draw).

**Match.** A (state, name) pair matches the municipality with the same state letters and
the same normalised name: the rule `amendments_panel` uses for CGU recipients
(`ap.with_norm`: upper case, no accents, letters and spaces only). Two municipalities with
the same key stop the build. Nothing is matched by hand and there is no list of exceptions:
a town whose name in the file differs from IBGE's 2024 name stays unmatched, and is counted.

**Drawn.** A town is drawn in a draw if at least one row of that draw names it. A town can
have several reports in one draw; it counts once.

**Capital.** The 27 IBGE codes in `CAPITALS` (26 state capitals and Brasília). The build
checks that each code found in `municipalities` carries the capital's name.

## Output

To `data/derived/audit_lottery_towns/<hash>/`. `<hash>` is `content_hash` of the sorted input
SHA-256s, the SHA-256s of the two lists, the constants (draws 1-40, the separator, the 5%
limit, the capitals), and the source of this build and of every module `amendments_panel`
hashes (`amendments_panel`, `explore`, `parties`, `place_outcomes`, `cell_outcomes`,
`polling_place_tenure`).

`towns.parquet`, sorted by `cd_ibge`: one row per exploration-half town, **all of them**.

| Column | Type | Meaning |
| --- | --- | --- |
| `cd_ibge` | text | 7-digit IBGE code |
| `uf` | text | state letters |
| `n_draws` | int | distinct draws 001-040 that name the town; 0 if none |
| `first_draw` | int | the earliest such draw (1 to 40); null if none |
| `last_draw` | int | the latest such draw; null if none |
| `drawn` | bool | `n_draws` > 0 |
| `in_other_edition` | bool | named under an other edition (`000`, `V*`, `E*`, `GM*`) |
| `is_capital` | bool | one of the 27 capitals |

`draws.parquet`, sorted by `edition`, `cd_ibge`: one row per draw and exploration-half town
named in it.

| Column | Type | Meaning |
| --- | --- | --- |
| `edition` | int | the draw, 1 to 40 |
| `cd_ibge` | text | 7-digit IBGE code |
| `uf` | text | state letters |
| `n_reports` | int | audit rows of the draw that name the town (at least 1) |

## Checks the build enforces

Each raises `BuildError` with counts only, before anything is uploaded.

1. A missing input manifest or file; a file that differs from its SHA-256; an input that
   lacks a column listed above; no exploration town in `municipalities`.
2. A capital code whose name in `municipalities` is not the capital's.
3. Two municipalities with the same state and normalised name.
4. No row of draws 001-040 names a town.
5. More than 5% of the distinct (draw, state, name) pairs of draws 001-040 match no
   municipality (profile `lottery_town_match`: the pairs that match, that match nothing, and
   whose cell gave no state).
6. Output columns or types that differ from this contract; a town outside the exploration
   towns; `towns.parquet` without exactly one row per exploration town; an (`edition`,
   `cd_ibge`) twice; an edition outside 1-40; a drawn town whose `n_draws`, `first_draw` and
   `last_draw` do not add up; a town never drawn that carries a draw; the sum of `n_draws`
   different from the rows of `draws.parquet`; a null cell other than `first_draw` and
   `last_draw` of a town never drawn.

## Manifest notes

Counts only.

- National, both halves (a public list): rows of the file, rows without an edition, rows in
  draws and in other editions; **per draw 001-040** the audit rows, the rows with no town,
  the rows that name several towns, the distinct (state, name) pairs, the pairs matched to a
  municipality, the distinct municipalities, and the pairs unmatched (of which: no state for
  the town); draws with no row; the total unmatched share and the limit; up to 20 unmatched
  (state, normalised name) pairs with the number of draws that name them, so that a later
  fix can be designed (town names of a public list, no person); the rows per other edition
  value; how many of the 27 capitals are in `municipalities`.
- Exploration half only: towns written, of those drawn and never drawn, in an other
  edition, capitals, rows of `draws.parquet`, and the drawn towns by number of draws.

## Identifiers

The audit file holds no person: report titles and unit names are never stored by the acquire.
This build reads only the state, the town name and the edition, and writes town codes.

## Likely to differ on the real file

Towns renamed since 2003 (the file's name against IBGE's 2024 name); a name written with a
space where IBGE has an apostrophe or a hyphen (the normal form drops the mark and keeps the
space, so `D OESTE` and `D'OESTE` differ); a state cell that is empty for a multi-town row.
All of these end as unmatched pairs, counted per draw and listed in the notes; above 5% the
build stops and its profile says how many matched nothing and how many had no state.
