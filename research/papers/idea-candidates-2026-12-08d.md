# Idea candidates, wave 11, 2026-12-08: one free regular slot, honest power, not post hoc

Worker w-ideas8, planner run of 2026-12-08 (decided by the planner under
Gabriel's delegation of 2026-12-03, extended 2026-12-05). The task: 6-10
candidates for one free regular campaign slot, preferring (a) Paper 1
mechanisms that are not post hoc, (b) continuations of the weather paper
that do not depend on campaign 0044's result, (c) anything else on main
with an official exogenous shock or threshold and all towns x years. Each
MDE is 2.8016 x the SE of the exact planned model (same rows, fixed
effects, clustering) fitted to a pre-period or placebo term; a candidate
passes if MDE <= 0.8 x the smallest effect worth knowing. Nine candidates;
three pass; two are not post hoc, look new and were filed: ideas 0047 and
0048.

## What was read, and what was not

- Records: `AGENTS.md`, `research/agent-notes.md`, `data/catalog.yaml` and
  the build manifests, every idea's title and status, the candidate files
  of 2026-12-08, -08b and -08c, the Paper 1 dossier, the last 15 lessons,
  the report of campaign 0042 and the main record of idea 0045
  (`research/explore-runs/0045/48057534355.md`), idea 0016's file (the STF
  rulings) and idea 0034's smallest effect. A search of `explore/` and
  `research/explore-runs/` for the outcomes and treatments used here:
  re-election status (`ran_t1`, winning at t1) was used only to split idea
  0035's speech outcome; `religious_org_panel` only by campaign 0023 (close
  races); MiDES shows never by weather.
- Bucket, exploration half only (derived files): `deputy_base_panel`
  (payments of t0 + 2 to t0 + 4, before the election result was known),
  `religious_org_panel` (openings of 1996-2009), `mides_shows_panel`
  (payments of 2003-2012 and coverage counts), `rain_exposure`
  (`rain_monthly.parquet`, treatment side). Only counts, shares, pre-period
  means and SEs were printed; no coefficient of any fit. Nothing sealed,
  nothing of the confirmation half, no outcome of a test window.
- Scripts (outside the repository):
  `/tmp/claude-1000/s/084868770828/scratchpad/w8/code/` (`shocks_cal.py`,
  `power_lame.py`, `power_church.py`, `power_shows.py`). Every number below
  is copied from their output.

## A data bug found on the way

`religious_org_panel` (hash `bff7e1e31e0b6931`): `opened_all` is not a
count. `town_year` in `src/terrain/builds/religious_org_panel.py` sums
`pl.lit(True)` inside a group-by, and polars returns 1 for any group (checked
on a three-row frame), so `opened_all` is 1 where a town opened any
religious establishment in the year and 0 otherwise. Its 1996-2009 mean is
0.27 while its own subset `opened_matriz` has 0.92;
`tests/test_build_religious_org_panel.py` asserts values of 1. The other
`opened_*` columns sum row conditions and are counts. Campaign 0023's gate
(`explore/0022_churches_gate.py`) built its placebo outcome `pre_open` from
`opened_all`, so idea 0022's power verdict was computed on the indicator,
not on counts. Idea 0048 uses `opened_matriz`. A fix (`pl.len()`) is a
separate owner PR with a new build hash.

## Table

MDE = 2.8016 x SE (80% power, 5% two-sided; decision 0007). Margin = MDE /
smallest effect worth knowing; it must be at most 0.8.

| # | Claim | Design | Main threat | Smallest effect worth knowing (source) | Honest-power MDE (exact model, placebo, same units) | Margin | Post hoc (records checked) | Novelty (closest) | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C1 | (a) The STF transparency rulings (ADI 7688, Aug 2024; ADPF 854, Dec 2024: work plans and own bank account before payment; 2020-2024 Pix without plans blocked) cut Pix to opaque towns | Town-year DiD, Pix by plan year (`transferegov_pix_plans`), exposure = the town's pre-rule Pix without a plan | The August 2024 suspension hit every town at once, inside the art. 73 window; the 2025 block depends on each town's compliance, measured after the rule (endogenous); 99%+ of plans carry function codes, so pre-rule opacity barely varies | 0.223 log points (Gabriel's 25% rule, idea 0010) | Not computed: no exposure fixed before the rule with spread | - | No (idea 0016 parked at design on power for the vagueness version) | Legal and descriptive work only (idea 0016's table) | No design. Not filed |
| C2 | (a) Allied towns spend the extra Pix on procurement or visible functions before the 2024 re-run | 2020 close races, town level, MiDES commitments (7 states) or `function_spending_panel`, 2021-2024 minus 2017-2019 | The first stage is a few reais per inhabitant against thousands of total spending | About 0.01-0.02 log points (wave 9, C6) | Recorded for the same model on visible spending, all states: MDE 0.627 (`idea-candidates-2026-12-08b.md`, C6); MiDES covers fewer towns, so larger | above 30 | No (MiDES commitments never read) | Partly explored (idea 0032 parked) | Fails by more than 30x. Not filed |
| C3 | (a, Paper 2) A deputy who just lost re-election stops paying her base towns in t0 + 5, on amendments written after the vote (the budget calendar: the outgoing Câmara writes the next budget; EC 86/2015 makes it mandatory) | `deputy_base_panel` pairs, t0 2014 and 2018, deputies who ran at t1; `paid_any` in t0 + 2..5; D = lost x (t0 + 5); pair and town x year effects; deputy clusters | Anticipation (gate tests t0 + 3 and t0 + 4); lost pull in ministries after February, not choice (Pix line); who wins | 25% of the re-elected base rate 0.1695 = 0.0424 (campaign 0036's money yardstick, used by idea 0042) | Placebo lost x (t0 + 4) on t0 + 2..4 rows (43,206 pair-years, 736 deputy-terms, 273 lost): SE 0.0111 deputy / 0.0089 town, **MDE 0.0310**; lost x (t0 + 3): 0.0263 | **0.73** | No: no record splits money by winning at t1 | New for Brazil: Kerevel (2015, Mexico, term-limited deputies), Veiga et al. (2019, lame-duck mayors), Rothenberg et al. (2000, votes) | **Idea 0047** |
| C4 | (a) The EC 126/2022 quota jump (individual amendments from 1.2% to 2% of net revenue in 2023, after RP9 ended) went to allied or base towns | Pair-level before/after 2023 | Every deputy treated in the same year: no comparison group; the allied 2023-24 window is campaign 0045's outcome (active) | 0.223 | Not computed | - | Allied window: yes (0037, 0045) | Not searched | No design. Not filed |
| C5 | (b) Towns cut paid shows (festivals) after extreme rain or drought (prosecutors ask towns in emergency to cancel them) | `mides_shows_panel` town-years with 12 months reported, test 2013-2024 (14,020 town-years, 1,445 towns, shock share 0.261); ln(1 + payments); shock_t, shock_{t-1}; town and state x year FE | Placebo years (2003-2012) lack MG and PR; heavy tails (campaign 0034 lesson); 7 states | 10% of payments (Bueno 2023 via idea 0034, the project's show yardstick) = 0.0953 | Placebo 2003-2012 (5,834 rows, 814 towns, 5 states), shocks t+3, t+2: single year 0.0723 (town) / 0.0935 (state); cumulative 0.1075 / 0.1507. Any show (base 0.55): single 0.0498 / 0.0580 | 0.76 single, town; 0.98 state; cumulative 1.13-1.58 | No (shows read by election timing only) | None found | Fails at the project's 10% bar except one line (passes only at wave 10's 25% judgement). Not filed |
| C6 | (b/c) More religious organizations are founded after extreme rain or drought (religious coping) | `religious_org_panel` 2010-2024 (41,670 covered town-years, 2,778 towns, shock share 0.239); ln(1 + head offices opened); shock_t + shock_{t-1}; town and state x year FE | Registration for relief rather than founding; snapshot registry | 5% (judgement; US stated-religiosity effects near zero, Frijters et al. 2023) = 0.0488 | Placebo 1996-2009 (38,892 rows), shocks t+3, t+2: cumulative SE 0.0080 town / 0.0116 state, **MDE 0.0325**; single 0.0153 | **0.67** | No: `religious_org_panel` read only by campaign 0023 (close races) | New: Bentzen (2019, beliefs), Costa et al. (2022, economic shocks, affiliation) | **Idea 0048** |
| C7 | (b) A weather shock before a municipal election changes turnout or blank and null votes | Idea 0045's rows and model | Turnout is not in a derived panel | 1 point of turnout (judgement) | Not computed: needs a build from `tse_results` | - | No (follows 0045's null; turnout never read against weather) | Disasters and participation: Pakistan floods, Katrina (not re-read) | Needs a build. Not filed |
| C8 | (b) Weather shocks bring federal emergency recognitions (S2ID) and emergency procurement (dispensa), more for aligned mayors | Town-month; declarations as the first stage | Declarations are political (the point) | - | Not computed: needs S2ID (a `*.gov.br` acquisition) and MiDES by procurement mode (a BigQuery aggregate the planner must dry-run) | - | No | Cooperman (2022, declarations) | Needs two acquisitions (as wave 10, C8). Not filed |
| C9 | (c) The new FUNDEB VAAT top-up (EC 108/2020, from 2021) is a formula windfall to the mayor's term: does it lift the 2024 re-run? | Regression kink at the VAAT minimum, all towns, 2021-2024 | Kink designs need many towns near the kink; VAAT comes from the town's own revenue two years before | A third of the reversal, 0.072 (Paper 1 dossier) | Not computed: needs VAAT per town (a build). The FPM bracket design on the same outcome failed by 2.5-3.2x (`idea-candidates-2026-12-08b.md`, C5) | - | Outcome read (2020 cohort), treatment not | Not searched | Needs a build; likely weak. Not filed |

## Why C3 and C6

- **C3 (idea 0047)** tests the motive behind Papers 1 and 2 with a rule of
  the calendar: amendments for t0 + 5 are written after the vote by
  deputies who know whether they won, and they must be paid. A drop for
  losers says base-town money is electoral; a precise null says it follows
  something else, which fits campaigns 0040 and 0042 (no tilt to mayors who
  can run, no election-year bunching). No build: `deputy_base_panel` on
  main. Its margin (0.73) is the thinner of the two; its MDE is the exact
  model on two placebo years, the larger binding.
- **C6 (idea 0048)** gives the weather paper a civil-society chapter that
  does not depend on campaign 0044: if town governments and voters do not
  respond to weather (ideas 0036, 0045), do churches? Thirty years of
  founding in every exploration town, a physical shock against each town's
  own climate, no build. Margin 0.67 against a strict 5% bar.
- Both are not post hoc and every rule was set before any outcome of their
  test windows was read.

## What failed, in one line each

C1 and C4 have no comparison fixed before the rule; C2 is diluted by more
than 30x; C5 passes only under a looser bar than the project's own for
shows; C7, C8 and C9 need builds or acquisitions before any power check.

## Sources

- Kerevel (2015), "Pork-Barreling without Reelection? Evidence from the
  Mexican Congress", *Legislative Studies Quarterly* (abstract):
  https://consensus.app/papers/details/w:e187456f-2ea2-4095-b178-9eb3e0d68133/
- Veiga et al. (2019), "The Effects of Electoral Incentives on Fiscal
  Policy: Evidence from a Legislative Change at the Local Government
  Level", *Journal of Law, Economics and Organization* (abstract):
  https://consensus.app/papers/details/w:a7835250-351b-4ee5-8a72-e7a4c1bbf2f4/
- Rothenberg et al. (2000), "Lame-Duck Politics: Impending Departure and the
  Votes on Impeachment", *Political Research Quarterly* (abstract):
  https://consensus.app/papers/details/w:655b88ec-25d6-49c6-9f34-e3a8f42c8a9d/
- Goodman et al. (2004), "Lame-Duck Legislators and Consideration of the
  Ship Subsidy Bill of 1922", *American Politics Research* (abstract):
  https://consensus.app/papers/details/w:b7cbcf9a-862a-4910-bdd3-af067b4d1134/
- Pedron et al. (2025), "Electoral Benefits of Pork Barrel Politics in the
  US", *Political Studies Review* (review; abstract):
  https://consensus.app/papers/details/w:690491e2-4aca-42a9-b074-28a959fae473/
- Baião and Couto (2017), "A eficácia do pork barrel", *Opinião Pública*
  (abstract):
  https://consensus.app/papers/details/w:2ced80f5-2389-40b5-88fd-e5620c304dd7/
- Santos et al. (2023), individual amendments and the votes of the 54th
  legislature's deputies, *Revista Debates* (abstract):
  https://consensus.app/papers/details/w:1ac882a8-d5b3-4e76-9118-1a3509b8dab8/
- Bonfim et al. (2023), "Mandatory Individual Amendments", *Brazilian
  Political Science Review* (abstract; EC 86/2015 and execution):
  https://consensus.app/papers/details/w:1c740092-661b-46db-978a-00cbbcf937cf/
- Bentzen (2019), "Acts of God? Religiosity and Natural Disasters Across
  Subnational World Districts", *Economic Journal* (abstract):
  https://consensus.app/papers/details/w:c1917ebf-b081-4f97-b8b4-526f59b995c7/
- Frijters et al. (2023), "Importance of Religion after Adversity", *Journal
  for the Scientific Study of Religion* (abstract):
  https://consensus.app/papers/details/w:5d5a6843-6386-4ec3-943b-d3b374256f6d/
- Costa et al. (2022), "Stop Suffering! Economic Downturns and Pentecostal
  Upsurge", *Journal of the European Economic Association* (abstract):
  https://consensus.app/papers/details/w:f0975580-df62-4fbc-98d0-c2ccf1034759/
- Komatsu (2019), essays on the expansion of the Universal Church, USP thesis
  (abstract):
  https://consensus.app/papers/details/w:4a4ddd74-04bd-4671-966e-7cb064a538ce/
- Tonetto et al. (2025), municipal fiscal capacity and the 2024 floods,
  *Sustainability* (abstract; the closest hit for C5, not on festivals):
  https://consensus.app/papers/details/w:197c7c56-1deb-47b0-a7b2-7771a40d6084/
- Bueno (2023, *AJPS*) via `research/ideas/0034-show-ban-eight-states.md`;
  Cooperman (2022) and the wave 10 sources via
  `research/papers/idea-candidates-2026-12-08c.md`; the STF rulings via
  `research/ideas/0016-strategic-vagueness.md` (not re-read).
