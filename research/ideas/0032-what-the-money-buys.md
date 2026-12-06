---
id: "0032"
title: "What the money buys: is Pix money spent on visible goods in the election year, and does that predict the mayor's party keeping the town?"
status: parked
created: 2026-12-05
updated: 2026-12-05
datasets:
  - cgu_amendments
  - amendments_objects
  - mayor_incumbency_panel
  - function_spending_panel
  - tesouro_siconfi_dca
  - tcepr_shows_panel
kill_criteria:
  - "Power (R-POWER): the minimum detectable effect at 80% power, 5% two-sided (2.8 x SE), from non-outcome inputs only, is above the smallest effect worth knowing stated in this file (decided by the planner under Gabriel's delegation of 2026-12-03 (extended 2026-12-05))."
  - "Coverage: less than 90% of the exploration-half Pix plan value of a year 2021-2024 has an official function code and a capital/current split (decided by the planner under Gabriel's delegation of 2026-12-03 (extended 2026-12-05))."
related: ["0013", "0028", "0012"]
---

# 0032: What the money buys

Paper 1, question W3 (planner run of 2026-12-05). Parked on the same day:
every Pix-specific design fails the power pre-check (below). Nothing was
built and no campaign was filed.

## Claim

Federal deputies send Pix money (transferências especiais, EC 105/2019) to
town halls, which choose what to spend it on. If mayors use it to be
re-elected, then in the municipal election year (2024) mayors who can run
again tilt Pix money towards visible goods (investment, and the functions
Urbanismo, Transporte, Cultura, Desporto e Lazer) more than term-limited
mayors do, and towns where more Pix money went to visible goods keep the
mayor's party more often.

## When and why this idea was formed (R-POSTHOC)

Formed on 2026-12-05 from the planner's brief for Paper 1 (W3), after these
exploration-half results on related questions:

- Campaign 0015 compared Pix by declared use (model classes: visible,
  services, fungible) between allied and other towns in close races
  (`research/campaigns/0015-amendment-objects/report.md`; visible minus
  fungible b -0.805, se 1.13, `research/explore-runs/0013/45061701322.md`).
  **Any composition-by-alliance contrast is post hoc**, whatever the
  measure: the same question was asked of the same half.
- Campaigns 0020 and 0028 read Paraná towns' show payments by month of
  election and other years (`research/campaigns/0020-show-timing/report.md`,
  `research/explore-runs/0027/`). **Any show-timing contrast in Paraná is
  post hoc.**
- Campaign 0014 found the reversal of the mayor's party incumbency effect
  for the 2020 cohort (`research/explore-runs/0012/45252259366.md`). The
  re-election outcome of 2024 has been read by cohort, not by Pix money.

Not post hoc, as far as the records show (repository scan of 2026-12-05,
`.claude/skills/campaign-design/scripts/novelty_scan.py` on visible,
investment, capital, election year, term limit, first term, re-election,
Pix, função, custeio, investimento): no record compares Pix composition by
year or by the mayor's eligibility, and none relates Pix composition to
re-election. No composition of Pix by year, by eligibility or by
re-election was computed for this file (see "What was read").

## Prediction (declared before any composition or outcome was read)

- **H1 (composition cycle).** The visible share of a town's Pix plan value
  rises more from 2021-2023 to 2024 where the 2020 winner may run again
  (eligible) than where the winner is term-limited (difference in
  differences, sign positive).
- **H1b.** The same rise in 2024 against 2021-2023, all towns, no
  eligibility contrast.
- **H2 (town spending).** Eligible mayors raise capital spending (Siconfi,
  despesas de capital) in the election year more than term-limited mayors
  (Klein and Sakurai's design, replicated in the Pix era).
- **H3 (re-election link, predictive).** Given total Pix money per
  inhabitant, more visible Pix money per inhabitant in 2024 goes with a
  higher chance that the 2020 winner's party wins in 2024. National
  cross-section of exploration-half towns; selection on observables only,
  so it predicts and does not identify a causal effect.
- **Post hoc, descriptive only:** the same composition in allied against
  other towns (campaign 0015's close-race design); shows paid with Pix in
  Paraná (`tcepr_shows_panel`).

## Measures: official codes only (R-OFFICIAL)

What the official sources hold, checked on 2026-12-05 (counts only, no
composition read):

- **CGU file (`cgu_amendments`).** Every Pix amendment has the budget
  function 28 "Encargos especiais"; the work-plan member
  (`EmendasParlamentares_PlanodeTrabalhoTransferenciasEspeciais.csv`) has
  free text only, no function and no capital/current split
  (`data/contracts/cgu_amendments.md`).
- **Transferegov public API, transferências especiais**
  (`https://api-publica.transferegov.gestao.gov.br/especiais/`, OpenAPI at
  `/especiais/openapi.json`; pages of at most 200 rows; open, no key; the
  older host `api.transferegov.gestao.gov.br` answers a Cloudflare
  challenge and cannot be used by a script). It holds the official fields
  the CGU file lacks:
  - `planos-acao-especiais` (58,990 plans, the same count as the CGU plan
    rows): `ano_plano_acao`, the amendment number (12 digits, the CGU
    `Código da Emenda`), `id_beneficiario`,
    `valor_custeio_plano_acao` and `valor_investimento_plano_acao`
    (current and capital reais), `categoria_despesa_plano_acao`, and
    `codigo_descricao_areas_politicas_publicas_plano_acao`: the budget
    function and subfunction codes the town chose (for example
    "15-Urbanismo / 451-Infraestrutura Urbana"), filed with the plan of
    action, before payment. `id_objeto` (standard object list) is filled
    only from 2025.
  - `executores-especiais` (58,435 rows: current and capital reais per
    executor) and `finalidade-especiais` (94,507 rows: function and
    subfunction codes per executor); `meta-especiais` (160,158 goals,
    with current and capital reais and a free-text description).
  - `beneficiarios-especiais` (5,540): name, state and CNPJ; 5,511 match a
    municipality of the Siconfi `entes` list by CNPJ, which gives the IBGE
    code (`apidatalake.tesouro.gov.br/ords/siconfi/tt/entes`).
  - Coverage by plan year (all plans; share of plan value with function
    codes / with the capital-current split): 2020 1,629 plans, R$0.62 bn,
    1.000 / 1.000; 2021 4,702, R$2.05 bn, 0.994 / 1.000; 2022 8,514,
    R$3.42 bn, 0.967 / 1.000; 2023 9,273, R$7.31 bn, 0.989 / 1.000; 2024
    10,934, R$7.87 bn, 0.996 / 1.000; 2025 13,177, R$8.81 bn, 0.968 /
    1.000; 2026 10,761, R$7.59 bn, 0.878 / 1.000. Municipal beneficiaries
    hold 0.79-0.94 of each year's value (the rest: states). Towns with a
    plan: 1,325 (2020), 2,935, 4,088, 4,298, 4,576 (2024), 4,300, 4,161
    (2026); 4,327 towns have a 2024 plan and a 2021-2023 plan.
  - A plan may list several functions without splitting its value: 42,881
    plans list one function, 7,168 two, 1,924 three, 3,311 four or more,
    2,003 none. A value rule (equal split over the functions listed, or
    the executor-level rows) would have to be fixed before any reading.
- **Siconfi DCA (`tesouro_siconfi_dca`).** The acquired files are Annex
  I-E (spending by function) only; `function_spending_panel` has no
  capital/current split. Town capital spending is in Annex I-D (despesas
  por natureza: 3 correntes, 4 capital, 4.4 investimentos), same API and
  parameters (checked on one town, 2022): a new acquire of 12 years,
  about 70 minutes per year at the API's rate limit.
- **Paraná shows (`tcepr_shows_panel`).** 199 exploration-half towns
  (`research/explore-runs/0027/47401418880.md`); post hoc for timing.

**Refinement, not run.** What official fields cannot tell (a named street
against a vague "obras") is in the free text of goals (`desc_meta`) and
plans. A model reading of at most 20,000 texts, validated against the
official function codes under decision 0022, is the proposed size if a
design ever passes; it would never carry the main claim. Nothing was
labelled.

## Power pre-check (R-POWER), 2026-12-05

Formulas of `src/terrain/power.py` (PR #829): MDE = 2.8 × SE at 80% power,
5% two-sided (decision 0007). Inputs: national Transferegov counts above,
halved for the exploration half; the eligible share of 2024 mayors from
`research/explore-runs/0027/47401418880.md` (Paraná: 126 eligible, 61
term-limited, 12 unknown); bounds on outcome variance; published standard
errors. No outcome of 2024 and no Pix composition was read.

| Question | Smallest effect worth knowing (stated first) | SE inputs | MDE | Verdict |
| --- | --- | --- | --- | --- |
| H1 visible share, eligible × 2024 | 2.8 share points: Klein and Sakurai's election-year rise of first-term mayors' capital spending, 0.1118 log points (se 0.015; Klein 2010, FGV thesis, Table 5, GLS RE, 3,393 towns × 8 years; published as Klein and Sakurai 2015, *EJPE* 37), as a share shift at constant total, s(1 - s) × 0.1118 at its largest (s = 0.5) | 2,164 towns (1,371 eligible, 664 term-limited); SD of the change ≤ 0.577 (a share in [0, 1], change against a three-year mean) | 7.6 points (5.2 if the SD were 0.39; 4.0 if 0.30) | fails |
| H1b visible share, 2024 against 2021-2023 | 2.8 share points (as H1) | 2,035 towns, same SD bound; one election year, so year shocks (the 2024 Supreme Court orders on plans) are not separable | 3.6 points | fails, and weakly identified |
| H2 town capital spending, eligible × election year | 0.056 log points (half of Klein and Sakurai's 0.1118) | published se 0.015 at 3,393 towns, scaled to 2,785 exploration towns: 0.0166 | 0.046 | passes, but it is not about Pix (below) |
| H2, Pix-era cycle minus pre-Pix cycle (2024 against 2016) | at most Pix's share of town capital spending, a few percent (designer's approximation: R$7.9 bn of 2024 plans against town capital spending of the order of R$100 bn) | se per four-year term 0.0235, difference 0.033 | 0.093 | fails |
| H3 party wins 2024 on visible Pix per inhabitant 2024, given total Pix | 0.25 points of win probability per R$100 per inhabitant of one year's money: Litschig and Morrison (UPF working paper 1233): transfers that raised spending per inhabitant by 20% raised incumbent-party re-election by about 10 points, 0.5 points per 1% of yearly spending, sustained over the term; at about R$5,000 of yearly spending per inhabitant (designer's approximation), R$100 once is 0.5% of one year | 2,785 towns; SD of Y ≤ 0.5; SD of X ≤ R$168.4 (the SD of total 2024 Pix plan value per inhabitant, all towns, 0 where none: an upper bound for the visible part); R² of X on the controls 0 to 0.7 | 1.6 to 2.9 points per R$100 | fails, even against a 4× larger smallest effect (1 point) |
| H3 with the term's money (2021-2024) | 0.25 points per R$100 of the term's money (as above, spread over four years) | SD of X ≤ R$446.2 | 0.60 to 1.09 points per R$100 | fails |
| Post hoc: visible minus fungible, allied against other towns | 0.17 log points (the alliance premium itself, campaign 0011) | published se 1.13 (`research/explore-runs/0013/45061701322.md`) | 3.17 log points | fails by 18× |

**Redesign for power, once.** Tried on paper: dropping the eligibility
contrast (H1b), adding the whole term's money (H3), and moving to town
spending (H2). H1b and the term-money H3 still fail. H2 passes, but it is
Klein and Sakurai's question on a new period, it says nothing about where
Pix money goes, and its Pix-specific version (the cycle in 2024 against
2016) fails; it also needs a 12-year Annex I-D acquire. The other levers
do not apply: the exploration half cannot be widened, Pix exists only from
2020 (one earlier election year, with 1,325 towns), and pooling plan rows
does not add independent towns.

**Result: R-POWER fails for every Pix-specific question. The idea is
parked; no data build and no campaign 0033 are filed.**

## What would revive it

- Both halves at registration: the MDEs above fall by about 1/√2 (H1 to
  5.4 points with the bound), still above 2.8. Not enough on its own.
- A source of variation in what Pix buys that is fixed before the
  election and large: for example the standard-object list from 2025, if
  a later rule forces or forbids some objects in some towns.
- The 2028 election, with five non-election Pix years before it.

## What the official data are good for now

The Transferegov fields above are official labels for the same concept as
`amendments_objects`' model classes (decision 0018): the budget function
of each Pix plan and its capital/current split. Under decision 0022
(points 3 to 5, on PR #827) they are the gold standard against which the
classifier's classes can be scored (precision, recall and F1 by function,
in plans and in reais), and they could replace the model classes in idea
0028 (`research/ideas/0028-pix-label.md`), whose class-to-function map is
then given by the town itself. An acquire of the five tables (about
1,900 pages of 200 rows, a few hundred MB of JSON) and a crosswalk build
would serve both; that is a separate owner data pull request, not part of this idea.

## Literature

- Klein (2010), FGV-EAESP thesis; Klein and Sakurai (2015), "Term limits
  and political budget cycles at the local level: evidence from a young
  democracy", *European Journal of Political Economy* 37: 21-36
  (doi:10.1016/j.ejpoleco.2014.10.008). Read: thesis Tables 4 and 5.
- Sakurai and Menezes-Filho (2008), "Fiscal policy and reelection in
  Brazilian municipalities", *Public Choice* 137: 301-314 (abstract
  read): capital spending in the years before the election helps
  re-election.
- Litschig and Morrison, "Government spending and re-election:
  quasi-experimental evidence from Brazilian municipalities", UPF
  economics working paper 1233 (abstract read).
- Drazen and Eslava (2010), "Electoral manipulation via voter-friendly
  spending", *Journal of Development Economics* 92(1): 39-52 (NBER WP
  11085; not read beyond the abstract).
- Press and NGO reports on Pix and the 2024 election (Transparência
  Brasil, "Emendas Pix" 2024; Congresso em Foco, 2024): descriptive, no
  design (web, unverified).

## Scores

The brief gave no scores for W3.

## What was read

Counts and coverage of the Transferegov tables (all plans, all years), the
Siconfi `entes` list, one town's 2022 DCA Annex I-D line names, finished
run records of campaigns 0015, 0020 and 0028, and published papers. Not
read: any composition of Pix plan value (by function or capital/current)
by year, town, eligibility or alliance; any 2024 election outcome; any
confirmation-half derived data. The downloaded tables are in the worker's
scratchpad, outside the repository.

## Data needed

None now. If revived: the Transferegov acquire and crosswalk build above;
`mayor_incumbency_panel` (in the bucket) for eligibility and the 2024
outcome; a Siconfi Annex I-D acquire for H2.

## Provenance

- Question W3, the official-codes-only rule, the refinement limit
  (≤ 20,000 texts, never the main claim) and "redesign once, else park"
  are the planner's brief (decided by the planner under Gabriel's
  delegation of 2026-12-03 (extended 2026-12-05)).
- The hypotheses, the smallest effects, the bounds and the redesigns are
  the worker's (w-buys, 2026-12-05).

## Status

- 2026-12-05: parked. R-POWER pre-check fails for every Pix-specific
  question (above); no campaign filed.

## Log

- Pull request "Idea 0032: W3 power pre-check fails; parked": this file.
