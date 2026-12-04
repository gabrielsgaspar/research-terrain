# culture_war_races

One row per finalist of the two-finalist mayoral races of 2016 and 2020, with the
culture-war content of the finalist's platform and of the rivals' platforms at the same
election (e) and at the next one (e+4). Idea 0024
(`research/ideas/0024-culture-war-normalisation.md`), decisions 0001, 0011 and 0017. Built by
`src/terrain/builds/culture_war_races.py` (`pipeline/build/culture_war_races.py`).

## Inputs

- `tse_platforms_<year>_<block>` (acquires, `data/contracts/tse_platforms.md`) for 2016, 2020
  and 2024, four blocks each: the text of every platform PDF, both halves. Columns read:
  `year`, `uf`, `sq_candidato`, `part`, `pages`, `chars`, `status`, `text`.
- `tse_results` (build): `candidate_votes_<year>.parquet` for 2016, 2020 and 2024,
  `turnout_<e>.parquet` for 2016 and 2020.
- `tse_candidates` (build): `candidates.parquet` (party, CPF and título as link keys, in
  memory only).
- `tse_parties` (build): `coalitions_2020.parquet` and `coalitions_2024.parquet`
  (federations at e+4).
- `mayor_incumbency_panel` (build): `panel_2016.parquet` and `panel_2020.parquet`, read
  only to check that the rows are the same.
- The two exploration lists (`data/derived/split/`).

## Rows

The finalists are found with `mayor_incumbency_panel`'s code (main election, deciding round,
valid votes, ties by `sq_candidato`; races whose finalists lack a party or share one are left
out), keeping each finalist's `sq_candidato` in memory to find its platform. The build stops
unless the exploration half's (`cd_ibge`, `party`, `margin`) rows are exactly the panel's.

**Runners** of a year are its round-1 mayoral candidacies with votes above 0 (the incumbency
panel's runners).

**A platform.** A candidacy's PDFs join it by `sq_candidato` (leading zeros ignored). Its
status and segments follow `terrain.builds.platform_segments`: `text` (at least 150
non-space characters per page of its readable parts), `no_text`, `unreadable` (no part could
be read) or `no_pdf`; only a `text` platform is cut into segments
(`terrain.platformtext.segments`). A segment is culture-war if the keyword rule
`terrain.culturewar` finds a theme in it.

**Rivals at e** (`rivals_now_*`): the runners of e in the town other than the finalist's own
candidacy whose party differs from the finalist's (a runner without a party counts as a
rival).

**Rivals at e+4** (`rivals_next_*`): the runners of e+4 in the town whose party group is not
the finalist's: both followed with `mayor_incumbency_panel`'s rule (the finalist's party
through `terrain.parties` mergers to e+4; a federation's parties at e+4 count as one), and
leaving out the finalist themself (the same CPF or título in the town, in memory). A runner
without a party counts as a rival. Null where the town had no round-1 mayoral election at e+4
(`held_next` false).

## Columns of `races_<e>.parquet`

| Column | Type | Meaning |
| --- | --- | --- |
| `election` | int | e (2016 or 2020) |
| `cd_ibge` | text | 7-digit IBGE code |
| `party` | text | the finalist's `nr_partido` at e |
| `round` | int | 1 or 2: the deciding round |
| `margin` | float | (the finalist's votes - the other finalist's) / valid votes of the deciding round |
| `win` | bool | `margin` > 0 |
| `fin_status` | text | the finalist's platform: `text`, `no_text`, `unreadable` or `no_pdf` |
| `fin_segments` | int | its segments (0 unless `text`) |
| `fin_cw_segments` | int | its culture-war segments |
| `fin_cw_themes` | text | the themes found, comma-separated in `terrain.culturewar.THEMES` order; "" if none |
| `rivals_now_candidacies` | int | rivals at e |
| `rivals_now_text` | int | of them, platforms with status `text` |
| `rivals_now_segments` | int | their segments, summed |
| `rivals_now_cw_segments` | int | their culture-war segments, summed |
| `rivals_now_cw_platforms` | int | rivals with at least one culture-war segment |
| `held_next` | bool | the town had a round-1 mayoral election at e+4 |
| `rivals_next_candidacies`, `rivals_next_text`, `rivals_next_segments`, `rivals_next_cw_segments`, `rivals_next_cw_platforms` | int | the same for the rivals at e+4; null where `held_next` is false |

Shares are left to the reader: for example the rivals' culture-war share at e+4 is
`rivals_next_cw_segments / rivals_next_segments` where `rivals_next_segments` > 0.

## `coverage.parquet` (derived only)

Exploration half, one row per year (2016, 2020, 2024): `candidacies` (runners), `with_pdf`,
`text`, `no_text`, `unreadable`, `no_pdf`, `segments`. Counts only.

## Output and split

Rows of exploration-half municipalities (either list) go to
`data/derived/culture_war_races/<hash>/`; every other row only to
`sealed/outcomes/culture_war_races/<hash>/`, which the build creates in and never reads.
`<hash>` is `content_hash` of the sorted input SHA-256s, the two lists' SHA-256s, the
elections and years, and the source of this build and of every module it imports that decides
what it writes (`terrain.culturewar`, the platform modules and the two panels' modules).

## Checks the build enforces

Each raises `BuildError` with counts only, before anything is uploaded.

1. The acquires: every year (2016, 2020, 2024) has a manifest for each of the four blocks,
   each holds exactly its states' files, and the blocks hold the 26 states once each.
2. A year's files holding another year.
3. Fewer than 50% of a year's runners (both halves) with a platform PDF (profile
   `platform_runner_pdf`): a join that matched nothing.
4. Two PDFs whose candidacy numbers differ only in leading zeros.
5. The exploration half's rows differ from `mayor_incumbency_panel`'s (a row missing or
   added, or a margin differing by more than 1e-9; profile `panel_rows`).
6. Columns other than the table above; an 11-, 12- or 14-digit number in a text column; a
   count below 0; more culture-war segments than segments.

## Manifest notes

Per year (both halves unless marked): PDFs, PDFs joined to a runner, runners, runners with a
PDF, runners by status, and the exploration half's coverage counts. Per election, exploration
half, treatment side only: finalists, finalists with text, finalists with a culture-war
segment and per theme, races, races with exactly one culture-war finalist (in all and at
|margin| <= 0.135), races with two; and rows of both halves, finalists with neither CPF nor
título, and rivals at e+4 without a party. No count of the rivals' culture-war content and no
text is written to the notes.
