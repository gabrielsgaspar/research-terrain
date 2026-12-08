---
id: "0038"
title: "Credit claiming on the floor: do federal deputies name the base towns their amendment money reaches?"
status: active  # set by the planner on 2026-12-08; decided under Gabriel's delegation of 2026-12-07; third slot (0036, 0037 active)
idea: "0039"
owner: gabrielsgaspar
created: 2026-12-08
end_by: 2026-12-29
budget:
  max_tasks: 2
  max_explore_runs: 2
  max_pipeline_runs: 0
  max_model_jobs: 12
referee_not_applicable_ok: [R4, R5]
self_repair: false
datasets: []
steps:
  - id: s1
    kind: task
    type: explore
    draft: drafts/s1.md
    allowed_paths:
      - explore/0039_claim_gate.py
      - tests/test_explore_claim_gate.py
    after: []
  - id: s2
    kind: explore_run
    script: 0039_claim_gate
    after: [s1]
    kill_rules:
      - id: k1
        says: "Power (idea 0039 g1 on the real rows): 2.8 x SD x F x sqrt(deff) / sqrt(N s (1 - s)), with N, s and F measured on the exploration-half 2016-2024 pair-years of the main run (deputy linked, deputy spoke that year, rain shock known, lag known) and the idea's fallback base rate 4.52%, SD 0.1646 and deff 1.067, is above 25% of the base rate; no mention read"
        field: power.mde_share
        op: ">"
        value: 0.25
        confirmed: true
      - id: k2
        says: "Link (idea 0039 g2, deputies): in some term, fewer than 80% of the deputies with an exploration-half base town have their CGU author linked to their Câmara id and TSE candidacy"
        field: link.deputy_share_min
        op: "<"
        value: 0.80
        confirmed: true
      - id: k3
        says: "Link (idea 0039 g2, money): in some term, less than 85% of the individual amendment reais of the legislature's authors (senators' excluded) are paid by authors linked to a deputy id"
        field: link.money_share_min
        op: "<"
        value: 0.85
        confirmed: true
      - id: k4
        says: "Some gate number (an MDE, an R², a share) is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
  - id: s3
    kind: task
    type: explore
    draft: drafts/s3.md
    allowed_paths:
      - explore/0039_claim_main.py
      - tests/test_explore_claim_main.py
    after: [s2]
  - id: s4
    kind: explore_run
    script: 0039_claim_main
    after: [s3]
    kill_rules:
      - id: k1
        says: "The realised minimum detectable effect of the payment term, 2.8 x the larger of the two clustered SEs, is above 25% of the base rate (mean of mention on the fitted rows)"
        field: power.mde_share
        op: ">"
        value: 0.25
        confirmed: true
      - id: k2
        says: "Against the idea (precise null): the 95% upper bound of the payment-year term, as a share of the base rate, is below 0.25"
        field: main.ci_high_share
        op: "<"
        value: 0.25
        confirmed: true
      - id: k3
        says: "Against the idea (talk before money): the lead term (payment in t + 1) is at least as large as the payment-year term"
        field: main.pay_minus_lead
        op: "<="
        value: 0
        confirmed: true
      - id: k4
        says: "Some primary estimate, standard error, p-value or share is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
---

# 0038: Credit claiming on the floor

## Question

When a federal deputy's individual amendment money is paid in one of the
deputy's base towns, do the deputy's floor speeches name that town more
often that year than the same deputy's unpaid base towns, and more than
the same pair in other years? And does the naming come with or after the
money (a claim) rather than before it (a request)? Idea 0039
(`research/ideas/0039-credit-claiming-floor.md`) fixes the unit (deputy x
base town x year, 2016-2024), the base rule (at least 5% of the town's
nominal federal-deputy votes), the treatment (any individual amendment
payment by the deputy's linked author to a recipient in the town that
year), the outcome (any speech of the deputy that year whose metadata name
the town), the comparison (pair and deputy-year fixed effects, lead and
lag in the same model, rain control, two-way clustering) and the kill
criteria. Exploration half only (decisions 0001 and 0011).

**Not post hoc (R-POSTHOC).** No record has attached money to speeches
(idea 0039, "When and why this idea was formed"). The sibling campaign
0036 reads the same `mention` column against rain shocks; its gate and
main run have not run, and no 2015-2024 mention has been read by anyone
when this file is written (2026-12-08).

**Active:** set by the planner on 2026-12-08 under Gabriel's delegation
of 2026-12-07, in the third active slot (campaigns 0036 and 0037 are
active). The build's record PR #920 merges first.

## Already known

Repository: idea 0035 (campaign 0036) uses the same panel and outcome with
rain as the treatment; ideas 0009-0011 and 0013 read amendment money
against mayoral races and deputies' votes, never against speeches; the
Paper 2 dossier (`research/papers/deputies-and-their-bases.md`, section
5c) lists the literature.

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| Legislators claim credit for spending they bring home | explored outside (US) | Grimmer, Messing and Westwood (2012, APSR); Grimmer (2013, AJPS) |
| Brazilian deputies' pork and credit | partly explored | Samuels (2002, JOP): pork buys campaign money, not credit; Baião and Couto (2017, Opinião Pública) |
| Payment timing set by the executive after EC 86/2015 | explored | Baião et al. (2018, RBCP); Bonfim et al. (2023, BPSR) |
| Floor speech naming the paid town, within deputy and year, Brazil | new, as far as found | dossier section 5c, verdict for 0039 |

## Read before this runs

- **Grimmer, Messing and Westwood (2012)**, "How Words and Money
  Cultivate a Personal Vote", APSR 106(4): 703-719 (abstract read): the
  concept and the closest design, US press releases. Not asked (planner
  run).
- **Samuels (2002)**, "Pork Barreling Is Not Credit Claiming or
  Advertising", Journal of Politics 64(3) (abstract read): the direct
  challenge. Not asked.
- **Baião and Couto (2017)**, "A eficácia do pork barrel", Opinião
  Pública 23(3) (abstract read). Not asked.

## Steps and why

- **s1** (explore task): `explore/0039_claim_gate.py`. It recomputes idea
  0039's g1 on the real rows of `deputy_base_panel` (N, the paid share, F
  from the two fixed effects) with the idea's fallback base rate, spread
  and design effect (the idea names 2011-2014 speeches of the 2010 bases
  or, if those are not built, idea 0035's 2003-2010 values; the 2010
  bases are not built, so the fallback applies). It checks the author
  link (g2) by deputies and by reais. It reads no mention.
- **s2** (run): dies on k1-k4; s3 and s4 are then skipped.
- **s3** (explore task): `explore/0039_claim_main.py`. The idea's model:
  `mention` on the payment in t, t + 1 and t - 1 and the rain shock, pair
  and deputy-year fixed effects, two-way clustered. Reported only: the
  count form, reais per t0 valid vote, the model without the lag on all
  years, the primary model with the town-year count of other actors'
  payments as a control (a reported check, no kill rule), and the
  Pix-against-tied split (descriptive).
- **s4** (run): dies if the realised MDE is above 25% of the base rate,
  if the 95% upper bound is below 25% of the base rate (a precise null),
  if the lead term is at least as large as the payment term, or if a
  number is not finite.

The gate and the main run read `data/manifests/build/deputy_base_panel.json`
on main: the record PR of the build (#920, run 47948114889) must merge
before s2 runs.

**No new build.** Every column the idea's primary model needs is in
`deputy_base_panel`: `paid_now_any` (treatment), `paid_next_any` (lead),
`shock` (rain control), `rgint` (clustering), `spoke` and `mention`. The
lag is the pair's previous-year row of the same term (decided now, before
any outcome): it is missing in the first year of the 2018 and 2022 terms
(2019 and 2023), so the primary model, which holds the lag as the idea
asks ("lead (t+1) and lag (t-1) payment terms in the same model"), runs
on 2016-2018, 2020-2022 and 2024. The model without the lag on all nine
years is reported beside it.

Declared in the idea, not run, or run with a stand-in (all three are
reported-only rows of the idea; none is a kill-rule input):

- **Co-partisan mayor split: declared in the idea, not run: the panel has
  no deputy party; set before any outcome was read.**
- **Town-government-recipient row: declared in the idea, not run: the
  panel has no recipient type; set before any outcome was read.**
- **Reais per inhabitant: run with reais per t0 valid vote as the declared
  stand-in (the panel has no population column; pair fixed effects absorb
  a fixed town size either way); set before any outcome was read.**

A build that adds the missing columns would change the panel under the
active campaign 0036, so it is left for a later owner build.

**Other actors' money (reported check, no kill rule).** The treatment is
the deputy's own money. Senators and deputies who no longer sit also pay
individual amendments into the same towns (see the profile below), and a
town-year with much outside money may bring both the deputy's payment and
talk about the town. s3 re-runs the primary model with
`other_authors`, the number of other individual-amendment authors who
paid anything to the town that year (all authors in `cgu_amendments`,
less the deputy's own), as a control. It is reported beside the primary
model and no rule reads it.

## Kill rules and why

Power pre-check (idea 0039, "Power pre-check"): smallest effect worth
knowing, **25% of the base rate** of naming a base town in a year (the
planner's attention yardstick of idea 0035, wave 6, 2026-12-05). MDE at
80% power, 5% two-sided (2.8 x SE, decision 0007), from non-outcome
inputs: 0.170 of the base rate in the idea's national projection.

Profile before filing (step 0 of the brief, note N018; 2026-12-08, run by
the designer on the bucket; treatment side and link counts only, no
mention, mention count, deputy-year speech flag or vote read):

- **How much individual money reaches a town through a linked author**
  (the dossier's question). Individual-amendment payments to
  exploration-half towns, by payment year, made by the term's sitting
  deputies' authors (senators' excluded, the `money_share` pool),
  share paid by an author linked to a deputy id, rows / reais: 2015
  0.985 / 0.947; 2016 0.916 / 0.923; 2017 0.920 / 0.921; 2018 0.927 /
  0.919; 2019 0.950 / 0.948; 2020 0.933 / 0.939; 2021 0.927 / 0.929;
  2022 0.910 / 0.920; 2023 0.941 / 0.925; 2024 0.939 / 0.932. Every year
  is above the brief's 80% and the idea's 85% (reais). **The link rules
  read against this pool (decided by the planner under Gabriel's
  delegation of 2026-12-07):** the treatment is the deputy's own money,
  so senators' money and the money of deputies who no longer sit belong
  to other actors and are not mismeasured treatment.
- Descriptive only, no rule reads it: of **all** individual payments to
  those towns in a year, the same linked share is 0.39-0.73 of reais in
  2016-2024. The rest is senators' money (4-16% of reais) and money paid
  out by authors of an earlier legislature who do not sit in the term
  (most of 2016, 2019 and 2023), which has no deputy-term pair to be a
  treatment of. s3's `other_authors` control covers it.
- `link.parquet` `money_share` (all towns, same pool): 0.9132, 0.9114 and
  0.9226 for the 2014, 2018 and 2022 terms. k3's bar is 0.85.
- Deputies with an exploration-half base whose author is linked: 495 of
  551 (0.898), 456 of 525 (0.869), 464 of 533 (0.871). k2's bar is 0.80
  (national probe of the idea: 0.850, 0.879, 0.857).
- Pair-years with any payment, exploration half: 2016 1,502; 2017 1,703;
  2018 1,679; 2019 1,185; 2020 1,531; 2021 1,715; 2022 1,576; 2023
  2,125; 2024 2,544 (15,560 in 2016-2024; 12 in 2015).
- k1's inputs. All 2016-2024 linked pair-years with a known shock: N
  81,513, s 0.191, R² 0.603 (F 1.586). With the speech filter estimated
  from the build's per-term counts of pair-years with a speech (the
  `spoke` column was not read): N about 67,600, **MDE 0.163** of the base
  rate (idea: N 59,164, s 0.195, F 1.551, 0.170). On k1's rows (the lag
  known): N 64,448 (about 54,000 with a speech), s 0.190, R² 0.654 (F
  1.699), **MDE about 0.196**. With the lead, lag and shock also held
  (s1's `power_strict`): F 1.847, MDE about 0.213. The realised MDE of
  s4 k1 adds the clustered SE on the real outcome; the 2011-2014
  pre-period ratio SD / base rate x sqrt(deff) of campaign 0036's profile
  (3.756) equals the idea's 2003-2010 one (3.762) to two decimals.

- **s2 k1** `power.mde_share > 0.25`: the idea's g1 (first kill
  criterion) on the real rows; the library rule `power_mde_share` with its
  threshold 0.25. N counts only pair-years in the primary model's rows
  (deputy linked, a speech that year, the shock known, the lag known),
  which is stricter than the idea's N.
- **s2 k2** `link.deputy_share_min < 0.80` and **s2 k3**
  `link.money_share_min < 0.85`: the idea's g2 (second kill criterion),
  its two bars. k3 is weighted by reais (skill: measurement rules weigh
  what the analysis sums); the idea's "value paid to base towns" is
  measured over all towns, because the reais of unlinked authors cannot
  be placed in a deputy's base. The step-0 shares by year on the
  exploration half are above it.
- **s2 k4**, **s4 k4**: the library rule `finite`. At the gate it also
  guards k1, which writes 99 for an undefined MDE.
- **s4 k1** `power.mde_share > 0.25`: the library rule `power_mde_share`,
  realised: 2.8 x the larger of two two-way clustered SEs (deputy and
  intermediate-region-year, the idea's; deputy and town, referee R4) over
  the observed base rate.
- **s4 k2** `main.ci_high_share < 0.25`: the idea's third kill criterion,
  first half: the payment-year term is precisely below the size worth
  knowing.
- **s4 k3** `main.pay_minus_lead <= 0`: the idea's third kill criterion,
  second half: "the lead term (payment in t+1) is at least as large as the
  payment term (talk before money: a request, not a claim)". Point
  estimates, as the idea words it.

**R-RULES.** Every rule, threshold and measure choice above was set
before any number it reads was computed: the idea's kill criteria were
set on 2026-12-07; the lag rule, the primary rows, reais per t0 valid
vote, the intermediate region for the mesoregion and the two clusterings
are set here, on 2026-12-08, before any 2015-2024 mention was read by
anyone (campaign 0036's gate and main run have not run). Read before
filing: the idea's probe numbers, the build manifest's notes (link and
pair-year counts) and the step-0 profile above (payments and link
counts, no outcome). No p-value rule.

**Overlap with campaign 0036.** Both read `mention` on the same
exploration-half pair-years of `deputy_base_panel`. They ask different
questions of it: 0036 regresses `mention` on the rain `shock` (an outside
shock; its money outcome is `paid_next_any` on `shock`), while 0038
regresses `mention` on the deputy's own payments in t, t + 1 and t - 1,
with `shock` as a control. 0038's rows are a subset of 0036's (linked
deputies, 2016-2024, the lag known). Neither campaign's scripts read the
other's run records or results, and neither's rules can change after the
other runs: this file's rules are fixed when it merges, and 0036's are
fixed on main. A reader should not pool the two as independent evidence
on attention: they share the outcome, its tags and its base rate.

## Budget and why

Sized from campaign 0036's gate and main pair (the same panel and shape).

- `max_tasks` 2, `max_explore_runs` 2, `max_pipeline_runs` 0: the four
  steps; no build.
- `max_model_jobs` 12: 5 for each explore task (plan, build, a fix round,
  review, one spare), 2 spare.
- `end_by` 2026-12-29: 21 days, ample for four steps and for #920 to
  merge first.

Forks: none. Idea 0039 lists no variants; the count form, the reais form,
the all-years model, the other-actors check and the Pix split are
reported in s3 instead.

## New data

None. `deputy_base_panel` (exploration half; contract
`data/contracts/deputy_base_panel.md`) was built for campaign 0036 (run
47948114889, record PR #920) and holds every column the primary model
needs. It holds the Câmara's numeric deputy id of public officials and no
name, CPF or author code. For the reported other-actors check, s3 also
reads `cgu_amendments` (`EmendasParlamentares.zip`) and `municipalities`,
both already in the bucket; author codes and names stay in memory and
only a count per town and year is used.

## What would change the plan

- **s2 k1 met:** payments cluster more within pairs and deputy-years on
  the real speech rows than the profile shows (F above about 2.2 at k1's
  rows, against 1.70 in the profile). Redesign: the model without the
  lag on all nine years (MDE about 0.163 in the profile) as a new
  campaign.
- **s2 k2 or k3 met:** the author link failed for a term; the link rule of
  `amendments_panel` would need work before any money-on-speech design.
- **s4 k2 met (precise null):** deputies do not claim on the floor;
  claiming happens elsewhere (social media, local radio) or not at all, as
  Samuels (2002) argues. The idea goes to `dead` or `parked`.
- **s4 k3 met (lead as large as the payment):** the floor is used to ask
  for money, not to claim it; publishable as a description, not as credit
  claiming (dossier, section 10).
- **The lag term is the largest:** claims follow the money by a year;
  still credit claiming, and the confirmation-half design should say so.
- **0036 and 0038 both precise nulls:** the speech part of Paper 2 does
  not exist (dossier, section 10).

## Provenance

Decided by the planner under Gabriel's delegation of 2026-12-03, extended
2026-12-05 (brief w-claimcamp, 2026-12-07):

- the claim, prediction, unit, base rule, treatment, outcome, comparison,
  clustering, the 25% bar and the three kill criteria (g1, g2 and the
  result rule), all as fixed in idea 0039 on 2026-12-07;
- reuse of `deputy_base_panel` with no new build; a gate step (g1 on the
  real rows, the author link, finite) then the main run; no forks; step 0
  (the link share by year and the power inputs on the built panel) before
  filing, with a stop if the linked money share was under 80% in any year
  or the MDE above 0.25.

Decided by the planner on 2026-12-08 under Gabriel's delegation of
2026-12-07 (message on PR #921):

- the link rules read against the sitting deputies' individual payments
  (senators' and departed deputies' money is other actors', not
  mismeasured treatment); the all-payments share is a descriptive line;
- the other-actors control as a reported check, no kill rule;
- the co-partisan and town-government rows declared in the idea, not run,
  and reais per t0 valid vote as the declared stand-in for reais per
  inhabitant, all set before any outcome was read;
- status `active`, set by the planner on 2026-12-08 under Gabriel's
  delegation of 2026-12-07: this campaign takes the third active slot
  (campaigns 0036 and 0037 are active); it is not post hoc and needs no
  new data. The planner merges #920 before this pull request.

Suggested by the designer (w-claimcamp), within the brief:

- the step-0 denominator: the term's sitting deputies' individual
  payments, senators' excluded (the `money_share` pool), not all
  individual payments to the towns (see the profile); accepted by the
  planner (above);
- the lag from the pair's previous-year row and the primary rows that
  follow from it (2019 and 2023 out), with the all-years model reported;
- N of k1 restricted to the primary rows (stricter); `power_strict` as a
  reported number;
- k3 on `link.parquet`'s `money_share` (all towns) for the idea's "value
  paid to base towns";
- the realised-MDE rule (s4 k1), the precise-null rule (s4 k2) and the
  lead rule (s4 k3) from the idea's third criterion, with the larger of
  two clustered SEs;
- reais per t0 valid vote for reais per inhabitant; the co-partisan and
  town-government rows left out (accepted by the planner, above);
- `other_authors` (distinct other authors paying the town that year) as
  the count for the other-actors check;
- `self_repair: false` (no pipeline step), the budget and `end_by` 21
  days.

Builds dry-run: none needed (no build step). The gate's inputs were
profiled on the real build instead (above).
