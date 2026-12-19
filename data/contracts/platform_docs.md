# platform_docs

Whole mayoral platforms of the 2016, 2020 and 2024 municipal elections, one row per
candidacy, exploration half only (idea 0050, `research/ideas/0050-ai-written-platforms.md`;
decisions 0001 and 0011). Built by `src/terrain/builds/platform_docs.py`
(`pipeline/build/platform_docs.py`) from the acquires `tse_platforms_<year>_<block>` (2016,
2020 and 2024, blocks a-d of the catalog; the build stops unless a year's four blocks hold
the 26 states once each), `tse_candidates` and `municipalities`.

`platform_segments` holds 2020 and 2024 only, cut into segments. This build adds 2016 and
keeps each platform as one text, which is what word-frequency measures need.

## Folder

`data/derived/platform_docs/<hash>/`: exploration-half rows (both exploration lists) and
`coverage.parquet`. **There is no sealed folder.** The build reads every state file of the
acquires (both halves, as `platform_segments` does), keeps in memory only the PDFs of
exploration-half mayoral candidacies, and writes nothing about any other municipality. A
design registered for the confirmation half needs its own build.

`<hash>` is `content_hash` of the input SHA-256s (each state file of the twelve acquires,
the candidates and municipalities files), the exploration lists' SHA-256s, the years and
the code of the build and of the modules of `platform_segments`.

## Candidacies

As `platform_segments`: mayoral candidacies (`cd_cargo` 11) of the ordinary election
(`cd_tipo_eleicao` 2) of each year, one row per (`year`, `sq_candidato`) (the first
`cd_eleicao` if a candidacy repeats), with `cd_ibge` from `sg_ue` through
`municipalities.cd_tse`. A PDF belongs to a candidacy by (`year`, `sq_candidato`). Its parts
are read in part order; only parts with acquire status `ok` count.

## docs_<year>.parquet

One row per exploration-half mayoral candidacy of the year, sorted by `cd_ibge`,
`sq_candidato`:

| Column | Type | Meaning |
| --- | --- | --- |
| `year` | Int32 | 2016, 2020 or 2024 |
| `cd_ibge` | text | 7-digit IBGE code |
| `sg_uf` | text | state |
| `sg_ue` | text | TSE municipality code, 5 digits (with `sq_candidato`, the key of `tse_candidates` and `tse_results`) |
| `sq_candidato` | text | TSE candidacy number |
| `cd_situacao_candidatura` | text | the candidacy's status code, as the TSE gives it |
| `n_pdfs` | Int32 | the candidacy's PDF members (0 if none) |
| `pages` | Int32 | pages of its readable PDFs |
| `chars` | Int64 | non-space characters of their text |
| `status` | text | `text` (at least 150 non-space characters per page), `no_text`, `unreadable`, `no_pdf`, as `platform_segments` |
| `segments` | Int32 | segments of the platform (0 unless `status` is `text`) |
| `words` | Int32 | words in `text` |
| `headings` | Int32 | heading and title lines the segmenter dropped |
| `bullets` | Int32 | lines of the raw text that open with a bullet glyph or an enumerator |
| `text` | text | the platform's segments (`terrain.platformtext.segments`: headings dropped, sentences under 3 words dropped, ID-shaped digits replaced by `[ID]` and e-mail addresses by `[EMAIL]`), joined by a line break; "" unless `status` is `text` |

The text can hold candidates' and other people's names as the public PDF prints them. It
is read only in memory by explore scripts; no run record may quote it.

## coverage.parquet

Per year, exploration half: `candidacies`, `with_pdf`, the count of each status, `segments`
and `words`. All Int64 but `year` (Int32).

## Checks (the build stops and uploads nothing)

- At most 1% of a year's mayoral candidacies have an `sg_ue` that matches no municipality
  (profile `platform_docs_candidacy_town`).
- At least 80% of a year's PDFs (both halves) match a mayoral candidacy (profile
  `platform_docs_pdf_candidacy`). The bar is 80%, not `platform_segments`' 90%: 2016 is
  new to this rule, and `culture_war_races` matched 14,850 of the 17,262 PDFs of 2016 (86%)
  to candidacies with votes, a narrower set than the candidacies matched here.
- No text holds a run of 11 or more digits or a CPF shape after masking (profile
  `platform_docs_ids`).
- `municipalities.cd_tse` is unique; the acquire files hold only their year.

## Notes

Per year: PDFs and matched PDFs (both halves, counts only), duplicate candidacies,
candidacies with no town, and the exploration half's candidacies by status, segments and
words. Counts only, never a value of the text.
