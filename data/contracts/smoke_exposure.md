# smoke_exposure

Smoke over every municipality in the six weeks before the 6 October 2024
municipal election, against the same weeks of 2020 and of 2016-2023, and
local fire in those weeks (idea 0023). The rules were decided by the planner
under Gabriel's delegation of 2026-12-03 and fixed in
`src/terrain/builds/smoke_exposure.py` and `src/terrain/earthengine_smoke.py`
before any vote was read.

- **Window:** 25 August to 5 October, both days included, the same calendar
  days every year 2016-2024.
- **AOD:** MODIS MAIAC aerosol optical depth at 0.55 um (MCD19A2 collection
  6.1 granules, Earth Engine). Only clear-sky retrievals count (`AOD_QA` cloud
  mask, bits 0-2, equal to 001). Each 1 km pixel takes the mean of its
  retrievals in the window; a 0.05 degree cell takes the mean of its pixels
  that have one. A day or a pixel without a retrieval is missing, never zero.
  MAIAC sometimes masks thick smoke as cloud: that weakens the contrast between
  smoky and clean towns; it does not create one.
- **Local fire:** MODIS MCD64A1 burned area (500 m, the day of the year each
  pixel burned). A town has `local_fire` when the burned share of its area
  inside the window is at least 1% in 2024 or in 2020. Analyses drop those
  towns, since their smoke may be their own fire.

Built from the acquire `modis_smoke` (one GeoTIFF per year on the
`chirps_monthly` 0.05 degree grid, bands `aod`, `aod_share`, `burned`),
`ibge_boundaries_2024` (`BR_Municipios_2024.zip`) and `municipalities`.
Treatment-side data (decisions 0003 and 0011): not split by half. Written to
`data/derived/smoke_exposure/<hash>/`, where `<hash>` is `content_hash` of the
input SHA-256s, the catalog's `modis_smoke` `earthengine:` block and the code
of the build, `terrain.earthengine_smoke`, `terrain.earthengine`,
`terrain.builds.rain_exposure` and `terrain.builds.polling_place_tenure`.

## Town means

A town's value is the mean over the cells its polygon overlaps (the
`rain_exposure` overlaps). Each cell is weighted by the overlap's area (degrees
squared x cos(latitude of the cell centre)):

- for AOD, also by the cell's share of pixels with a retrieval (`aod_share`);
- for the burned share, by area only, over the whole overlap.

## smoke_years.parquet

One row per municipality (every row of `municipalities`) and year, 2016-2024,
sorted by `cd_ibge`, `year`.

| Column | Type | Meaning |
| --- | --- | --- |
| `cd_ibge` | text | 7-digit IBGE code |
| `year` | Int32 | 2016 to 2024 |
| `aod` | Float64 | mean AOD in the window (unitless); null if no overlapped cell has a retrieval |
| `aod_data_share` | Float64 | share of the town's area weight on pixels with a retrieval, 0 to 1 |
| `burned_share` | Float64 | share of the town's area that burned inside the window, 0 to 1 |

## smoke_exposure.parquet

One row per municipality, sorted by `cd_ibge`.

| Column | Type | Meaning |
| --- | --- | --- |
| `cd_ibge` | text | |
| `aod_2024`, `aod_2020` | Float64 | `aod` of that year |
| `aod_2016_2023` | Float64 | mean of `aod` over 2016-2023; null if any of those years is null |
| `aod_diff` | Float64 | `aod_2024` - `aod_2020`: the exposure |
| `aod_diff_base` | Float64 | `aod_2024` - `aod_2016_2023`: the check |
| `aod_data_share_2024`, `aod_data_share_2020` | Float64 | `aod_data_share` of that year |
| `burned_share_2024`, `burned_share_2020` | Float64 | `burned_share` of that year |
| `local_fire` | Boolean | `burned_share_2024` >= 0.01 or `burned_share_2020` >= 0.01 (a share at 0.01 itself counts) |

## Checks (the build stops and uploads nothing)

- The acquire holds every year 2016-2024, and every municipality has a
  polygon.
- At most 5 towns, 2020 and 2024 together, have no AOD data. Before it stops,
  the build writes the towns with and without AOD data per year
  (`terrain.profile`, check `smoke_aod_coverage`).
- The acquire's own checks (`terrain.earthengine_smoke.check_file`):
  - uint16 and the grid's shape;
  - shares at most 10,000;
  - no AOD value in a cell without data, and none above 8,000 (AOD 8);
  - at least 40% of the grid's cells with AOD data.

## Notes

- Municipalities, years and window; cells overlapped.
- Towns without AOD data per year, and towns with under 50% of their area under
  AOD data (2024, 2020).
- Towns with local fire in 2024, in 2020 and in either year.
- Without local fire, both halves: the 10th, 50th and 90th percentiles of
  `aod_2020`, `aod_2024`, `aod_diff` and `aod_diff_base`. These are
  treatment-side numbers only.
