# Lessons

A dated log of what was tried, what happened and what it means. Every
exploration adds an entry, including failures. Newest first.

This log is for research and data findings. Lessons about the agent
pipeline, GitHub and GCP live in `harness/LESSONS.md`.

Format:

```
## YYYY-MM-DD: short title (idea NNNN, issue #N)
- Tried: what was done, on which data and half.
- Result: what came out, with the key number.
- Why: the best explanation.
- Implication: what changes because of it.
```

## 2026-12-20: When the money lands: the gate read every commitment as class O, so no state was kept (idea 0049, issue #1046)
- Tried: campaign 0047 built a town-month panel of commitments by procurement
  mode and Pix payments, and ran a gate on the exploration half
  (`research/explore-runs/0049/50521445343.md`).
- Result: the gate was killed by three rules. States kept 0 (bar 4), towns
  with a Pix month 0 (bar 600), MDE 99 (the placeholder for a fit that could
  not be made; bar 0.08). In all 9 states the share of value by class was
  W 0, C 0, O 1.
- Why: probably the label map did not match the labels in the data. This is
  a guess; no record shows it.
- Implication: the idea is recommended `parked`. Profile the raw labels
  against the class map before any further run. Nothing here is a finding.

## 2026-12-19: Did language models write the 2024 mayoral platforms: alpha is 0.006, far below the bar of 0.1 (idea 0050, issue #1055)
- Tried: campaign 0048 ran a gate (`research/explore-runs/0050/50516518214.md`)
  and a main run (`research/explore-runs/0050/50519013484.md`) on the
  exploration half: the mixture share of model-written text in the platforms
  of 2016, 2020 and 2024, against a model-written reference of 240 documents.
- Result: the gate survived (placebo alpha 0.004, recall 1.000, largest
  known-mixture error 0.022). The main run gave a 2024 alpha of 0.006 (95%
  interval 0.005 to 0.007), below the bar of 0.1, so k1 killed it. Levelling
  and votes read "untested".
- Why: either few candidates handed their platforms to a model in 2024, or
  they used models whose words differ from the Claude reference, which would
  make the share a lower bound. The gate cannot tell these apart.
- Implication: the idea is recommended `dead`. Nothing here is a finding.

## 2026-12-19: Do deputies who lost re-election stop paying their base towns in the year after the vote: b is -0.0303, the interval excludes the band (idea 0047, issue #1032)
- Tried: campaign 0046 ran a gate (`research/explore-runs/0047/50476263114.md`)
  and a main run (`research/explore-runs/0047/50509015815.md`) on the
  exploration half: whether a deputy who lost at t1 was less likely to pay a
  base town in t0 + 5 than one who won, t0 = 2014 and 2018; 736 deputy-terms
  (273 lost), 2770 towns.
- Result: the gate survived (placebo MDE 0.031 against the bar 0.0339; no
  validity fail). The main run survived: b -0.0303, 95% interval -0.0531 to
  -0.00748, p 0.00923, MDE 0.0326 against 0.0424; the interval is not inside
  the band. The 2014-only line is +0.00727 (p 0.619); the Pix line (2018) is
  -0.0681.
- Why: the drop comes from the 2018 term. A re-elected deputy with no base
  town at t1 is read as lost, which pulls b toward zero. Lost pull in the
  ministries after the vote competes with the towns chosen when writing.
- Implication: the idea is recommended `promising`, as a line for a
  confirmation-half registration. Nothing here is a finding: the reported
  lines are not tested.

## 2026-12-18: Do allied towns get more of the deputy's Pix before the mayor's re-run: the late-window jump is 0.386 log points, above the smallest effect worth knowing (idea 0043, issue #1011)
- Tried: campaign 0045 ran a gate (`research/explore-runs/0043/48078892555.md`)
  and a main run (`research/explore-runs/0043/48094828505.md`) on the
  exploration half: whether towns whose mayoralty the deputy's party narrowly
  won in 2020 got more of that deputy's Pix in January 2023 to September 2024,
  cycle B; 3971 rows, 806 races, 438 deputies.
- Result: the gate survived (467 rows with late Pix against the floor of 150;
  omnibus p 0.856; MDE 0.144 against the bar 0.178). The main run survived: b
  0.386 (SE 0.0678), 95% interval 0.253 to 0.519, randomisation p 0.0005,
  realised MDE 0.19 against 0.223. Most of the jump is in 2023 (0.347), not in
  January-September 2024 (0.0823); the jump of 2021-2022 is 0.226.
- Why: part of it may be carry-over of the 2021-2022 premium (late minus early
  0.159, p 0.014). The outcome is mostly zeros (0.882 of rows have no late
  Pix), so much of the jump is whether a town gets any Pix.
- Implication: the idea is recommended `promising`, as a line for a
  confirmation-half registration, with campaigns 0037, 0042 and 0045 listed as
  tried. The idea is post hoc and five rules were set after seeing, so nothing
  here is a finding.

## 2026-12-08: Do towns rebuild after extreme rain: the shock-year term is about -0.02 log points, inside the 10% band (idea 0046, issue #992)
- Tried: campaign 0044 ran a gate (`research/explore-runs/0046/48053554656.md`)
  and a main run (`research/explore-runs/0046/48074363475.md`) on the
  exploration half: whether a month of extreme rain raises a town's spending
  on public safety, urban works, housing, sanitation and transport in the
  same year, 2019-2024; 16649 rows, 2301 with a shock, 2781 towns.
- Result: the gate survived (placebo b 0.0003, p 0.9871; MDE 0.06684 against
  the bar 0.0762). The main run was killed by the against-the-idea rule: b
  was -0.0225 (town SE 0.0164, p 0.171), 95% interval -0.0546 to 0.00966,
  inside -0.0953 to 0.0953. The realised MDE was 0.0459.
- Why: the run was well powered for 10%, so the data rule out a response that
  size. A month above the 99th percentile is not always a disaster, which
  biases b toward zero.
- Implication: the idea is recommended `dead`. Nothing here is a finding.
  The null is for the satellite shock, not for declared disasters. The
  reported lines (for example ln total spending, p 0.0292) are forking
  paths, not evidence.

## 2026-12-08: Does the weather vote: a shock year moves the mayor's party by about -0.6 points, with a tight interval around zero (idea 0045, issue #991)
- Tried: campaign 0043 ran a gate (`research/explore-runs/0045/48045835354.md`)
  and a main run (`research/explore-runs/0045/48057534355.md`) on the
  exploration half: whether a month of extreme rain or a severe drought from
  October of the year before to September of the election year changes the
  chance that the mayor's party wins again; 13336 rows, 3327 with a shock,
  2780 towns.
- Result: the gate survived (placebo b -0.0062, p 0.589; MDE 0.0322 against
  the bar 0.04). The main run was killed by the against-the-idea rule: the
  effect was -0.58 points (SE 1.17, p 0.6186), 95% interval -2.88 to 1.71, so
  the larger end (0.0288) is below 0.05. The realised MDE was 3.28 points.
- Why: the run was well powered for 5 points, so the data rule out an effect
  that size. CHIRPS is coarse and a month above the 99th percentile is not
  always a disaster, which dilutes the estimate toward zero.
- Implication: the idea is recommended `dead`. Nothing here is a finding. The
  split by whether the mayor could run again (p 6.77e-06) is a forking path
  and is reported only.

## 2026-12-08: Allied Pix before the deputy runs: the election-year jump is negative, not positive, on the exploration half (idea 0044, issue #983)
- Tried: campaign 0042 ran a gate (`research/explore-runs/0044/48036879711.md`)
  and a main run (`research/explore-runs/0044/48049798562.md`) on the
  exploration half, cycles B and C, h = 7.5%: whether allied towns' Pix in
  January-September of the deputy's election year is above their Pix in the
  year before; 8371 rows in 1429 races. Post hoc.
- Result: the gate survived (cycle B timing placebo -0.052, p 0.198; MDE
  0.109 against 0.178; omnibus p 0.956). The main run was killed by the
  against-the-idea rule: the jump was -0.121 (SE 0.0383, 95% interval -0.196
  to -0.0457), so the upper bound is below 0.223. The realised MDE was 0.107.
  Most rows have no Pix in either window (share 0.927 in B, 0.902 in C).
- Why: the outcome is mostly zeros and the earlier month-by-month records of
  campaign 0013 already read these rows. A negative jump fits money that is
  not bunched in the election year; the record does not say why.
- Implication: the idea is recommended `dead`. Nothing here is a finding; the
  numbers go to the confirmation list only (post hoc).

## 2026-12-08: Does Pix money buy the works it declares: a large estimate, but the main run was killed on power and cannot count as a test (idea 0041, issue #964)
- Tried: campaign 0041 ran a gate (`research/explore-runs/0041/48002623822.md`)
  and a main run (`research/explore-runs/0041/48014369348.md`) on the
  exploration half: whether a real of Pix declared in accepted plans for
  works, events or farm machinery raises the town's spending on those official
  functions in the plan year and the next, against the town's own marginal
  share (0.17); 41634 town-class-years in 2781 towns.
- Result: the gate survived (2601 towns with a visible plan, MDE 0.1645
  against 0.2). The main run was killed by the power rule: the realised MDE
  was 0.3936, above 0.25. The estimate was 1.348 reais per real (95% interval
  1.073 to 1.623), the lead was 0.2004 (p 0.00193, below the 0.25 bar) and the
  flypaper slope on total spending was 3.644.
- Why: the SE on the real outcome was 2.386 times the gate's stand-in, so the
  stand-in understated it. A slope that large on total spending suggests the
  timing of Pix follows the towns' own plans.
- Implication: the idea is recommended `parked`: inconclusive, not against
  it. Nothing here is a finding. A stand-in SE from lagged spending can be too
  small by more than twice.

## 2026-12-08: Money for mayors who can run: no sign deputies tilt election-year payments toward eligible mayors, a precise null on the exploration half (idea 0042, issue #950)
- Tried: campaign 0040 ran a gate (`research/explore-runs/0042/47992443349.md`)
  and a main run (`research/explore-runs/0042/48011014992.md`) on the
  exploration half: whether a deputy is more likely to pay a base town in the
  municipal election year (2020, 2024) when the mayor is eligible for
  re-election, against the same pair in other years of the term and the same
  deputy's other base towns; 68778 pair-years.
- Result: the gate survived (11652 treated pair-years in 2686 towns, MDE share
  0.131 against 0.2). The main run was killed by the precise-null rule: the D
  term was -0.0103 (-0.0526 of the base rate, 95% interval -0.132 to 0.0265),
  so the upper bound was below 0.25. The realised MDE share was 0.113 and the
  placebo term was -0.0313 of the base rate (no fail).
- Why: eligibility did not move the deputy's fixed yearly quota toward
  first-term mayors in election years. Reported-only terms (2024 alone, Pix,
  general-election years) are not tests.
- Implication: the idea is recommended `dead`. Nothing here is a finding.

## 2026-12-08: Claiming the secret budget: no sign deputies name base towns more when RP9 reaches the town hall, a null just short of well powered (idea 0040, issue #937)
- Tried: campaign 0039 ran a gate (`research/explore-runs/0040/47981207586.md`)
  and a main run (`research/explore-runs/0040/47989412184.md`) on the
  exploration half: whether a deputy's speeches name a base town more in a
  year when the town government is paid rapporteur (RP9) money, against the
  same deputy's other base towns and the same pair in other years; 35357
  pair-years.
- Result: the gate survived (MDE share 0.2004 against 0.25; 9722 RP9
  pair-years in 1967 towns). The main run was killed twice: the RP9 term was
  -0.0823 of the base rate (95% interval -0.264 to 0.0992), so the upper
  bound was below 0.25 (k2), and the realised MDE share was 0.259, just above
  0.25 (k1). The lead term (-0.00233) was not larger than the RP9 term
  (-0.00212).
- Why: money reaching the town hall did not raise how often deputies name the
  town. The treatment is the town's, shared by about three base deputies, so
  a claim by one sponsor is diluted; the gate's MDE (0.2004) was optimistic
  against the realised one (0.259).
- Implication: the idea is recommended `dead`. Nothing here is a finding.

## 2026-12-08: Disasters in the base: deputies do not name base towns more after extreme rain, a precise null on the exploration half (idea 0035, issue #909)
- Tried: campaign 0036 ran a gate (`research/explore-runs/0035/47956958485.md`)
  and a main run (`research/explore-runs/0035/47986457836.md`) on the
  exploration half: whether a federal deputy's speeches name a base town more
  in a year with extreme rain there, against the same deputy's unshocked base
  towns, with money and votes as secondary outcomes; 82128 pair-years.
- Result: the gate survived (MDE share 0.1689 against 0.25). The main run was
  killed by its precise-null rule: the effect on attention was -0.04668 of the
  base rate (95% interval -0.1974 to 0.104), p 0.5438, MDE share 0.2153.
  Money (b 0.006404, SE 0.005288) and votes (0.1158 pp, SE 0.1952 pp) were
  not significant.
- Why: a shock year does not change how often a deputy names the town; the
  design was powered to see a quarter of the base rate.
- Implication: the idea is recommended `dead`. Nothing here is a finding.

## 2026-12-08: Credit claiming on the floor: a small positive payment term, killed on power (idea 0039, issue #924)
- Tried: campaign 0038 ran a gate (`research/explore-runs/0039/47962844695.md`)
  and a main run (`research/explore-runs/0039/47971748030.md`) on the
  exploration half: whether a deputy's speeches name a base town more in the
  years its amendment money is paid there, 54469 deputy-town-years.
- Result: the gate survived (MDE share 0.1968 against 0.25; link minimums
  0.8686 and 0.9114). The main run was killed by its power rule: the realised
  MDE share was 0.276. The payment term was 0.243 of the base rate (95%
  interval 0.0497 to 0.436), the lead share 0.0769, and `pay_minus_lead`
  0.00538.
- Why: the gate used the idea's fallback base rate 0.0452; the main run's own
  base rate was 0.0324, so the same standard error is a larger share of it.
  The records do not say more.
- Implication: the idea is recommended `parked`: the data were less powered
  than the gate showed, though the interval excludes zero. Nothing here is a
  finding.

## 2026-12-08: Pix minus tied transfers in close races: a consistent tilt on the exploration half, post hoc (idea 0038, issue #911)
- Tried: campaign 0037 ran a gate (`research/explore-runs/0038/47944482031.md`)
  and a main run (`research/explore-runs/0038/47959494013.md`) on the
  exploration half, cycles B and C: the jump at the cutoff of ln(1 + Pix per
  inhabitant) minus ln(1 + tied per inhabitant), h = 7.5%, 8371 rows in 1429
  races.
- Result: no kill rule was met. The gate was valid and powered (omnibus p 0.956,
  pre-window jump 0.0125, MDE 0.13 against 0.223). The main run gave 0.254
  (95% interval 0.163 to 0.345, randomisation p 0.0005), reading "consistent".
  The tied term alone is 0.0156 (p 0.561); the outcome is mostly zeros.
- Why: the contrast is mostly the Pix term, and most of it moves with whether a
  town gets any Pix at all (extensive margin 0.0675).
- Implication: the idea is recommended `promising`, for the confirmation list
  only: it is post hoc and four rules were set after seeing, so nothing here is
  a finding.

## 2026-12-07: The ban on paid shows in seven new states: the gate was underpowered (idea 0034, issue #867)
- Tried: campaign 0034 ran a gate (`research/explore-runs/0034/47910587974.md`)
  on the exploration half of MG, SP, RS, CE, PB and RJ (PE and SC had no rows
  in the panel): coverage, power from odd years only, the measure check on
  Paraná and date alignment. No election-year month was compared.
- Result: step s4 was killed by k2. The municipal minimum detectable effect was
  0.1314 of the baseline (3127 town-windows, baseline 2.561 payments, sd 7.76)
  against the limit of 0.1. Coverage (3127), the Paraná ratio (1.027) and the
  dating share (79.2%) passed.
- Why: the idea forecast about 3,714 town-windows and 0.063 assuming Paraná's
  spread; the real per-town spread was larger. Nothing here is a finding.
- Implication: the idea is recommended `parked`, not `dead`: it was never
  tested. Reopening needs about 5,400 covered municipal town-windows. The
  campaign lost 23.1 hours to a repair task the planner could not plan (note
  N029).

## 2026-12-07: Do towns adopt disaster-prevention tools after extreme rain? A precise null on the exploration half (idea 0036, issue #868)
- Tried: campaign 0035 ran a gate (`research/explore-runs/0036/47772199383.md`)
  and a main run (`research/explore-runs/0036/47779462578.md`) on the
  exploration half: whether a town with a month of extreme rain between two
  MUNIC editions reports a disaster-risk instrument it did not report before
  (`any_new`), in three edition pairs.
- Result: the gate passed (MDE 4.257 pp against 5 pp, coverage 0.978). The main
  run found 0.6358 pp (SE 1.355, 95% interval [-2.02, 3.291] pp, p 0.6389), so
  the upper bound is below 5 pp and step s4 was killed. The town fixed-effect
  version gave 2.83 pp (p 0.09267), reported only.
- Why: a small or zero response is the plain reading. Exposure is not random,
  and every rule was set after seeing a related outcome, so nothing here is a
  finding.
- Implication: the idea is recommended `dead`, and it may never be registered
  for confirmation. The campaign lost 12.7 hours to a block on referee R4
  that the campaign file had not allowed (note N026).

## 2026-12-06: Did RP9 money end the incumbency curse? Both designs powered, both read "against" (idea 0033, issue #859)
- Tried: campaign 0033 ran a gate (`research/explore-runs/0033/47677963031.md`)
  and a main run (`research/explore-runs/0033/47683730229.md`) on the
  exploration half: the 2020 cohort's incumbency jump against the RP9 money
  paid to the town hall before the election (close races, R2) and against RP9
  paid in 2020-2024 (national, R1).
- Result: both designs were powered (CV 5.587 and 1.667). R2 b 0.0392 (SE
  0.0221, 95% interval [-0.00412, 0.0826], RI p 0.337); R1 b 0.00117 (SE
  0.0128, interval [-0.0239, 0.0262], p 0.927). Both upper bounds are below the
  effect worth knowing (0.402 and 0.12), so the declared reading is "against"
  for both. The 2008 lead did not fail (p 0.654).
- Why: a small effect is the plain reading, but the exposures miss about 78% of
  RP9 paid (not paid to town governments), and Z_pre is not random.
- Implication: nothing here is a finding. The idea is recommended `dead` for
  RP9 paid to town halls; money paid elsewhere was never measured.

## 2026-12-06: Does the money explain the reversal? Budget-size exposure has a real but flat first stage, and the gate is killed on power (idea 0031, issue #847)
- Tried: campaign 0032 ran a gate on the exploration half
  (`research/explore-runs/0031/47649816528.md`): coverage of the exposure E
  (minus the log of mean spending 2005-2007), a first stage of amendment money
  over the term's budget on E, and power from a noise stand-in. No re-election
  outcome was read. The idea is post hoc.
- Result: coverage 0.997 and F 60.5 passed, with first-stage b 0.208 (SE
  0.0268). The national minimum detectable effect, 0.0297, was above the effect
  worth knowing, 0.015 (shortfall 0.0147), so the step was killed on power. The
  close-race and triple designs fell short by 0.0709 and 0.0718.
- Why: the idea's pre-check said the national design needs a much larger
  slope; the slope is 0.208. A strong F says the slope is certain, not large.
  Money weight rises with small budgets, but not steeply enough.
- Implication: idea 0031 is recommended `dead`. Bound the first-stage slope
  from an earlier record before filing a design whose power bar scales with it
  (note N025). Nothing here is a finding.

## 2026-12-06: Brokers on the ballot, without towns served from next door: both plan steps killed on power, both forks survive (idea 0026, issue #785)
- Tried: campaign 0027 ran a gate (`research/explore-runs/0026/47395777638.md`)
  and a main run (`research/explore-runs/0026/47411876177.md`) on the
  exploration half, after dropping towns that border a town with an earlier
  SAMU unit, then two forks: a gate placebo without the treated trend
  (`research/explore-runs/0026/47404692973.md`) and a main run with power read
  from the health-claim count (`research/explore-runs/0026/47545792756.md`).
- Result: 309 treated towns kept (limit 300). The gate was killed on power:
  minimum detectable effect 0.4494 of the baseline share 0.01528 (limit
  0.25). The main run was killed on power too: 0.2565. Fork f1 gave 0.2414 and
  survived; fork f2 gave 0.1677 and survived. The main estimate on `diff` is
  near zero in both main runs (b -0.0001419, p 0.9193; b 0.0005038, p
  0.5944).
- Why: the drop leaves few treated towns and a baseline near one health claim
  per town and cycle, so the share has little power. The two main records also
  differ in sample (595 and 1192 towns) for a reason neither record states.
- Implication: nothing here is a finding. The report
  (`research/campaigns/0027-brokers-neighbours/report.md`) recommends
  `promising` only because the forks survived; the idea as first written met
  its kill criterion.

## 2026-12-05: Shows in January-April: the excess is there, but a placebo year shows it too (idea 0027, issue #792)
- Tried: campaign 0028 ran a gate (`research/explore-runs/0027/47401418880.md`),
  a main run (`research/explore-runs/0027/47410230417.md`) and one fork, a
  placebo in the general-election years 2018 and 2022
  (`research/explore-runs/0027/47418374413.md`), on the exploration half of
  Paraná's show payments.
- Result: the gate and main run passed their rules; `early` (January-April)
  b 0.183, se 0.06541, p 0.005147. `carn` (February-March) b -0.238, so the
  excess sits in January (b 0.4077) and April (b 0.2155), not in Carnival,
  and is as large under term-limited mayors (difference b 0.02765). The
  placebo gives `early` b 0.1828, p 0.02363 where both readings predicted
  none, and was killed on power (0.25371517673231514 against 0.25).
- Why: not known. A rise that also appears in years with no municipal vote
  may be a calendar or budget pattern, not an electoral one.
- Implication: nothing here is a finding. The report
  (`research/campaigns/0028-show-early-rise/report.md`) recommends `parked`,
  with no registration.

## 2026-12-04: Smoke and green platforms: the gate has races and smoke contrast but not the power (idea 0023, issue #773)
- Tried: campaign 0024 ran a gate (`research/explore-runs/0023/47383172440.md`)
  on the exploration half for 2024 mayoral races, counting races with one
  green-platform candidacy, the 2024 minus 2020 smoke gap and power from 2020
  races. No 2024 vote was read.
- Result: 689 one-green races (k1 not met), a top-minus-bottom tercile gap of
  0.2200 AOD (k2 not met), and a minimum detectable effect of 7.062 pp against
  a limit of 3 pp (k3 met, step killed). No fork was declared.
- Why: the green candidate's lead has a spread of 27.135 pp in 2020 and only
  about 220 to 240 one-green races sit in each outer tercile. Even all 2,139
  races would give about 4.0 pp.
- Implication: nothing here is a finding. The report
  (`research/campaigns/0024-smoke-green-platforms/report.md`) recommends
  `dead`, with no registration.

## 2026-12-04: Landowners in office: the gate and main run survive, but the year before the election already jumps (idea 0017, issue #731)
- Tried: campaign 0019 ran a gate
  (`research/explore-runs/0017/47309255719.md`) and a main run
  (`research/explore-runs/0017/47314039292.md`) on the exploration half for
  close mayoral races of 2012, 2016 and 2020 with one rural-landholding
  finalist. Three forks followed: h = 0.10
  (`research/explore-runs/0017/47318793209.md`), the CMS measure
  (`research/explore-runs/0017/47336808265.md`) and log ITR per inhabitant
  (`research/explore-runs/0017/47325630668.md`).
- Result: 1933 races inside the bandwidth, omnibus p 0.156, minimum
  detectable effect 0.11 log points; no kill rule was met in any run. The
  placebo jump in log ITR per hectare of year e-1 is 0.233 (randomisation p
  0.064). The main estimate is H1 b 0.066 (RI p 0.191), against a predicted
  negative sign. All three forks survived as forks (3 tried at s2).
- Why: the design has the races and the power, but towns where the landholder
  narrowly won already differ in the year before the election, so the
  estimate is hard to read.
- Implication: nothing here is a finding. The report
  (`research/campaigns/0019-landowner-mayors/report.md`) recommends
  `promising`, with the placebo jump as the open question and no registration
  yet.

## 2026-12-04: Pentecostal mayors and culture: the gate lacks the power to test the idea (idea 0025, issue #740)
- Tried: campaign 0026 ran a gate
  (`research/explore-runs/0025/47315732714.md`) on the exploration half for
  close mayoral races with one PRB/Republicanos or PSC finalist, with the
  culture share of spending before the election standing in for the term
  outcome. No spending of a term was read. One fork followed
  (`research/explore-runs/0025/47323875245.md`): the change in the culture
  share inside the pre-period as the stand-in.
- Result: 456 races inside the bandwidth (841 in total). Validity omnibus p
  0.251 and placebo p 0.229 pass. The minimum detectable effect is 0.565 SD
  against a limit of 0.25 SD, so power fails. In the fork it is 0.721 SD.
  Both runs were killed (k2).
- Why: with 456 races the spread of the culture share is too large for an
  effect of 0.25 SD, and the change form adds noise instead of removing it.
- Implication: nothing here is a finding. The report
  (`research/campaigns/0026-pentecostal-culture/report.md`) recommends
  `dead`: the plan's path and the one fork both failed on power.

## 2026-12-04: Churches and office: neither close-race design passes the gate (idea 0022, issue #733)
- Tried: campaign 0023 ran a gate
  (`research/explore-runs/0022/47310231147.md`) on the exploration half for
  two designs: close mayoral races with one PRB/Republicanos or PSC finalist
  (A) and close council pairs within 0.50% with one religious-titled
  candidate (B). No opening of a year after an election was read. One fork
  followed (`research/explore-runs/0022/47317401432.md`): design B with a
  1.00% window.
- Result: design A has 456 races and a minimum detectable effect of 0.619 of
  the pre-period mean (omnibus p 0.286), so it fails power. Design B has 641
  pairs (455 in 2008-2016), below its count of 1,000, with an effect share of
  0.259. The stock of establishments correlates 0.492 with the evangelical
  share over 2777 towns. In the fork, design B has 901 pairs (626 in
  2008-2016), still below 1,000, with an effect share of 0.215 and a
  placebo p of 0.0195. Both runs were killed (k3, k6).
- Why: the mayoral design has too few races for the spread of openings, and
  the council design is short of pairs even in the wider window.
- Implication: nothing here is a finding. The report
  (`research/campaigns/0023-churches/report.md`) recommends `parked`: no
  design passed, 1 fork tried at s2.

## 2026-12-04: Brokers on the ballot: health-claim candidacies do not fall after a SAMU base (idea 0021, issue #642)
- Tried: campaign 0022 ran a gate
  (`research/explore-runs/0021/47213147293.md`) and a stacked
  difference-in-differences main run
  (`research/explore-runs/0021/47222098152.md`) on the exploration half:
  the share of candidacies whose ballot name claims a health service, after
  the first SAMU unit is based in town, against other-service claims in the
  same town. Two forks followed: POSTO left out of the health count
  (`research/explore-runs/0021/47230836851.md`) and a linear trend for the
  treated towns (`research/explore-runs/0021/47265270333.md`).
- Result: the gate met none of its rules (2304 health candidacies in the
  smallest cycle, 943 towns first treated 2012-2023). Main run: the share of
  health claims rose, b 0.001429 (p 0.02726), and the difference against other
  services is b 0.0006294 (p 0.346); the power share is 0.1205. The POSTO fork
  gives b 0.001571 (p 0.01023, power 0.1323). With the trend, the health
  share is b -0.000244 (p 0.7777, power 0.1695), and the pre-period
  coefficients at e=-12 and e=-8 are negative (p 0.03945 and 0.0311).
- Why: the sign is opposite to the declared prediction, and the treated
  towns were already on a rising path (trend b 0.0006892, p 0.02883), so the
  rise may be a trend and not an effect of the unit.
- Implication: nothing here is a finding. The report
  (`research/campaigns/0022-brokers-on-the-ballot/report.md`) recommends
  `promising`: both forks survived, 2 forks tried at s4.

## 2026-12-04: Shows before the three-month cutoff: the pre-cutoff count rises, the yearly total does not (idea 0019, issue #586)
- Tried: campaign 0020 ran a gate
  (`research/explore-runs/0019/47188786522.md`) and a main run
  (`research/explore-runs/0019/47194444515.md`) on the exploration half:
  Paraná show payments per town and month in 2016 and 2024 against the
  neighbouring years. Three forks followed: ln(1 + reais) power
  (`research/explore-runs/0019/47199828914.md`), dating by the show month
  (`research/explore-runs/0019/47204268555.md`) and a window of the two
  preceding years (`research/explore-runs/0019/47263869145.md`).
- Result: the gate and the main run survived their kill rules (118 towns;
  minimum detectable effect shares 0.1937 and 0.144). Count, main run: pre-cutoff
  b 0.1466, after the cutoff b -0.3481, total b -0.06364 (p 0.07263);
  May-June alone b 0.08536 (p 0.2455). The reais fork was killed on power
  (1.0964 against 0.25) and the show-month fork too (0.2868). The
  preceding-years fork survived (0.2332, total b -0.07328, p 0.3004).
- Why: the rise before the cutoff sits in January-April (b 0.183), not in the
  two months before it, and the total is not higher, so neither declared
  reading fits. The LRF art. 42 rival and the scope of art. 75 stay open.
- Implication: nothing here is a finding. The report
  (`research/campaigns/0020-show-timing/report.md`) recommends `promising`,
  weakly: f3 is 1 of 2 forks tried at s4 and its power is close to the rule.

## 2026-12-03: Same show, different price: Paraná show data fail three gate rules (idea 0015, issue #576)
- Tried: campaign 0018 ran one gate (`research/explore-runs/0015/47175180511.md`)
  on the exploration half: counts and shares only, no fee compared, no model
  fitted. The main run and its follow-up task did not run.
- Result: one-show reais are 69.1% of single-show attempts (rule: at least
  80%). 50 artist keys have 5 one-show commitments in 12 months (rule: at least
  100). Matching to municipalities is 100.0%. The minimum detectable effect is
  3.66 ln points at sigma 1.283, against 0.09531 (ln 1.10).
- Why: there are too few same-artist, same-month comparisons: 3 cells before
  elections have both kinds of buyer, and a cell has 1.044 buyers on average.
- Implication: nothing here is a finding. The report
  (`research/campaigns/0018-same-show-different-price/report.md`) recommends
  `dead`, and notes that a market with more repeat artists would be a new idea.

## 2026-11-30: Why did the incumbency curse reverse in 2020: race type does not explain it, the campaign-fund rival did not run (idea 0012, issue #533)
- Tried: campaign 0017 ran a rivals script (`research/explore-runs/0012/46453391050.md`)
  and one fork with the finalist's own win as the outcome
  (`research/explore-runs/0012/46475091439.md`), on the exploration half,
  h = 0.135. The campaign-fund task and run did not run: two instructions of
  equal rank in the task's issue conflicted.
- Result: H1 was reproduced (difference 6.94e-16). Race type, sitting minus
  open: b -0.0762 (RI p 0.4); in the fork, b 0.00185 (RI p 0.989). The pandemic
  cohort, 2016 minus 2008-2012, b 0.0784 (RI p 0.0925, Holm p 0.185). Like for
  like with Klasnja and Titiunik, incumbent party, triangular 0.135: b -0.163
  against their -0.15.
- Why: the mix of race types hardly moved (open 0.549 to 0.506), so it cannot
  carry the swing. Whether the campaign fund does is untested.
- Implication: nothing here is a finding. The report
  (`research/campaigns/0017-curse-rivals/report.md`) recommends `promising`
  and a short follow-up campaign for the campaign-fund rival.

## 2026-11-30: Did legislators' budget power end the incumbency curse: no kill rule met, and money per head is flat in S (idea 0014, issue #518)
- Tried: campaign 0016 ran a gate (`research/explore-runs/0014/46432676397.md`),
  a main run (`research/explore-runs/0014/46438679466.md`) and one fork of the
  gate with high defined by S / P (`research/explore-runs/0014/46442455893.md`),
  on the exploration half, 2016 and 2020, h = 0.135.
- Result: the gate and the fork passed every rule (join rate 1; balance
  omnibus p 0.725 and 0.549; smallest cell 897 and 892 races). In the main
  run, L1 (high minus low, party wins) was -0.0862 (randomisation p 0.112,
  Holm p 0.336), L2 -0.012 and L3 -0.0119. Money per head (L5) was flat:
  b 0.0417, randomisation p 0.806. The declared reading is undecided.
- Why: S may not measure access to money here, and S may proxy for local
  party organisation. Only two elections, both after 2015.
- Implication: nothing here is a finding. The report
  (`research/campaigns/0016-budget-power-link/report.md`) recommends
  `parked`: no kill criterion was met, but L5 is flat, so L1 cannot be read
  as a link.

## 2026-11-30: What allied towns get: the main run is killed by one empty cell, a fork survives (idea 0013, issue #472)
- Tried: campaign 0015 ran a gate
  (`research/explore-runs/0013/45058610219.md`), a main run
  (`research/explore-runs/0013/45061701322.md`) and one fork of the main run
  (`research/explore-runs/0013/46428349852.md`), on the exploration half, at
  h = 7.5%.
- Result: the gate passed every rule (Pix first stage F 43.4; classifier
  macro-F1 0.802 against a limit of 0.8). The main run was killed because one
  value was not finite: the no_plan Poisson fit in cycle C had 0 rows. The
  fork fitted that line by the linear fit only and passed: Pix minus tied b
  1.04 (se 0.427, Holm p 0.0458); visible minus fungible b -0.805 (se 1.13,
  Holm p 0.474). Only the visible group has a Pix first stage with F of at
  least 10 (41.5).
- Why: a descriptive line with an empty cell stopped a run whose declared
  estimates were finite. The services and fungible groups are thin, so their
  Poisson fits are wide.
- Implication: nothing here is a finding. The report
  (`research/campaigns/0015-amendment-objects/report.md`) recommends
  `promising`: the idea as first written met its kill criterion, and the
  surviving variant is f1.

## 2026-11-23: Did the incumbency curse lift in 2020: the gate, the main run and one fork all survive (idea 0012, issue #455)
- Tried: campaign 0014 ran a gate on the exploration half
  (`research/explore-runs/0012/45246860634.md`), a main run
  (`research/explore-runs/0012/45252259366.md`) and one fork of the gate with a
  uniform kernel at |margin| <= 0.10
  (`research/explore-runs/0012/45261184634.md`). The design was fixed before
  any outcome was read (decision 0017), on data already seen at the gate stage
  of campaign 0012.
- Result: the gate passed every rule (omnibus p 0.252, MDE 0.143, 1378 races in
  the smallest cycle). The main run's H1 difference (2020 minus 2008-2016) is
  0.216 (SE 0.0425, RI p 0.0005). The fork also passed (omnibus p 0.331, MDE
  0.15, 1096 races). No kill rule was met. Two differences between records
  stay unexplained: the uniform 10% window gives omnibus p 0.0185 in decision
  0008's table and 0.331 in the fork.
- Why: the designs are balanced and powered at these windows on the
  exploration half. The pandemic, the change in campaign finance and the end of
  council coalitions could also move the 2020 effect.
- Implication: nothing here is a finding. The report
  (`research/campaigns/0014-incumbency-curse/report.md`) recommends
  `promising`. A fork's result is never a finding, and a registration must list
  every fork tried.

## 2026-11-23: Amendments mechanisms: every step and fork survives, one weak spot (idea 0010, issue #450)
- Tried: campaign 0013 ran three plan steps and one fork of each on the
  exploration half: instrument and sorting
  (`research/explore-runs/0010/45248303745.md`), whose votes move
  (`research/explore-runs/0010/45034178304.md`) and payment timing
  (`research/explore-runs/0010/45036043356.md`); forks f1 controls
  (`research/explore-runs/0010/45038011532.md`), f2 log outcome
  (`research/explore-runs/0010/45040009981.md`) and f3 local quadratic
  (`research/explore-runs/0010/45255609706.md`).
- Result: no kill rule was met. The controlled first stage is b 0.185 with F
  26.4 (2300 races); d_party is 0.0268 (RI p 0.0045); the payment lead ratio
  is 0.0257. Under the quadratic, F falls to 10.3, only just above 10.
- Why: a quadratic costs precision, so the standard error grows (0.0359 to
  0.053) while the point estimate moves little (0.185 to 0.17).
- Implication: the report
  (`research/campaigns/0013-amendments-mechanisms/report.md`) recommends
  `promising`. Each fork is one of 1 tried at its point, and nothing here is a
  finding.

## 2026-11-20: Who gains from emendas Pix: the mayoral gate is killed (idea 0011, issue #438)
- Tried: campaign 0012 built the mayor and amendments panels, then ran a gate
  on the exploration half (`research/explore-runs/0011/44768996266.md`) for
  party incumbency in close mayoral races. The question was formed after
  campaign 0011's exploration-half results.
- Result: no window passes decision 0008's balance rule (0.5% fails on
  `fin_higher_ed`, p 0.019). The smallest cycle had 58 races at the window,
  the H1 MDE was 0.735 (limit 0.10) and the placebo jump was 0.0852. Kill
  rules k1 to k4 were met; steps s7 to s12 were skipped. No fork ran.
- Why: close mayoral races are too few on the exploration half for a
  cycle-by-cycle contrast, and balance fails at the narrowest window.
- Implication: the report (`research/campaigns/0012-who-gains-from-pix/report.md`)
  recommends `dead`. Nothing here is a finding.

## 2026-11-19: Budget amendments, share and log reais per inhabitant: the gate and the main run survive (idea 0010, issue #423)
- Tried: campaign 0011 ran a gate on the exploration half
  (`research/explore-runs/0010/44484340952.md`) and a main run for the
  powered outcome (`research/explore-runs/0010/44538371996.md`). The outcomes
  were chosen after campaign 0010's gate failed.
- Result: window 7.5%, 2300 close races. `share` was not powered (MDE
  statistic 1.04, limit 0.25). `log_pc` was powered and its placebo was flat.
  Its first stage is b 0.192 (SE 0.0362) and its reduced form b 0.0119 (SE
  0.00242). By cycle, the first stage is 0.0273 in A and 0.401 in C. All
  eight kill rules were not met; no fork ran.
- Why: the money measured as log reais per inhabitant has enough power where
  the earlier per-1,000 measure had not. The weak cycle A first stage may
  mean the effect grew over time, or that the pooled number hides noise.
- Implication: nothing here is a finding. The report recommends `promising`.
  See `research/campaigns/0011-amendments-share-of-quota/report.md`.

## 2026-11-18: The amendments gate is killed on power and on the author link (idea 0009, issue #419)
- Tried: campaign 0010 built the amendments panel (run 44393853819) and ran the
  gate on the exploration half (`research/explore-runs/0009/44394848609.md`):
  window, counts, power, two placebos and the author link; no post-election
  outcome was read.
- Result: window 10%, 3017 close races (21641 units, 1746 deputies). The
  first stage's MDE is 0.526 of the pre-election mean (limit 0.25), and 0.758
  at 5%. Placebos 0.21 and 0.0372 pass. The smallest author-link share is
  0.569 (limit 0.9). Two kill rules were met; s3 and s4 never ran.
- Why: amendments per 1,000 inhabitants are noisy against their mean, so
  3017 races are too few. The link failure may be a matching problem, but it
  does not repair power.
- Implication: nothing here is a finding. The report recommends `dead`, with
  `parked` as the alternative. See
  `research/campaigns/0010-amendments-second-attempt/report.md`.

## 2026-11-18: The amendments panel never built, so the idea was not tested (idea 0009, issue #400)
- Tried: campaign 0009 acquired TSE general-election and CGU amendment data
  (`data/manifests/acquire/tse_general.json`,
  `data/manifests/acquire/cgu_amendments.json`), then built the amendments
  panel (s5), on the plan of a power gate and a main run on the exploration
  half.
- Result: s5 ended in failure in 4 runs (43971218125, 43971365101,
  43971509559, 44062022559) and its repair #410 gave no pull request. Steps
  s7 to s9 never ran. There is no explore-run record for 0009 and no kill rule
  was applied.
- Why: the log of run 44062022559 was not available, so the cause is not
  recorded. Owner fix bd336f0 (PR #411) may or may not have been in that run.
- Implication: nothing here is a finding. The report recommends `parked` and
  a follow-up campaign on the current main. See
  `research/campaigns/0009-amendments-ballot-box/report.md`.

## 2026-11-14: The yes/no gold first stage clears its test, and politics shows nothing after correction (idea 0008, issue #377)
- Tried: a first stage of garimpo area share on D x ln real gold price (t-1),
  D = 1 if the Survey records gold, 1990-2024, then eight politics reduced
  forms on elections, on the exploration half (2,783 municipalities)
  (`research/explore-runs/0008/43493015138.md`,
  `research/explore-runs/0008/43605456014.md`).
- Result: first stage beta 0.0001346, clustered F 12.28, RI p 0.000999, lead
  ratio 0.2337; F is 5.125 leaving out PA and 1.319 on 1990-2012. Politics:
  no q below 0.17; smallest RI p `homicide_rate` 0.02198 (q 0.1758), with a
  negative sign. `mining_money_share` was not estimated (too few receipts).
- Why: the first stage is carried by the later years and by a few states. The
  measure was chosen after campaign 0007's results, so it is a forking path.
- Implication: nothing here is a finding. The report recommends `parked` and no
  registered design. See
  `research/campaigns/0008-gold-ballot-yes-no/report.md`.

## 2026-11-13: Gold exposure times the gold price gives a weak first stage on garimpo (idea 0007, issue #336)
- Tried: a first stage of garimpo area share on gold exposure x ln real gold
  price (t-1), 1990-2024, on the exploration half (2,783 municipalities),
  after a feasibility run that counted exposure
  (`research/explore-runs/0007/43181711849.md`,
  `research/explore-runs/0007/43438404852.md`).
- Result: beta 0.00439, clustered SE 0.002812, F 2.436, below the 10 the idea
  required; randomisation-inference p 0.000999; lead ratio 0.04995. Feasibility
  passed: 231 exposed municipalities in 6 states, top-state share 0.2121.
- Why: the clustered errors are large against a common price shock. The
  binary exposure gives F 12.28, but it was not the pre-stated one, so it is a
  forking path.
- Implication: the campaign stopped at its kill rule and the politics step
  never ran. Nothing here is a finding. See
  `research/campaigns/0007-gold-and-the-ballot/report.md`.

## 2026-11-11: The 2,216 pairs missing from campaign 0006's primary were never lost; the runs count different things (idea 0006)
- Tried: reading `explore/0006_feasibility.py` and `explore/0006_effects.py`
  to explain why the feasibility run (42935501189) reports 23,132 close pairs
  at 0.50% and the effects run (42939196149) reports 20,916 for the 0.50%
  primary. No data was read and nothing new was computed. Every count below
  comes from those two run records or the `place_outcomes` build manifest.
- Result: both scripts build the same pair table, because the effects script
  loads the feasibility script's functions. The 23,132 is the number of rows
  in that table (`counts.pairs_050`). The 20,916 is the regression's
  `n_pairs`: pairs that reach at least one polling place in its sample. A pair
  reaches every polling place of its municipality and election, so it drops
  only when none of those places passes all five filters:
  1. the place has council votes (round 1, main election) in `section_votes`;
  2. it is matched to an INEP school at high or medium confidence;
  3. that school is municipal (`rede` 3);
  4. `school_n_fac` is not null at E;
  5. `school_n_fac` is not null at E+4.
  Not a cause: the 2020 window (`place_outcomes_E2020_y2024` exists and was
  read), the exploration half (both scripts restrict it the same way), and
  alignment (10,072 + 10,820 + 24 = 20,916).
  What the records settle: filter 1 drops at most 38 pairs, because the same
  run's native-loss sample reaches 23,094. The other 2,178 or more fail
  filters 2-5, and the records cannot split them. Other samples in the run
  reach other counts: state schools 19,458; built-up 23,085; native loss
  23,094; night lights 12,450 of the 12,462 pairs of 2016 and 2020.
- Why: `n_pairs` means "pairs touching this sample", not "pairs in the
  design". It also counts pairs that do not move the slope: pairs whose
  candidates got no votes at any sample place (D = 0), and pairs in a
  municipality with only one sample place, where the fixed effect absorbs D.
- Implication: the gap cannot bias the null through filters 1-4. They are
  fixed before the election, and the randomisation re-draws winners only
  within pairs, so a drop there cannot depend on who won. They change whom
  the estimate speaks for (municipalities with a usable municipal-school
  polling place), not the comparison. Filter 5 comes after the election. If
  a narrow win changed whether a school still reports all nine facilities at
  E+4 (by closing, merging or missing answers), the sample would be selected
  on the outcome. That channel works on places in kept pairs too, not just
  on the 2,216. School places with a null count rise from E to E+4 in every
  election (exploration half, all networks, all municipalities: 647 to 801
  in 2008, 758 to 1,105 in 2012, 974 to 1,732 in 2016, 1,332 to 1,957 in
  2020). Nobody has tested whether that missingness depends on D. Splitting
  the 2,216 by filter, and an attrition check (D on "count missing at E+4"),
  each need a new count-only explore run; neither ran. From now on, a script
  reports pairs at each filter step, and a regression's `n_pairs` is compared
  only with the pairs that could enter that sample.

## 2026-11-11: Narrow council wins do not move municipal-school facilities at E+4 on the exploration half (idea 0006, issue #294)
- Tried: campaign 0006 ran `explore/0006_feasibility.py` (run 42935501189,
  `research/explore-runs/0006/42935501189.md`) and `explore/0006_effects.py`
  (run 42939196149, `research/explore-runs/0006/42939196149.md`) on the
  exploration half: feasibility on pre-election years, then the change in
  school facilities from E to E+4 at 0.25%, 0.50% and 1.00% windows.
- Result: no kill rule was met. Feasibility: 23,132 pairs at 0.50%, balance
  p 0.315, placebo p 0.441, MDE 0.00659 SD. Effects: the 0.50% slope is
  -0.022 (SE 0.0389, RI p 0.568); state schools 0.0522 (p 0.529); secondaries
  all BH p 0.36 or above; aligned minus unaligned 0.101 (p 0.192).
- Why: the best reading is that there is no detectable shift in this outcome
  in the exploration half; this is not a finding.
- Implication: a precise null on the exploration half. Whether to park,
  reject or register idea 0006 is for Gabriel (see the campaign report).

## 2026-11-10: Enforcement near strongholds cannot be detected at 0.25%: MDE is 0.77 of baseline (idea 0005, issue #271)
- Tried: campaign 0004 ran `explore/0005_enforcement_power.py` on the
  exploration half, pre-election years only, run 42796832006
  (`research/explore-runs/0005/42796832006.md`): location coverage, counts of
  located actions near close-pair strongholds, power at 0.25% and 0.50%, and
  a 0.50% placebo.
- Result: kill rule k3 was met. The MDE is 0.77 of the baseline mean at 0.25%
  and 0.67 at 0.50%, against a bar of 0.25. The other rules were not met:
  3 of 4 elections have at least half located (2008 is 0.339), 20,296 located
  actions in exposed cells, placebo p 0.124.
- Why: enforcement counts per 1 km cell are sparse and noisy, so the
  re-flip SD of the slope is large relative to the baseline mean.
- Implication: the campaign stopped before any post-election year was read, so
  there is no estimate. Idea 0005 needs a different outcome or unit before it
  can be powered; Gabriel decides its status.

## 2026-11-09: The one-incumbent fallback has 813 close pairs at 0.25% (idea 0001, issue #262)
- Tried: campaign 0003 ran `explore/0001_one_incumbent_pairs.py` on the
  exploration half at the 0.25% window, run 42681937536
  (`research/explore-runs/0001/42681937536.md`): close pairs by incumbency,
  by election and pooled 2008-2020. Counts only; the registered code was not
  imported.
- Result: 813 pooled pairs have exactly one incumbent (433 plus, 380 minus)
  out of 2,328 pairs, equal to decision 0008's 2,328. Kill rule k1 (below 200)
  was not met. By election the counts are 184, 180, 218 and 231.
- Why: the count fell with the window about as the pair count did, so the
  projection of roughly 800 held.
- Implication: the incumbency-adjusted fallback is not thin at the registered
  window, pooled. Each election carries only 180 to 231 such pairs. No
  estimate was produced.

## 2026-11-08: The registered analysis new paths pass all seven structural checks (idea 0001, issue #254)
- Tried: campaign 0002 ran `explore/0001_registered_paths_check.py` on the
  exploration half at the 0.50% window, run 42514591508
  (`research/explore-runs/0001/42514591508.md`): seven checks of the
  incumbency-adjusted estimates, the direct placebo, the alignment split and
  the balance table. Counts and pass or fail only.
- Result: all seven pass, and no kill rule was met. Pooled 2008-2020, 1,294
  close pairs have exactly one incumbent (690 plus, 604 minus), against
  k8's threshold of 200.
- Why: the frozen code satisfies the identities the checks test, and each
  election has pairs with exactly one incumbent.
- Implication: one item before registration can be ticked, with the caveat
  that 0.50% is not the registered window. The count at 0.25% is not known and
  may be lower; no estimate was produced.

## 2026-11-08: The smoke-test campaign reproduced the known power check (idea 0003, issue #245)
- Tried: campaign 0001 re-ran `explore/0003_mayor_power.py` on the
  exploration half, run 42494552921
  (`research/explore-runs/0003/42494552921.md`), and compared it with the
  first run, 42367009833 (`research/explore-runs/0003/42367009833.md`).
- Result: the same numbers. 45, 80 and 157 races at 0.5%, 1% and 2%; power
  4.4%, 5.2% and 7.2% at 8% of baseline. Kill rule k1 (power below 0.8 at 1%)
  was met, as expected.
- Why: the script has a fixed seed and the inputs did not change.
- Implication: the single-step path of the campaign machinery gave the
  expected record and verdict. Idea 0003 stays dead; nothing new was learned
  about close mayoral races.

## 2026-11-08: The registered analysis reproduces the explore code at 0.50% (idea 0001, issue #241)
- Tried: `explore/0001_registered_check.py` on the exploration half at the
  0.50% window, run 42476480500
  (`research/explore-runs/0001/42476480500.md`), on main after PR #236:
  idea 0001's registered analysis (`src/terrain/registered/r0001/`) run
  with the real treatment, 2,000 re-flips and seed 20261106, its numbers
  compared with run 42298466207 (the eleven estimates, dropped cells, type
  counts) and run 41839642406 (kill criterion 1's counts). Only the
  comparison is reported.
- Result: reproduced. 875 numbers compared (821 and 54), 0 differ; the
  largest relative difference is 1.44e-14, within the rule (whole numbers,
  text, RI p-values and p1 equal; others within a relative 1e-9).
- Why: the registered core is a verbatim copy of the explore functions, so
  only the order of floating-point sums can differ.
- Implication: the code path of the registered analysis gives the numbers
  of the explore runs it was frozen from, on the exploration half at 0.50%
  only. The new paths (direct_adj, ring2_adj, ring5_adj, direct_pre,
  direct_pre_adj, align and balance) were computed but not compared, as no
  earlier run has them, so this run does not check them. Nothing ran at the
  registered 0.25% window.

## 2026-11-07: Alignment with the mayor splits close pairs evenly, but the moderation test has power near 0.34 (idea 0004, issue #223)
- Tried: `explore/0004_alignment_counts.py` on the exploration half, run
  42384829937 (`research/explore-runs/0004/42384829937.md`): close council
  pairs at 0.25% typed by whether their party was in the elected mayor's
  coalition the same election (2024 federations count); no lineage table,
  no outcome data. A first run (42384059012) had the same counts but an
  inverted verdict; it was fixed (#229, #231) and re-run, not edited.
- Result: 1,414 aligned, 1,446 unaligned, 4 mixed, 5 left out (2008),
  pooled 2008-2024; 1,100 and 1,219 in 2008-2020. Drafted kill criterion 1
  (fewer than 200 of either) is not met. The implied power for a gap of one
  effect size is 0.335, a rough scaling of decision 0008's direct power.
- Why: about half of close council pairs belong to the mayor's coalition,
  so the split is close to even, which is already the best case (0.337). A
  difference between two slopes, each estimated on half the pairs, has
  about twice the standard error of the pooled slope.
- Implication: idea 0004 has enough pairs to be estimated, but on a half of
  this size it cannot test moderation of one effect size at 80% power.
  Drafted kill criterion 3 would read "cannot be applied". By the same
  scaling, 80% power needs a gap of about 1.8 effect sizes. Gabriel to decide
  whether the idea is worth a design, and to confirm its kill criteria.

## 2026-11-07: Kill criterion 1 still passes at the 0.25% window (idea 0001, issue #224)
- Tried: `explore/0001_kill_criterion_1_window.py` on the exploration half,
  run 42384056410 (`research/explore-runs/0001/42384056410.md`): kill
  criterion 1's counts (close-pair candidates with a stronghold in or within
  5 km of an indigenous land, and of a settlement; 2008-2024 pooled) at
  decision 0008's 0.25% window, with 0.50% recounted in the same pass. No
  outcome data.
- Result: at 0.25%, 434 indigenous-side and 1,625 settlement-side
  candidates (5,738 candidates, twice the 2,869 pairs); not met (minimum
  200). The 0.50% recount equals run 41839642406 in every cell (711 and
  2,590).
- Why: halving the window keeps about 61-63% of the candidates on each side,
  as it keeps 63% of the pairs; constituency types are not concentrated in
  the widest races.
- Implication: under decision 0009 ("0.5%" in kill criterion 1 means the
  registered window), the criterion is not met at 0.25% on this half. A
  confirmation half of the same size would clear the bar by about two to
  one on the indigenous side. The split itself remains secondary, with power
  near 0.31.

## 2026-11-07: The balance rule picks a 0.25% window; 0.50% is unbalanced on incumbency (idea 0001, issue #206)
- Tried: `explore/0001_window.py` on the exploration half, run 42366460941
  (`research/explore-runs/0001/42366460941.md`): seven close-race windows
  (0.10% to 2.00%), elections 2008-2024 pooled, ten pre-election covariates
  (incumbency rebuilt from the previous election's elected councillors), one
  set of 2,000 re-flips, omnibus p from the re-flip distribution of the
  minimum p, and the rule of issue #206 (the widest window with omnibus p at
  least 0.15, every smaller window also). No post-election outcome was read.
  Pairs per window match the feasibility census to the unit.
- Result: omnibus p 0.191 (0.10%), 0.548 (0.25%), 0.119 (0.50%), 0.0005 from
  0.75% up. The rule picks 0.25% (decision 0008, accepted by rule). The
  imbalance is incumbency: winners held the seat before more often than
  losers, by 1.1, 2.0 and 2.3 percentage points at 0.10%, 0.25% and 0.50%
  (RI p 0.53, 0.084, 0.014), rising to 6.4 points at 2.00%. Power at 8% falls
  at 0.25% to 0.868 (direct), 0.622 (displacement) and 0.307 (split), from
  0.944, 0.797 and 0.448 at 0.50%.
- Why: incumbents are more likely to win close races, and the wider the
  window, the more a "close" race is one that incumbents tend to win. The gap
  at 0.25% is almost the gap at 0.50%; 0.25% passes mainly because it has
  fewer pairs, so the test has less power to see the gap.
- Implication: task B's 0.50% result (2026-11-06 entry) stands as
  pre-specified but is reported with a caveat: at 0.50% narrow winners and
  losers are not balanced on incumbency, so the contrast partly mixes winning
  with having held the seat. Its nulls are not overturned by this. The
  pre-analysis plan uses 0.25%, which costs power: on a confirmation half of
  this size, kill criteria 3 and 4 would be further below 80% than at 0.50%.
  The plan should report incumbency balance in the chosen window and say
  whether incumbency enters as a control. Gabriel to review decision 0008.

## 2026-11-07: Close mayoral races cannot detect an 8% effect (idea 0003, issue #214)
- Tried: `explore/0003_mayor_power.py` on the exploration half, run 42367009833
  (`research/explore-runs/0003/42367009833.md`): close mayoral races
  (deciding round, 2008-2020) at 0.5%, 1% and 2%, one observation per race,
  pre-election clearing only (E-4..E-1, municipal share of primary vegetation
  lost), the spread of the winner-minus-loser contrast over 2,000 re-flips.
  No effect was estimated and no post-election year was read.
- Result: 45, 80 and 157 races (as expected from the Legal Amazon counts:
  about half of 91, 162 and 310). Power at decision 0007's 8% is 4.4%, 5.2%
  and 7.2%. The minimum detectable effect at 80% power is 89%, 67% and 45% of
  baseline clearing (baseline about 0.048). Only 1 of the 157 races at 2% was
  decided in a run-off.
- Why: one observation per race, and municipal clearing varies a lot between
  municipalities (SD of Y 0.051 against a mean of 0.049), so 157 races give a
  re-flip SD of 0.0078. That is about 2 SD / √n, the best case for a 50/50
  attribute.
- Implication: a municipality-level design on close mayoral races is not
  worth building: even at 2% it could only detect effects of about half the
  baseline. A turf design compares cells within the same municipality, so it
  would be more precise, but it rests on the same 157 races. As a rough
  guide, not a computation: idea 0001's direct design has an MDE of 6.3% with
  3,684 pairs, and scaling that by √(3,684 / 157) gives about 30%. Idea
  0003's drafted kill criterion 1 (power below 0.50 at every window) is met.
  The idea stays `proposed` until Gabriel confirms its kill criteria. The
  recommendation is to mark it dead.

## 2026-11-06: Kill criteria 3 and 4 on the exploration half (idea 0001, issue #201)
- Tried: `explore/0001_effects.py` on the exploration half, run 42298466207
  (`research/explore-runs/0001/42298466207.md`): the direct slope (`exp2`),
  the displacement slope (`g_exp10`) and the constituency split (5 km; 2 km
  as robustness) on post-election clearing (E+1..E+4, and E+1..E+2),
  elections 2008-2020 pooled, 2,000 re-flips of the close pairs shared by
  every estimate; verdicts by decision 0007. Same pairs, cells and candidate
  types as the power run (42265146230), to the unit.
- Result: both criteria "cannot be applied at 80% power on this half".
  Direct slope -0.0032, -1.0% of baseline at the mean exposure (RI p 0.59);
  displacement -0.0086, -4.4% (RI p 0.086); under Holm neither is non-zero
  (the smaller p, 0.086, is above 0.025). Split difference (indigenous-side
  minus settlement-side) +0.0118, +3.4% (one-sided p1 0.81, two-sided p
  0.40): the point estimate has the opposite sign to the prediction.
  Displacement placebo (E-4..E-1) -0.0117, -5.35% (RI p 0.06); change
  outcome dY +0.0032 (RI p 0.49). The 95% re-flip band of the direct slope
  is about -3.6% to +3.4% of baseline, and of the displacement slope about
  -5.0% to +4.8%.
- Why: the direct null is informative: the design detects 8% with power
  0.94, and the 95% band excludes effects beyond about ±3.5% of baseline.
  The displacement slope after the election is about as large as before it,
  so it reflects a pre-existing difference, not the election. The split's
  point estimate runs against the prediction, but rests on 455
  indigenous-side candidates (power 0.45).
- Implication: criteria 3 and 4 are unchanged and the confirmation half
  stays sealed. If the confirmation half is about as large, kill criterion
  3 will again have power near 0.45, so
  the pre-analysis plan has to say how it is read there. The displacement
  effect cannot be separated from its pre-election difference on this half,
  which is why dY is reported. No pre-specified criterion is met, but the
  exploration gives no support to the idea's predictions: the direct effect
  is ruled out at the effect size of interest, displacement is not separated
  from a pre-existing difference, and the split points the wrong way. Kill
  criterion 4 is "cannot be applied" only because displacement's power is
  0.797 against a bar of 0.80. The pre-existing displacement difference also
  questions balance at the 0.5% window; the window-selection task tests
  this. Before the pre-analysis plan, decide whether the confirmation half
  is spent on this design.

## 2026-11-06: The design's minimum detectable effects, for decision 0007 (idea 0001, issue #194)
- Tried: `explore/0001_power.py` on the exploration half, run 42265146230
  (`research/explore-runs/0001/42265146230.md`): the spread over 2,000
  re-flips of the close pairs (the placebo's design, elections 2008-2020) of
  the direct slope (`exp2`), the displacement slope (`g_exp10`) and the
  constituency split (indigenous-side, settlement-side, both, neither,
  untyped strongholds at 5 km, and 2 km as robustness), on pre-election
  clearing only (E-4..E-1 and E-2..E-1).
- Result: candidates per type at 5 km, pooled: 455 indigenous-side, 1,987
  settlement-side, 96 both, 4,791 neither, 39 untyped (2 km: 337 and
  1,211). Minimum detectable effect at 80% power (two-sided 5%, four-year
  window), as a percentage of baseline clearing for a cell at the mean
  exposure: direct 6.3%, displacement 8.0%; the split's difference
  (one-sided 5%) 13.1% at 5 km and 17.7% at 2 km. At the median exposure
  the same numbers are 2.8%, 3.7% and 5.1%; at the 90th percentile 17%,
  22% and 34%. `2.8 x sd_ri` and the re-flip quantiles agree within a few
  percent, so the re-flip distribution is close to normal.
- Why: about 1.9 million exposed cell-elections give a precise pooled
  slope, but the split rests on 455 indigenous-side candidates and the
  exposure is skewed (mean |D| 0.071, median 0.032).
- Implication: decision 0007 must state the exposure point at which the
  effect size is read, because it moves the detectable effect about
  sixfold between the median and the 90th percentile. Context, not a test:
  the pre-election displacement slope has RI p 0.06 (four-year window); kill
  criterion 2 covers the direct exposure only, so the pre-analysis plan
  should report the displacement placebo too.

## 2026-11-06: Kill criterion 2, the pre-election placebo, is not met (idea 0001, issue #189)
- Tried: `explore/0001_placebo.py` on the exploration half, run 42193625417
  (`research/explore-runs/0001/42193625417.md`): the sum of loss of primary
  vegetation (MapBiomas code 4) over the four years before each election
  2008-2024, on decision 0004's recentred exposure D/2, municipality-by-election
  fixed effects, randomisation inference over 2,000 re-flips of the close
  pairs; reached cells of municipalities with a close pair.
- Result: pooled `exp2` beta -0.0075 (RI p 0.34; clustered SE 0.0070;
  2,423,814 cell-elections, 4,575 pairs; mean Y 0.027). The rings agree
  (`ring2` p 0.33, `ring5` p 0.54). One of the 15 per-election estimates is
  below 0.05 (`exp2` 2008, beta -0.032, p 0.029), about what 15 tests give
  by chance.
- Why: close-race outcomes are as good as random relative to clearing before
  the election, as the design assumes.
- Implication: the idea survives kill criterion 2. The 2008 term starts from
  the highest clearing (mean Y 0.040); per-election placebos go in the
  pre-analysis plan as a reported check, not a test.

## 2026-11-05: Displacement-exposure formulas compared for decision 0005 (idea 0001, issue #161)
- Tried: `explore/0001_displacement_options.py` on the exploration half, run
  41949908031 (`research/explore-runs/0001/41949908031.md`): for empty cells
  beyond decision 0004's 10 km reach ("unrepresented"), the sum over close
  pairs of a kernel at the elected candidate's stronghold minus the same at
  the other's, for a 10-20 km ring, a 20-50 km ring, exp(-d/10) to 50 km and
  "nearest stronghold within 50 km", 2008-2024.
- Result: 76-79% of the cells of municipalities with a close pair are
  unrepresented (1.77 to 1.94 million cells a year). exp(-d/10) gives a
  non-zero exposure to 683,263 (2008) to 733,859 (2016) of them, the
  20-50 km ring to 382,458-461,884, the 10-20 km ring to 137,826-164,336. In
  2024, 14% of the cells exposed under exp(-d/10) are in undesignated forest,
  24% touch an indigenous land and 5% a settlement (2008: 6% in undesignated
  forest, the register's thinner first edition). exp(-d/10) agrees with the
  10-20 km ring (2024 correlation 0.91) and the nearest-stronghold rule (0.64)
  but not with the 20-50 km ring (0.03): the decay is carried by the cells
  closest to the strongholds. 100-116 pairs a year (about 12%) have both
  strongholds at the same polling place and carry no displacement contrast.
- Why: the strongholds of a pair are usually a few kilometres apart, so far
  from both the two kernels nearly cancel, and only the near band
  distinguishes the winner's side from the loser's.
- Implication: decision 0005 is proposed with exp(-d/10) to 50 km as the
  displacement exposure, the 10-20 and 20-50 km rings as robustness, and
  recentring as G / 2; Gabriel decides. The far ring measures something else
  (nearly unrelated), so it is a separate check, not a substitute.

## 2026-11-05: Figure 6's municipality: Santa Rosa do Purus, 2024 (idea 0001, issue #141)
- Tried: the rule of task 25, applied by `figures/06_close_pair.py` in
  figures-run 41937619933 on the exploration half only: among close pairs
  (margin at most 0.5%, 2008-2024) where one candidate's stronghold is within
  2 km of an indigenous land and not of a settlement and the other's the
  reverse, take the smallest |margin|; ties to the later year, the lower
  `cd_ibge`, the lower elected `sq_candidato`.
- Result: 2024, Santa Rosa do Purus (AC, IBGE 1200435), margin 0.0000 at four
  decimals: the two candidates were tied or within 0.005% of the valid votes.
  The narrowly elected candidate's stronghold is near (inside) an indigenous
  land, the narrowly defeated one's near a settlement on the border with
  Peru. The figure is `paper/figures/06_close_pair.png`; candidates are not
  named.
- Why: the rule picks the closest race, and a near tie is as close to a coin
  flip as the design gets.
- Implication: the example shows the design's contrast at its cleanest. The
  same rule reruns deterministically; changing it means changing task 25's
  rule, and recording it here.

## 2026-11-04: cell_exposure reproduces the explored exposure exactly (idea 0001, issue #125)
- Tried: the `cell_exposure` build (decision 0004, both halves), restricted
  afterwards to the exploration half and compared with explore run
  41913964880.
- Result: identical in every year for every count compared: cells reached
  and exposed under exp(-d/2), reached and exposed under the 5 km ring,
  reached under the 2 km ring, and municipalities with a close pair (2024:
  539,862 reached, 483,734 exposed, 338 municipalities). On the whole Legal
  Amazon 668 (2024) to 723 (2012) municipalities have a close pair, and
  869,625 (2008) to 1,013,325 (2024) cells are reached.
- Why: the build uses `terrain.strongholds`, a copy of the explored
  functions tested equal to them.
- Implication: exposure can be used as built. The manifest's
  `municipalities_with_pair` and `close_pairs` notes count all of Brazil
  (4,591-4,938 municipalities), because the results tables are national;
  only Legal Amazon cells are in the output, so the values are unaffected.
  Fixed on 2026-11-05 (PR #156): the rebuild gave byte-identical files, and
  its notes count Legal Amazon pairs only (698 to 723 municipalities).

## 2026-11-04: Exposure formulas compared for decision 0004 (idea 0001, issue #116)
- Tried: `explore/0001_exposure_options.py` on the exploration half, run
  41913964880 (`research/explore-runs/0001/41913964880.md`): every 1 km cell's
  exposure to the close pairs (margin at most 0.5%) of its municipality,
  winner minus loser, for three kernels (exp(-d/2) to 10 km, 2 km and 5 km
  rings) and two measures (kernel-weighted mean vote share, kernel-weighted
  votes), 2008-2024.
- Result: of 2,530,638 exploration-half cells, exp(-d/2) reaches 458,285
  (2008) to 539,862 (2024) and exposes 412,042 to 483,734; the 5 km ring
  exposes about 40% as many, the 2 km ring about 10%. 76% of cells exposed
  under exp(-d/2) have no one living in them (42-44% under the 2 km ring).
  With the share measure the kernels agree (2024 correlation of D with the
  2 km ring 0.97, with the 5 km ring 0.98), but share and votes do not (0.15
  under exp(-d/2)): votes exposure is four times larger in populated cells
  than in empty ones (mean |D| 21.9 against 5.4), share exposure is similar
  (0.067 against 0.078) and highest in indigenous-land cells (0.106). Median
  |D| under exp(-d/2) and share is 0.029-0.033 in every year.
- Why: votes scale with how many people vote at nearby places, so votes
  exposure mostly measures population density; the share measure is the
  candidate's relative strength, which is what a stronghold is. The kernels
  differ in reach, not in ranking.
- Implication: decision 0004 is proposed with exp(-d/2) to 10 km and the
  share measure as the main exposure, the rings as robustness, and
  winner-minus-loser recentred as D / 2; Gabriel decides. Most exposed land
  is empty, so the displacement prediction has room.

## 2026-11-04: The 2010 grid undercounts the census; the 2022 grid does not (idea 0001)
- Tried: assigning every 2022 1 km cell to the Legal Amazon municipality
  that contains its centre (`BR_Municipios_2024`, the 773 municipalities of
  the 2024 list), joining the 2010 grid on `nome_1KM`, and comparing state
  totals with the census, before writing task 19.
- Result: 5,029,081 cells (92.6% with nobody in 2022), 26,602,373 people in
  2022 against IBGE's 26.6 million for the Legal Amazon. In the eight states
  wholly inside it, the 2022 grid is within 0.7% of the census (RO 1,580,610
  of 1,581,196; PA 8,116,522 of 8,120,131), but the 2010 grid is 2.3% (TO)
  to 7.2% (RR) below the 2010 census (PA 7,295,449 of 7,581,051): 23,491,572
  people in all. Every 2010 parent cell is in the 2022 file, and every
  Legal Amazon cell has a 2010 row.
- Why: not established. Most likely the 2010 grid leaves out people it
  could not place on the map; IBGE's 2010 methodology note was not checked.
- Implication: growth from 2010 to 2022 measured on the grid is overstated
  by a few percent and unevenly by state; use 2022 for exposure and
  population weights, and 2010 only for robustness, with state effects.

## 2026-11-04: IBGE's grid cells: names, projection and the two censuses (idea 0001)
- Tried: the real 2022 1 km grid (`BR1KM_20251002.zip`), all 38 Legal
  Amazon tiles of the 2010 grid and the 2024 municipal boundaries, before
  writing their catalog entries and fixtures.
- Result: the 2022 file has 8,860,553 cells; in the Legal Amazon box
  6,105,735, of which 533,990 (8.7%) are populated, 40,517,810 people. The
  2010 tiles hold 8,834,513 rows, 1 km cells and 200 m cells mixed, one
  schema in all 38. With IBGE's Albers (lat_0 -12, lon_0 -54, parallels -2
  and -22, false easting 5,000 km, false northing 10,000 km, GRS80) a 1 km
  name gives the cell's lower-left corner in km (`1KME4717N11118`), but a
  200 m name gives its top-left corner in hundreds of metres
  (`200ME47210N111032`); every 200 m cell lies inside its `nome_1KM`. The
  municipal boundaries have 5,573 rows: the 5,571 municipalities plus two
  lagoons in RS (`4300001`, `4300002`, "Área Operacional").
- Why: IBGE names the two cell sizes from different corners; the lagoons
  are mapped as units without a municipality.
- Implication: join and aggregate the censuses on `nome_1KM` only, never by
  parsing `ID_UNICO`; Albers coordinates of a 1 km cell come from its name.
  Drop the two lagoons when matching boundaries to municipalities.

## 2026-11-04: Kill criterion 1 for idea 0001 is not met
- Tried: `explore/0001_kill_criterion_1.py` on the exploration half, run
  41839642406 (record in `research/explore-runs/0001/`), close pairs and
  strongholds as in the feasibility census, distances from
  `polling_place_tenure`.
- Result: of 9,150 close-pair candidates (margin at most 0.5%, 2008-2024
  pooled), 9,090 have a stronghold with coordinates; 711 of those
  strongholds are inside or within 5 km of an indigenous land (261 inside,
  455 within 2 km) and 2,590 of a settlement (180 inside, 1,534 within
  2 km), against the criterion's minimum of 200 for each. The preliminary
  whole-Legal-Amazon estimate expected about 667 and 2,622.
- Why: strongholds near indigenous lands and settlements are common enough
  in close races to compare them.
- Implication: idea 0001 survives its first kill criterion. The 5 km
  settlement band takes in 28% of close-pair strongholds, so the design
  should type constituencies at 0 or 2 km. Next: stronghold catchments, then
  outcome data with decision 0003's split.

## 2026-11-04: Land-tenure sources: the public-forest register replaces FUNAI and INCRA (idea 0001)
- Tried: finding official downloads for indigenous lands (FUNAI),
  settlements (INCRA) and undesignated public forests (CNFP).
- Result: FUNAI's GeoServer returned 503 on every request; INCRA's download
  server no longer resolves and its portal redirects to the home page. The
  Forest Service's register (CNFP) is downloadable for 2008-2025 and holds all
  three: indigenous lands (TI, 664 polygons in 2025), settlements (2025 only
  for conventional PA: 6,135; PAE and PDS in every edition) and
  undesignated land (TIPO B: 497 tracts in 2008, 1,742 in 2025). Every 2025
  settlement and 883 of 1,087 indigenous-land polygons have a creation date.
- Why: the agencies' own services are down or retired; the register compiles
  their boundaries.
- Implication: indigenous and undesignated land come from each election
  year's own edition; settlements from 2025, dated back by creation date
  (earlier editions lack conventional settlements). The 2008 edition records
  far less undesignated land (496 tracts in the Legal Amazon box, against
  1,624-10,548 later), so over-time comparisons of undesignated land should
  start in 2012 or adjust for coverage. Caveats: 2025 boundaries for earlier years; settlement polygons are
  the register's, which may be forest portions of a settlement.

## 2026-11-04: Kill criterion 1 for idea 0001 looks passed (preliminary)
- Tried: on the whole Legal Amazon (treatment-side data only, no outcomes),
  the strongholds of close-pair candidates (margin at most 0.5%), 2008-2024
  pooled, against CNFP 2025 indigenous lands and the settlements created by
  each election.
- Result: 1,334 strongholds inside or within 5 km of an indigenous land (443
  inside) and 5,244 inside or within 5 km of a settlement (310 inside), of
  18,060 with coordinates. The exploration half should have about half:
  roughly 667 and 2,622, against the criterion's 200.
- Why: preliminary, outside the explore-run pipeline; distances approximate
  (degrees times 111 km).
- Implication: the formal test runs as an explore task once land tenure is
  built. The 5 km settlement band covers 29% of close-pair strongholds, which
  may be too wide to separate constituency types; the stronghold typing task
  should report 0, 2 and 5 km.

## 2026-11-03: Feasibility census: enough close races with strongholds outside the seat (idea 0001)
- Tried: `explore/0001_feasibility_census.py` on the exploration half, run
  41719271978 (record in `research/explore-runs/0001/`), council elections
  2008-2024, with the definitions in task 10.
- Result: 765-1,060 within-list pairs per election decided by at most 0.5%
  of the municipality's valid council votes (1,343-1,918 at 2%). Of the
  candidates in those pairs, 48-55% have their stronghold outside the
  municipal seat, mostly in other towns, then in dispersed and rural places,
  and they cast 25-29% of their votes outside it. Among all candidates the
  figures are 42-45% and 23-25%. 2024 has 7 inverted pairs (excluded).
- Why: not tested here; the census is descriptive.
- Implication: the design has enough variation to continue. Caveats: place
  types use the 2022 urbanized areas for every year; the indigenous,
  quilombola and settlement labels are weak (about 2% of close-pair
  strongholds); a stronghold is one polling place. Next: constituency
  polygons (FUNAI, INCRA, public forests), then stronghold catchments.

## 2026-11-02: Nearest locality alone mistypes big-city polling places
- Tried: typing Legal Amazon polling places by their nearest IBGE locality.
- Result: in municipalities with more than 100,000 voters, 15% of voters were
  typed quilombola and 12.5% indigenous, including central Manaus
  neighbourhoods. Outside those cities the rule looked sensible.
- Why: a city has one seat point; at its edges some locality point is closer.
- Implication: urban clusters from IBGE's 2022 urbanized areas come first
  (seat cluster, other clusters), and the nearest locality types only places
  outside every urban area. Big cities are then 85% seat and 14% town.
  Constituency types (indigenous, settlement) need FUNAI and INCRA polygons.

## 2026-11-02: The 2004 section files are incomplete in four states
- Tried: the section-votes build over the whole Legal Amazon.
- Result: in 2004 only 675 of 771 municipalities have section data: Amapá
  3 of 16, Roraima 1 of 15, Mato Grosso 83 of 141, Maranhão 170 of 181 (the
  others complete). 2008-2024 are complete in every state.
- Why: gaps in the TSE's 2004 section files.
- Implication: 2004 section data cannot place every candidate's votes;
  strongholds for 2004 would cover 87% of municipalities, and 2004 has no
  coordinates anyway. The build measures agreement only where sections
  exist (99.6% in 2004; 99.9-100% from 2008) and reports coverage by state.

## 2026-11-02: Annulled candidacies are missing from the results file, not only zeroed
- Tried: the first real run of the section-votes build.
- Result: it stopped on 2004: 390 of 44,183 candidate numbers voted for in
  the sections had no candidacy in the results file (0.88%).
- Why: votes for candidacies whose registration was refused, cancelled or
  not apt are cast and recorded by section, but most years' results files
  leave those candidacies out entirely (2012 lists them with 0 votes, which
  is the only case task 07b expected). In Pará they are 1.5% (2004) to 4.3%
  (2024) of numbers, with 16,646 to 324,228 votes a year; every one of them
  is in the candidate file.
- Implication: the build now takes those candidacies from the candidate
  file and flags their rows `annulled_in_results`. Numbers in neither file
  are 0 in Pará except 2 in 2008. On the real Pará files, 2004-2024, the build
  passes: section sums equal counted votes for 99.6% (2004) to 100% of
  candidates. Close-race margins must use counted votes only.

## 2026-11-02: Section files count votes cast, results files count votes counted
- Tried: checking task 07b's vote-sum rule on Pará, 2004-2024, before filing.
- Result: in 2012, 256 candidates have 0 nominal votes in the results file
  but votes in the section file. Excluding them, section sums equal the
  results for every candidate with votes in 2008-2024 and 99.7% in 2004.
- Why: votes for candidates whose registration was refused or cancelled are
  cast (and recorded by section) but not counted.
- Implication: for close races, margins must use counted votes (the results
  file, or section votes not flagged `annulled_in_results`). A candidate whose
  votes are annulled can change who is "narrowly elected"; such races should
  be identified and reported, not silently dropped.

## 2026-11-02: The 2008 candidate file is missing candidacies that have votes
- Tried: building candidate votes for 2000-2024 against the candidates table.
- Result: 1,458 of the 336,668 candidacies with votes in 2008 (0.43%) are
  not in the 2008 candidate file, 204 of them in Pará; 311 are in
  municipalities with no candidate rows at all. Other years: 67 (2000), 126
  (2004), 4 (2012), none from 2016. Votes agree with turnout in 11,305 of
  11,306 municipality-office-rounds in 2008, so the results file is complete.
- Why: gaps in the TSE's 2008 consulta_cand, not a join error (the same SQs
  are not under another election code).
- Implication: for 2008, candidate attributes (party, race, birth date) are
  missing for those candidacies; vote margins are not, because the results
  file carries party and number. Strongholds for 2008 should take party from
  the results file, and any 2008 analysis using candidate attributes must
  report this gap.

## 2026-11-02: Strongholds can use 2008-2024, not 2000-2024 (idea 0001)
- Tried: profiling TSE section votes, TSE polling places and the Hidalgo
  geocodes for Pará, 2000-2024.
- Result: 2000 section votes have no polling-place IDs and cover 93 of 143
  municipalities; 2004 has IDs but no coordinates anywhere (TSE coordinates
  start 2010, Hidalgo 2006). From 2008, 99.7% (2008) and 97.9% (2024) of
  section polling places have coordinates. Section sums equal the results
  file exactly for every candidate in 2008 and 2024.
- Why: the TSE's section files and polling-place register changed over time.
- Implication: the design uses five elections: 2008, 2012, 2016, 2020, 2024.
  2004 is still usable for vote margins without geography.

## 2026-11-02: A community TSE-IBGE crosswalk had seven wrong codes
- Tried: checking the widely used betafcc crosswalk against IBGE's DTB 2024
  names, a name match within each state, and the Hidalgo pairs.
- Result: five Bahia municipalities were rotated and two in Santa Catarina
  swapped, and Boa Esperança do Norte (MT, Legal Amazon) was missing. The
  Hidalgo pairs agree with the name match in every disputed case and cover
  every TSE code in the candidate files; 14 pairs differ only in spelling or
  a rename.
- Why: hand-maintained tables drift; nothing checked the names.
- Implication: the crosswalk is built from Hidalgo's pairs, every pair is
  checked by name, and the 14 known variants are a reviewed list in
  `data/reference/tse_ibge_name_variants.yaml`. Any other mismatch fails.

## 2026-11-02: Before 2012, SQ_CANDIDATO is not a national ID
- Tried: checking which key identifies a candidacy in each candidate file.
- Result: (election, SQ_CANDIDATO) repeats about 400,000 times in 2000;
  (election, municipality, SQ_CANDIDATO) is unique in every year.
- Why: until 2008 the TSE numbered candidates within each municipality.
- Implication: every join and uniqueness check uses (year, election,
  municipality, SQ_CANDIDATO). Task draft 03 had the wrong key and was fixed
  before filing.

## 2026-11-02: What the TSE candidate files actually contain (idea 0001, 0002)
- Tried: downloading and profiling consulta_cand for every municipal election
  from 2000 to 2024, and the complementary files.
- Result: about 3.19 million candidate rows. Race is recorded in municipal
  elections only from 2016 (1,715 Indigenous candidates in 2016, 2,223 in 2020,
  2,578 in 2024); named Indigenous ethnicity exists only in 2024. Each zip
  repeats every row in a BRASIL file; files include later supplementary
  elections; columns change across years; the TSE re-generates files.
- Why: the TSE's schema and collection changed over time.
- Implication: the earlier note "self-declaration from 2014" applies to
  general elections, not municipal ones. Any identity-based analysis of
  councilors starts in 2016. Details in data/fixtures/tse/README.md.

## 2026-11-01: The original design's headline effect is implausibly large (idea 0002)
- Tried: reading the legacy paper's close-election RDD on indigenous councilors.
- Result: the estimate of 0.003 against a mean of about 0.004 is roughly a 75%
  rise in yearly deforestation (the Poisson estimate of 0.55 implies the same),
  from one councilor on a council of nine or more; 139 municipality-elections.
- Why: likely confounding or a specification artefact, and grid-cell
  observations overstate precision when treatment varies by municipality.
- Implication: any rerun clusters at the municipality, aggregates to the
  municipality as a check, and reports a density test.

## 2026-11-01: Name-based indigenous classification is not usable (idea 0002)
- Tried: reviewing the legacy name classifier.
- Result: it mostly finds candidates who use an ethnonym as a political
  surname, a mobilised and movement-aligned subset; Tupi-derived given names
  produce false positives.
- Why: most indigenous Brazilians have Portuguese names.
- Implication: identity uses TSE self-declaration (from 2014) and the 2024
  ethnicity declaration, with switchers flagged; constituency is measured
  separately from polling-station votes.
