# Idea candidates, 2026-12-19: what does removing oversight from a transfer do?

Written 2026-12-19 by a worker of the planner run (run issue #1034).
Decided by the planner under Gabriel's delegation of 2026-12-03 (extended
2026-12-05 and 2026-12-07). Nothing here reads an outcome.

Run question (Gabriel, 2026-12-19): what does removing oversight from a
transfer do? Pix amendments (transferências especiais, EC 105/2019) reach
town halls with no project, no agreement and weak audit, against tied
transfers. Nine candidates were screened. None passes with margin. One
(C4, random audit history) is worth a counts-only gate. One (C2) needs an
acquisition before any power number. Seven are parked.

Rule of the screen: the smallest effect worth knowing is stated first, with
its source. MDE = 2.8016 x SE (80% power, 5% two-sided; decision 0007;
`src/terrain/power.py`). FILE needs MDE at most 0.8 x the smallest effect.
GATE FIRST means the MDE cannot be computed from records. PARK means it
fails, with the ratio.

## What was read, and what was not

- Records on main: `AGENTS.md`, `research/agent-notes.md`,
  `research/papers/idea-candidates-2026-12-07.md` and `-12-08d.md`,
  `research/papers/idea-screen-2026-12-07.md`,
  `research/papers/budget-power-incumbency.md` (section 3),
  `research/ideas/0016`, `0028`, `0032`, the reports of campaigns 0041,
  0042 and 0045, `data/contracts/deputy_base_panel.md`,
  `amendments_monthly_2024.md`, `mides_shows.md`, `transferegov_pix_plans.md`,
  the manifests `data/manifests/build/deputy_base_panel.json`,
  `build/transferegov_pix_plans.json` and
  `acquire/mides_commitment_counts.json`, `src/terrain/siconfi.py`,
  `data/approved-publishers.yaml`.
- Not read: the bucket, any data file, the confirmation half, anything
  sealed. Every count below is copied from a record, with its path.
- Calculations: `terrain.power` functions on copied numbers
  (`uv run python -c`), nothing else. Inputs that are not records are
  marked "assumption".
- Literature: web searches of 2026-12-19, search results only. Legal sites
  were not fetched: every legal fact below is "not verified in the legal
  text" unless a record on main verified it (idea 0016's table did, for the
  STF orders of 1 Aug, 8 Aug and 2 Dec 2024). "To verify" marks what the
  searches did not confirm.

## C1. Marginal list seats, base-town money, and the mayor's party in 2024

**Design.** Federal-deputy candidates who narrowly won or lost a list seat
in 2018 (money of 2021-2022) and in 2022 (money of 2023-2024). Unit: a
candidate's base town (at least 5% of the town's deputy votes, idea 0035's
rule). Running variable: the vote gap to the list's last seat. First stage:
the town's amendment money in the mayor's 2021-2024 term. Outcome: the
party of the 2020 winner wins again in 2024 (0 or 1), every town. 2014
does not serve this outcome: its money ends in 2018. It is the untried
money-to-reversal design of the Paper 1 dossier.

**Who cares outside Brazil.** It would say whether discretionary money
from a legislator buys local incumbents' survival, from seat luck and not
from alliances. That is the missing causal step in the pork and incumbency
literatures of any open-list system.

**Counts from records.** Exploration base pairs of sitting deputies:
10,547 (2014), 9,581 (2018), 8,920 (2022); 19.14, 18.25 and 16.74 base
towns per deputy (`data/manifests/build/deputy_base_panel.json`, notes).
So about 525 deputies with a base in 2018. The exploration half has 2,783
towns (`research/explore-runs/0041/48002623822.md`). No record counts
towns near a seat margin. Losing candidates are not in
`deputy_base_panel` (`data/contracts/deputy_base_panel.md`: only deputies
who sat are linked); a build from `tse_general` would be needed.

**Smallest effect worth knowing, first.** 0.072 in win probability, a
third of the reversal 0.216 (`research/papers/budget-power-incumbency.md`,
section 3). That is the bar for all amendment money. One marginal seat
moves only part of a town's money (a town is the base of about 3.5 sitting
deputies: 9,581 pairs over at most 2,783 towns), so the bar on the reduced
form is below 0.072.

**MDE.** Outcome SD 0.5 (a 0/1 outcome near one half; bound, not a
record). Planner's count, 1,800 towns, 900 per side (assumption):
`se_rd_local_linear` gives SE 0.0516 and MDE 0.145 (triangular), 0.132
(uniform); 0.159 with candidate clusters (5.1 towns per candidate, ICC
0.05, both assumptions; `design_effect` 1.205). A plain difference in
means, no slope: 0.066. At the ceiling, every exploration town used (1,391
per side): 0.116 (triangular), 0.106 (uniform).

**Check of the planner's bound.** The planner's 0.11-0.14 holds. The
records cannot give "1,800 towns", but they cap it at 2,783, and the
design fails at the cap: 0.106-0.116 against 0.072, 1.5-1.6x. At 1,800
towns: 1.8-2.2x. Both halves together would give about 0.075-0.082 at the
cap, still above the bar, before the first stage dilutes it.

**Threats.** Suplentes take office when seat holders become ministers,
state secretaries or mayors (2020), so the seat is fuzzy. 2018 lists were
coalitions; 2022 lists were parties or federations with a new rule for
leftover seats (not verified in the legal text), so the margin is not the
same object in both years. Losers' bases are smaller. The base rule reads
t0 votes, which is fine, but a loser's CGU author link does not exist.

**Closest work.** Boas, Hidalgo and Richardson (2014, *Journal of
Politics* 76(2)): close Chamber races, donor firms' contracts.
Firpo, Ponczek and Sanfelice (2015, *Journal of Development Economics*
116): close Chamber races, amendments to towns that elected the deputy.
Avelino, Biderman and Desposato, "Sources of the Incumbency
(Dis)Advantage" (*Brazilian Political Science Review*; year to verify):
inter- and intra-party seat thresholds. "Carreiras políticas na Câmara dos
Deputados: uma análise quase-experimental" (*Dados*; authors and year to
verify). Method for list seats: Folke (2014, *JEEA*) and Kotakorpi,
Poutvaara and Terviö (2017, *Journal of Public Economics*), both to
verify. New here: the mayor's result as the outcome. No paper found does
it.

**Verdict: PARK.** MDE 0.106-0.159 against at most 0.072: 1.5-2.2x, at
any town count the half allows.

## C2. Crowd-out: does a Pix real lower own taxes or own-funded investment?

**Design.** Town-year panel, 2013-2024. Outcomes: own tax revenue (IPTU,
ISS, ITBI) and investment net of capital transfers, reais per inhabitant.
Treatments: Pix reais and tied amendment reais per inhabitant, same year
and next. Town and year effects, town clusters, lead terms. Contrast: the
Pix slope minus the tied slope.

**Who cares outside Brazil.** Whether grants crowd out local taxes
depends on the strings attached; here the same donor sends the same town
money with and without strings. That is a direct test of what
conditionality does to local tax effort.

**Data.** Not acquired. Acquired Siconfi files are DCA Annex I-E only
(spending by function; `src/terrain/siconfi.py`). Spending by economic
category (3 current, 4 capital, 4.4 investment) is DCA Annex I-D, same API
and parameters, checked on one town in 2022
(`research/ideas/0032-what-the-money-buys.md`): 12 years, about 70 minutes
per year. Own tax revenue is in the DCA revenue annex, Annex I-C
(receitas orçamentárias; annex name from the Tesouro API's annex list as
recalled, not checked this session: to verify on one town).

**Smallest effect worth knowing, first.** A gap of 0.10 reais of own tax
per real between Pix and tied money. This is a judgement: no published
size per real of an untied amendment was found. The published anchor is
far larger: about 0.97 reais of tax per real of transfer lost (NBER
working paper 32440; authors, as recalled, Ferraz, Foremny and Santini:
to verify).

**MDE.** Not computable from records: no record holds the within-town
spread of own tax revenue or of investment. For scale only: the recorded
flypaper SE is 0.068 reais of total spending per real of Pix (OLS, town
and year effects; `research/ideas/0028-pix-label.md`). If own tax revenue
varies within towns 15% to 30% as much as total spending (assumption),
the SE is 0.010-0.020 and the MDE 0.029-0.057 per real, under 0.10.

**The identification problem (campaign 0041).** Lead term 0.2004 (p
0.00193) and flypaper slope 3.644
(`research/campaigns/0041-pix-buys-visible-works/report.md`): towns' own
plans drive Pix timing. Direction of the bias:

- Own taxes: upward. A town that is building asks for Pix and collects
  more ISS on construction in the same years. Crowd-out is hidden.
- Own-funded investment: upward. The town's own plan raises its own
  investment when Pix arrives. Crowd-out is hidden.
- Pix minus tied on own investment: downward by rule. Tied transfers
  require the town's counterpart money (not verified in the legal text),
  which is booked as own investment.

So OLS can show crowd-out only against its bias, and a zero or positive
slope says nothing.

**Closest work.** Gadenne (2017, *AEJ: Applied* 9(1): 274-314): Brazilian
towns spend tax revenue better than transfer revenue. Litschig and
Morrison (2013, *AEJ: Applied*) and Mattos, Rocha and Arvate (2011), via
idea 0028. Flypaper: Hines and Thaler (1995), Knight (2002), via idea
0028. Pix studies are descriptive (Barbosa 2025, via the idea screen of
2026-12-07; a Tesouro study of 2020-2023 found in search). New: tied
against untied money from one donor.

**Verdict: GATE FIRST.** The gate needs two acquisitions (DCA Annex I-C
and I-D, 2013-2024) and then two numbers on 2013-2019 rows only: the SD
of own tax revenue per inhabitant, and of investment per inhabitant,
after town and year effects. Even if it passes, the test is one-sided.

## C3. Capital floor in the accounts: is the pass-through below 70%?

**Design.** Town-year panel, 2020-2024. Outcome: capital spending per
inhabitant (DCA Annex I-D, not acquired). Treatment: Pix reais per
inhabitant, same year plus next. Town and year effects, town clusters.
Test: cumulative pass-through below 0.70, the floor of EC 105/2019 (at
least 70% in capital spending; not verified in the legal text).

**Who cares outside Brazil.** A floor with no audit is a pure test of
whether a legal earmark binds a government's allocation without
enforcement. It is the government-side twin of the labelled cash
transfer literature.

**Smallest effect worth knowing, first.** A shortfall of 0.20 below the
floor (pass-through 0.50 or less). Judgement: two of every seven floor
reais diverted. The full gap, floor binding (0.70) against full
fungibility (a town's marginal capital share, of the order of 0.10,
assumption), is 0.60.

**MDE.** No record holds the within-town spread of capital spending.
Stand-ins from records, both on works functions, not on capital:

- OLS, obras class, per real declared: MDE 0.13 (SE 0.046;
  `research/ideas/0028-pix-label.md`).
- Campaign 0041's realised SE on visible functions: 0.1405, MDE 0.394
  (`research/campaigns/0041-pix-buys-visible-works/report.md`). Its gate
  stand-in had promised 0.165; the realised MDE was 2.4 times that.

Against 0.20: 0.65x with the stand-in, 1.97x with the realised SE.

**Check of the planner's note.** Confirmed. The bias is upward (C2), so
only a pass-through significantly below 0.70 would inform. Campaign 0041
found 1.348 reais per real on declared functions (interval 1.073 to
1.623). A capital pass-through below 0.70 is not to be expected.

**Closest work.** Idea 0028's list: Kooreman (2000, *AER*), Beatty and
others (2014), Benhassine and others (2015), IPEA (2025, health
amendments). No study of the floor in the accounts was found. A São Paulo
audit court survey of 644 towns on Pix (2025, article found in search,
not read) is descriptive.

**Verdict: PARK.** Realised-SE MDE 0.394 against 0.20: 1.97x. Also
one-sided, with the prior against it.

## C4. Random audit history and the demand for unmonitored money

**Design.** CGU's municipal audit lotteries (from 2003; Portaria 247 of
June 2003, per search) drew towns at random. Compare towns ever drawn
with eligible towns never drawn, within state (the draws were stratified
by state: to verify) and population class. Outcome 1: Pix as a share of
deputies' individual amendment money to the town, 2020-2024. Outcome 2,
reported: current share of Pix plan value and share of plans impeded
(`transferegov_pix_plans`, `plan_status`). All outcomes are on main. The
only new input is the list of drawn towns.

**Who cares outside Brazil.** Random audits are the best-identified
anti-corruption tool in the literature, and their long-run effect on how
governments choose instruments is unknown. If audited towns later shift
away from unmonitored money, monitoring has a memory; if not, its effect
is bought audit by audit.

**Counts.** Avis, Ferraz and Finan's sample has 1,949 municipalities
(search result). As recalled from the paper, 2,241 audits over 40
lotteries to February 2015: to verify. An ENAP monograph counts 1,871
towns by the 33rd draw (2010; search result). Eligibility: towns up to
500,000 inhabitants, capitals excluded (press reports of 2009; J-PAL
summary); lower population caps in the first draws (to verify by round).
From August 2015 the programme changed to a non-random selection matrix
(press reports), so only draws 1-40 count. The list: each draw's towns
are in CGU's convening portarias and reports on gov.br/cgu ("edições
anteriores"); also in the replication files of Avis, Ferraz and Finan
(2018) and Colonnelli and Prem (2022) (to verify that they are open).
CGU is not yet a publisher in `data/approved-publishers.yaml`; an owner
acquire would be needed. The list holds town names only, no person.
Exploration half, by halving (decision 0011): about 975 drawn and 1,785
eligible never drawn (5,570 towns less about 65 not eligible, less
1,949, halved; assumptions).

**Smallest effect worth knowing, first.** 0.04 in the Pix share: 8% of a
mean share of about 0.5. The 8% is Avis, Ferraz and Finan's (2018)
effect of a past audit on later corruption (search result). The mean
share 0.5 is an assumption: no record holds the town-level Pix share.

**MDE.** `se_diff_means(sd, 975, 1785)`. No record holds the spread of
the Pix share, so the SD is an assumption:

| SD of the town's Pix share | SE | MDE | Against 0.04 |
| --- | --- | --- | --- |
| 0.50 (the bound for a share) | 0.0199 | 0.056 | 1.39x |
| 0.35 | 0.0139 | 0.039 | 0.98x |
| 0.30 | 0.0119 | 0.033 | 0.84x |
| 0.25 | 0.0100 | 0.028 | 0.70x |

It passes with margin only if the SD is at most 0.287.

**Threats.** The audits are 5 to 21 years older than the money, and
mayors changed: the 8% was measured a few years after the audit, so the
true bar may be lower than 0.04. Deputies, not towns, choose the
instrument; a town's wish shows only through requests. Eligibility caps
changed by round, so "never drawn" must be defined on towns eligible in
every round used. Drawn towns differ in nothing else by design, which no
other candidate here can say.

**Closest work.** Ferraz and Finan (2008, *QJE*; 2011, *AER*): audits,
voters and re-election incentives. Avis, Ferraz and Finan (2018, *JPE*
126(5): 1912-1964): past audits cut later corruption by 8% and raise
legal action by 20%. Colonnelli and Prem (2022, *Review of Economic
Studies* 89(2): 695-732): firms after audits. Lauletta, Rossi and Ruzzier
on audits and hiring (to verify). None reads later transfers by
instrument. New: audit history against the choice of unmonitored money.

**Verdict: GATE FIRST.** The gate must produce, with no contrast read:
(1) the number of exploration towns ever drawn in draws 1-40 and of
exploration towns eligible in every draw and never drawn (bar: at least
900 and 1,600); (2) the SD of the town's 2020-2024 Pix share of
individual amendment money over all exploration towns, computed before
the audit list is joined (bar: at most 0.287), and its mean (to restate
the 8% in share points before the main run).

## C5. State audit courts' own Pix rules, staggered

**Design.** After TCU Acórdão 518/2023 (local audit courts audit how Pix
is spent; not verified in the legal text), compare towns in states whose
court set Pix reporting rules early with towns in states that set them
late. Outcome: Pix plan composition and Pix received.

**Who cares outside Brazil.** Decentralised audit of central money is
the rule in federations. Whether the local auditor's own rule changes
what local governments do with untied money is a general question.

**What the search found, with dates.**

- TCE-SP: Comunicado SDG 57/2023 on art. 166-A transfers (2023; day to
  verify); Comunicado SDG 05/2024 passing on TCU's rule; a survey of its
  644 towns and an audit of 100 towns in 2024; a Pix panel in December
  2024.
- TCE-PB: a seminar on transferências especiais on 21 Aug 2023 (a file
  name; no rule found).
- TCE-PI: Instrução Normativa 05/2025 (December 2025).
- TCE-MG: Instrução Normativa 05/2025, issued after an STF order of 23
  Oct 2025 in ADPF 854 that made the federal traceability model
  mandatory for every state and town (search result; not verified in the
  legal text).
- TCE-PR, TCE-RS, TCM-BA, TCE-PE: no dated Pix rule found in two
  searches (to verify on each court's site).
- National: TCU Instrução Normativa 93 of 17 Jan 2024; Lei Complementar
  210 of 25 Nov 2024 (`research/ideas/0016-strategic-vagueness.md`).

**Power.** At most 26 clusters (26 states; the Federal District has no
towns). With 13 against 13, the MDE is 1.10 state-level SDs of the
outcome (`z_multiplier` x sqrt(2/13)), before small-cluster corrections.
With one confirmed early state, randomisation inference cannot reject
below p = 1/26. The national rules of January 2024, November 2024 and
October 2025 leave a window of about two years in which states differ.

**Smallest effect worth knowing.** 0.223 log points of Pix (Gabriel's
25% rule, idea 0010). No state-level SD is on record, so no ratio.

**Verdict: PARK.** At most 26 clusters, one early mover confirmed, and
the timing is each court's choice.

## C6. The 2024 suspension as a delay shock

**Design.** STF suspended mandatory amendments on 14 Aug 2024 (ADI 7697;
confirmed by search, STF news) and released payments with conditions on
2 Dec 2024 (ADPF 854; `research/ideas/0016-strategic-vagueness.md`,
fact 3). Towns with 2024 Pix committed but unpaid on 14 Aug against towns
paid just before. Outcome: monthly town commitments, August to November
2024 against earlier months (MiDES).

**Who cares outside Brazil.** A court-ordered freeze is a clean liquidity
shock to local governments. It would show how far towns smooth a delayed
grant, which matters wherever transfers arrive late.

**Counts from records.**

- Timing of Pix: no record gives Pix by month. Campaign 0045's rows:
  419 with Pix in 2023, 137 with Pix in January-September 2024, of 467
  with any (`research/campaigns/0045-allied-pix-rerun/report.md`).
  `amendments_monthly_2024` holds the months to October 2024 for cycle B
  keys only (about 12,800 exploration keys;
  `data/contracts/amendments_monthly_2024.md`). It holds payments, not
  commitments, so "committed but unpaid" is not on main.
- MiDES 2024: 15,083 town-months
  (`data/manifests/acquire/mides_commitment_counts.json`), about 1,257
  towns, in three states with 2024 data (MG, PR, SC;
  `data/contracts/mides_shows.md`). Exploration half: about 628 towns.
  With 82% holding a 2024 plan (4,576 of 5,570;
  `research/ideas/0032-what-the-money-buys.md`): about 515. If a quarter
  were unpaid on 14 Aug (assumption): about 125 against 390.

**Smallest effect worth knowing, first.** 0.06 log points of four-month
commitments: a delayed R$100 per inhabitant against about R$1,670 of
spending in four months (R$5,000 a year, idea 0032's approximation), if
fully passed through. Judgement, from the money's size.

**MDE.** `se_diff_means(0.35, 125, 390)`: SE 0.036, MDE 0.101. The 0.35
is an assumed SD of a town's change in log monthly commitments; no
record holds it. Ratio 1.7x. With the SD at 0.5: 2.4x.

**Threats.** The 1 Aug 2024 order on Pix came first (idea 0016, fact 1),
with exceptions for works under way and calamities (fact 2). The
election-year transfer freeze (Lei 9.504 art. 73; not verified in the
legal text) already held from early July, so "paid just before" mostly
means paid by early July. Towns unpaid in August are the slow filers,
not a random set. Three states only.

**Closest work.** None found on the 2024 suspension as a shock. General:
late grants and local smoothing (not searched in depth: to verify).

**Verdict: PARK.** 1.7-2.4x on assumed inputs, three states, treatment
status not on main and not random.

## C7. Connected and sanctioned firms where Pix arrives

**Design.** Town-year: share of municipal contract value won by firms on
the federal sanctions lists (CEIS, CNEP) or linked to the deputy or the
mayor, against Pix received.

**Who cares outside Brazil.** It is the direct corruption test of
unmonitored money: who gets the contracts. Every aid and grant debate
asks it.

**Sources for a supplier id per municipal contract.**

- MiDES: none in what is on main. The `empenho` table's 25 columns hold
  no supplier (`data/contracts/mides_shows.md`). Other MiDES tables
  (bidders) are not on record: to verify. Base dos Dados forks may never
  select CNPJ columns (`data/approved-publishers.yaml`).
- PNCP API: contracts with the supplier's CNPJ, from 2021, full use only
  once Lei 14.133 became the only regime (end of 2023: to verify). Towns
  up to 20,000 inhabitants have six years from 1 Apr 2021 to comply with
  its disclosure rules (art. 176; search result), so until about April
  2027 they may be absent. That is about two thirds of towns (to
  verify), and the towns where Pix weighs most.
- State audit courts' open data: supplier ids exist where courts publish
  payments (Paraná's holds `nrDocCredor`;
  `data/contracts/tcepr_shows.md`). One state per source, each with its
  own format.

**Identifiers.** Suppliers include people (CPF) and one-person firms
whose names are the owner's. Links to a deputy or mayor need the
partners' registry, with names. AGENTS.md (personal identifiers) allows
these in memory only, salted.

**Smallest effect worth knowing and MDE.** Not stated: no record gives
the base rate of sanctioned suppliers, which is likely far below 1% of
contracts (assumption).

**Closest work.** Boas, Hidalgo and Richardson (2014, *Journal of
Politics*): donor firms' contracts after close Chamber wins. Braga de
Melo and Pinho Neto (2026, NICEP discussion paper 2026-01): connected
firms after close mayoral races. A PUC-Rio dissertation (2025; CE, PR,
SP) finds no favouritism at the discontinuity. Colonnelli and Prem (2022).
New: the transfer instrument as the treatment.

**Verdict: PARK.** No source on main; the national source misses small
towns until 2027; identifiers. No ratio can be computed. It reopens when
PNCP covers towns under 20,000.

## C8. What Pix plans declare, before and after prior approval

**Design.** From `transferegov_pix_plans`: current against capital value
per plan, plans under the 70% floor, impeded plans, for plan years
2025-2026 (plans approved before payment) against 2020-2024.

**Who cares outside Brazil.** It documents what recipients say they will
do with untied money once they must say it first. It is a description,
not an effect.

**Counts from records.** 58,990 plans; 57,287 of municipalities; 28,876
plans of 2,757 exploration towns
(`data/manifests/build/transferegov_pix_plans.json`). By plan year
(`research/ideas/0032-what-the-money-buys.md`): 1,629 (2020), 4,702,
8,514, 9,273, 10,934 (2024), 13,177 (2025), 10,761 (2026). The
capital-current split covers 1.000 of plan value in every year. Legacy
plans ("Legado ADPF 854"): 34,337 in all, 0.965 to 0.997 of plan rows of
each amendment year 2020-2024 and 0 in 2025-2026
(`research/ideas/0016-strategic-vagueness.md`).

**Check of the planner's view.** Confirmed.

- No control group: every town is under prior approval from 2025.
- The "before" plans were written after 2 Dec 2024 about money already
  spent. Before against after compares two kinds of document.
- The break coincides with the new mayoral term (2025).
- One point to add: the floor binds the money, not each plan (not
  verified in the legal text), so "plans under 70%" needs a rule per
  town or per amendment, fixed before reading.

One record mismatch: the planner's brief says "campaign 0047's gate".
Main has no campaign 0047. Idea 0047 (lame-duck money) is campaign 0046.
The counts belong in the gate of the next campaign on this question,
whatever its number.

**Verdict: PARK as a campaign.** Descriptive; report its counts as lines
of the next gate.

## C9. A candidate of the worker's own

None filed. No design found while reading beats C4 on both power and
the outside test.

One note, not screened: the vote return to an unmonitored real. Pairs of
a deputy and a base town (9,581 exploration pairs of 2018), the deputy's
change in vote share in the town from 2018 to 2022 (`d_share` in
`deputy_base_panel`), on Pix and tied reais of 2020-2022, with deputy
and town effects. It asks why legislators want oversight removed: does
an untied real buy more votes? No record on main reads `d_share` by
instrument (search of `research/`). But deputies choose where Pix goes,
so it is a selection-on-observables design, and no record holds the
spread of `d_share`. It would be GATE FIRST at best. Baião and Couto
(2017, *Opinião Pública*) is the closest paper.

## Ranked table

| Rank | Candidate | Verdict | MDE against the bar | What it needs |
| --- | --- | --- | --- | --- |
| 1 | C4 random audit history | GATE FIRST | 0.028-0.056 against 0.04 (0.70x to 1.39x; SD of the share assumed) | The list of towns drawn in draws 1-40 (owner acquire); a counts gate: at least 900 drawn and 1,600 never drawn exploration towns, SD of the Pix share at most 0.287, its mean |
| 2 | C2 crowd-out of own taxes | GATE FIRST | Not computable; 0.029-0.057 against 0.10 if own taxes vary 15-30% as much as total spending (assumption) | DCA Annex I-C and I-D, 2013-2024 (two acquires); within-town SD of own tax revenue and of investment, 2013-2019; one-sided test only |
| 3 | C3 capital floor in the accounts | PARK | 0.13-0.39 against 0.20 (0.65x stand-in, 1.97x realised) | Annex I-D; a design that is not biased upward |
| 4 | C1 marginal list seats | PARK | 0.106-0.159 against at most 0.072 (1.5x to 2.2x) | Nothing on this half; fails at the cap of 2,783 towns |
| 5 | C6 the 2024 suspension | PARK | 0.10-0.14 against 0.06 (1.7x to 2.4x; SD assumed) | Commitment dates of Pix; more states in MiDES 2024 |
| 6 | C7 connected and sanctioned firms | PARK | Not computable | PNCP coverage of towns under 20,000 (after April 2027); a rule for supplier ids |
| 7 | C5 state audit courts | PARK | 1.10 state-level SDs; at most 26 clusters | Nothing: the cluster count is fixed |
| 8 | C8 what plans declare | PARK as a campaign | No test | Report its counts in the next gate |
| - | C9 | None | - | - |

## What the screen means for the question

- No design on main, or one build away, can show at power what removing
  oversight does to what towns do with the money; towns' own plans drive
  Pix timing (campaign 0041), and every town-panel design inherits that.
- The one source of random variation in oversight is the old audit
  lottery (C4). It tests the demand side: whether monitored towns later
  avoid, or seek, unmonitored money. It needs one public list and a
  counts gate.
- The floor, the plans and the audit courts can be described but not
  tested. Paper 1 should state them as facts and limits.

## Sources

Web searches of 2026-12-19; search results only, no full text read.

- Avis, Ferraz and Finan (2018), "Do Government Audits Reduce
  Corruption? Estimating the Impacts of Exposing Corrupt Politicians",
  *Journal of Political Economy* 126(5): 1912-1964:
  https://econpapers.repec.org/RePEc:ucp:jpolec:doi:10.1086/699209 ;
  https://www.nber.org/papers/w22443
- J-PAL summary of the audit lottery:
  https://www.povertyactionlab.org/print/pdf/node/2327
- CGU, the programme after 2015 and its earlier editions:
  https://www.gov.br/cgu/pt-br/assuntos/auditoria-e-fiscalizacao/programa-de-fiscalizacao-em-entes-federativos/edicoes-anteriores/legislacao/convocacoes/portaria-cgu-940-2016.pdf
- ENAP monograph with the count of towns drawn by the 33rd draw:
  https://repositorio.enap.gov.br:443/bitstream/1/3300/1/Carolina%20-%20monografia%20vers%c3%a3o%20definitiva.pdf
- Colonnelli and Prem (2022), "Corruption and Firms", *Review of
  Economic Studies* 89(2): 695-732:
  https://econpapers.repec.org/RePEc:oup:restud:v:89:y:2022:i:2:p:695-732.
- Boas, Hidalgo and Richardson (2014), "The Spoils of Victory: Campaign
  Donations and Government Contracts in Brazil", *Journal of Politics*
  76(2): https://dspace.mit.edu/handle/1721.1/99693
- Braga de Melo and Pinho Neto (2026), NICEP discussion paper 2026-01:
  https://ideas.repec.org/p/not/notnic/2026-01.html
- Avelino, Biderman and Desposato, "Sources of the Incumbency
  (Dis)Advantage", *Brazilian Political Science Review*:
  https://www.scielo.br/j/bpsr/a/mVpbGjCWTqx37bPzxn8FdcG/?lang=en
- "Carreiras políticas na Câmara dos Deputados: uma análise
  quase-experimental", *Dados*:
  https://www.scielo.br/j/dados/a/g76FD6prXVnWLrJTCmLPxJq/
- Gadenne (2017), "Tax Me, but Spend Wisely? Sources of Public Finance
  and Government Accountability", *AEJ: Applied* 9(1): 274-314:
  https://wrap.warwick.ac.uk/id/eprint/82173
- NBER working paper 32440 (transfer losses and local tax revenue in
  Brazil): https://www.nber.org/system/files/working_papers/w32440/w32440.pdf
- STF, suspension of mandatory amendments (14 Aug 2024):
  https://noticias.stf.jus.br/?p=93235 ; the December 2024 release:
  https://noticias.stf.jus.br/?p=95498
- TCU, local audit courts audit the use of transferências especiais:
  https://portal.tcu.gov.br/imprensa/noticias/tribunais-de-contas-locais-devem-fiscalizar-a-aplicacao-de-transferencias-especiais
- TCU Instrução Normativa 93/2024 (copy at Transferegov):
  https://www.gov.br/transferegov/pt-br/legislacao/arquivos/020-958-2023-4-bz-in-tcu_fiscalizacao_transferencias_especiais.pdf
- TCE-SP on Pix amendments: https://www.tce.sp.gov.br/legislacao/comunicado/emenda-pix ;
  https://tce.sp.gov.br/6524-emendas-pix-sao-objeto-analise-fiscalizacao-tcesp
- TCE-PI Instrução Normativa 05/2025:
  https://www.tcepi.tc.br/wp-content/uploads/2025/12/instrucao-normativa-n-05-2025-transparencia-e-rastreabilidade-dasemendas-parlamentares.pdf
- TCE-MG Instrução Normativa 05/2025:
  https://www.fazenda.mg.gov.br/governo/contadoria_geral/legislacao/tipolegisl/Instrucao-Normativa-TCE-MG-05_2025/
- Lei 14.133/2021, art. 176 (commentary):
  https://jus.com.br/artigos/104736/municipios-ate-20-mil-habitantes-e-a-nova-lei-de-licitacoes-14-133-21
- Tesouro study of transferências especiais 2020-2023, *Cadernos de
  Finanças Públicas*:
  https://publicacoes.tesouro.gov.br/index.php/cadernos/article/download/264/314/1056
- From records, not re-read: Firpo, Ponczek and Sanfelice (2015), Baião
  and Couto (2017), Barbosa (2025)
  (`research/papers/idea-screen-2026-12-07.md`); Litschig and Morrison
  (2013), Mattos, Rocha and Arvate (2011), IPEA (2025)
  (`research/ideas/0028-pix-label.md`).
