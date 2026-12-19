---
id: "0047"
title: "Lame-duck money: do federal deputies who lost re-election stop paying their base towns in the year after the vote, on amendments they wrote after losing?"
status: promising
created: 2026-12-08
updated: 2026-12-19
datasets:
  - deputy_base_panel
kill_criteria:
  - "Coverage (gate, k1): fewer than 600 exploration-half deputy-terms (t0 2014 and 2018) with a linked CGU author and a base pair who ran again at t1, or fewer than 150 of them lost at t1 (counted 2026-12-08: 736 and 273). Counts only. Set 2026-12-08 by the worker w-ideas8 before any payment of t0 + 5 was read; decided by the planner under Gabriel's delegation of 2026-12-03 (extended 2026-12-05)."
  - "Power at the gate (k2, R-POWER with margin): 2.8016 x the larger of the deputy-clustered and town-clustered SEs of the placebo term (lost x year t0 + 3, and separately lost x year t0 + 4) of the planned model fitted to rows t0 + 2 to t0 + 4 only, the larger of the two placebo MDEs, is above 0.0339 (0.8 x 0.0424). Computed 2026-12-08: 0.0310 (t0 + 4; t0 + 3: 0.0263). Same date and delegation."
  - "Validity (gate, k3): in that placebo fit, either placebo term has p below 0.05 (deputy clusters) and an absolute value of at least 0.0212 (half the smallest effect worth knowing): deputies who will lose already paid their bases differently before the vote, so the year after cannot be read as the end of the electoral motive. The worker's script fitted these terms but printed only their SEs. Same date and delegation."
  - "Power at the main run (k4): the realised MDE of b (the lost x year t0 + 5 term), 2.8016 x the larger of its deputy-clustered and town-clustered SEs, is above 0.0424: the run is inconclusive and cannot count as a test. Same date and delegation."
  - "Against the idea (k5): the 95% interval of b (deputy clusters) lies inside (-0.0424, 0.0424): losing re-election changes the chance a deputy pays a base town in the year after the vote by less than 25% of the base rate either way. Same date and delegation."
  - "Any gate or main-run estimate, standard error or p-value is not a finite number (the library rule `finite`)."
related: ["0010", "0035", "0039", "0042", "0044"]
---

# 0047: Lame-duck money

Worker w-ideas8, planner run of 2026-12-08 (wave 11). Candidate C3 of
`research/papers/idea-candidates-2026-12-08d.md`. Decided by the planner
under Gabriel's delegation of 2026-12-03 (extended 2026-12-05).

## Claim

The budget calendar gives a clean test of why federal deputies send money
to towns. Each year's budget amendments are written in October to December
of the year before. So the amendments for t0 + 5 (2019, 2023) are written
by the outgoing Câmara, after the October election of t0 + 4 (2018, 2022),
by deputies who already know whether they won. Since EC 86/2015 individual
amendments must be paid, so a defeated deputy's amendments are still paid
in t0 + 5. If deputies pay base towns to win votes there (the electoral
connection, and the broker logic behind Paper 1's alliance premium), a
deputy who has just lost has no reason to keep paying the towns that voted
for her: her base towns' chance of a payment in t0 + 5 should fall against
the same towns' payments from deputies who won. If it does not fall,
payments to base towns follow something other than the next election:
loyalty to mayors, party or career plans (a mayoral run in t0 + 6), or
requests the town makes whoever the author is.

For Paper 2 (deputies and their bases) this is the cleanest test of the
electoral motive on main. For Paper 1 it asks whether the money that
reaches allied mayors is an electoral investment of the deputy: campaign
0042 found allied Pix is not timed to the deputy's own race (-0.121), and
campaign 0040 found no tilt to mayors who can run; a lame-duck drop would
say the money is electoral all the same, a precise null would say it is
not.

## Not post hoc

No record compares deputies' payments by whether they won at t1. Idea
0035's main run (`research/explore-runs/0035/47986457836.json`) split the
speech outcome by `ran_t1`, not money and not by winning. Idea 0042 used
`paid_now_any` in 2017-2024 by the mayor's eligibility. `paid_next` of the
last term year (payments in t0 + 5) has never been read by re-election
status. The power check below reads payments of t0 + 2 to t0 + 4 only (the
years before the result was known) and printed only their base rates and
SEs.

## Prediction (declared before any payment of t0 + 5 is compared by re-election)

- **Primary.** b < 0: the lost x (year = t0 + 5) term of the planned model.
- Readings of the main run: *consistent* if b < 0 with p < 0.05 (deputy
  clusters); *against* (k5) if the 95% interval lies inside (-0.0424,
  0.0424); anything else *undecided*. A significant b > 0 is reported as
  *opposite* (defeated deputies pay their bases more, for example to keep a
  local career).
- Reported, not tested: deputies who did not run at t1 against those who
  won (retirement or another office; 215 deputy-terms); ln(1 + reais);
  t0 = 2018 alone with Pix only (`pix_next`, 2023; Pix names the town when
  written, so it is the cleanest read of the choice made after losing);
  t0 = 2014 alone; the deputy's t1 base towns that were not t0 bases.

## Design

- **Unit:** deputy x base town x payment year, the `deputy_base_panel` pairs
  of t0 = 2014 and 2018 (exploration-half towns where the deputy had at
  least 5% of the federal-deputy valid votes at t0) with a linked CGU author
  (`author_linked`), deputies who ran again at t1 (`ran_t1`).
- **Years:** t0 + 2 to t0 + 4 from `paid_now_any`, and t0 + 5 from
  `paid_next_any` of the t0 + 4 row (payments in the year after the vote).
  t0 + 1 is left out: the new legislature's amendments are paid from
  t0 + 2, so its base rate (0.0665) differs from the others (0.158-0.184).
- **Treatment:** lost = ran at t1 and is not among the elected deputies of
  t1 (`elected_t0` of the t0 + 4 pairs; the Câmara deputy id is stable).
  D = lost x (year = t0 + 5).
- **Model:** `paid_any ~ D | pair + town x year`, clustered by deputy-term
  (town clusters reported; k4 reads the larger). Town x year effects compare
  defeated and re-elected deputies paying the same town in the same year,
  so the town's own demand and calendar (a municipal election year, a
  disaster) drop out; pair effects keep each pair's level.
- **Why credible:** who loses is not random, but the design needs only that
  defeated and re-elected deputies' payments to the same towns would have
  moved alike from t0 + 2..4 to t0 + 5. The gate tests the two years before
  the vote (k3). The amendment rules are the same for both groups:
  individual amendments are mandatory since EC 86/2015 (both terms here),
  and the art. 73 transfer ban of t0 + 4 hits both alike.
- **What it cannot separate:** a drop could also come from losing pull in
  the ministries after 1 February of t0 + 5, not from the choice of towns
  when writing. The Pix line (t0 = 2018), whose town is fixed when written,
  is the closest read of the choice; a build that reads the town named in
  each amendment of budget year t0 + 5 (CGU `EmendasParlamentares.csv`)
  would separate them and is listed as a suggestion, not a step.

## Power (R-POWER), stated first: the smallest effect worth knowing

**25% of the base rate of any payment.** Source: campaign 0036's money
pre-check for idea 0035 (`research/campaigns/0036-disasters-in-the-base/campaign.md`),
the project's yardstick for a money response in the deputy x base town panel,
used again by idea 0042. Re-elected deputies' base rate in t0 + 2..4 on the
fitted rows is 0.1695, so 0.25 x 0.1695 = **0.0424**; the gate bar with the
0.8 margin is 0.0339.

**MDE, 80% power, 5% two-sided (decision 0007), from the exact planned model
on placebo terms (computed 2026-12-08, exploration half):**

- Rows: 43,206 pair-years (t0 + 2..4) of 14,402 pairs, 736 deputy-terms
  (463 won, 273 lost), 2,770 towns; 40,581 fitted after singleton town-years
  drop. Share of rows with a lost deputy 0.279.
- Placebo lost x (year = t0 + 3): SE 0.0094 (deputy), 0.0086 (town): MDE
  **0.0263**. Placebo lost x (year = t0 + 4): SE 0.0111 (deputy), 0.0089
  (town): MDE **0.0310** (binding).
- **Margin 0.0310 / 0.0424 = 0.73**: passes R-POWER with margin, not by much.
  The main run adds a fourth year per pair, which should not raise the SE.
- Reported only: all deputies not re-elected (lost or did not run) against
  re-elected: MDE 0.0217-0.0246. ln(1 + reais): MDE 0.30-0.38 log points
  (no anchored bar; reported).
- Script (outside the repository):
  `/tmp/claude-1000/s/084868770828/scratchpad/w8/code/power_lame.py`.

## Data needed

- `deputy_base_panel` (on main, exploration half: `pairs.parquet`,
  `pair_years.parquet`, hash `faff4c7370835611`). No build, no model labels.
- A campaign: a gate (k1-k3; reads t0 + 2..4 only) and a main run (k4, k5).
  R4 is not "Not applicable" (both steps estimate).

## Main threats, stated now

1. **Anticipation.** Deputies who expect to lose (or plan to leave) may
   change their bases before the vote; k3 tests it.
2. **Execution, not choice** (above).
3. **Who wins.** Re-elected deputies reward towns of their t1 vote; the t0
   base is fixed before the term, so this enters both groups' t0 + 5 rows
   only through towns that are bases in both elections.
4. **Suplentes.** A substitute who sat in the Câmara but lost at t1 counts
   as lost; one who was not elected at t1 but later took a seat is still a
   loser when writing the t0 + 5 amendments, which is the moment that
   matters.
5. **Two terms, one half of the towns** (the deputies span both halves; the
   pair rows are exploration-half towns only).

## Closest work (novelty, 2026-12-08)

- Kerevel (2015, *Legislative Studies Quarterly*): Mexican deputies, all
  term-limited, still submit budget amendments, steered by future careers;
  no within-legislator comparison of winners and losers.
- Veiga et al. (2019, *Journal of Law, Economics and Organization*):
  term-limited (lame-duck) Portuguese mayors raise less grant money and
  invest less; mayors, not legislators.
- Rothenberg et al. (2000, *Political Research Quarterly*); Goodman et al.
  (2004, *American Politics Research*): lame-duck roll-call
  voting in the US House; votes, not money.
- Baião and Couto (2017, *Opinião Pública*); Santos et al. (2023, *Revista
  Debates*): amendments and deputies' re-election votes in Brazil; money as
  the cause of votes, not the response to losing.
- Not found: Brazilian (or other) legislators' amendment money after an
  electoral defeat, against re-elected colleagues paying the same towns.
  Verdict: new for Brazil; the lame-duck idea itself is old.

URLs are in `research/papers/idea-candidates-2026-12-08d.md` ("Sources").

## Status

- 2026-12-08: proposed (worker w-ideas8). Passes R-POWER with margin (0.0310
  against the 0.0339 bar). Not post hoc. No campaign file written.
- 2026-12-08: exploring. Campaign 0046
  (`research/campaigns/0046-lame-duck-money/`) starts when this pull
  request merges.
- 2026-12-19: promising, the recommendation of campaign 0046's close-out report (`research/campaigns/0046-lame-duck-money/report.md`); Gabriel accepts it by approving this pull request. Both runs survived every kill rule: b is -0.0303 (95% interval -0.0531 to -0.00748), outside the band, but the drop comes from the 2018 term and nothing here is a finding.

## Log

- Candidate table: `research/papers/idea-candidates-2026-12-08d.md` (C3).
