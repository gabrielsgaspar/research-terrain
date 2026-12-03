# tcepr_shows

Commitments (empenhos) of Paraná's municipalities that may pay for artists, and each
municipality's current revenue, from the Tribunal de Contas do Estado do Paraná's yearly
open-data files. Idea 0015 (`research/ideas/0015-same-show-different-price.md`). Acquired
by `src/terrain/tcepr.py`, one target per year: `pipeline/acquire/tcepr_shows_<year>.py`,
2013-2025, all reading the catalog entry `tcepr_shows`.

## Source

- `https://pit.tce.pr.gov.br/Arquivos/<year>_PIT_TodosArquivos.zip`, one file per year,
  1.3-2.2 GB each, rebuilt weekly by TCE-PR from the municipalities' SIM-AM submissions.
  Measured from a local session on 2026-12-03: 0.5-0.75 MB/s; a runner's speed is unknown,
  so 2024 runs first.
- Inside: one zip per municipality and topic, `<year>_<IBGE6>_<Topic>.zip` (399
  municipalities). Used topics and members:
  - `Despesa`: `<year>_<IBGE6>_Empenho.xml` and `<year>_<IBGE6>_EmpenhoLiquidacao.xml`.
  - `Licitacao`: `<year>_<IBGE6>_Licitacao.xml` (`idLicitacao`, `dsModalidadeLicitacao`).
  - `Relacionamentos`: `<year>_<IBGE6>_LicitacaoXEmpenho.xml` (`idEmpenho`, `idLicitacao`).
  - `Receita`: `<year>_<IBGE6>_ReceitasConsolidado.xml` (revenue by item and month).
- XML, UTF-8, one element per record under `<root>`, every field an attribute. Dates are
  ISO (`2024-03-15T00:00:00`), values use a dot for decimals, `sgDocCredor` is padded with
  spaces.
- Licence, as the publisher states it ("Dados Abertos - Regras de Utilização"): the data
  are public and free for any purpose within the law; providers and TCE-PR disclaim
  responsibility after download. No named licence.

## Identifiers: nothing personal is written

Gabriel's OK, 2026-12-03 ('yes'): TCE-PR data with CPFs may be processed in memory only;
nothing personal is written.

The source holds CPFs and names: creditors' documents (`nrDocCredor`, a CPF where
`sgDocCredor` is `CPF`) and names (`nmCredor`, where MEI firm names can contain the owner's
CPF), the officials' fields (`nrDocOrdernador`, `nmOrdernador`, `nrDocLiquidante`,
`nmLiquidante`, `nrDocResponsavel`, `nmResponsavel`), and free-text descriptions
(`dsHistorico`).

- Every CPF, name, description and official field is dropped in-stream, while the XML is
  read; nothing personal is written, logged, raised or uploaded.
- `dsHistorico` is read in memory only, by `terrain.showtext`, which returns an artist key,
  a show date and fixed category names.
- The creditor document is read in memory only, to compute two facts:
  `creditor_is_firm` (`sgDocCredor` is `CNPJ`) and `creditor_n_artists`. No creditor
  document, hash or name is stored, so no salt is needed (planner decision, 2026-12-03).
- The yearly zip is deleted after reading; it never reaches the bucket.
- Before upload, the acquire stops if any text column taken from the source (`artist`,
  `modality`, `fonte_origem`) holds 11 or more digits in a row.

## The single-show rule (declared before any fee is read)

`terrain.showtext.classify`, on every commitment of element 3.3.90.36 or 3.3.90.39 with
`vlEmpenho` of at least R$ 5,000 and `nrAnoEmpenho` equal to the file's year. In order:

1. `not_show`: the text names no show (show, cachê, apresentação artística/musical,
   contratação de cantor/dupla/banda/...), or names teaching (aulas, ensino, oficina,
   curso). Not written.
2. `bundle`: the text names infrastructure or other services (palco, sonorização,
   iluminação, estrutura, tendas, banheiros, gerador, gradil, painel de LED, buffet,
   segurança, decoração, fogos, locação, camarim, ...).
3. `multi_show`: the text counts more than one show ("2 shows", "duas apresentações"),
   or says "shows"/"apresentações" in the plural without a count of one.
4. `multi_artist` / `no_artist`: the text names more than one artist, or none. An
   artist's name follows a role word (dupla, banda, cantor(a), grupo, artista, conjunto,
   trio, orquestra, músico, DJ) or, if none, "show com"; the key is the normalised name
   without the role word.
5. `no_show_item`: neither a show budget item (element 36/39 with item 05, 23 or 99, or
   subfunction 392) nor linked to an inexigibilidade procedure.
6. `one_show`: everything else. Only these rows are single-show fees.

For the measurement rule, "show reais" are single-show attempts (Gabriel, 'single',
2026-12-03): `one_show` reais over the reais of `one_show`, `no_artist`, `multi_artist` and
`no_show_item`; `bundle` and `multi_show` are left out of both.

Profile, 2024, 16 of 399 municipalities (every 27th IBGE code), from a local session on
2026-12-03, counts only: of 216,848 commitments, 127 rows are written; `one_show` 60 (55
distinct artist keys, 32 with a show date in the text, 51 linked to inexigibilidade),
`bundle` 33, `no_artist` 21, `multi_show` 8, `multi_artist` 3, `no_show_item` 2.

## Output, per year

Under `data/raw/tcepr/shows/<year>/<YYYY-MM-DD>/`:

`commitments_<year>.csv.gz` (UTF-8, gzip with mtime 0), one row per written commitment,
sorted by `cd_ibge6`, `id_empenho`:

| column | type | meaning |
| --- | --- | --- |
| `cd_ibge6` | str | the source's 6-digit IBGE code (the build adds the 7th digit from `municipalities`) |
| `id_empenho` | str | the source's `idEmpenho` |
| `entity_id` | str | `idPessoa`: the municipal entity (city hall, council, fund) |
| `year` | int | the file's year (`nrAnoEmpenho`) |
| `dt_empenho` | date | commitment date: the declared pricing date |
| `dt_liquidacao` | date | first liquidation date, or empty |
| `vl_empenho` | float | committed reais |
| `vl_estorno` | float | reversed reais (`vlEstornoEmpenho`, 0 if none) |
| `element`, `item`, `subfunction` | str | `cdElemento`, `cdDesdobramento`, `cdSubFuncao` |
| `fonte_origem` | str | `dsOrigemFonte` (for example "Emendas Parlamentares") |
| `modality` | str | `dsModalidadeLicitacao` of the linked procedure, or empty |
| `no_bid` | bool | the modality is an inexigibilidade |
| `creditor_is_firm` | bool | the creditor is a CNPJ |
| `creditor_n_artists` | int | distinct artist keys (`one_show` and `no_show_item` rows) paid to the same creditor in the year, across all Paraná municipalities; 0 without a creditor document |
| `verdict` | str | one of `terrain.showtext.VERDICTS` except `not_show` |
| `artist` | str | artist key, for `one_show` and `no_show_item`, else empty |
| `show_date` | date | from the text, or empty |
| `includes_travel`, `tabular_text` | bool | the fee includes travel; the text is a cut item table |

`revenue_<year>.csv.gz`: `cd_ibge6`, `year`, `current_revenue` (realised "RECEITAS
CORRENTES", `vlRealizadoDoMes` summed over the months reported; empty if none) and
`revenue_months`.

## Checks (nothing is uploaded unless all pass)

- The download's size equals the Content-Length.
- At least `min_municipalities` (300) municipalities have a Despesa file; otherwise the
  profile `tcepr_municipalities` is written and the run stops.
- At most 1% of the show-like commitments have an unreadable `dtEmpenho`; otherwise the
  profile `tcepr_dt_empenho` is written and the run stops.
- Members that cannot be read (a topic zip that is not a zip, or an XML file that is not
  well-formed; the 2025 file had one, data-pipeline run 47128603865): the
  municipality-topic is skipped and counted (`unreadable_<topic>` in the notes, and the
  member names in `unreadable_members`). A bad `Despesa` member (`Empenho.xml` or
  `EmpenhoLiquidacao.xml`) gives that municipality no commitment rows; a bad `Licitacao` or
  `Relacionamentos` member leaves its `modality` empty; a bad `Receita` member leaves its
  revenue empty. The run stops only if more than 1% of the municipalities' Despesa files
  cannot be read, after writing the profile `tcepr_despesa_parse`; the message names up to
  five members.
- No identifier-shaped text, as above.
- Manifest notes: counts per verdict, commitments read, other-year rows, municipalities
  without revenue, distinct `one_show` artists. Counts only, no reais.

A run is `unchanged` when the source's Last-Modified, ETag and size and the SHA-256 of
`terrain.tcepr` and `terrain.showtext` all equal the last manifest's.
