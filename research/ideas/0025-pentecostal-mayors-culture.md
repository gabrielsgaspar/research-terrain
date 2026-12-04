---
id: "0025"
title: "Pentecostal mayors and culture: do church-linked parties cut public festivals?"
status: dead
created: 2026-12-04
updated: 2026-12-04
datasets:
  - mayor_incumbency_panel
  - municipalities
  - ibge_population_annual
  - tesouro_finbra
  - tesouro_siconfi_dca
  - culture_spending_panel
kill_criteria:
  - "Scale (k1): fewer than 300 exploration-half mayoral close races (decision 0017 bandwidth 0.135, 2008-2020) with exactly one PRB/Republicanos or PSC finalist (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Power (k2): the minimum detectable effect on the culture share of total spending over the term is above 0.25 SD of that share, the SD taken from the pre-period spread only (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Validity (k3): the decision 0017 validity omnibus has p below 0.05 (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Lagged-outcome placebo (k4, decision 0017 point 3): the jump in the culture share of the year before the election is larger than 0.25 SD and its p is below 0.05 (decided by the planner under Gabriel's delegation of 2026-12-03)."
related: ["0012", "0015", "0019", "0022", "0024"]
---

# 0025: Pentecostal mayors and culture

## Claim

Who runs the town hall changes what culture it pays for. When a finalist of a party tied to
Pentecostal churches (PRB/Republicanos, linked to the Universal Church; PSC, linked to the
Assembleias de Deus) narrowly wins the mayoralty, the town spends a smaller share of its
budget on culture (budget function 13, "Cultura"), and on cultural events (subfunction 392,
"Difusão Cultural", which pays for Carnival, São João and other popular festivals), than
where such a finalist narrowly loses.

## Prediction

Declared before any outcome of this idea was read.

- The culture share of total committed spending over the term (years e+1 to e+4) is lower
  where the Pentecostal-party finalist narrowly won.
- The same sign for the Difusão Cultural share and for culture spending per inhabitant.
- Against the idea: no jump at the threshold, or a rise. A rise would fit "gospel festivals"
  replacing secular ones inside the same budget line, which these data cannot tell apart.

The parameter is how much the religious identity of the executive changes the public
provision of culture.

## Why economists would care

- **Identity of the policymaker.** Whether who governs matters beyond the median voter
  (Pande 2003, AER; Besley and Coate 1997, QJE; Chattopadhyay and Duflo 2004).
- **Religion and public goods.** A culture war over secular and Afro-Brazilian festivities,
  in a country where evangelicals grew from 9% (1991) to about 27% (2022) of the population.

## Closest work (novelty check, 2026-12-04)

Repository scan (`.claude/skills/campaign-design/scripts/novelty_scan.py` on cultura,
festival, carnaval, pentecostal, evangelical, Republicanos, PSC, função 13, FINBRA,
Siconfi): idea 0022 uses the same party set for church openings; ideas 0015 and 0019 study
show contracts and their timing, not who governs. Web searches in English and Portuguese the
same day (unverified):

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| Close races of Pentecostal-party mayors | explored (other outcome) | Mello and Garcia (2026, arXiv 2602.19388): PRB or PSC finalists, teen births +3 per 1,000, through school personnel, not spending |
| Evangelical growth and politics | explored (other direction) | Araújo (2025, PSRM); Boas (2014; 2023 book) |
| Public money for religious and gospel events | descriptive (press, audit courts) | Agência Pública (2026) on São Paulo's "gospel Carnival"; TCE-PB thematic audit 02/2025 on festivities; O Globo count of 38 towns funding religious events (2024-2025) |
| Culture spending under Pentecostal-party mayors | new, as far as found | no study found |

Novelty is moderate: the design is Mello and Garcia's, with a new outcome.

## Scores (w-ideas vetting, copied by the planner's brief)

(1) economic question 4, (2) reach 4, (3) novelty 3, (4) data 3, (5) speed to a first gate 3.
**Total 17.**

## Design

Decided by the planner under Gabriel's delegation of 2026-12-03.

- **Races.** Mayoral races of 2008, 2012, 2016 and 2020 (`mayor_incumbency_panel`) whose two
  finalists include exactly one of PRB/Republicanos (10) or PSC (20), idea 0022's design A
  and Mello and Garcia's set, party numbers followed through mergers with
  `src/terrain/parties.py`. Running variable: that finalist's vote margin; bandwidth 0.135
  and validity tests as decision 0017.
- **Outcome.** The culture share (function 13) of total committed spending, summed over
  years e+1 to e+4, controlling for the share in year e-1. Secondary: the Difusão Cultural
  (subfunction 392) share and culture spending per inhabitant.
- **Data.** Spending by function from the Tesouro's own files only: FINBRA 2005-2012
  (`tesouro_finbra`) and the Siconfi annual accounts, Annex I-E, 2013-2024
  (`tesouro_siconfi_dca`). Both are committed spending (empenhada). No BigQuery: the Base
  dos Dados Siconfi tables give no dry-run byte estimate.
- **Gate (counts, design and power; no outcome of a term is read).** k1-k4 above, on the
  exploration half; k2 and k4 use years before each election only.
- No model labels: the treatment is a party, the outcome a budget line.

## Limitations stated in advance

- **A budget line is not a festival.** Function 13 mixes heritage, libraries and events;
  392 is closer to events but also pays for gospel festivals. A shift from Carnival to a
  gospel event inside 392 is invisible here.
- **Declared, not audited.** Towns classify their own spending; some book shows under
  tourism (23.695) or administration.
- **Missing years.** A town that did not declare a year is missing, not zero; the term
  outcome needs all four years or is null.
- **A seam in 2013.** FINBRA to Siconfi changes the source, not the classification
  (Portaria 42/1999 throughout); year effects absorb level shifts.

## Data needed

- In the catalog, built: `mayor_incumbency_panel`, `municipalities`, `ibge_population_annual`.
- New: `tesouro_finbra` (acquire, 8 zips, 69 MB), `tesouro_siconfi_dca` (acquire, four
  groups of three years from the Siconfi API) and `culture_spending_panel` (build:
  town-year culture, Difusão Cultural and total spending with population, split by half).
  The FINBRA files are Microsoft Access databases, read with the `access-parser` package
  (to be added to `uv.lock` in its own pull request).

## Provenance

- The question, theory, closest papers, power sketch and scores are w-ideas' vetting
  (`_local/planner/ideas.md`, idea 5, 2026-12-03). The designer (w-festivals) re-ran the
  novelty check on 2026-12-04 and added the press and audit-court sources.
- Data sources, design, outcome, kill rules and "no model labels": decided by the planner
  under Gabriel's delegation of 2026-12-03.
- Suggested by the designer: the Siconfi API per municipality (the bulk download needs a
  captcha), the four acquire groups, committed spending as the stage, `access-parser` for
  the FINBRA databases.

## Status

- 2026-12-04: exploring. Owner data pull requests in preparation (acquires, the reader
  dependency, the panel build); campaign 0026 to follow.
- 2026-12-04: dead, the recommendation of campaign 0026's close-out report (`research/campaigns/0026-pentecostal-culture/report.md`); Gabriel accepts it by approving this pull request. The gate was killed on power (456 races; minimum detectable effect 0.565 SD against a limit of 0.25 SD), and the one fork (change-form stand-in, 0.721 SD) was killed too.

## Variants tried

- f1 (parent step s2): power stand-in changed to the change in the culture share inside the pre-period (share of years e-2 to e-1 minus the share of year e-3) in place of the level share of e-3 to e-1; killed (fork).

## Log

- Owner pull request "Idea 0025: FINBRA and Siconfi spending-by-function acquires": this file.
- Owner pull request #700: the `access-parser` dependency (accepted by the planner under
  Gabriel's delegation of 2026-12-03).
- Owner pull request "Idea 0025: culture_spending_panel build": the panel, split by half,
  with 63 reviewed name variants listed by the designer.
