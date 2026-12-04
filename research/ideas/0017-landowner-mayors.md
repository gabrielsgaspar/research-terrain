---
id: "0017"
title: "Landowners in office: do mayors who own rural land tax land less?"
status: promising
created: 2026-12-03
updated: 2026-12-04
datasets:
  - tse_assets
  - candidate_rural_assets
  - tse_candidates
  - tse_results
  - mayor_incumbency_panel
  - municipalities
  - ibge_population_annual
kill_criteria:
  - "Too few races (k1): fewer than 600 exploration-half close mayoral races (h = 0.135) of 2012, 2016 and 2020 pooled where exactly one of the two finalists holds rural land or cattle under the main rule (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Too little power (k2): the minimum detectable effect on log ITR per hectare of farmland, years 1-4 of the term, is above 0.15 (against the IPEA decentralisation effect of about 9% and Caldeira, Moreira and Silva's -13.6% in the Northeast; decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Invalid design (k3): the validity omnibus randomisation p of decision 0017 is below 0.05 (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Weak measure (k4, only at the model-label step): classifier macro-F1 below 0.80 or two-pass kappa below 0.70 (decision 0018; decided by the planner under Gabriel's delegation of 2026-12-03)."
related: ["0012"]
---

# 0017: Landowners in office: do mayors who own rural land tax land less?

## Claim

A mayor who owns rural land pays the rural land tax (ITR) like any farmer. If policy follows
the policymaker's own interest, a landholding mayor makes the town collect less ITR: they do
not sign the agreement (convênio, Lei 11.250/2005) under which the town collects the tax itself
and keeps 100% of it instead of 50%, or they collect less once it is signed.

## Theory

Citizen-candidate models (Osborne and Slivinski 1996, QJE; Besley and Coate 1997, QJE,
`besleyEconomicModelRepresentative1997`) say the policymaker's own interests set policy. Land
taxation is the classic case of elite capture: landed elites block taxes on land (Bardhan and
Mookherjee 2000, AER; Galor, Moav and Vollrath 2009, REStud). The parameter is how much a
self-interested official cuts a tax they would pay themselves.

## Prediction

Written before any outcome of this idea was read.

- **H1 (main):** in close mayoral races where exactly one of the two finalists holds rural
  land or cattle, the town where the landholder narrowly won collects **less** ITR per hectare
  of farmland in years 1-4 of the term than the town where the landholder narrowly lost
  (negative jump at the cutoff). Outcome: log of the mean yearly ITR transfer to the town over
  years e+1 to e+4, per hectare of farm area (Censo Agropecuário 2017), with the log ITR per
  hectare of year e-1 as a control. Check: the same per inhabitant.
- **H2:** the landholder's narrow win lowers the chance that the town moves from the 50% share
  to the 100% share (signs the agreement) during the term, as inferred from the transfer series
  by a jump rule fixed in code.
- **One heterogeneity cut, declared now:** the Northeast against the rest (Caldeira, Moreira
  and Silva 2023 find their effect only there, -13.6%). No other cut is tested.
- Against the idea: a jump near zero at a power that detects 0.15, or a positive jump.

## Design (as decided)

Decided by the planner under Gabriel's delegation of 2026-12-03 (brief w-land), before any data
of this design was read.

- **Races:** close mayoral races of 2012, 2016 and 2020, exploration half only, two finalists
  (the `mayor_incumbency_panel` finalists), exactly one of whom holds rural land or cattle
  under the main rule. 2008 is descriptive only (its asset file has no type codes, so the
  measure rests on words alone); 2024 is descriptive only (too few years after it).
- **Running variable:** the landholder's vote margin over the other finalist in the deciding
  round. Bandwidth h = 0.135 with a triangular kernel, from Klasnja and Titiunik (2017, APSR),
  as in idea 0012 (decision 0017 point 1); robustness bandwidths 0.10 and 0.20, all reported
  (point 5). Local linear, municipality-clustered errors; p-values by randomisation inference
  (re-flipping races), validity tested with the estimator itself (decision 0017 point 2).
- **Treatment measure, stage 1 (the gate and the main run):** rule-based
  (`src/terrain/ruralassets.py`): an asset of type 14 "Terra nua" (from 2012) or a text naming
  rural land, farm area or cattle on a property or goods item, with a narrow word list tested
  for false matches. **Declared alternative measure:** Caldeira, Moreira and Silva's rule
  (farming occupation codes 234, 601, 602, 606, or more than R$ 500,000 of items naming
  fazenda, gado, sítio or agropecuária), reported next to the main one.
- **Stage 2 (only if the gate survives, an owner step):** model labels under decision 0018 for
  at most 15,000 asset texts of exploration-half finalists, stratified; the classifier is
  killed under k4. It may later bring 2008 back as a fork. No labelling starts without the
  planner's go.
- **Gate first:** counts, validity and power, reading no outcome after the election. Power
  (k2) uses the lagged outcome as a stand-in (as campaign 0014's gate did).
- **VTN** (the bare-land value the town reports, 2020 cycle) is out of scope for now.

## Why economists would care

- A direct test of the citizen-candidate model on the tax most exposed to the policymaker's
  own wealth, with a close-race design rather than a comparison of towns.
- Land taxes are low and badly collected across developing countries; whether local control
  of a land tax is undone by who holds office matters for decentralisation policy (the ITR
  agreement covered about 1,400 towns by 2026, as reported in the press).

## Closest papers

Novelty check re-run on 2026-12-03 (repository scan: nothing on ITR or candidate assets; Zotero
notes: Besley and Coate only; web searches, unverified unless noted).

| Paper | What it does | Verdict |
| --- | --- | --- |
| Caldeira, Moreira and Silva (2023), "Clientelismo e descentralização do imposto sobre terras rurais no Brasil", *Revista Brasileira de Ciência Política* 42, doi 10.1590/0103-3352.2023.42.272008 (full text read on SciELO, 2026-12-03) | Ruralist mayor (farming occupation, or rural assets above R$ 500,000 in the TSE declarations) and log ITR revenue; difference-in-differences with entropy balancing, the 1,178 towns that took over the ITR in 2009, 2009-2016. No effect for Brazil; -13.6% in the Northeast | **closest; partly explored**. This idea tests it with close races, all towns, 2012-2020, per-hectare revenue and the agreement as an outcome |
| Katovich and Moffette, "Does Local Politics Drive Tropical Land-Use Change?" (working paper) | Amazon politicians linked to their properties, close mayoral races; land use, not taxation | related (unverified) |
| Climate Policy Initiative WP 004 (2021), "Cutting Special Interests by the Roots" | Farmer mayors by occupation and deforestation | related (unverified) |
| Caldeira, Ehrl and Moreira (2023), *European Journal of Political Economy* 78, 102396 | ITR decentralisation raises collection (+42% in year 1, +109% by year 8), DiD 2002-2017; no politics | background (unverified) |
| Bragança et al. (IDB, about 2024), "Empowering Local Governments: Evidence from Rural Land Tax Decentralization" | Decentralisation, land use and environment; mayors' traits balanced across adopters | background (unverified) |
| Quadros, Oliveira, Gonçalves and Teixeira (2024), *Revista de Economia e Sociologia Rural* 62(4) | Agreements in Rio Grande do Sul, DiD 2002-2019: up to +35% ITR | background (unverified) |
| IPEA DiD 2006-2010 on decentralisation | up to +8.8% revenue | the k2 benchmark (unverified) |
| Christensen et al. (2020/2021, JPE / J. Politics), "The Politics of Property Taxation" | Close local races and cadastre updates (urban property tax) | related design (unverified) |

## Scores

The planner's five scores (w-ideas, wave 1, 2026-12-03), with novelty lowered from 4 to 3 by
the planner on 2026-12-03 after Caldeira, Moreira and Silva (2023) was found (decided by the
planner under Gabriel's delegation of 2026-12-03):

| Economic question | Reach | Novelty | Data | Speed to a first gate | Total |
| --- | --- | --- | --- | --- | --- |
| 4 | 4 | 3 | 4 | 3 | 18 |

## Data needed

- `tse_assets` (new acquire) and `candidate_rural_assets` (new build): the treatment.
- `tse_results`, `tse_candidates`, `mayor_incumbency_panel`, `municipalities`,
  `ibge_population_annual`: races, finalists and population.
- `tesouro_transfers_2007` to `tesouro_transfers_2026` (acquires; the Tesouro Transparente
  "Transferências Constitucionais para Municípios" files, licence ODbL) and
  `ibge_farm_area_2017` (acquire; Censo Agropecuário 2017, SIDRA table 6754).
- `landowner_mayor_panel` (build, split by half): the races with both finalists' flags, the
  farm area and the ITR columns; rules in `src/terrain/itr.py`.

## Provenance

- 2026-12-03: while probing the Tesouro files' layout (before any design rule was fixed), a
  probe script printed the first data rows of some files: CIDE and FPM transfer amounts of one
  municipality (Acrelândia, AC). No ITR row or amount was seen, and the town's half was not
  looked at. Probes printed labels and counts only after that. Recorded at the planner's
  request.
- All ITR rules (the items summed, the month keys, the agreement jump rule) were fixed in
  `src/terrain/itr.py` before any ITR amount was read; the probes that settled the item labels
  printed labels, counts and signs only.
- Rules added after the first real builds stopped, from labels, months, counts and shapes only,
  never an amount (decided by the planner under Gabriel's delegation of 2026-12-03):
  - `AJUSTE FUNDEB` rows count as ITR: gross ITR is every row whose item is `ITR` (run
    47208329364 stopped on 2,048 such rows of the 2020-01 file).
  - **2022 is an unknown year for every town.** The source never published October 2022, and
    ITR money comes in around the September due date, so an 11-month 2022 would understate
    towns unevenly; a year unknown for all is the same for all. The 2020 cycle's term mean uses
    2021, 2023 and 2024; the agreement rule skips 2022. Filling October from CGU's Portal da
    Transparência was weighed and not taken.
  - `-` is read as 0, and the early copy of 2023-03 is left out, superseded by two later copies
    that agree (run 47210365545; `data/contracts/landowner_mayor_panel.md`).

## Status

- 2026-12-03: exploring. Designed for campaign 0019 under the planner's delegation of
  2026-12-03; the campaign pull request follows the data pull requests.
- 2026-12-04: promising, the recommendation of campaign 0019's close-out report (`research/campaigns/0019-landowner-mayors/report.md`); Gabriel accepts it by approving this pull request. The gate and the main run survived, as did three forks, but the year before the election already jumps by 0.233 log points (randomisation p 0.064), and nothing here is a finding.

## Variants tried

- f1, parent step s2: bandwidth h = 0.10 in place of h = 0.135; survived (fork).
- f2, parent step s2: treatment measure under the CMS rule in place of the rule-based landholder measure; survived (fork).
- f3, parent step s2: log ITR per inhabitant in place of per hectare in the placebo and power blocks; survived (fork).

## Log

- 2026-12-03: idea file, rule-based measure and the asset build (#589); the ITR and farm-area
  acquires (#595); the panel build `landowner_mayor_panel` (owner pull request "landowner
  mayors: the panel").
