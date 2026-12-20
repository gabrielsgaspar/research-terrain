---
id: "0051"
title: "Do promises become budgets? The winner's platform against the loser's, in close mayoral races"
status: dead
created: 2026-12-19
updated: 2026-12-20
datasets:
  - platform_docs
  - function_spending_panel
  - tse_candidates
  - tse_results
kill_criteria:
  - "Power (pre-check, R-POWER with margin): on the placebo outcome (the change in function shares over the four years before the election), the MDE of the transmission term is above 0.08 (0.8 x 0.10). Set 2026-12-19 from no data, by the planner under Gabriel's delegation of 2026-12-03 (extended 2026-12-05 and 2026-12-07)."
  - "Measure (pre-check, official data only): across towns, the incumbent-year platform emphasis of a function has a rank correlation below 0.10 with that function's budget share in the same town, for the five largest functions pooled. The dictionary would then not measure spending priorities. Same date and delegation."
  - "Novelty: the draft of Le Pennec and Ferraz, 'Promises and Policies: Evidence from Brazilian Mayors', already runs the winner-minus-loser contrast in close races on budget shares. Only Gabriel can get and read the draft."
  - "Any estimate or standard error a rule reads is not a finite number (the library rule `finite`)."
related: ["0012", "0050"]
---

# 0051: Do promises become budgets?

Scout run of 2026-12-19 (issue #1036), theme "words". Filed as proposed:
no campaign. It waits behind idea 0050, whose build (`platform_docs`) it
reuses, and behind a power pre-check.

## Claim

When two candidates for mayor put different weight on policy areas in
their filed platforms, the budget moves toward the winner's weights: of a
gap of 10 points in the share of a platform given to an area, at least 1
point shows up in that area's share of spending over the term.

## Why economists would care

Lee, Moretti and Butler (2004) asked whether voters affect or elect
policies, using parties. Here both candidates state priorities in the same
official units as the budget, so the question becomes a number: the share
of a stated gap in priorities that reaches spending. A precise zero would
say that Brazilian mayoral elections choose people, not budgets.

## Prediction

Written 2026-12-19, before any platform was matched to a budget.

- Transmission b >= 0.10 in close races, with the 95% interval above
  zero. An interval inside (-0.10, 0.10) counts against the claim. Honest
  prior from the literature: small or zero. Brazilian budgets are rigid
  (floors of 25% on education and 15% on health), the left-mayor effect on
  the social share is 0.6 points (Gouvêa and Girardi 2021), and Freitas
  (2026) bounds ideology effects on floored functions at 5 to 8%.
- The placebo (the change in shares before the election) is zero.

## Closest work

Literature check of 2026-12-19 (web and Consensus; abstracts and snippets
only, no PDF could be opened; none in `research/references/` yet).

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| Platforms of Brazilian mayors predict their policies | **circulating: the closest paper** | Le Pennec and Ferraz, "Promises and Policies: Evidence from Brazilian Mayors" (seminars in 2026): 46,000 platforms, 16,000 mayors; platforms predict policy; by its abstract the link is not shown to be causal |
| Pledges are mostly fulfilled | published, other countries, hand-coded | Thomson et al. (2017); Budge and Hofferbert (1990) and the King and Laver critique |
| Party of the mayor and budget composition, close races | published, Brazil: small or zero | Gouvêa and Girardi (2021); Freitas (2026) |
| Promises and voters | published, experiment | Cruz, Keefer, Labonne and Trebbi (2024) |
| Winner's minus loser's emphasis in close races against later budget shares | not found in about ten searches | new only if Le Pennec and Ferraz do not do it |

**Strongest objections.** (1) Le Pennec and Ferraz have the data, the
question and a head start; the only open ground is the causal contrast.
(2) Marshall (2024): a close-race contrast on a candidate trait picks up
everything that goes with the trait; here the "trait" is the platform gap,
so the estimate is the effect of electing the candidate who wrote more
about an area, not of the words. That is the Lee-Moretti-Butler object and
must be said plainly. (3) Rigid budgets leave little to move.

## Measure (no labels)

A dictionary built by code from official text only: the names of the 28
functions and their subfunctions in Portaria MOG 42/1999 (the same
classification as `function_spending_panel`), tokenised like
`terrain.aitext`. A platform's emphasis on a function is the share of its
function-word hits that fall on that function. Validation against official
data only: an incumbent's platform emphasis against the town's own budget
shares that year (second kill rule). No hand label, no model label.

## Design

Exploration half. Races of 2016 and 2020 (terms 2017-2020 and 2021-2024)
whose top two candidates both have platform text. For each race, one of
the two is drawn as candidate A by a hash of the candidacy number. For
function f: D = emphasis of A minus emphasis of B. Outcome: the mean
budget share of f over the term minus its mean over the four years before.

`outcome ~ A_wins x D + D + margin terms | function x year`, races within a
bandwidth, errors clustered by town. b is the coefficient on `A_wins x D`.
The placebo replaces the outcome by the change over the previous term.

## Power (R-POWER)

Smallest effect worth knowing: b = 0.10 (planner's choice: with a typical
gap of about 5 points, b = 0.10 moves a share by 0.5 points, the size of
the known left-mayor effect; below that, platforms do not matter for
budgets in any sense a reader would care about).

Not computable from records on main: the spread of D and of the outcome
are unknown. For scale only, with guesses (SD of D 5 points, SD of the
outcome 2 points, 1,500 effective close races, ten functions pooled with
within-race correlation), the SE of b is near 0.01 and the MDE near 0.03,
which would pass 0.08. The guesses can be wrong by a factor of three, and
dictionary noise shrinks b. **Not settled.** The pre-check fits the
planned model on the placebo outcome and reads 2.8 x its SE (first kill
rule). No build is needed beyond `platform_docs`.

## Not post hoc

No record on main relates platform content to budget shares.

## Data needed

`platform_docs` (idea 0050's build, once merged and run),
`function_spending_panel`, `tse_results`, `tse_candidates`: all built or
in flight. The Portaria 42 list is public text, to be added under
`data/reference/` with its source.

## What would kill it

The three kill criteria above. The novelty one is the binding one: this is
worth a campaign only after someone reads the Le Pennec and Ferraz draft.

## Status

- 2026-12-19: proposed. Planner's view: not yet a paper; the outside
  option (a working paper with the same corpus) is strong and the expected
  effect is small.
- 2026-12-20: the pre-check ran (run 50568690335, exploration half, no
  outcome after an election). Power: passed. MDE 0.074 with races of 2020
  (739 races within 0.10), 0.053 projected with both years, limit 0.08.
  Placebo: b -0.047 (SE 0.026), interval -0.099 to 0.004; it holds zero,
  barely, and at bandwidth 0.20 it does not (-0.089 to -0.011). Validity:
  **failed**. Rank correlation 0.061, minimum 0.10. Reading by the rule
  set before the run: **stop** (second kill criterion met). The scout's
  view, written after the run and so post hoc: the failure is of the word
  list, which uses the official words only, not of the design. A better
  list would be a new measure with a new rule, not a rescue of this one.
  Front-matter status left for Gabriel, who asked on 2026-12-20 that the
  idea not be dropped before this run.
- 2026-12-20: **dead**, by its own second kill criterion (validity 0.061
  against a minimum of 0.10, run 50568690335). Gabriel, shown the result,
  told the scout to follow its recommendation. A new word measure would be
  a new idea with its own rule fixed in advance.

## Log

- 2026-12-19: filed by the scout run (#1036).
- 2026-12-20: Gabriel chose to keep the idea and run the cheap pre-check,
  with no campaign. Added the official list of budget functions
  (`data/reference/budget_functions_portaria42.json`) and
  `explore/0051_promises_power.py`. The script fixes, before any run: the
  word-list rule, 20 hits per platform, functions with 1% of the budget or
  more, bandwidth 0.10, and the model with every term multiplied by D. The
  accounts start in 2013, so the placebo exists for races of 2020 only;
  the MDE for both years is a projection. The validity check uses every
  platform, not only the sitting mayor's (re-election is marked only up to
  2016). No outcome after an election is read.
