# tcepr_shows_panel

TCE-PR commitments that may pay for artists, with the drivers of idea 0015
(`research/ideas/0015-same-show-different-price.md`) for each buyer, split by half.
Decisions 0001 and 0011. Built by `src/terrain/builds/tcepr_shows_panel.py`
(`pipeline/build/tcepr_shows_panel.py`).

## Inputs

- `tcepr_shows_<year>` (acquire, 2013-2025, all 13 needed): `commitments_<year>.csv.gz` and
  `revenue_<year>.csv.gz`. See `data/contracts/tcepr_shows.md`. They hold no identifier.
- `municipalities` (build): `cd_ibge`, `cd_tse`, `uf`, `name_ibge`. Paraná must have 399
  municipalities with unique 6-digit prefixes.
- `mayor_incumbency_panel` (build, derived, exploration half only): `panel_2012`,
  `panel_2016`, `panel_2020`; `cd_ibge`, `win`, `finalist_eligible`.
- `cgu_amendments` (acquire): `EmendasParlamentares_PorFavorecido.csv`, read by
  `amendments_panel.read_cgu` (`Código do Favorecido` and `Favorecido` are never read),
  `parse_payments`, `check_payment_stats` and `match_recipients` (state and normalised
  name), Paraná rows only.
- `ibge_population_annual` (acquire): `ano`, `id_municipio`, `populacao`.
- The two exploration lists (`data/derived/split/`).

## Definitions (declared before any fee is read)

- **Code:** `cd_ibge` is the Paraná municipality whose 7-digit code starts with the source's
  `cd_ibge6`; null if none.
- **Month:** `ym` = year x 100 + month of `dt_empenho` (the pricing date).
- **Net value:** `vl_net` = `vl_empenho` - `vl_estorno`; `fully_reversed` if `vl_net` <= 0.
- **Term:** `term_election` = ((year - 1) // 4) x 4: commitments of 2013-2016 fall in the
  term elected in 2012, 2017-2020 in 2016, 2021-2024 in 2020, 2025 in 2024.
- **Eligibility:** `eligible` is `finalist_eligible` of the winner's row (`win` true) of
  `term_election` in `mayor_incumbency_panel`: the mayor did not win the election before,
  so may run again. `term_limited` = not `eligible`. Null for 2025 (no 2024 panel), for
  towns whose race the panel leaves out (one candidate, no linkable winner), and in sealed
  rows (the derived panel holds the exploration half only). Mid-term changes of mayor are
  not followed.
- **Pre-election window:** `pre_election` is true for commitments from January to June of
  2016, 2020 and 2024 (Lei 9.504/97, art. 75 bars publicly paid shows at inaugurations in
  the three months before the October vote).
- **COVID:** `covid` is true for commitments from March 2020 to December 2021.
- **Population:** `population` is `populacao` of the commitment's year.
- **Revenue:** `revenue_pc` = the year's current revenue (acquire) / `population`.
- **Pix:** individual Pix payments (`Tipo de Emenda` with `TRANSFERENCIAS ESPECIAIS`)
  matched to a Paraná town, summed by payment year; 0 for a town-year with none.
  `pix_prev_reais` is the sum of the year before the commitment; `pix_prev_pc` divides it
  by the population of that year.
- **Middleman:** `middleman` = `creditor_n_artists` >= 2.
- **Artist key** (`artist_key`, declared in idea 0015 before the gate; planner decision,
  2026-12-03). The acquire's `artist` is left as it is; the key is built here, once, over
  the artists of every year and town (both halves; no fee is read), so the same text always
  gets the same key:
  1. accents, case and spacing folded (`terrain.showtext.normalise`); leading articles
     (`A`, `O`, `OS`, `AS`) dropped; trailing "e banda"-type words dropped, repeatedly:
     `E [SUA|SEU|SEUS|SUAS] BANDA|GRUPO|CONJUNTO|MUSICOS|CONVIDADO(S)` and `AO VIVO`;
  2. word-prefix merging: a key whose first words are another key of at least 2 words
     takes the shortest such key ("ZECA E JUCA AO VIVO CONVIDA X" -> "ZECA E JUCA"). A
     one-word key never absorbs another, and a prefix inside a word does not count.
  The manifest notes give the number of distinct `one_show` keys before and after (both
  halves, and the exploration half). 2024 profile, both halves, counts only (planner,
  2026-12-03): 1,039 `one_show` rows, 604 raw keys, 603 after the tails, 100 word-prefix
  pairs, 116 one-word keys (212 rows).

## Output and split

`<hash>` is `content_hash` of the sorted input SHA-256s, the SHA-256s of the two lists, the
years, terms, window and COVID months, and the source of this build, `terrain.tcepr` and
the modules of `amendments_panel.CODE_MODULES`.

- `commitments.parquet`: the acquire's columns (`data/contracts/tcepr_shows.md`) and
  `cd_ibge`, `artist_key`, `ym`, `vl_net`, `fully_reversed`, `term_election`, `pre_election`, `covid`,
  `eligible`, `term_limited`, `population`, `revenue_pc`, `pix_prev_reais`, `pix_prev_pc`,
  `middleman`; sorted by `cd_ibge6`, `id_empenho`.
- `towns.parquet`: one row per Paraná town and year 2013-2025: `cd_ibge`, `year`,
  `population`, `current_revenue`, `revenue_months`, `pix_reais` (that year),
  `term_election`, `eligible`, `commitments`, `one_show` (counts of the town's rows).
- Rows of exploration-half towns (either list) go to
  `data/derived/tcepr_shows_panel/<hash>/`. Every other row, and every commitment whose code
  matches no town, goes only to `sealed/outcomes/tcepr_shows_panel/<hash>/`, which the build
  creates in and never reads.
- `coverage.parquet` (derived only), per year: `rows_explore`, `rows_sealed`,
  `rows_unmatched`, `reais_unmatched` (reais of rows whose half is unknown; for the
  geography kill rule), `towns_explore_without_revenue`,
  `towns_explore_without_eligibility` (2013-2024).

## Checks the build enforces

Each raises `BuildError` with counts only, before anything is uploaded.

1. A year of 2013-2025 without its acquire manifest, or an acquire file holding another year.
2. Paraná without exactly 399 municipalities with unique 6-digit prefixes.
3. An acquire file whose header differs from its contract, or a cell that cannot be read as
   its type.
4. Two winners for one town in a term.
5. The CGU rules of `amendments_panel` (payment-month range, Pix check, unreadable values,
   more than 2% of named recipient rows unmatched in a year).
6. Output columns that differ from this contract; a text cell of `artist`, `modality` or
   `fonte_origem` with 11 or more digits in a row; two commitments with the same
   (`cd_ibge6`, `id_empenho`) (profile `tcepr_commitment_key`); a town-year twice.
