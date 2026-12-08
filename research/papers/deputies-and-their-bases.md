# Paper 2 dossier: federal deputies and their base towns

What to read first about Paper 2. Written 2026-12-07 by worker w-paper2 of
the planner run (decided by the planner under Gabriel's delegation of
2026-12-03, extended 2026-12-05). Every number is copied from the record
named next to it. Sections 1-9 were written before any outcome was read
for the three ideas: their numbers are counts, treatment-side shares and
power calculations. Updated 2026-12-08 by worker w-paper2upd (same
delegation): the three campaigns' exploration-half main runs are now
recorded, and section 10 copies their outcomes; section 11 (the
sequence) is rewritten for them. Nothing here is a finding. MDE means
the minimum detectable effect at 80% power, 5% two-sided: 2.8 x SE
(decision 0007).

## 1. The question

Brazilian federal deputies are elected statewide on open lists, but most
of their votes come from a few towns, their base (Ames 1995, 2001). How
do they serve those towns between elections, and how do they make sure
voters know it? Three ideas ask this on one panel (deputy x base town x
year, 2015-2024, exploration half):

- **Idea 0035** (campaign 0036, done 2026-12-08; idea `dead`): when extreme rain hits a base
  town, does the deputy name it on the floor, pay it amendment money the
  next year, and gain votes there at the next election, against the same
  deputy's unhit base towns in the same year?
- **Idea 0039** (campaign 0038, done 2026-12-08; idea `parked`): in a year when the deputy's individual
  amendment money is paid in a base town, does the deputy name that town
  on the floor (credit claiming), and does the naming come with or after
  the money rather than before it?
- **Idea 0040** (campaign 0039, main run recorded 2026-12-08, close-out
  waiting; idea `exploring`): in a year when rapporteur (RP9, "secret
  budget") money of budget years 2020-2022 reaches the town hall, do the
  town's base deputies name it on the floor?

The paper's claim would be: an open-list legislator treats her base towns
as a district. She responds to their shocks, sends them money, and claims
the money in public, and the public claim is what links the money to her
rather than to the mayor. The parameter is how much of what a deputy does
for a town is turned into visible, attributable credit.

## 2. Why it matters

- **Accountability without districts.** The credit-claiming literature
  is mostly about single-member districts (Grimmer, Messing and Westwood
  2012; Grimmer 2013). In open-list PR the "district" is informal and
  chosen by the deputy. Whether deputies speak for the towns that elect
  them, and when, is a test of the electoral connection where it is
  weakest by design.
- **Who gets the credit for local money.** Brazil moved large sums to
  deputies after 2015 (mandatory amendments, EC 86/2015; Pix transfers
  from 2020; RP9 in 2020-2022). Samuels (2002) argued that pork in Brazil
  is not credit claiming: voters cannot tell who brought the money.
  Montini et al. (2026, pre-analysis plan) expect voters to credit the
  mayor by default. Paper 1's "who gets the credit" mechanism (W4) fails
  R-POWER in every close-race design
  (`research/papers/budget-power-incumbency.md`, section 4). A panel of
  the deputies' own words can measure the deputy's side of that at power.
- **Disasters and representation.** Extreme rain is becoming more
  frequent, and the Câmara passed in July 2024 a constitutional amendment
  tying part of the amendments to disaster action (PEC 44/2023, idea 0035;
  web, unverified). Whether
  deputies respond to disasters in the towns that elect them, by talk or
  by money, is a direct measure of that link.

## 3. The three links

| Link | Idea | Treatment (who chooses it) | Outcome | What it adds |
| --- | --- | --- | --- | --- |
| Shock to attention, money and votes | 0035 | Extreme rain in a base town (nature) | Mention, next-year payment, vote share change | The clean causal anchor: the shock is not chosen by anyone |
| Money to claim | 0039 | The deputy's individual amendment paid in the town (the deputy picks the town; the executive sets the timing) | Mention in the payment year, against the year before (lead) | Credit claiming for money the deputy is known to send |
| Secret money to claim | 0040 | RP9 paid to the town hall (government allies; author not public at the time) | Mention in the payment year | Whether anonymous money was claimed in public |

The three share the outcome (the speech mention), the unit, the base rule
and the comparison. They differ only in the treatment, so their estimates
are directly comparable: talk after a disaster, talk after one's own
money, talk after anonymous money.

## 4. Evidence so far (design and power numbers only)

As of 2026-12-07, before any main run. The money and vote pre-checks and
the three main runs are in section 10.

| Item | Number | Record | Status |
| --- | --- | --- | --- |
| Speech base rate, 2003-2010 (a deputy names a given base town in a year) | 4.52% of pair-years; residual SD 0.1646 | `research/ideas/0035-disasters-in-the-base.md` ("Probe counts") | pre-period, no treatment attached |
| Speech base rate, 2011-2014 pre-period, exploration half | 0.0345; residual SD 0.1190; town-year ICC 0.092 (deff 1.186) | `research/campaigns/0036-disasters-in-the-base/campaign.md` ("Kill rules and why") | pre-period, no treatment attached |
| Town tags matched to an IBGE code (gate g2 of idea 0035) | 0.9631 over 2011-2024; every year 0.943-0.988 | `data/manifests/build/camara_speech_towns.json` | measurement, passed |
| Share of speeches with a town and state, by year | 2011 0.1447 ... 2019 0.1488; 2020 0.0614; 2021 0.0727; 2023 0.1717 | same manifest | measurement |
| Deputy link to TSE candidacy (legislatures 55, 56, 57), share of speeches | 99.66%, 99.57%, 99.25% | campaign 0036 file (profile) | measurement |
| Exploration-half pair-years 2015-2024 | 98,352; 82,156 with a deputy speech | campaign 0036 file (profile) | count |
| 0035: rain shock share; R² on pair and deputy-year FE | 0.141; 0.596 (F 1.573) | campaign 0036 file (profile) | treatment side |
| 0035: attention MDE | 0.166 of the base rate (bar 0.25); national projection 0.167 | campaign 0036 file; idea 0035 ("Result of the power gate") | passes R-POWER |
| 0039: payment share s; F; N | 0.195; 1.551; 59,164 pair-years | `research/ideas/0039-credit-claiming-floor.md` | treatment side, national counts halved |
| 0039: payment-term MDE | 0.170 of the base rate (bar 0.25) | idea 0039 | passes R-POWER |
| 0039: Pix term alone, Pix minus tied, co-partisan mayor | 0.295; 0.42; 0.42-0.57 of the base rate | idea 0039 | fail R-POWER: descriptive only |
| 0039: CGU author linked to the deputy | 85.0% (2014 term), 87.9% (2018), 85.7% (2022) of deputies with a base | `research/papers/idea-candidates-2026-12-07.md` | measurement; value share not yet counted |
| 0040: RP9-to-town-hall share s; F; N | 0.363; 1.368; 29,294 pair-years | `research/ideas/0040-claiming-the-secret-budget.md` | treatment side |
| 0040: RP9-term MDE | 0.201 of the base rate (bar 0.25); passes only for F up to 1.70 | idea 0040 | passes R-POWER, thin |
| RP9 paid to town governments, share of RP9 paid | 22% | `research/papers/budget-power-incumbency.md` (section 6); `data/manifests/build/rp9_panel.json` | coverage limit |
| 0035: money and vote outcomes | pre-checks set (25% of the base rate of any payment; 1 point of vote share), not yet computed | campaign 0036 file | report-only until computed |

Ideas 0039 and 0040 took their base rate, SD and design effect from the
2003-2010 probe. The 2011-2014 pre-period on the exploration half gives a
different base rate but the same ratio: the MDE share scales with
SD / base rate x sqrt(deff), which is 3.762 for 2003-2010 and 3.756 for
2011-2014 (inputs above). So 0039's 0.170 and 0040's 0.201 are unchanged
to the third decimal when the newer pre-period is used. This is arithmetic
on recorded inputs, not a new count.

## 5. Literature and novelty

Searched 2026-12-07 with the Consensus paper index (Semantic Scholar,
OpenAlex), web search on academic and official hosts, and the publishers'
abstract pages. "Abstract" means only the abstract or an index entry was
read; nothing below was read in full unless marked. Portuguese theses
outside SciELO and the repositories found by search were not searched one
by one.

### 5a. Legislators' floor attention to places

| # | Source | Data and design | Finding | How ours differs |
| --- | --- | --- | --- | --- |
| L1 | Grimmer (2013), "Appropriators not Position Takers", *AJPS*, doi 10.1111/ajps.12000 (abstract and author's copy front matter) | Every US Senate press release 2005-2007; topic model | Marginal senators claim credit for spending; aligned senators take positions | US, press releases, cross-section of senators; ours: within-deputy, within-year, place-level, floor speech |
| L2 | Alemán et al. (2024), "Speech targeting and constituency representation in open-list electoral systems", *Electoral Studies* (abstract) | Ecuador, 12 years of congressional speeches | Smaller electorates bring more localistic speech; intra-party competition does not | Closest OLPR speech study; no shock, no money, province level |
| L3 | Fernandes et al. (2019), "Speechmaking and the Selectorate", *Comparative Political Studies* (abstract) | Portugal, 60,000 debates, named-entity recognition | Legislators with local selectorates make more parochial references | Closed lists; no shock or money |
| L4 | Gamboa et al. (2024), *Journal of Elections, Public Opinion and Parties* (abstract) | Chile, non-legislative speeches before and after the 2015 reform | Vulnerable deputies speak more about local issues, conditional on district magnitude | Cross-legislator; no shock or money |
| L5 | Forero-Mesa et al. (2023), *Bulletin of Latin American Research* (abstract) | Colombian senators' tweets, geolocated | Senators' Twitter geography mirrors their vote geography | Descriptive; shows talk follows the base, as our base rule assumes |
| L6 | Moreira (2019), "Karaokê da Câmara dos Deputados", *Opinião Pública* 25(3), doi 10.1590/1807-01912019253597 (abstract and methods page) | Speech counts in the Pequeno Expediente, legislatures 51-54, >2,000 deputies; negative binomial | Ideology, popularity and seniority explain how often deputies speak; government status does not | Counts speeches; no towns, no money |
| L7 | Moreira (2020), "Com a Palavra os Nobres Deputados", *Dados* (abstract) | 127,000 speeches 1999-2014, expressed agenda model | Themes not governed by government-opposition | Themes, not places |
| L8 | Soriano et al. (2026), *ICWSM* (abstract) | 450,000 Câmara speeches 2003-2025 | Topics shift with national crises; regional identity drives discursive alignment | No town level, no money |

No study was found that counts the towns Brazilian deputies name in
speeches, or links them to the deputies' vote bases, money or shocks.

### 5b. Legislators and disasters in their district (idea 0035)

| # | Source | Data and design | Finding | How ours differs |
| --- | --- | --- | --- | --- |
| D1 | Kaplan, Spenkuch and Yuan (2025), "Pandering in the Shadows: How Natural Disasters Affect Special Interest Politics", *AEJ: Economic Policy* 17(3): 441-470, doi 10.1257/pol.20230783; CESifo WP 7408 (2018) as "Natural Disasters, Moral Hazard, and Special Interests in Congress" (abstracts; full text paywalled) | Disaster timing as a shock to news attention; US House roll calls on about 1,500 bills 2005-2017 against donors' positions | After a disaster, news covers politics less and House members vote more often with special-interest donors | **Not a study of disaster talk.** Idea 0035 and campaign 0036 cited it for "no rise in disaster talk in the US Congress after disasters"; neither abstract says this, and the disasters are attention shocks, mostly outside the member's district. Both records were corrected on 2026-12-08 (section 9). |
| D2 | Gagliarducci, Paserman and Patacchini (2019), "Hurricanes, Climate Change Policies and Electoral Accountability", NBER w25835 / IZA DP 12334 (abstract; the Consensus index lists an *AEJ: Economic Policy* 2026 version, not verified) | US disaster declarations 1989-2014 (2020 in the later version); members from hit districts | Members from hurricane-hit districts sponsor and support more green bills the next year; electoral penalty; only safe seats respond | Bills, not speech; no money to the place; single-member districts |
| D3 | Nissen (2025), "Policymaker environmental communication in the wake of natural disasters", *Environmental Politics* (abstract) | 88,211 tweets of US Congress members | Disasters in the constituency raise environmental messaging, mostly among Democrats and in safe seats | Closest on talk after a district disaster; topic of talk, not naming the place; no money, no votes |
| D4 | Wyss et al. (2026), "'Why didn't the sirens wail on the roofs?'", *Environmental Politics* (Consensus abstract; venue not verified) | Bundestag plenary debates after the 2021 floods, mixed methods | Framing varies by party; legislators react differently by their district's flood exposure | One flood, framing; ours: thousands of town-year shocks, naming the town, with money and votes |
| D5 | Cormack et al. (2021), *Congress & the Presidency* (abstract) | US members' official communications, Covid deaths by district | More in-district deaths, more Covid communications | Pandemic, not place naming |
| D6 | Willse (2026), *RSF Journal* (abstract); Nguyen et al. (2025), *Environmental Politics* (abstract); Elliott et al. (2022), *JAERE* (abstract) | US House and Senate roll calls after disasters | Disasters move environmental votes, by party | Roll calls only |
| D7 | Healy and Malhotra (2009), "Myopic voters and natural disaster policy", *APSR* 103(3) (known; abstract) | US county disaster spending and presidential votes | Voters reward relief spending, not preparedness | The vote link: in ours, the deputy's own response in her base |
| D8 | Bechtel and Hainmueller (2011), "How lasting is voter gratitude?", *AJPS* 55(4) (abstract); Gasper and Reeves (2011), *AJPS* (abstract); Heersink et al. (2017), *Political Analysis* (abstract); Fukumoto et al. (2024), *Political Behavior* (abstract) | Elbe flood 2002; US governors and presidents; 1927 Mississippi flood; Japanese relief with rain as an instrument | Relief is rewarded (about 7 points for the SPD in flooded districts, Bechtel and Hainmueller, as campaign 0036 records it); blind punishment in 1927; Japanese relief raises the ruling parties' vote | Voters, not legislators' talk |
| D9 | Henrique et al. (2020), "A politização dos desastres naturais", *Opinião Pública* (abstract); Cooperman (2022), "(Un)Natural Disasters", *Comparative Political Studies* (abstract); Boffa et al. (2023), *Oxford Bulletin* (abstract); Cavalcanti (2018), PhD thesis, Barcelona (abstract) | Brazil 2010-2015 emergency declarations; Northeast drought declarations with rain shocks; close mayoral races; droughts 1998-2012 | Emergency recognition and transfers favour mayors aligned with the minister or president; drought declarations rise in election years and help incumbents; aligned mayors get drought aid | Executive and mayors; no federal deputy, no speech |
| D10 | Vieira (2025), master's thesis, USP (abstract) | Brazilian municipal elections 2012-2020, Atlas of Natural Disasters, difference in differences | Disaster-hit towns shifted votes to left parties in 2020 | Municipal votes by party; no deputy |

**Verdict 0035: partly done, new in design and setting.** Legislators'
response to disasters in their districts is studied in the US (bills, roll
calls, tweets) and in one German flood (speeches). Nobody has measured,
for open-list legislators, the response across the legislator's own base
towns, within legislator and year, with speech, money and votes in one
panel, or done it for Brazil. The closest are D2 (bills), D3 (tweets) and
D4 (speech after one flood). The idea is not done.

### 5c. Credit claiming for money, and amendments and votes in Brazil (idea 0039)

| # | Source | Data and design | Finding | How ours differs |
| --- | --- | --- | --- | --- |
| C1 | Grimmer, Messing and Westwood (2012), "How Words and Money Cultivate a Personal Vote", *APSR* 106(4): 703-719, doi 10.1017/S0003055412000457 (abstract); book *The Impression of Influence* (2014) (reviews) | US House press releases and experiments | Credit-claiming messages, not money alone, build credit; voters respond to the number of messages more than the amount | The concept and closest design. US, press releases, district level; ours: Brazil, floor speech, town level, payment timing within the deputy's base |
| C2 | Samuels (2002), "Pork Barreling Is Not Credit Claiming or Advertising", *Journal of Politics* 64(3): 845-863 (abstract) | Brazilian deputies, amendments and campaign finance | Pork does not reliably win votes; it buys campaign money, which wins votes | The direct challenge: if Samuels is right, deputies have little reason to claim on the floor. Ours tests the claim behaviour itself |
| C3 | Ames (1995), "Electoral Strategy under Open-List Proportional Representation", *AJPS* (abstract); Ames (2001), book | 1989-1990 amendments, 1990 votes | Deputies target amendments to dominated and vulnerable towns | Allocation, not talk |
| C4 | Pereira and Rennó (2003), *Electoral Studies* (known; not re-read); Pereira and Rennó (2007), *Revista de Economia Política* (abstract); Mesquita (2009), PhD thesis, USP (abstract) | Executed amendments and re-election, 1998-2006 | Mixed: an electoral return in 1998 (Pereira and Rennó), none in 1998-2006 (Mesquita) | Votes, not talk |
| C5 | Firpo, Ponczek and Sanfelice (2015), "The Relationship between Federal Budget Amendments and Local Electoral Power", *Journal of Development Economics* 116: 186-198, doi 10.1016/j.jdeveco.2015.04.005 (abstract) | Close elections for the Chamber, RD | Deputies favour towns important to their election; voters reward money brought to their town | Money and votes; no talk |
| C6 | Baião and Couto (2017), "A eficácia do pork barrel", *Opinião Pública* 23(3): 714-753 (abstract) | Panel of deputies' re-election; RD on the mayor's party | Only amendments paid to town halls bring votes, mostly where the mayor is a co-partisan; more money goes to co-partisan town halls | Money and votes; the co-partisan split is 0039's descriptive secondary |
| C7 | Baião et al. (2018), *RBCP* (abstract); Bonfim et al. (2023), "Mandatory Individual Amendments", *BPSR* (abstract) | Payment of amendments before and after EC 86/2015 | The executive times payments to reward loyalty; after 2015 coalition membership matters less | The timing source 0039 relies on |
| C8 | Ten Cate (2023), *Opinião Pública* (abstract); Mattos et al. (2020), *EJPE* (abstract) | Amendments to towns 2015-2019; birthplace favoritism | Urbanism amendments bring the largest electoral returns; birthplace towns get 8.7% more per head | Allocation and returns; no talk |
| C9 | Bueno (2021), "The Timing of Public Policies: Political Budget Cycles and Credit Claiming", *AJPS* (abstract) | Brazilian programs around the pre-election ban on credit claiming; social media | Officials expand programs before the claiming ban and stop after it; claiming drives the cycle | Credit claiming in Brazil, by executives and around elections; not deputies, not speeches |
| C10 | Montini et al. (2025), "Pork Politics and Municipality Size", SSRN (abstract via `research/papers/idea-candidates-2026-12-07.md`); Montini et al. (2026), pre-analysis plan, LGPI survey in Maranhão (abstract) | Amendments and town size; vignette experiment | Argue that credit claiming drives amendments to small towns; test whether voters credit the deputy once told the money is hers | The voter side; ours measures whether the deputy tells them |
| C11 | Araújo (2023), *Opinião Pública* (abstract via the idea-candidates file) | Deputies' requests for local works (indicações), 2007-2018 | Deputies use formal requests to mediate for towns | The "request" channel that 0039's lead term separates from claims |
| C12 | McLaughlin (2023, 2025), Barron et al. (2023), Curry et al. (2025), Morton et al. (2026) (abstracts) | US survey experiments; IRA spending and 2024 votes | Credit claims help, conditional on party and on meeting demand; IRA investment raised incumbents' votes | US; voter side |

**Verdict 0039: new for Brazil and for floor speech; the concept is
established.** Credit claiming for spending is a known US result (C1,
L1). Brazilian work measures amendment allocation and votes (C2-C8) and
claiming by executives (C9), never whether deputies name on the floor the
towns their money reaches. No study links payment timing to legislators'
naming of the place, in any country, as far as found. Not done.

### 5d. RP9, the "secret budget" (idea 0040)

| # | Source | Data and design | Finding | How ours differs |
| --- | --- | --- | --- | --- |
| R1 | Schaefer et al. (2024), *Revista Uruguaya de Ciencia Política* (abstract) | Campaign finance 2019-2022 and the secret budget | The government's delivery of resources to its base paid off in the 2022 legislative elections | Votes, descriptive |
| R2 | Costa (2024), "A economia política da emenda do relator e as reeleições do congresso brasileiro em 2022", undergraduate thesis, UFPE (abstract) | TSE votes 2018 and 2022; lists of legislators named in the secret budget (INESC, Observatório do Clima); OLS | Named participation associated with a 12.9% higher re-election probability; no significant vote change | Votes, OLS, undergraduate work; no speech |
| R3 | Nascimento, dos Reis and Faria (2025), "Discretion and Distribution: Ideological Determinants", ENABER/BRSA conference paper (search summary only) | CGU RP9 to towns, 2020-2022 | Allocation tracked town executives' alignment with the right-wing federal bloc | Allocation; no speech |
| R4 | Linhares Neto (2023), *Pesquisa & Debate* (abstract); Gouvêa and Castelo Branco, SSRN 3967248 (abstract); Bartoluzzio et al. (2025), *Sociedade, Contabilidade e Gestão* (abstract) | Legal and institutional accounts | RP9 served to co-opt legislators into the government's base; the RP9 code made the money visible | No data on claiming |
| R5 | Leal et al. (2025), *RBCP* (abstract) | Amendments by type (including rapporteur) and area, 2015-2022 | Health is the favoured area; Centrão membership predicts health spending | Allocation |
| R6 | Press analyses, 2022 (piauí via other outlets; Metrópoles on Arthur Lira) | Sponsors' RP9 and their votes | Counts of re-elected RP9 sponsors; vote growth in towns that got a sponsor's RP9 | No design |

**Verdict 0040: new.** RP9 studies are legal, descriptive or about votes
and allocation; none uses speeches or asks whether anonymous money was
claimed in public. Not done.

**But the premise needs a redesign check.** Idea 0040 treats the RP9
sponsor as unknown and spreads the effect over the town's about 2.85 base
deputies. Official sponsor lists now exist: the Joint Budget Committee
published RP9 beneficiary indications for the 2022 budget (about 56
letters with XLSX files, May-July 2022, camara.leg.br), and under the
Supreme Court's ADPF 854 orders (Justice Dino, February 2025) Congress
published "apoiamentos/solicitações" for RP9 of 2020 to 2022 (web search
summary; the files were not opened, so whether they name deputy and town
per transfer is unverified). If they do, the treatment can be the
deputy's own RP9 to the town, which removes the dilution, and the
question sharpens: did the sponsor claim money the public could not yet
trace to her? It also weakens the "secret" framing for 2022, when part of
the list was public. This needs an owner acquire from *.leg.br and a new
R-POWER pre-check before idea 0040 becomes a campaign.

## 6. The shared design

- **Unit:** deputy x base town x year. Base: towns where the deputy got
  at least 5% of the town's nominal federal-deputy votes in the election
  before the term (idea 0035; 2014, 2018, 2022 bases; 2014 bases for the
  2011-2014 pre-period). Exploration half only.
- **Outcome:** the deputy's speech metadata (Câmara keywords and
  official summary) name the town in the year (`camara_speech_towns`);
  the count as a second form. Rows only for deputy-years with a speech.
- **Comparison:** pair fixed effects and deputy-year fixed effects: the
  same deputy's treated against untreated base towns in the same year,
  and the same pair over years. Two-way clustering (deputy and
  intermediate region-year; campaign 0036 adds deputy and town).
- **Treatments:** rain shock in t (0035); the deputy's individual
  payment in t, with the lead (t+1) and lag (t-1) (0039); RP9 paid to the
  town hall in t, with the lead, controlling for the deputy's own
  payments (0040). Each later idea controls for the earlier treatments
  (0039 for rain; 0040 for rain and individual payments).
- **Smallest effect worth knowing:** 25% of the base rate for every
  attention outcome (the planner's wave 6 yardstick, idea 0035).
- **Why one panel:** the three MDEs come from one outcome and one set of
  fixed effects, so the three effects can be read side by side as shares
  of one base rate.

## 7. Data: on main and open

On main (built or acquired, manifest-backed):

- `camara_speeches` (legislatures 54-57, 2011-2024 metadata, no
  transcripts) and `camara_speech_towns` (exploration half; record PR
  #903).
- `tse_general` (federal-deputy votes by town 2014, 2018, 2022;
  candidacies), `camara_deputies`, `cgu_amendments`, `rain_exposure`
  (`rain_monthly`, 1981-2024), `municipalities`, `ibge_municipalities`.
- `rp9_panel` (RP9 per town and year, 2020-2024, paid to the town
  government and to others).
- `amendments_panel` (the author link code that the new build reuses).

Open:

- **PR #914, `deputy_base_panel`** (campaign 0036, s1; built by the
  agent-build workflow, verify passed; not merged). Contract on branch
  `agent/issue-910`: `pairs.parquet` (votes and shares at t0 and t1,
  `shock_term`, `author_linked`), `pair_years.parquet` (mention,
  speeches, shock, drought, `paid_now`, `paid_next`, `pix_next`),
  `pre_pair_years.parquet` (2011-2014), `link.parquet` (link counts).
  - Serves 0035 fully.
  - Serves 0039 without a new build: `paid_now` is the treatment,
    `paid_next` the lead, the lag is the previous row of the pair. The
    Pix split is only `pix_next` (Pix in t+1); Pix in t is the previous
    row's `pix_next`, missing in a term's first year.
  - Does not hold RP9. Idea 0040 can join `rp9_panel` on town and year
    in its explore script (RP9 to the town hall is a town-year
    variable); no new build unless the sponsor redesign above is taken.
- Not built: the confirmation half of `deputy_base_panel` (an owner
  build, needed before any registration); the RP9 sponsor lists.

## 8. Main threats

1. **Selection of base towns.** The 5% rule picks towns where the
   deputy was already strong, which skews to small towns (5% of a small
   town's votes is few votes). Results speak for small and mid-sized
   towns. The bases are fixed at t0, so they are not chosen after the
   shock or the payment, and pair fixed effects absorb a town's fixed
   attention. For 0039 and 0040 the bases are partly made by earlier
   money (Ames 1995; Firpo et al. 2015), which pair fixed effects absorb
   only if the link is constant within the term. For votes (0035),
   `share_t1` exists only for deputies who ran again (`ran_t1`), a
   selected group.
2. **Speech-tagging errors.** The outcome is the Câmara indexers' tags,
   not the transcript. The exact-name rule misses spelling variants
   (Eldorado dos Carajás, Cachoeiro do Itapemirim, Campos de Goytacazes,
   São João do Meriti among the most frequent unmatched strings;
   `camara_speech_towns` manifest) and regions (Baixada Fluminense). A
   miss that is the same in every year of a pair biases the effect toward
   zero, not away. Tagging practice changed over time (8.4% of speeches
   in 2003; 6.1% and 7.3% in the remote sessions of 2020-2021, against
   13-17% in other years). A mention is not a claim: it can be a request,
   a complaint or a condolence. 0039 and 0040 separate requests from
   claims only by timing (the lead term); reading what was said needs the
   transcripts, which no build keeps, and R-OFFICIAL and decision 0022
   limit any model labelling.
3. **The 2020 break.** Three things changed at once in 2020: Pix
   transfers began (EC 105/2019: money paid straight to town halls, no
   agreement, at least 70% for capital), RP9 began, and the Chamber met
   remotely (tag shares fell by half). For 0039, a "payment" means a
   different thing before and after 2020, and the Pix share of payments
   grows to 2024. Deputy-year fixed effects absorb the year-level shift
   in tags; a split by period is underpowered (Pix term MDE 0.295 of the
   base rate, idea 0039). For 0040, RP9 lives only in 2020-2023, the years
   of the lowest tag share and of the pandemic: a town's health crisis can
   bring both RP9 (mostly health money) and speeches.
4. **Reverse timing and common shocks (0039, 0040).** A deputy may speak
   for a town to ask for money that is paid later (the lead term tests
   it), or a local event (an inauguration, a crisis, a disaster) may bring
   both money and speech in the same year. The rain control covers
   disasters only.
5. **Author link (0039).** The CGU author is linked to the deputy by name;
   85-88% of deputies with a base were linked in the national probe, and
   the value share is not yet counted. Unlinked deputies drop out of the
   treatment rows.
6. **A literature claim the design leaned on was wrong.** Corrected
   2026-12-08; see section 9.

## 9. Corrections the records needed

Status 2026-12-08: idea 0035 was corrected on 2026-12-08 ("Prediction",
"Power pre-check", "Literature"), and campaign 0036 ("Already known",
"Read before this runs", "Kill rules and why", "What would change the
plan") in the pull request that adds section 10, each fix marked
"(corrected 2026-12-08)", with no rule, threshold or status changed.
Idea 0040's redesign check was done on 2026-12-08 and kept the design
(campaign 0039 file, "Already known"). The text below is the 2026-12-07
finding that led to the corrections.

- Idea 0035 ("Prediction", "Literature") and campaign 0036 ("Already
  known", "Read before this runs", "Kill rules and why") said Kaplan,
  Spenkuch and Yuan (2025) found no rise in disaster talk in the US
  Congress after disasters. The published abstract (AEJ: Economic Policy
  17(3): 441-470, titled "Pandering in the Shadows") and the 2018 working
  paper abstract describe news coverage and roll-call alignment with
  donors, not legislators' talk; the disasters are attention shocks, not
  disasters in the member's district. The 25% bar stands on its own
  ("a quarter of normal attention"), so no rule changes, but the text
  should drop "the size at which a null answers Kaplan, Spenkuch and
  Yuan" or replace the reference with D3 (Nissen 2025, tweets after
  constituency disasters, a positive response) and D4 (Wyss et al. 2026).
  The paper must not cite D1 for a null on talk. For the planner to
  decide; this dossier does not edit idea or campaign files.
- Idea 0040's premise (sponsor unknown) needs the redesign check in
  section 5d before a campaign is filed.
- No idea is already done, so none should be parked on novelty.

## 10. Results so far (2026-12-08)

Exploration half only, all three links. Every number is copied from the
record named next to it, except the lines marked "arithmetic", which
apply b ± 1.96 x SE to the recorded b and "SE used" and are in no
record. No confirmation-half test has been registered or run. Nothing
here is a finding.

### 10a. Disaster link (idea 0035, campaign 0036): a precise null on attention, money and votes

Records: report `research/campaigns/0036-disasters-in-the-base/report.md`;
gate `research/explore-runs/0035/47956958485.md` (run 47956958485); main
run `research/explore-runs/0035/47986457836.md` (run 47986457836).

| Outcome | Number | Bar | Rule |
| --- | --- | --- | --- |
| Gate: MDE share of the base rate | 0.1689 | 0.25 | s4 k1 not met: survived |
| Attention: effect of a shock year on the chance of a mention | -0.001689 (SE 0.002782, p 0.5438), base rate 0.03618; N 82,128 pair-years, 27,051 pairs, 1,001 deputies | - | - |
| Attention, as a share of the base rate | -0.04668, 95% interval -0.1974 to 0.104 | upper bound below 0.25 | s6 k2 met: killed (precise null) |
| Attention: realised MDE share | 0.2153 | 0.25 | s6 k1 not met: the design could see the effect worth knowing |
| Money (any payment in t + 1; secondary, label test) | b 0.006404 (SE used 0.005288), base 0.2195, N 91,506; pre-check MDE share 0.06497 | 0.25 of the base | reported only |
| Money, arithmetic | 0.029 of the base, interval -0.018 to 0.076 | 0.25 of the base | upper end below the bar |
| Votes (change in the deputy's town share after a shocked term; deputies who ran again; secondary, label test) | 0.1158 pp (SE used 0.1952 pp), N 22,228; pre-check MDE 0.732 pp | 1 pp | reported only |
| Votes, arithmetic | interval -0.27 to 0.50 pp | 1 pp | upper end below the bar |

Idea 0035 is `dead` (close-out PR #957, the report's recommendation). The
report also recommends no confirmation-half registration and no
follow-up campaign. Its limits: the attention interval is wide on the
low side (-0.1974); the realised MDE share (0.2153) is above the gate's
(0.1689), a gap the records do not fully explain.

### 10b. Credit-claiming link (idea 0039, campaign 0038): killed on power; the payment term is not ruled out

Records: report `research/campaigns/0038-credit-claiming/report.md`;
gate `research/explore-runs/0039/47962844695.md` (run 47962844695); main
run `research/explore-runs/0039/47971748030.md` (run 47971748030).

| Outcome | Number | Bar | Rule |
| --- | --- | --- | --- |
| Gate: MDE share of the base rate (the idea's fallback base rate 0.0452) | 0.1968 | 0.25 | s2 k1 not met: survived |
| Payment-year term | b 0.00787 (SE 0.00319), n 54,469, base rate 0.0324 | - | - |
| Payment-year term, as a share of the base rate | 0.243, 95% interval 0.0497 to 0.436 | upper bound below 0.25 | s4 k2 not met |
| Realised MDE share | 0.276 | 0.25 | s4 k1 met: killed (power) |
| Lead (money next year) and lag (money last year), shares of the base rate | 0.0769 and 0.0063; payment minus lead 0.00538 | lead at least the payment term | s4 k3 not met |

Idea 0039 is `parked` (its close-out, the report's recommendation). The
gate's MDE (0.1968) used the 2003-2010 fallback base rate (0.0452); the
fitted rows' base rate was 0.0324, which is the likely cause of the
realised MDE (0.276), as the report says without stating that it
explains the whole gap. A killed step cannot count as passing a test.

### 10c. RP9 link (idea 0040, campaign 0039): gate survived; main run killed on power and on the precise-null rule

Records: gate `research/explore-runs/0040/47981207586.md` (run
47981207586, PR #947); main run `research/explore-runs/0040/47989412184.md`
(run 47989412184, PR #956); verdicts in the ledger issue #937. The
campaign file still says `active`: every step has finished, and the
close-out waits for campaign 0036's (ledger #937, one close-out at a
time). No report yet, and idea 0040's status is not yet decided.

| Outcome | Number | Bar | Rule |
| --- | --- | --- | --- |
| Gate: MDE share of the base rate (2015-2018 pre-period, tag-scaled) | 0.2004 | 0.25 | s4 k1 not met |
| Gate: RP9 pair-years; towns | 9,722; 1,967 | 1,000; 300 | s4 k2, k3 not met: survived |
| RP9 term (RP9 to the town government in t) | b -0.00212 (SE used 0.00238), n 35,357, base rate 0.0257 | - | - |
| RP9 term, as a share of the base rate | -0.0823, 95% interval -0.264 to 0.0992 | upper bound below 0.25 | s6 k2 met: killed (precise null) |
| Realised MDE share | 0.259 | 0.25 | s6 k1 met: killed (power) |
| Lead, lag shares of the base rate | -0.0905, -0.0305; RP9 minus lead 0.00021 | lead at least the RP9 term | s6 k3 not met |

Both the power rule and the precise-null rule were met. The realised MDE
(0.259) is just above the bar, so the design was slightly less powered
than the gate showed (0.2004), but the interval's upper end (0.0992) is
well below 0.25. The record's caveat: RP9 is the town's, shared by about
three base deputies per town-year, so the term averages sponsors and
non-sponsors.

### 10d. What this does to the paper

- **The disaster link is a null.** On the exploration half, a rain shock
  in a base town does not raise how often the deputy names the town, the
  deputy's payments there the next year, or the deputy's vote share
  there, and the design could see the sizes worth knowing. If a
  confirmation-half test confirmed it, it would be a reportable contrast
  with the US literature, where members from hit districts sponsor more
  green bills (D2) and post more environmental messages (D3). It is not a
  contrast with Kaplan, Spenkuch and Yuan (D1), who do not measure talk.
  The measures differ (naming the town in speech metadata against topics
  of bills and tweets), so the contrast would be about the response, not
  a like-for-like replication. Idea 0035 is `dead` and its close-out
  advises against registration, so as the records stand today there is
  no path to confirm this null.
- **The credit-claiming link is underpowered on half the data.** The
  payment-year term was positive with an interval above zero, but the
  step was killed on power, so it is not evidence either way. The
  confirmation half is the other half of the municipalities; assuming
  about the same N and spread there (arithmetic, not a record), the same
  design on that half alone would have about the same MDE (about 0.276
  of the base rate) and miss the 0.25 bar again. It needs a design with
  more power before any registration.
- **The RP9 link is pending its close-out.** Its main run is recorded
  and was killed by both the power rule and the precise-null rule; the
  close-out has not run, so its idea status and any registration are
  still to be decided. On the record it is a null on the exploration
  half, from a slightly underpowered design with a diluted (town-level)
  treatment.
- **For the paper as framed in section 1:** no link shows a powered
  response on the exploration half. By the test of the 2026-12-07
  sequence ("the paper exists if links 1 and 2 both show a powered
  response, or if either shows one and the other a precise null"), the
  paper does not exist yet: link 1 is a precise null and link 2 is
  underpowered, not a response. What stands is a candidate null (the
  disaster link) and an open question (credit claiming) that this panel's
  outcome cannot answer at power on half the data.

## 11. Sequence, and what makes or breaks the paper

Rewritten 2026-12-08 after the three main runs. Each item is for the
planner to decide; none is decided here.

1. **Close out campaign 0039.** It waits for campaign 0036's close-out
   (one at a time, ledger #937). The close-out decides idea 0040's status
   and whether to register; the record has both a power kill and a
   precise-null kill.
2. **Decide whether the disaster null goes to the confirmation half.**
   It is the only candidate result of Paper 2 today. Campaign 0036's
   close-out recommends not registering, and idea 0035 is `dead`. If the
   planner wants the null as a paper result, it needs a registered
   confirmation-half test of the same design, with the precise-null
   criterion fixed before the confirmation half is read, an owner build
   of the confirmation half of `deputy_base_panel` (section 7), and
   Gabriel's merge (registration branches). Without that, the null stays
   an exploration-half description.
   - Makes it: on the confirmation half, the attention interval's upper
     bound is again below 25% of the base rate, with money and votes
     again below their bars. Then Paper 2 is a null paper: open-list
     deputies do not answer rain shocks in their base towns by talk,
     money or votes, unlike US members from hit districts (D2, D3).
   - Breaks it: a confirmation-half effect of at least 25% of the base
     rate, or an underpowered confirmation run.
3. **Credit claiming (idea 0039, `parked`): redesign for power first.**
   The 0038 report's two suggestions: an outcome with a higher base rate
   (for example, any mention of the deputy's base region) and pooling the
   payment term across terms or towns. Any such redesign is formed after
   seeing campaign 0038's result, so it is post hoc (R-POSTHOC: "(post
   hoc)" in the campaign title; results become findings only on the
   confirmation half), and its R-POWER pre-check must show the MDE below
   the smallest effect worth knowing on one half, the confirmation half's
   size, before a campaign is filed.
   - Makes the original paper possible: a powered, positive payment-year
     term on the confirmation half, larger than the lead. With the
     disaster null, the paper becomes "credit for money, not for crisis".
   - Breaks it: no measure reaches power on half the data, or the
     redesign's own exploration run is a precise null. Then Paper 2 is
     at most the disaster null.
4. **RP9 (idea 0040): nothing new until its close-out.** The
   sponsor-level treatment fails R-POWER (0.265-0.358 of the base rate;
   idea 0040, "Redesign check (2026-12-08)"), so a sponsor redesign does
   not rescue power.

Votes are no longer the weakest part: the vote pre-check came to an MDE
of 0.732 pp against the 1 pp bar (campaign 0036 records), but only for
deputies who ran again, a selected group (section 8, threat 1).

## 12. Sources

- Alemán, E., et al. (2024). "Speech targeting and constituency representation in open-list electoral systems." *Electoral Studies*. https://consensus.app/papers/details/w:e18c2c12-45ba-4434-8d47-9a0640149374/
- Ames, B. (1995). "Electoral Strategy under Open-List Proportional Representation." *AJPS*. https://consensus.app/papers/details/w:859c3dc9-96cc-41ea-b235-a09f3874ec09/
- Baião, A. L., and Couto, C. G. (2017). "A eficácia do pork barrel." *Opinião Pública* 23(3). https://consensus.app/papers/details/w:2ced80f5-2389-40b5-88fd-e5620c304dd7/
- Baião, A. L., et al. (2018). "A execução das emendas orçamentárias individuais." *RBCP*. https://consensus.app/papers/details/w:b97184c4-a2b5-4f4e-965e-f52b62075789/
- Bonfim, R. W. L., et al. (2023). "Mandatory Individual Amendments." *BPSR*. https://consensus.app/papers/details/w:1c740092-661b-46db-978a-00cbbcf937cf/
- Bueno, N. (2021). "The Timing of Public Policies: Political Budget Cycles and Credit Claiming." *AJPS*. https://consensus.app/papers/details/w:0bd43e41-0a3a-442b-a516-ed7e77e1335b/
- Cooperman, A. D. (2022). "(Un)Natural Disasters: Electoral Cycles in Disaster Relief." *Comparative Political Studies*. https://consensus.app/papers/details/w:6362f98f-7cf2-48b3-9ddf-016f6728c5ad/
- Costa, H. M. (2024). Undergraduate thesis, UFPE. https://repositorio.ufpe.br/handle/123456789/59297
- Firpo, S., Ponczek, V., and Sanfelice, V. (2015). *Journal of Development Economics* 116. https://ideas.repec.org/p/iza/izadps/dp7918.html
- Gagliarducci, S., Paserman, M. D., and Patacchini, E. (2019). NBER w25835. https://www.nber.org/papers/w25835
- Grimmer, J. (2013). "Appropriators not Position Takers." *AJPS*. https://web.stanford.edu/~jgrimmer/SenatorStep.pdf
- Grimmer, J., Messing, S., and Westwood, S. J. (2012). *APSR* 106(4). https://consensus.app/papers/details/w:8c70a233-edb6-42df-858d-c302286dbfe7/
- Henrique, A., et al. (2020). "A politização dos desastres naturais." *Opinião Pública*. https://consensus.app/papers/details/w:bf4bb681-b0b1-4d6f-aec1-4cfd6cf95d71/
- Kaplan, E., Spenkuch, J. L., and Yuan, H. (2025). *AEJ: Economic Policy* 17(3): 441-470. https://ideas.repec.org/a/aea/aejpol/v17y2025i3p441-70.html; working paper https://ideas.repec.org/p/ces/ceswps/_7408.html
- Mesquita, L. (2009). PhD thesis, USP. https://consensus.app/papers/details/w:ddd4b9b3-6c0d-4f78-b432-07086f880c06/
- Montini, I. C., et al. (2026). Pre-analysis plan. https://consensus.app/papers/details/w:6b938df6-b8e5-4008-89b1-8c77daf385b6/
- Moreira, D. (2019). "Karaokê da Câmara dos Deputados." *Opinião Pública* 25(3). https://www.scielo.br/j/op/a/RCGzkT985JVjMXgyZtSL95d/abstract/?lang=en
- Nissen, K. (2025). *Environmental Politics*. https://consensus.app/papers/details/w:a7fb9812-f7f0-4d2f-b4a0-9f561cb21090/
- Samuels, D. (2002). *Journal of Politics* 64(3). https://experts.umn.edu/en/publications/pork-barreling-is-not-credit-claiming-or-advertising-campaign-fin/
- Schaefer, B. M., et al. (2024). *Revista Uruguaya de Ciencia Política*. https://consensus.app/papers/details/w:52f47e6e-3cbd-480d-b1fb-9170aa8ec9d6/
- Wyss, R., et al. (2026). *Environmental Politics*. https://consensus.app/papers/details/w:6f2f4122-3dd4-4d93-a4de-95741f7449f3/
- Joint Budget Committee, RP9 indications, 2022 budget. https://www2.camara.leg.br/atividade-legislativa/comissoes/comissoes-mistas/cmo/Indicacoes-para-execucao-orcamentaria-em-RP9_LOA-2022
- The other entries in the tables were found through the Consensus index or web search on 2026-12-07; the abstracts read are on their Consensus or publisher pages.
