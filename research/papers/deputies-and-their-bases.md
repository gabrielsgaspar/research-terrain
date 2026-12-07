# Paper 2 dossier: federal deputies and their base towns

What to read first about Paper 2. Written 2026-12-07 by worker w-paper2 of
the planner run (decided by the planner under Gabriel's delegation of
2026-12-03, extended 2026-12-05). Every number is copied from the record
named next to it. No outcome has been read for any of the three ideas:
the numbers below are counts, treatment-side shares and power
calculations. Nothing here is a finding. MDE means the minimum detectable
effect at 80% power, 5% two-sided: 2.8 x SE (decision 0007).

## 1. The question

Brazilian federal deputies are elected statewide on open lists, but most
of their votes come from a few towns, their base (Ames 1995, 2001). How
do they serve those towns between elections, and how do they make sure
voters know it? Three ideas ask this on one panel (deputy x base town x
year, 2015-2024, exploration half):

- **Idea 0035** (campaign 0036, active): when extreme rain hits a base
  town, does the deputy name it on the floor, pay it amendment money the
  next year, and gain votes there at the next election, against the same
  deputy's unhit base towns in the same year?
- **Idea 0039** (proposed): in a year when the deputy's individual
  amendment money is paid in a base town, does the deputy name that town
  on the floor (credit claiming), and does the naming come with or after
  the money rather than before it?
- **Idea 0040** (proposed): in a year when rapporteur (RP9, "secret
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
| D1 | Kaplan, Spenkuch and Yuan (2025), "Pandering in the Shadows: How Natural Disasters Affect Special Interest Politics", *AEJ: Economic Policy* 17(3): 441-470, doi 10.1257/pol.20230783; CESifo WP 7408 (2018) as "Natural Disasters, Moral Hazard, and Special Interests in Congress" (abstracts; full text paywalled) | Disaster timing as a shock to news attention; US House roll calls on about 1,500 bills 2005-2017 against donors' positions | After a disaster, news covers politics less and House members vote more often with special-interest donors | **Not a study of disaster talk.** Idea 0035 and campaign 0036 cite it for "no rise in disaster talk in the US Congress after disasters"; neither abstract says this, and the disasters are attention shocks, mostly outside the member's district. The claim is unverified and probably a misreading (section 9). |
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
6. **A literature claim the design leans on is wrong.** See section 9.

## 9. Corrections the records need (not made here)

- Idea 0035 ("Prediction", "Literature") and campaign 0036 ("Already
  known", "Read before this runs", "Kill rules and why") say Kaplan,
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

## 10. Sequence, and what makes or breaks the paper

1. **Campaign 0036 (idea 0035) first.** It is active, its build (PR
   #914) passed verify, and its gate profile already shows MDE 0.166 of
   the base rate against 0.25. Steps: merge #914, run s2 (build), s4
   (gate), s6 (main).
   - Makes the paper: the attention effect is at least 25% of the base
     rate with a 95% interval above zero, and the lead placebo is small.
     That is the exogenous anchor: deputies answer shocks in their bases.
     Money (any payment in t+1) and votes come next, each a test only if
     its own pre-check passes.
   - Breaks this link: a precise null (s6 k2: upper bound below 25% of the
     base rate), or a lead as large as the effect. The paper can survive
     as "credit, not crisis" if 0039 holds, but loses its clean causal
     piece.
2. **Idea 0039 second.** No new build: an explore script on the same
   `deputy_base_panel`. Before filing, profile the author-link value
   share against gate g2 (at least 80% of deputies and 85% of value) on
   the build's `link.parquet` counts (note N018).
   - Makes it: the payment-year term is at least 25% of the base rate and
     larger than the lead. Deputies claim their money on the floor, which
     answers Samuels (2002) for the post-2015 regime and gives Paper 1 its
     missing W4 evidence.
   - Breaks it: a precise null (claiming happens elsewhere, for example
     social media or local radio, which this panel cannot see), or a lead
     at least as large as the payment term (the floor is for requests).
     The second is itself publishable as a description, not as credit
     claiming.
3. **Idea 0040 third**, after the sponsor-list check. If the official
   lists name sponsor and town, redesign the treatment to the deputy's
   own RP9 and redo R-POWER; otherwise run it as written (thin margin:
   passes only for F up to 1.70).
   - Makes it: an RP9 term comparable to 0039's payment term (secret
     money claimed like public money).
   - Breaks it: a precise null, which is a result only if powered ("the
     secret stayed secret on the floor"); an underpowered null is
     reported as a description.

The paper exists if links 1 and 2 both show a powered response, or if
either shows one and the other a precise null that contrasts with it
(talk for disasters but not for money, or the reverse). It does not exist
as a speech paper if 0035 and 0039 are both precise nulls; then the
panel's money and vote outcomes would carry a smaller paper on how
deputies serve their bases after disasters.

Votes are the weakest part today: 0035's vote outcome has a smallest
effect of 1 point but no MDE yet, and only deputies who ran again have a
vote change. The paper should not promise "votes" until that pre-check
is computed on the build.

## 11. Sources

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
