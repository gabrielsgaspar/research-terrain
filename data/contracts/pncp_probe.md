# pncp_probe

A probe of a new source: counts of public procurements published on the Portal Nacional de
Contratações Públicas (PNCP) in 16 sample weeks of 2023 to 2026, by place and by modality
(the procurement mode: waiver, electronic auction and so on). Idea 0049, campaign 0047.
Acquired by `pipeline/acquire/pncp_probe.py` (logic `src/terrain/pncp.py`), catalog entry
`pncp_probe`. Decided by the planner under Gabriel's delegation of 2026-12-03 (extended
2026-12-05 and 2026-12-07).

Why: idea 0049 asks whether Pix money is spent through procurement waivers. Its MiDES source
carries the procurement-mode label only for SP, CE and part of RJ, and for no state from
2022 on (manifest of `mides_mode_monthly`: one row per town-month in 2022 to 2025, every
label null). The Pix-heavy years are 2023 to 2025. PNCP is the only national source of
municipal procurement with the mode, from 2023 on. Before any design the planner needs
counts: how many municipalities publish there, by year and by mode. This probe gives them
and nothing more. It is not an analysis file.

## Source

PNCP's consultation API, `https://www.pncp.gov.br/api/consulta`, endpoint
`GET /v1/contratacoes/publicacao` (procurements by publication date). No key and no login.

**Checked by hand on 2026-12-19 (three calls, after the first run failed):** the host
`pncp.gov.br` answered with a certificate for `www.pncp.gov.br` only, so the base URL is
now `https://www.pncp.gov.br/api/consulta`. Under that host the endpoint answered HTTP 200
with the top-level keys `data`, `totalRegistros`, `totalPaginas`, and items with every
field path this probe reads (`orgaoEntidade.esferaId`, `unidadeOrgao.codigoIbge`,
`unidadeOrgao.ufSigla`, `modalidadeId`, `modalidadeNome`, `srp`, `valorTotalEstimado`,
`valorTotalHomologado`, `numeroControlePNCP`). `tamanhoPagina=10` and `50` were accepted;
`500` was refused with HTTP 400. Items also carry `emendaParlamentar` and
`fontesOrcamentarias`, which this probe does not read. The table below is the state before
that check.

**Nobody could call the API while the code was written**: `pncp.gov.br` and `gov.br` are not
reachable from the machine that wrote the code. The first run on a GitHub runner is the
test. What is known, and how:

| Fact | Status |
| --- | --- |
| Base URL `https://pncp.gov.br/api/consulta`; Swagger at `/swagger-ui/index.html`; OpenAPI at `/v3/api-docs` | Confirmed from web search results of 2026-12-19 (the gov.br page of "Manual PNCP API Consultas" v1.0, and a third-party client's notes) |
| The API is REST with JSON answers and needs no registration or login | Confirmed from search results (the manual; PNCP's questions-and-answers page) |
| The endpoint `/v1/contratacoes/publicacao` exists and requires `dataInicial`, `dataFinal` and `codigoModalidadeContratacao` | Confirmed from search results, from a third-party client's notes only (not from the manual's text) |
| The answer has `totalRegistros` and `totalPaginas` | Confirmed from search results, from a third-party wrapper's notes only |
| Dates are `YYYYMMDD`; `pagina` starts at 1; `tamanhoPagina` goes from 10 to 50; optional `uf` and `codigoMunicipioIbge` | Unverified, from the planner's memory |
| The answer's other top-level keys: `data` (the list), `numeroPagina`, `paginasRestantes`, `empty` | Unverified, from the planner's memory |
| HTTP 204 means no rows | Unverified, from the planner's memory |
| Item fields: `orgaoEntidade` {`cnpj`, `razaoSocial`, `poderId`, `esferaId` (F, E, M, D)}, `unidadeOrgao` {`ufSigla`, `municipioNome`, `codigoIbge`, `codigoUnidade`}, `modalidadeId`, `modalidadeNome`, `modoDisputaId`, `valorTotalEstimado`, `valorTotalHomologado`, `dataPublicacaoPncp`, `anoCompra`, `numeroControlePNCP`, `amparoLegal`, `srp`, `situacaoCompraId` | Unverified, from the planner's memory |
| Modality codes: about 13, among them 4 Concorrência eletrônica, 5 Concorrência presencial, 6 Pregão eletrônico, 7 Pregão presencial, 8 Dispensa de licitação, 9 Inexigibilidade, 12 Credenciamento | Unverified, from the planner's memory. The probe asks codes 1 to 14 and stores the name the API sends |
| How the API answers a code it has not (the probe expects HTTP 400 or 422, or no rows), any limit on the length of a date window, on deep paging or on the call rate | Unknown |
| Licence | None found. PNCP's questions-and-answers page (seen in search results) says the portal adopts the open data format under Lei 12.527/2011 |

Because of this the code reads every API name from three tables at the top of
`src/terrain/pncp.py` (`PARAMS`, `TOP`, `FIELDS`), and the manifest notes of every run list
the names (never the values) of the top-level keys, the item keys and the keys inside
`orgaoEntidade` and `unidadeOrgao` that it saw. One run, even an odd one, tells the real
schema.

## What the probe asks

Settings in the catalog entry (`pncp:`).

- Windows: procurements published in the first 7 calendar days of March, June, September
  and November of 2023, 2024, 2025 and 2026 (16 windows; `windows` gives each start,
  `window_days` the length). They are read in the order listed: March of every year, then
  June of every year, and so on, so that a probe cut short by a cap still has every year.
- For each window, each modality code of `modalities` (1 to 14), every page, with
  `tamanhoPagina` 50.
- At most 2 calls at a time, starting at least 0.5 s apart across threads
  (`terrain.transferegov.Spacer`); 5 tries per call with a doubling pause; an HTTP 429 holds
  every thread for its Retry-After and gets 6 tries (`terrain.siconfi.Pacer`). The code
  refuses settings above 2 workers, below a 0.5 s gap, above 12,000 calls or above 150
  minutes.
- Two caps: 12,000 calls (every try counts) and 150 minutes (the workflow stops a job at
  180). At a cap the probe stops cleanly, writes what it has and says so in the notes. It
  does not fail.

Expected size: a rough guess of 4,000 to 12,000 calls (224 cells, and perhaps 400,000
procurements in the 16 weeks at 50 a page; nobody has counted) and one file well under
0.1 GB (a few MB at most).

## What each window x modality cell can be

| Status | Meaning |
| --- | --- |
| `complete` | Every page was read (a cell with no rows, HTTP 204 or an empty list, is complete) |
| `partial` | The first page was read, some later page was not: a cap, a page still failing after its retries, a refusal or an answer of another shape. The notes say which |
| `failed` | The first page gave no usable answer |
| `refused` | HTTP 400 or 422 on the first page: the API does not take this code. Not fatal |
| `skipped` | The code was refused in an earlier window, so it is not asked again |
| `not_started` | A cap was reached before the cell |

## Stored file (`data/raw/pncp/probe/<date>/pncp_probe.jsonl.gz`)

One gzipped JSON-lines file, sorted, with a fixed timestamp. **One row per window, esfera,
IBGE code of the buying unit, state, modality (code and name) and price-registration flag.**

| Column | Kind | From | Meaning |
| --- | --- | --- | --- |
| `window` | text | the request | `YYYY-MM-DD/YYYY-MM-DD`, first and last day of the window (publication date) |
| `esfera` | text or null | `orgaoEntidade.esferaId` | the level of government of the buying body; `M` is municipal |
| `codigo_ibge` | text or null | `unidadeOrgao.codigoIbge` | IBGE code of the buying unit's municipality (at most 7 digits; anything else is null) |
| `uf` | text or null | `unidadeOrgao.ufSigla` | state, two letters |
| `modalidade_id` | whole number or null | `modalidadeId` | modality code |
| `modalidade_nome` | text or null | `modalidadeNome` | the API's name for the code; null if longer than 80 characters or with 11 or more digits in a row |
| `srp` | true, false or null | `srp` | price-registration procedure (sistema de registro de preços) |
| `n` | whole number | | procurements in the group |
| `sum_valor_estimado` | number | `valorTotalEstimado` | reais, summed over the items that have one |
| `sum_valor_homologado` | number | `valorTotalHomologado` | reais, summed over the items that have one |
| `n_homologado_null` | whole number | | items of the group with no `valorTotalHomologado` |

Nothing else is stored: no CNPJ, no name of a body, a unit, a town or a person, no object
text, no legal-basis text, no control number, no date. `numeroControlePNCP` is read in
memory only, to count once an item the API sends twice within a cell. A written file with
any other column stops the acquire before the upload.

Rows of bodies that are not municipal (federal, state, Federal District) are added up the
same way; `esfera` tells them apart. An item without a field, or with a value of another
kind, has null there and still counts; the notes give, per field, how many items lacked it
and how many had a value of another kind.

Raw data is not split by sample half, as every raw source here: rows of every municipality
are stored, and the notes give national counts only. The split happens in a later build.
Nothing here is an outcome of a registered design; it is a count of what a source holds.

## Manifest notes

Counts and field names only, national totals, no town named:

- whether a cap was hit, calls made, HTTP 429 answers;
- cells by status; the refused codes; the cells partial, failed and not started;
- per window and modality: `totalRegistros` reported, items read, pages read of pages;
- items counted once because they came twice within a cell;
- per year: items, municipal items, distinct IBGE codes of municipal units (a count), and
  the share of municipal items by modality code;
- top-level keys, item keys and the keys of `orgaoEntidade` and `unidadeOrgao` seen;
- per field: items without it, and items with a value of another kind.

## When it stops with nothing uploaded

- The first answer has not the expected top-level shape (`data` a list of objects,
  `totalPaginas` a whole number): the error names the keys seen. A later answer of another
  shape only marks its cell `failed` or `partial`.
- The first three cells tried all fail with no answer ever (the API is not there).
- The whole run read no item.
- A setting is outside its bounds.

Write-once: with a manifest already under `data/raw/pncp/probe/`, nothing is fetched
(`unchanged`). A second probe (other windows, or after a partial one) is a new catalog entry
with its own folder.

## Likely to differ on the real API

Field names or nesting (then the stored keys are null and the notes show the real names);
the page-size limit (a refusal of every code, and the run stops with "no item was read");
how an unknown code is answered; a rate limit lower than 2 calls a second (HTTP 429 is
honoured, but the time cap may then cut the probe); slow or failing answers on deep pages of
the largest cells (those cells are then `partial`).
