---
id: "0019"
title: "Shows before the three-month cutoff: does an electoral timing rule move spending or cut it?"
status: promising
created: 2026-12-03
updated: 2026-12-04
datasets:
  - tcepr_shows_panel
kill_criteria:
  - "Scale (k1): fewer than 100 exploration-half towns with show payments in both 2016 and 2024 (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Power (k2): the minimum detectable pre-cutoff (January-June) election-year excess in show payments is above 25% of the non-election-year January-June mean, computed from non-election years only (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Measure (k3): among non-election-year show payments that name a show date, less than 70% of their reais have the show in the commitment month or the month either side (decided by the planner under Gabriel's delegation of 2026-12-03; it replaces the brief's first k3, see Provenance)."
related: ["0015"]
---

# 0019: Shows before the three-month cutoff: does an electoral timing rule move spending or cut it?

## Claim

Electoral law bars publicly paid shows at inaugurations in the three
months before the vote (Lei 9.504/1997, art. 75), and limits other visible
acts of office in the same months (art. 73). If mayors use shows to win
votes, Paraná town halls commit more show payments just before that cutoff
in a municipal election year. The question is whether the yearly total of
show payments is also higher in election years, or whether the rule only
moves the same spending earlier in the year.

## Prediction

Declared before any outcome of this idea was read.

- **Bunching.** In 2016 and 2024, more show payments are committed in the
  two months before the cutoff (May-June) than the same months of the
  neighbouring non-election years predict.
- **Displacement.** Fewer are committed from the cutoff to the vote
  (July-September) than predicted.
- **Total.** If the rule only moves spending, the year's total is about
  as predicted. If shows are a campaign tool, the total is higher.
- **Re-election incentive** (Ferraz and Finan 2011): bunching and any
  excess are larger where the mayor may run again (`eligible`) than where
  the mayor is term-limited.
- Against the idea: no pre-cutoff excess, or one that is as large under
  term-limited mayors.

The parameter of interest is the share of the election-year pre-cutoff
excess that is offset by fewer payments later in the year (moved), against
the share that is added.

## Why economists would care

- **Political budget cycles.** Rogoff (1990, AER) on visible spending
  before elections; Drazen and Eslava (2010, JDE) on its composition.
  Shows are as visible as spending gets.
- **Does a timing rule remove a cycle or move it?** Like bunching at a
  notch (Kleven 2016, Annual Review of Economics), a date-based ban can
  shift behaviour to just before the date. Whether rules on the timing of
  public acts work is a policy question well beyond shows.
- **Accountability.** If only re-election-eligible mayors bunch, the
  cycle is electoral, not administrative.

## Closest work (novelty check, 2026-12-03)

Repository scan (`.claude/skills/campaign-design/scripts/novelty_scan.py`
on budget cycle, electoral cycle, election year, bunching, 9.504, cutoff,
shows, political budget): no record studies the timing of spending around
the cutoff. Idea 0015 and campaign 0018 use the same data for fee gaps
within artist, a different question. Web searches in English and
Portuguese on the same day (unverified):

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| Political budget cycles in Brazilian municipalities | explored | Meneguin (Cadernos de Finanças Públicas, personnel and publicity spending); a panel of municipalities above 50,000 people, 2000-2016 (Revista Ambiente, UFRN), finds no change in spending committed before, during and after the election period |
| Spending brought forward ahead of end-of-term and electoral rules | partly explored | Ferreira (2024, UnB doctoral thesis, with Bugarin): transfers and spending concentrated in the election year, partly to avoid the end-of-term rules of the LRF and the Electoral Law |
| Show spending in election years | partly explored (press) | TCE-MG reports (2024): R$ 940 million on shows in Minas Gerais, 2020-2024; Agência Pública (May 2026): São Paulo's show spending in September 2024 was 191% above September 2023 |
| Monthly show payments around the art. 75 cutoff, eligible against term-limited mayors | new, as far as found | no study found |

What this idea adds: a monthly test of whether the legal cutoff moves
show spending in time or adds to it, with the re-election contrast.

Two facts that limit the reading. Art. 75 bars paid shows at
inaugurations only; shows at festivals stay legal after the cutoff (the
São Paulo case above). So the cutoff may bind for only part of show
spending. And the LRF's art. 42 bars new obligations that cannot be paid
within the term from 1 May of the election year, at the start of the
bunching window.

## Rival explanations

- **LRF art. 42 (Lei Complementar 101/2000).** In the last two
  four-month periods of the term, from 1 May of the election year, a
  mayor may not take on an obligation that cannot be paid within the
  term. That date overlaps the bunching window (May-June). A pre-cutoff
  excess, or a drop after 1 May, can come from this fiscal rule rather
  than from the electoral cutoff. The monthly data cannot fully separate
  the two; the split of `early` (January-April) from `bunch` (May-June)
  is what bears on it, and the report must name this rival.
- **Scope of art. 75.** It bars paid shows at inaugurations only; festival
  shows stay legal after the cutoff. A null on displacement may mean the
  rule rarely binds, not that there is no cycle.
- **First year of a term.** The later neighbour year (2017, 2025) is a new
  mayor's first year. If new mayors spend less on shows, the yearly
  excess is overstated.

## Scores (w-ideas vetting, 2026-12-03)

(1) economic question 3, (2) reach 2 (Paraná only; generalises to
procurement timing rules), (3) novelty 4, (4) data 5, (5) speed to a first
gate 5. **Total 19.**

## Design

Decided by the planner under Gabriel's delegation of 2026-12-03, except
where marked.

- **Data.** `tcepr_shows_panel` only (built by data-pipeline run
  47147408030, manifest PR #574): `commitments.parquet` and
  `towns.parquet`, exploration half only (decisions 0001 and 0011). No new
  data, no BigQuery, no labels.
- **Payments.** Every show-type commitment in the panel (every verdict),
  not fully reversed (`vl_net` > 0). Single-show payments (`one_show`)
  only, as a stated second check.
- **Unit and outcomes.** Town x month of the commitment date
  (`dt_empenho`, column `ym`): (1) the number of show payments, by Poisson
  (`terrain.poisson.fepois`); (2) ln(1 + reais of `vl_net`), by OLS. Reais
  are nominal: the panel has no price index, and the local trend below
  absorbs inflation within a window.
- **Election years and cutoffs.** Main estimate on 2016 (vote 2 October,
  cutoff 2 July) and 2024 (vote 6 October, cutoff 6 July). 2020 (vote
  moved to 15 November by EC 107/2020, cutoff 15 August, inside the COVID
  months) is reported separately as a check and never pooled into the
  main estimate.
- **Periods of the election year** (months; the few days of July before
  the cutoff and of October before the vote are counted with the later
  period): early January-April; bunching May-June (the two months before
  the cutoff); displacement July-September (cutoff to the vote); after
  October-December. Pre-cutoff = early + bunching (January-June). For
  2020: early January-May, bunching June-July, displacement
  August-October, after November-December, pre-cutoff January-July.
- **Comparison** (suggested by the designer, see Provenance). Each
  election year E is compared with its neighbours E-1 and E+1 (windows
  2015-2017 and 2023-2025; 2019-2021 for the 2020 check). Fixed effects
  town x window and calendar month x window, a linear year trend per
  window, and election-year x period dummies. The trend lets the yearly
  total be estimated, which year fixed effects would absorb; it also
  takes out inflation and the strong growth of show payments after 2021.
  Errors clustered by town.
- **Estimates.** Three partitions of the election year, each its own fit:
  total (one dummy), cutoff (pre-cutoff, displacement, after), four
  periods (early, bunching, displacement, after).
- **Second contrast.** Re-election-eligible against term-limited mayors:
  `eligible` of the town in the election year (the mayor elected four
  years before), as in Ferraz and Finan (2011). Every regressor and fixed
  effect is interacted with it; the interaction is the contrast.
- **Gate (counts and design only).** k1-k3 in the front matter. k2 uses
  the January-June counts of the non-election years 2015, 2017, 2023 and
  2025 only: MDE = 2.8 x sqrt(0.75 x s^2 / N) over the non-election
  January-June mean, where s^2 is the spread of (next year minus last
  year) per town and window. It is optimistic, because each town sits in
  both windows and the formula treats them as independent; the main run's
  rule checks the realised precision. k3 reads non-election years only
  (show month within one month of the commitment month, weighted by
  reais). No election-year month is
  compared with anything at the gate.
- **Main run rules.** From `research/campaigns/kill-rule-library.yaml`:
  `power_mde_share` (the realised MDE of the pre-cutoff excess above 25%
  of baseline) and `finite`.

## Data needed

- `tcepr_shows_panel` (built; `data/contracts/tcepr_shows_panel.md`).
  Nothing new.

## Provenance

- The question, theory, closest papers and scores are w-ideas' vetting
  (`_local/planner/ideas.md`, idea 4, 2026-12-03).
- Data, outcomes, election years, estimator family, the second contrast,
  kill rules k1 and k2, the main-run rules, steps, forks and budget:
  decided by the planner under Gabriel's delegation of 2026-12-03.
- **The change to k3, stated openly.** The planner's brief set k3 as:
  stop if campaign 0018's gate kills the show measure. That rule fired on
  record #580 (`research/explore-runs/0015/47175180511.md`): the
  single-show share of reais was 69.1% against the 80% rule. That rule was
  a proxy for fee comparisons within artist (one commitment, one show, one
  artist), which this idea does not make: it counts all show-type
  payments. The planner replaced it, before any outcome of idea 0019 was
  read, with a measure check that fits a timing outcome (the k3 above),
  decided by the planner under Gabriel's delegation of 2026-12-03. At the
  same time the planner moved 2020 out of the main estimate and set k1 on
  2016 and 2024.
- **What was seen before this design.** Campaign 0018's records (#574,
  #580) list exploration-half show rows per year, election years
  included (2016: 454; 2015: 543; 2017: 499; 2023: 1,241; 2024: 1,498;
  2025: 1,949). The designer and the planner saw these yearly totals
  before this design. No monthly count, no reais by period and nothing by
  eligibility was seen.
- Suggested by the designer (w-timing) and confirmed by the planner under
  Gabriel's delegation of 2026-12-03: the neighbouring-year windows with a
  linear trend in place of year fixed effects, the periods for 2020, the
  k2 formula, the k3 window of one month either side, and nominal reais.

## Status

- 2026-12-03: exploring. Campaign 0020 (`research/campaigns/0020-show-timing/`)
  starts when this pull request merges.
- 2026-12-04: promising, the recommendation of campaign 0020's close-out report (`research/campaigns/0020-show-timing/report.md`); Gabriel accepts it by approving this pull request. The gate and the main run survived their kill rules; the pre-cutoff count rose and the count after the cutoff fell, but the yearly total was not higher. One fork survived and two were killed on power.

## Variants tried

- f1 (parent s2): the gate's power block moved to the ln(1 + reais) outcome. Killed (fork).
- f2 (parent s4): payments dated by the month of the show instead of the commitment month. Killed (fork).
- f3 (parent s4): the comparison window E-2, E-1 and E instead of E-1, E and E+1. Survived (fork), 1 of 2 forks tried at s4.

## Log

- Campaign pull request "Campaign 0020: shows before the three-month
  cutoff": this file.
