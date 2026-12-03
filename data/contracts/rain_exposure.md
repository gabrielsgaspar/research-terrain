# rain_exposure

Monthly precipitation of every municipality and its extreme-rain and drought
exposure before the 2016, 2020 and 2024 municipal elections (idea 0020; rules
decided by the planner under Gabriel's delegation of 2026-12-03 and fixed in
`src/terrain/builds/rain_exposure.py` before any platform was read). Built from
the acquire `chirps_monthly` (CHIRPS daily v2.0 summed by month in Earth
Engine), `ibge_boundaries_2024` (`BR_Municipios_2024.zip`) and
`municipalities`. Treatment-side data (decisions 0003 and 0011): not split by
half; written to `data/derived/rain_exposure/<hash>/`, where `<hash>` is
`content_hash` of the input SHA-256s, the catalog's `chirps_monthly`
`earthengine:` block and the code of the build, `terrain.earthengine` and
`terrain.builds.polling_place_tenure`.

## rain_monthly.parquet

One row per municipality (the 5,571 of `municipalities`) and month,
2008-01 to 2024-12, sorted by `cd_ibge`, `year`, `month`.

| Column | Type | Meaning |
| --- | --- | --- |
| `cd_ibge` | text | 7-digit IBGE code |
| `year` | Int32 | |
| `month` | Int32 | 1 to 12 |
| `precip_mm` | Float64 | the month's precipitation total, mm: the mean of the CHIRPS cells (0.05 degrees) the municipality's polygon overlaps, each weighted by the overlap's area (degrees squared x cos(latitude of the cell centre)), over the cells with data; null if none has data |
| `data_share` | Float64 | share of the overlap weight on cells with data, 0 to 1 |

## rain_exposure.parquet

One row per municipality and election (2016, 2020, 2024), sorted by `cd_ibge`,
`election`.

| Column | Type | Meaning |
| --- | --- | --- |
| `cd_ibge` | text | |
| `election` | Int32 | |
| `window_start`, `window_end` | text | `YYYY-MM`: the 48 months that end with the month before the deadline for registering candidacies (15 August 2016, 26 September 2020, 15 August 2024): 2012-08 to 2016-07, 2016-09 to 2020-08, 2020-08 to 2024-07 |
| `p99_mm` | Float64 | the town's 99th percentile (linear interpolation) of its 204 monthly totals, 2008-2024 |
| `max_mm` | Float64 | the window's largest monthly total |
| `months_above_p99` | Int32 | months of the window strictly above `p99_mm` |
| `exposed` | Boolean | `months_above_p99` > 0 |
| `spi12_min` | Float64 | the window's lowest 12-month standardized anomaly |
| `months_spi12_below` | Int32 | months of the window whose anomaly is below -1.5 |
| `drought` | Boolean | `months_spi12_below` > 0 |

The 12-month standardized anomaly of a month is the total of the 12 months
ending with it, minus the town's mean of such totals ending in the same
calendar month, over the standard deviation (`ddof` 1); totals exist from
2008-12, so each calendar month has 16 or 17 years. It is not a gamma-fitted
SPI. A town with a month without data has null exposure columns.

## Checks (the build stops and uploads nothing)

- Every municipality has a polygon; every polygon lies inside the CHIRPS grid.
- Each acquire file is uint16 with the catalog's shape.
- At most 5 municipalities lack data in some month.
- Each election's window lies inside the acquired months and has an anomaly
  for every month.

## Notes

Municipalities and months, cells overlapped, municipalities without data or
with months missing (by code), municipalities with under half their area
under data, and per election the window and the counts exposed, in drought,
both and neither.
