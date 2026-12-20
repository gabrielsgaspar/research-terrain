---
id: "0049"
title: "When the money lands: is the unmonitored real spent through procurement waivers? Town-month commitments by procurement mode after Pix payments, 2020-2025"
status: parked
created: 2026-12-19
updated: 2026-12-20
datasets:
  - cgu_amendments
  - mides_commitment_counts
  - municipalities
  - ibge_population_annual
  - transferegov_pix_plans
kill_criteria:
  - "Coverage of the mode label (gate, k1): fewer than 4 MiDES states are kept, where a state is kept if, in every year 2019-2025 in which its exploration-half towns report commitments, at least 10% of their commitment value has class waiver or competitive and at least 1% has class waiver. Set 2026-12-19 before any MiDES procurement-mode value was read by anyone; decided by the planner under Gabriel's delegation of 2026-12-03 (extended 2026-12-05 and 2026-12-07)."
  - "Coverage of the treatment (gate, k2): fewer than 600 exploration-half towns of the kept states have a month with a Pix payment among their fit rows of 2020-2025. Same date and delegation."
  - "Power at the gate (k3, R-POWER with margin): the placebo MDE of D at 2020-2024 prices, 2.8016 x 1.33 x the town-clustered SE of the sum of the nine Pix terms k = 0..8 from the planned model fitted with each town-month's excess waiver spending of 60 months earlier (2015-2019) in place of its own and the real Pix and tied payments of 2020-2024, is above 0.08 reais per real (0.8 x 0.10). 1.33 is the IPCA factor from 2015-2019 to 2020-2024 prices, the one ideas 0028 and 0041 used. Same delegation; the factor was put into the rule on 2026-12-19 in the planner's review of PR #1041, before any number was seen."
  - "Anticipation (main run, k4): the sum of the three lead terms of Pix (k = -3..-1) is above 0.10 in absolute value with p below 0.05 (two-sided, town clusters): excess waiver spending moves before the money lands, so payment timing is not as good as random within a town. Same date and delegation."
  - "Any gate number or primary main-run estimate, standard error, p-value or bound is not a finite number (the library rule `finite`)."
related: ["0028", "0041", "0034", "0012", "0038"]
---

# 0049: When the money lands

Design worker of the planner run of 2026-12-19 (run issue #1034). Decided by
the planner under Gabriel's delegation of 2026-12-03 (extended 2026-12-05
and 2026-12-07). The question of the run is Gabriel's (2026-12-19): what
does removing oversight from a transfer do?

## Claim

Pix amendments (transferências especiais, EC 105/2019, in force 1 January
2020) reach the town hall's account with no project and no agreement; tied
transfers need one. If oversight before the money is paid is what keeps
purchases competitive, then in the months after a Pix payment lands the
extra spending is committed through waivers of tender (dispensa,
inexigibilidade) rather than competitive tenders, more than the town's own
usual mix.

## Why an economist outside Brazil would care

Rules against discretion in transfers (earmarks, constituency funds, block
grants versus project grants) are justified by the fear that unmonitored
money is spent with less competition, but there is almost no evidence that
follows the same recipients' procurement around the arrival of unmonitored
money. The procurement literature shows discretion can help or hurt
(Bandiera, Best, Khan and Prat 2021; Coviello, Guglielmo and Spagnolo 2018;
Decarolis et al. 2020; Szucs), so the sign is open.

## Prediction (declared before any procurement-mode value is read)

- **Primary.** D > 0: per real of Pix paid to the town government, the
  town's waiver commitments rise in the nine months from the payment month
  by more than its usual waiver share of the extra procured spending.
- **Reading of the main run, by code (R-READ, Gabriel's rule for this run,
  PR #1035):** *supports* if the whole 95% interval of D is above 0.10;
  *against* if the whole interval is below 0.10; *undecided* otherwise. The
  main run reports its realised MDE and is not killed on it: power rules
  belong to the gate.
- The sign is open in the literature. A negative D (the Pix real is spent
  more competitively than the town's usual mix) is plausible by law: at
  least 70% of Pix must be capital spending, and works usually need a
  tender. It reads *against*.

## Design (fixed 2026-12-19, before any outcome is read; R-RULES)

- **Unit:** town x month. Towns: exploration half only (decisions 0001 and
  0011), in the MiDES states CE, MG, PB, PE, PR, RJ, RS, SC, SP. Months
  2019-01 to 2025-12. **Fit rows:** town-months in which the town reports
  any commitment in MiDES.
- **Treatment.** P_it: Pix reais (individual amendments paid as
  transferências especiais) paid to the town government in month t, per
  inhabitant of that year. T_it: other individual-amendment payments to the
  town government in month t (tied money), per inhabitant. Both from CGU
  payments (`cgu_amendments`), with the payment rules of `amendments_panel`
  and `amendments_monthly` (payment month, individual amendments, Pix =
  the type names "TRANSFERENCIAS ESPECIAIS", recipient town by state and
  name) and the town-government rule of `rp9_panel` (`Natureza Jurídica` is
  the municipality or one of its bodies). All authors together; no author
  name or code is read.
- **Outcomes,** reais per inhabitant committed in the month, by the
  procurement-mode label of the commitment (`modalidade_licitacao` of
  `basedosdados.world_wb_mides.empenho`, an official field of the state
  audit courts; R-OFFICIAL, no model label). The label is upper-cased and
  stripped of accents, then: **W, waiver**, if it contains DISPENSA or
  INEXIG; else **C, competitive**, if it contains PREGAO, CONCORRENCIA,
  TOMADA, CONVITE, CONCURSO, LEILAO, the word RDC or "REGIME
  DIFERENCIADO"; else **O**, everything else (no tender applies, blank,
  other). The mapping is fixed here and in the build; the gate reports
  every distinct label with its class, per state, counts only.
- **Town mix:** omega_i = W / (W + C) of town i summed over 2015-2019 (the
  state's value-weighted mean where a town has none).
- **Primary outcome:** y*_it = (1 - omega_i) W_it - omega_i C_it, the
  waiver spending in excess of the town's usual mix.
- **Model:** y*_it = sum_{k=-3..8} beta_k P_{i,t-k} + sum_{k=-3..8} gamma_k
  T_{i,t-k} + town effects + state x month effects, errors clustered by
  town (`pyfixest.feols`).
- **Primary estimate:** D = sum_{k=0..8} beta_k, in reais of excess waiver
  spending per real of Pix. If a share pi of the Pix real is procured
  within nine months with waiver share s, D = pi x (s - omega). So if the
  whole real is procured and its waiver share is 20 points above the town's
  usual share, D = 0.20; if half is procured, D = 0.10. If Pix money is
  spent with the town's usual mix, D = 0 whatever pi is.
- **Why the comparison may be credible:** within a town, the month a Pix
  payment lands is set by the federal payment calendar, not by the town;
  state x month effects take out what every town of the state does that
  month (the fiscal calendar, election bans, changes in the procurement
  law). The three lead terms test whether the outcome moves before the
  money.
- **Reported, not tested:** D for tied money and D_pix - D_tied (tied
  capital money is often paid after the tender, so this contrast is
  descriptive); the cumulative response of W, C, O and the total to a Pix
  real; D for Pix paid in 2025 against 2020-2024 (the STF orders of 1
  August 2024 in ADI 7688 and of 2 December 2024 in ADPF 854 made a prior
  work plan a condition of payment; dates from STF news pages through
  search snippets, not verified in the legal text); beta_k by k; D without
  the state x month effects.

## Not post hoc for the primary (R-POSTHOC)

No record reads procurement mode against Pix: `modalidade_licitacao` was
read only inside the `mides_shows` acquire, to flag an inexigibilidade on
show rows (idea 0034), never against amendment money.

What was seen on a related question: campaign 0041 read annual town
spending on declared functions against Pix plans (1.348 reais per real,
lead 0.2004, flypaper on total spending 3.644;
`research/campaigns/0041-pix-buys-visible-works/report.md`). So the
total-spending response in this idea's reported lines is post hoc, and the
lead rule (k4) was written knowing campaign 0041's lead.

## Power (R-POWER), stated first: the smallest effect worth knowing

**D = 0.10 reais of excess waiver spending per real of Pix:** a waiver
share of the marginal procured Pix real 20 points above the town's usual
mix, with half of the real procured within nine months. Anchor for the
size: Zamboni and Litschig (2018, Journal of Development Economics) find
that a 20-point rise in audit risk cut the share of audited resources
involved in procurement irregularities by about 10 points (**this number is
to verify from the paper before any write-up**). Gate bar with the 0.8
margin: MDE at most **0.08**.

**Pre-check, from recorded numbers only. No SE for this design is on
record, and this session cannot read data.**

1. Idea 0028's OLS flypaper SE on total spending is 0.068 reais per real
   (annual, town and year effects, 2,783 exploration towns, 2020-2024;
   `research/ideas/0028-pix-label.md`, "Power").
2. MiDES covers fewer towns, and fewer each year. Rows per year / 12 in
   `data/manifests/acquire/mides_commitment_counts.json`, both halves:
   3,067 (2019), 2,993 (2020), 2,672 (2021), 1,711 (2022), 1,650 (2023),
   1,257 (2024), 1,252 (2025). Half of each is about 1,497, 1,336, 855,
   825 and 628 exploration towns in 2020-2024. Weighted by the exploration
   towns with a visible Pix plan each year (560, 1,277, 1,751, 1,909,
   2,030; campaign 0041's profile), that is 6,891,262 / 7,527 = about 916:
   **about 900 Pix-weighted exploration towns.** Factor sqrt(2,783 / 900)
   = 1.76, so 0.068 x 1.76 = 0.120.
3. If y* has at most a quarter of the spread of total spending (**an
   assumption, not a record**), the SE is about 0.030 and the MDE 2.8016 x
   0.0299 = **0.084**.
4. Campaign 0041's realised MDE was 2.386 times its stand-in's
   (`research/campaigns/0041-pix-buys-visible-works/report.md`). With that
   ratio: 0.084 x 2.386 = **0.20**.

Not in this arithmetic, and not quantified: the model here is monthly with
twelve terms per kind of money, not annual; the MiDES states are larger and
richer towns than the national half; Pix per inhabitant is lumpy in a few
payment months.

**So the pre-check is inconclusive: 0.084 to 0.20.** The low end is below
the smallest effect worth knowing (0.10) but above the gate bar (0.08); the
high end is twice the smallest effect.

**Planner's decision, recorded here.** The gate is the R-POWER check on
counts (Gabriel's prompt of 2026-12-19: "Test every new source from a
GitHub runner first, and build only after R-POWER passes on counts"). The
only work before the gate is one BigQuery aggregate inside the free quota
and one build from data already in the bucket. No main run happens unless
the gate's realised placebo MDE is at most 0.08. Decided by the planner
under Gabriel's delegation of 2026-12-03 (extended 2026-12-05 and
2026-12-07).

**The gate's power check (k3).** The exact planned model, fitted with each
town-month's y* of 60 months earlier (2015-2019 outcomes placed on
2020-2024 months, in the reais of their own month) and the real P and T
of 2020-2024, on the town-months that report in both months. **MDE =
`terrain.power.z_multiplier()` x 1.33 x the SE of D.** The factor 1.33 is
the IPCA from 2015-2019 to 2020-2024 prices (4.52, 10.06, 5.79, 4.62 and
4.83% in 2020-2024, IBGE, as idea 0028 states it; idea 0041 used the same
factor): 2015-2019 reais are smaller than 2020-2024 reais, so an unscaled
placebo would make the rule lenient. Set by the planner in the review of
PR #1041 on 2026-12-19, before any number was seen (R-RULES: the stricter
reading wins). Only the variance matrix of that fit is used; no
coefficient is written. The gate also reports the unscaled MDE; no rule
reads it. The pre-check range above (0.084 to 0.20) is already at
2020-2024 prices, since idea 0028's SE used the same factor.

## What the gate may read

y*, W, C and O only for months 2015-01 to 2019-12. From 2020 on: which
town-months report (no value), the state x year totals by class that k1
reads, the label counts, and the payments (treatment side).

## Data needed

- New acquire **`mides_mode_monthly`**: one BigQuery aggregate of
  `basedosdados.world_wb_mides.empenho` by year, month, state, municipality
  and `modalidade_licitacao` (count and sum of `valor_final`), the nine
  states, 2015-2025. No text column other than the mode label is read. A
  dry run of each query comes first, in the same run; `maximum_bytes_billed`
  is 60 GB per query.
- New build **`pix_landing_panel`** (exploration half only): the payments
  per town and month from `cgu_amendments`, the commitments by class per
  town and month from `mides_mode_monthly`, the towns' omega, the label
  table and the state x year totals. Explore runs can read only
  `data/derived/`, so the MiDES aggregate goes through this build.
- On main: `cgu_amendments`, `municipalities`, `ibge_population_annual`,
  `transferegov_pix_plans` (a treatment-side description only).

## Main threats, stated now

1. **Payment timing may follow the town's own calendar** (a town that
   files its plan early is paid early). The leads test the most direct
   version (k4).
2. **Commitments (empenho) can precede cash:** a town that knows the money
   is coming may commit before it lands. The leads read that too.
3. **MiDES coverage falls after 2021 and differs by state** (SP, RS and CE
   end in 2021, PB in 2020, RJ in 2022, PE in 2023; MG and PR run to 2025;
   SC starts in 2021 and so has no 2015-2019 mix;
   `data/contracts/mides_shows.md`). The estimate is about the towns and
   months covered.
4. **Mode labels differ by state.** A state whose label is empty or a code
   lands in class O and is dropped by k1.
5. **Waivers are legal for small purchases,** so a higher waiver share is
   not an irregularity by itself. The waiver ceilings were raised in 2018,
   in 2020 (pandemic rules) and by the 2021 procurement law (from the
   worker's memory, not verified in the legal text); state x month effects
   take out what is common to a state's towns.
6. **Pix must be at least 70% capital** (EC 105/2019, art. 166-A, par. 5;
   LC 210/2024 states that it binds per author; not verified in the legal
   text) and capital works usually need a tender, which pushes D down.
7. **The marginal real of any money may be more waiver-heavy than the
   average real.** Then D > 0 would not be about oversight. The tied-money
   D is reported beside it for that reason.

## Declared now, not run in this campaign: capital against current

The planner asked (2026-12-19) for a second outcome family: K_share, the
cumulative response (k = 0..8) of investment commitments per Pix real,
against the legal floor of 0.70, with the reading "below the floor" if the
whole 95% interval is below 0.70, "at or above the floor" if it is above,
else "undecided"; smallest effect worth knowing 0.25 below the floor
(0.45); no kill rule. It is **not in campaign 0047**, for two reasons found
in the code: the generic acquire keeps every result row in memory before
writing (`terrain.bigquery.run_query`, then `terrain.basedosdados._frame`),
which is unsafe for the 15 to 20 million grouped rows an element aggregate
would return; and `terrain.mides.budget_element` reads only codes of group
3.3.90, so it cannot tell an investment (4.4.90.51) from anything else. A
follow-up needs an acquire that classifies page by page and a parser of the
full natureza code. The reading above is on record from today, before any
such value was read.

## Closest work (planner's search of 2026-12-19)

The citations below come from the planner's search digest and **must be
verified before any write-up**.

- **No causal paper on Pix amendments found.** Descriptive: Barbosa (2025,
  Cadernos de Finanças Públicas); IPEA; Transparência Brasil (2023, 2024).
- **Audits and procurement in Brazil:** Ferraz and Finan (2008, 2011);
  Avis, Ferraz and Finan (2018); Zamboni and Litschig (2018); Lichand,
  Lopes and Medeiros; Gerardino, Litschig and Pomeranz.
- **Discretion in procurement:** Bandiera, Best, Khan and Prat (2021);
  Coviello, Guglielmo and Spagnolo (2018); Decarolis et al. (2020); Szucs;
  Bosio et al. (2022).
- **Windfalls:** Brollo et al. (2013); Gadenne (2017); Caselli and
  Michaels (2013).
- **The data:** Dahis et al. (2023), MiDES, World Bank Policy Research
  Working Paper 10598.
- **Closest:** Zamboni and Litschig (2018): audit risk varies while the
  transfer instrument stays fixed. **New here:** the same towns'
  procurement mode around the arrival of money that carries no control
  before it is paid.

## Status

- 2026-12-19: proposed (design worker, planner run #1034). R-POWER
  pre-check inconclusive (0.084 to 0.20 against the bar 0.08); the gate
  decides. Not post hoc for the primary.
- 2026-12-19: exploring. Campaign 0047 (`research/campaigns/0047-when-pix-lands/`)
  starts when this pull request merges.
- 2026-12-20: parked, the recommendation of campaign 0047's close-out report (`research/campaigns/0047-when-pix-lands/report.md`); Gabriel accepts it by approving this pull request. The gate was killed: 0 states kept, 0 Pix towns and an MDE of 99, because all commitment value fell in class O in every state, which points to the label measure and not to the idea.

## Log

- Planner run issue #1034; R-READ in PR #1035.
