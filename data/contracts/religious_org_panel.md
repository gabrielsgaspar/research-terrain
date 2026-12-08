# religious_org_panel

Religious establishments opened, closed and in the stock per municipality and year, and the
Censo 2022 religion counts, split by half. Idea 0022 (`research/ideas/0022-churches.md`),
campaign 0023; decisions 0003 and 0011. Built by `src/terrain/builds/religious_org_panel.py`
through `pipeline/build/religious_org_panel.py`.

## Inputs

- `receita_cnpj_religious` (acquire, `data/contracts/receita_cnpj_religious.md`):
  `religious_establishments.csv.gz` (only `matriz_filial`, `situacao`, `data_situacao`,
  `data_inicio`, `cnae_principal`, `cnae_9491_secundaria`, `uf`, `municipio_rf`, `natureza`
  are read; never the hashes or the trade name) and `municipios.csv`. The snapshot month
  comes from the manifest's `sources[0].month`.
- `municipalities` (build): `cd_ibge`, `uf`, `name_ibge`.
- `ibge_population_annual` (acquire): `ano`, `id_municipio`, `populacao`.
- `ibge_census_religion_2022` (acquire): SIDRA table 9537, `census_religion_2022.json`.
- The two exploration lists (`data/derived/split/`).

## Municipality codes

The Receita gives each establishment a 4-digit code of its own (`Municipios.zip`, 5,572
codes in 2026-11, with 9707 EXTERIOR). A code matches the IBGE town whose name and state are
the same, names compared without accents, case, hyphens or apostrophes. A code's state is
the one most of its establishments give. A code with no establishment matches only a name
that one town in the country has. Names that match no IBGE town of their state are in
`NAME_VARIANTS` in the build's code: 17 on 2026-12-03, each the one IBGE town of its state
that no Receita name matched. Twelve are spellings (Parati for Paraty, Brasópolis for
Brazópolis, Santana do Livramento for Sant'Ana do Livramento, ...). Five are towns renamed
since: Governador Edison Lobão to Ribeirãozinho do Maranhão, São Luiz to São Luiz do Anauá,
Fortaleza do Tabocão to Tabocão, Boa Saúde to Januário Cicco, São Valério da Natividade to
São Valério. Reviewed by the planner under Gabriel's delegation of 2026-12-03.

Establishments abroad (state EX or code 9707) are left out and counted. Two codes matching
one town stop the build.

## Dates

`open_year` is the year of `data_inicio` (YYYYMMDD); `close_year` that of `data_situacao`
for establishments with `situacao` 08 (baixada). A date is usable if it reads as a date
between 1800 and the snapshot's year. Other situações (suspensa, inapta, nula) are not
closings.

## Checks (nothing is uploaded unless all pass)

- At most 1% of the establishments (not abroad) match no town (profile
  `receita_municipality`).
- At most 1% give a state other than their town's (profile `receita_municipality_state`).
- At most 1% of the openings, and of the closings, have no usable date (profiles
  `receita_opening_date`, `receita_closing_date`).
- The census file has at least 5,500 towns.
- The years include 2022.

## Output and split

Two files. Rows of exploration-half municipalities (either list) go to
`data/derived/religious_org_panel/<hash>/`. Every other row goes only to
`sealed/outcomes/religious_org_panel/<hash>/`, which the build creates in and never reads.
`<hash>` is `content_hash` of the sorted input SHA-256s, the two lists' SHA-256s, the years,
and the source of this build and of `terrain.cnpj`. The manifest lists the derived files in
`files` and the sealed files in `sealed_files`.

`town_year.parquet`: one row per municipality of `municipalities` and year from 1995 to the
year before the snapshot's (2025 for 2026-11), sorted by `cd_ibge` and `year`.

| Column | Type | Meaning |
| --- | --- | --- |
| `cd_ibge` | str | 7-digit IBGE code |
| `uf` | str | state letters |
| `year` | int | calendar year |
| `covered` | bool | a Receita code matched the town; if false every count is null |
| `opened_all` | int | establishments opened in the year (a count; see "Corrections") |
| `opened_matriz` | int | of those, head offices (`matriz_filial` 1): new organizations |
| `opened_natureza_3220` | int | of those, of a natureza-3220 company |
| `opened_cnae_9491` | int | of those, with CNAE 9491000 (main or secondary) |
| `closed_all` | int | establishments closed (situação 08) in the year |
| `stock_all` | int | opened by the end of the year (any year, also before 1995) minus closed by then |
| `population` | int | IBGE population of the year; null if the table has none |

`town.parquet`: one row per municipality, sorted by `cd_ibge`.

| Column | Type | Meaning |
| --- | --- | --- |
| `cd_ibge`, `uf`, `covered` | | as above |
| `persons10_2022` | int | persons aged 10 or more, Censo 2022 (SIDRA 9537, total) |
| `catholic_2022` | int | of those, Católica Apostólica Romana |
| `evangelical_2022` | int | of those, Evangélicas |
| `spiritist_2022` | int | of those, Espírita |
| `umbanda_candomble_2022` | int | of those, Umbanda e Candomblé |
| `evangelical_share_2022` | float | `evangelical_2022 / persons10_2022` |
| `catholic_share_2022` | float | `catholic_2022 / persons10_2022` |
| `population_2022` | int | IBGE population, 2022 |
| `stock_2022` | int | `stock_all` at the end of 2022 |

SIDRA's `-` is zero; any other non-number (`...`, `X`) is null and counted in the notes.

## Notes

Counts only: snapshot month, years, establishments, how codes were matched (by name, by
variant, ambiguous or unmatched, with or without establishments), establishments abroad,
unmatched and in another state, bad dates, closings dated before their opening, towns
covered, census towns and null cells, and the exploration half's towns, covered towns,
towns with census counts and town-years with a population.

## Known limits

- The stock counts only establishments still in the registry at the snapshot; one removed
  from it is not seen. See `data/contracts/receita_cnpj_religious.md`, "Known limits",
  also for the 2019 branch rule.
- `stock_all` includes Catholic parishes and Afro-Brazilian houses: the denomination split
  is stage 2 of idea 0022.

## Corrections

- 2026-12-08: `opened_all` was an indicator, not a count, in every build before this date. The
  build summed `pl.lit(True)` per town and year; polars keeps a literal as one value per group,
  so the sum was 1 for any town-year with an opening, however many. It now sums a row
  condition, so it counts openings. The other `opened_*` columns, `closed_all` (`pl.len()`)
  and `stock_all` were counts already and are unchanged. Campaign 0023's gate placebo and
  power outcome `pre_open` (10,000 x the sum of `opened_all` over the four years before the
  election, divided by the mean population) used the indicator, so idea 0022's power verdict (MDE
  share of the mean) was computed on it. Those records are left as they were. Found in pull
  request #1014.
