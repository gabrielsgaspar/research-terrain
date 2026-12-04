# tse_platforms

The text of every platform (proposta de governo) PDF the TSE publishes for a
municipal election year, one acquire target per year and block of states
(`pipeline/acquire/tse_platforms_<year>_<block>.py`, logic in
`src/terrain/platforms.py`), idea 0020. Years: 2020 and 2024; 2016 added for
idea 0024 with the same blocks and code.

## Blocks

The TSE server gives about 0.7 MB/s, so a whole year (about 10 GB) took over
the workflow's 180 minutes (runs 47185808559 and 47185817292, 2026-12-03).
The 26 states are split into four blocks of about 2.6 GB each (HEAD sizes of
2026-12-03), each its own target, so each job takes about an hour. Decided by
the planner under Gabriel's delegation of 2026-12-03:

| Block | States |
| --- | --- |
| a | ES, MG, MS, MT, PE, RR |
| b | AL, AP, CE, PI, SP, TO |
| c | AC, AM, BA, GO, MA, PB, RJ |
| d | PA, PR, RN, RO, RS, SC, SE |

The blocks are in the catalog entry (`platforms.blocks`); every state is in
exactly one. The builds take a year's four block manifests together and stop
unless they hold the 26 states once each.

## Source

`proposta_governo_<year>_<UF>.zip` for the 26 states in the catalog entry
`tse_platforms` (`platforms.url`, `years`, `blocks`). Each zip holds one PDF
per candidacy and part, named `<year><UF><SQ_CANDIDATO>_<part>.pdf` (2024) or
one PDF per candidacy named `<year><UF><SQ_CANDIDATO>.pdf` (2016 and 2020, read as part
1), in a folder named after the state. In municipal years these are the
mayoral candidacies.

The zips are not stored. Each is downloaded (with the shared resumable
download), read member by member and deleted before the next.

## Files

Under `data/raw/tse/platforms/<year>/<block>/<YYYY-MM-DD>/` (a suffix `-2`, `-3`
when the folder exists), for the block's states:

- `platforms_<year>_<UF>.parquet`, one per state, zstd, sorted by `member`.
- `zips.json`: per state, the zip's `url`, `bytes` and `sha256`.

## Columns of `platforms_<year>_<UF>.parquet`

One row per PDF member whose name matches the pattern above (case of `.pdf`
ignored).

| Column | Type | Meaning |
| --- | --- | --- |
| `year` | Int32 | the year of the zip |
| `uf` | text | the state of the zip |
| `member` | text | the member's name in the zip |
| `sq_candidato` | text | SQ_CANDIDATO from the name, digits as written |
| `part` | Int32 | the part number from the name (`_01` is 1; 1 when the name has none, as in 2020) |
| `pdf_bytes` | Int64 | the PDF's size |
| `pdf_sha256` | text | the PDF's SHA-256 |
| `pages` | Int32 | pages in the PDF (0 unless `status` is `ok`) |
| `pages_read` | Int32 | pages whose text was extracted, at most 300 |
| `pages_failed` | Int32 | of those, pages whose extraction failed (their text is "") |
| `chars` | Int64 | non-space characters of `text` |
| `status` | text | `ok`, `encrypted` (cannot be opened with the empty password), `unreadable` (pypdf cannot open it) or `timeout` (over 120 seconds) |
| `text` | text | the pages' text, joined by a form feed (`\f`); "" unless `ok`; valid UTF-8 with no NUL character |

A scanned PDF is `ok` with little or no text. Whether a platform has
extractable text is decided by the build `platform_segments`, not here.

## Checks (the acquire stops and uploads nothing)

- Every state zip answers HEAD with a Content-Length, and the download has
  that size; the zip opens.
- Every state of the block has at least one PDF; the block has at least
  `platforms.min_pdfs` (3,000; each block has 3,600 to 4,900).
- At most 10% of the block's PDFs are `encrypted`, `unreadable` or `timeout`.

## Notes in the manifest

The year, block and its states, the extractor's version, the page cap and
time limit, then per state and in total: `pdfs`, `pages`, `text_dense` (PDFs with at least 150 non-space
characters per page), the count of each status, `pages_capped`,
`pages_failed`, `duplicate_sq_part`, `name_other_state` and `other_<ext>`
(members that are not platform PDFs, by extension). Counts only, never a
value of the text.

## Idempotence

The sources record each zip's URL, Last-Modified, ETag and size, with the
SHA-256 of `src/terrain/platforms.py` and the pypdf version. A run whose sources
equal the latest manifest's is `unchanged` and downloads nothing; a change in
any zip, the code or pypdf gives a new dated folder.

## Personal identifiers

The PDFs are public platforms. Their text can hold candidates' names and, on
some covers, CPF-shaped numbers. The raw text is read only by builds (the
`terrain-build` account); `platform_segments` masks ID-shaped digits before
anything reaches `data/derived/`.
