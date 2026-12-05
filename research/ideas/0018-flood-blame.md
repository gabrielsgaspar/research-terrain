---
id: "0018"
title: "Who gets blamed for a climate disaster? The 2024 Rio Grande do Sul floods at the polling place"
status: parked
created: 2026-12-03
updated: 2026-12-03
datasets:
  - polling_places
  - polling_stations_geocoded
  - municipalities
  - section_votes
  - tse_results
  - tse_candidates
kill_criteria:
  - "Scale (k1): fewer than 150 flooded exploration-half polling places with a 2020-2024 panel_id, or fewer than 10 exploration-half towns with at least 5 flooded and 5 dry places (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Power (k2): the minimum detectable effect on the 2020-2024 change in the mayor's-party vote share is above 3 percentage points, computed from the 2016-2020 within-town spread, with no outcome of this idea read (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Placebo (k3): the 2016-2020 flooded-dry gap in the same comparison is above 2 percentage points and significant at 5% (decided by the planner under Gabriel's delegation of 2026-12-03)."
related: []
---

# 0018: Who gets blamed for a climate disaster? The 2024 Rio Grande do Sul floods at the polling place

## Claim

In the April-May 2024 floods in Rio Grande do Sul, voters whose polling
place was flooded changed their vote for the mayor's party in October
2024 differently from voters at dry polling places in the same town. The
sign says whether voters punish a disaster (blind retrospection) or reward
the response to it. A second part asks the same of the federal
incumbent's party (PT) and the governor's party in the 2026 general
election, against 2022.

## Prediction

Declared before any vote was read; never tested, because the idea was
parked at the counts check.

- Blind retrospection: the mayor's party loses vote share at flooded
  polling places, relative to dry places in the same town.
- Rewarding relief and competence: it gains. Bechtel and Hainmueller
  (2011) found about +7 percentage points for the incumbent in flooded
  districts after the 2002 Elbe flood.
- Blame across levels: if voters blame the level that controls the
  failure, the city (pumps and dikes) loses and the federal government
  (the R$ 5,100 Auxílio Reconstrução) gains, or at least loses less.

## Why economists would care

- **Blind retrospection against rewarding relief.** Achen and Bartels
  (2016) argue that voters punish incumbents for events no one controls
  (the shark-attack example). Healy and Malhotra (2009, APSR) and Gasper and
  Reeves (2011, AJPS) find that voters reward relief and punish refused
  requests. The parameter is the vote response to a disaster.
- **Which level is blamed.** Clarity of responsibility (Powell and Whitten
  1993): Porto Alegre's flood defences are a city responsibility, the cash
  relief was federal, and the state ran the civil defence.
- **Climate adaptation.** If voters punish flooding, mayors have an
  electoral reason to invest in flood defences.

## Closest work

- Bechtel and Hainmueller (2011, AJPS): the closest design, flooded
  against dry districts after the 2002 Elbe flood.
- Cooperman (2022, Comparative Political Studies) and Bastos and Miller
  (IDB WP 455, 2013): drought emergency declarations and Brazilian
  incumbents, at the municipality level, about declarations rather than
  physical damage.
- Ítalo Soares (FGV thesis): flood and emergency declarations in
  2013-2016 and mayors' re-election, by municipality (as reported by
  Agência Pública, 19 August 2024).
- Augustin (Observatório das Metrópoles, Brasil de Fato, 26 September
  2024): a map of the mayor's 2020 vote at flooded and dry polling places
  in Porto Alegre, before the 2024 vote. Descriptive only: no change and
  no estimate.
- Searches in English and Portuguese on 2026-12-03 (w-ideas, then again by
  the designer w-flood) found no study of the 2024 floods' effect on votes
  at the polling-place level. Not done, as far as found.

## Scores (w-ideas vetting, 2026-12-03)

(1) economic question 4, (2) reach 5, (3) novelty 4, (4) data 3 (the
extent covers the Guaíba basin only; general-election sections are new),
(5) speed to a first gate 3. **Total 19.**

## Design (as stated) and why it was not run

The design was decided by the planner under Gabriel's delegation of
2026-12-03.

- **Treatment.** The polling place lies inside the validated Sentinel-2
  water and mud extent of 6 and 8 May 2024 (UFRGS, below). Sensitivity
  checks: a 100 m buffer around the extent, and the directly affected
  area (ADA) layer.
- **Sample.** Towns in the coverage of the Guaíba basin layer only.
  Exploration half only.
- **Comparison.** Within town: the change in vote share 2020 to 2024 at
  the polling place, flooded against dry, with town fixed effects and
  errors clustered by town (by neighbourhood or zone as a check).
- **Outcomes.** (1) Main: the vote share of the 2020 winner's party in the
  2024 mayoral first round, followed through mergers and federations with
  `src/terrain/parties.py`. (2) Turnout. (3) PT presidential share and the
  governor's party share, 2022 to 2026. That needed a stated rule because
  Eduardo Leite changed party (PSDB to PSD, 2025), and planner approval of
  the data size.
- **Placebo.** The same comparison for 2016 to 2020 (k3).
- **Gates.** k1, k2 and k3 in the front matter; k1 first, counts only.

### The counts check (2026-12-03)

Run by the planner from the w-flood worktree, with a script kept outside
the repository. It read the exploration lists, the built `polling_places`
(2016, 2020, 2024) and `municipalities`, and the UFRGS geopackage. It read
no votes. Treatment by the 2024 coordinate of each place.

- Rio Grande do Sul: 497 municipalities, 248 on the exploration half.
  Towns with a 2024 panel place inside the basin: 231, 119 on the
  exploration half.
- Exploration half, inside the basin, `panel_id` in 2020 and 2024: 2,164
  places in 119 towns.

| Treatment version | Flooded places | Dry places | Towns with any flooded | Towns with ≥ 5 flooded and ≥ 5 dry | Flooded places in those towns |
| --- | ---: | ---: | ---: | ---: | ---: |
| Extent (main) | 113 | 2,051 | 18 | 5 | 85 |
| Extent + 100 m | 153 | 2,011 | 28 | 7 | 111 |
| ADA layer | 93 | 2,071 | 22 | 2 | 53 |

k1 needs at least 150 flooded places and at least 10 towns with both
kinds. The main version has 113 places and 5 towns. The 100 m buffer
reaches 153 places but only 7 towns. **k1 fails under every version.**

Flooded places by town, exploration half (main extent; dry places in
brackets): Porto Alegre 56 (280), Lajeado 11 (28), Marques de Souza 7
(5), Agudo 6 (26), Cruzeiro do Sul 5 (17), Guaíba 4 (31), Triunfo 3 (23),
Novo Hamburgo 3 (52), Guaporé 3 (14), Vera Cruz 2 (30), Colinas 2 (2),
Faxinal do Soturno 2 (11), Dona Francisca 2 (5), Tapera 2 (11), Rio
Pardo 2 (45), Bom Retiro do Sul 1 (11), General Câmara 1 (9), Santa
Tereza 1 (2). Porto Alegre alone holds half of the flooded places.

Why so few: most of the worst-hit towns are on the confirmation half.
Canoas (30 places in the extent), São Leopoldo (12), Eldorado do Sul (9),
Encantado (13), Estrela (9), Roca Sales (6), Muçum (4), Arroio do Meio (7)
and Santa Cruz do Sul (16) are confirmation-half towns. The split is by
municipality (decision 0001, decision 0011), so this is a fixed feature of
the sample, not of the data.

Other counts from the same run:

- Placebo panel (`panel_id` in 2016, 2020 and 2024): 2,121 places, 111 of
  them flooded.
- Places moved after the flood: 128 exploration-half places in the basin
  lay in the extent by their 2020 location. The `panel_id` of 113 of them
  is found in 2024, and 3 had no `panel_id`. The TRE-RS moved 57 polling
  places in 27 towns after the flood (Jornal do Comércio, September 2024),
  so the moved places are the ones most likely to have been flooded.
- Coordinate quality: 1 of the 113 flooded places has an error bound above
  0.1 km.
- No 2024 `panel_id` is on more than one 2024 place.

k2 and k3 were not computed: k1 is first and failed.

## External validity

One event, one state, one basin. Any result would describe the 2024
Guaíba-basin flood, the largest in the state's records, in towns where the
flood dominated the campaign. It would not say how voters respond to
smaller or more frequent disasters, or in other states.

## What would reopen it

- **A design registered in advance and run once on the full sample.** The
  flooded towns are mostly on the confirmation half, so this one-event
  question may suit a single pre-registered run on both halves better than
  exploration. Gabriel's decision; the planner queues it for him.
- **A wider flood extent on an approved host** that covers more
  exploration-half towns, for example the INPE/ANA "mancha_v3" (the
  official federal extent, given to IBGE on 2024-06-19), if it appears on
  an approved host (data.inpe.br was refused on 2026-12-03). The counts
  check would then be run again with the same rules.

## Data needed

- Already built: `polling_places` (coordinates and `panel_id`),
  `polling_stations_geocoded`, `municipalities`, `section_votes`,
  `tse_results`, `tse_candidates`.
- New, not in the catalog (verified 2026-12-03):
  - UFRGS, "Banco de dados das cheias na Região Hidrográfica do Lago
    Guaíba em Maio de 2024", Zenodo record 12593168 (v1.1), licence
    CC BY 4.0. File `cheias_rhguaiba_2024_db_v11.gpkg`, 178,106,368 bytes,
    md5 `60e59ed5a6e1e799d8bed240670b80d3`. Zenodo sends a Content-Length
    and answers range requests; downloads often drop and must resume.
    Layers used: `rhguaiba_sentinel2_agua_obs_06052024_validada` (4,719
    polygons, 3,274 km²), `rhguaiba_sentinel2_lama_obs_20240506` (mud,
    108 polygons, 514 km², no validated version), and
    `rhguaiba-sinosgravatai_sentinel2_agua_obs_08052024_validada` (185
    km²). Their union is 3,950 km², all inside `rhguaiba_bacia` (85,262
    km²). Also `analise_ada_inundacao_20240506` (18,479 polygons, 6,089
    km²). All in EPSG:4326. The layer names in the file differ from the
    glossary CSV (dates written as 06052024 and 08052024).
  - TSE `votacao_secao_2022_RS.zip` (181,897,570 bytes) and
    `votacao_secao_2026_RS.zip` (149,832,038 bytes, last modified
    2026-10-26), both on cdn.tse.jus.br, for outcome 3.

## Provenance

- The question, theory, closest papers and scores are w-ideas' vetting
  (`_local/planner/ideas.md`, 2026-12-03).
- The design, treatment, sample, outcomes and kill rules k1-k3 were
  decided by the planner under Gabriel's delegation of 2026-12-03.
- The counts script and the data checks are the designer's (w-flood,
  2026-12-03); the planner ran the script with GCS credentials.
- Parking the idea at the counts check, with no campaign 0020, was
  decided by the planner under Gabriel's delegation of 2026-12-03.

## Status

- 2026-12-03: parked 2026-12-03 at the counts check: exploration half has
  113 flooded polling places in 5 towns with both kinds (rules 150 and
  10); most flooded towns are on the confirmation half.

## Log

- Owner pull request "Idea 0018: flood blame, parked at the counts check":
  this file.
- Owner pull request "Register idea 0018's design (0018_flood_blame)",
  2026-12-04, at Gabriel's request ("Register RS-floods design"): the plan
  `confirm/pap/0018-flood-blame.md`, the specification
  `confirm/specs/0018-flood-blame.yaml` and the registered analysis
  `src/terrain/registered/r0018/`; data in the owner data pull request
  (UFRGS layers, RS general-election sections, `flood_places`). The status
  stays parked: the idea waits for its confirmation run, not for
  exploration. No vote outcome was read on either half.
