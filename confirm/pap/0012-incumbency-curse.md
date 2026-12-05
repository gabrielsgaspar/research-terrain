# Pre-analysis plan 0012: did the incumbency curse of Brazilian mayors' parties lift in 2020?

Registered specification: `confirm/specs/0012-incumbency-curse.yaml`. Registered analysis:
`src/terrain/registered/r0012/` (`0012_incumbency_curse`). Idea:
`research/ideas/0012-incumbency-curse.md`. Decisions: 0001 and 0011 (the split and the
national scope), 0003 (sealed outcomes), 0015 (forks, F10), 0017 (regression discontinuity
designs), 0022 (measures). Date: 2026-12-05.

Prepared on a branch by a worker session for the planner, decided by the planner under
Gabriel's delegation of 2026-12-03 (extended 2026-12-05). The planner never merges a
registration: Gabriel alone merges this plan and runs it.

**What has been read before this plan.** On the exploration half, everything below: the
gate (`research/explore-runs/0012/45246860634.md`), the main run with H1, S1-S5 and the
robustness fits (`research/explore-runs/0012/45252259366.md`), the gate fork f1
(`research/explore-runs/0012/45261184634.md`), the rivals run R0-R4
(`research/explore-runs/0012/46453391050.md`) and its fork f1
(`research/explore-runs/0012/46475091439.md`). **Nothing of the confirmation half has been
read**: no count, no margin, no outcome. Its rows of `mayor_incumbency_panel` live only
under `sealed/outcomes/` (decision 0003).

**Forks tried** (decision 0015, F10): campaign 0014, f1 (1): the gate with a uniform kernel
at |margin| <= 0.10; campaign 0017, f1 (1): R1 with the finalist's own win. Both survived
(fork). Neither changes the registered design.

**Measures (decision 0022).** No measure here uses a model label. Every variable comes from
official records: TSE results, candidacies and parties (margins, wins, parties, finalists,
`finalist_eligible`, `party_held_mayor_lag`, `bench_fed`, `n_mayor_cands`), IBGE population,
and CGU amendment payments (S5 only). Parties are followed through mergers and federations
by fixed rules (`src/terrain/parties.py`).

## 1. Hypotheses and predicted signs

Klašnja and Titiunik (2017, *APSR* 111(1)) find an incumbency curse for Brazilian mayors'
parties: the party that narrowly won is about 0.15 less likely to win the next election
(elections 2000-2012). If money paid straight to town halls from 2020 (mandatory individual
and bench amendments, the "emendas Pix" of EC 105/2019, rapporteur RP9 amendments) helps
whoever holds the office, the curse should weaken or turn into an advantage for the 2020
cohort (outcome 2024).

**H1 (primary, the only confirmatory test, ledger row `h1_diff`).** In close mayoral races,
the effect of the party narrowly winning at e on the party winning the mayoralty at e+4 is
larger for the 2020 cohort than for the 2008, 2012 and 2016 cohorts pooled.
**Predicted sign: positive.** Alpha 0.05, one confirmatory test.

| Theory | Predicted sign of H1 | Reasoning |
| --- | --- | --- |
| Budget power from 2020 helps the incumbent's party | positive | Discretionary money to town halls in the 2021-2024 term, credited to the mayor. |
| Weak parties and term limits keep the curse (Klašnja and Titiunik 2017) | zero | Nothing in the curse's causes changed between cohorts. |

H1 is a change over time, so a positive H1 is not by itself the effect of the money (section
8 lists the rivals).

## 2. Outcome, unit, window and data

**Unit.** One row per (municipality, mayoral election e, finalist party): the two candidacies
with the most votes in the deciding round, elections e = 2004, 2008, 2012, 2016 and 2020
(`mayor_incumbency_panel`). A race is (e, municipality).

**Sample.** The confirmation half of decision 0011: the union of the Legal Amazon's
confirmation half (`split.csv`, hash `confirm/split.sha256`) and the rest of the country's
(`split_non_amazon.csv`, hash `confirm/split_non_amazon.sha256`), about 2,786
municipalities. The registered analysis is registered with `national=True`.

**Running variable and treatment.** `margin`: the finalist's votes minus the other
finalist's, over the valid votes of the deciding round; `win` = margin > 0.

**Outcome** (`party_wins_next`). 1 if the finalist's party (followed through mergers and
2024 federations) wins the mayoralty at e+4, 0 if it does not, including when it does not
run. Rows with a null outcome leave the fit and are counted (`h1_null_y`).

**Window.** The term after e: its end is the election e+4 (outcomes 2008-2024). In the
specification, `outcome.window: term_years`.

**Data.** `mayor_incumbency_panel` only (`data/catalog.yaml`), the five files
`panel_<e>.parquet` listed under `sealed_files` in
`data/manifests/build/mayor_incumbency_panel.json`; each is checked against its SHA-256
before it is read.

## 3. Treatment, exposure and the swap counterfactual

**Estimator** (campaign 0014's main run, `explore/0012_incumbency_main.py`, frozen in
`src/terrain/registered/r0012/frozen.py`). Weighted least squares on rows with |margin| < h,
h = 0.135, triangular kernel weights 1 - |margin|/h (Klašnja and Titiunik's kernel and
bandwidth, fixed in the idea before any outcome was read, decision 0017 point 1). Per
election an intercept, a slope in the margin and a win x margin slope; one `win` coefficient
per group of elections (pre = 2008, 2012, 2016; post = 2020). H1 = b_post - b_pre from one
fit. In the specification, `fixed_effects: [election]` names the per-election intercepts
and slopes.

**The counterfactual.** In a close race the narrow loser's party stands for what the narrow
winner's party would have done had it lost.

**The shuffle** (`confirm-run`). Before any file is read, one row per (election,
municipality of the half) goes through the runner's `RunContext.assign` with `sign` = 1.
In the shuffled run the runner negates `sign` for the races its coin flips (seeded by the
specification's hash) swap: both margins of a swapped race change sign and `win` is
recomputed, so winner and loser trade sides. A working pipeline then finds nothing. In
`unblind` the signs come back as they are. The specification names this
`close_pair_swap`, the runner's name for it.

## 4. Placebo and validity (decision 0017)

Each uses the H1 estimator, the same draws and the same rows.

- **`placebo_lag_diff` (the placebo of H1).** H1's contrast (2020 minus 2008-2016) with the
  lagged outcome `party_held_mayor_lag` (the party held the mayoralty at e-4) as Y. It is
  fixed before e, so it should be about 0.
- **`placebo_lag_pooled`** (idea 0012's kill rule 2, as the gate ran it). The jump in
  `party_held_mayor_lag`, all five elections as one group. Fails (`placebo_fail` = 1) if
  |b| > 0.05 and its RI p < 0.05.
- **Balance** (idea 0012's kill rule 1). The jump in each predetermined covariate
  (`fin_female`, `fin_age`, `fin_higher_ed`, `finalist_eligible` for 2008-2020;
  `bench_fed` > 0 for 2012-2020), each with its RI p, and one omnibus p: the smallest p set
  against the re-flip distribution of the smallest p (`balance_omnibus_p`).

## 5. Inference

- **Confirmatory p value.** Randomisation inference by re-flipping races: 2,000 draws of a
  +1/-1 sign per race (numpy `default_rng(20261122)`), every margin of a race multiplied by
  its sign and `win` recomputed, the model refitted. Two-sided p = (1 + #{|b_draw| >= |b|})
  / (2,000 + 1). One sign matrix serves every estimate.
- **Also reported, not used for the test.** Standard errors clustered by municipality (CR1:
  G/(G-1) x (N-1)/(N-K)), their normal p and 95% interval.
- **Alpha.** 0.05 for H1, one confirmatory test.
- **Secondary family.** The four declared secondary estimates of section 6 are adjusted
  together by Holm (`holm_<row>` in the ledger's values), at 0.05. None is confirmatory.

**Power on the confirmation half** (decision 0007: MDE = (z 0.975 + z 0.80) x SE = 2.80 x
SE; the formulas of `src/terrain/power.py`, PR #829). The confirmation half has about as
many municipalities as the exploration half (about 2,786 each, decision 0011), so SE_confirm
≈ SE_explore x sqrt(n_explore / n_confirm) ≈ SE_explore. The SEs are the clustered SEs of
the records named. The gate's MDE comes from no outcome: it uses `party_held_mayor_lag` as
a stand-in, scaled to any 0/1 outcome.

| Estimate | Smallest effect worth knowing (source) | SE (record) | MDE at 0.05 | MDE at 0.0125 (Holm, worst case) | Powered? |
| --- | --- | --- | --- | --- | --- |
| H1 `h1_diff` | 0.20: a curse of -0.15 turning into +0.05 (idea 0012, kill rule 3, from Gabriel's brief of 2026-11-22) | gate stand-in (45246860634); 0.0425 (45252259366) | 0.143; 0.119 | not adjusted | yes |
| S2 `s2_diff` | 0.20 (same yardstick, the finalist's own win) | gate stand-in, S2 sample (45246860634); 0.0545 (45252259366) | 0.159; 0.153 | 0.182 | yes |
| R2a `r2_2016_minus_pre` | 0.072: a third of H1's exploration swing (the yardstick of the Paper 1 dossier, PR #833) | 0.0475 (46453391050) | 0.133 | 0.159 | no |
| R2b `r2_2020_minus_2016` | 0.20 (H1's yardstick) | 0.0532 (46453391050) | 0.149 | 0.178 | yes |
| R3 `r3_incumbent_triangular` | 0.15: Klašnja and Titiunik's curse against 0 | 0.046 (46453391050) | 0.129 | 0.154 | yes at 0.05; borderline after Holm |

R2a is underpowered: a null says little; only a lift of about 0.13 or more would show. On
both halves pooled its MDE would be about 0.094, still above 0.072; this plan does not pool
halves (decision 0001).

## 6. Secondary analyses, listed in full

Every row below is reported with its estimate, clustered SE and p value; none is
confirmatory. Anything not listed here is exploratory and labelled so.

**Declared secondary estimates (Holm over these four).** Each was seen on the exploration
half first, so each is of exploratory origin.

| Ledger row | What changes from H1 | Predicted sign | Origin |
| --- | --- | --- | --- |
| `s2_diff` | The personal effect: Y = `finalist_wins_next` (the finalist wins at e+4; 0 if the person does not run), rows with `finalist_eligible` true. | positive | Declared in the idea on 2026-11-22 before any outcome was read; seen in `research/explore-runs/0012/45252259366.md` (S2). |
| `r2_2016_minus_pre` | R2, the 2016 cohort: groups (2008, 2012), (2016), (2020) in one fit; the 2016 effect minus 2008-2012 pooled. | two-sided | Post hoc: declared on 2026-11-30 after the main run (idea 0012, "Rivals and a loose end"); seen in `research/explore-runs/0012/46453391050.md`. |
| `r2_2020_minus_2016` | R2, the same fit: the 2020 effect minus the 2016 effect. | positive | Post hoc, as above (descriptive in campaign 0017). |
| `r3_incumbent_triangular` | R3, like for like with Klašnja and Titiunik: elections 2004 and 2008 pooled, one group, rows with `party_held_mayor_lag` true (their unit, the incumbent party). | negative | Post hoc, as above (descriptive in campaign 0017). |

R2a has no predicted sign: the 2016 cohort governed under the first mandatory individual
amendments (EC 86/2015) and re-ran in the pandemic election of 2020, and both could lift it;
section 7 says how each reading counts.

**Descriptive, outside the Holm family** (the analysis already registered in PR #548, and
the parts of R2, R3 and section 4 not declared above):

| Ledger rows | What |
| --- | --- |
| `h1_b_pre`, `h1_b_post` | H1's two group effects. |
| `s1_e2004` ... `s1_e2020`, `s1_pooled_2004_2012` | S1: each election alone, and 2004-2012 pooled. |
| `s2_e*`, `s3_party_runs_*`, `s3_finalist_runs_*` | S2 by election; S3: the party, and the eligible finalist, run again at e+4. |
| `s4_*` | S4, connected parties: H1's contrast for `bench_fed` > 0 minus `bench_fed` = 0, 2020 against 2012-2016, and its cells. |
| `s5_*` | S5, town money: one row per 2016 or 2020 race whose finalists' parties differ in `bench_fed`, the better-connected party's row; Y = ln(1 + amendment reais per inhabitant). |
| `rob_*` | H1 with uniform kernels at 5%, 7.5% and 10%, triangular at 10% and 20%, and with `fin_female`, `fin_age`, `fin_higher_ed` and state-by-election fixed effects (clustered p values). |
| `r2_b_*` | R2's three group effects. |
| `r3_incumbent_uniform_10pct`, `r3_all_triangular`, `r3_all_uniform_10pct` | R3 with the uniform kernel at 10%, and on all rows. |
| `placebo_*`, `balance_*` | Section 4. |

**Placeholder: W2, the money link (national money-exposure event study).** Added if
campaign 0032 survives on the exploration half. It has no specification here and is not
part of this registration or of its Holm family. If it survives, it gets its own plan and
specification, registered by Gabriel before any confirmation run of it.

**Counts reported with every run** (numbers only): rows and races of the panel and of each
fit; races inside h by election (`races_h_e*`); null-Y rows; races swapped by the shuffle;
rows outside the half; 2020 rows inside h in a party that became a 2024 federation
(`federation_rows_2020`); R3's races where neither row is the incumbent party; balance and
placebo rows.

## 7. What would count against the theory

- **H1 not positive, or its RI p is 0.05 or more:** the reversal does not hold on the
  confirmation half; the paper's lead result fails (Paper 1 dossier, kill item 1).
- **H1 positive and significant:** the curse lifted for the 2020 cohort. That supports budget
  power only together with the rows below; alone it is a change over time.
- **Validity fails:** if `balance_omnibus_p` < 0.05, or `placebo_lag_diff` has |b| > 0.05 and
  RI p < 0.05, or `placebo_fail` = 1, H1 is reported as not credible, whatever its p value.
- **R2a positive and significant after Holm, with R2b not:** the change began with the 2016
  cohort, before Pix and RP9; it points to the 2016-2020 changes (the pandemic re-run, the
  campaign fund, the end of council coalitions, or the first mandatory amendments), not to
  the 2020 money.
- **R2b positive and significant after Holm:** the 2020 cohort lifted beyond the 2016 cohort,
  which nets out what both cohorts shared at their re-run (the council coalition ban).
- **R3 not negative:** the benchmark curse does not hold on this half, so "the curse
  lifted" has no baseline (dossier, kill item 7).
- **S2 not positive:** the reversal is a party effect only, not the person's.
- **The shuffled run finds something** (confirmatory p < 0.05 with shuffled treatment): the
  pipeline is broken, and `unblind` must not run.

## 8. Limits

- **A change over time.** The 2020 cohort differs from earlier ones in more than money: a
  larger public campaign fund (FEFC) at its 2024 re-run, no company donations since 2016, the
  end of council coalitions (first used in 2020). The campaign fund is an open rival
  (campaign 0017 did not run it; W1 failed its power check).
- **The money link is not tested here.** S4 and S5 are weak (the federal bench is
  predetermined but not randomised; the money is known only after e). W2 would be its own
  registration.
- **2024 federations.** A 2020 party that joined a 2024 federation wins if the federation's
  candidate wins. The count is reported (`federation_rows_2020`); no other coding is
  registered.
- **Two finalists only.** Races where the incumbent party was not a finalist at e are not in
  the panel, so R3 is not exactly Klašnja and Titiunik's sample; it has no 2000 cohort and
  uses randomisation inference rather than their robust bias-corrected intervals.

## 9. How it runs

1. `confirm-run` (shuffled) on `confirm/specs/0012-incumbency-curse.yaml`; its ledger entry is
   merged.
2. `unblind` (real, once), dispatched by Gabriel only, after the shuffled check passes.

Neither run is part of this registration.
