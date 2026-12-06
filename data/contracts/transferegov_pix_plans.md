# transferegov_pix_plans

The official labels of every Pix plan of action (transferências especiais, EC 105/2019): the
budget functions and subfunctions the town chose, current and capital reais, the work-plan
status ("Legado ADPF 854") and the recipient's IBGE code. Decision 0022 (official labels as
the gold standard for model-made measures); first use: the validation of
`amendments_objects`' classes, idea 0028 ("Validation against official function codes").
Acquired by `pipeline/acquire/transferegov_pix_plans.py` (logic `src/terrain/transferegov.py`),
built by `pipeline/build/transferegov_pix_plans.py`
(`src/terrain/builds/transferegov_pix_plans.py`).

## Source

The Ministério da Gestão e da Inovação's open API of the Transferegov module of transferências
especiais, `https://api-publica.transferegov.gestao.gov.br/especiais/` (OpenAPI at
`/especiais/openapi.json`; no key; pages of at most 200 rows; updated daily, its date at
`/data-atualizacao`). The older host `api.transferegov.gestao.gov.br` answers a Cloudflare
challenge and is not used. Plus the Tesouro's Siconfi `entes` list
(`https://apidatalake.tesouro.gov.br/ords/siconfi/tt/entes`), which gives each federal unit's
IBGE code and CNPJ.

## Raw files (`data/raw/transferegov/especiais/<date>/`)

Every table is read in full, every page; one gzipped JSON-lines file per table, rows sorted by
the table's key, identical repeats stored once. Only the fields below are stored, as
answered. Every text field is stored only as `<field>_key`: the SHA-256 of
`terrain.pixtext.norm_text` of the text (strip, collapse spaces, upper-case, cut at 600
characters), the key `amendments_objects` and the label file use; null when the text is
empty. Bank-account fields, names of people (deputies, executors) and e-mail addresses are
dropped; the notes name every field not stored.

| File | Endpoint | Key | Stored fields |
| --- | --- | --- | --- |
| `beneficiarios.jsonl.gz` | `beneficiarios-especiais` | `id_beneficiario` | `uf_beneficiario`, `nome_beneficiario` (a public body), `cnpj_beneficiario`, `id_ente` |
| `planos_acao.jsonl.gz` | `planos-acao-especiais` | `id_plano_acao` | `codigo_plano_acao`, `ano_plano_acao`, `modalidade_plano_acao`, `situacao_plano_acao`, `data_aceite_plano_acao`, `ano_emenda_parlamentar_plano_acao`, `codigo_parlamentar_emenda_plano_acao`, `sequencial_emenda_parlamentar_plano_acao`, `numero_emenda_parlamentar_plano_acao`, `categoria_despesa_plano_acao`, `codigo_descricao_areas_politicas_publicas_plano_acao`, `valor_custeio_plano_acao`, `valor_investimento_plano_acao`, `id_beneficiario`, `id_objeto`, `nome_objeto` (the official object list, from 2025), `id_programa`; keys of `detalhamento_objeto`, `descricao_programacao_orcamentaria_plano_acao`, `motivo_impedimento_plano_acao` |
| `planos_trabalho.jsonl.gz` | `planos-trabalho-especiais` | `id_plano_trabalho` | `id_plano_acao`, `situacao_plano_trabalho`, `dt_hora_situacao_plano_trabalho`, `dt_hora_pt_aprovado`, `ind_orcamento_proprio_plano_trabalho`, `data_inicio_execucao_plano_trabalho`, `data_fim_execucao_plano_trabalho`, `prazo_execucao_meses_plano_trabalho`, `classificacao_orcamentaria_pt`, `ind_justificativa_prorrogacao_atraso_pt`, `ind_justificativa_prorrogacao_paralizacao_pt`, `ind_orgao_analises_pendentes`; key of `justificativa_prorrogacao_paralizacao_pt` |
| `executores.jsonl.gz` | `executores-especiais` | `id_executor` | `id_plano_acao`, `vl_custeio_executor`, `vl_investimento_executor`, `ind_recursos_gerenciados_conta_especifica_executor`; key of `objeto_executor` |
| `finalidades.jsonl.gz` | `finalidade-especiais` | `id_executor`, function, subfunction | `cd_area_politica_publica_tipo_pt`, `area_politica_publica_tipo_pt`, `cd_area_politica_publica_pt`, `area_politica_publica_pt` |
| `entes.json` | Siconfi `entes` | `cod_ibge` | every item as answered (all esferas: M, E, D, U) |

Raw data is not split: rows of every recipient (both halves of the sample, states) are
stored. Only the build splits.

### How the acquire calls the API

At most 2 calls at a time, starting at least 0.5 s apart across threads; an HTTP 429 holds
every thread for its Retry-After (`terrain.siconfi.Pacer`); 6 tries per call for other errors,
12 for HTTP 429; a page that still fails is fetched again in a later pass (3 passes, 5 minutes
apart). Settings in the catalog entry (`transferegov:`). It stops, uploading nothing, when:
a table's pages do not add up to its `total_items`; an answer changes `total_items` part way;
a non-last page has fewer than 200 rows; a stored field is missing from a row; more than 0.1%
of a table's rows share a key but differ; a table has fewer rows than its floor
(beneficiaries 5,000, plans 50,000, work plans 40,000, executors 50,000, purposes 80,000);
the `entes` list has fewer than 5,000 municipalities, an item without an integer IBGE code
or a 14-digit CNPJ, or a CNPJ twice; or the API's update date changes during the run.
Write-once: with a manifest already in the folder, nothing is fetched (`unchanged`).

Local dry run of 2026-12-05/06 (the same code, a memory store): 18.7 minutes, no HTTP 429;
5,540 beneficiaries, 58,990 plans, 57,480 work plans, 58,427 executors (8 identical repeats
of 58,435 dropped), 94,507 purposes, 5,598 entes; 13.0 MB in all.

## Derived output: `plans.parquet`

One row per plan of action. Rows of exploration-half municipalities (both exploration
lists) go to `data/derived/transferegov_pix_plans/<hash>/`; every other row (the other
half, states, the Federal District, the Union, unmatched recipients) goes only to
`sealed/outcomes/transferegov_pix_plans/<hash>/`, which the build creates in and never
reads. `<hash>` is `content_hash` of the sorted input SHA-256s, the SHA-256s of the two
lists, and the source of the build and of `terrain.transferegov`.

| Column | Type | Meaning |
| --- | --- | --- |
| `id_plano_acao` | int | the API's plan id |
| `plan_code` | text | `codigo_plano_acao`; the CGU work-plan file's `Plano de Ação` is this code + "/" + `plan_year` |
| `plan_year` | int | `ano_plano_acao` |
| `amendment` | text | the 12-digit amendment number (CGU `Código da Emenda`) |
| `amendment_year` | int | its first four digits |
| `author_code` | text | `codigo_parlamentar_emenda_plano_acao` (CGU `Código do Autor da Emenda`) |
| `plan_status` | text | `situacao_plano_acao` (CIENTE, IMPEDIDO, ...) |
| `accepted_on` | text | `data_aceite_plano_acao`, as answered (YYYY-MM-DD) |
| `recipient` | text | `municipality`, `state`, `federal_district`, `union` or `unmatched` (the beneficiary's CNPJ looked up in `entes`, by esfera M, E, D, U) |
| `cnpj` | text | the beneficiary's CNPJ (a public body) |
| `cd_ibge` | text | 7-digit IBGE code, municipalities only |
| `uf` | text | `uf_beneficiario` |
| `value_current`, `value_capital`, `value` | float | `valor_custeio_plano_acao`, `valor_investimento_plano_acao` and their sum (nominal reais) |
| `category` | text | `categoria_despesa_plano_acao` (CUSTEIO, INVESTIMENTO, CUSTEIO E INVESTIMENTO) |
| `functions` | list of text | distinct two-digit budget functions (Portaria MOG 42/1999) the town listed |
| `subfunctions` | list of text | distinct three-digit subfunctions |
| `function_pairs` | list of text | "FF.SSS", sorted |
| `n_functions` | int | length of `functions` (0: none listed) |
| `object_id`, `object_name` | int, text | the official object list (filled from 2025) |
| `detail_key` | text | key of `detalhamento_objeto` (filled from 2025) |
| `n_executors` | int | the plan's executors |
| `exec_value_current`, `exec_value_capital` | float | their reais, summed |
| `exec_functions`, `exec_function_pairs` | list of text | the executors' own function codes (`finalidade-especiais`) |
| `object_keys` | list of text | keys of the executors' `objeto_executor`, distinct, sorted |
| `work_plan_status` | text | the work plan's status (highest `id_plano_trabalho` if several), null if none |
| `adpf_legacy` | bool | the status starts with "Legado ADPF 854"; null without a work plan |
| `work_plan_status_at`, `work_plan_approved_at` | text | `dt_hora_situacao_plano_trabalho`, `dt_hora_pt_aprovado`, as answered |

A plan's value is not split over its functions: the source does not split it. Rules that
need one function per plan (for example the validation in idea 0028) say how they treat
plans with several.

`areas` parsing: the field lists pairs "FF-Function / SSS-Subfunction" separated by commas;
subfunction names may hold commas ("391-Patrimônio Histórico, Artístico e Arqueológico"), so
a comma separates pairs only where a new "FF-... / SSS-" starts.

## Checks the build enforces

Each raises `BuildError` with counts only, after a row-count profile, before anything is
uploaded: a plan id twice, an amendment number that is not 12 digits, a value that is not a
number of at least 0; more than 1% of the plans with a function field whose pairs cannot be
read (or hold a function outside 01-28); more than 1% of the plan value going to a
beneficiary not in `entes`; in a plan year, fewer than 80% of the plans with a function code.

Local dry run on the raw files above (made-up exploration lists, counts only): 58,990 plans;
beneficiaries 5,511 municipalities, 26 states, 1 Federal District, 2 unmatched; plan value
matched 0.9997; 0 unreadable function fields; plans with a function code by plan year 2020
1,627/1,629, 2021 4,664/4,702, 2022 8,211/8,514, 2023 9,183/9,273, 2024 10,906/10,934, 2025
12,812/13,177, 2026 9,460/10,761; 34,337 plans flagged `adpf_legacy` (the CGU file has 34,337
plans "Legado ADPF 854 STF / NT - TCU"); 1,510 plans without a work plan, 1,553 without an
executor. Output about 2 MB per half.

## Joining to `cgu_amendments` and `amendments_objects`

- **By plan (exact).** The CGU work-plan file
  (`EmendasParlamentares_PlanodeTrabalhoTransferenciasEspeciais.csv`) has one row per plan of
  action; its `Plano de Ação` is `plan_code` + "/" + `plan_year`. On 2026-12-05 all 58,990
  CGU rows matched one plan each (the CGU zip of 2026-12-02).
- **By text key (partial).** The CGU `Detalhamento do Objeto` is, for most plans, the
  executor's `objeto_executor`: for plan years 2020-2024, 25,313 of 35,052 CGU rows have a key
  equal to one of the plan's `object_keys`; from 2025 the text is often `detalhamento_objeto`.
  Join by plan, not by key.

## Identifiers

No CPF, voter number or name of a person is read into the stored files. CNPJs stored are
those of beneficiaries (municipalities, states), all public bodies.

## Manifest notes

Acquire: the API's data date; `entes` counts by esfera; per table `total_items`, rows
stored, identical repeats dropped, key conflicts, the fields not stored and the texts stored
as keys; HTTP 429 answers. Build: plans; beneficiaries and plans by recipient kind; the
matched share of plan value; unreadable function fields; plans with several work plans,
without a work plan, without an executor; executors of unknown plans; plans with a function
code per plan year; `adpf_legacy` plans; exploration-half plans and towns.
