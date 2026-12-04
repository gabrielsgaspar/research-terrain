# municipal_neighbours

Which municipalities border which, from the IBGE 2024 municipal boundaries (idea 0026,
`research/ideas/0026-brokers-neighbours.md`). Idea 0026 drops towns that border a town with a
SAMU 192 base before their own first base, since they may already be served from next door.
The rule was decided by the planner under Gabriel's delegation of 2026-12-03 and fixed in
`src/terrain/builds/municipal_neighbours.py` before any outcome of idea 0026 was read. Built
through `pipeline/build/municipal_neighbours.py`.

## Inputs

- `ibge_boundaries_2024` (acquire manifest): `BR_Municipios_2024.zip`, read by
  `terrain.builds.rain_exposure.read_boundaries` (SIRGAS 2000 degrees; a town's parts are
  joined; the two lagoons of Rio Grande do Sul, 4300001 and 4300002, are dropped).
- `municipalities` (build manifest): `municipalities.parquet`, column `cd_ibge` (5,571 rows).

Every file must match the SHA-256 in its manifest.

## The rule

Two municipalities are neighbours when their polygons come within 0.0001 degrees (about
11 m) of each other: a shared edge or a shared corner ("queen" contiguity). The tolerance
absorbs the slivers and small gaps of a digitised map. Water does not join two towns: an
island municipality may have no neighbour, and the Rio Grande do Sul lagoons are not a
bridge.

## Output

`data/derived/municipal_neighbours/<hash>/neighbours.parquet` (zstd), sorted by `cd_ibge`,
`cd_ibge_neighbour`:

| column | type | meaning |
| --- | --- | --- |
| `cd_ibge` | str | 7-digit IBGE code |
| `cd_ibge_neighbour` | str | 7-digit IBGE code of a neighbour |

Each pair appears in both directions, once each; a town is never its own neighbour; a town
with no neighbour has no row. `<hash>` is `content_hash` of the input SHA-256s, the
tolerance and the code of this build, `terrain.builds.rain_exposure` and
`terrain.builds.polling_place_tenure`.

Geography, not an outcome (decisions 0003 and 0011): both halves in derived, no sealed
folder. Explore scripts restrict the towns they study; a neighbour of the other half may be
read for a treatment-side fact (such as its first SAMU year), never for an outcome.

## Checks (nothing is uploaded unless all pass)

- Every municipality of `municipalities` has a polygon.
- At most 40 municipalities have no neighbour (the islands). Above that, the build writes
  the profile `neighbours_isolated` (period `all`; `ok` with a neighbour, `empty` without)
  and stops.

## Notes

Municipalities and tolerance; pairs (both directions); municipalities with no neighbour;
polygons that shapely reports invalid (kept: the distance test still works on them);
neighbours per town (minimum, median, maximum). Counts only.

## Known limits

- A SAMU base also serves towns further away than the first ring; the rule sees only the
  first ring.
- Two towns across a narrow river, bay or reservoir that belongs to neither polygon are not
  neighbours.
