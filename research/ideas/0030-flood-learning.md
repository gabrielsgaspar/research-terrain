---
id: "0030"
title: "Do towns learn from floods? Where cities grow after extreme rain"
status: exploring
created: 2026-12-04
updated: 2026-12-04
datasets:
  - mapbiomas_coverage_national
  - rain_exposure
  - ibge_boundaries_2024
kill_criteria:
  - "Too few events (gate, k1): fewer than 400 exploration-half towns with a first extreme-rain month in 2008-2020, at least 4 years after 2004, and at least 50 fringe cells (from the planner's idea list, wave 5, 2026-12-04; carried here by brief w-next2, decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "No within-town contrast (gate, k2): in most such towns the low-HAND share of fringe cells is below 10% or above 90% (same source)."
  - "Too little power (gate, k3): the minimum detectable effect on the low-HAND share of new urban land in the 4 years after the event, from the 2004-2008 spread, is above 5 percentage points (same source)."
related: ["0018", "0020"]
---

# 0030: Do towns learn from floods? Where cities grow after extreme rain

## Claim

After a town suffers extreme rain, its new urban land moves away from low-lying, flood-prone
ground: towns learn from floods. The rival claim is moral hazard: growth into the floodplain
goes on, or speeds up once relief money arrives. If towns learn, the response fades with time
since the event.

## Prediction

Written before any outcome was read (no MapBiomas urban value and no HAND value has been read
for this idea).

- **Learning:** in the years after a town's first extreme-rain month, the share of its new
  urban land that lies on low ground (height above the nearest drainage, HAND, of 3 m or less)
  falls, against the same town's high-HAND fringe and against towns not yet hit. The fall is
  largest in the first years and fades.
- **Moral hazard:** no fall, or a rise, more so where the town received federal disaster money.
- **Against the idea:** a jump near zero at a power that detects 5 percentage points.
- **Heterogeneity, declared now:** re-election-eligible against term-limited mayors (zoning is
  municipal), and towns that got federal disaster money against those that did not. No other
  cut.

## Why economists would care

- **Adaptation in land use, not spending.** The parameter is how the location of new
  development responds to an experienced disaster, and its half-life. Spending accounts cannot
  show it.
- **Learning and forgetting about rare events:** Gallagher (2014, *AEJ: Applied*), flood
  insurance take-up spikes and decays.
- **Persistence in flood-prone urban land:** Kocornik-Mina, McDermott, Michaels and Rauch (2020,
  *AEJ: Applied*), "Flooded Cities": activity comes back to low-elevation areas, except in
  recently settled ones.
- **Moral hazard from relief:** the "safe development paradox" (Burby 2006); Nishida, Sakurai
  and Severnini (2025, working paper): flood-hit Brazilian towns get more grants and do not
  spend more on urbanism or environment.

## Closest work (novelty check re-run, 2026-12-04)

Repository: ideas 0018 (blame for the 2024 Rio Grande do Sul floods, parked) and 0020
(adaptation in mayoral platforms after disasters, parked) use `rain_exposure` too; neither looks
at land use. Web searches of the same day (unverified unless noted):

| Paper | What it does | Verdict |
| --- | --- | --- |
| Kocornik-Mina, McDermott, Michaels and Rauch (2020), *AEJ: Applied* 12(2) | 53 large urban floods 2003-2008, night lights: activity recovers in place; only recently settled areas adapt | closest; global, about activity, not where new land is developed |
| Nishida, Sakurai and Severnini (2025, working paper; seen on the first author's site) | Floods and droughts and Brazilian municipal finance, DiD and matching: more grants, no more mitigation spending | closest in Brazil; spending only |
| Rentschler et al. (2023), *Nature*, "Global evidence of rapid urban growth in flood zones since 1985" | Settlements grew into present-day flood zones worldwide | descriptive, no response to events |
| Gallagher (2014), *AEJ: Applied* 6(3) | Flood insurance after floods, US | theory of learning and forgetting |
| MapBiomas fact sheets (2023; 2026 release) | Urban land within 3 m of water bodies grew 145% since 1985 | descriptive; source of the 3 m cut |
| Case studies: Palmares-PE after the 2010 flood (UFPE journal); São Paulo North Coast, February 2023 (*NHESS* 24, 3299, 2024); Barreiros-PE HAND study; INPE/FAPESP São Caetano do Sul | Single places | no panel design |

No study found estimates whether Brazilian towns redirect urban growth away from floodplains
after extreme rain. New, as far as found.

## Scores

The planner's five scores (w-ideas, wave 5, 2026-12-04), copied from its idea list:

| Economic question | Reach | Novelty | Data | Speed to a first gate | Total |
| --- | --- | --- | --- | --- | --- |
| 4 | 5 | 4 | 4 | 3 | 20 |

## Design

From the planner's idea list (wave 5, idea 17), carried by brief w-next2 and decided by the
planner under Gabriel's delegation of 2026-12-03, except where marked "designer".

- **Unit:** the 1 km cell of the project's Albers grid (the grid of
  `mapbiomas_coverage_national`), assigned to a town by its centroid
  (`ibge_boundaries_2024`). Exploration-half towns only.
- **Outcome:** the change in MapBiomas urban share (class 24, Collection 10) of a cell,
  2004-2024.
- **Hazard:** the share of the cell with HAND of 3 m or less (MapBiomas' "up to three metres"
  measure); 5 m as the robustness cut. Fixed before any outcome is read.
- **Event:** a town's first extreme-rain month in 2008-2020 under `rain_exposure`'s rule (a
  month above the town's own 99th percentile of its 1981-2010 monthly totals), computed from
  `rain_monthly.parquet`. `rain_exposure.parquet` applies the rule only inside the 48 months
  before each candidate registration (2016, 2020, 2024), so the first month of 2008-2020 needs
  the same rule on the monthly series (designer).
- **Fringe cells:** within 3 km of the town's 2004 urban footprint, with an urban share below
  50% in 2004.
- **Comparison:** a stacked event study. Within a town, low-HAND fringe cells against
  high-HAND fringe cells; towns not yet hit as controls. The main parameter is the change in
  the low-HAND share of new urban land in the 4 years after the event.
- **First gate** (counts and the pre-period only; it reads no urban change after an event):
  the k1 count, the k2 contrast, and the MDE from the 2004-2008 spread (k3).

## Rival explanations and limits

- **MapBiomas urban detection is coarse and yearly.** New urban land is detected late and in
  blocks; a 1 km cell mixes low and high ground. The HAND share is the cell's exposure, not a
  parcel's.
- **HAND from a 90 m model.** In flat areas a 3 m cut marks wide plains as low ground; a study of
  Barreiros-PE warns that HAND overstates flood risk on plains. The 5 m cut and k2 (no contrast)
  guard against a measure that does not vary within towns.
- **Extreme rain is not a flood.** A month above the town's 99th percentile is a proxy for an
  experienced flood. The optional check: the share of the May 2024 Rio Grande do Sul flooded
  area (UFRGS extent, Zenodo 12593168, CC BY 4.0, 178 MB) that falls in low-HAND cells.
- **k1's floor of 50 fringe cells may bind** (designer). Small towns have a 2004 footprint of
  1-2 km², so a 3 km ring may hold fewer than 50 cells; the gate must count it before anything
  else (agent-notes N018, N022). Not changed here.
- **Federal disaster money** needs a source not yet in the catalog (decrees of emergency or
  calamity, S2iD); the money cut waits for it.

## Data needed

- `mapbiomas_coverage_national` (in the catalog, acquired: manifest
  `data/manifests/acquire/mapbiomas_coverage_national.json`). Urban and native shares of every 1
  km cell, 2004-2024, Collection 10, CC BY 4.0. Raw holds both halves, so a **split build** is
  needed (a cell panel of exploration-half towns in `derived/`, the rest in `sealed/`).
- `rain_exposure` (built: `data/manifests/build/rain_exposure.json`): `rain_monthly.parquet`,
  every town and month 1981-2024.
- `ibge_boundaries_2024` (available): cell-to-town by centroid.
- **`merit_hand` (new; not in the catalog, so not in the front matter until its owner PR
  adds the entry).** Checked 2026-12-04 from the Earth Engine STAC record
  (`storage.googleapis.com/earthengine-stac/catalog/MERIT/MERIT_Hydro_v1_0_1.json`):
  - asset `MERIT/Hydro/v1_0_1`, an image (no years), band `hnd`, metres, pixel 92.77 m;
  - licence: dual, CC-BY-NC 4.0 or ODbL 1.0, user's choice (the record's `license` field reads
    ODbL-1.0). Use ODbL 1.0. The terms also say: "if your research outcome highly depends on the
    product, the developer would request co-authorship". **Gabriel should know this before a
    paper rests on it** (queue for him);
  - the STAC text for `hnd` describes it as "hydrologically adjusted elevations, also known as
    hand"; that text appears to mix up `hnd` with `elv`. The acquire should check, by counts
    only, that `hnd` is a height above drainage (most river pixels near 0 m), not an elevation;
  - one export: the share of each project 1 km cell with `hnd` ≤ 3 m and ≤ 5 m (two bands,
    uint16 × 10,000), about 40 MB. A GitHub runner has reached Earth Engine before (the
    MapBiomas acquires), so access is not new.
  - **Code needed (owner PR):** `src/terrain/earthengine.py` has the modes `shares`, `groups`,
    `log1p_mean` and monthly only, all built for class maps or yearly images. A share of a
    continuous band below a value, on an image with no years, needs a new mode (for example
    `below`), with tests on fixtures.
  - Fallback: none in the catalog. A global 30 m HAND (Donchyts et al. 2016) exists as an Earth
    Engine community asset (unverified); falling back to it changes the resolution and the
    licence, to be checked.
- Optional: the UFRGS May 2024 flood extent (Zenodo 12593168, CC BY 4.0, 178 MB), validation only.
- BigQuery: none. Model labels: none.

## Provenance

- The question, design, data plan, first gate, kill rules and scores: the planner's idea list
  (`_local/planner/ideas.md`, wave 5, idea 17, 2026-12-04, written by a subagent of w-ideas),
  carried into this file by brief w-next2; decided by the planner under Gabriel's delegation of
  2026-12-03.
- Designer (w-next2), 2026-12-04: the novelty check re-run (Rentschler et al. 2023 and the case
  studies added; Nishida, Sakurai and Severnini 2025 confirmed on the first author's site); the
  HAND asset id, band, pixel size and licence checked on the STAC record; the co-authorship
  clause and the `hnd` description flagged; the missing Earth Engine mode and the split build
  named; the first-event rule computed from `rain_monthly`; the warning on k1's 50-cell floor.
- Not looked at: no MapBiomas urban value, no HAND value and no rain value. Only the catalog,
  contracts, manifests and the STAC record.

## Status

- 2026-12-04: exploring (as brief w-next2 asks). Idea file only; no data pull request and no
  campaign yet.

## Log

- Idea file pull request: this file (brief w-next2).
