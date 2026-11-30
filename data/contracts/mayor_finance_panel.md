# mayor_finance_panel

Campaign money four years later for the rows of `mayor_incumbency_panel` of elections 2016 and
2020. One row per municipality, mayoral election e and finalist party, exactly the panel's
(`election`, `cd_ibge`, `party`), with the campaign receipts at e+4 of the party's and the
finalist's own round-1 mayoral candidacy. Idea 0012, campaign 0017; decisions 0003, 0011 and
0016. Built by `src/terrain/builds/mayor_finance_panel.py` (owner PR "curse rivals"; run in
campaign 0017 step s4).

## Inputs

- `tse_results` (build): `candidate_votes_<year>.parquet` for 2016, 2020 and 2024 and
  `turnout_<year>.parquet` for 2016 and 2020.
- `tse_candidates` (build): the incumbency panel's columns, CPF and título included (in
  memory only, to link a finalist to e+4).
- `tse_parties` (build): `coalitions_2020.parquet` and `coalitions_2024.parquet`
  (federations at e+4).
- `mayor_incumbency_panel` (build): the derived `panel_2016.parquet` and `panel_2020.parquet`
  (`election`, `cd_ibge`, `party`, `party_runs_next`, `finalist_runs_next`) and the race
  counts in its manifest notes, for the checks only.
- `tse_campaign_finance` (acquire): `receitas_candidatos_<year>_BRASIL.csv` of the 2020 and
  2024 zips, only the nine columns of `data/contracts/tse_campaign_finance.md`.
- The two exploration lists (`data/derived/split/`).

## Output and split

`panel_<election>.parquet`, sorted by `cd_ibge` and `party`. Rows of exploration-half
municipalities (either list) go to `data/derived/mayor_finance_panel/<hash>/`; every other row
goes only to `sealed/outcomes/mayor_finance_panel/<hash>/`, which the build creates in and
never reads. `coverage.parquet` goes to derived only. `<hash>` is `content_hash` of the sorted
input SHA-256s, the SHA-256s of the two lists, the elections, and the source of this build and
of every module the incumbency panel hashes.

## Rows

The races and finalists are recomputed with `mayor_incumbency_panel`'s own code
(`mayor_year`) for both halves. On the exploration half they must equal the panel's derived
rows, and in both halves the race count in the panel's manifest notes (check 1).

## Candidacies at e+4

The round-1 mayoral candidacies with votes of e+4, as the incumbency panel finds them
(`runners`).

- **The party's**: the candidacies at e+4 in the same municipality whose party is the
  finalist's party followed through mergers to e+4, or any party of its federation there
  (`party_next`). Exactly the rows where the panel's `party_runs_next` is true have one.
- **The finalist's own**: the candidacy at e+4 in the same municipality with the finalist's
  CPF or título (in memory; never written). Exactly the rows where `finalist_runs_next` is
  true have one.

A candidacy is matched to its receipts by (`SG_UE`, `SQ_CANDIDATO`), both compared without
spaces or leading zeros. Every receipt row of the candidacy counts: both rounds, every type
of accounts, financial and in-kind. If a party or a finalist links two candidacies (not
expected), their money is summed and the rows are counted in the notes.

## Columns

| Column | Type | Meaning |
| --- | --- | --- |
| `election` | int | e |
| `cd_ibge` | text | 7-digit IBGE code |
| `party` | text | the finalist's `nr_partido` at e |
| `party_total_next` | float | reais: every receipt of the party's candidacy at e+4 |
| `party_fefc_next` | float | reais: `FUNDO ESPECIAL`, the public campaign fund |
| `party_fund_next` | float | reais: `FUNDO PARTIDARIO`, the party fund |
| `party_other_next` | float | reais: `OUTROS RECURSOS`, every other source |
| `party_has_accounts_next` | bool | the candidacy has at least one row in the receipts file |
| `fin_total_next`, `fin_fefc_next`, `fin_fund_next`, `fin_other_next` | float | the same for the finalist's own candidacy at e+4 |
| `fin_has_accounts_next` | bool | the same for the finalist's own candidacy |

### Null rules

- The five `party_*` columns are null where the party had no round-1 mayoral candidacy with
  votes at e+4 in the municipality (including where there was no election then); the five
  `fin_*` columns likewise for the finalist (also where the finalist has neither CPF nor
  título).
- A candidacy without any receipt row has 0.0 reais and `has_accounts` false. A candidacy
  whose only row is TSE's no-receipt row (`#NULO`, value 0) has 0.0 reais and `has_accounts`
  true.

## coverage.parquet

One row per year (2020, 2024): `year`, `candidacies` (round-1 mayoral candidacies with votes,
both halves), `with_accounts` (those with at least one receipt row) and `share`. Counts only.

## Checks the build enforces

Each raises `BuildError` with counts only, before anything is uploaded; each writes its row
counts with `terrain.profile.write_profile` first.

1. Rows that are not the panel's: an exploration-half row not in the panel or a panel row
   missing, a party or finalist candidacy where the panel's `party_runs_next` or
   `finalist_runs_next` says otherwise, or a race count (both halves) other than the panel
   manifest's (profile `panel_rows`).
2. A mayoral receipt value that cannot be read as reais (profile `receipt_values`).
3. A source (`CD_FONTE_RECEITA`, `DS_FONTE_RECEITA`) not in the table of four
   (profile `receipt_sources`; the error lists the pairs found, codes and labels only).
4. A candidacy whose total, or one of whose sources, is below 0 after netting (profile
   `candidacy_totals`).
5. A candidacy whose three sources do not add to its total within R$1 (profile
   `source_sums`; a non-zero `#NULO` row fails here).
6. Coverage below 80% in a year (profile `accounts_coverage`).
7. A text column holding an 11-, 12- or 14-digit number (a CPF, título or CNPJ never leaves
   memory), or columns that differ from the table above.

It also stops if the receipts header lacks a column the table `COLUMNS` maps (the error lists
the roles missing and every column name found, so a repair under decision 0016 can fix the
mapping), if the table maps a column whose name looks like an identifier (`CPF`, `CNPJ`,
`TITULO`, `NM_`, `RECIBO`, `DOCUMENTO`), if a zip lacks its receipts member, or if an input
does not match its manifest SHA-256.

## Manifest notes

Per year (`Y<year>`): mayoral receipt rows, round-2 rows, no-receipt rows, rows by source,
candidacies by type of accounts, candidacies with votes, those with accounts, coverage, and
candidacies with accounts but no round-1 candidacy with votes (supplementary elections,
candidacies without votes). Per election (`E<e>`): exploration-half rows, rows of both halves,
rows with a party candidacy and with a finalist candidacy at e+4 and how many have accounts,
and rows linking two candidacies. Counts only; never a sum of money.
