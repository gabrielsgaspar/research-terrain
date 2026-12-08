---
id: "0040"
title: "Claiming the secret budget: did federal deputies name on the floor the base towns that got rapporteur (RP9) money?"
status: dead
created: 2026-12-07
updated: 2026-12-08
datasets:
  - camara_speech_towns
  - camara_speeches
  - camara_deputies
  - rp9_panel
  - cgu_amendments
  - tse_general
  - rain_exposure
  - municipalities
kill_criteria:
  - "Power (R-POWER, gate g1): on the exploration-half build, the minimum detectable effect at 80% power, 5% two-sided (2.8 x SE), on the yearly probability that a deputy's speech metadata name a base town, is above 25% of that probability's base rate. SE = SD / sqrt(N s (1 - s)) x F x sqrt(deff), with N the 2018-base pair-years 2020-2023 whose deputy-year has a speech, s the share whose town government was paid RP9 of budget years 2020-2022 in the year (rp9_panel), F = 1 / sqrt(1 - R²) of that indicator on pair and deputy-year fixed effects (treatment side), and the base rate, SD and deff from the 2015-2018 speeches of the 2014 bases (before any RP9), each year's term scaled by its town-tag share. Set 2026-12-07 before any number it reads was computed on the exploration half; decided by the planner under Gabriel's delegation of 2026-12-03 (extended 2026-12-05)."
  - "Coverage (gate g2): fewer than 1,000 exploration-half base pair-years with RP9 paid to the town government in 2020-2023, or fewer than 300 exploration-half towns ever paid (same source and date)."
  - "Result (main run): the 95% interval of the RP9 coefficient lies below 25% of the base rate, or the lead term (RP9 in t+1) is at least as large as the RP9 term (same source and date)."
related: ["0012", "0033", "0035", "0039"]
---

# 0040: Claiming the secret budget

Worker w-ideas4, planner run of 2026-12-07. Candidate C2 of
`research/papers/idea-candidates-2026-12-07.md`. Decided by the planner under
Gabriel's delegation of 2026-12-03 (extended 2026-12-05).

## Claim

Rapporteur amendments (RP9, budget years 2020-2022) carried large sums with
no public author: the record names only the rapporteur-general. A deputy who
steered RP9 money to a town could earn credit only by saying so. If deputies
did, their speeches name a base town more in the years RP9 money reaches its
town hall. The parameter is how far legislators turn anonymous money into
public credit, and so whether the "secret" budget was secret only on paper.

## Prediction (declared before any outcome was read)

- **Main:** the probability that a deputy's speech metadata name a base
  town in year t rises when the town government is paid RP9 money of budget
  years 2020-2022 in t, against the same deputy's other base towns that
  year and the same pair in other years.
- **Claim, not request:** the RP9 term is larger than the lead term (RP9 in
  t+1).
- **Against the idea:** a 95% interval that excludes 25% of the base rate:
  RP9 money was not claimed on the floor (deputies kept it off the record, or
  claimed it only locally).
- **Descriptive secondaries (no test):** the RP9 term against idea 0039's
  individual-payment term in the same model (secret against public money);
  deputies of parties in the government's coalition against the rest, with
  the party list fixed in the campaign file before any outcome is read. The
  sponsor is unknown, so the average per base pair dilutes a claim made by
  one of the town's about 2.85 base deputies (idea 0035's count).

## When and why this idea was formed (R-POSTHOC, R-RULES)

Not post hoc. Idea 0033 read RP9 money against the mayor's party's re-election
(the RP9 rival of Paper 1, dead), never against speeches. No record has
attached RP9 to speeches. The treatment-side counts below were computed by
this worker from the public CGU and TSE files; no speech after 2010 and no
vote was read. Rules are set here before the numbers they read exist on the
exploration half.

## Design

- **Unit:** deputy x base town x year, 2019-2023, 2018 bases (idea 0035's
  rule: at least 5% of the town's nominal federal-deputy votes), exploration
  half; deputy-years with at least one speech. 2019 is a year before RP9;
  2023 holds RP9 of 2020-2022 budgets paid late.
- **Treatment:** 1 if the town government (or a municipal fund) was paid RP9
  of budget years 2020-2022 in year t (`rp9_panel`, paid to the town
  government); reais per inhabitant as the second form. RP9 paid to other
  recipients in the town as a robustness row.
- **Outcome:** as idea 0039: any speech of the deputy in t names the town.
- **Comparison:** pair and deputy-year fixed effects; lead and lag terms;
  controls for the deputy's own individual payments to the town in t (idea
  0039's treatment), since the same allied deputies steered both, and for
  idea 0035's rain shock. Two-way clustering by deputy and mesoregion-year.
- **Threats:** RP9 to town halls in 2020-2022 was mostly health money in the
  pandemic; a town's health crisis could bring both RP9 and speeches. The
  lead term and the 2019 pre-year show whether attention rose before the
  money. RP9 went to the government's allies (Schaefer et al. 2024); the
  deputy-year effects absorb a deputy's alignment, not a town's.
- **Limit:** RP9 paid to town governments is 22% of RP9 paid (dossier,
  section 6); most RP9 went to federal bodies and banks in the Federal
  District and names no town.

## Power pre-check (R-POWER), 2026-12-07

**Smallest effect worth knowing, stated first: 25% of the base rate**
(0.0113 on 4.52%), the attention yardstick of idea 0035 (planner's wave 6,
2026-12-05), as in idea 0039. No paper reports a speech response to
anonymous money.

Inputs, all non-outcome (`src/terrain/power.py`; MDE = 2.8016 x SE):

- N: 2018-base pair-years 2020-2023, national 70,588 (17,647 pairs x 4
  years; no author link is needed, because the treatment is the town's).
  Exploration half 35,294; times 0.83 for deputy-years with a speech: 29,294.
- s: share with RP9 of budget years 2020-2022 paid to the town government
  in the year, 0.363 (2020 0.251, 2021 0.337, 2022 0.382, 2023 0.484), from
  the CGU file (Código da Emenda of 2020-2022, Tipo "Emenda de Relator",
  Natureza Jurídica of the recipient "Município" or a municipal fund), the
  `rp9_panel` rule.
- F: R² of that indicator on pair and deputy-year fixed effects 0.466, F
  1.368.
- SD 0.1646, base rate 4.52%, deff 1.067 (idea 0035, 2003-2010).
- Town-tag share in 2020-2023 averages 10.3% against 13.6% in 2003-2010
  (2020 6.1%, 2021 7.3%: remote sessions), so the MDE share is scaled by
  1/sqrt(0.76).

**MDE = 0.00910, or 0.201 of the base rate, below 0.25: passes**, with less
margin than idea 0039 (it passes for F up to 1.70). Gate g1 recomputes it on
the exploration-half build, with the 2015-2018 base rate.

## Paper 1

Idea 0033 found that RP9 paid to town halls does not explain a third of the
reversal. This idea asks where the credit for that money went. If deputies
claimed RP9 on the floor, the money built deputies' personal votes rather
than mayors'; if not, the anonymity left the credit to the mayor who spent
it. With idea 0039 it gives the paper a section on credit for the money:
public against secret amendments, from the deputies' own words.

## Data needed

- Built or acquired: `rp9_panel` (RP9 per town and year, 2020-2024),
  `camara_speech_towns`, `camara_speeches`, `camara_deputies`,
  `cgu_amendments`, `tse_general` (2014 and 2018 by town), `rain_exposure`,
  `municipalities`.
- New: the shared owner build of idea 0039 (deputy x base town x year, with
  the RP9 paid to the town government added from `rp9_panel`).

## Status

- 2026-12-07: proposed. Power pre-check passes from national treatment-side
  counts (MDE 0.201 of the base rate against 0.25). Needs the shared owner
  build before a campaign.
- 2026-12-08: exploring. Campaign 0039
  (`research/campaigns/0039-claiming-the-secret-budget/`) starts when this pull
  request merges.
- 2026-12-08: dead, the recommendation of campaign 0039's close-out report (`research/campaigns/0039-claiming-the-secret-budget/report.md`); Gabriel accepts it by approving this pull request. The gate survived (MDE share 0.2004); the main run on the exploration half was killed by its precise-null rule: the RP9 term is -0.0823 of the base rate (95% interval -0.264 to 0.0992), with an upper bound below 0.25, though the realised MDE share (0.259) was just above 0.25.

## Log

- Pull request "Ideas 0039 and 0040: credit claiming on the floor" (branch
  `owner/ideas-wave7`): this file.

## Redesign check (2026-12-08): RP9 sponsor lists

Worker w-rp9sponsor, planner run of 2026-12-08. Question: do official lists
name the parliamentarian who asked for RP9 money and the town that got it,
so that the treatment could be "this deputy's own RP9 reached this base
town" instead of "RP9 reached the town"? Only the lists were read: fields
and counts, in the worker's scratchpad, never in the repository. No
speech, vote or outcome was read. Names were used in memory only.

### Sources found

| Source | Format | Budget years | Sponsor | Town | Id for a join | Size |
| --- | --- | --- | --- | --- | --- | --- |
| A. CMO, "Indicações para execução orçamentária em RP9 - LOA 2022", consolidated list (Resolução CN 2/2021) | XLSX, 2.95 MB | 2022 | yes: author name and type (Deputado, Senador, Usuario Externo) | beneficiary CNPJ, name, UF | none: no amendment or commitment number; órgão, UO and action codes | 16,636 requests |
| B. CMO, "Indicações ... LOA 2021", 34 lists of 13-31 Dec 2021 | XLSX per list + scanned PDF of the request letters | 2021 (December only) | only in the scanned letters (no text layer) | beneficiary CNPJ, name, UF | none | 49 rows in the one list read (list 34) |
| C. Congress, "Lista de apoiamentos às emendas RP9 - LOAs 2020, 2021 e 2022", spreadsheet of Ofício 114/2025 (ADPF 854) | XLSX, 0.65 MB | 2020-2022 | yes: supporter code, name, office | beneficiary CNPJ and name | amendment number (2020 + 8100 + n, the CGU format) and commitment (NE) number | 8,070 rows |
| D. Same, spreadsheet of Ofício 932/2024 | XLSX, 1.43 MB | 2020-2022 | yes: name, office (also CPF and e-mail) | beneficiary name, UF | agreement number (27% "SEM INFORMACAO") | 8,294 rows |
| E. CGU Portal da Transparência | web query; bulk zip | 2020-2022 | web query only (per Ofício 932/2024 and the ADPF 854 work plan, from C/D) | yes | yes | n/a |

URLs (all fetched 2026-12-07):
- A: https://www.camara.leg.br/internet/comissao/index/mista/orca/orcamento/EXECUCAO-RP9/LOA-2022/Relacao-de-indicacoes-Consolidado.xlsx (page: https://www2.camara.leg.br/atividade-legislativa/comissoes/comissoes-mistas/cmo/Indicacoes-para-execucao-orcamentaria-em-RP9_LOA-2022)
- B: https://www2.camara.leg.br/atividade-legislativa/comissoes/comissoes-mistas/cmo/Indicacoes-para-execucao-orcamentaria-em-RP9_LOA-2021
- C and D, with the two letters: https://www2.camara.leg.br/atividade-legislativa/comissoes/comissoes-mistas/cmo/Execucao-orcamentaria-das-emendas-de-Relator-geral (files on www25.senado.leg.br)
- E: https://portaldatransparencia.gov.br/emendas/adpf854 (behind a human-verification page; not read). The bulk file
  (dadosabertos-download.cgu.gov.br/.../EmendasParlamentares.zip, dated 2026-12-07) still holds the
  same six CSVs as `cgu_amendments`, with no supporter file.

What each list is:

- **A (2022, complete for its year).** Every request entered in the
  Sindorc system from 14 March to 1 July 2022: 11,026 by deputies (381
  deputies), 2,403 by senators, 3,207 by outside users (mayors and
  others). R$ 12.3 billion requested, R$ 7.7 billion of it to town
  governments or municipal funds. Name-parsed, 292 deputies named 5,577
  deputy x town pairs in 3,696 towns (median 15 towns per deputy, 90th
  percentile 41); 918 municipal rows did not parse. The value is
  requested, not paid; the list does not state its share of RP9 2022
  money. A town can have several requesters for the same action.
- **B (2021, partial).** Only requests after Resolução CN 2/2021 (late
  2021). The spreadsheets carry beneficiary, action and the request
  letter's number, not the requester; the letters are scanned images.
  The Ato Conjunto das Mesas 1/2021 states that the requests behind 2020
  and 2021 RP9 were never formally recorded and that a record cannot be
  set up retroactively.
- **C and D (2020-2022, partial and selected).** Built from declarations
  that deputies and senators made in a public consultation of late 2024,
  so that unpaid RP9 balances (restos a pagar) could be paid again after
  the STF order in ADPF 854 (December 2024). They cover only commitments
  still unpaid in 2024 (D: R$ 7.2 billion of balances) and only
  parliamentarians who chose to declare: in C, 143 deputies and 41
  senators; 6,658 commitments under 136 amendment numbers; 1,952 town
  CNPJs; about 1,984 deputy x town pairs; 2020 3,121 rows, 2021 3,926,
  2022 1,023. RP9 already paid in 2020-2023, the money this idea's
  treatment counts, is by construction mostly absent. D also holds CPFs
  and e-mails: any acquire must drop them in memory (AGENTS.md, personal
  identifiers).

Machine join: plausible for C (amendment number in the CGU format plus
the beneficiary CNPJ, which `cgu_amendments` PorFavorecido carries as
Código do Favorecido; the commitment number itself is not in the CGU
file) and for A (beneficiary CNPJ plus the 2022 RP9 codes and action;
many-to-one where several requesters share a town and action). Town ids
come from the CNPJ via the PorFavorecido rows (Município and UF of the
recipient) or by name and UF.

### Power pre-check of a sponsor-level treatment (counts only)

Smallest effect worth knowing, as above: 25% of the base rate. Recipe of
this file's power pre-check (MDE = 2.8016 x SE; SE = SD / sqrt(N s
(1 - s)) x F x sqrt(deff); SD 0.1646, base rate 4.52%, deff 1.067, N
29,294 exploration-half pair-years 2020-2023 with a speech, share scaled
by 1/sqrt(0.76)). Passing needs N s (1 - s) of at least 2,338 at F = 1,
4,376 at F = 1.368 (this file's F) and 6,757 at F = 1.70.

Treatment tested: 1 if the deputy is the named requester (list A) of RP9
to the base town, in 2022 (year of the request) or in 2022 and 2023
(request and late payment). Upper bound: every one of the 5,577
name-parsed deputy x town pairs is a 2018 base pair (the true share is
lower; it needs the TSE bases), half on the exploration half, 83% with a
speech.

| Treated years | Treated pair-years (exploration) | s | MDE at F = 1 | MDE at F = 1.368 |
| --- | --- | --- | --- | --- |
| 2022 | 2,314 | 0.079 | 0.262 | 0.358 |
| 2022-2023 | 4,629 | 0.158 | 0.194 | 0.265 |

Adding lists C/D's 1,984 pairs to the upper bound (2022-2023 treated)
gives 0.236 at F = 1.368, but C/D are selected on money still unpaid in
2024 and on choosing to declare, so they cannot define who steered the
money paid in 2020-2023.

### Verdict: (b) not feasible; idea 0040 stays as is

- Sponsors are named officially only for the 2022 budget (list A). For
  2020 and 2021, Congress states the requests were never formally
  recorded; the
  2024-2025 lists cover only unpaid balances declared by volunteers.
- Even with the 2022 list's every pair counted as a base pair, the
  sponsor-level MDE is 0.265-0.358 of the base rate at this file's F,
  above 0.25. It passes only at F = 1 (no variance absorbed by the fixed
  effects), which pair and deputy-year effects rule out.
- The town-level treatment of this file (MDE 0.201) stays the design.
  The "Claim" line "the record names only the rapporteur-general" holds
  for the CGU file but not for the 2022 Congress list; the planner may
  reword it. A possible descriptive row for a later campaign (not a
  test, not proposed as a rule here): within towns paid RP9 of the 2022
  budget, the deputy who requested it against the town's other base
  deputies, from list A. It would need an owner acquire of list A
  (one XLSX, Câmara host) and a CNPJ-to-town map from `cgu_amendments`.
