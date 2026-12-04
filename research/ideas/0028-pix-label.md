---
id: "0028"
title: "Does the label stick? Declared use and actual spending of Pix money"
status: exploring
created: 2026-12-04
updated: 2026-12-04
datasets:
  - amendments_objects
  - cgu_amendments
  - camara_deputies
  - tesouro_siconfi_dca
  - function_spending_panel
kill_criteria:
  - "Scale (k1): fewer than 1,000 exploration-half towns with Pix money declared for health (class saude) in any year 2020-2024 (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "First stage (k2a): the town-clustered first-stage F of the shift-share instrument (Pix money on predicted Pix money) is below 10 (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Plan coverage (k2b): more than 50% of exploration-half Pix value 2020-2024 has no matched work plan (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Power (k3): the minimum detectable effect on beta_saude (health spending per real declared for health), from the spread of function-10 spending in 2013-2019, is above 0.5 (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Measure (k4): the cross-validated F1 of the saude class in amendments_objects' measurement.parquet is below 0.75 (decided by the planner under Gabriel's delegation of 2026-12-03)."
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
2. **Build 2, a Pix-by-class panel** per town, deputy and year 2020-2024:
   the `amendments_objects` classifier and plan matching re-aggregated by
   payment year, keeping the deputy (the instrument needs it). Not yet
   written: **a later session**, decided by the planner on 2026-12-04.
3. **Campaign 0029** (gate, then the main run), drafted after both builds
   have run: **a later session**, decided by the planner on 2026-12-04.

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

## Log

- Owner pull request "Idea 0028: function spending panel": this file,
  build 1, its contract and tests.
