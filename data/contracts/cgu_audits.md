# cgu_audits

CGU's open-data file of published audits, cut to nine columns. It is the source of the list
of towns drawn in CGU's random audit lotteries (Programa de Fiscalização por Sorteios
Públicos, draws 1 to 40, 2003 to 2015) and in its successor (Fiscalização em Entes
Federativos, FEF). Idea "audit memory". Acquired by `pipeline/acquire/cgu_audits.py` (logic
`src/terrain/cgu_audits.py`), catalog entry `cgu_audits`. Decided by the planner under
Gabriel's delegation of 2026-12-03 (extended 2026-12-05).

This is a list of audits, not an analysis file and not an outcome. Before any design the
planner needs to know what the file holds: which editions, how many towns, which years. The
manifest notes of the first run say it.

## Source

Page: `https://www.gov.br/cgu/pt-br/acesso-a-informacao/dados-abertos/arquivos/auditorias`.
File: `https://dadosabertos-download.cgu.gov.br/Auditorias/Auditorias.csv`. One CSV, no
login, updated monthly, publisher CGU. The same host serves `cgu_amendments`.

**Nobody could open the file while the code was written**: the download host is not
reachable from the machine that wrote the code. The first run on a GitHub runner is the
test. What is known, and how:

| Fact | Status |
| --- | --- |
| The file URL, "updated monthly", source CGU | Read on the page by the planner on 2026-12-19 |
| Columns, as the page lists them: Id da Tarefa; Título do Relatório; Data de Publicação; Id da Auditoria; Sigla da Unidade Auditada; Nome da Unidade Auditada; Sigla do Órgão Superior; Nome do Órgão Superior; UF; Município; Tipo de Serviço; Linha de Ação; Grupo de Atividade; Edição Programa Sorteio / FEF | Read on the page by the planner on 2026-12-19. The exact spellings in the file's header line are unverified |
| Encoding (probably Latin-1 or UTF-8 with a byte-order mark) | Unverified. The code tries `utf-8-sig`, then `cp1252`, then `latin-1` |
| Separator (probably `;`) | Unverified. The code tries `;`, `,`, tab and the vertical bar |
| Size of the file | Unknown. Above 200 MB the acquire stops |
| Whether `Município` is a name or an IBGE code | Unknown. The notes count the values made of digits only, by length |
| Which values the edition column takes, and whether draws 1 to 40 are all there | Unknown. The notes list the distinct values with their row counts |
| What one row is (an audit, a task, a report) and whether ids repeat | Unknown. The notes count the distinct `id_tarefa` and `id_auditoria` |
| The date format of `Data de Publicação` | Unknown. Stored as text; the notes count years, and the dates they cannot read |
| Licence | Not read. CGU open data under the federal open-data policy; see the catalog entry |

## How the file is read

- The body is streamed to a temporary file, never past `max_mb` (200 MB, the code's own
  ceiling). A body above it, by its Content-Length or by what arrives, stops the acquire
  with a clear error. A body shorter than its Content-Length is fetched again (5 tries, a
  doubling pause; `terrain.siconfi.with_retries`).
- Encoding: the first of `utf-8-sig`, `cp1252`, `latin-1` that decodes the whole file.
- Separator: the one of `;`, `,`, tab, `|` under which the first line matches most stored
  columns.
- Headers are matched by a normalised name (no accents, no case, no punctuation), by words,
  never by position: `MUNICIPIO`, `Município ` and `municipio` are the same. The words are
  in the table below.
- A record with another number of fields than the header is counted and **not written**:
  its values may sit in the wrong columns, and a title must not land in a stored column.
- The temporary copy of the source is deleted. The source CSV is not kept in the bucket,
  because it holds the titles and unit names. Its SHA-256 and size are in the manifest
  (`sources`).

## Stored file (`data/raw/cgu/audits/<date>/cgu_audits.jsonl.gz`)

One gzipped JSON-lines file with a fixed timestamp, rows in the order of the CSV. **One row
per row of the CSV.** Every value is text as the file gives it, with the spaces around it
removed; an empty cell is `""`. Nothing is typed, recoded or filtered: a later build does
that.

| Column | Header as the page lists it | Words the header must hold | Needed |
| --- | --- | --- | --- |
| `id_tarefa` | Id da Tarefa | id, tarefa | no |
| `id_auditoria` | Id da Auditoria | id, auditoria | no |
| `data_publicacao` | Data de Publicação | data, publicacao | yes |
| `uf` | UF | uf | yes |
| `municipio` | Município | municipio | yes |
| `tipo_servico` | Tipo de Serviço | tipo, servico | one of the two |
| `linha_acao` | Linha de Ação | linha, acao | one of the two |
| `grupo_atividade` | Grupo de Atividade | grupo, atividade | no |
| `edicao_sorteio_fef` | Edição Programa Sorteio / FEF | sorteio, or fef | yes |

A column that is not needed and has no header in the file is null in every row, and the
notes say so. Rows with an empty municipality are kept (audits of federal bodies have no
town) and counted.

**Never stored, logged or noted:** Título do Relatório, Sigla da Unidade Auditada, Nome da
Unidade Auditada, Sigla do Órgão Superior, Nome do Órgão Superior. Titles and unit names are
free text and can name people (`AGENTS.md`, "Personal identifiers"). A written file with any
other column than the nine stops the acquire before the upload.

Raw data is not split by sample half, as every raw source here: rows of every municipality
are stored, and the notes give national counts only. The split happens in a later build.
No exploration filter applies: the counts are of audits nationally, and nothing here is an
outcome of any design.

## Manifest notes

The file's layout and national counts. No town is named, no title, no unit name.

- bytes, line feeds, Content-Length and SHA-256 of the source;
- encoding and separator found;
- the raw header names (at most 60, each cut to 60 characters), and which header fed each
  stored column; the stored columns with no header;
- rows received, rows written, rows not written (blank; another number of fields);
- distinct `id_tarefa` and `id_auditoria`;
- rows with a non-empty edition; the distinct edition values with their row counts (at most
  120 values, each cut to 60 characters, most common first);
- rows per publication year, and the same for rows with an edition ("empty" and
  "unreadable" are counted apart);
- rows with empty municipality, rows with empty UF, distinct UF values;
- municipality values made of digits only, by number of digits (none means names);
- distinct (uf, municipio) pairs, and those with a non-empty edition;
- the 15 most common `tipo_servico` and `linha_acao` values with their row counts.

A header name or a value shown in the notes with 11 or more digits in a row (the shape of a
CPF or CNPJ) is replaced by `<digits>`.

## When it stops with nothing uploaded

- The body is above the cap.
- The download still fails after its tries.
- The file is empty, or no row could be written.
- A needed column is missing, or two headers match one stored column and neither is the
  exact name. The error lists the encoding, the separator and **the header names only**,
  never a value.
- No expected column name at all is in the first line: the file may have no header line, so
  the first line is not shown.
- The CSV reader stops (for example on a stray quote): the error gives the line number only.

Write-once: with a manifest already under `data/raw/cgu/audits/`, nothing is fetched
(`unchanged`). A later copy of the monthly file is a new catalog entry with its own folder.

## Likely to differ on the real file

Header spellings (handled unless a word is missing); a title with the separator inside and
no quotes (those rows have another number of fields: they are counted and not written, and a
large count means the reading must be fixed before the data is used); town names with
different spellings from IBGE's (a later build matches them); an edition column with free
text rather than a draw number.
