# camara_speeches

Speech metadata of every federal deputy who sat in legislatures 54 to 57, from the
Câmara dos Deputados open data API, 2011-02-01 to 2024-12-31. Idea 0035
(`research/ideas/0035-disasters-in-the-base.md`). Never the transcript.

Four acquire targets, one per legislature, so each run stays well inside the
data-pipeline job's 180 minutes: `pipeline/acquire/camara_speeches_54.py` to
`camara_speeches_57.py`. Each is a thin entry point to `terrain.camara_speeches.run`.
All four read the catalog entry `camara_speeches`; each manifest's `dataset` is its
target name (`camara_speeches_54`, ...).

## Source

- `GET deputados?idLegislatura=<n>&itens=100&pagina=<p>&ordem=ASC&ordenarPor=id`: the
  deputies who sat in the legislature. A deputy appears once per party or state spell;
  ids are deduplicated. At least 513 distinct deputies, or the acquire stops.
- `GET deputados/{id}/discursos?dataInicio=<first>&dataFim=<last>&itens=100&pagina=<p>&ordenarPor=dataHoraInicio&ordem=ASC`:
  the deputy's speeches in the legislature's window (below). 100 per page; the next
  page exists while the body's `links` has `rel: next`. The server states the total
  in `X-Total-Count`.

| Legislature | Window |
| --- | --- |
| 54 | 2011-02-01 to 2015-01-31 |
| 55 | 2015-02-01 to 2019-01-31 |
| 56 | 2019-02-01 to 2023-01-31 |
| 57 | 2023-02-01 to 2024-12-31 (the design's years end in 2024) |

Each window is at most 4 years, the API's limit. The windows do not overlap, so no
speech is fetched twice.

## Client

At most 3 requests in flight. A 429, 5xx, network or JSON error is retried up to 5
times, waiting 5, 10, 20, 40 and 80 s (or the server's `Retry-After`, at most 120 s);
any other HTTP error stops the acquire. The User-Agent, `research-terrain-acquire/1.0`,
names the project and no person (on 2026-12-07 the server answered 403 to a User-Agent
with a parenthesised comment). Time: about 2.5 s a page; legislature 54 lists 671
distinct deputies (872 rows) and a legislature has roughly 70,000 to
100,000 speeches (the 2003-2010 probe found 22,600 a year), so about 1,500 requests,
some 25 minutes with 3 in flight (about 65 minutes one at a time). The acquire stops
with an error past 160 minutes, before the job's limit.

## Files

Under `data/raw/camara/speeches/leg<n>/<date>/`.

`speeches.parquet`, one row per speech, sorted by deputy and start time:

| Column | Type | Meaning |
| --- | --- | --- |
| `deputy_id` | int | the Câmara's deputy id |
| `legislature` | int | 54 to 57 |
| `dt_start` | text | `dataHoraInicio` as sent (`2011-02-15T19:34`) |
| `date` | date | its date |
| `year` | int | its year |
| `event_id` | text | the last part of `uriEvento`; empty if none |
| `phase` | text | `faseEvento.titulo` (session phase, e.g. `Pequeno Expediente`) |
| `speech_type` | text | `tipoDiscurso` |
| `keywords` | text | `keywords`, the Câmara's indexing terms, as sent; empty if none |
| `summary` | text | `sumario`, the official one-line summary; empty if none |

`deputies.parquet`, one row per listed deputy: `deputy_id`, `legislature`, `speeches`
(the speeches kept, 0 included).

## Checks

- At least 513 distinct deputies listed.
- A deputy whose speeches differ in number from `X-Total-Count` is fetched once more;
  if more than 1% of the deputies still differ, the acquire stops.
- A speech whose date does not read, or falls outside the window, is dropped; above 1%
  of the rows the acquire stops.
- Exact duplicate rows (paging can repeat a row when two speeches share a start time)
  are dropped; above 1% of the rows the acquire stops.
- A legislature whose folder already holds a manifest is not fetched again
  (`unchanged`).

Each stop writes its row counts with `terrain.profile.write_profile`. Nothing is
uploaded unless every check has passed.

## Manifest notes

Legislature, window, deputy rows listed and distinct deputies, deputies with zero
speeches, speeches, speeches per year, empty keywords and summaries, rows dropped by
each check, deputies whose count still differs, and minutes taken.

## Identifiers

Deputies are public officials; only their numeric Câmara id is stored, no name. The
keywords and summaries are the Câmara's own public indexing of public speeches. No CPF
or voter id is read or written.
