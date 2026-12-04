# tesouro_finbra

The Tesouro Nacional's FINBRA files ("Finanças do Brasil - Dados Contábeis dos Municípios"),
2005 to 2012: each municipality's accounts as declared to the Tesouro before Siconfi. Idea 0025
reads spending by function and subfunction from them. Generic acquirer, one catalog entry and
one script: `tesouro_finbra` (`pipeline/acquire/tesouro_finbra.py`).

## Source

Tesouro Transparente publication "FINBRA - Dados Contábeis dos Municípios - 1989 a 2012"
(`https://www.tesourotransparente.gov.br/publicacoes/finbra-dados-contabeis-dos-municipios-1989-a-2012/<year>/26`).
Each year's page has one "Download" link, `https://thot-arquivos.tesouro.gov.br/publicacao/<id>`,
which answers 303 to a file on `cdn.tesouro.gov.br`. The catalog lists the CDN files directly
(checked 2026-12-04): HEAD gives Content-Length, Last-Modified (20 April 2023) and an ETag.

| Year | Publication id | File | Bytes | Database inside |
| --- | --- | --- | --- | --- |
| 2005 | 26269 | Finbra2005v0809.zip | 5,784,608 | Finbra2005v0809.mdb |
| 2006 | 26268 | pge_finbra_2006.zip | 6,077,208 | not opened |
| 2007 | 26267 | pge_finbra_2007.zip | 6,333,739 | not opened |
| 2008 | 26265 | pge_finbra_2008.zip | 6,348,738 | Finbra2008v14jan.mdb |
| 2009 | 26262 | pge_finbra_2009.zip | 11,027,385 | not opened |
| 2010 | 26259 | pge_finbra_2010.zip | 11,172,080 | Finbra2010v14jan.mdb |
| 2011 | 26256 | pge_finbra_2011.zip | 11,162,086 | not opened |
| 2012 | 26244 | pge_finbra_2012.zip | 10,996,653 | Finbra2012v14jan.mdb |

The path year is the accounts' year (the 2012 page is labelled "Janeiro 2013", its release).
Licence: Tesouro Transparente's open-data terms (ODbL); the page names no other.

## Files

Under `data/raw/tesouro/finbra/<YYYY-MM-DD>/`: `finbra_<year>.zip`, as served. The acquire
checks each zip's CRC-32s and that it holds an `.mdb` member.

## Format (checked 2026-12-04 on 2005, 2008, 2010 and 2012; names and counts only)

Each zip holds one Microsoft Access (Jet) database, 36-78 MB unzipped. Python reads it with the
`access-parser` package (pure Python; not yet in `uv.lock`, a dependency pull request comes
before the build). Tables used:

- `DSubFuncao`: one row per declaring municipality (5,175 in 2012, 5,245 in 2005, 5,482 in
  2008, 5,495 in 2010). Keys `UF` (2-digit state code) and `Cod Mun`. One column per function
  and subfunction, by name: `Despesas por Função` (the total), `Cultura`, `Patrimônio Cultural`,
  `Difusão Cultural`, ... 168 columns in 2005 and 2008, 170 in 2012; 221 in 2010, whose last
  61 columns after `Total Geral da Despesa por Função` have numeric names and are not read.
  Money cells are text with thousands commas ("34,802,916.32").
- `CT DespFuncao`: the codebook (code, Portaria 42 code such as `13392`, description,
  column title).
- `Cod IBGE Mun`: `CD_UF`, `CD_MUN`, `MUNICIPIO`, about 5,563 rows. `CD_MUN` is the 4-digit
  IBGE municipality number without the check digit (`11`, `1` is Alta Floresta D'Oeste,
  IBGE 1100015), so `CD_UF` × 10,000 + `CD_MUN` is the 6-digit IBGE code.
- `Despesa`, `DLiquidada`, `DPaga`: spending by economic category, committed, liquidated and
  paid (the last two from 2009 or 2010).

Stage: in 2012, `Despesas por Função` equals `Despesas Orçamentárias` of table `Despesa` for 7
of the 8 municipalities compared, and differs from the liquidated total: the function table is
committed spending (despesa empenhada), as Siconfi's "Despesas Empenhadas" column.

## Facts the build must handle

- `Cod Mun` in `DSubFuncao` is the same 4-digit number as `CD_MUN`; the build matches on
  (state, number) to the 6-digit IBGE code and checks the name against `Cod IBGE Mun`, then
  against `municipalities`. It stops above 1% of rows unmatched.
- Municipalities that did not declare a year have no row: missing, not zero.
- `Pop Ibge` holds the 2000 Census population only; the build takes population from
  `ibge_population_annual`.
