# flood_places

Which polling places of Rio Grande do Sul lay in the flood of May 2024 (idea 0018).
Treatment only: no vote is read, so the table covers every municipality of the state
and is not split by half (decision 0003). Built by `src/terrain/builds/flood_places.py`;
written to `data/derived/flood_places/<hash>/`, where `<hash>` is `content_hash` of the
sorted input SHA-256s (the GeoPackage, `polling_places_<year>.parquet` and
`eleitorado_local_votacao_<year>.zip` for 2016, 2020 and 2024), the years and the build
code. The build imports no other data-handling `terrain` module.

## Sources

- The UFRGS GeoPackage `cheias_rhguaiba_2024_db_v11.gpkg` (`ufrgs_flood_rhguaiba`,
  Zenodo record 12593168, CC BY 4.0), read with `sqlite3`: each geometry blob is the
  GeoPackage header (8 bytes and an envelope of 0, 32, 48 or 64 bytes) followed by WKB.
  Each geometry is made 2D and valid; each layer is the union of its features. Layers:
  - extent: the union of `rhguaiba_sentinel2_agua_obs_06052024_validada`,
    `rhguaiba_sentinel2_lama_obs_20240506` and
    `rhguaiba-sinosgravatai_sentinel2_agua_obs_08052024_validada`;
  - ADA: `analise_ada_inundacao_20240506`;
  - basin: `rhguaiba_bacia`.
- The built `polling_places` of 2016, 2020 and 2024: the rows whose `cd_ibge` starts
  with 43 (Rio Grande do Sul), with `panel_id`, `lat`, `long` and `conf_dist_km`.
- The TSE polling-place zips of the same years (`tse_polling_places`), member
  `eleitorado_local_votacao_<year>.csv` (Latin-1, `;`). Only these columns are read:
  `AA_ELEICAO`, `NR_TURNO`, `SG_UF`, `CD_MUNICIPIO`, `NR_ZONA`, `NR_SECAO`,
  `NR_LOCAL_VOTACAO`, `QT_ELEITOR_SECAO`, `NR_LOCAL_VOTACAO_ORIGINAL`. The phone column
  is never selected. Rows of `SG_UF` RS, round 1 and the build's year are kept.

## flood_places.parquet

One row per (`ano`, `cd_ibge`, `sg_ue`, `nr_zona`, `nr_local_votacao`): every RS place of
`polling_places` in 2016, 2020 and 2024, sorted by that key.

| Column | Type | Meaning |
| --- | --- | --- |
| `ano` | Int32 | election year |
| `cd_ibge` | text | 7-digit IBGE code |
| `sg_ue` | text | 5-digit TSE municipality code |
| `nr_zona`, `nr_local_votacao` | Int32 | zone and polling-place number |
| `panel_id` | text | Hidalgo panel ID, as in `polling_places`; null if none |
| `lat`, `long`, `conf_dist_km` | float | as in `polling_places` |
| `in_basin` | bool | the place's coordinate is inside the basin |
| `flooded` | bool | inside the extent |
| `flooded_100m` | bool | within 100 m of the extent |
| `flooded_ada` | bool | inside the ADA layer |

The four flags come from the place's own coordinate in that year, projected to SIRGAS
2000 / UTM 22S (EPSG:31982, metres). "Inside" is `shapely.contains` (a point on the
boundary is outside); "within 100 m" is `shapely.dwithin`. All four are null when the
place has no coordinate. These are the rules of the counts check of 2026-12-03 (idea
0018).

## flood_sections.parquet

One row per (`ano`, `sg_ue`, `nr_zona`, `nr_secao`): the round-1 sections of RS in the
TSE file of each year, sorted by that key.

| Column | Type | Meaning |
| --- | --- | --- |
| `ano` | Int32 | election year |
| `cd_ibge` | text | IBGE code, from the (`sg_ue`, `cd_ibge`) pairs of `polling_places`; null if the TSE code has none |
| `sg_ue` | text | TSE municipality code, 5 digits |
| `nr_zona`, `nr_secao`, `nr_local_votacao` | Int32 | zone, section and the place it votes at |
| `qt_eleitor` | Int64 | registered voters of the section (`QT_ELEITOR_SECAO`); null if missing or negative |
| `nr_local_votacao_original` | Int32 | `NR_LOCAL_VOTACAO_ORIGINAL` where it differs from the place; else null |

A place's registered voters are the sum of `qt_eleitor` over its sections (aggregated
sections included: they vote at their principal section's place).

## Checks the build enforces

Each raises `BuildError` before anything is uploaded; the ones that read rows write a
profile first (`terrain.profile`, counts only).

- The flood extent and the basin are not empty, and at most 1% of the extent's area
  lies outside the basin.
- Every layer exists and has features.
- The place key and the section key are unique.
- Each year's RS places without a coordinate are at most 5% of its RS places.
- Each year's RS sections whose (year, TSE code, zone, place) is not an RS place of
  `polling_places` are at most 1% of its RS sections.
- An RS TSE code has one IBGE code.
- Each downloaded file matches the SHA-256 in its manifest.

## Notes

The manifest `notes` give the areas in km² (extent, ADA, basin, extent outside the
basin), the features per layer, and per year: RS places, places without a coordinate,
places with a `panel_id`, and the count of each flag; RS sections, sections with no
place, sections without a voter count, and sections with an original place
(`moved_with_original`). Counts only, for the whole state.
