---
id: "0022"
title: "Does political power grow churches? Close races, Pentecostal mayors and the founding of churches"
status: parked
created: 2026-12-03
updated: 2026-12-04
datasets:
  - mayor_incumbency_panel
  - tse_candidates
  - tse_results
  - municipalities
  - ibge_population_annual
  - receita_cnpj_religious
  - ibge_census_religion_2022
  - religious_org_panel
kill_criteria:
  - "Scale (k1): fewer than 300 exploration-half mayoral close races (decision 0017 bandwidth 0.135, 2008-2020) with exactly one PRB/Republicanos or PSC finalist AND fewer than 1,000 exploration-half council close pairs (0.50%, 2008-2020) with exactly one religious-titled candidate: both designs fail (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Measure (k2a): the correlation across exploration-half towns of the 2022 stock of religious establishments per head with the 2022 Census evangelical share (SIDRA 9537) is below 0.3. The stock includes Catholic parishes, so the bar is lower than the 0.5 first proposed for an evangelical-only stock (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Power (k3): the minimum detectable effect on religious establishments opened per 10,000 inhabitants in the term (years e+1 to e+4), from pre-period spread only, is above 25% of the pre-period mean (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Validity (k4): the decision 0017 validity omnibus has p below 0.05 (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Denomination labels (stage 2, decision 0018, only after the gate survives and the planner says go): classifier macro-F1 below 0.80 or two-pass kappa below 0.70 kills the denomination split; the all-religious outcome stays (decided by the planner under Gabriel's delegation of 2026-12-03)."
related: ["0011", "0012", "0021"]
---

# 0022: Does political power grow churches?

## Claim

Who holds local office changes how fast churches are founded in a town. When a finalist of a
party tied to Pentecostal churches (PRB/Republicanos, PSC) narrowly wins the mayoralty, or a
council candidate with a religious title narrowly wins a seat, more religious organizations
open in the town during the term than where they narrowly lose: office brings permits, land,
public events and attention that lower the cost of opening a church.

## Prediction

Declared before any outcome of this idea was read.

- Religious establishments opened per 10,000 inhabitants in the term (years e+1 to e+4) are
  higher where the Pentecostal-party finalist (design A) or the religious-titled council
  candidate (design B) narrowly won.
- Stage 2 only (denomination labels): the rise is in evangelical, mostly Pentecostal,
  organizations; Catholic parishes and Afro-Brazilian terreiros do not rise, or fall.
- Against the idea: no difference at the threshold, or a rise of the same size in every
  denomination (a general effect of who governs, not of church ties).

The parameter is the elasticity of church entry to who holds local office.

## Why economists would care

- **The supply side of religion.** Churches grow where entry is cheap and the state favours
  them (Iannaccone 1991; Gill 2008, *The Political Origins of Religious Liberty*; Barro and
  McCleary 2005, QJE, on state religion).
- **The reverse of the usual question.** Costa, Marcantonio and Rocha (2023, JEEA) and
  Araújo (2025, PSRM) ask whether religious growth changes politics; this asks whether
  political power changes religious growth.

## Closest work (novelty check, 2026-12-03)

Repository scan (`.claude/skills/campaign-design/scripts/novelty_scan.py` on church, igreja,
pentecostal, evangelical, religious, CNPJ, Receita Federal, Republicanos, PSC, pastor): no
record measures churches or uses the CNPJ registry; religious titles appear only as a cited
paper in idea 0021. Web searches in English and Portuguese the same day (unverified):

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| Close races of Pentecostal-party mayors | explored (other outcome) | Mello and Garcia (2026, arXiv 2602.19388, v3), "Religious Mayors, School Appointments, and Teenage Pregnancy": PRB or PSC candidates, 2008-2016, single-round races with exactly one such candidate; teenage births |
| Churches from CNPJ names, classified by denomination | partly explored (descriptive) | Araújo, CEM/USP technical note (2023): about 110,000 evangelical churches, rule set in R; IPEA Nota Técnica 123 (Diset), growth of religious establishments |
| Church openings after economic shocks | partly explored | an FGV study, "Job loss and church creation in Brazil"; a USP working paper (2022) |
| Religious growth changes politics | explored (reverse direction) | Costa, Marcantonio and Rocha (2023, JEEA); Araújo (2025, PSRM); Corbi and Sanches: Pentecostal temple openings raise the bloc's vote share |
| Political power changes church founding | new, as far as found | no study found |

What this idea adds: the effect of local office on church entry, with two close-race designs
and a yearly municipal panel of religious supply from the registry.

## Scores (w-ideas vetting, 2026-12-03)

(1) economic question 4, (2) reach 4, (3) novelty 4, (4) data 4 (registry verified, 7 GB;
Census tables verified; the rest in the catalog), (5) speed to a first gate 3 (the race
counts need no new data; the outcome needs the registry acquire). **Total 19.** Thesis
bonus, moderate: a yearly, municipal panel of religious supply by denomination, where the
Census gives one picture a decade.

## Design

Decided by the planner under Gabriel's delegation of 2026-12-03, except where marked.

- **Design A, mayors.** Mayoral races of 2008, 2012, 2016 and 2020 (`mayor_incumbency_panel`)
  whose two finalists include exactly one of PRB/Republicanos (10) or PSC (20), Mello and
  Garcia's set, party numbers followed through mergers with `src/terrain/parties.py` (no
  merger touches 10 or 20 before 2023). Running variable: that finalist's vote margin;
  bandwidth 0.135 and validity tests as decision 0017.
- **Design B, councillors.** Idea 0006's close pairs (`terrain.strongholds`: within a list,
  the last elected against the first loser, margin within 0.50% of valid votes) of 2008-2020
  with exactly one religious-titled candidate. A title is a rule-based list in code with
  tests, read on the ballot name (Pastor, Pastora, Missionário/a, Bispo/a, Apóstolo, Irmão,
  Irmã, Padre, Diácono, Evangelista, Obreiro, ...), or the TSE occupation "sacerdote ou membro
  de ordem ou seita religiosa".
- **Outcome.** Religious establishments (natureza 3220 or CNAE 9491-0/00) opened per 10,000
  inhabitants in the term (years e+1 to e+4), from one Receita CNPJ snapshot (the latest
  month): opening dates give the flow, and closed establishments stay in the file (situação
  08 with its date). Receita municipality codes are matched to IBGE codes by name and state;
  unmatched codes are reported and the build stops above 1% of rows.
- **Sample.** Cycles 2008-2016 are the main sample; 2020 is a check (the 2019 branch rule,
  below).
- **Gate (counts, design and power; no outcome of the term is read).** k1, k2a, k3 and k4
  above, on the exploration half. k3 uses the outcome's pre-period spread only.
- **Stage 2, only if the gate survives and the planner says go.** Denomination labels of
  organization names (decision 0018): at most 15,000 exploration-half names, labelled by the
  designer's own subagents (a fresh one per batch of 100, given the codebook and the names
  only), then a classifier; rule above.

## Limitations stated in advance

- **Branches without a CNPJ.** A 2019 Receita normative instruction (number not checked) let
  church branches operate without their own CNPJ, so registrations after 2019 understate
  branches. Year effects absorb the national level; within-cycle comparisons at the
  threshold are unaffected unless the effect works only through branches. Hence 2008-2016 as
  the main sample.
- **Catholic parishes in the count.** The all-religious outcome includes Catholic parishes
  and Afro-Brazilian houses, which the mechanism does not predict to rise; this biases the
  gate's estimate towards zero, and is why stage 2 exists.
- **One snapshot.** An establishment removed from the registry, or one that moved away from
  natureza 3220 and CNAE 9491, is not seen.
- **Registration is not founding.** The opening date is the CNPJ's, not the congregation's
  first meeting; a mayor's influence on paperwork alone would show up the same way.

## Data needed

- In the catalog, built: `mayor_incumbency_panel`, `tse_candidates`, `tse_results`,
  `municipalities`, `ibge_population_annual`.
- New: `receita_cnpj_religious` (acquire: the religious rows of one CNPJ snapshot, about
  7 GB read on the runner, never stored whole), `ibge_census_religion_2022` (acquire: SIDRA
  table 9537, persons aged 10 or more by religion, 2022, per municipality) and
  `religious_org_panel` (build: openings, closings and stock per municipality and year,
  split by half).

## Provenance

- The question, theory, closest papers and scores are w-ideas' vetting
  (`_local/planner/ideas.md`, idea 11, wave 4, 2026-12-03). The novelty check was re-run by
  the designer (w-churches) on 2026-12-03 and added Mello and Garcia's party set and
  single-candidate rule, IPEA Nota Técnica 123 and Corbi and Sanches.
- Designs, outcome, sample, data, personal-data rules, kill rules, the labelling stage and
  the budget: decided by the planner under Gabriel's delegation of 2026-12-03.
- Suggested by the designer: the union of natureza 3220 and CNAE 9491 (main or secondary)
  because natureza 3220 only exists from 2003; the trade name kept for natureza 3220 only;
  scrubbing of long digit runs in kept names; null counts, not zeros, for towns whose name
  matches no Receita code.

## Status

- 2026-12-03: exploring. Owner data pull requests in preparation (the CNPJ acquire, the
  Census religion acquire, the panel build, the title rule); campaign 0023 to follow.
- 2026-12-04: parked, the recommendation of campaign 0023's close-out report (`research/campaigns/0023-churches/report.md`); Gabriel accepts it by approving this pull request. The gate was killed on power and on usable designs (design A: 456 races, effect share 0.619; design B: 641 pairs, below its count of 1,000), and the one fork (design B at 1.00%: 901 pairs) was killed too.

## Variants tried

- f1 (parent step s2): design B's window widened from 0.50% to 1.00% of valid votes, for count, validity, placebo and power of design B; killed (fork).

## Log

- Owner pull request "Idea 0022: Receita CNPJ religious organizations and Census religion
  acquires" (`receita_cnpj_religious`, `ibge_census_religion_2022`): this file.
- #651: the CNPJ acquire streams whole files (the share ignores byte ranges from runners,
  run 47214600128). #653: the religious-title rule (`terrain.religioustitles`).
- Owner pull request "Idea 0022: religious_org_panel build": the panel, split by half, with
  17 reviewed municipality-name variants (planner, 2026-12-03).
- Campaign 0023 (`research/campaigns/0023-churches/`), status draft until a slot is free:
  a gate (both designs: counts, k2a, validity, placebo, power) then the main run.
- 2026-12-08: `religious_org_panel`'s `opened_all` was an indicator (1 if the town opened
  anything that year), not a count, until owner pull request "Fix: religious_org_panel
  opened_all counts openings". Campaign 0023's gate placebo and power outcome `pre_open` sums
  `opened_all`, so this idea's power verdict was computed on the indicator. Status unchanged
  (see `data/contracts/religious_org_panel.md`, "Corrections").
