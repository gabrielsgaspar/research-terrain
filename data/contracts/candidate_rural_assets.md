# candidate_rural_assets

One row per mayoral candidacy (`cd_cargo` 11) of the municipal elections 2008, 2012, 2016, 2020
and 2024, every election of the year (supplementary ones included), both halves, with counts and
reais of the rural land or cattle the candidate declared to the TSE. Idea 0017
(`research/ideas/0017-landowner-mayors.md`). The flags are a treatment fixed at the election,
not an outcome, so the table is not split by half (as `tse_candidates` is not). Built by
`src/terrain/builds/candidate_rural_assets.py`; the rules are in `src/terrain/ruralassets.py`.

## Inputs

- `tse_assets` (acquire): the `bem_candidato_<year>_BRASIL.csv` member of each
  `bem_candidato_<year>.zip`; columns `ANO_ELEICAO`, `CD_ELEICAO`, `SG_UE`, `SQ_CANDIDATO`,
  `CD_TIPO_BEM_CANDIDATO`, `DS_BEM_CANDIDATO`, `VR_BEM_CANDIDATO` only. State members are never
  read (they repeat the BRASIL rows).
- `tse_candidates` (build): `ano_eleicao`, `cd_eleicao`, `cd_cargo`, `sg_ue`, `sq_candidato`,
  `cd_ocupacao`. No CPF, título or name is read.

## Output

`data/derived/candidate_rural_assets/<hash>/rural_assets.parquet`, sorted by `ano_eleicao`,
`cd_eleicao`, `sg_ue`, `sq_candidato`. `<hash>` is `content_hash` of the sorted input SHA-256s,
the years and the source of this build and of the `terrain` modules it imports (`ruralassets`,
`amendments_panel`, `cell_outcomes`, `polling_place_tenure`).

## Key

(`ano_eleicao`, `cd_eleicao`, `sg_ue`, `sq_candidato`) is unique. Asset rows join to a
candidacy on `cd_eleicao` and on `sg_ue` and `sq_candidato` compared without spaces or leading
zeros (before 2012 `sq_candidato` repeats across municipalities). Asset rows of other offices
are not read past the join.

## The rules

**Main rule** (an item is rural if any holds):

1. its type is 14 "Terra nua" and the year is 2012 or later (the 2008 file codes every item 99,
   so 2008 rests on the words alone);
2. its type is not one of the vehicle, apartment, shop, deposit, fund, share and other
   financial codes in `ruralassets.NEVER_RURAL_TYPES`, and its text, normalised (upper case,
   accents removed, every other character a space), still holds one of the words of
   `ruralassets.RURAL_PATTERN` after the place and finance phrases of
   `ruralassets.NOT_RURAL_PHRASES` ("Fazenda Rio Grande", "Sítio Cercado", "crédito rural",
   "produtor rural" and others) are removed. The words: fazenda, sítio, gleba, terra nua,
   rural(is), hectare(s), alqueire(s), a number followed by "ha", gado, bovino(s)/a(s),
   rebanho(s), semovente(s), novilha(s)/o(s), bezerro(s)/a(s), garrote(s), vaca(s), boi(s).
   "Chácara" alone does not count (urban chácaras are common); "chácara rural" does.

**Alternative rule** of Caldeira, Moreira and Silva (2023, *Revista Brasileira de Ciência
Política* 42): a candidacy is ruralist if its `cd_ocupacao` is 234, 601, 602 or 606, or its
items whose text names fazenda, gado, sítio or agropecuária (any type) sum to more than
R$ 500,000 (nominal).

## Columns

| Column | Type | Meaning |
| --- | --- | --- |
| `ano_eleicao` | int | election year |
| `cd_eleicao` | int | TSE election code (supplementary elections have their own) |
| `sg_ue` | text | TSE municipality code, as in `tse_candidates` |
| `sq_candidato` | text | TSE candidacy number, as in `tse_candidates` |
| `n_items` | int | asset items declared (0 if none) |
| `n_rural` | int | items rural under the main rule |
| `n_rural_keyword` | int | items rural by the words (rule 2), whatever their type code |
| `n_terra_nua` | int | items of type 14 (from 2012) |
| `rural_value` | float | reais of the rural items (main rule); items whose value cannot be read count 0 |
| `rural` | bool | `n_rural` > 0: the main treatment |
| `n_value_unread` | int | items whose value cannot be read or is below 0 (read as null) |
| `farm_occupation` | bool | `cd_ocupacao` is 234, 601, 602 or 606 |
| `cms_value` | float | reais of the items of the alternative rule's words |
| `cms_ruralist` | bool | `farm_occupation` or `cms_value` > 500,000 |

A candidacy with no asset row has every count 0, both values 0 and `rural` false.

## Checks the build enforces

Each raises `BuildError` with counts only, before anything is uploaded.

1. A candidacy key repeats in a year (profile `candidacy_keys`).
2. More than 0.1% of a year's mayoral asset items have a value that cannot be read or is
   below 0 (profile `asset_values`). Below that they are null and counted.
3. Fewer than 50% of a year's mayoral candidacies have an asset row: keys that do not join
   would otherwise read as "no land" (profile `declaring_candidacies`).
4. No mayoral candidacy of a year has occupation 234, 601, 602 or 606 (a recoded occupation
   table would otherwise read as "no ruralist").
5. The columns differ from the table above, or `n_rural` > `n_items`, `n_rural_keyword` or
   `n_terra_nua` > `n_rural`, or a value below 0.

It also stops if an input lacks a column it needs, a zip lacks its BRASIL member, or a file does
not match its manifest SHA-256.

## Manifest notes

Per year (`Y<year>`): mayoral candidacies, those with an asset row, mayoral items, values
unread, rural candidacies (main rule), those rural by words without a type-14 item and by type
14 without words, farming occupations (total and per code), ruralists under the alternative
rule, and asset rows of all offices. Counts only.

## Personal data

The asset text and the value of each item are public TSE data about a person. They are used in
memory only: no text and no single item's value is written to an output, a note, a log or an
exception message, and no test fixture holds real text. Only per-candidacy counts and sums are
stored (planner, under Gabriel's delegation of 2026-12-03).
