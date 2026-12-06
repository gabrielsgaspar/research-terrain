# Paper 1 dossier: budget power and incumbency

What to read first about Paper 1. Written 2026-12-05 by a worker of the
planner run (decided by the planner under Gabriel's delegation of
2026-12-03, extended 2026-12-05). Every number is copied from the record
named next to it. Everything below is from the exploration half: nothing
is a finding, and nothing is confirmed. MDE means the minimum detectable
effect at 80% power, 5% two-sided: 2.8 x SE (decision 0007).

## 1. The question

When legislators take control of local budgets, what happens to electoral
competition in the towns? Brazil moved discretionary money from the
executive to federal deputies in steps: individual amendments became
mandatory (EC 86/2015), bench amendments too (EC 100/2019), "Pix"
transfers paid straight to town halls began in 2020 (EC 105/2019, at least
70% for capital spending), and rapporteur amendments (RP9) carried large
sums in 2020-2022. The benchmark is the incumbency disadvantage of
developing democracies: Klasnja and Titiunik (2017, *APSR* 111(1)) find
that a party that narrowly wins a Brazilian mayoralty is 0.15 less likely
to win it again. If money paid to town halls helps whoever holds office,
that curse should weaken once the money arrives.

On the exploration half it did more than weaken: the mayor's party
incumbency effect moved from -0.0726 (2008-2016) to +0.143 (2020 cohort).
The paper's claim would be that budget power changed who wins, with three
links to show: deputies send more money to allied towns, the money buys
something voters see, and the local incumbent (not only the deputy) gets
the credit. Comparable cases: US earmarks (banned in 2011, restored for
fiscal year 2022), India's MPLADS (a fixed sum per MP for local works;
Keefer and Khemani 2009, *APSR*), and the Philippine pork barrel (PDAF,
struck down by the Supreme Court in 2013).

## 2. Evidence so far

Status: "exploration" = design fixed before the outcome was read;
"post hoc" = formed after an exploration-half result on the same question
(it can only become a finding on the confirmation half).

| Claim | Estimate | SE | Record | Status |
| --- | --- | --- | --- | --- |
| Reversal of the curse (H1): party wins at e+4, 2020 minus 2008-2016 | b_pre -0.0726, b_post 0.143, difference 0.216 (RI p 0.0005), 5940 races | 0.0425 | `research/explore-runs/0012/45252259366.md` | exploration; registered (`src/terrain/registered/r0012`), not run on the confirmation half |
| Personal effect (S2): finalist wins, 2020 minus 2008-2016 | 0.468 | 0.0545 | `research/explore-runs/0012/45252259366.md` | exploration |
| Like for like with Klasnja and Titiunik: incumbent party, 2004 and 2008 pooled | -0.163 (theirs -0.15) | 0.046 | `research/explore-runs/0012/46453391050.md` (R3) | post hoc, descriptive |
| It began with the 2016 cohort (R2): 2016 minus 2008-2012 | 0.0784 (Holm p 0.185) | 0.0475 | `research/explore-runs/0012/46453391050.md` | post hoc |
| ... and 2020 minus 2016 | 0.162 | 0.0532 | `research/explore-runs/0012/46453391050.md` | post hoc, descriptive |
| Race type does not explain it (R1): sitting minus open | -0.0762 (RI p 0.4) | 0.087 | `research/explore-runs/0012/46453391050.md` | post hoc |
| Connected parties (S4): connected minus unconnected | 0.111 (RI p 0.235) | 0.0962 | `research/explore-runs/0012/45252259366.md` | exploration |
| Town money (S5): 2020 minus 2016, better-connected party | -0.193 (RI p 0.395) | 0.221 | `research/explore-runs/0012/45252259366.md` | exploration |
| Money link (L1): high minus low seat-holder share S | -0.0862 (RI p 0.112) | 0.0536 | `research/explore-runs/0014/46438679466.md` | post hoc |
| ... and S does not move money (L5) | 0.0417 (RI p 0.806) | 0.167 | `research/explore-runs/0014/46438679466.md` | post hoc |
| Alliance premium, first stage: ln(1 + reais per inhabitant), 7.5% window, 2300 races | 0.192 | 0.0362 | `research/explore-runs/0010/44538371996.md` | exploration (measure chosen after campaign 0010's gate failed) |
| ... with controls for sorting (F 26.4) | 0.185 | 0.0359 | `research/explore-runs/0010/45248303745.md` | post hoc |
| ... local quadratic (F 10.3) | 0.17 | 0.053 | `research/explore-runs/0010/45255609706.md` | post hoc (fork) |
| ... by cycle A / B / C (mayor 2016 / 2020 / 2024) | 0.0273 / 0.236 / 0.401 | 0.0369 / 0.0633 / 0.0899 | `research/explore-runs/0010/44538371996.md` | exploration |
| Deputy's party vote share at the next general election (d_party) | 0.0268 (Holm p 0.009) | 0.0093 | `research/explore-runs/0010/45034178304.md` | post hoc |
| Whole state-deputy ticket of the mayor's party (d_state) | 0.0322 | 0.00949 | `research/explore-runs/0010/45034178304.md` | post hoc |
| Pix minus non-Pix money (Poisson) | 0.88 (Holm p 0.0256) | 0.354 | `research/explore-runs/0010/45248303745.md` | post hoc |
| ... local quadratic | 0.994 (Holm p 0.164) | 0.714 | `research/explore-runs/0010/45255609706.md` | post hoc (fork) |
| Pix first stage, cycles B and C (F 43.4) | 0.27 | 0.0409 | `research/explore-runs/0013/45058610219.md` | post hoc |
| Pix minus tied money (Poisson) | 1.04 (Holm p 0.0458) | 0.427 | `research/explore-runs/0013/46428349852.md` | post hoc (fork; the plan's step was killed) |
| Campaign-fund rival | not run | - | `research/campaigns/0017-curse-rivals/report.md` | untested |

Campaign reports: `research/campaigns/0011-amendments-share-of-quota/report.md`,
`research/campaigns/0013-amendments-mechanisms/report.md`,
`research/campaigns/0014-incumbency-curse/report.md`,
`research/campaigns/0015-amendment-objects/report.md`,
`research/campaigns/0016-budget-power-link/report.md`,
`research/campaigns/0017-curse-rivals/report.md`.

Two weak spots stand out. The money link is unproven: nothing on record
ties the reversal to amendment money (S4, S5, L1, L5). And the 2020 cohort
is one election, so every rival that changed around 2020 is a rival to the
whole paper.

## 3. Mechanisms and rivals

Smallest effect worth knowing, stated first for every rival: a rival
matters if it could carry at least one third of the reversal, 0.216 / 3 =
0.072 in win probability (the H1 swing in
`research/explore-runs/0012/45252259366.md`; the same yardstick as W1 in
PR #830). Then amendments explain at most two thirds and the paper must
say so. MDEs come only from recorded SEs; none of them reads a new
outcome.

For a continuous, town-level exposure Z in the 2020 cohort, the SE of the
win x Z slope per SD of Z is about the SE of the 2020 jump, 0.0373
(`research/explore-runs/0012/45252259366.md`, S1), so the MDE is 0.104 per
SD. With a linear dose and no Z before 2020, a third of the swing is
0.072 x CV(Z) per SD, so such a test passes R-POWER only if Z's
coefficient of variation inside h is at least 0.104 / 0.072 = 1.45. That
CV is a non-outcome count a build can give before any campaign.

| Mechanism or rival | Prediction | Cheapest test with data on main | Power (MDE vs 0.072) | Status | Record |
| --- | --- | --- | --- | --- | --- |
| Amendment money (W2) | The mayor's party's re-election rose more after 2015 where amendment money weighs more in the town budget | National event study (primary): exposure E = -ln(2005-2007 town spending), 2008-2020 races, `mayor_incumbency_panel` and `culture_spending_panel`; the gate first checks that E predicts the amendment weight (first stage) | National MDE 0.036 per SD of E: passes only if the first-stage slope b_fs >= 0.50 (gate rule k3 tests it on the real b_fs before any re-election outcome is read). Close-race version: MDE 0.0745, needs b_fs >= 1.03, underpowered; kept for the confirmation half. Split designs on record also fail (S high/low MDE 0.165; S4 MDE 0.269) | Campaign 0032 (idea 0031), PR #834, post hoc; bar and exposure flagged "set after seeing". Caveat: E is close to town size, so the national design cannot separate money from the donation or coalition bans | PR #834; `research/campaigns/0016-budget-power-link/report.md` |
| Campaign fund, FEFC (W1) | Winning brings more FEFC at e+4 in the 2020 cohort than in 2016; the reversal scales with FEFC per candidate | `mayor_finance_panel` (built, never read for outcomes) | Fails: (a) MDE 0.344 x SD(Y) against 0.065 log points; (b) MDE 0.099 against 0.0805 x CV, needs CV >= 1.23, and Z takes only about 30 party values | Untested; R-POWER fails; not post hoc | PR #830 (branch `owner/idea-0012-w1-power`) |
| What money buys (W3) | Allied towns' extra money (Pix: at least 70% capital) shows up as visible capital works before e+4 | Pix composition by official codes: `transferegov_pix_plans` (PR #837) gives function, subfunction and current vs capital reais for 58,990 Pix plans, 2020-2026; now buildable, and the primary measure for idea 0028 (R-OFFICIAL, validated under decision 0022) | Fails for every Pix contrast: visible share MDE 7.6 points against 2.8; party wins on visible Pix per inhabitant MDE 1.6-2.9 points per R$100 against 0.25; post hoc alliance contrast MDE 3.17 log points against 0.17 | Idea 0032 parked (PR #835). Paraná show-payment timing (campaigns 0020, 0028; idea 0027 parked, PR #832) is context only | PR #835; `research/campaigns/0015-amendment-objects/report.md` |
| Who gets the credit (W4) | If deputy and mayor share credit (complements), both jumps rise with the money; if the deputy takes it (substitutes), the deputy's gain grows as the mayor's falls | Same close races, cycles A and B = cohorts 2016 and 2020 | Fails (section 4) | Not filed | `research/explore-runs/0010/45034178304.md` |
| Pandemic cohort | The 2016 winners re-ran in the pandemic election of 2020 (rally effect, emergency aid); the curse should lift for the 2016 cohort as well | R2: 2016 minus 2008-2012, already recorded: 0.0784 (SE 0.0475) | MDE 0.133: fails on the exploration half; about 0.094 on both halves (SE / sqrt 2), still above 0.072 | Tested, post hoc, underpowered. Timing points away: the 2020 cohort re-ran in 2024, with no pandemic, and carries most of the swing | `research/explore-runs/0012/46453391050.md` |
| Council coalition ban (EC 97/2017, first used 2020) | Parties must field mayoral candidates to carry council lists. If it acts at the re-run, the 2016 cohort (re-ran 2020) and the 2020 cohort (re-ran 2024) are hit alike, so the 2020 minus 2016 contrast nets it out | 2020 minus 2016, recorded: 0.162 (SE 0.0532). Party runs again (S3, 2020 minus 2008-2016): 0.024 (SE 0.0436). If it acts through who won in 2020, it is collinear with the cohort: then a town dose is needed (the size of the mayor's party's 2016 council coalition, a build from `tse_candidates`) | Contrast MDE 0.149: rules out "the ban is the whole story", not a third. Crowding R4: SE 0.0901, MDE 0.252, fails. Dose: CV >= 1.45 | Weak, descriptive (R4); post hoc | `research/explore-runs/0012/46453391050.md` |
| Corporate-donation ban (first municipal election 2016) | Every cohort from 2012 on re-ran without company money, so the 2012, 2016 and 2020 cohorts should all move | Per-election S1, recorded: 2012 -0.123 (SE 0.0371), 2008 -0.0701 (SE 0.0398), 2004 -0.00564 (SE 0.0395). The 2020 minus 2016 contrast nets it out | 2012 minus 2004-2008: SE about 0.0465 (assuming independent elections), MDE 0.130: fails for a third. Timing points away: the first cohort under the ban is the most cursed | Post hoc reading of declared S1 estimates | `research/explore-runs/0012/45252259366.md` |
| RP9 rapporteur money, 2020-2022 | RP9 went to the government's allies; if it drives the reversal, the 2020 jump scales with RP9 per head (and the 2016 cohort's 2020 re-run lifts a little) | `rp9_panel` (PR #838: a build from `cgu_amendments`, RP9 per town 2020-2024). Exposure Z = RP9 paid to town governments January-September 2020, before the election; 48-73% of RP9 paid in 2020-2022 went to recipients in the Federal District (banks, Caixa, federal bodies), which name no town | Close race: MDE 0.104 per SD, needs CV(Z) >= 1.45. National event study: MDE 0.045, needs CV >= 0.63. The gate kills only if neither is powered; both CVs come from the build, before any outcome | Idea 0033, campaign 0033 to file after the build; not post hoc. The national version is confounded with alignment to the president's coalition, so it is exploratory | PR #838 |

Testable at power with data on main today: only W2's national event
study, and only if its gate finds a first-stage slope of at least 0.50
(campaign 0032). Testable if the `rp9_panel` build shows enough spread:
RP9 (close race CV >= 1.45, national CV >= 0.63). Ruled out "as the whole story" by timing: the corporate-donation ban,
the pandemic, and the coalition ban if it acts at the re-run; none can be
ruled out as one third of the swing. Failing R-POWER: the campaign fund (W1), what
the money buys (W3) and who gets the credit (W4).

## 4. Who gets the credit (W4): power pre-check

The question: in the same close races, is the deputy's vote gain (+2.7
points) a complement of the mayor's party's re-election gain or a
substitute for it, by cohort and by exposure to the money?

The two records overlap in two cohorts only. Cycle A (mayor 2016, deputy
vote 2018) is campaign 0014's 2016 cohort, and cycle B (mayor 2020,
deputy vote 2022) its 2020 cohort. Cycle C (mayor 2024) has no e+4 result
until 2028.

**Smallest effects worth knowing (stated first).** Deputy side: a change
of half the pooled deputy gain between cohorts or exposure groups, 0.0134
(half of d_party 0.0268, `research/explore-runs/0010/45034178304.md`); a
smaller shift would not change who gets the credit. Mayor side: a third of
the H1 swing, 0.072, as in section 3.

**MDE from recorded SEs.**

| Contrast | Recorded SE | MDE | Smallest worth knowing | Passes? |
| --- | --- | --- | --- | --- |
| Deputy gain, pooled level | 0.0093 | 0.026 | (a level, already read) | - |
| Deputy gain, cycle B minus A | about 0.0215 (A 0.0154, B 0.015, assumed independent) | 0.060 | 0.0134 | No |
| Deputy gain, cycle C minus A (recorded) | 0.0224 | 0.063 | 0.0134 | No |
| Deputy gain, high minus low exposure (half split) | about 0.0186 (2 x 0.0093) | 0.052 | 0.0134 | No |
| Mayor's party, 2020 minus 2016 | 0.0532 | 0.149 | 0.072 | No |
| Mayor's party, high minus low S (0016 gate) | - | 0.165 | 0.072 | No |
| Both halves, deputy B minus A | about 0.0152 | 0.043 | 0.0134 | No |
| Both halves, mayor 2020 minus 2016 | about 0.0376 | 0.105 | 0.072 | No |

Sources: deputy SEs from `research/explore-runs/0010/45034178304.md`;
mayor SEs from `research/explore-runs/0012/46453391050.md` and
`research/explore-runs/0012/45252259366.md`; the S split MDE from
`research/explore-runs/0014/46432676397.md`.

A continuous exposure does not rescue it. The money a town receives is
the first stage's outcome, so it is not a valid moderator; predetermined
pre-window money would need a CV of at least 0.026 / 0.0134 = 1.94 on the
deputy side. The deputy-side dose was also already read (0.0044, SE
0.00139, descriptive), so any dose design is post hoc.

**Verdict: a W4 campaign cannot pass R-POWER in any design with data on
main, on the exploration half or on both halves. Idea 0033 should not be
filed as a campaign.** What the records allow is a description: in the
same races both sides gain on average (d_party 0.0268 pooled; the mayor's
party +0.143 in the 2020 cohort), which fits complements in levels but
tests nothing.

## 5. What would kill the paper

1. The reversal fails on the confirmation half: the registered H1
   (`src/terrain/registered/r0012`) is not positive, or its RI p is 0.05
   or more.
2. It appears just as strongly where the winning party had no access to
   amendment money (unconnected parties, low S, no pre-window money). On
   record the groups are not separated: post-period unconnected 0.0611
   against connected 0.157, difference SE 0.0962
   (`research/explore-runs/0012/45252259366.md`). Equal effects on the
   confirmation half would leave "the curse ended" without the budget
   mechanism.
3. It is a trend, not a break: if the 2016 cohort's lift (0.0784) and the
   2020 lift are one steady rise that began before Pix money arrived,
   the timing points to the 2016-2020 changes (pandemic re-run, coalition
   ban, FEFC), not to budget power.
4. The money never follows the alliance in the reversal's races: S5 and
   L5 are flat (S5 -0.193, SE 0.221; L5 0.0417, SE 0.167). If W2's gate
   (campaign 0032) finds no first stage (F below 10, or a slope below
   0.50), the money link has no design at power.
5. W2's national event study shows a pre-trend (its 2008 lead fails), or
   its result tracks town size rather than money: E is close to town
   size, so the donation and coalition bans could produce the same
   pattern.
6. The campaign fund carries it. W1 cannot test this, so the paper must
   name it as an open rival; a source of FEFC variation fixed before the
   race would be needed to close it.
7. It is a coding artefact of the 2024 federations: 1299 rows of 2020
   inside h belong to a party that became a 2024 federation
   (`research/explore-runs/0012/45252259366.md`). If the 2020 effect
   disappears when those rows are handled otherwise, there is no reversal.
8. The benchmark breaks: the like-for-like -0.163 does not hold on the
   confirmation half.

## 6. What goes to the confirmation half

1. **Idea 0012's registration** (draft PR #836, for Gabriel; code in
   `src/terrain/registered/r0012`, PR #548). H1 is the only confirmatory
   test: party wins at e+4, 2020 minus 2008-2016, h = 0.135, triangular,
   clustered by municipality, 2,000 race re-flips. Confirmation-half MDE
   0.119 against a smallest effect worth knowing of 0.20.
2. **Secondaries, Holm over four** (PR #836, none confirmatory, all of
   exploratory origin): S2 personal effect (MDE 0.153), R2a 2016 minus
   2008-2012 (MDE 0.133, underpowered against 0.072), R2b 2020 minus 2016
   (MDE 0.149), R3 like for like with Klasnja and Titiunik (MDE 0.129).
   Plus the decision 0017 placebo and balance checks. Forks tried: one at
   campaign 0014's s2, one at campaign 0017's s2.
3. **W2 national event study**: not going. Campaign 0032's gate (run
   47649816528) found a first stage of b 0.208 (SE 0.0268), below the 0.50
   the design needed; national MDE 0.0297 against an effect worth knowing
   of 0.015. Idea 0031 dead (close-out PR #855).
4. **RP9 rival**: not going as a test. Campaign 0033 (runs 47677963031,
   47683730229) was powered and read "against" on both designs: close
   races b 0.0392, 95% interval [-0.0041, 0.0826] against 0.402 worth
   knowing; national b 0.0012, [-0.0239, 0.0262] against 0.12. Idea 0033
   dead (close-out PR #876). It covers only RP9 paid to town halls (22% of
   RP9 paid). The paper can report it as a rival ruled out on the
   exploration half, with that limit.
5. **Not going**: W1, W3 and W4 (each fails R-POWER). The alliance premium
   and d_party (idea 0010) are not registered.

## 7. Status and next steps

Updated 2026-12-06 by the planner. The reversal of the curse is the only
result at power. W2 (money weight) cannot be tested at power with this
exposure, and RP9 paid to town halls does not explain a third of the
swing. Every other mechanism and rival fails R-POWER (sections 3-4). So the
paper is the reversal, its confirmation, and the rivals ruled out or
untestable, not a mechanism paper.

1. Gabriel: read and merge the registration (PR #836, with a merge
   commit), then run `confirm-run`. Its hold (waiting for campaigns 0032
   and 0033) is over: neither adds a design.
2. Before writing: verify Klasnja and Titiunik's numbers and the
   constitutional amendments' terms from the sources.
3. Official Pix codes (`transferegov_pix_plans`, built 2026-12-06) can
   describe what the money bought, descriptively; W3 stays parked.
