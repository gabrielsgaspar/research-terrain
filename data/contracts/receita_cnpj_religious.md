# receita_cnpj_religious

Every religious establishment in the Receita Federal's CNPJ registry, from one monthly
snapshot of its open data. Idea 0022 (`research/ideas/0022-churches.md`): the outcome is the
number of religious establishments opened per municipality and year. Acquired by
`src/terrain/cnpj.py` through `pipeline/acquire/receita_cnpj_religious.py`; the share,
folder, file counts and floors are in the catalog entry `receita_cnpj_religious`; the
manifest is `data/manifests/acquire/receita_cnpj_religious.json`.

## Source

- The Receita's public Nextcloud share, `https://arquivos.receitafederal.gov.br`, read over
  WebDAV (`public.php/webdav/`, the share token as user, no password; the same token is in
  the share's public link). Folder `Dados/Cadastros/CNPJ/<YYYY-MM>/`, one per month
  (2023-05 to 2026-11 on 2026-12-03). The acquire takes the newest month whose folder holds
  every wanted file at a size above zero.
- Files read: `Empresas0-9.zip` (1,455,433,782 bytes in 2026-11), `Estabelecimentos0-9.zip`
  (5,461,217,857 bytes; part 0 alone 2,321,438,760) and `Municipios.zip` (43,443). Each zip
  holds one member: `;`-separated, every field in double quotes, Latin-1, no header.
- Layout (Receita, "Dados Abertos do CNPJ"; checked on 2026-12-03 on the first 14 MB of
  `Estabelecimentos1.zip`, 225,741 rows, all with 30 fields, and the first 5 MB of
  `Empresas1.zip`, 297,431 rows, all with 7 fields; no identifier printed):
  - Empresas: CNPJ básico (8 digits), razão social, natureza jurídica (4 digits),
    qualificação do responsável, capital social, porte, ente federativo.
  - Estabelecimentos: CNPJ básico, ordem (4), DV (2), matriz (1) or filial (2), nome
    fantasia, situação cadastral (01 nula, 02 ativa, 03 suspensa, 04 inapta, 08 baixada),
    date of the situação, its reason, city abroad, country, data de início de atividade
    (YYYYMMDD), main CNAE (7 digits), secondary CNAEs (comma-separated), five address
    fields, CEP, UF, Receita municipality code (4 digits), two phones, fax, e-mail,
    situação especial and its date.
  - Municipios: Receita code (4 digits), name in capitals without accents; 5,572 rows,
    including 9707 EXTERIOR.
- Natureza 3220 is "Organização Religiosa" (`Naturezas.zip`, checked 2026-12-03). It exists
  since Lei 10.825/2003; churches founded before registered as associations (3999), which is
  why CNAE 9491-0/00 is the second rule. In the 14 MB of establishments read, 0.6% of rows
  had main CNAE 9491000.
- Byte ranges: the share honours them from a local session but ignored them from a GitHub
  runner (run 47214600128 stopped on "the server ignored the byte range" at the first
  file). So each file is downloaded whole, over one connection, and must arrive with its
  Content-Length and listed size; four files are read at once (`WORKERS`). A file whose
  stream drops is read again from its start, at most three times in all (`MAX_FILE_TRIES`).
- Speed: from a local session on 2026-12-03 the share gave about 75 KB/s per connection and
  0.6 MB/s over 8 or 12 at once (the local link was the cap). GitHub runners fetched
  DATASUS's gov.br host about 10 times faster than the local session.
- Licence: federal open data (Decreto 8.777/2016); the Receita names no other licence.
- Fallback: Base dos Dados, `basedosdados.br_me_cnpj` (BigQuery), built from the same files.

## What is read and what is written

No source file is stored, not even on the runner's disk: each zip is unzipped as it
arrives (`terrain.cnpj.stream_lines`: the local header, the deflated member, then the
central directory, against which the member's CRC-32 and sizes are checked; zip64 and data
descriptors are read).

1. Pass A reads every Empresas file. It keeps the companies of natureza 3220 with their
   names, and every company's (CNPJ básico, natureza) as two compact arrays in memory
   (about 66 million companies, 6 bytes each).
2. Pass B reads every Estabelecimentos file and keeps an establishment if its company is of
   natureza 3220 or its main or a secondary CNAE is 9491000. A cheap byte test picks
   candidate lines; each is then split into fields and checked. The natureza of a company
   found only by CNAE comes from pass A's arrays.

The source files hold addresses, phones, e-mails and the legal names of individual
entrepreneurs (which carry a person's name and sometimes a CPF). None is written.

Under `data/raw/receita/cnpj_religious/<YYYY-MM>/<YYYY-MM-DD>/` (`<YYYY-MM>` the snapshot):

`religious_establishments.csv.gz` (UTF-8, gzip mtime 0), one row per establishment, sorted:

| column | meaning |
| --- | --- |
| `cnpj_sha256` | SHA-256 of the 14-digit CNPJ (básico, ordem, DV) |
| `basico_sha256` | SHA-256 of the 8-digit CNPJ básico (one per organization) |
| `matriz_filial` | `1` head office, `2` branch |
| `situacao` | situação cadastral, as in the file (`08` closed) |
| `data_situacao` | its date, YYYYMMDD as in the file |
| `motivo_situacao` | its reason code |
| `data_inicio` | data de início de atividade, YYYYMMDD as in the file |
| `cnae_principal` | main CNAE, 7 digits |
| `cnae_9491_secundaria` | `1` if 9491000 is among the secondary CNAEs, else `0` |
| `uf` | state letters (`EX` abroad) |
| `municipio_rf` | Receita municipality code, 4 digits |
| `natureza` | natureza jurídica of the company (empty if it has no Empresas row) |
| `nome_fantasia` | trade name, for natureza 3220 only (else empty), scrubbed |

`religious_organizations.csv.gz`, one row per natureza-3220 company: `basico_sha256`,
`natureza`, `porte`, `razao_social` (scrubbed).

`municipios.csv`: `municipio_rf`, `nome`, as in `Municipios.zip`.

`source_files.json`: per source file, its name, bytes, SHA-256, date, ETag, unzipped bytes,
lines read, rows kept, lines that did not split into fields and how many reads it took.

## Identifiers and names

- The CNPJ is never written; the hashes are unsalted (the data-pipeline workflow has no
  salt secret). They are pseudonyms for joining, not protection: an organization's CNPJ is
  public in the same open file. No CPF is read on purpose; a CPF or CNPJ written inside a
  kept name (any run of 11 or more digits, with dots, dashes, slashes or spaces between) is
  replaced by `#`, and the manifest counts how many names were.
- Legal and trade names of religious organizations may carry a person's name (a pastor's).
  They stay in this raw folder only: never in git, derived outputs, notes or logs (decision
  0018; they are the input of the denomination labels, stage 2 of idea 0022).

## Checks (nothing is uploaded unless all pass)

- Every wanted file is in the month's folder; each arrives whole at its listed size; each
  zip has exactly one member, whose CRC-32 and sizes match its central directory.
- In each file, at most 1% of the lines read (Empresas) or of the candidate lines
  (Estabelecimentos) fail to split into the layout's field count (7 or 30); above, a
  profile `cnpj_line_shape` and a stop.
- At most 1% of the companies found only by CNAE have no Empresas row (`cnpj_company_link`).
- At least `min_organizations` (20,000) natureza-3220 companies and `min_establishments`
  (100,000) establishments.
- A rerun with the same listing (sizes, dates, ETags) and the same code is `unchanged` and
  downloads nothing; a new month or a code change writes a new dated folder.

## Known limits

- One snapshot. Opening dates give the flow of openings back in time, and closed
  establishments stay in the file (situação 08 with its date), but an establishment
  deleted from the registry, or one whose company changed natureza and CNAE away from both
  rules, is not seen.
- A 2019 Receita rule let church branches operate without their own CNPJ (Instrução
  Normativa number not checked), so registrations after 2019 understate branches.
- The data de início is the date the CNPJ was opened, not the day a congregation first met.
