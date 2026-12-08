# Paper 1, Stage 1 registered-report draft: when legislators hold the purse, does the incumbency curse of Brazilian mayors' parties end?

Draft written 2026-12-08 by the worker w-paper1draft of the planner run
(decided by the planner under Gabriel's delegation of 2026-12-03, extended
2026-12-05). It is a readable draft in the order of a Stage 1 registered
report, not the paper: the paper lives in `overleaf/`, and its numbers
must come from generated files, never typed by hand (AGENTS.md).

Rules of this draft:

- Every number is copied from a record on main; the path is given next
  to it or at the head of its table. Nothing was estimated for this
  draft, and no confirmation-half or sealed file was read.
- Every number from the exploration half is marked "(exploration half)".
  None of them is a finding.
- The pre-analysis plan for idea 0012 is draft PR #836
  (`confirm/pap/0012-incumbency-curse.md` on branch
  `owner/register-0012-spec`, not merged). **Where that plan and this
  draft could differ, the plan wins.** This draft restates no threshold of
  the plan in other terms; where it describes the plan, it points to the
  plan's section.
- Idea 0010's registration (H2, H3 below) does not exist yet. What this
  draft says about it is a proposal built from
  `research/ideas/0010-amendments-share-of-quota.md` and the planner's
  design notes. Gabriel writes and merges that plan; when it exists, it
  wins too.

MDE means the minimum detectable effect at 80% power, 5% two-sided:
2.8 x SE (decision 0007, `research/decisions/0007-effect-size.md`).

---

## 1. Title and abstract

**Title (working).** When legislators hold the purse: budget power and the
end of the incumbency curse in Brazilian municipalities.

**Abstract.** In many developing democracies, the party that narrowly wins
a local office is less likely, not more, to win it again. For Brazilian
mayors' parties this "incumbency curse" is about 15 percentage points
(Klašnja and Titiunik 2017). Between 2015 and 2022 Brazil moved a large
share of discretionary federal money from the executive to federal
deputies: individual amendments became mandatory (EC 86/2015), bench
amendments too (EC 100/2019), "Pix" transfers paid cash straight to town
halls from 2020 (EC 105/2019), and rapporteur (RP9) amendments carried
large sums in 2020-2022. We ask whether this shift changed who wins local
elections. Using close mayoral races from 2004 to 2020 and a regression
discontinuity design fixed before any outcome was read, we find on an
exploration half of Brazil's municipalities that the curse reversed: the
effect of a narrow win on the party winning again four years later moved
from -0.0726 for the 2008-2016 cohorts to +0.143 for the 2020 cohort, a
swing of 0.216 (SE 0.0425) (exploration half). Narrowly allied towns also
received more of their deputy's amendment money, more of it as Pix, and
gave the deputy more votes (exploration half). But no test on the
exploration half tied the reversal itself to amendment money, and several
rivals that changed around 2020 cannot be tested at power. **All results
reported here come from the exploration half, which was used to choose
the design. The confirmatory tests are pre-registered and will be run
once on a sealed confirmation half of municipalities that no analysis has
read:** H1, the reversal (registration of idea 0012, draft PR #836); H2,
the alliance premium in money and deputy votes (idea 0010, registration
to be written); and H3, a secondary line on the Pix tilt (campaign 0037,
post hoc).

---

## 2. Introduction

### 2.1 The question

When legislators take control of local budgets, what happens to electoral
competition in the towns? In Brazil the question has a sharp form. A
federal deputy is elected statewide on an open list and depends on local
brokers, above all mayors, to deliver votes. Since 2015 the deputy also
decides, within a fixed yearly quota, which towns get her individual
amendment money; since 2020 she can send part of it as a cash transfer the
town spends as it likes. If that money helps whoever holds the town hall,
budget power should change the local incumbent's fate.

The benchmark is a well-documented curse. Klašnja and Titiunik (2017)
find that a party that narrowly wins a Brazilian mayoralty is about 0.15
less likely to win it at the next election than a party that narrowly
loses (elections 2000-2012). They explain it by term limits and weak
parties: a mayor who cannot run again has little reason to serve the
party's future, and voters punish the party for it. If discretionary money
paid to town halls lets an incumbent deliver visible works, and lets the
deputy who sent it reward allied mayors, the curse should weaken once the
money arrives.

### 2.2 Why it matters

Legislative control of local spending is common: US earmarks (banned in
2011, restored for fiscal year 2022), India's MPLADS (Keefer and Khemani
2009), the Philippine PDAF (struck down in 2013). Whether such money
entrenches local incumbents is a question about accountability. Brazil's
shift was large, fast and is contested in the Supreme Court (ADI 7688 and
ADPF 854, 2024; `research/ideas/0016-strategic-vagueness.md`). And a
change in the curse over time tells us which of its proposed causes can
move.

### 2.3 Contribution, against the literature

The literature scan of 2026-12-07
(`research/papers/budget-power-incumbency-lit-2026-12-07.md`) is the
source for this section.

**What is new.**

- **The reversal itself.** No paper or working paper found estimates the
  party (or personal) incumbency effect of Brazilian mayors for the 2020
  cohort re-running in 2024 with a close-race design. The record
  re-election rate of 2024 is widely reported (81-82% of mayors who ran,
  CNM as reported in the press and in Casais and Wang 2025), but as a raw
  rate.
- **A registered, split-sample test of a change in incumbency effects.**
  The design was fixed before any outcome was read (decision 0017), and
  the test is run once on a sealed half.
- **The alliance premium in the instrument, not only the amount.** That
  allied (co-partisan) towns get more amendment money is known (Baião and
  Couto 2017);
  a close-race estimate of which instrument the money comes in (Pix
  against tied transfers) was not found
  (`research/ideas/0038-pix-allies-instrument.md`, "Literature and what is
  new"). This line is post hoc and secondary.

**What is not new.**

- The curse and its size: Klašnja and Titiunik (2017); de Magalhães (2012
  working paper, published 2015) shows cohort swings before 2016 (a strong
  advantage for the 2004 cohort in 2008, working-paper abstract); Araújo
  Júnior and Pires (2020) show the disadvantage falling to 2008 and
  growing in 2012 and 2016; De Magalhães, Gemignani and
  Hirvonen (2025) find no advantage for mayors, 1998-2014.
- The 2016 cohort's null at its 2020 re-run: Ballester Molina and Mazza
  (2023) find a slight disadvantage, not significant at the optimal
  bandwidth without covariates (significant at a 5% bandwidth and with
  covariates), and no interaction with Covid cases or deaths.
- That money paid to towns helps incumbents: formula transfers at
  population thresholds (Brollo, Nannicini, Perotti and Tabellini 2013;
  Litschig and Morrison 2013; Passos 2019), oil royalties (Monteiro and
  Ferraz 2010), and the theory that incumbency bias tracks what an office
  can deliver (Schiumerini 2025).
- That amendments relate to 2024 re-election: by association, on all races
  and conditional on running (Leal et al. 2025, health amendments,
  positive); no direct effect and signs of fewer candidates (Casais and
  Wang 2025, preliminary).

**Closest papers.** Klašnja and Titiunik (2017) for the design and the
benchmark; Schiumerini (2025) for the theory (a revenue surge should lift
the curse; it has not been applied to 2020-2024); Leal et al. (2025) and
Casais and Wang (2025) for the money-to-re-election link in 2024; Baião
and Couto (2017) and Brollo and Nannicini (2012) for alignment and
transfers in close races.

**What this paper will not claim.** On the exploration half, every test
of the link from amendment money to the reversal is null or underpowered
(section 6.2). Unless the confirmation half or the pending campaigns
(section 8) change that, the paper is a registered test of the reversal,
with the alliance premium as a separate registered result and the rivals
reported as ruled out, weakened or untestable. It is not a paper that
shows budget power caused the reversal.

---

## 3. Institutional background

Terms below were checked against the constitutional texts, the laws
and the Supreme Court's decisions on 2026-12-08 (appendix "Fact check
(2026-12-08)"), as the dossier's own to-do asked
(`research/papers/budget-power-incumbency.md`, section 7).

### 3.1 Municipal elections

Brazil elects mayors and councils every four years, in October, in all
municipalities at once; the elections in this paper are 2004, 2008, 2012,
2016, 2020 and 2024. A mayor may serve two consecutive terms, so a
first-term mayor can run again and a second-term mayor cannot. A
municipality with more than 200,000 voters holds a run-off when no
candidate wins a majority; the deciding round is used
(`research/ideas/0003-mayoral-close-races.md`). The incumbent party's re-election chances in
this paper are measured four years after each "cohort" election: the
2020 cohort governed 2021-2024 and re-ran in 2024.

Rules that changed across the cohorts (from
`research/papers/budget-power-incumbency-lit-2026-12-07.md`, section 3,
and `research/ideas/0012-incumbency-curse.md`):

| Cohort | Term | Re-run | What changed for that cohort's term or re-run |
| --- | --- | --- | --- |
| 2004 | 2005-2008 | 2008 | commodity and revenue boom |
| 2008 | 2009-2012 | 2012 | 2009 transfer dip, then growth; company donations allowed |
| 2012 | 2013-2016 | 2016 | deep recession 2015-2016; first election with the corporate-donation ban, spending caps and a 45-day campaign (2016) |
| 2016 | 2017-2020 | 2020 | mandatory individual amendments (EC 86/2015); pandemic election with federal aid (2020); end of council coalitions (EC 97/2017) and public campaign fund (FEFC) first used in a municipal election (2020) |
| 2020 | 2021-2024 | 2024 | Pix transfers and RP9; strong growth of formula transfers; a larger FEFC; party mergers and federations; fewer candidates |

Mayoral candidacies fell from 18,416 (2020) to 15,573 (2024), and
registered parties from 35 (2016) to 29 (2024) (press counts cited in the
lit file, row 18).

### 3.2 Budget amendments

Federal deputies and senators amend the annual budget law. Four kinds
matter here.

- **Individual amendments, mandatory since EC 86/2015.** Each legislator
  directs a fixed yearly quota to projects and places of her choice, and
  the executive must pay them. EC 126/2022 raised the quota from 1.2% to
  2% of net current revenue, half to health in both cases (EC 86/2015,
  EC 126/2022; `research/ideas/0028-pix-label.md`). Before 2015 the
  executive chose which amendments to pay, and favoured coalition members
  and ministers' co-partisans (Baião et al. 2018; Bonfim et al. 2023, as
  cited in `research/papers/deputies-and-their-bases.md`).
- **Bench amendments, mandatory since EC 100/2019.** Each state's
  delegation directs a shared quota.
- **Pix transfers (transferências especiais), EC 105/2019, paid from
  2020.** Part of a legislator's individual quota can go as cash straight
  to a state or town treasury, with no agreed object and no agreement to
  sign; at least 70% must go to capital spending
  (`research/papers/budget-power-incumbency.md`, section 1). Until 2024
  towns did not have to file a plan of what they would buy. The Supreme
  Court then required work plans in Transferegov and a dedicated bank
  account (1 August 2024, ADI 7688, confirmed by the plenary on 16 August
  2024); from 2025 the plan must be approved before any transfer, and
  transfers of 2024 and earlier got 60 days to file plans (2 December
  2024, ADPF 854 with ADIs 7688, 7695 and 7697)
  (`research/ideas/0016-strategic-vagueness.md`, rows 1 and 3). Most plans
  for 2020-2024 were therefore filed after the fact ("Legado ADPF 854"),
  so a plan says what was declared, not what was bought
  (`research/ideas/0013-what-allies-get.md`).
- **Rapporteur amendments (RP9), budget years 2020-2022.** Large sums
  allocated through the budget rapporteur, with no public author at the
  time (the "secret budget",
  `research/ideas/0040-claiming-the-secret-budget.md`). The Supreme Court
  struck RP9 down on 19 December 2022 (ADPFs 850, 851, 854 and 1014) and
  ordered its 2020-2022 data published. Only 22% of RP9
  paid went to town governments; 48-73% of RP9 paid in 2020-2022 went to
  recipients in the Federal District (banks, Caixa, federal bodies) that
  name no town (`research/papers/budget-power-incumbency.md`, section 3,
  RP9 row; `data/manifests/build/rp9_panel.json`).

For the 2020 cohort, therefore, the whole term ran under mandatory
individual and bench amendments, Pix and (to 2022) RP9. The 2016 cohort's
term had mandatory individual amendments only, and Pix began in its last
year. Earlier cohorts governed when the executive decided payment.

---

## 4. Data

### 4.1 Sources and units

All data are public administrative records; no model labels enter any
registered measure (decision 0022). Catalog names refer to
`data/catalog.yaml`.

| Catalog name | Source | Used for |
| --- | --- | --- |
| `tse_results`, `tse_candidates`, `tse_parties` | TSE open data (cdn.tse.jus.br, votes by zone, candidacies, coalitions) | margins, finalists, parties, who runs and wins at e+4 |
| `tse_general` | TSE, general elections | deputies' votes by municipality; federal bench by party and state |
| `cgu_amendments` | CGU Portal da Transparência, EmendasParlamentares.zip | amendment payments by author, town and instrument |
| `camara_deputies` | Chamber of Deputies, list of deputies | linking amendment authors to candidacies |
| `municipalities`, `ibge_population_annual` | IBGE | the municipality list (DTB 2024) and population |
| `mayor_incumbency_panel` (built) | from the sources above | H1 and its secondaries |
| `amendments_panel` (built) | from the sources above | H2 |
| `amendments_objects` (built) | as above, with `data/reference/pix_object_labels.yaml` | H3 (Pix against tied money) |
| `rp9_panel` (built) | from `cgu_amendments` | the RP9 rival (section 6.2) |
| `transferegov_pix_plans` | Transferegov public API, módulo de transferências especiais; Siconfi entes list | campaign 0041 (pending) |
| `function_spending_panel` (built) | Siconfi | campaign 0041 (pending) |
| `deputy_base_panel` (built) | TSE and CGU | campaign 0040 (pending) |

**Unit for H1.** `mayor_incumbency_panel`: one row per municipality,
mayoral election e (2004-2020) and finalist party, the two candidacies
with the most votes in the deciding round. A race is (e, municipality).
The running variable `margin` is the finalist's votes minus the other
finalist's, over valid votes; `win` is margin > 0. Outcomes at e+4 follow
the party through mergers and 2024 federations by fixed rules
(`src/terrain/parties.py`). Finalists are linked across elections by CPF
in memory, never stored (catalog notes).

**Unit for H2 and H3.** `amendments_panel`: deputy x municipality x cycle,
only where the deputy's party had one of the two mayoral finalists.
Cycles A, B and C are the mayoral elections of 2016, 2020 and 2024; the
money window runs from January after the election to September two
years later, 21 months (2021-01 to 2022-09 for cycle B); the vote outcome
is the deputy's share in the town at
the next general election against the previous one
(`research/ideas/0010-amendments-share-of-quota.md`;
`research/ideas/0038-pix-allies-instrument.md`).

### 4.2 The exploration/confirmation split

The repository splits municipalities, once, into an exploration half and
a confirmation half. This is the structure of a registered report: the
question, design and analysis plan are fixed and accepted before the
confirmatory data are read.

- **How it was drawn.** The Legal Amazon's 773 municipalities were split
  first, stratified by state (decision 0001,
  `research/decisions/0001-split-sample.md`, following Anderson and
  Magruder 2017 and Fafchamps and Labonne 2017). The other 4,798 were
  split 50/50 later, stratified by state and population tercile (2010
  census on 2022 boundaries) (decision 0011,
  `research/decisions/0011-national-scope.md`). Both draws used
  `scripts/seal_split.py` with a system random source and no seed, run
  once, so they cannot be regenerated or tuned. Each half has about 2,786
  municipalities (PR #836, section 2).
- **How it is kept.** The full split and every confirmation-half row of
  each build live only under `sealed/` in cloud storage; only the
  exploration list and the SHA-256 of the split are in git
  (`confirm/split.sha256`, `confirm/split_non_amazon.sha256`). Exploration
  code reads only exploration municipalities; a confirmation run happens
  only through the `confirm-run` workflow and is logged in `confirm/ledger/`.
- **What it does not protect.** Membership of the confirmation half is
  inferable (every town not in the exploration list), so the protection is
  procedural, not secret (decision 0001). And unlike a classic Stage 1
  report, the confirmatory outcomes already exist: the 2024 election has
  happened. They are unread, not uncollected.
- **What the split replicates.** It replicates across towns, not across
  time. Both halves contain the same single 2020 cohort, so the
  confirmation half guards against a result fitted to particular towns,
  not against a one-off national shock in 2021-2024 (section 9).

### 4.3 Sample sizes on the exploration half

From the gate of campaign 0014 (`research/explore-runs/0012/45246860634.md`)
and its main run (`research/explore-runs/0012/45252259366.md`):

- Races inside h = 0.135, by election: 2004 1,645; 2008 1,517; 2012
  1,600; 2016 1,447; 2020 1,378 (exploration half).
- H1's fit: 11,880 rows in 5,940 races (exploration half).
- H2's fit at h = 7.5%: 13,809 deputy-town-cycle rows in 2,300 races;
  reduced form 10,895 rows (`research/explore-runs/0010/44538371996.md`,
  exploration half).
- H3's fit: 8,371 rows in 1,429 races, cycle B 3,971 rows in 806 towns,
  cycle C 4,400 rows in 623 towns (`research/explore-runs/0038/47944482031.md`,
  exploration half).

---

## 5. Design

### 5.1 Close-race regression discontinuity

The estimator is campaign 0014's (`explore/0012_incumbency_main.py`,
frozen in `src/terrain/registered/r0012/`; PR #836, section 3):

- weighted least squares on rows with |margin| < h, h = 0.135, triangular
  kernel weights 1 - |margin|/h;
- per election an intercept, a slope in the margin and a win x margin
  slope; one `win` coefficient per group of elections;
- errors clustered by municipality;
- randomisation inference by re-flipping races (2,000 draws), the p-value
  used for the test.

In a close race the narrow loser's party stands for what the narrow
winner's party would have done had it lost. The bandwidth and kernel are
Klašnja and Titiunik's (triangular, 13.55 points of margin, MSE-optimal in
their sample; 13.55 is the bandwidth of their covariate-adjusted
incumbent-party estimate, supplementary Table S5), stated in the idea
before any outcome was read
(`research/ideas/0012-incumbency-curse.md`, "Bandwidth and kernel";
decision 0017, point 1). No balance test chose them.

### 5.2 Validity checks (decision 0017)

Decision 0017 (`research/decisions/0017-rd-validity.md`) replaced the
older window rule of decision 0008, which tested differences in means a
local linear estimator does not assume and stopped a valid design 15% of
the time at its first window. From idea 0012 on, bandwidth and kernel
are stated before any data of the design is read; validity is tested
with the estimator itself (the design's own model with each
predetermined covariate and each lagged outcome as the outcome,
randomisation p-values, one omnibus p: the smallest p against the
re-flip distribution of the smallest p); an omnibus p below 0.05 stops
the design, and a lagged-outcome jump stops it only if it is both larger
than a size stated in advance and significant at 5%; power limits are
set against a published or pre-stated effect; and all robustness
bandwidths, declared with the design, are reported.

On the exploration half, campaign 0014's gate passed: omnibus p 0.252
(smallest p 0.0575, `bench_fed_pos`); lagged-outcome jump 0.00868 (SE
0.0172, RI p 0.614) (`research/explore-runs/0012/45246860634.md`,
exploration half). A gate fork with a uniform kernel at |margin| <= 0.10
also passed (omnibus p 0.331, `research/explore-runs/0012/45261184634.md`,
exploration half). The confirmation-half checks are the plan's section 4
(PR #836): the lagged-outcome placebo of H1's contrast, the pooled
lagged-outcome jump and covariate balance with an omnibus p. The plan's
section 7 says how a failure is read.

### 5.3 Estimands

- **The incumbency effect of a cohort**, b_e: in close races of election
  e, the effect of the party narrowly winning on the party winning the
  mayoralty at e+4 (`party_wins_next`, 0 if the party does not run).
- **H1, the 2020-cohort contrast**: b_2020 minus b_pre, where b_pre pools
  the 2008, 2012 and 2016 cohorts in one coefficient, from one fit. It is
  a change over time in a local causal effect. It is not by itself the
  effect of any one policy (section 6.3).
- **The personal effect** (secondary S2): the same contrast for the
  finalist's own win at e+4 (`finalist_wins_next`, 0 if the person does
  not run), on rows where the finalist is eligible to run.
- **The alliance premium** (H2): in close races of cycles A-C, the effect
  of the deputy's party narrowly winning the mayoralty on (a) the money
  the deputy sends the town, ln(1 + reais per inhabitant) in the 21 months
  after the election, and (b) the change in the deputy's vote share in the
  town between general elections.
- **The Pix tilt** (H3, secondary): in cycles B and C, the same jump in
  ln(1 + Pix reais per inhabitant) minus ln(1 + tied reais per inhabitant)
  (`research/ideas/0038-pix-allies-instrument.md`).

### 5.4 Power

The smallest effect worth knowing is stated before the MDE, from the
literature or the idea's brief. MDEs come from recorded SEs of the same
design. The halves are about the same size, so a confirmation-half SE is
about the exploration-half SE (PR #836, section 5).

| Estimate | Smallest effect worth knowing (source) | Recorded SE | MDE | Powered? |
| --- | --- | --- | --- | --- |
| H1 | 0.20: a curse of -0.15 turning into +0.05 (idea 0012, kill rule 3) | 0.0425 (`research/explore-runs/0012/45252259366.md`); gate stand-in with no outcome gives MDE 0.143 (`research/explore-runs/0012/45246860634.md`) | 0.119 | yes |
| S2 (personal effect) | 0.20 | 0.0545 (same main record) | 0.153 | yes |
| R2a (2016 minus 2008-2012) | 0.072: a third of the exploration swing (dossier) | 0.0475 (`research/explore-runs/0012/46453391050.md`) | 0.133 | no |
| R2b (2020 minus 2016) | 0.20 | 0.0532 (same record) | 0.149 | yes |
| R3 (like for like with Klašnja-Titiunik) | 0.15 | 0.046 (same record) | 0.129 | yes at 0.05; borderline after Holm |
| H2a, first stage, pooled | 0.223 log points, ln(1.25) (Gabriel's brief of 2026-11-18) | 0.0362 (`research/explore-runs/0010/44538371996.md`) | 0.101 (0.112 at alpha 0.025) | yes |
| H2b, reduced form, pooled | 0.0095: 25% of the mean deputy vote share at t0, 0.0381 (`research/explore-runs/0010/44484340952.md`) | 0.00242 (`research/explore-runs/0010/44538371996.md`) | 0.0068 (0.0075 at alpha 0.025) | yes |
| H3, Pix minus tied | 0.223 log points, ln(1.25) | 0.0465 (`research/explore-runs/0038/47944482031.md`) | 0.13 | yes |

The rows for H1, S2, R2a, R2b and R3 are the plan's section 5 table (PR
#836), copied; the plan also gives MDEs at the Holm worst case, alpha
0.0125. The H2 rows are idea 0010's pre-check
(`research/ideas/0010-amendments-share-of-quota.md`, "Power pre-check").
Only pooled estimates are powered for H2: cycle C alone has a first-stage
MDE of 0.252 against 0.223 (same file). For H3, only the pooled contrast is
powered (idea 0038, "Power pre-check").

**Rivals and mechanisms are a different story.** For the paper, a rival
matters if it could carry at least one third of the reversal, 0.216 / 3 =
0.072 in win probability (dossier, section 3). Almost no design with data
on main reaches that (section 6.3).

---

## 6. Exploration evidence

Everything in this section is from the exploration half. Status labels
follow the dossier: "exploration" means the design was fixed before the
outcome was read; "post hoc" means it was formed after an
exploration-half result on the same question and can only become a
finding on the confirmation half.

### 6.1 The reversal

Campaign 0014 (`research/campaigns/0014-incumbency-curse/report.md`;
main run `research/explore-runs/0012/45252259366.md`):

- **H1** (exploration): b_pre -0.0726, b_post 0.143, difference 0.216, SE
  0.0425, 95% interval [0.133, 0.299], RI p 0.0005; 11,880 rows, 5,940
  races (exploration half).
- **By cohort** (S1), b with RI p: 2004 -0.00564 (0.897); 2008 -0.0701
  (0.0825); 2012 -0.123 (0.003); 2016 -0.0192 (0.615); 2020 0.143 (0.001)
  (exploration half).
- **The personal effect** (S2): the finalist's own win at e+4, 2020 minus
  2008-2016, 0.468 (SE 0.0545, RI p 0.0005) (exploration half).
- **Running again** (S3): the party runs again, difference 0.024 (RI p
  0.595); the finalist runs again, 0.247 (RI p 0.0005) (exploration half).
  The party's reversal is not a change in whether the party fields a
  candidate.
- **Robustness**, H1 difference: uniform kernel at 5% 0.232, 7.5% 0.204,
  10% 0.195; triangular at 10% 0.215, 20% 0.227; with controls and
  state-by-election effects 0.214 (exploration half).

Campaign 0017 (`research/campaigns/0017-curse-rivals/report.md`; record
`research/explore-runs/0012/46453391050.md`), all post hoc:

- **Like for like with Klašnja and Titiunik** (R3): incumbent-party rows,
  2004 and 2008 pooled, triangular h = 0.135, -0.163 (SE 0.046, RI p
  0.0005), against their -0.15 (exploration half). The earlier "all rows"
  pooling was not like for like. R3 lacks their 2000 cohort and their
  bias-corrected inference.
- **When it began** (R2): 2016 minus 2008-2012, 0.0784 (SE 0.0475, RI p
  0.0925, Holm p 0.185); 2020 minus 2016, 0.162 (RI p 0.0025, descriptive)
  (exploration half). Most of the swing is in the 2020 cohort.
- **Race type** (R1): sitting-mayor races minus open races, -0.0762 (SE
  0.087, RI p 0.4); the mix of race types moved too little to matter
  (share of the swing -0.00505) (exploration half). A fork with the
  finalist's own win gave 0.00185 (RI p 0.989)
  (`research/explore-runs/0012/46475091439.md`, exploration half).

Read together: on the exploration half the curse of the earlier cohorts
is about the size Klašnja and Titiunik report; it was nearly absent for
the 2016 cohort and became an advantage for the 2020 cohort, for the party
and more strongly for the person. None of this is a finding.

### 6.2 What the budget-power mechanism campaigns found

The paper's mechanism has three links: deputies send more money to
allied towns; the money buys something voters see; and the local
incumbent, not only the deputy, gets the credit.

**Link 1: allied towns get more money, and more of it as Pix.**
Campaigns 0011 and 0013 (idea 0010), 0015 (idea 0013) and 0037 (idea
0038):

- Alliance premium, first stage, ln(1 + reais per inhabitant), h = 7.5%,
  2,300 races: 0.192 (SE 0.0362, RI p 0.0005)
  (`research/explore-runs/0010/44538371996.md`, exploration half; the
  measure was chosen after campaign 0010's gate failed). With controls for
  sorting 0.185 (SE 0.0359, F 26.4)
  (`research/explore-runs/0010/45248303745.md`, post hoc); local quadratic
  0.17 (SE 0.053, F 10.3) (`research/explore-runs/0010/45255609706.md`,
  post hoc fork) (exploration half).
- **By cycle**: A (mayor 2016) 0.0273 (SE 0.0369); B (mayor 2020) 0.236
  (SE 0.0633); C (mayor 2024) 0.401 (SE 0.0899)
  (`research/explore-runs/0010/44538371996.md`, exploration half,
  no randomisation inference). The premium is near zero before Pix and
  large after. By-cycle numbers are not powered and are descriptive.
- Deputy votes, reduced form: 0.0119 (SE 0.00242, RI p 0.0005) (same
  record, exploration half); the deputy's party vote share at the next
  general election, 0.0268 (SE 0.0093, Holm p 0.009), and the whole
  state-deputy ticket of the mayor's party 0.0322 (SE 0.00949)
  (`research/explore-runs/0010/45034178304.md`, post hoc, exploration
  half).
- **Pix tilt** (campaign 0037, post hoc): the jump in Pix minus tied
  money, cycles B and C pooled, 0.254 log points (SE 0.0465, 95% interval
  0.163 to 0.345, RI p 0.0005), reading "consistent"; the tied term alone
  shows no jump (0.0156) (`research/explore-runs/0038/47959494013.md`,
  exploration half). The outcome is mostly zeros (no Pix and no tied money
  on 0.879 of rows in B and 0.856 in C), so the contrast moves mostly with
  whether a town gets each instrument at all. Four of its rules were set
  after seeing, so it cannot count as passing a test.

**The link from money to the reversal: not found.**

- **Connected parties** (S4): the H1 contrast for parties with a federal
  bench minus those without, 0.111 (SE 0.0962, RI p 0.235)
  (`research/explore-runs/0012/45252259366.md`, exploration half). It does
  not separate them.
- **Town money** (S5): 2020 minus 2016, better-connected party, -0.193
  (SE 0.221, RI p 0.395) (same record, exploration half).
- **Campaign 0016, seat-holder share S** (idea 0014, post hoc,
  `research/campaigns/0016-budget-power-link/report.md`): the incumbency
  effect where the town's federal-deputy vote went to the party's seat
  holders, high minus low, -0.0862 (SE 0.0536, RI p 0.112, Holm p 0.336);
  and money per head does not rise with S (0.0417, SE 0.167, RI p 0.806)
  (`research/explore-runs/0014/46438679466.md`, exploration half). The
  declared reading was "undecided": S does not measure access to money,
  so the null says nothing about the link. Idea 0014 is parked.
- **Campaign 0032, money weight** (idea 0031, post hoc): the national
  event study needed a first-stage slope of at least 0.50; the gate found
  0.208 (SE 0.0268) (`research/explore-runs/0031/47649816528.md`,
  exploration half), so the design could not reach power. Idea 0031 is
  dead (close-out PR #855).
- **Campaign 0033, RP9** (idea 0033, not post hoc,
  `research/campaigns/0033-rp9-reversal/report.md`): both designs were
  powered and both read "against". Close races, win x RP9 paid to the
  town hall before the 2020 election (per SD): 0.0392, 95% interval
  [-0.00412, 0.0826], against 0.402 worth knowing; national event study
  0.00117, [-0.0239, 0.0262], against 0.12
  (`research/explore-runs/0033/47683730229.md`, exploration half). **RP9
  paid to town halls does not explain a third of the swing.** The limit:
  only 22% of RP9 paid went to town governments, so RP9 spent through
  other channels is not covered. Idea 0033 is dead (close-out PR #876).

**Links 2 and 3 cannot be tested at power with data on main.** What Pix
buys, by votes (W3): every contrast fails R-POWER (visible share MDE 7.6
points against 2.8; idea 0032 parked, PR #835). Who gets the credit (W4):
in the same close races both the deputy (+0.0268) and the mayor's party
(+0.143 in the 2020 cohort) gain on average, which fits complements in
levels; but every design of the contrast fails R-POWER, on one half or
both (dossier, section 4). Campaigns 0040 and 0041 now test both links on
the money side (section 8).

### 6.3 Rivals

A rival matters if it could carry a third of the swing, 0.072 (dossier,
section 3). What the exploration half says:

| Rival | Evidence on main | Status |
| --- | --- | --- |
| Pandemic re-run (2020) | It acts on the 2016 cohort, whose re-run was in 2020; R2a 0.0784 (SE 0.0475; MDE 0.133) (`research/explore-runs/0012/46453391050.md`, exploration half). The 2020 cohort re-ran in 2024 with no pandemic. Ballester Molina and Mazza (2023) find no Covid interaction. | Timing points away; cannot be ruled out as a third |
| Corporate-donation ban, spending caps, 45-day campaign (2016) | The first cohort to re-run under them, 2012, is the most cursed (-0.123) (`research/explore-runs/0012/45252259366.md`, exploration half); caps kept their real value to 2024 (unverified; Avis et al. 2022 study the 2016 caps only) | Timing points away |
| End of council coalitions (EC 97/2017) | If it acts at the re-run, 2016 and 2020 cohorts are hit alike; 2020 minus 2016 is 0.162 (SE 0.0532; MDE 0.149) (exploration half). Crowding R4 is weak (SE 0.0901) | Ruled out as the whole story only |
| RP9 paid to town halls | Section 6.2, campaign 0033 | Ruled out as a third (exploration half), 22% coverage |
| Public campaign fund (FEFC) | First municipal use 2020, much larger in 2024. Fails R-POWER both ways: MDE 0.344 x SD(Y) against 0.065 log points; dose design needs a CV of 1.23 with about 30 party values (`research/ideas/0012-incumbency-curse.md`, "Power pre-check 2026-12-05, W1"). Campaign 0017's fund steps never ran. | **Open; untestable on this design** |
| Municipal fiscal boom of 2021-2024 | Formula money grew by a mean of 0.34 log points (about 40%) in real terms in the 2020 cohort's term, against 0.03-0.09 before, but towns within a cohort differ by only 0.06 log points; the close-race design's MDE is 0.0532 per within-cohort SD against 0.0157 worth knowing (`research/ideas/0037-fiscal-cycle-curse.md`, "Rivals ranked"). Closest theory: Schiumerini (2025). | **Open; idea 0037 parked (post hoc), fails R-POWER by a factor of 3.4** |
| Party consolidation and 2024 federations | 1,299 of 2,756 rows of 2020 inside h are in a party that became a 2024 federation (`research/explore-runs/0012/45252259366.md`). "All of the reversal is coding" can be detected (MDE 0.154 against 0.216); a third cannot (MDE 0.209) (idea 0037, "Rivals ranked") | **Open; the plan reports the count only** |
| Alignment with the federal government | Party-level variation only, about 30 values; fails like the FEFC dose design (idea 0037) | Untestable |

So the reversal coincides with budget power, but on the exploration half
it also coincides with a fiscal boom no deputy controlled, a larger public
campaign fund and a reshaped party system. The paper must name the fiscal
boom and the campaign fund as rivals it cannot rule out, and report the
federation coding as an open question (section 9).

---

## 7. Confirmatory hypotheses and analysis plan

The tests below run once, on the confirmation half, through the
`confirm-run` workflow: first a shuffled run (treatment swapped by coin
flips seeded by the specification's hash; a working pipeline finds
nothing), then, only if it passes, one real run (`unblind`) dispatched by
Gabriel. Nobody else runs them.

### 7.1 H1: the reversal (registration of idea 0012, PR #836)

**Status:** draft PR #836, for Gabriel; plan
`confirm/pap/0012-incumbency-curse.md`, specification
`confirm/specs/0012-incumbency-curse.yaml`, code
`src/terrain/registered/r0012/`. Not merged; not run.

**H1** (the plan's section 1): in close mayoral races, the effect of the
party narrowly winning at e on the party winning the mayoralty at e+4 is
larger for the 2020 cohort than for the 2008, 2012 and 2016 cohorts
pooled. Predicted sign: positive. The only confirmatory test of that
registration, at alpha 0.05.

- **Estimator and inference:** as in section 5.1; randomisation inference
  with 2,000 race re-flips is the confirmatory p (seed and exact formula
  in the plan's section 5); clustered SEs are reported, not used for the
  test.
- **Validity:** the plan's section 4 (decision 0017 checks).
- **Secondary estimates, Holm over four, none confirmatory:** S2 (the
  personal effect), R2a (2016 minus 2008-2012), R2b (2020 minus 2016), R3
  (like for like with Klašnja and Titiunik). Their predicted signs and
  origins are the plan's section 6 table. All four were seen on the
  exploration half first.
- **Descriptive, outside the Holm family:** each cohort alone, S3, S4, S5,
  the robustness bandwidths and controls, and counts including
  `federation_rows_2020` (the plan's section 6).
- **Forks tried** (decision 0015): campaign 0014 f1 and campaign 0017 f1,
  one each.

**What counts as support or against** is the plan's section 7, which this
draft does not restate in other terms. In short: H1 not positive, or its
RI p at or above the plan's alpha, means the reversal fails and the
paper's lead result fails; failed validity means H1 is reported as not
credible whatever its p; the readings of R2a, R2b, R3 and S2 are the
plan's. A positive, significant H1 says the curse lifted for the 2020
cohort; it supports budget power only together with the other rows and
H2, and alone it is a change over time.

**A note on the plan's placeholder.** The plan's section 6 holds a
placeholder for W2 (the money-weight event study), "added if campaign
0032 survives". Campaign 0032's gate stopped the design (section 6.2), so
the placeholder will stay empty. Whether to remove it is Gabriel's call
on PR #836; this draft does not change the plan.

### 7.2 H2: the alliance premium (idea 0010; registration to be written)

**Status:** no plan exists. A worker's attempt to write
`confirm/pap/0010-amendments-share-of-quota.md` was refused by the
permission settings, as it should be: registration is Gabriel's step. The
proposal below is built from `research/ideas/0010-amendments-share-of-quota.md`
("Power pre-check (R-POWER) for a confirmation registration, 2026-12-07")
and the explore code of campaign 0011. **When Gabriel's plan exists, it
wins.**

**H2a (first stage).** When the deputy's party narrowly wins a town's
mayoralty, the deputy sends the town more individual amendment money in
the 21 months after the election: ln(1 + reais per inhabitant), b > 0.

**H2b (reduced form).** The deputy's vote share in the town rises more
from the previous to the next general election where her party narrowly
won the mayoralty: b > 0.

- **Design** (idea 0010; `explore/0010_amendments_main.py`, run
  44538371996): deputy x municipality x cycle, cycles A-C pooled; uniform
  kernel at |margin| <= 7.5% (the window decision 0008 chose for idea
  0010 with no outcome read, kept by decision 0017, point 6); local linear
  with win x margin; deputy-by-cycle fixed effects; errors clustered by
  municipality; randomisation inference, 2,000 race re-flips.
- **Alpha:** two primary tests, 0.025 each (as in campaign 0011's runs).
- **Validity:** the pre-window placebo of the money outcome and the
  deputy's vote share at t0 as a placebo, with the thresholds of idea
  0010's kill criteria; first-stage F of at least 10.
- **Power rule, set before any confirmation count is read** (idea 0010):
  the registration is run as powered only if the confirmation half has
  at least 1,412 races at h = 7.5% (alpha 0.025; 1,166 at alpha 0.05).
  The count is the same whichever side wins, so it can be checked right
  after assignment, before any estimate.
- **Post hoc in its choice of design.** The pooled, log-outcome
  registration was chosen after the exploration results were seen (idea
  0010 says so). The measure itself was chosen after campaign 0010's gate
  failed.
- **Forks tried**, to be listed: campaign 0013 f1 (controls), f2 (log
  payment timing) and f3 (local quadratic).
- **By-cycle estimates are descriptive** (cycle C alone is not powered).

**Support or against.** Both b positive with RI p below 0.025 supports
link 1 (deputies send more money to allied towns, and gain votes there).
A first-stage 95% upper bound below 0.223 log points would say the
premium is smaller than a 25% rise in money. H2 says nothing directly
about the mayor's re-election; its role in the paper is to show on fresh
towns that the budget channel exists.

### 7.3 H3: the Pix tilt (secondary, from campaign 0037)

**Status:** proposed as a secondary line of idea 0010's registration
(campaign 0037 close-out, PR #933; idea 0038). Post hoc: the estimand,
scale and cycles were chosen after the two terms of the contrast had been
seen on the same rows, and four rules were set after seeing.

**H3.** In cycles B and C pooled, the close-race jump in
ln(1 + Pix per inhabitant) - ln(1 + tied per inhabitant) in the post
window is above 0: allied towns get more of the deputy's money as Pix
than as tied transfers. Design as H2 (h = 7.5%, uniform, deputy-by-cycle
effects, clustered by municipality, 2,000 re-flips), script
`explore/0038_pixtied_main.py` at 72866e2. Decision 0017 validity checks,
the pre-window contrast as the lagged outcome. Reported, not tested: each
cycle, h = 5% and 10%, the two terms apart, Pix minus health, Pix minus
all non-Pix money, the extensive margin.

**Readings** (idea 0038, "Prediction"): consistent with the tilt if b > 0
with RI p < 0.05; against it if the 95% upper bound is below 0.223; else
undecided. Whether H3 sits inside H2's family or outside it, and at what
alpha, is for Gabriel's plan; this draft proposes reporting it as
secondary, never confirmatory.

### 7.4 Multiple testing and stopping rules

- **Families.** H1's registration has one confirmatory test at alpha 0.05
  and a Holm family of four secondaries (PR #836). H2's registration would
  have two primary tests at 0.025 each. H3 is secondary. The two
  registrations are separate questions with separate plans; this draft
  sets no paper-wide adjustment. Whether to also report a Holm adjustment
  over H1, H2a and H2b, as a descriptive line, is left to Gabriel.
- **Stopping rules.** Each registered analysis runs once (decision 0001).
  A shuffled run that finds something (confirmatory p below 0.05 with the
  shuffled treatment) means the pipeline is broken, and `unblind` must not
  run (PR #836, section 7). For H2, a confirmation-half count below the
  power rule stops the run with no confirmatory estimate (idea 0010).
- **Not pooled.** No registered test pools the two halves (decision 0001;
  PR #836, section 5).

### 7.5 What the paper would say under each result

| H1 | H2 | What the paper says |
| --- | --- | --- |
| supported | supported | The curse reversed for the 2020 cohort, and the budget channel exists on fresh towns. The link between them is not shown; rivals named in section 6.3 stay open. |
| supported | not supported | The curse reversed; the money channel did not replicate. Budget power becomes one candidate among the rivals. |
| not supported | supported | The reversal was a feature of the exploration half; the alliance premium stands as its own result (a paper on what allies get, not on incumbency). |
| not supported | not supported | Both exploration results fail to replicate; the paper reports the registered nulls. |
| validity fails | any | H1 is reported as not credible (PR #836, section 7). |

---

## 8. Pending: campaigns 0040 and 0041

Both are active on the exploration half as of 2026-12-08. Neither changes
H1-H3. Each, if it survives, adds exploration evidence to section 6.2 and
would need its own registration to become a finding.

### 8.1 Campaign 0040: money for mayors who can run (idea 0042, not post hoc)

`research/campaigns/0040-mayors-who-can-run/campaign.md`. In the municipal
election years 2020 and 2024, does a deputy pay her base towns more often
when the town's mayor is in a first term (eligible to run) than when the
mayor is term-limited, against the same pair in the other years of that
mayor's term and the same deputy's other base towns that year? Outcome:
any individual amendment payment by the deputy to the town in the year.
Model: deputy x base town x year, 2017-2024, pair x mayor-term and
deputy-year effects, a placebo term for the first year of the term.

**For Paper 1** it is the supply side of link 3: if deputies tilt money
toward mayors who can run, they act as if the local incumbent gets the
credit. W4 cannot test credit on votes (section 6.2); this tests the
deputy's belief through her money.

**Where it stands:** the gate (s2) ran and its counts passed: 11,652
treated pair-years and 2,686 treated towns against bars of 5,000 and 800;
gate MDE 0.131 of the base rate against a bar of 0.20
(`research/explore-runs/0042/47992443349.md`, exploration half, no payment
compared by eligibility or year). The main run (s3-s4) is pending.

**How it enters the paper.** Kill rules (idea 0042): inconclusive if the
realised MDE is above 25% of the base rate; against if the 95% upper bound
is below 25% of the base rate; the placebo kills if it is at least +25% of
the base rate with p below 0.05. A positive result would go to section
6.2 as exploration evidence for link 3 and to the confirmation list. A
result "against" would weaken the credit story: deputies would not be
treating incumbents as the ones who get the credit.

### 8.2 Campaign 0041: does Pix buy the works it declares? (idea 0041, not post hoc)

`research/campaigns/0041-pix-buys-visible-works/campaign.md`. When a town
accepts Pix money declared for visible works (functions 15 Urbanismo, 26
Transporte, 13 Cultura, 27 Desporto e Lazer, 20 Agricultura), does its
committed spending on those functions in the plan year and the next rise
by much more than its own marginal budget share for them (the fungibility
benchmark, 0.17)? Official codes only: `transferegov_pix_plans` and
`function_spending_panel` (Siconfi). The estimand was chosen after seeing
idea 0028's MDEs, which are non-outcome numbers; no 2020-2024 town
spending has been read against Pix money.

**For Paper 1** it is link 2, "the money buys something voters see",
moved from votes (where it fails R-POWER) to the town's accounts.

**Where it stands:** no run yet. Idea 0041's own power check gives an MDE
of 0.165 against a gate bar of 0.20 (`research/ideas/0041-pix-buys-visible-works.md`,
kill criterion k2; a stand-in outcome, no 2020-2024 spending).

**How it enters the paper.** Kill rules (idea 0041): inconclusive if the
realised MDE is above 0.25; anticipation if the lead term is above 0.25
with p below 0.05; against if the 95% upper bound of the two-year
pass-through is below 0.42 (0.17 + 0.25). A pass-through well above 0.17
would say Pix money lands in visible works, supporting link 2 on the
exploration half. A result "against" would say Pix is largely fungible:
the money may still help the incumbent, but not by buying what it
declares.

---

## 9. Limitations

1. **One post cohort.** The reversal rests on one election (the 2020
   cohort, re-run in 2024). The split replicates across towns, not time:
   both halves share every national shock of 2021-2024. A confirmed H1 is
   a confirmed change, not a confirmed cause.
2. **The money link is unproven.** S4, S5, campaign 0016 and campaign
   0032 found no link at power; RP9 to town halls is ruled out as a third
   of the swing; links 2 and 3 fail R-POWER on votes (section 6.2). The
   alliance premium (H2) shows the channel exists, not that it moved the
   mayor's re-election.
3. **Rivals that cannot be ruled out.** The fiscal boom of the 2021-2024
   term (idea 0037), the public campaign fund (W1), party consolidation and
   federations, and alignment with the federal government. The pandemic,
   the 2015 reform and the coalition ban are ruled out as the whole story
   by timing or contrasts, not as a third of it.
4. **Federation coding.** 1,299 of 2,756 rows of 2020 inside h are in a
   party that became a 2024 federation, and a federation partner's win
   counts as the party's. The plan reports the count only; no alternative
   coding is registered (PR #836, section 8). The lit scan recommended a
   recoded H1 in the plan's robustness list.
5. **RP9 coverage.** Campaign 0033 covers only RP9 paid to town
   governments, 22% of RP9 paid.
6. **Pix plans are declarations.** Most 2020-2024 plans were filed after
   the Supreme Court's orders, so they say what was declared, not bought;
   campaign 0041 uses spending to get past this.
7. **The benchmark is matched in size, not method.** R3 has no 2000
   cohort, uses two finalists only and randomisation inference rather
   than robust bias-corrected intervals (PR #836, section 8).
8. **Post hoc lines.** R2, R3, H2's design choice and H3 were all chosen
   after seeing exploration results. On the confirmation half they are
   fair tests of fixed specifications, but their selection is part of the
   record and must be reported with them.
9. **Facts checked, and what is still open.** The fact check of
   2026-12-08 (appendix) confirmed the amendments' terms and Klašnja and
   Titiunik's effect of about -0.15 (incumbent-party analysis, 2000-2012).
   The 95% CI -0.21 to -0.10 and the bandwidth 13.55 points in
   `research/ideas/0012-incumbency-curse.md` belong to their
   covariate-adjusted estimate, -0.14 (supplementary Table S5); the CI and
   bandwidth of their main no-covariate estimate were not read. The
   re-election rates of 49% (2016), 64% (2020) and 82% (2024) are CNM
   counts as reported by the press.

---

## 10. References

From the literature scan (`research/papers/budget-power-incumbency-lit-2026-12-07.md`)
and the idea files named; "(abstract)" means only the abstract was read
there.

- Araujo Júnior, A. F. de and Pires, T. S. (2020). "A vantagem do
  incumbente nas eleições municipais e estaduais brasileiras: um estudo de
  2000 a 2018." *Revista do Serviço Público* 71(1), 69-91.
  https://revista.enap.gov.br/index.php/RSP/article/view/3992 (abstract)
- Anderson, M. and Magruder, J. (2017). "Split-Sample Strategies for
  Avoiding False Discoveries." NBER WP 23544.
  https://www.nber.org/papers/w23544
- Avelino Filho, G., Biderman, C. and Desposato, S. (2022). "Sources of
  the Incumbency (Dis)Advantage." *Brazilian Political Science Review*
  16(1).
  https://doi.org/10.1590/1981-3821202200010003 (abstract)
- Avis, E., Ferraz, C., Finan, F. and Varjão, C. (2022). "Money and
  Politics: The Effects of Campaign Spending Limits on Political Entry and
  Competition." *AEJ: Applied* 14(4), 167-199. NBER WP 23508,
  https://www.nber.org/system/files/working_papers/w23508/w23508.pdf
- Baião, A. and Couto, C. (2017). "A eficácia do pork barrel." *Opinião
  Pública* 23(3), 714-753. https://doi.org/10.1590/1807-01912017233714
  (abstract)
- Ballester Molina, S. and Mazza, M. (2023). "Covid-19 & the 2020 Brazilian
  Municipal Elections." Undergraduate thesis, Universidad de San Andrés.
  https://dspaceapi.live.udesa.edu.ar/server/api/core/bitstreams/fb70de91-3834-41a4-887b-a2d6d4c2405b/content
- Brollo, F. and Nannicini, T. (2012). "Tying Your Enemy's Hands in Close
  Races: The Politics of Federal Transfers in Brazil." *American Political
  Science Review* 106(4), 742-761 (abstract).
- Brollo, F., Nannicini, T., Perotti, R. and Tabellini, G. (2013). "The
  Political Resource Curse." *American Economic Review* 103(5),
  1759-1796. https://doi.org/10.1257/aer.103.5.1759
- Calonico, S., Cattaneo, M. and Titiunik, R. (2014). "Robust
  Nonparametric Confidence Intervals for Regression-Discontinuity
  Designs." *Econometrica* 82(6), 2295-2326.
  https://doi.org/10.3982/ECTA11757 (the bandwidth and robust intervals
  behind Klašnja and Titiunik's estimates).
- Casais, B. and Wang, H. (2025). "Emendas reelegem um prefeito?" Insper
  policy paper.
  https://www.centraldasemendas.info/central-aprendizagem/post/insper---emendas-reelegem-um-prefeito-licSGpCL1supfjJ
- Chauvin, J. P. and Tricaud, C. (2024). "Gender and Electoral
  Incentives: Evidence from COVID-19 Response." NBER WP 32410.
  https://www.nber.org/system/files/working_papers/w32410/w32410.pdf
- de Magalhães, L. (2015). "Incumbency Effects in a Comparative
  Perspective: Evidence from Brazilian Mayoral Elections." *Political
  Analysis* 23(1), 113-126. Earlier working paper, the source of the
  cohort results cited here: "Incumbency Effects in Brazilian Mayoral
  Elections: A Regression Discontinuity Design", Bristol CMPO WP 12/284
  (2012), https://ideas.repec.org/p/bri/cmpowp/12-284.html (abstract)
- De Magalhães, L., Gemignani, T. and Hirvonen, S. (2025). "Political Careers in
  Brazil: the effect of winning vs. being the runner-up." Bristol DP
  25/803.
  https://www.bristol.ac.uk/efm/media/workingpapers/working_papers/pdffiles/dp25803.pdf
- Fafchamps, M. and Labonne, J. (2017). "Using Split Samples to Improve
  Inference on Causal Effects." *Political Analysis* 25(4), 465-482.
  https://doi.org/10.1017/pan.2017.22
- Keefer, P. and Khemani, S. (2009). "When Do Legislators Pass on Pork?
  The Role of Political Parties in Determining Legislator Effort."
  *American Political Science Review* 103(1), 99-112 (MPLADS, India).
- Klašnja, M. and Titiunik, R. (2017). "The Incumbency Curse: Weak
  Parties, Term Limits, and Unfulfilled Accountability." *American
  Political Science Review* 111(1), 129-148.
  https://doi.org/10.1017/S0003055416000575
- Leal, J. G. R. P., Lima, L. D. de, Bertholini, F. and Silva, A. S. da
  (2025). "Emendas parlamentares destinadas ao Sistema Único de Saúde e a
  reeleição de prefeitos municipais do Brasil em 2024." *Cadernos de
  Saúde Pública* 41(4).
  https://www.scielo.br/j/csp/a/HQTzyt6zxq4RTcMffZY4GQP/?lang=en
  (abstract)
- Litschig, S. and Morrison, K. (2013). "The Impact of Intergovernmental
  Transfers on Education Outcomes and Poverty Reduction." *AEJ: Applied*
  5(4), 206-240. https://doi.org/10.1257/app.5.4.206 (abstract)
- Monteiro, J. and Ferraz, C. (2010 draft). "Does Oil Make Leaders
  Unaccountable?" USP TD-E15/2011.
  https://j4.fearp.usp.br/images/pesquisa/Anexos/Publicacoes/Textos_discussao/REC/2011/TD-E15-2011.pdf
- Passos, N. (2019). "Maiores transferências federais aumentam a
  probabilidade de reeleição? Evidências a partir de regressões de
  descontinuidade aplicadas a eleições municipais." *Revista de
  Desenvolvimento e Políticas Públicas* 3(2), 75-88.
  https://www.redepp.ufv.br/REDEPP/article/download/79/34 (abstract)
- Schiumerini, L. (2025). *Incumbency Bias: Why Political Office is a
  Blessing and a Curse in Latin America.* Cambridge University Press.
  https://www.cambridge.org/core/product/identifier/9781009636490/type/book
- Schaefer, B., Mancuso, W. P. and Krause, S. (2024). "Contextos
  competitivos fazem diferença? O efeito do fim das coligações
  proporcionais sobre a fragmentação partidária (2016-2020)." *E-Legis*
  16(40), 17-32. https://doi.org/10.51206/elegis.v16i40.839 (abstract)
- Wachsmann, M. (2026). "Democracy on a Budget." FGV EESP working paper,
  November 2026.
  https://michel.wachsmann.com.br/samples/Democracy_on_a_Budget.pdf

Supreme Court orders on Pix (ADI 7688, ADPF 854), from
`research/ideas/0016-strategic-vagueness.md`:
https://noticias.stf.jus.br/postsnoticias/stf-determina-transparencia-nas-emendas-pix-e-da-90-dias-para-auditoria-e-divulgacao-de-valores-recebidos/
and
https://noticias.stf.jus.br/postsnoticias/stf-libera-pagamento-de-emendas-parlamentares-condicionado-a-criterios/

## Appendix: Fact check (2026-12-08)

By the worker w-factcheck of the planner run (decided by the planner
under Gabriel's delegation of 2026-12-03, extended 2026-12-05). Each
external fact the draft states was checked against a primary source
(planalto.gov.br, the STF and Congress notes, the publisher or the
author's PDF). Only factual text was changed; no hypothesis, threshold or
exploration number. Status: correct; corrected (old -> new); or not
verified.

| # | Fact | Status | Source |
| --- | --- | --- | --- |
| 1 | EC 86/2015: individual amendments mandatory, 1.2% of net current revenue, half to health | correct (half to health added in 3.2) | https://www.planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc86.htm |
| 2 | EC 126/2022: quota 1.2% -> 2% (1.55% deputies, 0.45% senators) | correct | https://www.planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc126.htm |
| 3 | EC 100/2019: bench amendments mandatory (0.8% in 2020, then 1%) | correct | https://www.planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc100.htm |
| 4 | EC 105/2019: Pix to states, DF and towns, no agreement, at least 70% capital spending, in force 2020 | correct | https://www.planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc105.htm |
| 5 | RP9 in budget years 2020-2022; struck down 19 Dec 2022 (ADPFs 850, 851, 854, 1014) | correct (ruling added in 3.2) | https://portal.stf.jus.br/noticias/verNoticiaDetalhe.asp?idConteudo=499330&ori=1 |
| 6 | Pix work plans, 1 Aug 2024 | corrected: "ADI 7688 joined to ADPF 854" -> ADI 7688 (plenary 16 Aug 2024), which also ordered the dedicated bank account | https://www2.camara.leg.br/orcamento-da-uniao/estudos/2024/analise-das-principais-decisoes-do-stf-acerca-de-emendas-parlamentares-atualizacao-26-09-24 |
| 7 | Pix rules from 2025 | corrected: "from 2025, a prior plan and a dedicated bank account; transfers of 2020-2024 got 60 days" -> from 2025 the plan must be approved before transfer; transfers of 2024 and earlier got 60 days (2 Dec 2024) | https://www12.senado.leg.br/orcamento/documentos/estudos/tipos-de-estudos/notas-tecnicas-e-informativos/nota-informativa-decisoes-stf-versao-final.pdf |
| 8 | EC 97/2017: no coalitions in proportional races from 2020 | correct | https://www.planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc97.htm |
| 9 | Corporate-donation ban (ADI 4650, 17 Sep 2015), first municipal use 2016 | correct | https://portal.stf.jus.br/noticias/verNoticiaDetalhe.asp?idConteudo=300015 |
| 10 | Spending caps and 45-day campaign, 2016 (Lei 13.165/2015) | correct (campaign from 15 August) | https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2015/lei/l13165.htm |
| 11 | FEFC (Lei 13.487/2017), first municipal use 2020 | correct | https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2017/lei/l13487.htm |
| 12 | Party federations (Lei 14.208/2021), 2024 first municipal use | correct | https://www.planalto.gov.br/ccivil_03/_ato2019-2022/2021/lei/L14208.htm |
| 13 | Run-off above 200,000 voters (CF art. 29 II) | correct | https://temasselecionados.tse.jus.br/temas-selecionados/apuracao-de-votos-e-eleicoes-extraordinarias/eleicao-majoritaria |
| 14 | Two consecutive mayoral terms (EC 16/1997) | correct | https://www.planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc16.htm |
| 15 | US earmarks banned 2011, restored for FY2022 | correct | https://www.everycrsreport.com/reports/R46722.html |
| 16 | Philippine PDAF struck down 2013 (Belgica v. Ochoa, 19 Nov 2013) | correct | https://www.lawphil.net/judjuris/juri2013/nov2013/gr_208566_so_2013.html |
| 17 | Mayoral candidacies 18,416 (2020), 15,573 (2024) | correct | https://www.camara.leg.br/noticias/1099005-tse-divulga-numero-de-candidatos-nas-eleicoes-municipais-2024 |
| 18 | Registered parties 35 (2016), 29 (2024) | correct (29 from TSE; 35 from Senado news) | https://www.tse.jus.br/comunicacao/noticias/2024/Dezembro/confira-na-pagina-do-tse-informacoes-sobre-os-29-partidos-registrados |
| 19 | Re-election of mayors who ran: 49% (2016), 64% (2020), 81-82% (2024) | correct as CNM counts reported by the press (2,461 of 3,006 in 2024) | https://www.cnnbrasil.com.br/eleicoes/reeleicao-de-prefeitos-em-2024-e-a-maior-da-historia-do-brasil-veja-numeros/ |
| 20 | Spending caps kept their real value to 2024, cited to Avis et al. (2022) | not verified: the paper studies 2016 only; attribution removed | https://www.nber.org/papers/w23508 |
| 21 | Klašnja and Titiunik (2017), APSR 111(1), 129-148; term limits plus weak parties; local linear, triangular kernel, MSE-optimal bandwidth | correct | https://doi.org/10.1017/S0003055416000575 |
| 22 | Their party effect about -0.15, elections 2000-2012 | correct (incumbent-party analysis, cohorts 2000-2008; the whole paper covers 1996-2012); by cohort -0.19, -0.09, -0.16 | supplementary appendix, https://static.cambridge.org/content/id/urn:cambridge.org:id:article:S0003055416000575/resource/name/S0003055416000575sup001.pdf |
| 23 | "-0.15 (95% CI -0.21 to -0.10; bandwidth 13.55 points)" | corrected: the CI and h = 13.55 belong to the covariate-adjusted estimate, -0.14 (Table S5); sections 5.1 and 9 now say so | same appendix |
| 24 | CI and bandwidth of their main no-covariate estimate | not verified (main table not read) | - |
| 25 | de Magalhães (2015) | corrected: *Political Analysis* 23(1), 113-126; the cohort finding is from the 2012 working paper (CMPO 12/284), not the 2015 abstract | https://ideas.repec.org/p/bri/cmpowp/12-284.html |
| 26 | Araújo et al. (2020) | corrected: Araujo Júnior and Pires (2020), RSP 71(1), 69-91; finding correct | https://revista.enap.gov.br/index.php/RSP/article/view/3992 |
| 27 | De Magalhães, Gemignani and Hirvonen (2025): no advantage for mayors | correct | https://www.bristol.ac.uk/efm/media/workingpapers/working_papers/pdffiles/dp25803.pdf |
| 28 | Ballester Molina and Mazza (2023): slight, non-significant disadvantage | corrected: not significant at the optimal bandwidth without covariates; significant at a 5% bandwidth and with covariates | https://dspaceapi.live.udesa.edu.ar/server/api/core/bitstreams/fb70de91-3834-41a4-887b-a2d6d4c2405b/content |
| 29 | Avelino Filho, Biderman and Desposato (2022), BPSR 16(1) | correct | https://doi.org/10.1590/1981-3821202200010003 |
| 30 | Schiumerini (2025), CUP book on incumbency bias | correct | https://www.cambridge.org/core/product/identifier/9781009636490/type/book |
| 31 | Schiumerini: Brazilian mayors had an advantage only in the commodity boom (the basis of "a revenue surge should lift the curse") | not verified: from an interview; the book was not read | https://democracyparadox.com/2025/12/10/luis-schiumerini-on-incumbency-bias/ |
| 32 | Passos (2019), RDPP 3(2), 75-88 | correct | https://www.redepp.ufv.br/REDEPP/article/download/79/34 |
| 33 | Calonico, Cattaneo and Titiunik (2014), *Econometrica* 82(6), 2295-2326 | correct | https://doi.org/10.3982/ECTA11757 |
| 34 | Chauvin and Tricaud, NBER WP 32410 | corrected: title "...Evidence from Crisis Response" -> "...Evidence from COVID-19 Response" (2024) | https://www.nber.org/papers/w32410 |
| 35 | Brollo, Nannicini, Perotti and Tabellini (2013), AER 103(5), 1759-1796; transfers raise re-election | correct (+4 points for 10% more transfers) | https://doi.org/10.1257/aer.103.5.1759 |
| 36 | Litschig and Morrison (2013), AEJ: Applied 5(4), 206-240 | correct | https://doi.org/10.1257/app.5.4.206 |
| 37 | Monteiro and Ferraz, oil royalties and re-election | correct (+16 points in 2000; no advantage from 2004) | https://j4.fearp.usp.br/images/pesquisa/Anexos/Publicacoes/Textos_discussao/REC/2011/TD-E15-2011.pdf |
| 38 | Avis, Ferraz, Finan and Varjão (2022), AEJ: Applied 14(4), 167-199 | correct | https://www.nber.org/papers/w23508 |
| 39 | Baião and Couto (2017): allied towns get more amendment money | correct ("allied" = co-partisan mayor; pages 714-753) | https://doi.org/10.1590/1807-01912017233714 |
| 40 | Brollo and Nannicini (2012), APSR 106(4) | correct (pages 742-761) | https://ideas.repec.org/a/cup/apsrev/v106y2012i04p742-761_00.html |
| 41 | Leal et al. (2025), CSP: health amendments, positive association with 2024 re-election | correct (CSP 41(4)) | https://www.scielo.br/j/csp/a/HQTzyt6zxq4RTcMffZY4GQP/?lang=en |
| 42 | Casais and Wang (2025): no direct effect, fewer candidates | correct; "preliminary" not verified (PDF not read) | https://www.centraldasemendas.info/central-aprendizagem/post/insper---emendas-reelegem-um-prefeito-licSGpCL1supfjJ |
| 43 | Keefer and Khemani (2009), APSR, MPLADS | correct (103(1), 99-112) | https://ideas.repec.org/a/cup/apsrev/v103y2009i01p99-112_09.html |
| 44 | Anderson and Magruder (2017); Fafchamps and Labonne (2017) | correct (NBER WP 23544; *Political Analysis* 25(4), 465-482) | https://www.nber.org/papers/w23544 |
| 45 | E-Legis 16(40) on the coalition ban | correct (Schaefer, Mancuso and Krause 2024) | https://e-legis.camara.leg.br/cefor/index.php/e-legis/article/view/839 |
| 46 | Wachsmann (2026), FGV EESP | correct | https://michel.wachsmann.com.br/samples/Democracy_on_a_Budget.pdf |
| 47 | Before 2015 the executive "used payment to reward loyalty" (Baião et al. 2018; Bonfim et al. 2023) | corrected -> "favoured coalition members and ministers' co-partisans"; Bonfim et al. question the roll-call bargaining view | https://doi.org/10.1590/0103-335220182502 ; https://doi.org/10.1590/1981-3821202300020001 |

Counts: 36 correct (one with a detail not verified, row 42), 8
corrected, 3 not verified. The correction that
matters most for the design: the 13.55-point bandwidth that idea 0012
copies (h = 0.135) is the bandwidth of Klašnja and Titiunik's
covariate-adjusted estimate (-0.14), not a verified bandwidth of their
headline -0.15. The choice of h stays as registered; only its description
changed.

## Records this draft rests on

- Dossier: `research/papers/budget-power-incumbency.md`; literature:
  `research/papers/budget-power-incumbency-lit-2026-12-07.md`.
- Ideas: `research/ideas/0010-amendments-share-of-quota.md`,
  `0012-incumbency-curse.md`, `0037-fiscal-cycle-curse.md`,
  `0038-pix-allies-instrument.md`, `0041-pix-buys-visible-works.md`,
  `0042-money-for-mayors-who-can-run.md`.
- Campaign reports: `research/campaigns/0014-incumbency-curse/report.md`,
  `0016-budget-power-link/report.md`, `0017-curse-rivals/report.md`,
  `0033-rp9-reversal/report.md`, `0037-pix-allies-post-hoc/report.md`;
  active: `0040-mayors-who-can-run/campaign.md`,
  `0041-pix-buys-visible-works/campaign.md`.
- Decisions: 0001, 0007, 0008, 0011, 0017.
- Registration: draft PR #836 (not merged).
