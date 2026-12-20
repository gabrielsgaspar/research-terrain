---
id: "0052"
title: "Audit memory: do towns that CGU drew for a random audit in 2003-2015 later get less of their amendment money as unmonitored Pix, 2020-2024?"
status: proposed
created: 2026-12-19
updated: 2026-12-20
datasets:
  - cgu_amendments
  - municipalities
  - ibge_population_annual
  - transferegov_pix_plans
  - cgu_audits
  - audit_lottery_towns
kill_criteria:
  - "Counts (gate, part 1; cannot run until the list of drawn towns is acquired): fewer than 900 exploration-half towns ever drawn in CGU's draws 1-40, or fewer than 1,600 exploration-half towns eligible in every draw used and never drawn. Counts only. Set 2026-12-19 from no data; decided by the planner under Gabriel's delegation of 2026-12-03 (extended 2026-12-05 and 2026-12-07)."
  - "Power (gate, part 2, R-POWER with margin): the SD of the town's 2020-2024 Pix share over all exploration-half towns with individual-amendment money, computed with no audit list in the repository, is above 0.287; equivalently the MDE at the assumed design, 2.8016 x SD x sqrt(1/975 + 1/1785), is above 0.032 (0.8 x 0.04). Set 2026-12-19 before any town-level Pix share was computed by anyone. Same delegation."
  - "Any gate number a rule reads is not a finite number (the library rule `finite`)."
related: ["0049", "0041", "0038", "0028"]
---

# 0052: Audit memory

Worker of the planner run of 2026-12-19 (run issue #1034). Candidate C4 of
`research/papers/idea-candidates-2026-12-19.md` ("Random audit history and
the demand for unmonitored money"), verdict GATE FIRST. Decided by the
planner under Gabriel's delegation of 2026-12-03 (extended 2026-12-05 and
2026-12-07). The question of the run is Gabriel's (2026-12-19): what does
removing oversight from a transfer do?

**Status in one line: gate first, part 2 only until the list is acquired.**
No campaign. The list of drawn towns is not in the repository, so the
design below cannot be run, and part 1 of the gate cannot be run either.

## Question

From 2003 to 2015 the federal audit office (CGU) drew towns by lottery and
audited how they spent federal money. Since 2020 a federal legislator can
send individual amendment money to a town as Pix (transferência especial,
EC 105/2019): it lands in the town hall's account with no project, no
agreement and weak audit. Do towns that were drawn for an audit get, five to
twenty-one years later, a smaller share of their individual amendment money
in that unmonitored form?

## Claim

If the idea is right, a past random audit leaves a lasting preference for
money that comes with a paper trail: ever-drawn towns have a Pix share at
least 0.04 lower than towns that were eligible and never drawn.

## Why an economist outside Brazil would care

Random audits are the best-identified anti-corruption tool in the
literature, and their long-run effect on how governments choose
instruments is unknown. If audited towns later shift away from unmonitored
money, monitoring has a memory; if not, its effect is bought audit by
audit.

## Prediction (declared before any share is compared by audit history)

- **Primary.** b < 0: ever-drawn towns have a lower Pix share than towns
  eligible in every draw and never drawn.
- **Reading of a main run (R-READ):** *supports* if the whole 95% interval
  of b is below -0.04; *against* if the whole interval is above -0.04;
  *undecided* otherwise. The bar is restated from the gate's mean before
  any main run (see "Smallest effect worth knowing").
- Honest prior: small or zero. See "Weak points".

## Design (fixed 2026-12-19; R-RULES)

- **Unit:** town, exploration half only (decisions 0001 and 0011), all
  states.
- **Treatment:** ever drawn in CGU's draws 1-40 (2003 to February 2015).
  From August 2015 the selection was no longer random (press reports), so
  later rounds do not count.
- **Comparison:** towns eligible in every draw used and never drawn, within
  state (the draws were stratified by state: to verify) and population
  class. Eligibility: towns up to 500,000 inhabitants, capitals excluded
  (press reports of 2009; J-PAL summary); lower caps in the first draws (to
  verify by round).
- **Outcome 1 (primary):** the town's Pix share = Pix reais / all
  individual-amendment reais paid to the town government, payment months
  2020-01 to 2024-12. From CGU payments (`cgu_amendments`), by the rules of
  `pix_landing_panel` ("Payments" in its contract), imported, not copied:
  individual amendments are the types starting "EMENDA INDIVIDUAL"; Pix is
  such a type containing "TRANSFERENCIAS ESPECIAIS"; the recipient town is
  matched by state and name; the town government is a `Natureza Jurídica`
  of the municipality or one of its bodies. Refunds are summed with the
  rest and a town sum below 0 is set to 0. A town with no such money has no
  share and is left out (counted).
- **Outcome 2, reported:** current share of Pix plan value and share of
  plans impeded (`transferegov_pix_plans`, `plan_status`).
- **Model:** share ~ drawn | state x population class, robust errors. The
  gate's MDE uses the simpler difference in means, which is conservative
  if the cells explain any of the spread.
- **Why credible:** the draw is a lottery. Drawn towns differ in nothing
  else by design, which no other candidate of the screen can say.

## Smallest effect worth knowing, stated first (R-POWER)

**0.04 in the Pix share:** 8% of a mean share of about 0.5. The 8% is Avis,
Ferraz and Finan's (2018) effect of a past audit on later corruption
(search result). The mean share 0.5 is an assumption: no record holds the
town-level Pix share. The gate reports the mean, and 8% of it
(`power.bar_restated`), so that the planner restates the bar in share
points before any main run. The gate's own rule reads 0.04.

## MDE (80% power, 5% two-sided; decision 0007)

`se_diff_means(sd, 975, 1785)` (`src/terrain/power.py`), times 2.8016. The
counts are assumptions of the screen, by halving (decision 0011): about 975
drawn and 1,785 eligible never drawn in the exploration half (5,570 towns
less about 65 not eligible, less Avis, Ferraz and Finan's 1,949, halved).
No record holds the spread of the Pix share, so the SD is an assumption
too. The screen's table:

| SD of the town's Pix share | SE | MDE | Against 0.04 |
| --- | --- | --- | --- |
| 0.50 (the bound for a share) | 0.0199 | 0.056 | 1.39x |
| 0.35 | 0.0139 | 0.039 | 0.98x |
| 0.30 | 0.0119 | 0.033 | 0.84x |
| 0.25 | 0.0100 | 0.028 | 0.70x |

It passes with margin only if the SD is at most 0.287. **Not settled:** a
share with many towns at exactly 0 or 1 can have an SD near 0.4, which
fails. That is what part 2 of the gate measures.

## The gate

No contrast is read in either part.

1. **Counts** (needs the list; not written): the number of exploration
   towns ever drawn in draws 1-40 and of exploration towns eligible in
   every draw and never drawn. Bar: at least 900 and 1,600.
2. **Spread** (`explore/0052_pixshare_gate.py`; runs from main in the
   Explore workflow, after the build `town_individual_amendments`; no new
   acquire): the SD of the town's 2020-2024 Pix share
   over all exploration towns, computed before the audit list is joined,
   and its mean. Bar: SD at most 0.287 (`power.margin` at most 0.8). It
   also reports the towns with and without money, the percentiles, the
   share of towns at exactly 0 and 1, the same by 2019 population class,
   the share over every recipient located in the town, and the SD within
   state and within state and population class (all reported only).

R-POWER asks for an MDE from non-outcome inputs. Pix did not exist before
2020, so the share has no pre-period. Part 2 therefore reads the outcome's
pooled spread, with no treatment in the repository: it cannot show or hint
at the contrast. The record says so.

If part 2 fails, the idea is parked without acquiring anything. If it
passes, the next step is an owner acquire of the list, then part 1.

## Weak points, stated now

1. **The audits are 5 to 21 years older than the money**, and mayors
   changed. The 8% was measured a few years after the audit, so the true
   bar may be lower than 0.04, and then the design is underpowered whatever
   the gate says.
2. **Deputies and senators, not towns, choose the instrument.** A town's
   wish shows only through requests. A null would not separate "audits
   have no memory" from "towns have no say".
3. **The list of drawn towns is not acquired.** Each draw's towns are in
   CGU's convening portarias and reports on gov.br/cgu ("edições
   anteriores"), and in the replication files of Avis, Ferraz and Finan
   (2018) and Colonnelli and Prem (2022) (to verify that they are open).
   CGU is not yet a publisher in `data/approved-publishers.yaml` for this
   list; an owner acquire would be needed. The list holds town names only,
   no person.
4. **Eligibility caps changed by round**, so "never drawn" must be defined
   on towns eligible in every round used.
5. **The counts 975 and 1,785 are assumptions.** As recalled from the
   paper, 2,241 audits over 40 lotteries to February 2015: to verify. An
   ENAP monograph counts 1,871 towns by the 33rd draw (2010; search
   result).
6. **The measure.** The share counts payments, not commitments. It covers
   individual amendments of every author: the CGU type does not separate
   deputies from senators, and the gate reads no author field. The screen
   wrote "deputies' individual amendment money"; separating the houses
   needs the author link of `amendments_panel` and would be a build.
   Money paid to charities, hospitals and firms located in the town is
   left out of the primary share and reported apart. Rows whose recipient
   CGU does not name (mostly Pix of national or state-wide amendments) have
   no town and are in neither share.

## Not post hoc

No record on main holds a town-level Pix share or relates audits to
anything. Ideas 0028, 0038, 0041 and 0049 use Pix by deputy and town or by
town and month, never by audit history.

## Closest work (the screen's search of 2026-12-19; search results only)

Ferraz and Finan (2008, *QJE*; 2011, *AER*): audits, voters and
re-election incentives. Avis, Ferraz and Finan (2018, *JPE* 126(5):
1912-1964): past audits cut later corruption by 8% and raise legal action
by 20%. Colonnelli and Prem (2022, *Review of Economic Studies* 89(2):
695-732): firms after audits. Lauletta, Rossi and Ruzzier on audits and
hiring (to verify). None reads later transfers by instrument. New: audit
history against the choice of unmonitored money. No PDF was opened and
none of these is in `research/references/` yet.

## Data needed

- On main: `cgu_amendments` (payments), `municipalities`,
  `ibge_population_annual`, `transferegov_pix_plans`. No build: the gate
  reads the CGU file and restricts to the exploration half as soon as each
  row has a town code.
- Not on main: the list of towns drawn in draws 1-40, with the draw and the
  eligibility cap of each round.

## Status

- 2026-12-19: proposed. Gate first, part 2 only until the list is acquired.
  No number has been computed.

## Log

- Candidate table: `research/papers/idea-candidates-2026-12-19.md` (C4).
- 2026-12-19: idea file, `explore/0052_pixshare_gate.py` and its tests
  (owner branch; no run yet).
- 2026-12-19: the first Explore run of part 2 stopped before any number:
  the script opened the CGU zip under `data/raw/`, which no exploration
  account can read (decision 0011). Fixed by design, not by access: the
  owner build `town_individual_amendments`
  (`data/contracts/town_individual_amendments.md`) writes the payments per
  town and year for exploration-half towns only, and the script now reads
  only `data/derived/`: that table, `municipalities` and, for the 2019
  population classes, the `population` column of `function_spending_panel`
  (the raw IBGE table is no longer read). Same payment rules, same
  results keys. Next: run the build (stage build, target
  `town_individual_amendments`), then the Explore run.
- 2026-12-20: the list is acquired (`cgu_audits`, CGU's open file of audits: town names,
  no codes, one row per report, edition `001` to `040` for the draws). Written, not yet
  run: the owner build `audit_lottery_towns` (`data/contracts/audit_lottery_towns.md`;
  stage build, target `audit_lottery_towns`), which matches the names to municipalities
  and writes exploration-half towns only, and part 1 of the gate,
  `explore/0052_lottery_gate.py`: counts only, no outcome read. Its eligibility rule (not
  a capital, 2019 population at most 500,000) is an assumption, stated in the record; the
  real rules by draw are still not verified. No number has been computed.
- 2026-12-20: the gate passed, both parts. Part 2, run 50567427944
  (`research/explore-runs/0052/50567427944.md`): share mean 0.6388, SD 0.2418 (bar at
  most 0.287). Part 1, run 50609968404 (`research/explore-runs/0052/50609968404.md`): 974
  drawn and 1,777 never-drawn eligible exploration towns (bars 900 and 1,600); drawn
  towns are larger (ln 2019 population difference 0.19), which is why the main run
  compares within state x population class. Neither run read a contrast.
- 2026-12-20: the main run is written, not yet run: `explore/0052_audit_main.py`. Its
  estimate and bar were fixed before any contrast was read by anyone: b on drawn in OLS
  of the Pix share on drawn with state x 2019 population class fixed effects, HC1
  errors, towns of single-kind cells dropped and counted; bar 0.04 in absolute value.
  The reading is two-sided (R-READ): "supports" if the whole 95% interval is outside
  [-0.04, 0.04] on one side, "against" if it is inside (-0.04, 0.04), "undecided"
  otherwise. This replaces the one-sided wording of "Prediction" above (b < 0 is still
  the idea's expected sign; the record gives the side of the interval). Everything else
  in the script is reported, not tested.
