---
id: "0023"
title: "Smoke and green platforms in the 2024 municipal election"
status: dead
created: 2026-12-04
updated: 2026-12-04
datasets:
  - modis_smoke
  - smoke_exposure
  - platform_segments
  - platform_adaptation
  - tse_candidates
  - tse_results
  - municipalities
  - ibge_boundaries_2024
kill_criteria:
  - "Scale (k1): fewer than 400 exploration-half 2024 mayoral races (round 1) in the analysis sample (no local fire, AOD data in 2020 and 2024) with exactly one green-platform candidate by the keyword measure. A green platform has a share of keyword segments at or above the 75th percentile of 2020 exploration-half platforms with text (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Exposure (k2): in the same sample, the mean AOD difference (2024 minus 2020, 25 August to 5 October) of the top tercile of towns minus that of the bottom tercile is below 0.1 AOD (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Power (k3): the minimum detectable effect (80% power, 5% two-sided) of the green-candidate x top-versus-bottom-tercile interaction on vote share is above 3 percentage points, computed from 2020 races' spread of the green candidate's vote share minus the other candidates' mean, with no 2024 vote read (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Measure (k4, at the measure step): on platform_adaptation's labels, the cross-validated F1 of the merged GREEN class (ADAPT_SPECIFIC, ADAPT_GENERIC or ENV_OTHER, against RELIEF and NONE; quality.json cv_f1_green) below 0.80, or two-pass Cohen's kappa on the classes below 0.70. Set by the planner under Gabriel's delegation of 2026-12-03, on 2026-12-04, AFTER idea 0020's group F1s were seen (forking-paths flag for Gabriel). Under the earlier four-group reading (macro-F1 0.689) the measure fails. The result (0.8119) was foreseeable from ENV_OTHER's F1 (0.806): treat k4 as not pre-registered (see Provenance)."
related: ["0020", "0018"]
---

# 0023: Smoke and green platforms in the 2024 municipal election

## Claim

Personal experience of environmental harm raises demand for environmental
policy. In late August and September 2024, smoke from record Amazon and
Pantanal fires covered much of Brazil, including towns far from any fire.
Mayoral platforms had been filed with the candidacies by 15 August 2024,
before the smoke. So in towns that got more smoke, candidates whose filed
platform held environmental commitments gained votes, relative to the other
candidates in the same race, over towns that got less.

## Prediction

Written before any 2024 vote was read.

- Main: within a race (mayoral round 1, 2024), the vote share of the
  green-platform candidate minus the other candidates' rises with smoke (the
  2024 minus 2020 AOD difference): a positive green x smoke interaction.
- No difference, or a negative one, counts against the idea. Monteiro (2024)
  finds no green turn after fires in Brazil, so a null is a live outcome.
- Secondary: the incumbent party's vote change, 2020 to 2024, falls with
  smoke (blame for the shock), as air pollution hurts incumbents in Germany
  (Bellani et al. 2024).

## Why economists would care

- Whether experienced environmental harm moves political demand
  (Hazlett and Mildenberger 2020, APSR), here with smoke, a harm felt far
  from the fire, rather than fire proximity.
- Identification: the platform is filed before the shock, so whether a
  candidate is green is fixed before the smoke. Studies that read rhetoric
  after a shock cannot separate candidates' response from voters'.

## Closest work

From w-ideas' vetting (`_local/planner/ideas.md`, section 9, 2026-12-03),
re-checked by the designer (w-smoke) on 2026-12-04 with web searches.

- Hazlett and Mildenberger (2020, APSR), "Wildfire exposure increases
  pro-environment voting within Democratic but not Republican areas":
  wildfire proximity and California climate ballot measures.
- Monteiro (2024, FGV working paper), "Playing with fire: do forest fires
  ignite green votes in Brazil?": fire counts and votes for the greenest
  gubernatorial candidate, 1998-2022, a weak negative link. Governors and
  fires, not smoke or platforms.
- Sweden, 2018 wildfires (Electoral Studies, 2024): the Green party's vote
  rose about 1 percentage point in affected municipalities (abstract,
  unverified).
- Bellani et al. (2024, PNAS): air pollution on election day moves votes
  away from incumbents in Germany (abstract, unverified).
- Idea 0020's list (Le Pennec 2026; Vieira 2025; the RS 2024 platform study):
  platforms or disasters, never smoke.
- Press, 2024: CNN Brasil found that 8 of the 10 towns with the most fires
  elected mayors with no fire-fighting proposals in their platforms
  (descriptive).
- Health studies of Brazilian smoke (birth weight, PMC9903686): the exposure
  is real and felt.
- Not done, as far as found: smoke and the 2024 municipal vote, or filed
  platform content interacted with an environmental shock.

## Scores (w-ideas vetting, 2026-12-03)

(1) economic question 4, (2) reach 4, (3) novelty 3 (the Hazlett-Mildenberger
logic, a new setting and identification), (4) data 3, (5) speed to a first
gate 4. **Total 18.**

## Design

Decided by the planner under Gabriel's delegation of 2026-12-03, before any
vote was read.

- **Unit.** Candidacy in the 2024 mayoral race, round 1, exploration half
  only. Analysis sample: towns without local fire and with AOD data in 2020
  and 2024.
- **Exposure (`smoke_exposure`).** Aerosol optical depth (MODIS MAIAC,
  MCD19A2, Earth Engine), the town's mean over 25 August to 5 October 2024
  minus the same days of 2020 (`aod_diff`); the 2024 minus 2016-2023 mean is
  a check (`aod_diff_base`).
  - Only clear-sky retrievals (cloud mask 001). Each 1 km pixel's mean over
    the window, then the area-weighted town mean. A day without a retrieval
    is missing, never zero.
  - Stated limit: MAIAC sometimes masks thick smoke as cloud. That weakens
    the contrast; it does not create one.
  - Local fire: a town is dropped when MODIS MCD64A1 burned area inside the
    window is at least 1% of its area in 2024 or in 2020. MCD64A1, not
    MapBiomas Fogo: its day of burning fits the window exactly, where
    MapBiomas' monthly maps would need whole months.
- **Green platform, stage 1 (gate): keyword measure.** Rule-based, in code
  with tests, on `platform_segments` text: a segment is green when it
  matches the list (meio ambiente, desmatamento, queimadas, incêndios
  florestais, sustentabilidade, reflorestamento, arborização, áreas verdes,
  clima, carbono, energia solar and the like).
  - A platform is green when its share of green segments is at or above the
    75th percentile of 2020 exploration-half platforms with text. The cutoff
    comes from 2020 text only.
  - Why a share and not "any green segment": most platforms likely carry a
    "Meio Ambiente" chapter, so "any" would mark nearly every candidate green
    and k1 would die on the definition. The gate also reports k1's count
    under "any segment".
- **Green platform, stage 2 (measure step).** Idea 0020's classifier
  (`platform_adaptation`): the share of segments classed ENV_OTHER,
  ADAPT_SPECIFIC or ADAPT_GENERIC, at or above the 75th percentile of 2020
  exploration-half platforms. No extra model labels for this idea; it
  reuses idea 0020's.
- **Comparison.** Vote share of the green-platform candidate against the
  others in the same race, x smoke: the continuous AOD difference, and the
  top against the bottom tercile. Race fixed effects; standard errors
  clustered by town. Secondary: the incumbent party's vote change 2020 to
  2024 x smoke.
- **Gate first.** Counts, the exposure's spread and power, with no 2024
  vote read: k1-k3 in the front matter; k4 at the measure step.

## Data needed

- New, this idea's owner pull request:
  - `modis_smoke`: Earth Engine export, one GeoTIFF per year 2016-2024 on
    the `chirps_monthly` 0.05 degree grid, bands `aod`, `aod_share`,
    `burned` (`src/terrain/earthengine_smoke.py`).
    - Probe of 2026-12-04 (planner, read-only): MCD19A2 granules cover 42 of
      42 window days in every year 2016-2024 (4,908-5,187 granules a
      window). MCD64A1 has 3 images for August-October of each year; its
      last image is 2026-09-01.
  - `smoke_exposure`: town means and the local-fire flag
    (`src/terrain/builds/smoke_exposure.py`).
- Shared with idea 0020 (built by its owner pull requests):
  `platform_segments` (text, 2020 and 2024) and `platform_adaptation`
  (classes; labels not yet drawn).
- Already in the catalog: `tse_candidates`, `tse_results`, `municipalities`,
  `ibge_boundaries_2024`.
- Owner steps: none new. Idea 0020's `pypdf` and its labelling route cover
  the platforms. Hand labels (decision 0018, point 7) are needed before any
  registration.

## Provenance

- The question, theory, closest papers and scores are w-ideas' vetting
  (`_local/planner/ideas.md`, section 9, 2026-12-03).
- Exposure window, AOD rule, the burned-area source (MCD64A1), the 1%
  local-fire rule, the green-platform definitions (keyword gate, then idea
  0020's classes; the 75th percentile of 2020 cutoff), the design and kill
  rules k1-k4 were decided by the planner under Gabriel's delegation of
  2026-12-03.
- **Forking-paths flag for Gabriel: k4 was changed after a quality result
  was seen.** On 2026-12-04, idea 0020's measure failed idea 0020's own
  k2: cross-validated macro-F1 on four groups 0.689, with group F1s
  SPECIFIC 0.687, OTHER_RISK 0.281, ENVIRONMENT 0.806 and NONE 0.982; kappa
  on the classes 0.987. k4 first copied that rule, so it would have failed
  too. The planner then reset k4, under the same delegation, to the binary
  measure this idea uses: the F1 of the merged GREEN class (at least 0.80)
  and the kappa on the classes (at least 0.70), from the same labels. The
  reason: this idea's measure has always been binary (green against not
  green); idea 0020's four groups split it. The rule was chosen with the
  group F1s in view and before the GREEN F1 was computed. No vote was read.
  - **The outcome was foreseeable (planner, 2026-12-04).** k4 (binary
    GREEN F1 >= 0.80) was set after idea 0020's group F1s were seen.
    ENV_OTHER, with 1,085 of the 1,265 green labels, had F1 0.806 then,
    so a GREEN F1 near 0.81 was foreseeable. The result, 0.8119 (the
    `platform_adaptation` build of run 47262527376), passes by 0.012.
    **Gabriel should treat k4 as not pre-registered.**
- The novelty re-check, the probe script and the data plan are the
  designer's (w-smoke, 2026-12-04).

## Variants tried

None: no fork was declared.

## Status

- 2026-12-04: exploring. Data pull requests first; campaign 0024 once the
  data is built.
- 2026-12-04: dead, the recommendation of campaign 0024's close-out report (`research/campaigns/0024-smoke-green-platforms/report.md`); Gabriel accepts it by approving this pull request. The gate passed on scale (689 one-green races) and smoke spread (gap 0.2200 AOD) but was killed on power: the minimum detectable effect was 7.062 percentage points against a limit of 3, and no fork was declared.

## Log

- Owner pull request "Idea 0023 and the smoke data (modis_smoke,
  smoke_exposure)": this file.
- 2026-12-04, owner pull request "Idea 0023: k4 on the GREEN class F1":
  k4 reset after idea 0020's group F1s (see the flag in Provenance);
  `platform_adaptation` reports `cv_f1_green`.
- 2026-12-04, owner pull request "Idea 0023: k4 is not pre-registered":
  `cv_f1_green` 0.8119 passes k4 by 0.012, a result foreseeable from
  ENV_OTHER's F1 (see Provenance).
- 2026-12-04: Gabriel accepted k4 (the binary GREEN-class F1 rule, flagged as not pre-registered) in the planner session: "I accept k4." Campaign 0024 set active.
