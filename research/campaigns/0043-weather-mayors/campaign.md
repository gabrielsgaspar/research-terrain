---
id: "0043"
title: "Does the weather vote? Extreme rain or drought in the year before a municipal election and the mayor's party keeping the town, 2008-2024"
status: active  # set by the planner on 2026-12-08; decided under Gabriel's delegation of 2026-12-07; regular slot
idea: "0045"
owner: gabrielsgaspar
created: 2026-12-08
end_by: 2026-12-29
budget:
  max_tasks: 2
  max_explore_runs: 2
  max_pipeline_runs: 0
  max_model_jobs: 14
referee_not_applicable_ok: [R5]
self_repair: false
datasets: []
steps:
  # Gate: coverage, the placebo's validity and its honest-power MDE on the main-run rows
  - id: s1
    kind: task
    type: explore
    draft: drafts/s1.md
    allowed_paths:
      - explore/0045_weathervote_gate.py
      - tests/test_explore_weathervote_gate.py
    after: []
  - id: s2
    kind: explore_run
    script: 0045_weathervote_gate
    after: [s1]
    kill_rules:
      - id: k1
        says: "Coverage (idea 0045 k1, rows): fewer than 12,000 exploration-half winner rows of the 2004-2020 cohorts have the shock and a non-null party_wins_next (counted, no value read)"
        field: coverage.rows
        op: "<"
        value: 12000
        confirmed: true
      - id: k2
        says: "Coverage (idea 0045 k1, shocked rows): fewer than 2,500 of those rows have anyshock = 1"
        field: coverage.shock_rows
        op: "<"
        value: 2500
        confirmed: true
      - id: k3
        says: "Power at the gate (idea 0045 k2, R-POWER with margin): 2.8016 x the town-clustered SE of anyshock in the planned model fitted to the placebo outcome party_held_mayor_lag, on the same rows, is above 0.04 (0.8 x 0.05)"
        field: power.mde
        op: ">"
        value: 0.04
        confirmed: true
      - id: k4
        says: "Validity (idea 0045 k3): in that placebo fit, the anyshock coefficient has p below 0.05 (town clusters) and an absolute value of at least 0.025 (half the smallest effect worth knowing)"
        field: validity.fail
        op: "=="
        value: 1
        confirmed: true
      - id: k5
        says: "Some gate count, estimate, standard error or p-value is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
  # Main run: the planned model on the real outcome
  - id: s3
    kind: task
    type: explore
    draft: drafts/s3.md
    allowed_paths:
      - explore/0045_weathervote_main.py
      - tests/test_explore_weathervote_main.py
    after: [s2]
  - id: s4
    kind: explore_run
    script: 0045_weathervote_main
    after: [s3]
    kill_rules:
      - id: k1
        says: "Power at the main run (idea 0045 k4): the realised MDE, 2.8016 x the town-clustered SE of anyshock on party_wins_next, is above 0.05; the run is inconclusive and cannot count as a test"
        field: power.mde
        op: ">"
        value: 0.05
        confirmed: true
      - id: k2
        says: "Against the idea (idea 0045 k5): the 95% interval of the anyshock term (town clusters) lies inside (-0.05, 0.05), that is, the larger of its two ends in absolute value is below 0.05"
        field: main.ci_abs_max
        op: "<"
        value: 0.05
        confirmed: true
      - id: k3
        says: "Some primary estimate, standard error, p-value or interval end is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
---

# 0043: Does the weather vote?

## Question

If a town has a month of extreme rain, or a severe drought, in the twelve
months before a municipal election, does the chance that the mayor's party
keeps the town change? Down if voters blame the incumbent for damage they
did not cause, up if the incumbent gets credit for relief. Idea 0045
(`research/ideas/0045-weather-and-the-mayors-party.md`) fixes the rows
(the winner row of each town and cohort 2004-2020 in
`mayor_incumbency_panel`), the outcome (`party_wins_next`, the winner's
party, followed through mergers, wins at e = c + 4, elections 2008-2024),
the shock (`anyshock`: a month above the town's own 1981-2010 99th
percentile, or a 12-month standardised precipitation at or below -2.0, in
October of e-1 to September of e), the model (linear probability, town and
state x election effects, SE clustered by town), the placebo
(`party_held_mayor_lag`, decided before the shock) and the six kill
criteria. Exploration half only (decisions 0001 and 0011).

**Not post hoc (R-POSTHOC).** No record contrasts a mayoral outcome with a
rain or drought shock (idea 0045, "Not post hoc"). Rain was read against
deputies' speeches, money and votes (idea 0035, campaign 0036) and against
MUNIC instruments (idea 0036, campaign 0035), both precise nulls; the
incumbent party's re-election was read against money, never weather. The
idea's power check fitted the planned model to the placebo outcome and
printed only standard errors, counts and the placebo's base rate (0.30,
already in Paper 1's records). `party_wins_next` was not read.

**Active:** set by the planner on 2026-12-08 under Gabriel's delegation
of 2026-12-07, in a regular slot; campaign 0042 (post hoc) and campaign
0044 (idea 0046, rebuilding after rain) are the other two active
campaigns. The three share no path.

## Already known

Repository: ideas 0035 and 0036 (campaigns 0036 and 0035) read the same
CHIRPS shocks against deputies and MUNIC instruments, both precise nulls;
idea 0012 (campaigns 0014 and 0017) and Paper 1 read the incumbent party's
re-election against money; idea 0018 (parked) reads blame for the 2024 Rio
Grande do Sul floods at polling places in general elections; idea 0020
(parked) read adaptation in mayors' platforms. None contrasts a mayoral
outcome with weather. The candidate file
(`research/papers/idea-candidates-2026-12-08c.md`, C1) holds the novelty
check and its sources.

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| Drought declarations, election cycles and incumbents in the Northeast | explored (declarations, one region) | Cooperman (2022), Comparative Political Studies 55(7) (abstract); Bastos and Miller (2013), IDB WP 455 (abstract) |
| Rainfall shocks, vulnerability and votes for incumbent mayors | explored (Northeast, cisterns) | Bobonis, Gertler, Gonzalez-Navarro and Nichter (2022), AER (abstract) |
| Disasters and incumbent re-election elsewhere | explored (Italy: up; France: down) | Masiero and Santarossa (2021), EJPE (abstract); Morvan et al. (2024), Public Choice (abstract) |
| Declared disasters and party vote shares, Brazil 2012-2020 | partly explored (unverified) | Vieira (2025), USP dissertation, cited in idea 0020 |
| A national design with physical extreme rain and drought, all regions, five municipal elections 2008-2024, on the incumbent party keeping the town | new, as far as found | idea 0045, "Closest work" (searched 2026-12-08) |

## Read before this runs

- **Cooperman (2022)**, "(Un)Natural Disasters: Electoral Cycles in
  Disaster Relief", Comparative Political Studies 55(7): 1158-1197
  (abstract read): the closest work, on declarations in the Northeast.
  Not asked (planner run).
- **Masiero and Santarossa (2021)**, "Natural disasters and electoral
  outcomes", European Journal of Political Economy (abstract; the 0.070
  marginal effect from the authors' slides, unverified): the source of
  the 5-point bar. Not asked.
- **Bobonis, Gertler, Gonzalez-Navarro and Nichter (2022)**,
  "Vulnerability and Clientelism", AER (abstract read). Not asked.

## Steps and why

- **s1** (explore task): `explore/0045_weathervote_gate.py`. On the
  exploration half it computes the shocks from `rain_monthly.parquet`
  (the rules of `terrain.builds.rain_exposure`: the p99 of the 1981-2010
  months and `spi_like`), builds the main-run rows F (winner rows of the
  five cohorts with a shock and a non-null `party_wins_next`), counts
  them (k1, k2), and fits the planned model to the placebo outcome
  `party_held_mayor_lag` on F: its town-clustered MDE (k3) and its
  coefficient and p-value (k4). It reads `party_wins_next` only for
  whether it is null; no value of it enters any number.
- **s2** (run): dies on k1-k5; s3 and s4 are then skipped.
- **s3** (explore task): `explore/0045_weathervote_main.py`. The idea's
  model, `party_wins_next ~ anyshock | town + state x election`, town
  clusters, on the same rows F with the same shock code. Reported only
  (the idea's declared secondaries): extreme rain and drought as separate
  terms; the Northeast against the rest; rows whose winner could run again
  (`finalist_eligible`) against the rest; each election apart; the count
  of extreme months (0-3); competition at e (number of mayoral candidates
  and their effective number, `politics_panel`); the state-clustered SE.
- **s4** (run): dies if the realised MDE is above 0.05 (inconclusive), if
  the 95% interval lies inside (-0.05, 0.05) (against the idea), or if a
  number is not finite.

**No new build.** `mayor_incumbency_panel`
(`data/manifests/build/mayor_incumbency_panel.json`), `rain_exposure`
(`data/manifests/build/rain_exposure.json`) and `politics_panel`
(`data/manifests/build/politics_panel.json`) are on main. The 12-month
shocks are computed inside the two explore scripts, so no build path and
no `data/catalog.yaml` entry is touched.

Choices set now, before any outcome (flagged so the reviewer sees them):

- **One row set for the gate and the main run.** F is the main run's rows
  (shock and `party_wins_next` both known), and the gate fits the placebo
  on exactly F with the main model's effects and clustering (lesson of
  2026-12-08, idea 0041: the gate's power must come from the exact model on
  the same rows). The idea's pre-check used the 13,341 rows with the
  placebo and the shock; F drops the 5 whose town had no election at e.
- **The shock's nulls.** A town with any month without data in
  `rain_monthly.parquet` has no p99 and no shock (the rule of
  `exposure_rows` in the build); its rows leave F and are counted.
- **The window.** Months October of e-1 to September of e, both included
  (12 months; the first round is in early October).
- **The reading when two rules meet.** If the interval lies inside
  (-0.05, 0.05) and p is below 0.05 (possible only for an estimate of
  about 0.023-0.028 in absolute value at the profiled SE), the kill rule
  wins: the reading is "against" (an effect smaller than the 5 points
  worth knowing). `main.reading` is "against", else "effect" if p < 0.05,
  else "undecided".
- **Northeast.** The nine states MA, PI, CE, RN, PB, PE, AL, SE and BA
  (IBGE's region), as Cooperman (2022) defines the drought-relief region.

## Kill rules and why

Power (idea 0045, "Power pre-check"): smallest effect worth knowing,
**5 percentage points** on the chance the incumbent party keeps the town
(a sixth of the 0.30 base rate; below the 7-point earthquake effect of
Masiero and Santarossa 2021). MDE at 80% power, 5% two-sided (2.8016 x SE,
decision 0007), from the planned model fitted to the placebo outcome on
the same rows: 0.0322, margin 0.64 (at most 0.8 passes).

Profile before filing (note N018; 2026-12-08, run by the designer on the
exploration-half files `mayor_incumbency_panel/ca9d009aa3ce9e02` and
`rain_exposure/38cf32cb2cceabf5`, SHA-256 checked against the manifests;
`party_wins_next` read only for whether it is null; the placebo fit's SE
printed, never its coefficient):

- Winner rows of the five cohorts: 13,341 (no town with two winners).
  Rows with no shock: 0 (one town has a month without data; it has no
  winner row). Rows with a null `party_wins_next`: 5.
- **F: 13,336 rows in 2,780 towns, 3,327 with `anyshock` = 1** (bars
  12,000 and 2,500). By election 2008-2024: 2,695, 2,624, 2,667, 2,669,
  2,681 rows; anyshock shares 0.172, 0.131, 0.286, 0.261, 0.396.
- Cells: 130 state x election cells (26 states; at least 7 rows each),
  24 of them without variation in `anyshock` (they add no information
  and no non-finite value); no town with a single row (4.80 rows per town).
- Reported splits have rows (N016): Northeast 4,351 rows (763 shocked);
  `finalist_eligible` true 9,457 rows, null 3; extreme months 0, 1, 2,
  3 or more: 11,576, 1,439, 221, 100 rows.
- **k3:** town-clustered SE of anyshock on the placebo 0.01148, **MDE
  0.0322, margin 0.643** against the bar 0.04 (the idea's 0.0322
  reproduced). State-clustered SE 0.00773.

The rules:

- **s2 k1** `coverage.rows < 12000` and **s2 k2**
  `coverage.shock_rows < 2500`: the idea's k1, its two bars, counted on F.
- **s2 k3** `power.mde > 0.04`: the idea's k2 on F (0.8 x 0.05).
- **s2 k4** `validity.fail == 1`: the idea's k3. The script writes 1 when
  the placebo coefficient has a town-clustered p below 0.05 and an
  absolute value of at least 0.025. Rain after a vote cannot change it, so
  a failure says shocked towns differ from others. Under a valid design it
  stops at most 5% of the time, and less with the size bar: at the
  profiled SE, 0.025 is 2.2 SEs (about 3%).
- **s2 k5**, **s4 k3**: the library rule `finite`. At the gate it also
  guards k3, which would otherwise pass a non-finite MDE.
- **s4 k1** `power.mde > 0.05`: the idea's k4, the realised MDE with town
  clusters. Above 0.05 the run is inconclusive and cannot count as a test.
- **s4 k2** `main.ci_abs_max < 0.05`: the idea's k5. The 95% interval is
  b ± 1.959964 x the town-clustered SE; it lies inside (-0.05, 0.05)
  exactly when the larger absolute end is below 0.05.

The idea's "effect" reading (p below 0.05, two-sided, sign reported) is no
kill rule; s4 writes it as `main.reading`.

**R-RULES.** Every rule and threshold is the idea's, set on 2026-12-08 by
the worker w-ideas7 before any outcome was contrasted with a shock, and
decided by the planner under Gabriel's delegation of 2026-12-03 (extended
2026-12-05). Read before filing: the placebo's SE and base rate (the
idea's pre-check, reproduced here), and counts. The placebo coefficient
that k4 reads has not been printed by anyone. No rule is set after
seeing. The one p-value rule (k4 of s2) carries a size bar.

**Overlap with campaigns 0042 and 0044.** Campaign 0044 (idea 0046) reads
the same CHIRPS shocks against town spending; this campaign reads them
against the mayor's party. Neither reads the other's outcome or run
records, and no rule can change after the other runs. A reader should not
treat a shared shock year as two independent pieces of evidence about the
weather itself. Campaign 0042 reads amendments and shares no data
column read here.

## Budget and why

`budget.py` (2026-12-08) suggests 2 tasks, 2 runs and 14 model jobs
(2 tasks x 7, the 90th percentile).

- `max_tasks` 2, `max_explore_runs` 2, `max_pipeline_runs` 0: the four
  steps; no data step.
- `max_model_jobs` 14: as suggested; two tasks with a fix round each
  (campaign 0040's main task needed three).
- `end_by` 2026-12-29: 21 days, as campaigns 0040-0042.
- `self_repair: false`: there is no pipeline step.

Forks: none (planner's brief, 2026-12-08). The idea lists no variants;
its secondaries (rain and drought apart, regions, eligibility, elections,
intensity, competition, state clusters) are reported in s3 instead.

## New data

None. The three datasets are built and on main; the 12-month shocks are
computed inside the explore scripts. No identifier is read:
`mayor_incumbency_panel` holds no CPF or título (they never leave its
build's memory), `politics_panel` holds counts per town, and
`rain_exposure` is rain per town and month.

## What would change the plan

- **s2 k1 or k2 met:** a read or join failed (the profile has 13,336 rows,
  3,327 shocked); fix the script.
- **s2 k3 met:** the placebo SE on F is far above the profile's 0.0115;
  the rows or effects differ from the idea's. Fix the script; the design
  is not changed on this half.
- **s2 k4 met (validity):** shocked towns already differed in keeping the
  mayoralty before the shock: the weather is not as good as random given
  the town and the state-election cell (for example, drought-prone towns
  with a persistent politics). The idea goes to `parked`; a redesign
  would need its own check.
- **s4 k1 met (inconclusive):** the realised SE is more than about 1.55
  times the profile's; pooling more elections is not possible on this
  panel. The idea goes to `parked`.
- **s4 k2 met (against the idea):** the weather of the year before the
  vote moves the incumbent party's chance by less than 5 points either way.
  With the 0046 result, that is the paper's "local democracy absorbs
  climate shocks" section. The idea goes to `dead` as a test.
- **s4 survives with p below 0.05:** the sign says punishment or reward;
  the Northeast and drought rows, reported only, show where. A line for a
  confirmation-half registration (Gabriel's step), with this campaign
  listed as tried.

## Provenance

Decided by the planner under Gabriel's delegation of 2026-12-03, extended
2026-12-05 and 2026-12-07 (brief w-weathercamp, 2026-12-08):

- the claim, prediction, rows, outcome, shock, window, model, clustering,
  the placebo, the 5-point bar, the 0.8 margin and the six kill criteria,
  all as fixed in idea 0045 on 2026-12-08;
- a gate step (coverage, the idea's validity rule, the honest-power MDE
  on the gate rows with the margin, finite) then the main run (realised
  MDE, against the idea, finite); thresholds exactly as in the idea;
  declared secondaries reported only;
- not post hoc; no new build; forks: none;
- status `active`, set by the planner on 2026-12-08 under Gabriel's
  delegation of 2026-12-07, in a regular slot.

Suggested by the designer (w-weathercamp), within the brief:

- the profile before filing (above);
- F as the one row set of both steps, the shock's null rule, the window's
  ends, the precedence of the "against" reading over "effect" when both
  hold, and the Northeast's nine states;
- `validity.fail` as an integer field and `main.ci_abs_max` for the
  interval rule, the shapes of campaigns 0040 and 0042;
- the reported lines as interaction terms in the pooled model (each
  election apart, region, eligibility), so every line keeps the town
  effects;
- `referee_not_applicable_ok: [R5]` (the gate fits the placebo, so R4
  applies), the budget and `end_by` 21 days.

Design counts read by the designer on 2026-12-08 from the
exploration-half derived files (`profile.py` in the worker's scratchpad,
`/tmp/claude-1000/s/084868770828/scratchpad/w-weathercamp/`; counts, null
counts and the placebo SE only, no coefficient printed, no value of
`party_wins_next` read).

Builds dry-run: none needed (no build).
