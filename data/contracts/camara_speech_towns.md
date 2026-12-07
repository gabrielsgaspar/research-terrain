# camara_speech_towns

The towns named in Câmara speech metadata, per deputy and year, exploration half only.
Idea 0035 (`research/ideas/0035-disasters-in-the-base.md`, sections "Speech data" and
"Design"). Built by `src/terrain/builds/camara_speech_towns.py` through
`pipeline/build/camara_speech_towns.py`; written to
`data/derived/camara_speech_towns/<hash>/`, where `<hash>` is `content_hash` of the
input SHA-256s, the two exploration lists' SHA-256s, the build's constants and the code
of the build and of every `terrain` module it takes code from (`municipalities` for
`normalise_name`, `place_outcomes`, `polling_place_tenure`, `cell_outcomes`).

## Inputs

- `camara_speeches`, the four acquires `camara_speeches_54` to `camara_speeches_57`
  (`speeches.parquet` of each): `deputy_id`, `legislature`, `dt_start`, `event_id`,
  `phase`, `speech_type`, `year`, `keywords`, `summary`.
- `municipalities` (`municipalities.parquet`): `cd_ibge`, `uf`, `name_ibge`.
- The two exploration lists (`terrain.explore`); their union is the exploration half.

## Town tags (the rules of idea 0035)

A speech names a town when its keywords or its summary give a town name with a state,
in one of the three official forms:

- keywords, older years: the token `MUNICÍPIO`, then the name, then the state, as
  separate tokens (`..., MUNICÍPIO, UNAÍ, MG.`);
- keywords, recent years: a token `<name> (<state code>)` (`Alegrete (RS)`);
- summaries: `Município de <name>` followed by `, Estado de <state>` (or `, no Estado
  de`), ` (<code>)`, `, <code>`, `-<code>` or `/<code>`
  (`no Município de São Miguel do Iguaçu, Estado do Paraná`), or `Município <adjective>
  de <name>` (`no Município gaúcho de Passo Fundo`).

Keywords are split on commas, semicolons and line breaks. The state is read from its
code, its name or its adjective (gaúcho = RS; the full list is `STATE_ADJECTIVES` in
the build). In a summary a name is a run of capitalised words joined by spaces, `de`,
`da`, `do`, `das`, `dos`, `del` or `d'`; "e" never joins, so `Município de A e B` is
not one name. "MUNICÍPIO" with no state after it (a subject heading, such as FPM) is
not counted.

A (name, state) pair matches an IBGE code only by exact equality with
(`normalise_name(name_ibge)`, `uf`): upper case, no accents, apostrophes and hyphens as
spaces. Two municipalities with the same state and normalised name stop the build. A
speech that names the same town twice counts once.

## Columns of `towns.parquet`

One row per deputy, exploration-half town and year with at least one speech naming the
town. Sorted by `deputy_id`, `cd_ibge`, `year`.

| Column | Type | Meaning |
| --- | --- | --- |
| `deputy_id` | int | the Câmara's deputy id |
| `cd_ibge` | text | 7-digit IBGE code, in an exploration list |
| `year` | int | 2011 to 2024, the speech's year |
| `speeches` | int | speeches of the deputy in the year that name the town |

## Columns of `deputy_years.parquet`

One row per deputy and year with at least one speech: `deputy_id`, `year`, `speeches`
(all speeches, whatever they name). No town.

## Checks the build enforces

- Exactly the four acquires `camara_speeches_54` to `_57`, each file matching the
  SHA-256 in its manifest.
- Rows with no deputy or a year outside 2011-2024 are dropped; above 1% of the rows the
  build stops (profile `camara_speech_towns_key`). Exact duplicate rows are dropped and
  counted.
- No (deputy, town, year) or (deputy, year) twice; every `cd_ibge` in the exploration
  half; columns as above.

Nothing is uploaded unless every check has passed. No sealed folder is created or read:
rows of towns outside the exploration lists are never written anywhere. An owner build
adds the confirmation half later.

## Manifest notes

Speeches read, rows dropped, and per year: speeches, speeches with at least one town
and state (`with_town_state`, and its share of speeches), speeches with at least one
of those matched (`matched`, and its share of `with_town_state`: the number gate g2 of
idea 0035 reads), and the (name, state) strings and strings matched. Then the same over
all years, the 10 most frequent unmatched (state, normalised name) strings, and the
matched (speech, town) pairs and exploration-half rows. These are measurement counts
over all speeches; no shock, money or vote is attached.
