# tse_campaign_finance

TSE candidates' campaign accounts of the municipal elections 2020 and 2024:
`prestacao_de_contas_eleitorais_candidatos_<year>.zip`. Two zips, stored exactly as fetched,
in a new dated folder under the entry's `gcs:` in `data/catalog.yaml`. Acquired by
`pipeline/acquire/tse_campaign_finance.py` (logic in `src/terrain/acquire.py`). Idea 0012,
campaign 0017; read by `mayor_finance_panel`.

Facts below were checked on 2026-11-30 from the zips' directories and header rows (HTTP range
requests) and from category counts of the Pará member of each year; no value, name or
identifier was printed.

## Members

112 per zip: for each of `receitas_candidatos`, `receitas_candidatos_doador_originario`,
`despesas_contratadas_candidatos` and `despesas_pagas_candidatos`, one CSV per state (27) and
one `_BRASIL` CSV with every row, plus four `leiame_*.pdf`. The build reads only
`receitas_candidatos_<year>_BRASIL.csv` (1.65 GB unzipped in 2020, 1.41 GB in 2024). CSVs are
`;`-separated, quoted, Latin-1.

## Columns the build uses

The same 60 columns in both years. The build reads these nine, by name, through the table
`COLUMNS` in `src/terrain/builds/mayor_finance_panel.py`:

- `AA_ELEICAO`, `ST_TURNO` (1 or 2), `TP_PRESTACAO_CONTAS` (`FINAL`, `PARCIAL`, `RELATÓRIO
  FINANCEIRO`, `REGULARIZAÇÃO DA OMISSÃO`; one per candidacy in Pará);
- `SG_UE` (TSE municipality code, 5 digits), `CD_CARGO` (11 mayor, 12 vice-mayor, 13 council),
  `SQ_CANDIDATO` (12 digits; the candidacy's key in the election's other TSE files);
- `CD_FONTE_RECEITA` and `DS_FONTE_RECEITA`: `2` `FUNDO ESPECIAL` (the public campaign fund,
  FEFC), `0` `FUNDO PARTIDARIO` (the party fund), `1` `OUTROS RECURSOS` (everything else),
  `-1` `#NULO`;
- `VR_RECEITA`: reais with a decimal comma and no thousands separator; none negative in Pará.

One row per receipt. A candidacy whose accounts hold no receipt has one row with
`SQ_RECEITA` -1, source `#NULO` and value 0. In-kind receipts (`DS_NATUREZA_RECEITA`
`ESTIMÁVEL`) are rows like the others. About 0.1% of rows repeat whole in Pará (128 of 94,133
in 2020, 35 of 80,428 in 2024); the build keeps every row. Supplementary elections
(`CD_TIPO_ELEICAO` 1) are in the same file under other `SQ_CANDIDATO`s.

## Identifiers

The files hold `NM_CANDIDATO`, `NR_CPF_CANDIDATO`, `NR_CPF_VICE_CANDIDATO`,
`NR_CNPJ_PRESTADOR_CONTA`, `NR_CPF_CNPJ_DOADOR`, `NM_DOADOR`, `NM_DOADOR_RFB`,
`NR_RECIBO_DOACAO` and `NR_DOCUMENTO_DOACAO`. The raw zips are stored as TSE publishes them;
no code reads, writes or logs those columns (the build parses only the nine above, and a test
checks that its column table names none of them).

## Manifest

`stage: acquire`; `files`: each zip with its SHA-256 and bytes (about 2.7 GB in all). TSE
regenerates the zips (Last-Modified 2026-11-28 and 2026-11-29 when checked); the dated raw
folder is the snapshot.
