---
id: "0028"
title: "Does the label stick? Declared use and actual spending of Pix money"
status: exploring
created: 2026-12-04
updated: 2026-12-07
datasets:
  - amendments_objects
  - cgu_amendments
  - camara_deputies
  - tesouro_siconfi_dca
  - function_spending_panel
  - transferegov_pix_plans
  - pix_class_panel
kill_criteria:
  - "Scale (k1): fewer than 1,000 exploration-half towns with Pix money declared for health (class saude) in any year 2020-2024 (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "First stage (k2a), a reported check, not a kill rule since 2026-12-07: the town-clustered first-stage F of the shift-share instrument (Pix money on predicted Pix money); the IV is a check on the OLS main (decided by the planner under Gabriel's delegation of 2026-12-03, extended 2026-12-05 and 2026-12-07). Set after seeing (R-RULES): changed after the power pre-check showed F 8.4; no spending of 2020-2024 was seen."
  - "Plan coverage (k2b): more than 50% of exploration-half Pix value 2020-2024 has no matched work plan (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Power (k3), replaced on 2026-12-07: the minimum detectable effect (2.8 x SE) of the pooled label premium (main specification, section Power), from the time-shifted spread of 2015-2019 spending by class, is above 0.5 (decided by the planner under Gabriel's delegation of 2026-12-03, extended 2026-12-05 and 2026-12-07). Set after seeing (R-RULES): set after the power pre-check numbers were seen, never after any spending of 2020-2024; it cannot count as passing a test. The old k3 (MDE of beta_saude above 0.5) became a reported check (0.55)."
  - "Measure (k4): the cross-validated F1 of the saude class in amendments_objects' measurement.parquet is below 0.75 (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Measure (k4b): on exploration-half single-function plans 2020-2024 with out-of-sample texts, the count-weighted F1 of v_saude against the official function code (transferegov_pix_plans) is below 0.75; then the model class is not used for health (decided by the planner under Gabriel's delegation of 2026-12-03 (extended 2026-12-05))."
related: ["0013", "0016"]
---

# 0028: Does the label stick? Declared use and actual spending of Pix money

## Claim

Pix transfers (transferências especiais, art. 166-A of the Constitution,
EC 105/2019) are legally unconditional cash from a federal deputy to a
town. The town declares a use in a work plan, but the money enters its
general budget. If a town receives R$ 1 declared for health, does its
health spending (Siconfi function 10) rise by about R$ 1, as the label
says? Or does it rise only by the town's ordinary marginal share for
health, as full fungibility predicts? And does total spending rise one
for one (the flypaper effect) or by much less?

## Prediction

Declared before any spending of the Pix years is read.

- **Label sticks.** beta_c, the spending on the functions of class c per
  real of Pix declared for c, is near 1, and well above the town's
  marginal budget share for those functions.
- **Full fungibility.** beta_c is near the town's marginal share (for
  health, about 0.25 of the budget), the same whatever the declared
  class.
- **Flypaper.** Total spending rises by about R$ 1 per real of Pix
  (against much less if the town cuts its own revenue or saves it).

Each Pix class is mapped to Siconfi functions before any spending is read
(`function_spending_panel` columns):

| Pix class (`amendments_objects`) | Functions |
| --- | --- |
| saude | 10 Saúde (`fn_10`) |
| educ_social | 12 Educação, 08 Assistência Social (`fn_12`, `fn_08`) |
| obra_viaria | 26 Transporte, 15 Urbanismo (`fn_26`, `fn_15`) |
| obra_predial | 15 Urbanismo (`fn_15`) |
| eventos | 13 Cultura, 27 Desporto e Lazer (`fn_13`, `fn_27`) |
| maquinas | 20 Agricultura (`fn_20`) |
| custeio_admin | 04 Administração (`fn_04`) |

`vago`, `misto` and `no_plan` money has no mapped function; it enters
total spending only.

## Why economists would care

- **Fungibility of grants and the flypaper effect.** Hines and Thaler
  (1995, JEP); Knight (2002, AER) on endogenous grants and crowd-out;
  Gordon (2004, JPubE) on Title I.
- **Labelled unconditional money.** Kooreman (2000, AER) on child
  benefits; Beatty, Blow, Crossley and O'Dea (2014, JPubE) on the UK
  Winter Fuel Payment; Benhassine et al. (2015, AEJ Policy) on labelled
  cash transfers. Here the label is declared by the recipient government
  itself, with no legal force: the parameter is how much a declared
  purpose binds a government's own allocation.
- **Policy.** Pix money is a national controversy; the STF's orders under
  ADPF 854 (2024) required work plans. Whether the plans mean anything for
  spending is the question those orders assume.

## Closest work (novelty check, 2026-12-04)

Repository scan (`.claude/skills/campaign-design/scripts/novelty_scan.py`
on fungibility, flypaper, declared use, work plan, transferências
especiais, Pix, função): ideas 0013 (what allied towns get, by declared
use; promising) and 0016 (strategic vagueness of work plans; parked),
campaign 0015 and decision 0018. None reads town spending by function.
From w-ideas wave 5 (`_local/planner/ideas.md`, idea 14; web searches of
2026-12-04, unverified):

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| Amendments and municipal health spending | partly explored | IPEA (2025): heavy receipt of amendments raises municipal health spending, with partial, temporary substitution of own funds (health-earmarked amendments, 2013-2023); Cadernos de Saúde Pública (2024): amendments and primary-care spending, correlations |
| Who receives Pix money | explored (descriptive) | Barbosa, "Transferências especiais: 'PIX' para quem?" (Cadernos de Finanças Públicas) |
| Flypaper effect in Brazil | explored (other transfers) | Mattos, Rocha and Arvate (2011); Litschig and Morrison (2013, AEJ Applied) on FPM brackets |
| Whether Pix work-plan declarations predict spending by function | new, as far as found | no study found |

Closest paper: IPEA (2025), as the closest on amendments and spending.

## Scores (w-ideas wave 5, 2026-12-04)

(1) economic question 4, (2) reach 5, (3) novelty 4, (4) data 4,
(5) speed to a first gate 3. **Total 20.** Thesis bonus: the declared use
is a model-made measure (decision 0018).

## Design

Decided by the planner under Gabriel's delegation of 2026-12-03 (wave 5,
idea 14, and the planner's answers to the designer of 2026-12-04), except
where marked.

- **Treatment.** Pix money per town and year 2020-2024 by declared class,
  from the `amendments_objects` classifier and plan matching, aggregated by
  payment year (build 2 below). Payments from `cgu_amendments`.
- **Outcomes.** Committed spending per town and year by function and in
  total, 2013-2024 (`function_spending_panel`, build 1), in reais per
  inhabitant. 2013-2019 is the pre-Pix period.
- **Since 2026-12-07** the main design is the pooled label premium by OLS,
  and the instrument below is a reported check (section "Power (R-POWER)").
- **Instrument (shift-share).** The town's 2020-2022 share of each
  deputy's Pix money, times that deputy's Pix money in 2023-2024. Deputy
  Pix money rose with EC 126/2022, which raised the quota of individual
  amendments from 1.2% to 2% of net current revenue. A sharper second
  source for later: towns whose patron deputy narrowly lost the last list
  seat in 2022.
- **Gate (no spending of 2020-2024 read).** Counts by year and declared
  class (k1), the plan coverage (k2b), the first stage (k2a, both sides
  treatment data), the MDE on beta_saude from the spread of `fn_10` in
  2013-2019 (k3), and the saude F1 (k4).

## Plan of work

1. **Build 1, `function_spending_panel`** (owner pull request "Idea 0028:
   function spending panel"): committed spending in total and on every
   function 01-28, 2013-2024, from the Siconfi DCA files already acquired,
   split by half. Written 2026-12-04.
2. **Build 2, `pix_class_panel`** (owner pull request "Idea 0028: power
   pre-check and Pix-by-class panel", 2026-12-07): individual Pix payments
   per exploration-half town, author and payment year 2020-2024, split by
   the official budget functions of the town's plans of action into the six
   validation classes (official codes first; model classes not used until
   k4b's validation), plus each author's yearly Pix to all towns for the
   shift-share check. Exploration half only, no sealed folder (decided by
   the planner under Gabriel's delegation of 2026-12-03, extended 2026-12-05
   and 2026-12-07).
3. **Campaign 0029** (gate, then the main run), drafted after both builds
   have run: **a later session**, decided by the planner on 2026-12-04.

## Validation against official function codes (decision 0022)

Written on 2026-12-06, before any official code was compared with any model class and
before any precision, recall or F1 of this kind was computed (R-RULES). Nothing below has
been run. The official labels are `transferegov_pix_plans`
(`data/contracts/transferegov_pix_plans.md`): the budget functions each town listed in its
Pix plan of action, filed with the plan.

**Map (fixed here).** Each model class keeps the functions this file already gives it
(table under "Prediction"). Decision 0022 asks that classes be merged up to the code's
level: two classes whose function sets share a function are merged. `obra_viaria` {26, 15}
and `obra_predial` {15} share 15, so they are one validation class. The validation classes
(V) are:

| V class | Model classes | Official functions |
| --- | --- | --- |
| `v_saude` | saude | 10 |
| `v_educ_social` | educ_social | 08, 12 |
| `v_obras` | obra_viaria, obra_predial | 15, 26 |
| `v_eventos` | eventos | 13, 27 |
| `v_maquinas` | maquinas | 20 |
| `v_admin` | custeio_admin | 04 |

`vago` and `misto` have no official counterpart (decision 0022, point 7): a plan predicted
`vago` or `misto` is "unmapped". An official function outside the map (for example 17
Saneamento, 23 Comércio e Serviços) is "other". The same map, read by group: visible
(`v_obras`, `v_eventos`, `v_maquinas`) = 13, 15, 20, 26, 27; services (`v_saude`,
`v_educ_social`) = 08, 10, 12; fungible (`v_admin`) = 04.

**Rows.** Plans of action in the exploration half of `transferegov_pix_plans` (recipient a
municipality), plan years 2020-2024 (the years `amendments_objects` uses; 2025-2026 reported
apart), joined to the CGU work-plan rows by plan (`Plano de Ação` = `plan_code` + "/" +
`plan_year`; 58,990 of 58,990 matched on 2026-12-05), with a non-empty `Detalhamento do
Objeto`.

**Model prediction.** The classifier exactly as `amendments_objects` makes it
(`terrain.pixtext`: trained on the first-pass classes of the labelled keys found among the
plan texts, `random_state` 20261121), applied to each plan's CGU text. Plans whose text key
is in the label file are scored apart, with their 5-fold cross-validated predictions
(`pixtext.cross_validate`); the main score uses only plans whose key is not labelled
(out of sample).

**Truth.** Main: plans that list exactly one function (`n_functions` = 1); the truth is
that function's V class, or "other". Secondary: plans with several functions; a prediction
counts as right when its V class is among the V classes of the plan's functions (reported as
one share, no precision or recall). Plans with no function are counted and left out.

**Metrics.** For each V class c, on the main rows: TP = predicted c and truth c; FP =
predicted c and truth not c (other included); FN = truth c and predicted not c (unmapped
included). Precision TP/(TP+FP), recall TP/(TP+FN), F1 = 2PR/(P+R); each once by count of
plans and once weighted by the plan's `value` in reais. Macro-F1 = the mean F1 of the six V
classes; the same three numbers for the three groups. 95% intervals from 1,000 bootstrap
draws of towns (all plans of a town together), seed 20261206. Also reported: the overlap at
each step (exploration plans 2020-2024, joined, with text, out of sample, one function), in
plans and in reais; the shares predicted unmapped and truly other; per plan year.

**Precision of the scores (no composition read).** About 35,000 plans 2020-2024 nationally
(the build's dry run), about 17,000 in the exploration half; out of sample at least 11,000
(the label file has 6,000 keys); with one function about 73% of plans in all years, so about
8,000 main rows. A class with share s of the main rows has about 8,000·s plans, and the
standard error of its recall is at most sqrt(0.25/(8,000·s)): 0.040 at s = 2%, 0.025 at
s = 5%. So a class F1 can be told from 0.75 by 0.10 when the class holds at least 2% of the
rows. The class shares are not known here and were not read.

**Kill rule k4b (confirmed).** The main count-weighted F1 of `v_saude` against the official
function code is below 0.75: then the model class is not used for health. Confirmed on
2026-12-06, before any score was computed; decided by the planner under Gabriel's delegation
of 2026-12-03 (extended 2026-12-05).

**Official codes are the primary measure (R-OFFICIAL).** What a Pix plan buys is measured by
the official function and subfunction codes the town listed, and by its current and capital
reais (`transferegov_pix_plans`), which cover 0.97-1.00 of each year's plan value 2020-2024
(idea 0032). The model classes of `amendments_objects` are used only for plans that list no
function, and only as a refinement validated under decision 0022 as above; agreement between
two model families is consistency, never accuracy. Decided by the planner under Gabriel's
delegation of 2026-12-03 (extended 2026-12-05).

**Where it runs.** A later owner build (planned name `pix_object_validation`), because it
reads the CGU texts of the raw zip, which only a build may read: it restricts to the
exploration half before predicting, writes the metrics above to its derived folder only,
and writes no text and no per-plan row. Inputs: `cgu_amendments`, `transferegov_pix_plans`,
the label file and codebook, the exploration lists.

## Power (R-POWER)

Computed on 2026-12-07 (worker w-pix), exploration half (2,783 towns), before build 2 and
campaign 0029. No spending of 2020-2024 was read: `function_spending_panel` was filtered to
2013-2019 at the scan; from 2020-2024 only its `population` column was read.

**Smallest effect worth knowing, first: 0.75 reais of health spending per real declared for
health.** The idea's own contrast: the label sticks (beta_saude near 1) against full
fungibility (beta_saude near the town's marginal budget share for health). The share, from
the exploration half's 2013-2019 accounts: health is 0.24 of committed spending (mean of
towns 0.239, all reais 0.245), and the within-town slope of health on total spending per
capita (town and year effects) is 0.19. So the gap between the two predictions is 0.75 to
0.81; 0.75 is the smaller. The floor under health is the constitutional minimum (15% of own
taxes and transfers, EC 29/2000 and LC 141/2012), which is why the share is so stable. A
smaller gap would also be worth knowing (half the label sticks, beta 0.5 against 0.25: a gap
of 0.25, the kind of partial, temporary substitution IPEA (2025) reports for health-earmarked
amendments), but it is not the idea's contrast; the idea's own power rule k3 asks for 0.5.

**Inputs (non-outcome only).**

- Treatment: CGU individual Pix payments 2020-2024 (`cgu_amendments`, zip of 2026-11-16) to
  exploration-half towns, matched to `transferegov_pix_plans` by amendment and town (share of
  value matched 0.91, 0.92, 0.93, 0.93, 0.90 in 2020-2024; 8.4% of the value has no plan, so
  k2b passes). A payment's health part is its plans' value share on function 10, a plan with
  several functions split equally over them (official codes first, R-OFFICIAL). Health Pix
  per capita by town-year: mean R$ 3.4, SD R$ 16.5 (R$ 14.2 after town and year effects),
  99th percentile R$ 75.5, positive in 13.5% of the 13,910 town-years. Towns with health Pix
  in any year: 1,262 (84, 209, 167, 722, 693 in 2020-2024), so k1 passes (at least 1,000).
- Outcome spread: health spending per capita 2013-2019 (19,055 town-years), mean R$ 711, SD
  R$ 347, R$ 110 after town and year effects. It is placed in the Pix years by a time shift:
  town i's spending of year t-5 (2015-2019) stands for its spending of year t (2020-2024),
  times 1.33 (IPCA 2020-2024, IBGE: 4.52, 10.06, 5.79, 4.62 and 4.83%), and each estimator is
  run on it with the real treatment. Its standard error is the design's (it keeps each town's
  serial correlation and the real treatment's spread); its point estimate is not used.
- Instrument (as designed): the town's 2020-2022 Pix from each author (CGU `Código do Autor
  da Emenda`), health part, per capita, times that author's growth of Pix money from
  2020-2022 to 2023-2024 (annual means, national, leaving out the town's own money) minus
  one; long difference (2023-2024 mean minus 2020-2022 mean), the town's 2020-2022 health
  Pix per capita as a control, robust errors (one row per town). 4,121 town-author terms, 25
  of them with no leave-out base (set to no growth).

**Minimum detectable effect, 80% power, 5% two-sided (decision 0007,
`terrain.power.mde_from_se`).**

| Design | First-stage F | SE | MDE |
| --- | --- | --- | --- |
| As designed: shift-share IV, long difference, beta_saude | 8.4 (7.7 with state effects; 2.3 population-weighted) | 1.91 | **5.35** |
| OLS, long difference, beta_saude | | 0.32 | 0.90 |
| OLS, town and year effects, 2020-2024, beta_saude, clustered by town | | 0.198 | **0.55** |
| Same, population-weighted | | 0.181 | 0.51 |
| OLS, town and year effects, services pooled (saude and educ_social) | | 0.101 | 0.28 |
| OLS, town-by-class and class-by-year effects, all mapped classes pooled | | 0.035 | **0.10** |
| OLS, town and year effects, flypaper (total spending per real of Pix) | | 0.068 | 0.19 |
| Shift-share IV, flypaper | 2.9 | 1.35 | 3.79 |

Per class (OLS, town and year effects): educ_social 0.33, obras 0.13, eventos 0.09,
maquinas 0.14. No Pix plan of an exploration town lists function 04, so `v_admin` has no
treatment.

**Reading.** As designed, the MDE (5.35) is seven times the smallest effect worth knowing
(0.75), and the first stage fails k2a (F 8.4, below 10): the shift-share IV cannot answer
the question. One redesign is allowed: OLS with town and year effects as the main
estimator, the IV as a check. For beta_saude it gives 0.55, below 0.75, so R-POWER passes;
but 0.55 is above the 0.5 of the idea's own power rule k3, and k2a still reads the IV's F.

### Redesign: the pooled label premium (decided by the planner, 2026-12-07)

Decided by the planner under Gabriel's delegation of 2026-12-03 (extended 2026-12-05 and
2026-12-07), after the numbers above were seen and before any spending of 2020-2024 was read.

**Main contrast.** Stack town x mapped class x year, 2020-2024, over the six validation
classes (`v_saude`, `v_educ_social`, `v_obras`, `v_eventos`, `v_maquinas`, `v_admin`, the
map above; `obra_viaria` and `obra_predial` share function 15, so they are one class). The
outcome is the town's committed spending per capita on class c's functions. The regressors
are the Pix money declared for c per capita (official function codes) and the town's total
Pix per capita. Fixed effects town x class and class x year; errors clustered by town; OLS.
The coefficient on own-class money is the **label premium**: what a real declared for c adds
to c's spending beyond what any real of Pix adds. Full fungibility predicts 0.

The planner's text gives total Pix one common slope. Fungibility predicts a different slope
per class (each class's marginal share), so a common slope would load the share differences
onto the premium. The main specification gives total Pix a slope per class; the common-slope
version is reported next to it.

**Smallest effect worth knowing, stated before its MDE was computed: a premium of 0.5.**
Half of each real stays with its label beyond what fungibility gives. If the label stuck
fully, the premium would be 1 minus the class's marginal share: 0.81 for health (share 0.19,
above), and about 0.6 to 0.95 across the classes. A premium of 0.5 is the midpoint between
full fungibility (0) and a label that sticks (about 1): the economically meaningful "the
label partly binds" (the partial, temporary substitution IPEA (2025) reports for
health-earmarked amendments). Anything below 0.5 would not tell the two stories apart.

**MDE of the premium, 80% power, 5% two-sided (computed after the line above was written).**
Same inputs and time shift as above (spending by class of 2015-2019 times 1.33 standing for
2020-2024; the real treatment). 82,536 town-class-years, 2,781 towns; own-class Pix positive
in 13.6% (saude), 13.9% (educ_social), 43.4% (obras), 17.3% (eventos), 15.1% (maquinas) and
0% (admin) of the town-years; SD of own-class Pix per capita R$ 38.2.

| Specification | SE | MDE |
| --- | --- | --- |
| **Main: own-class Pix, total Pix with a slope per class** | 0.036 | **0.10** |
| Same, population-weighted | 0.046 | 0.13 |
| Total Pix with one common slope (the planner's text) | 0.034 | 0.095 |
| Same, population-weighted | 0.051 | 0.14 |
| No total Pix (the "all classes pooled" line of the table above) | 0.035 | 0.097 |

**R-POWER passes: MDE 0.10 against 0.5.** The new k3 (MDE above 0.5) passes on these
numbers. Reported checks, not kill rules: beta_saude by OLS (MDE 0.55), the shift-share IV
(first-stage F 8.4, MDE 5.35), and the flypaper slope (MDE 0.19).

**Limitation of the main design (stated before any 2020-2024 spending is read).** OLS is
biased toward the label sticking. A town with a new need in class c (a health post to equip,
a road to fix) asks for Pix declared for c and also spends more of its own money on c, so
class-specific needs raise both the regressor and the outcome. The town-by-class and
class-by-year effects remove needs that are constant within a town or common to all towns in
a year, not needs that change within a town. So only a premium near zero is informative (the
label does not bind even when it is favoured by the bias); a large premium is not causal and
is reported as an upper bound on how much the label binds.

## Limitations stated in advance

- **Timing.** Pix money is chosen by deputies and requested by mayors;
  the shift-share instrument assumes the 2020-2022 shares are not related
  to the change in spending needs after 2022.
- **Class to function.** A work plan's class need not match the budget
  function the town books it under (a health post built as an
  `obra_predial` may be booked under health). The mapping is fixed before
  any spending is read and reported as it is.
- **Committed, not paid.** The outcome is despesa empenhada.
- **Coverage.** Money with no matched plan (`no_plan`) or a vague plan
  has no declared function.

## Data needed

- `amendments_objects`, `cgu_amendments`, `camara_deputies`,
  `tesouro_siconfi_dca` (all in the bucket). No new outside data, no new
  labels, no BigQuery.
- New builds: `function_spending_panel` (build 1) and the Pix-by-class
  town-year panel (build 2).

## Provenance

- The question, theory, mapping, instrument, closest papers, scores and
  proposed kill rules are w-ideas' wave 5 vetting (`_local/planner/ideas.md`,
  idea 14, 2026-12-04).
- Decided by the planner under Gabriel's delegation of 2026-12-03 (answers
  of 2026-12-04): run this idea as 0028; write build 1 now and leave build 2
  and campaign 0029 for a later session; split the proposed k2 into k2a
  (first-stage F below 10) and k2b (more than 50% of Pix value with no
  matched plan).
- Suggested by the designer (w-next): build 1 from Siconfi only (2013-2024,
  no FINBRA), with every function 01-28 so later ideas can reuse it, and a
  format check that stops the build if fewer than 90% of a year's
  declaring towns have a health or an education line.
- What was seen before this design: no spending of any town by function,
  and no Pix money by year. The designer read São Paulo's Siconfi DCA
  Annex I-E answers for 2016 and 2022 (line names only) to check the line
  format.

## Status

- 2026-12-04: exploring. Build 1 (`function_spending_panel`) in an owner
  pull request; build 2 and campaign 0029 in a later session.
- 2026-12-06: the official labels (`transferegov_pix_plans`) acquired and
  built in an owner pull request; the validation plan above written before
  any score (decision 0022). Planner's brief w-tgov, decided by the planner
  under Gabriel's delegation of 2026-12-03 (extended 2026-12-05); the map
  merge, the scoring rows and the metrics are the worker's. Kill rule k4b
  confirmed, and the official codes made the primary measure (model
  classes only for plans with no function), decided by the planner under
  Gabriel's delegation of 2026-12-03 (extended 2026-12-05), before any
  score was computed.
- 2026-12-07: power pre-check (section "Power (R-POWER)"). The shift-share
  IV as designed cannot answer the question (first-stage F 8.4, MDE 5.35
  against 0.75). Redesigned to the pooled label premium, OLS with town x
  class and class x year effects (MDE 0.10 against 0.5); beta_saude, the IV
  and the flypaper slope become reported checks; k2a became a check and k3
  was replaced, both flagged "set after seeing". Decided by the planner
  under Gabriel's delegation of 2026-12-03 (extended 2026-12-05 and
  2026-12-07). Build 2 (`pix_class_panel`) in the same owner pull request.

## Log

- Owner pull request "Idea 0028: function spending panel": this file,
  build 1, its contract and tests.
- Owner pull request "Data: Transferegov Pix plans (official function codes)":
  the acquire and build `transferegov_pix_plans`, and the validation plan.
- Owner pull request "Idea 0028: power pre-check and Pix-by-class panel": the
  power pre-check and redesign, and build 2 (`pix_class_panel`), its contract
  and tests.
