# Idea candidates, wave 8, 2026-12-08

Worker w-ideas5, planner run of 2026-12-08 (decided by the planner under
Gabriel's delegation of 2026-12-03, extended 2026-12-05 and 2026-12-07). The
task: 6-10 new questions that add a link to Paper 1
(`research/papers/budget-power-incumbency.md`: does the Pix money buy
something voters see, does the local incumbent get the credit) or to Paper 2
(`research/papers/deputies-and-their-bases.md`), or seed a third paper from
data on main, each with a power pre-check that keeps a margin: MDE at most
0.8 x the smallest effect worth knowing. The two that pass and look new
became ideas 0041 and 0042.

## What was read, and what was not

- Records: both paper dossiers, `research/papers/idea-candidates-2026-12-07.md`,
  `research/papers/idea-screen-2026-12-07.md`, the reports of campaigns 0037
  and 0038 (0036 and 0039 are still running), the last 15 entries of
  `research/lessons.md`, `research/agent-notes.md`, `data/catalog.yaml`, the
  title and status of every idea file, and the planner's idea list.
- Bucket: exploration-half derived files only, read for counts and design
  numbers: `transferegov_pix_plans` (plans.parquet), `function_spending_panel`
  (2013-2019 spending; from 2020-2024 only the population column),
  `deputy_base_panel` (pair keys, the 2011-2014 pre-period speeches, and the
  payment column `paid_now_any`, which is idea 0039's treatment),
  `mayor_incumbency_panel` (winners' eligibility, 2016 and 2020), and
  `samu_panel` restricted to the exploration list. Nothing sealed, nothing
  from the confirmation half, no outcome estimate. The scripts and their
  outputs are in the worker's scratchpad (`mde_pix_works.py`,
  `mde_reeligible.py`, `mde_region_claim.py`); every number they printed
  that is used here is copied below.
- MDE = 2.8016 x SE (80% power, 5% two-sided; decision 0007,
  `terrain.power.mde_from_se`). Margin = MDE / smallest effect worth
  knowing; it must be at most 0.8 (the lesson of campaign 0038, 2026-12-08).

## How the two lessons of 2026-12-08 were applied

- **Base rates on the fitted rows.** Campaign 0038 was killed because its gate
  took a base rate from other years (0.0452) when the fitted rows had 0.0324.
  Here each base rate and SD comes from the same units and years the main
  model would fit, or from a stand-in that keeps those units and years:
  - C1 (idea 0041): the design's own clustered SE, on the real 2020-2024
    town-years and real treatment, with the town's 2015-2019 spending in
    place of 2020-2024 spending (the time-shift stand-in of idea 0028).
    No formula and no borrowed base rate.
  - C2 (idea 0042): the mean and residual SD of any payment on the exact fit
    rows (68,778 linked pair-years, 2017-2024). This column is idea 0039's
    treatment; no contrast by the new treatment was computed.
- **Realised against projected SE.** For idea 0039 the town-level projection
  from these same files (pre-period SD / base rate 3.69, N 69,509, residual
  treatment variance 0.0616) gives an MDE share of 0.158, while the realised
  main run gave 0.276 (`research/explore-runs/0039/47971748030.md`): a factor
  of 1.75 from clustering, the lag and lead terms and the smaller N. Every
  formula-based MDE below is also shown times 1.75, and a candidate passes
  only if the inflated margin is still at most 0.8.

## Table

| # | One-line claim | Design | Main threat | Smallest effect worth knowing (source) | MDE (non-outcome inputs, same units and years) | Margin | Novelty (closest work) | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C1 | Pix money declared for visible works (functions 13, 15, 20, 26, 27) raises the town's committed spending on those functions by more than the town's own marginal share would | Town x class x year 2020-2024, exploration half (2,781 towns, 41,274 rows); treatment: accepted Pix plan value per inhabitant by official function code (`transferegov_pix_plans`); outcome: committed spending on the class's functions (`function_spending_panel`); town x class and class x year effects; primary = cumulative pass-through, years t and t+1 | Year-to-year Pix is not random: a town that plans works may ask for Pix and spend its own money too (a lead term tests anticipation) | 0.25 reais per real above the fungibility benchmark (idea 0028's smaller gap, anchored on the partial, temporary substitution IPEA (2025) finds for health amendments) | Cumulative 0.165 (SE 0.0587); same year 0.118 (SE 0.042); lead term 0.083. From the design's clustered SE on a stand-in outcome, so no 1.75 inflation applies | **0.66** (same year 0.47) | Partly new. Health amendments and municipal health spending: IPEA (2025), Ulinski et al. (2024), Souza et al. (2026, flypaper, 140 towns). No study of Pix by official function code found | **Idea 0041** |
| C2 | Deputies pay their base towns more in the municipal election year when the town's mayor can run again (first term) than when the mayor is term-limited | Deputy x base town x year 2017-2024 (`deputy_base_panel`, 68,778 linked pair-years, 2,774 towns, 1,057 deputies); D = mayor eligible x municipal election year (2020, 2024); pair x mayor-term and deputy-year effects | Demand: first-term mayors may ask for more money in election years (Klein 2012); the deputy-year effects make the estimate a reallocation of a fixed quota, but whose initiative it is stays open | 25% of the base rate of any payment (campaign 0036's money yardstick), 0.049 | 0.0147 (base rate 0.1966, residual SD 0.2063, s 0.169, R² of D on the effects 0.841); x 1.75 = 0.0258 | **0.30** (inflated 0.52) | Partly new. Klein and Sakurai (2015), Klein (2012): first-term mayors' budgets and grants in election years; Brollo and Nannicini (2012): the president's transfers to aligned mayors. None on deputies' own amendments by the mayor's eligibility, within deputy and year | **Idea 0042** |
| C3 | Credit claiming at the region level: deputies name any base town of an intermediate region in years their money reaches that region (higher base rate than 0039's town level) | Deputy x base region x year 2016-2024 (`deputy_base_panel`); post hoc follow-up of idea 0039, as its report suggests | Post hoc: 0039's payment term was read | 25% of the base rate (idea 0035's yardstick) | Base 0.116, SD 0.175 (2011-2014 pre-period, 4,652 region-years); treatment s 0.436, residual variance 0.0609, N 13,866: MDE share 0.145; x 1.75 = 0.254 | 0.58 (inflated **1.02**) | New, but a post hoc variant of 0039 | Fails the inflated margin: the region gains base rate but loses units, so the MDE share falls only from 0.158 to 0.145. Not filed |
| C4 | When the deputy's party takes a base town's mayoralty (any margin), the deputy's money to it shifts to Pix | Within-pair event study at the 2016 and 2020 municipal elections, pair and deputy-year effects | Post hoc: campaign 0037 read the Pix tilt in allied close races (0.254); the deputy's party is not in `deputy_base_panel` | 0.223 log points (idea 0010's yardstick) | Not computed: needs the deputy's party per Câmara id (a build from `camara_deputies` and `tse_general`) | - | Partly explored (Baião and Couto 2017; campaign 0037) | Not filed: post hoc and needs a build before any power check |
| C5 | Mayors switch into the party of the deputies who pay them | Dyads of re-running mayor x party, 2016 to 2020 and 2020 to 2024; money from the party's deputies in the term | Reverse timing: money follows a mayor already joining | 25% of the dyad base rate (judgement) | Not computable on main: no build links a mayor's party across elections (the CPF link exists only in memory inside `mayor_incumbency_panel`'s build). An assumed switching rate of 35% over about 30 parties gives a dyad base of about 0.012 and an MDE of about 0.37 of it, before inflation | above 1 (assumed inputs) | Partly explored: Novaes (2017, *AJPS*) on disloyal brokers; Hott et al. (2020, *Public Choice*): switching does not change transfers (the reverse direction) | Fails on assumed inputs; needs a build. Not filed |
| C6 | Pix money keeps the mayor's party in office, or deters challengers, at the town level | Town-level, 2020 cohort, Pix per inhabitant | Allocation follows alliances | A third of the reversal, 0.072 (Paper 1 dossier) | Recorded: 1.6-2.9 points per R$ 100 against 0.25 (W3, idea 0032) | 6-12 | Partly explored | Fails (recorded). Not filed |
| C7 | Third paper: SAMU 192 arrival cuts deaths (staggered rollout, `samu_panel`; 1,238 of 2,783 exploration towns get a unit in 2005-2024) | Staggered event study, all towns | Rollout targets need | - | Not computed: deaths are in `sim_homicides` raw only (homicides, no other causes); a build is needed | - | Done: Ygosse-Battisti (2024, FGV thesis), Callaway-Sant'Anna on the same rollout, 5.7% fewer untimely deaths | Not new. Not filed |
| C8 | Flypaper: a real of Pix raises total town spending by a real | C1's panel, total spending | As C1; and town budgets must balance, so a pass-through near 1 is expected under both views unless the town saves | 0.5 reais per real (judgement: half crowd-out) | 0.242 (SE 0.0863), stand-in outcome as C1 | 0.48 | Partly explored (Souza et al. 2026, health, one state) | Passes but the question is weak. Kept as a declared secondary of 0041, not an idea |

## Why C1 and C2

- **C1 (idea 0041)** gives Paper 1 the "what the money buys" link that W3 could
  not test at power on votes (idea 0032, parked): it moves the outcome from
  votes to the town's own accounts, where 2,781 towns x 5 years x 3 classes
  give power. Its MDE is the design's own clustered SE on the real rows, so
  the base-rate failure of campaign 0038 cannot recur. It revives idea 0028
  (parked) with a new estimand: the pooled visible classes on official codes,
  chosen after seeing 0028's MDEs (the planner's note in 0028 asks a revival
  to say so). No outcome of 2020-2024 was read by 0028 or here. No build is
  needed: both inputs are exploration-half derived files.
- **C2 (idea 0042)** gives Paper 1 and Paper 2 a supply-side link on the
  credit question: if deputies expect the incumbent mayor to get credit for
  money, they route money to mayors who can run, in the year they run. It
  needs no build: `deputy_base_panel` and `mayor_incumbency_panel` are on
  main. It uses money as the outcome, whose base rate (0.197) is six times
  the speech base rate that sank idea 0039.

## What failed, in one line

Region-level claiming (C3) fails once the realised inflation of campaign 0038
is applied; C4 and C5 need builds and C4 is post hoc; town-level vote and
entry designs (C6) fail on recorded SEs; SAMU and mortality (C7) is done.

## Sources

- IPEA (2025), municipal study of health amendments, 5,523 towns, 2015-2024
  (news release and repository entry, abstract level):
  https://www.ipea.gov.br/portal/categorias/45-todas-as-noticias/noticias/16375-emendas-elevam-gasto-municipal-com-saude-mas-impacto-na-rede-fisica-e-em-desfechos-e-limitado-aponta-ipea
  and https://repositorio.ipea.gov.br/entities/publication/ed33506b-26ee-4f03-ae3d-e5927c820ed8.
  Towns whose amendments exceed 21.1% of the health floor raised total health
  spending by 11.8% on average and cut their own effort temporarily, with no
  evidence of full, permanent substitution.
- Ulinski et al. (2024), "Efeitos das emendas parlamentares no financiamento
  municipal da atenção primária à saúde", *Cadernos de Saúde Pública*
  (abstract): https://consensus.app/papers/details/w:25e328f7-0a8e-47fb-9e40-23901e1c78c4/
- Souza et al. (2026), "The flypaper effect in the health area", *Public and
  Municipal Finance* (abstract):
  https://consensus.app/papers/details/w:31e2e68e-7039-4a98-880b-db5e4581afeb/
- Nascimento and Gadelha (2026), "The Budget as an Instrument of Distributive
  Justice: ... PIX Amendments in Brazil", *Cadernos de Finanças Públicas* 02
  (first pages read): state-level panel, HDI outcome; not about town spending
  by function. https://publicacoes.tesouro.gov.br/index.php/cadernos/article/download/300/378/1217
- Klein and Sakurai (2015), "Term limits and political budget cycles at the
  local level", *European Journal of Political Economy* (abstract):
  https://consensus.app/papers/details/w:94f5f917-ad6f-497e-ab4f-4bf4f39a6cc6/
- Klein (2012), "Elections and fiscal policy at the municipal level in Brazil",
  FGV repository (abstract): first-term mayors make up lost taxes with grants
  in election years. https://consensus.app/papers/details/w:94b41fd5-e558-48ce-a3a0-3a81fbf73809/
- Brollo and Nannicini (2012), "Tying Your Enemy's Hands in Close Races",
  *APSR* 106(4) (known; not re-read).
- Baião and Couto (2017), *Opinião Pública* 23(3) (abstract):
  https://consensus.app/papers/details/w:2ced80f5-2389-40b5-88fd-e5620c304dd7/
- Novaes (2017), "Disloyal Brokers and Weak Parties", *AJPS* (abstract):
  https://consensus.app/papers/details/w:3cfd236d-67fd-41ee-b78d-b057f8b0c43e/
- Hott et al. (2020), "Party switching and political outcomes: evidence from
  Brazilian municipalities", *Public Choice* (abstract):
  https://consensus.app/papers/details/w:f18637f2-12df-4d99-9b97-35d3f218241f/
- Ygosse-Battisti (2024), "Mobile emergency care system and population
  health: a study of SAMU-192 in Brazil", FGV thesis (abstract):
  https://consensus.app/papers/details/w:0c5a03e1-0029-4a85-8957-9f5ca24dd17f/
- Web searches of 2026-12-08 (Portuguese): on Pix and municipal spending by
  function (descriptive and legal work only, e.g. Transparência Internacional's
  2023 Pix report); on amendments and mayors' re-election (Insper and
  consultancy notes on amendments and the 2024 re-election record, not on the
  deputies' timing by the mayor's eligibility).
