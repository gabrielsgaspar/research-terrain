# Idea candidates from this week's data, 2026-12-07

Worker w-ideas4, planner run of 2026-12-07 (decided by the planner under
Gabriel's delegation of 2026-12-03, extended 2026-12-05). The task: questions
that use the data that reached main this week (`camara_speeches`,
`camara_speech_towns`, `mides_shows_panel`, `mides_commitment_counts`,
`transferegov_pix_plans`, `rp9_panel`, `munic_risk_panel`), ideally adding a
section to Paper 1 (`research/papers/budget-power-incumbency.md`), ranked on
power and novelty. The two best became ideas 0039 and 0040.

## What was read, and what was not

- Records: the Paper 1 dossier, the idea screen of 2026-12-07
  (`research/papers/idea-screen-2026-12-07.md`), the Paper 1 literature scan
  of 2026-12-07 (open in another worker's branch, read as a file), the
  idea files and their status lines, `research/lessons.md`,
  `research/agent-notes.md`, `data/catalog.yaml`, the build manifests of
  the new datasets, and the run records named below.
- Bucket: not read. This session's attempt to list the bucket was refused
  by the local permission check, so no exploration-half file was opened. All
  counts below are national and halved for the exploration half (decision
  0011 splits by municipality).
- New treatment-side counts (no outcome): from public files already in a
  local scratch folder, the TSE 2014, 2018 and 2022 federal-deputy votes by
  town (`votacao_candidato_munzona`, used only to define deputies' base
  towns, the rule of idea 0035) and the CGU amendments file
  (`EmendasParlamentares.zip`, payments by recipient town and month). No
  speech, no vote change and no spending outcome was read; author names were
  used in memory only and nothing with a name was written. Script and output:
  the worker's scratchpad, `probe.py`, `probe_rp9b.py`, `mde.py`.
- The only outcome-side numbers used are idea 0035's 2003-2010 speech base
  rate and residual SD (a pre-period with no treatment attached) and recorded
  standard errors.

## Treatment-side counts (national, no outcome)

Base pairs: an elected federal deputy and a town where the deputy got at
least 5% of the town's nominal federal-deputy votes (idea 0035's rule):
19,713 (2014), 17,647 (2018), 16,633 (2022), the counts of idea 0035.

| Treatment on base pair-years | Years | Pair-years (linked) | Share treated s | R² on pair and deputy-year FE | F = 1/sqrt(1 - R²) |
| --- | --- | --- | --- | --- | --- |
| Any individual amendment payment from the deputy to the town (CGU, any recipient in the town) | 2016-2024 | 142,565 | 0.195 | 0.584 | 1.551 |
| The same, Pix (transferências especiais) only | 2020-2024 | 75,650 | 0.137 | 0.658 | 1.710 |
| RP9 (rapporteur amendments of budget years 2020-2022) paid to the town government | 2020-2023 | 70,588 | 0.363 | 0.466 | 1.368 |

- Author link: CGU author name to the elected deputy's ballot or civil name,
  ties broken by the state of most money; 85.0% (2014 term), 87.9% (2018)
  and 85.7% (2022) of deputies with a base linked.
- Share paid by year: 2015 0.001 (CGU recipient rows barely start), 2016
  0.158, 2017 0.182, 2018 0.175, 2019 0.132, 2020 0.174, 2021 0.201, 2022
  0.184, 2023 0.262, 2024 0.307. Pix: 2020 0.043 to 2024 0.240.
- RP9 to the town government, share of base pair-years: 2020 0.251, 2021
  0.337, 2022 0.382, 2023 0.484 (payments of 2020-2022 budgets made in 2023).

## Common inputs to the speech MDEs

- Outcome: the deputy's speech metadata name the base town in the year
  (`camara_speech_towns`). Base rate 4.52% of pair-years, residual SD 0.1646
  after pair and deputy-year means, intra-town-year correlation 0.036
  (deff 1.067): 2003-2010, idea 0035.
- Exploration half: half of the national pair-years, times 0.83 for
  deputy-years with at least one speech (idea 0035's probe: 4,193 of about
  5,048 deputy-years).
- Town-tag share by year (build manifest of `camara_speech_towns`): 2003-2010
  13.6%; 2016-2024 mean 13.4%; 2020 6.1% and 2021 7.3% (remote sessions).
  Where a design's years tag fewer towns, the MDE share is scaled by
  1/sqrt(tag share ratio).
- MDE = 2.8016 x SE (decision 0007, `terrain.power`). SE = SD / sqrt(N s
  (1 - s)) x F x sqrt(deff).
- Smallest effect worth knowing for an attention outcome: 25% of the base
  rate, the planner's yardstick of idea 0035 (wave 6, 2026-12-05): a
  response under a quarter of normal attention would not change what voters
  can learn from the floor. No paper reports a speech response per payment.

## Table

| # | One-line claim | Design | Main identification threat | Smallest effect worth knowing (source) | MDE (non-outcome inputs) | Novelty (closest paper) | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- |
| C1 | Deputies name on the floor the base towns their amendment money reaches in that year (credit claiming) | Deputy x base town x year, 2016-2024; any individual payment in t; pair and deputy-year FE; rain shock control; lead and lag terms | Requests precede payments (speech asks, money follows): the lead term separates them; local shocks raise both (rain control; idea 0035) | 25% of the base rate, 0.0113 (idea 0035) | 0.00767 = **0.170 of the base rate** (N 59,164, s 0.195, F 1.551) | New for Brazil. US analogue: Grimmer, Messing and Westwood (2012, *APSR* 106(4), doi 10.1017/S0003055412000457), press releases on grants. Brazil: Montini et al. (2025, SSRN) argue credit claiming drives amendments to small towns, without speech data | **Idea 0039** |
| C2 | Deputies claimed the secret budget: base towns are named more in years RP9 money reaches the town hall | Same panel, 2020-2023 (2018 bases); RP9 of budget years 2020-2022 paid to the town government in t; control for the deputy's own individual payments | RP9 went to allies, and in 2020-2022 mostly to health in the pandemic; town-level health shocks raise both; sponsor unknown, so the effect is spread over the town's base deputies | 25% of the base rate, 0.0113 (idea 0035) | 0.00910 = **0.201 of the base rate** (N 29,294, s 0.363, F 1.368, tag-share scale 0.76) | New as far as found. RP9 studies are descriptive or electoral (Schaefer et al. 2024, *Revista Uruguaya de Ciencia Política*; Linhares Neto 2023, *Pesquisa & Debate*); none uses speeches | **Idea 0040** |
| C3 | Deputies claim Pix money more than tied money (no ministry, no plaque) | C1's panel, 2020-2024, Pix and tied payments as two treatments | Pix and tied money go to different towns and years; both FE sets absorb most | 25% of the base rate | Pix term alone 0.295 of the base rate; Pix minus tied 0.42 (independent bound) | Partly new (Barbosa 2025, descriptive Pix) | Fails R-POWER; a declared descriptive secondary of 0039 |
| C4 | Deputies claim less where the mayor is their co-partisan (shared credit) | C1's interaction with a co-partisan mayor in office | Co-partisan mayors get more money (Baião and Couto 2017) | 25% of the base rate | 0.42-0.57 of the base rate for a co-partisan share of 0.20-0.10 | Partly explored for money, not speech (Baião and Couto 2017, *Opinião Pública* 23(3), doi 10.1590/1807-01912017233714) | Fails R-POWER; descriptive secondary of 0039 |
| C5 | Deputy attention follows the close-race alliance: a co-partisan mayor's narrow win makes the deputy name the town | RD on the deputy's party winning the mayoralty, `amendments_panel` rows at h 7.5%, cycles A and B (cycle C's term has no speech data): 9,409 units | Clean RD; outcome sparse | 25% of the term base rate (about 3% to 10%) | 0.0216 against 0.0075 (p 0.03); 0.0380 against 0.025 (p 0.10); `se_rd_local_linear`, triangular | Partly explored (money only: Baião and Couto 2017; Firpo, Ponczek and Sanfelice 2015) | Fails R-POWER by 1.5-2.9x |
| C6 | Winning the mayoralty raises the attention of the party's federal deputies to the town | Party-level RD, `mayor_incumbency_panel`, cohorts 2012, 2016, 2020 (terms inside 2013-2024) | Clean RD; party attention is sparse | 25% of the base rate | SE/SD 0.0501 (idea 0012's S1 SEs pooled over three cohorts): MDE 0.038 against 0.020 (p 0.08); 0.056 against 0.050 (p 0.20) | New as far as found | Fails R-POWER |
| C7 | The 2020 reversal is larger where the winning party's deputies were already naming the town (2017-2020) | Idea 0012's 2020 jump by a binary pre-election attention dose Z | Post hoc (the reversal has been read); attention is chosen by deputies and tracks party strength, close to S4 "connected parties" (b 0.111, SE 0.0962, `research/explore-runs/0012/45252259366.md`) | A third of the swing, 0.072 (dossier section 3) | Subgroup difference MDE 0.385 (share 0.08) or 0.261 (0.20); a third of the swing needs a jump of 0.90 or 0.36 among attended races: passes the dossier's CV rule only if Z's share is at most 0.32, and only by assuming the whole swing sits where Z = 1 | New, but a near-copy of S4 | Not filed: post hoc, and power rests on an implausible concentration |
| C8 | Pix money paid shows: towns with more Pix money pay more shows (fungibility) | Allied close races as an instrument for Pix, show payments in MiDES (8 states) | Shows are measured in 8 states only; RD on a few hundred races | 10% of the baseline count (Bueno 2023, as idea 0034) | Worse than idea 0034's municipal MDE of 0.131 of baseline on 3,127 town-windows (`research/explore-runs/0034/47910587974.md`), and a close-race sample is a fraction of those | Partly new | Fails R-POWER |

Dropped before the table: Pix composition before the 2024 election by
re-eligible against term-limited mayors (Klein and Sakurai 2015 design on
`transferegov_pix_plans`). It is idea 0032's H1, parked on power (MDE 7.6
points against 2.8); nothing new changes it. Disaster attention in the base
is idea 0035. A Pix-plan or MUNIC risk question was not found that differs
from ideas 0028, 0032 and 0036.

## Why C1 and C2

- Both pass R-POWER with margin, on a design that already passed for idea
  0035 (the same panel and outcome; there the treatment was rain, here it is
  money). Both treatment shares and F were measured, not assumed.
- Both give Paper 1 something it lacks: evidence on who claims credit for
  the money. The dossier's W4 ("who gets the credit") fails R-POWER in every
  close-race design; a panel of deputies' own words does not.
- They share one build with idea 0035: a deputy x base town x year panel with
  the Câmara deputy id, speech mentions, individual and Pix payments, RP9 to
  the town hall and the rain shock. One owner build serves three ideas.
- C3 and C4 (Pix, co-partisan mayors) are kept as declared descriptive
  secondaries of 0039, not tests.

## Sources

- Grimmer, Messing and Westwood (2012), "How Words and Money Cultivate a
  Personal Vote: The Effect of Legislator Credit Claiming on Constituent
  Credit Allocation", *APSR* 106(4): 703-719, doi
  10.1017/S0003055412000457 (abstract and book table of contents only).
- Montini et al. (2025), "Pork Politics and Municipality Size: Evidence from
  Brazil", SSRN (abstract via Consensus,
  https://consensus.app/papers/details/w:cb6c4d9a-675b-4761-b96d-ff4fa2c78292/).
- Baião and Couto (2017), "A eficácia do pork barrel", *Opinião Pública*
  23(3): 714-753, doi 10.1590/1807-01912017233714 (abstract).
- Baião et al. (2018), "A execução das emendas orçamentárias
  individuais", *Revista Brasileira de Ciência Política* (abstract via
  Consensus,
  https://consensus.app/papers/details/w:b97184c4-a2b5-4f4e-965e-f52b62075789/):
  the executive times payments to reward loyal deputies.
- Bonfim et al. (2023), "Mandatory Individual Amendments", *BPSR* (abstract
  via Consensus,
  https://consensus.app/papers/details/w:1c740092-661b-46db-978a-00cbbcf937cf/):
  after EC 86/2015 coalition membership matters less for payment.
- Fernandes et al. (2019), "Speechmaking and the
  Selectorate", *Comparative Political Studies* (abstract via Consensus,
  https://consensus.app/papers/details/w:3bd8547e-3354-4b36-8585-ffa69b478a6c/):
  parochial references in Portuguese debates, by named-entity recognition.
- Araújo (2023), "Produção legislativa e mediação política: as indicações
  na Câmara dos Deputados", *Opinião Pública* (abstract via Consensus,
  https://consensus.app/papers/details/w:3d648195-92d7-4816-9ff5-bf176bff69a4/):
  deputies' requests for local works (indicações), 2007-2018.
- Schaefer et al. (2024), "Electoral financing and political representation
  in Brazil during the Bolsonaro government", *Revista Uruguaya de Ciencia
  Política* (abstract via Consensus,
  https://consensus.app/papers/details/w:52f47e6e-3cbd-480d-b1fb-9170aa8ec9d6/).
- Linhares Neto (2023), "As emendas parlamentares e o orçamento secreto",
  *Pesquisa & Debate* (abstract via Consensus,
  https://consensus.app/papers/details/w:c2cdef20-497e-4fdd-8200-e2659b8bf72b/).
- Klein and Sakurai (2015), "Term limits and political budget cycles at the
  local level", *European Journal of Political Economy* (abstract via
  Consensus,
  https://consensus.app/papers/details/w:94f5f917-ad6f-497e-ab4f-4bf4f39a6cc6/).
- Searches on 2026-12-07 (web, Portuguese and English) found Câmara session
  summaries in which deputies name towns that received their amendments
  (e.g. camara.leg.br plenary summaries), but no study that measures it.
