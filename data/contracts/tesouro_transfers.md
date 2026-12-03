# tesouro_transfers

The constitutional transfers from the Union to municipalities, as published by the Tesouro
Nacional on Tesouro Transparente: "Transferências Constitucionais para Municípios" (CKAN
dataset `af4e7c47-2132-4d9a-bd7c-34e28a210b03`, licence ODbL). Idea 0017 reads the rural land
tax (ITR) rows from them. Generic acquirer, one catalog entry and script per batch:
`tesouro_transfers_<year>` (`pipeline/acquire/tesouro_transfers_<year>.py`).

## Source and batches

The dataset is a list of CSV files (checked on 2026-12-03 through the CKAN API, `package_show`):

- one file per year for 1997 to 2015, about 55 MB each from 2007;
- one file for January to July 2016 (about 33 MB);
- one file per month from August 2016 to October 2026, about 5 to 7 MB each.

Idea 0017 needs ITR from 2007 (the five years before the 2012 election) on, so the catalog takes
2007 to 2026: 135 files, about 1.16 GB by CKAN's sizes, in 20 batches of 51 to 74 MB, one per
year (2016 holds the January-July file and the five monthly files). A batch is small enough for
one workflow run on this slow server.

Each file in the catalog has an explicit `name:` (the CKAN resource name, with `.csv`, then the
first 8 characters of the resource id), because some CKAN names repeat and some lack `.csv`:

- no file is named for 2020-09, 2022-08, 2024-01, 2025-01 or 2026-01;
- two files share each of the names 2020-07, 2020-12, 2023-03, 2023-12, 2024-12 and 2025-12;
- the names for 2022-11 to 2023-03 lack `.csv`.

A file's name is only a label: the build keys every row on the year and month columns inside
the file (planner's decision, 2026-12-03, decided by the planner under Gabriel's delegation of
2026-12-03). It stops when two rows for the same municipality, month and item disagree, and it
reports the months with no rows. So a file named for one month that holds another, a repeated
file, or a missing name is found by the build, not assumed away here.

## The server

`www.tesourotransparente.gov.br/ckan/.../download/...`:

- sends no Content-Length; it sends `Content-Range: bytes 0-<n-1>/<n>` on a plain 200 (HEAD and
  GET alike, with the same ETag and Last-Modified). So every file is declared
  `complete_by: content_range`: the expected size is that total, and the file must have exactly
  that many bytes;
- answers `Range: bytes=<offset>-` with 206, so a dropped download resumes. It ignores the end
  of a closed range (`bytes=0-2999` streams the whole file), which the acquirer never asks for;
- is slow (7 to 40 KB/s measured from outside GitHub on 2026-12-03) and drops connections
  often, so every batch sets `max_failures: 100` (each drop or bad resume is one failure; the
  acquirer's bound is 200). At 7 KB/s a 55 MB yearly file takes over 2 hours, close to the
  workflow's 180-minute limit; the speed from GitHub's runners is not known yet.

## Files

Under `data/raw/tesouro/transfers/<year>/<YYYY-MM-DD>/`, the CSV files of that batch as served.

## Format (checked 2026-12-03; labels and counts only)

The first 3 KB of each of the 134 files were read (header, and the UF, year, month and item of
the first data row):

- 132 headers are `Município;UF;ANO;Mês;1º Decêndio;2º Decêndio;3º Decêndio;Item
  transferência;Transferência;`. The three "Decêndio" columns are the amounts paid in each
  ten-day period of the month.
- `Transferencia_Mensal_Municipios_201805` has no `Transferência` column.
- `Transferencia_Mensal_Municipios_202108` writes `Ano` for `ANO`, and its first row's month is
  `8`, not `08`. Its catalog check asks for `Ano`; the build must read both spellings and
  unpadded months.
- Every file starts with Acre (`AC`). The first row's month is often not the month in the
  file's name: September 2020 and August 2022 start files named for other months, three files
  start with March 2023 and two with July 2020, and no file starts with October 2022. Which
  months a file holds is for the build to find (it keys on `ANO` and `Mês`).
- Latin-1, `;`-separated, every line ending in `;`; amounts use a decimal point.
- The monthly file named for October 2020 has 102,409 data rows.

## Facts found by the first real builds (2026-12-03; months, counts and shapes only)

From the `landowner_mayor_panel` runs 47208329364 and 47210365545 and a probe of the source
(whole files of 2021-08, 2022-07 to 2022-11, 2023-03 to 2023-05 and 2023-12; the CKAN package
listing). No amount was printed.

- **ITR sub-labels:** `ITR`, `FUNDEB` and `AJUSTE FUNDEB` (2,048 rows in the 2020-01 file).
- **`-` for an empty amount:** the 2021-08 file writes `-` in 3,687 ten-day cells of ITR rows.
- **Names one month late:** CKAN's resource names (and so the catalog's file names) are often
  one month after the data's month. The files named 202209 and 202210 hold 2022-08 and 2022-09;
  the one named 202305 holds 2023-04; one of the two named 202312 holds 2023-11.
- **October 2022 is not published:** none of the dataset's 146 resources holds 2022-10. The
  resource named 202211 (created 2023-03-30) holds 2022-11.
- **Three copies of 2023-03:** resource `1e7f22f4` (created 2023-03-30, 57,255 rows), `e3a5dd79`
  (named 202304, created 2023-04-04, 76,727 rows) and `7aadd080` (named 202303, re-published
  2025-01-14, 76,727 rows). The last two agree; the first differs from both for every
  municipality.
- **Names:** 90 of the 5,600 (UF, name) pairs of the files match neither the IBGE nor the TSE
  name: old spellings (`CE:ITAPAGE`, `MG:BRASOPOLIS`) and names written without the apostrophe
  (`GO:SAO JOAO DALIANCA`).

## Checks (the acquire stops and uploads nothing)

For every file: the size equals the Content-Range total; it decodes as Latin-1; its header has
`Município`, `UF`, `ANO` (`Ano` in the August 2021 file), `Mês` and `Item transferência`; it
has at least 20,000 data rows.

## What the build does (idea 0017's panel)

The ITR series per municipality and year is built from the ITR rows (the item labels are fixed
in that build's code and contract), keyed on `ANO` and `Mês` inside the files, matched to IBGE
codes by name and UF through the `municipalities` build. It stops if more than 1% of
municipality names stay unmatched, and on conflicting duplicates
(`data/contracts/landowner_mayor_panel.md` has the rules).

## Personal identifiers

None: transfers to municipalities.
