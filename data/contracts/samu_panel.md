# samu_panel

SAMU 192 mobile urgency units per municipality and year, 2005-2024, from the CNES
establishment files. Idea 0021 (`research/ideas/0021-brokers-on-the-ballot.md`): the
treatment is the first year with a SAMU ambulance based in town. Built by
`src/terrain/builds/samu_panel.py` through `pipeline/build/samu_panel.py`.

## Inputs

- `datasus_cnes_st_2005_2009`, `_2010_2014`, `_2015_2019`, `_2020_2024` (acquire
  manifests; the blocks come from the catalog entry `datasus_cnes_st`): one
  `cnes_st_<year>12.csv.gz` per year, every column text (`data/contracts/datasus_cnes_st.md`).
- `municipalities` (build manifest): `municipalities.parquet`, column `cd_ibge`.

Every year 2005-2024 must appear in exactly one acquire, and every file must match the
SHA-256 in its manifest.

## Output

`data/derived/samu_panel/<hash>/samu_panel.parquet` (zstd), one row per municipality of
`municipalities` and year, sorted by `cd_ibge`, `year`:

| column | type | meaning |
| --- | --- | --- |
| `cd_ibge` | str | 7-digit IBGE code |
| `year` | int | 2005-2024; the counts are December's |
| `n_mobile_urgency` | int | establishments of type 42 (SAMU 192 mobile units, one per vehicle); 0 if none |
| `n_regulation` | int | establishments of type 76 (urgency regulation centres); 0 if none |
| `n_establishments` | int | establishments of any type; 0 if none |
| `in_cnes` | bool | `n_establishments` > 0: the December file lists the town |
| `first_samu_year` | int | first year with `n_mobile_urgency` > 0; null if never |

CNES gives a 6-digit code (`CODUFMUN`, the IBGE code without its check digit); the build
joins it to the 7-digit code whose first six digits match, and stops if two municipalities
share six digits. The Federal District has one municipality, Brasília (530010), but CNES
gives its administrative regions codes of their own (530020-530180, 18 codes; 1,368 of the
3,439 DF rows in December 2005, which stopped data-pipeline run 47201579987): every code
starting with 53 is counted as Brasília, and the notes give the rows moved per year
(`df_region_rows`). The panel holds both halves: it is a treatment, not an outcome, so there
is no sealed folder; explore scripts restrict it like any input. The hash of the output
path covers this build and `terrain/cnes.py`.

## Checks (nothing is uploaded unless all pass)

- Each year, at most 1% of CNES rows may carry a code that matches no municipality;
  otherwise the profile `samu_municipality_code` (`ok`, `not_in_reference`) is written and
  the build stops. The unmatched rows are counted in the notes.
- Manifest notes, per year: rows, unmatched rows, towns with a type-42 unit, type-42 units,
  towns in CNES; overall: municipalities, town-years, town-years in CNES, towns ever with a
  type-42 unit. Counts only.

## Known limits (stated before any outcome is read)

- **Registration, not arrival, before about 2012.** In the files read on 2026-12-03, Minas
  Gerais had 14 type-42 units in 12 towns (2008), 20 in 15 (2010), then 168 in 38 (2012),
  185 in 42 (2013), 223 in 69 (2014) and 288 in 161 (2016); its first regulation centres
  (type 76) appear only in 2012 (14). Sergipe, whose state SAMU began around 2008, had 3
  units in 1 town (2008), 51 in 26 (2012) and 81 in 31 (2014). Registering each SAMU vehicle
  in CNES became the rule in 2012-2013 (Portaria GM/MS 1.010/2012, Portaria SAS 356/2013).
  So a first type-42 year before about 2012 may date the registration, not the service.
- **Neighbours.** A base also serves nearby towns; regions are not in the ST file. The
  panel says where an ambulance is based, not which towns it covers.
- **Habilitations do not help.** The CNES habilitation files (HB) carry no habilitation on
  any type-42 or type-76 establishment in the three files checked (SE 2008, SE 2012,
  AC 2024), so they cannot date SAMU funding.
