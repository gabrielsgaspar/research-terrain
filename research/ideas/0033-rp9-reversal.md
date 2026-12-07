---
id: "0033"
title: "Did rapporteur (RP9) money end the incumbency curse? The 2020 cohort's jump against the RP9 money its town got"
status: dead
created: 2026-12-06
updated: 2026-12-06
datasets:
  - rp9_panel
  - mayor_incumbency_panel
  - cgu_amendments
kill_criteria:
  - "Coverage (gate): fewer than 95% of the exploration-half race rows used (2008-2020 race rows, and 2020 rows inside h) have an rp9_panel row with a population (decided by the planner under Gabriel's delegation of 2026-12-03, extended 2026-12-05)."
  - "Too little power (gate): neither design can see RP9 explaining a third of the swing (0.072): the close-race design needs CV(Z_pre) >= 1.45 among 2020 rows inside h, the national design needs its pure-noise MDE <= 0.072 x CV(Z_nat); no outcome read (same source)."
  - "Pre-trend (main run, when the national design is the primary): the 2008 lead per SD of Z_nat is larger than half the effect worth knowing (0.036 x CV(Z_nat)) with clustered p below 0.05 (same source)."
  - "Any gate or main-run estimate, standard error or p-value not finite (same source)."
related: ["0012", "0014"]
---

# 0033: Did rapporteur (RP9) money end the incumbency curse?

## Claim

From the 2020 budget to the 2022 budget, the rapporteur-general of the
budget committee allocated a large discretionary pot, the rapporteur
amendments (RP9, "emendas de relator", the "orçamento secreto"), largely
to the government's allies, until the Supreme Court struck them down in
December 2022. If money that reaches the town hall helps whoever holds
it, the reversal of the mayor's party incumbency curse in the 2020 cohort
(re-run in 2024) should be larger where the town got more RP9 money.

## When and why this idea was formed (R-POSTHOC)

**Not post hoc on RP9.** No RP9 number has been read on any row of this
project: `research/`, `explore/`, `src/` and every record were searched for
"RP9", "relator" and "rapporteur" on 2026-12-06; the only hits say that
`amendments_panel` never reads rapporteur amendments. The idea is the RP9
row of the Paper 1 dossier (PR #833, section 3), formed from the
institutional fact that RP9 went to allies, not from a result.

Two things were seen first and are flagged **set after seeing**: (1) the
bar, a third of the swing (0.216 / 3 = 0.072), is a fraction of a swing
already seen (`research/explore-runs/0012/45252259366.md`); (2) two
alliance exposures to individual-amendment money already failed to move
money (campaign 0014 S5; campaign 0016 L5). RP9 is a different stream
with a different allocator, so (2) is context, not a reason for choosing
an exposure.

## Already known

Repository scan (`novelty_scan.py` relator, rapporteur, RP9, "orçamento
secreto", incumbency, reelection; 2026-12-06): no record touches RP9.
Ideas 0011, 0012, 0014 and 0031 hold the reversal and the amendment links.

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| The reversal | explored (this half) | campaign 0014, run 45252259366 |
| Individual amendments and the reversal | explored, no link | campaign 0014 S5, campaign 0016 L5; campaign 0032 (PR #834) pending |
| RP9 money and mayors' re-election | new here; partly explored outside | web (unverified, 2026-12-06): an Insper study finds amendment transfers do not raise mayors' re-election directly but reduce competition; a Cadernos de Saúde Pública article relates health amendments to 2024 re-election (2,818 towns); a UFPE undergraduate thesis relates RP9 to federal deputies' re-election in 2022. None isolates RP9 and the mayoral incumbency effect |

Read before a campaign runs: the Insper study
(https://www.insper.edu.br/pt/conteudos/politicas-publicas/emendas-parlamentares-ajudam-prefeitos-a-se-reeleger-estudo-sugere-outro-efeito0,
unverified) and the Câmara's budget office notes on RP9
(https://www2.camara.leg.br/orcamento-da-uniao/estudos/2024/analise-das-principais-decisoes-do-stf-acerca-de-emendas-parlamentares-atualizacao-26-09-24,
unverified).

## The data (R-OFFICIAL)

`rp9_panel` (owner build, `data/contracts/rp9_panel.md`): RP9 is read
from the CGU file's own fields, `Tipo de Emenda` = "Emenda de Relator"
and `Ano da Emenda` 2020-2022 (331 codes, all with the rapporteur-general's
author code 8100, in the 2026-12-02 file). The town government is read
from the official `Natureza Jurídica` of the recipient. No model label.

Real-file profile, before any run (whole file, both halves, counts only;
the contract's last section): RP9 paid 2020-2024 R$ 34.2 billion; 48-73% a
year in 2020-2022 went to recipients in the Federal District (banks,
Caixa, federal bodies), which name no town; R$ 7.6 billion was paid to
town governments; RP9 agreements published 2020-2022 are worth R$ 10.1
billion, 54-82% a year with a town as place of spending. So the town
measures below cover part of RP9, and the part they cover is the money
the town hall itself received or contracted.

## Exposures (fixed now, before any RP9 number per town is read)

Per exploration-half town, from `rp9_panel`, divided by the town's 2020
population, then winsorised at the 99th percentile of the positive values
among exploration-half towns (towns with none stay at 0):

- **Z_pre**: `rp9_gov_paid_jan_sep` of 2020: RP9 paid to the town
  government in January-September 2020, before the 2020 election. It is
  predetermined for the 2020 race, so it can moderate the close-race
  effect without being caused by who won.
- **Z_term**: `rp9_gov_paid` of 2021, 2022 and 2023 plus
  `rp9_gov_paid_jan_sep` of 2024: RP9 paid to the town government during
  the 2020 cohort's term, before the 2024 election. It can be caused by
  who won in 2020 (allied winners may attract RP9), so it is not a valid
  moderator of the close-race effect; it is used only as described.
- **Z_nat**: Z_pre plus Z_term plus `rp9_gov_paid` of October-December
  2020 (all RP9 paid to the town government, January 2020 to September
  2024).
- Reported only: the same with `rp9_all_paid` (every recipient in the
  town) and with `rp9_agreed` (agreements, by publication date).

## Prediction

**Close races (R2), the 2020 cohort.** Rows of 2020 inside h = 0.135
(triangular kernel), the estimator of `explore/0012_incumbency_main.py`
with `win`, `margin`, `win x margin`, `Z_pre_z`, `Z_pre_z x margin`,
`win x Z_pre_z`, `win x Z_pre_z x margin`; the estimate is
`win x Z_pre_z`, errors clustered by town, randomisation inference
re-flipping races (2,000 draws). Predicted sign: positive.

- **R2b (secondary):** the same with `Z_term_z`, reported next to the
  jump of Z_term at the cutoff (does winning in 2020 bring RP9?). With a
  jump, R2b reads as money that came with winning, not as a moderator.
- **R2c (secondary):** the 2016 cohort (re-run in 2020) with `Z_pre_z`,
  money in the last year of its term: predicted small and positive.
- **Balance:** the jump of Z_pre at the cutoff in 2020 (predetermined:
  predicted 0).

**National (R1).** One row per race (the winner's row, every margin),
elections 2008, 2012, 2016, 2020; outcome `party_wins_next`. Regressors
`Z_nat_z x [e = 2020]` (the estimate), `Z_nat_z x [e = 2016]` (secondary)
and `Z_nat_z x [e = 2008]` (the lead; 2012 is the base); town fixed
effects, state x election and party x election fixed effects (the
winner's party, so a national wave of the government's allies in 2024 is
absorbed); errors clustered by town. Predicted sign: positive.

**Which is primary, fixed now.** The close-race R2 if the gate finds it
powered (CV(Z_pre) >= 1.45); else the national R1 if powered; else
nothing runs. When both are powered, both are reported with Holm over
two.

**Readings, declared before any run:**

- **Supports the RP9 link:** the primary > 0 with p < 0.05 (RI p for
  R2), and for R1 the lead did not fail.
- **Against it:** the primary's 95% upper bound is below the effect
  worth knowing, 0.072 x CV of its exposure per SD: RP9 paid to town
  halls explains less than a third of the swing, in this design.
- **Anything else:** undecided, and the report says so.

## Power pre-check (R-POWER, written before the data step)

**(a) Smallest effect worth knowing, stated first.** RP9 matters for
Paper 1 only if it explains **a third of the swing, 0.216 / 3 = 0.072**
in the probability that the mayor's party wins again: the paper-wide bar
(PR #830, PR #833 section 3, campaign 0032). Economics: Litschig and
Morrison (2013, AEJ: Applied 5(4), unverified for the number) find that
about 20% more spending per head raised the incumbent party's
re-election chance by about 10 points; RP9 to town halls was a few per
cent of most budgets, so a third of the swing is a high bar.

On the exposure's scale: if the effect of winning grows linearly with Z
and is unchanged at Z = 0, RP9 explains a third of the swing when the
slope times mean(Z) is 0.072, so **the effect worth knowing per SD of Z
is 0.072 x CV(Z)**. For Z_pre this also assumes the swing scales with the
money paid before the race (a proxy for the town's access to RP9).

**(b) MDEs (80% power, 5% two-sided, 2.80 x SE, decision 0007), from
non-outcome inputs only.** Same formulas as `src/terrain/power.py` (PR
#829, not yet merged).

| Design | SE per SD of Z | Source of the SE | MDE | Needs CV of at least |
| --- | --- | --- | --- | --- |
| Close races, 2020, `win x Z_pre_z` (R2) | 0.0373 | the 2020 incumbency effect's SE, run 45252259366, S1 (the dossier's rule) | 0.104 | 1.45 |
| Close races, both halves (confirmation) | 0.0264 | 0.0373 / sqrt 2 | 0.074 | 1.03 |
| National, `Z_nat_z x [e = 2020]` (R1) | 0.0162 | 10,650 races of 2008-2020 on this half (manifest of `mayor_incumbency_panel`: 2625, 2669, 2671, 2685); outcome SD 0.5 (the 0/1 maximum, no outcome read); share of 2020 rows 0.25, so 0.1875 of Z's variance; 40% of that absorbed by the state x election and party x election effects; design effect 1.25 for clustering | 0.045 | 0.63 |

SE national = 0.5 / sqrt(10,650 x 0.1875 x 0.6) x sqrt(1.25) = 0.0162.

**Verdict.** Neither CV is known: it needs the build (rp9_panel) and the
race rows, and it is a non-outcome number. RP9 is very uneven across
towns (most money went to few towns), so both thresholds are plausible
but unproven. The gate computes them before any re-election outcome is
read and stops the campaign if neither design passes (k2). If only the
national design passes, its weaker identification (below) is the
campaign's.

**R-RULES.** No number the rules read (coverage, the two CVs, the noise
MDE, the lead) has been computed. Set after seeing (flagged): the bar
0.072. The thresholds 1.45 and 0.072 x CV were set on 2026-12-06 before
any RP9 number per town was read (the build's local check printed file
totals only, with a made-up split).

**What the build showed (added 2026-12-06, after the build; flagged).**
The `rp9_panel` run 47645392707 (record PR #845) gave non-outcome totals
only, read before campaign 0033 was written: exploration half 13,915 rows,
2,783 towns, 5 rows without a population; towns with any RP9 paid to the
town government in 2020-2024 2,172 (78%), with any RP9 paid in the town
2,301 (83%), with an RP9 agreement 1,663 (60%). Whole file, both halves:
RP9 paid to town governments R$ 7.58 billion of R$ 34.2 billion paid
(22%); R$ 2.97 billion and R$ 1.47 billion of it were paid in 2023 and
2024 (from earlier budgets), more than in any year of 2020-2022, so most
of Z_term and Z_nat is paid after 2022; RP9 agreements with a town as
place of spending R$ 7.48 billion of R$ 10.1 billion (74%). No per-town
value and no CV was read. Nothing above changes a rule, an exposure or a
threshold.

## Identification and what it cannot do

- **R2 (close races)** compares narrow winners and losers within towns
  of different pre-election RP9. Z_pre is not random: RP9 went to allies
  and to small towns (per head). A positive `win x Z_pre_z` says the
  incumbency effect is larger in RP9 towns, not that RP9 caused it;
  `ln_pop x win` is added as a robustness fit.
- **R1 (national)** credits to RP9 anything else that changed in 2024
  differently by RP9 exposure. The party x election effects absorb a
  national wave of allied parties, not a local one. It is exploratory and
  goes to the Paper 1 confirmation list only if it survives.
- RP9 paid through Caixa and federal bodies (about half) is missing from
  Z; the agreements measure is reported for that reason.
- **National version (planner, 2026-12-06):** RP9 went to the federal
  government's allies, so RP9 exposure is confounded with alignment to
  the president's coalition; the national result is exploratory and goes
  to the Paper 1 confirmation list.
- **Federal District share (planner, 2026-12-06):** 48-73% of RP9 paid in
  2020-2022 went to recipients in the Federal District, so Z uses only
  money located in the town: RP9 paid to the town government (the Z
  above) and, reported alongside, RP9 agreements whose place of spending
  is the town. The gate reports the share of RP9 money these cover
  (`coverage.rp9_value_share_gov` and `coverage.rp9_value_share_agreed`,
  whole file, both halves, from the build's manifest notes).
- **Gate rule confirmed (planner, 2026-12-06):** k2 kills only if neither
  design is powered; the national design becomes the primary if CV(Z_pre)
  < 1.45 and the national design passes (CV(Z_nat) >= 0.63 in the
  pre-check, its noise MDE in the gate).

## Campaign design (to file once rp9_panel is built; not filed now)

Campaign 0033 would depend on a build that is not merged, so it is not
filed. Ready to file, four steps, `self_repair: false`, no forks (a
variant search on a rival test adds forking paths):

- **s1** (explore task) `explore/0033_rp9_gate.py` and
  `tests/test_explore_rp9_gate.py`. Reads `rp9_panel` `town_year.parquet`
  and `mayor_incumbency_panel` `panel_<e>.parquet` (e = 2008, 2012, 2016,
  2020; `election`, `cd_ibge`, `uf`, `party`, `margin`, `win`). Builds
  Z_pre, Z_term, Z_nat as above; coverage; CV(Z_pre) among 2020 rows
  inside h and CV(Z_nat) among 2008-2020 race rows; the noise MDE of R1
  (Bernoulli(0.5), seed 20261206, 200 draws) and of R2; the balance jump
  of Z_pre and the jump of Z_term at the cutoff (exposures, not
  outcomes). Never reads `party_wins_next`, `party_runs_next` or
  `finalist_*_next`. `results.json`: `coverage.row_share`,
  `power.cv_close`, `power.cv_nat`, `power.mde_national`,
  `power.shortfall_national`, `power.close_powered`,
  `power.national_powered`, `power.powered_designs`, `power.primary`
  ("close", "national" or "none"), `estimates.finite`.
- **s2** (run), kill rules: k1 `coverage.row_share` < 0.95; k2
  `power.powered_designs` < 1; k3 `estimates.finite` != true.
  `on_kill: skip_dependents`.
- **s3** (explore task) `explore/0033_rp9_main.py` and
  `tests/test_explore_rp9_main.py`: R1, R2, R2b, R2c and the readings,
  reading `power.primary` from s2's record.
- **s4** (run), kill rules: k1 `placebo.lead_fail` == 1 (only when the
  primary is national: |lead| > 0.036 x CV(Z_nat) and clustered p < 0.05;
  0 otherwise); k2 `estimates.finite` != true.
- `datasets: []` (the build is an owner PR before the campaign);
  `max_tasks` 2, `max_explore_runs` 2, `max_pipeline_runs` 0,
  `max_model_jobs` 10, `end_by` 14 days after filing,
  `referee_not_applicable_ok: [R5]`.

## Data needed

`rp9_panel` (new, this PR; `data/contracts/rp9_panel.md`, from
`cgu_amendments`, `municipalities`, `ibge_population_annual`) and
`mayor_incumbency_panel` as built (run 44766227487).

## Status

- 2026-12-06: proposed (brief w-rp9 of the planner, 2026-12-05; decided
  by the planner under Gabriel's delegation of 2026-12-03, extended
  2026-12-05). The campaign waits for the `rp9_panel` run.
- 2026-12-06: exploring. Campaign 0033 (`research/campaigns/0033-rp9-reversal/`)
  activated by the planner in campaign 0027's slot, after the `rp9_panel`
  build (run 47645392707) merged.
- 2026-12-06: dead, the recommendation of campaign 0033's close-out report (`research/campaigns/0033-rp9-reversal/report.md`); Gabriel accepts it by approving this pull request. Both designs were powered and both read "against": the close-race interaction was 0.0392 with an upper bound of 0.0826 per SD, below the effect worth knowing (0.402), and the national estimate was 0.00117 with an upper bound of 0.0262, below 0.12 (`research/explore-runs/0033/47683730229.md`).

## Log

- The owner PR "RP9 panel": this file, the build, its contract and tests.
- 2026-12-06: campaign 0033 (`research/campaigns/0033-rp9-reversal/`)
  written as `draft` (brief w-rp9camp of the planner), no forks. One
  change from the draft above, flagged: the jumps of Z_pre and Z_term at
  the cutoff are not fitted,
  because both rows of a race share the town's exposure at +margin and
  -margin, so the jump is 0 by construction.
