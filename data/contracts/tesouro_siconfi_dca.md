# tesouro_siconfi_dca

Each municipality's spending by function and subfunction, 2013 to 2024, from the annual
accounts (Declaração de Contas Anuais, DCA, Annex I-E) on the Tesouro's Siconfi open-data API.
Idea 0025. Module `terrain.siconfi`; one catalog entry, twelve acquire targets of one year
each: `tesouro_siconfi_dca_2013` to `tesouro_siconfi_dca_2024`.

## Source

`https://apidatalake.tesouro.gov.br/ords/siconfi/tt/` (Tesouro Transparente CKAN dataset
`api-dca-entes`, licence ODbL):

- `entes`: every federal unit and municipality, 5,598 rows, 5,570 with `esfera` "M"
  (checked 2026-12-04), with `cod_ibge` (7 digits), name, state, population and CNPJ.
- `dca?an_exercicio=<year>&no_anexo=<annex>&id_ente=<cod_ibge>`: one municipality's DCA
  annex for one year, JSON `{items, hasMore, limit, offset, count}`, pages of 5,000 rows.
  The `id_ente` is required: without it the answer is empty. A municipality with no annex
  for the year answers an empty `items`.
- The annex is named `Anexo I-E` for 2013 and `DCA-Anexo I-E` from 2014 (checked
  2026-12-04: with the later name 2013 is empty).

The bulk download on siconfi.tesouro.gov.br ("Consultar FINBRA", 2013-2026) needs an
hCaptcha, so it is not used. Measured from outside GitHub on 2026-12-04: about 1.2 s per
call, 30-170 KB per answer (110-460 rows), 6.5 calls a second with 8 parallel calls and no
refusals.

From GitHub runners that did not hold. On 2026-12-04 four targets of three years each, run
side by side at 8 threads each (32 calls at a time), all stopped on HTTP 429 within 3 to 10
minutes (runs 47255818245, 47255873371, 47256566398, 47256638249); the one that ran longest
alone did about 5 calls a second, so about 1.6 s a call. Since then (decided by the planner
under Gabriel's delegation of 2026-12-03):

- **2 calls at a time** per target (`workers`), and the targets run one at a time.
- **HTTP 429** holds every thread's next call, not only the caller's, and gets more tries
  (`tries_429`, 12) than other errors (`tries`, 6). The pause doubles from 2 s; a
  `Retry-After` header raises it when longer; no pause exceeds 300 s.
- **Resume within a run:** each answer is kept on the runner's disk as it arrives. A call
  that gives up is left for the next pass over the year (`passes`, 3, five minutes apart),
  which fetches only the municipalities still missing. A municipality still missing after
  the last pass stops the acquire; nothing is uploaded.
- **One year per target.** About 5,570 calls; at 2 calls of about 1.6 s, near 70 minutes
  (the workflow allows 180). Three years would be about 210 minutes.

In a sample of 80 municipalities, 77 reported in 2013 and 78 in 2016 and 2024.

## Files

Under `data/raw/tesouro/siconfi_dca/<year>/<YYYY-MM-DD>/`:

- `entes.json`: the municipalities of the `entes` list used, sorted by code.
- `dca_<year>.jsonl.gz`: every row of every answer for the year, one JSON object per line,
  keys sorted, municipalities in code order, gzipped with a fixed timestamp.

## Rows (checked 2026-12-04; keys and labels only)

`exercicio`, `instituicao`, `cod_ibge`, `uf`, `anexo`, `rotulo`, `coluna`, `cod_conta`,
`conta`, `valor`, `populacao`.

- `coluna`: `Despesas Empenhadas`, `Despesas Liquidadas`, `Despesas Pagas`, and the
  restos-a-pagar inscriptions (named differently in 2013).
- `conta`: the total (`Despesas Exceto Intraorçamentárias` from 2014,
  `Despesas (Exceto Intra-Orçamentárias)` in 2013), then functions as `13 - Cultura` and
  subfunctions as `13.392 - Difusão Cultural`.
- `rotulo`: null in 2013; later `Total Geral da Despesa por Função` and, for the
  intra-budget part, another label. The build keeps the non-intra rows.

## Checks in the acquire

- The `entes` list has at least 5,000 municipalities, each with a unique 7-digit code.
- Every row of an answer carries the municipality asked for.
- A call is tried 6 times on most errors and 12 times on HTTP 429, with a growing pause (2 s
  doubling, Retry-After honoured, at most 300 s). A call that gives up is retried in the
  next pass over the year; one still failing after the last pass stops the whole acquire,
  since a hole would look like a town that did not report.
- Per year, at least 80% of municipalities must report the annex, or the acquire stops.
- Write-once: if the group's folder already has a manifest, the group is `unchanged` and
  nothing is fetched (the API gives no version).

Notes give per year the rows, the municipalities reporting and the empty answers, and the
number of HTTP 429 answers. The run log prints one line per year and per pass that left
municipalities missing.
