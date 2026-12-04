---
id: "0021"
title: "Brokers on the ballot: does the state crowd out 'Zé da Ambulância'?"
status: promising
created: 2026-12-03
updated: 2026-12-04
datasets:
  - tse_candidates
  - tse_results
  - municipalities
  - datasus_cnes_st
  - samu_panel
kill_criteria:
  - "Scale (k1): fewer than 1,000 health-service-claim candidacies (councillor and mayor, rule-based keyword measure) in some cycle 2008-2024 on the exploration half. If health alone fails, the gate reports the all-service count and the planner decides (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Treatment coverage (k3): the SAMU municipality-year panel covers less than 80% of exploration-half town-years 2005-2024 (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Treated towns (k4): fewer than 300 exploration-half towns first treated 2012-2023, towns with a unit by December 2011 left out (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Measure (k2, at the labelling step, decision 0018): classifier macro-F1 below 0.80 or two-pass kappa below 0.70 (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Main run: the minimum detectable effect at 80% power is above 25% of the baseline health-service-claim share (library rule power_mde_share), or an estimate is not finite (decided by the planner under Gabriel's delegation of 2026-12-03)."
related: []
---

# 0021: Brokers on the ballot: does the state crowd out "Zé da Ambulância"?

## Claim

Many council candidates put a service they personally deliver into their
ballot name: "da Ambulância", "do Posto", "da Saúde", "do Transporte",
"da Farmácia". They sell access to a service the state does not deliver
well. When the state starts delivering that service to everyone, the
market for such brokers shrinks: fewer of them run, and they get fewer
votes. The test is the arrival of SAMU 192, the federal mobile emergency
service, whose ambulances reached towns in a staggered rollout from 2004.

## Prediction

Declared before any outcome of this idea was read.

- After the first SAMU ambulance is based in a town, the share of its
  candidacies with a health-service-claim ballot name falls, and so does
  their share of the council vote.
- Other-service names (transport, water) in the same town do not fall,
  or fall less. They are the within-town control.
- Against the idea: no fall in health names after SAMU, or the same fall
  in other-service names (a general decline of service names, not
  crowd-out).

The parameter is how far the supply of, and votes for, personal service
brokers respond to universal public provision.

## Why economists would care

- **Clientelism as a substitute for a weak state.** Stokes, Dunning,
  Nazareno and Brusco (2013, *Brokers, Voters, and Clientelism*);
  Bobonis, Gertler, Gonzalez-Navarro and Nichter (2022, AER): cisterns in
  Brazil's Northeast cut clientelist requests. If brokers sell access to
  a service, programmatic provision should shrink the market for them.
- **Candidate supply.** Citizen-candidate models (Osborne and Slivinski
  1996; Besley and Coate 1997): who runs depends on what they can offer.
  A ballot name is a public, costly signal of what a candidate offers.

## Closest work (novelty check, 2026-12-03)

Repository scan (`.claude/skills/campaign-design/scripts/novelty_scan.py`
on ballot name, nome de urna, ambulance, ambulância, SAMU, broker,
clientelism, NM_URNA): no record measures ballot names or uses SAMU.
Brokerage appears only as a benchmark in the amendments campaigns
(0009-0012). Web searches in English and Portuguese the same day
(unverified):

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| Ballot names as signals (titles, occupations) | explored | Boas (2014, *Journal of Politics in Latin America*), "Pastor Paulo vs. Doctor Carlos": religious and professional titles in ballot names |
| Ballot names of councillors, read by hand | partly explored | Morosini and Amaral (UFU, *Revista GTLex*): ballot names of 194 councillors elected in 2024 in 12 Minas Gerais towns, coded by hand; descriptive |
| Councillors as brokers ("captador" type) | partly explored | Minas Gerais councillor surveys (TSE digital library); Novaes (2018, AJPS) on mayors as brokers |
| Public provision crowds out clientelism | explored (other service) | Bobonis et al. (2022, AER), cisterns |
| SAMU 192 staggered rollout as a treatment | explored (health outcomes) | FGV thesis "Mobile emergency care system and population health: a study of SAMU-192 in Brazil" (Callaway and Sant'Anna DiD on mortality) |
| Service-broker ballot names, nationally, against SAMU arrival | new, as far as found | no study found |

What this idea adds: a national measure of service-broker candidacies
from ballot names, 2000-2024, and a test of crowd-out by universal
provision with a within-town placebo service.

## Scores (w-ideas vetting, 2026-12-03)

(1) economic question 4, (2) reach 3, (3) novelty 4, (4) data 3 (type 42
confirmed on DATASUS, about 255 MB; a dbc reader is an owner step),
(5) speed to a first gate 4. **Total 18.**

## Design

Decided by the planner under Gabriel's delegation of 2026-12-03, except
where marked.

- **Measure, stage 1 (rule-based).** A fixed keyword list in code, with
  tests, read on `NM_URNA_CANDIDATO` (the ballot name) of councillor and
  mayoral candidacies 2000-2024 in `tse_candidates`. A name is a
  service claim when it holds "da/do/de" followed by a service word:
  health (Ambulância, Posto, Saúde, Farmácia, Hospital, SAMU, ...) or
  another service (Transporte, Van, Ônibus, Água, Caminhão-pipa, Pipa,
  ...). Accents and case are ignored. "do Posto" can mean a petrol
  station as well as a health post: the gate reports the health count
  with and without it.
- **Measure, stage 2 (decision 0018 labels).** Only after the gate
  survives and the planner says go: at most 15,000 exploration-half ballot
  names labelled by a model as service claim or not, and the service
  type; then a classifier. Rule k2 above.
- **Treatment** (option A, decided by the planner under Gabriel's
  delegation of 2026-12-03). The first December from 2012 on with at
  least one CNES establishment of type 42 in the town, from `samu_panel`.
  Towns with a unit in any December 2005-2011 are left out of the event
  study (see "Registration before about 2012" below). Type 42 is the
  CNES type of SAMU 192 mobile units: "Unidade Móvel de Nível
  Pré-Hospitalar na Área de Urgência" (Portaria SAS 356/2013), renamed
  "Unidade de Atendimento Pré-Hospitalar Móvel de Urgência" by Portaria
  SAS 288/2018 (bvsms.saude.gov.br, prt0288_29_03_2018), which keeps the
  code. Each vehicle has its own CNES number, so the count of type-42
  rows is a count of ambulances. A town-cycle is treated when the town had
  a unit by the December before the October vote.
- **Unit and outcomes.** Town x municipal election cycle: the share and
  the count of health-service-claim candidacies, and their share of the
  council vote (`tse_results`).
- **Comparison.** Staggered difference-in-differences across cycles,
  before and after the first SAMU base in town, with a heterogeneity-robust
  estimator (Sun-Abraham style saturated event study, or stacked DiD;
  pyfixest has both). Other-service names in the same town-cycle are the
  within-town control (a triple difference). Errors clustered by town.
- **Gate (counts, coverage and design only; no outcome).** k1, k3 and k4
  above, on the exploration half; cohort sizes with and without the 2012
  cohort.
- **Main run rules.** From `research/campaigns/kill-rule-library.yaml`:
  `power_mde_share` and `finite`.

## Limitations stated in advance

- **Coverage of neighbours.** A SAMU base serves neighbouring towns too,
  and SAMU regions are not in the CNES establishment file. The treatment
  is "an ambulance based in town", not "a town covered by SAMU". Towns
  covered from a neighbour's base sit in the not-yet-treated group, which
  biases the estimate towards zero.
- **Left censoring.** CNES files start in August 2005 and SAMU started in
  2003-2004. A town with a unit in December 2005 may have had it before
  the 2004 vote; its treatment year is censored at 2005.
- **Registration before about 2012.** CNES files read on 2026-12-03
  show SAMU vehicles entering CNES in a wave around 2012 (Minas Gerais:
  20 type-42 units in 15 towns in 2010, 168 in 38 towns in 2012; Sergipe:
  3 in 1 town in 2008, 51 in 26 in 2012), when per-vehicle registration
  became the rule (Portaria GM/MS 1.010/2012, Portaria SAS 356/2013). A
  first type-42 year before about 2012 may date the registration, not the
  service (`data/contracts/samu_panel.md`, "Known limits"). Option A
  (Design) leaves those towns out; the main run also reports its estimate
  without the 2012 cohort.
- **Names are a choice.** A broker may drop the service word from the
  name and keep the trade. The outcome is the public claim, not the
  practice.

## Data needed

- `tse_candidates`, `tse_results`, `municipalities` (in the catalog, built).
- New: `datasus_cnes_st` (acquire: DATASUS CNES establishment files, ST,
  every state, December 2005-2024, 540 .dbc files, about 255 MB, from
  ftp.datasus.gov.br) and `samu_panel` (build: type-42 units per
  municipality and year). The .dbc reader `datasus-dbc` (MIT) is added
  in the same owner pull request.

## Provenance

- The question, theory, closest papers and scores are w-ideas' vetting
  (`_local/planner/ideas.md`, idea 3, waves 1-3, 2026-12-03).
- Measure, treatment, design, kill rules k1-k3, the main-run rules, the
  labelling cap and the budget: decided by the planner under Gabriel's
  delegation of 2026-12-03.
- Suggested by the designer (w-brokers): the "do Posto" sensitivity count,
  the coverage definition (a town-year is covered when the state's
  December file lists at least one establishment of any type in the town),
  and the treatment timing (a unit by the December before the vote).

## Status

- 2026-12-03: exploring. Owner data pull requests merged (#596, #636;
  manifests #603, #604, #606, #607, #639); name rule `terrain.servicenames`
  (#640). Campaign 0022 (`research/campaigns/0022-brokers-on-the-ballot/`)
  designed: gate (k1, k3, k4), then a stacked DiD main run.
- 2026-12-04: promising, the recommendation of campaign 0022's close-out report (`research/campaigns/0022-brokers-on-the-ballot/report.md`); Gabriel accepts it by approving this pull request. The gate and the main run survived their kill rules, and both forks survived (2 forks tried at s4); the health-claim share rises after the first SAMU unit rather than falling, which is the opposite of the declared prediction, and nothing here is a finding.

## Variants tried

- f1, parent step s4 (measure): health claims exclude names whose health word is ambiguous (POSTO); verdict survived (fork).
- f2, parent step s4 (spec): the ATT fits add a linear trend for the treated towns of each stack; verdict survived (fork).

## Log

- Owner pull request #596 "Idea 0021: CNES establishment acquire and SAMU
  panel build (datasus_cnes_st, samu_panel, datasus-dbc)": this file.
- #636: the Federal District's administrative-region codes count as
  Brasília (build run 47201579987 had stopped on them).
- Campaign 0022 pull request: option A treatment timing and k4.
