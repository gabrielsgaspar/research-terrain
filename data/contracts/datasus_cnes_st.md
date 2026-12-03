# datasus_cnes_st

Every health establishment in the Cadastro Nacional de Estabelecimentos de Saúde (CNES),
December of each year 2005-2024, all 27 states, from DATASUS's file transfer service.
Idea 0021 (`research/ideas/0021-brokers-on-the-ballot.md`): the SAMU 192 treatment is the
count of type-42 establishments per municipality and year. Acquired by
`src/terrain/cnes.py`, one target per block of five years:
`pipeline/acquire/datasus_cnes_st_<first>_<last>.py` for 2005-2009, 2010-2014, 2015-2019
and 2020-2024 (38, 57, 71 and 89 MB of source files). The host, folder, states, blocks and
month are in the catalog entry `datasus_cnes_st`; each manifest is
`data/manifests/acquire/datasus_cnes_st_<first>_<last>.json`.

## Download speed

DATASUS limits each FTP connection: from a local session on 2026-12-03, four connections
at once got 10-17 KB/s each, and one connection alone got as little as 3 KB/s. So each
target downloads over 6 connections (`WORKERS`), and a dropped download resumes from the
bytes already written (FTP `REST`). At 10 KB/s per connection the largest block takes
about 25 minutes, and at 3 KB/s about 80 minutes, inside the workflow's 180.

## Source

- `ftp://ftp.datasus.gov.br/dissemin/publicos/CNES/200508_/Dados/ST/`, anonymous FTP
  (HTTP and HTTPS on the same host time out). One file per state and month,
  `ST<UF><YY><MM>.dbc`, from August 2005. The December files 2005-2024 are 540 files,
  254,931,670 bytes (listing of 2026-12-03). Examples: `STAC2412.dbc` 65,525 bytes,
  `STSP2412.dbc` 4.96 MB.
- `.dbc` is DATASUS's compressed DBF: the DBF header, a 4-byte CRC, then the records
  compressed with PKWare DCL implode. `datasus-dbc` (MIT, PyPI) decompresses it; the DBF is
  read by `terrain.cnes.read_dbf`.
- DBF facts seen on four real files (AC 2005, RR 2005, AP 2016, AC 2024): dBASE III
  (version byte 3), 200-208 fields, record length 485-499 bytes, Latin-1 text, no deleted
  records. The field list ends with 0x0D up to 2016 and with 0x00 in 2024, inside a header
  that is padded past the field list; the reader accepts both and checks that the widths
  add up to the record length. The kept columns are present in every year seen: `CNES`
  (C 7), `CODUFMUN` (C 6), `VINC_SUS` (C 1), `TPGESTAO` (C 1), `TP_UNID` (C 2),
  `COMPETEN` (C 6). Their position changes between years, so they are found by name.
- Type 42 is the CNES type of SAMU 192 mobile units: "Unidade Móvel de Nível
  Pré-Hospitalar na Área de Urgência" (Portaria SAS 356/2013), renamed "Unidade de
  Atendimento Pré-Hospitalar Móvel de Urgência" by Portaria SAS/MS 288 of 12 March 2018
  (https://bvsms.saude.gov.br/bvs/saudelegis/sas/2018/prt0288_29_03_2018.html), which keeps
  the code. Each vehicle linked to a team has its own CNES number; reserve vehicles get none.
  Regulation centres are type 76. Type-42 rows in the files read by `terrain.cnes` on
  2026-12-03: AC 2005 1, RR 2005 1, AP 2016 8, AC 2024 34, MG 2010 20 (28,244 rows, 853
  municipality codes: every MG town). Early years likely under-record SAMU vehicles; see
  `data/contracts/samu_panel.md`, "Known limits".
- Licence: public data of the Ministério da Saúde; no named licence was found on the
  transfer service.

## Identifiers: nothing personal is written

ST files hold the CPF or CNPJ of an establishment's owner or maintainer (`CPF_CNPJ`,
`CNPJ_MAN` and others): a physician's office registered to a person carries that person's
CPF. The acquire reads only the six kept columns, in memory, deletes each downloaded file
right after reading it, and never stores it. `CNES` is the establishment's number, not a
person's.

## Output

Under `data/raw/datasus/cnes_st/<first>-<last>/<YYYY-MM-DD>/`, for each block:

`cnes_st_<year>12.csv.gz` (UTF-8, gzip with mtime 0), one per year of the block, one row per
establishment record not marked deleted, in file order (states in the catalog's order):

| column | type | meaning |
| --- | --- | --- |
| `uf` | str | the state of the file (two letters) |
| `cnes` | str | `CNES`, the establishment number |
| `codufmun` | str | `CODUFMUN`, the 6-digit IBGE municipality code (no check digit) |
| `tp_unid` | str | `TP_UNID`, two digits; `42` is a SAMU mobile unit |
| `competen` | str | `COMPETEN`, `YYYYMM` |
| `vinc_sus` | str | `VINC_SUS`, linked to SUS (1) or not (0) |
| `tpgestao` | str | `TPGESTAO`, management level (M, E, D, S) |

`source_files.json`: one record per source file: `name`, `bytes`, `sha256`, `modified`
(the server's MDTM) and `rows`.

## Checks (nothing is uploaded unless all pass)

- Every listed file is on the server; each download has the size the server gives
  (`SIZE`). A dropped link reconnects; a file that fails more than 8 times stops the run.
- Each file decompresses; its DBF header is whole, its field widths add up to the record
  length, it has every kept column, its records fit in the file, and it has at least one
  record.
- Per year, at most 1% of rows may fail each of three checks, or the run stops after
  writing a profile (decision 0016): `cnes_state` (the code's first two digits are not the
  file's state: `inconsistent`), `cnes_month` (`COMPETEN` is not December of the year:
  `outside_window`) and `cnes_codes` (`CODUFMUN` is not 6 digits or `TP_UNID` not 2:
  `unparseable`).
- Unchanged: the source record holds the folder URL, the latest file date, the SHA-256 of
  the listing (name, size and date of every file), the total bytes, the file count and the
  SHA-256 of `terrain/cnes.py`. If the newest manifest has the same record, nothing is
  downloaded and the status is `unchanged`; a code change gives a new acquire.
- Manifest notes: per year, rows, type-42 rows and distinct municipality codes. Counts only.
