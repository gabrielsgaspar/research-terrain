# platform_segments

Mayoral platforms of the 2020 and 2024 municipal elections, cut into segments
of one or two sentences, split by half (idea 0020, decisions 0001, 0011 and
0018). Built by `src/terrain/builds/platform_segments.py` (text rules in
`src/terrain/platformtext.py`) from the acquires `tse_platforms_<year>_<block>`
(2020 and 2024, blocks a-d of the catalog; the build stops unless a year's four
blocks hold the 26 states once each), `tse_candidates` and `municipalities`.

## Folders

- `data/derived/platform_segments/<hash>/`: exploration-half rows (both
  exploration lists) and `coverage.parquet`.
- `sealed/outcomes/platform_segments/<hash>/`: every other row, the same files
  but `coverage.parquet`. The build creates them there and never reads them.

`<hash>` is `content_hash` of the input SHA-256s (each state file of the two
acquires, the candidates and municipalities files), the exploration lists'
SHA-256s, the years and the code of the build, `terrain.platforms`,
`terrain.platformtext` and the helpers it imports.

## Candidacies

Mayoral candidacies (`cd_cargo` 11) of the ordinary election
(`cd_tipo_eleicao` 2) of each year, one row per (`year`, `sq_candidato`) (the
first `cd_eleicao` if a candidacy repeats), with `cd_ibge` from `sg_ue` through
`municipalities.cd_tse`. A PDF belongs to a candidacy by (`year`,
`sq_candidato`). Its parts are read in part order; only parts with acquire
status `ok` count.

`candidacies.parquet`, sorted by `year`, `cd_ibge`, `sq_candidato`:

| Column | Type | Meaning |
| --- | --- | --- |
| `year` | Int32 | 2020 or 2024 |
| `cd_ibge` | text | 7-digit IBGE code |
| `sg_uf` | text | state |
| `sq_candidato` | text | TSE candidacy number |
| `cd_situacao_candidatura` | text | the candidacy's status code, as the TSE gives it |
| `n_pdfs` | Int32 | the candidacy's PDF members (0 if none) |
| `pages` | Int32 | pages of its readable PDFs |
| `chars` | Int64 | non-space characters of their text |
| `status` | text | `text` (at least 150 non-space characters per page), `no_text` (readable, fewer), `unreadable` (every PDF `encrypted`, `unreadable` or `timeout`), `no_pdf` |
| `segments` | Int32 | segments written (0 unless `status` is `text`) |

## Segments

`segments_<year>.parquet`, one row per segment of a platform with `status`
`text`, in the order of the text:

| Column | Type | Meaning |
| --- | --- | --- |
| `year` | Int32 | |
| `cd_ibge` | text | |
| `sq_candidato` | text | |
| `seg` | Int32 | 1, 2, ... within the candidacy |
| `key` | text | SHA-256 of the text with spaces collapsed, in capitals, cut at 600 characters (labels are stored by key, decision 0018) |
| `words` | Int32 | words in `text` |
| `text` | text | the segment, at most 600 characters, ID-shaped digits replaced by `[ID]` and e-mail addresses by `[EMAIL]` |

The segmentation rules are in the docstring of `src/terrain/platformtext.py`:
units end at blank lines, page breaks, end punctuation and bullets or
enumerators; capital-letter headings of at most 10 words are dropped (unless
most of the text is in capitals); units split into sentences; sentences under
3 words or 15 non-space characters are dropped; one under 8 words is joined
with the next; a segment over 600 characters is cut at a space.

## Coverage

`coverage.parquet` (derived only): exploration-half counts per `year` and
state (`uf`), and per year over all states (`uf` = `all`): `candidacies`,
`with_pdf`, the count of each status (`text`, `no_text`, `unreadable`,
`no_pdf`), `pdfs`, `pages`, `segments`. All Int64 but `year` (Int32) and `uf`.

## Checks (the build stops and uploads nothing)

- At most 1% of a year's mayoral candidacies have an `sg_ue` that matches no
  municipality.
- At least 90% of a year's PDFs match a mayoral candidacy.
- No segment holds a run of 11 or more digits or a CPF shape after masking. Each
  segment is masked twice: on the PDF's text, and again after lines are joined and
  spaces collapsed (an ID split by extra spaces or a line break escapes the first mask).
- `municipalities.cd_tse` is unique; the acquire files hold only their year.

## Notes

Per year, both halves: PDFs, matched and unmatched PDFs, candidacies by
status, headings and short sentences dropped, segments cut, texts in
capitals, duplicate candidacies, candidacies with no town, and the
exploration half's segments and distinct keys; then the exploration half's
totals by status. Counts only.
