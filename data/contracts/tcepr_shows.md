# tcepr_shows

Commitments (empenhos) of Paraná's municipalities that pay for artists, and each
municipality's current revenue, from the Tribunal de Contas do Estado do Paraná's yearly
open-data files. Idea 0015 (`research/ideas/0015-same-show-different-price.md`). Draft:
the acquire is not written yet (see "Open points").

## Source

- `https://pit.tce.pr.gov.br/Arquivos/<year>_PIT_TodosArquivos.zip`, one file per year
  (2013-2025 used), 1.3-2.2 GB each, rebuilt weekly by TCE-PR from the municipalities'
  SIM-AM submissions. Range requests are supported.
- Inside: one zip per municipality and topic, `<year>_<IBGE6>_<Topic>.zip` (399
  municipalities). Used topics and members:
  - `Despesa`: `<year>_<IBGE6>_Empenho.xml` and `<year>_<IBGE6>_EmpenhoLiquidacao.xml`.
  - `Licitacao`: `<year>_<IBGE6>_Licitacao.xml` (`idLicitacao`, `dsModalidadeLicitacao`).
  - `Relacionamentos`: `<year>_<IBGE6>_LicitacaoXEmpenho.xml` (`idEmpenho`, `idLicitacao`).
  - `Receita`: `<year>_<IBGE6>_ReceitasConsolidado.xml` (revenue by item and month).
- XML, UTF-8, one element per record, every field a child element.
- Licence, as the publisher states it ("Dados Abertos - Regras de Utilização"): the data
  are public and free for any purpose within the law; providers and TCE-PR disclaim
  responsibility after download. No named licence.

## Identifiers (strictest variant, planner decision 2026-12-03)

The source holds CPFs: in `nrDocCredor` where `sgDocCredor` is `CPF`, inside MEI firm
names (`nmCredor`), inside some descriptions (`dsHistorico`), and in the officials'
fields (`nrDocOrdernador`, `nmOrdernador`, `nrDocLiquidante`, `nmLiquidante`,
`nrDocResponsavel`, `nmResponsavel`).

- The acquire reads `dsHistorico`, `nmCredor`, `sgDocCredor` and `nrDocCredor` in memory
  only. From `dsHistorico` it keeps the artist key and the show date
  (`terrain.showtext`); the text itself is never written.
- `nmCredor`, every official field and every CPF are never written, logged or raised.
- A creditor is kept only as described under "Open points" (no creditor key, or a
  salted hash of a CNPJ creditor with `ID_SALT`; never unsalted; the acquire stops if
  the salt is missing).
- Raw output is therefore already de-identified; the original yearly zips are not
  stored.

## The single-show rule (declared before any fee is read)

`terrain.showtext.classify`, on every commitment of element 3.3.90.36 or 3.3.90.39 with
`vlEmpenho` of at least R$ 5,000. In order:

1. `not_show`: the text names no show (show, cachê, apresentação artística/musical,
   contratação de cantor/dupla/banda/...), or names teaching (aulas, ensino, oficina,
   curso).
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
6. `one_show`: everything else. Only these rows enter the analysis.

Flags kept on every row: `includes_travel` (the text says the fee includes transport,
lodging or food; sensitivity check drops them) and `tabular_text` (the municipality
sent the description as a fixed-width item table, where names can be cut).

Profile, 2024, 16 of 399 municipalities (every 27th IBGE code), commitments of at least
R$ 5,000 that the text calls a show: `one_show` 71% of reais (60 commitments, 55
distinct artist keys), `bundle` 12%, `no_artist` 9%, `no_show_item` 5%, `multi_show` 3%,
`multi_artist` 1%. Among `one_show`: 51 linked to inexigibilidade, 32 with a show date
in the text.

## Output (raw, de-identified), per year

`commitments_<year>.csv.gz`, one row per commitment of element 36 or 39 with value of
at least R$ 5,000 whose verdict is not `not_show`:

| column | type | meaning |
| --- | --- | --- |
| `cd_ibge` | str | 7-digit IBGE code (the source's 6 digits plus the check digit, from `municipalities`) |
| `cd_ibge6` | str | the source's `cdIBGE` |
| `id_empenho` | str | the source's `idEmpenho` |
| `entity_id` | str | `idPessoa` (the municipal entity: city hall, council, fund) |
| `year` | int | `nrAnoEmpenho` |
| `dt_empenho` | date | commitment date: the declared pricing date |
| `dt_liquidacao` | date | first liquidation date, if any |
| `vl_empenho` | float | committed reais |
| `vl_estorno` | float | reversed reais (`vlEstornoEmpenho`, 0 if none) |
| `element`, `item`, `subfunction` | str | `cdElemento`, `cdDesdobramento`, `cdSubFuncao` |
| `fonte_origem` | str | `dsOrigemFonte` (for example "Emendas Parlamentares") |
| `modality` | str | `dsModalidadeLicitacao` of the linked procedure, or empty |
| `creditor_is_firm` | bool | `sgDocCredor` is CNPJ |
| `verdict` | str | one of `terrain.showtext.VERDICTS` |
| `artist` | str | artist key, for `one_show`, `no_show_item` |
| `show_date` | date | from the text, if any |
| `includes_travel`, `tabular_text` | bool | flags above |

`revenue_<year>.csv.gz`: `cd_ibge`, `year`, `current_revenue` (realised "Receitas
Correntes" for the year, from `ReceitasConsolidado`).

Checks, with counts per year and verdict in the manifest notes
(`terrain.profile.write_profile`): every row has an IBGE code that `municipalities`
knows; every year has at least 300 municipalities; no column holds an 11-digit number.

## Open points (for the planner)

- How the acquire fits the data-pipeline's 180-minute limit (about 20 GB at an
  unknown runner speed; 0.5-0.75 MB/s from the planning sandbox).
- How the middleman flag (driver D7) is kept: computed in the acquire per year with no
  creditor key stored, or a salted hash (`ID_SALT` is not yet passed to the
  data-pipeline workflow).
