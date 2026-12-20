# Failure log

The repository's record of every campaign stop that needed Gabriel: its
cause, its category and the harness change that fixed it. The categories are
those of `STOP_CAUSES` in `src/terrain/campaigns/closeout.py`:

- plumbing: the harness let the work down (a limit, a timeout, a stall with
  no pull request, a closed-PR stop, a race between ticks, a test broken on
  main, a runner or API failure);
- spec: a contradiction, or an unclear issue, plan or draft;
- design: a kill rule, a budget or the campaign's design stopped the work;
- agent: an agent's own error, such as a failing test it wrote or a fix round;
- handled: the tick resolved it without Gabriel.

Plumbing stops are never turned into agent notes (`research/agent-notes.md`):
they are the harness's fault, so they are recorded here, where a harness
change can answer them.

Sections are only ever appended. From campaign 0015 on, every close-out
appends one dated section, written by the campaign tick from the
categorised friction facts: each plumbing stop, with its cause and the hours
it lost. The close-out agent copies that section unchanged and writes nothing
else here; the campaign gate refuses a close-out that changes anything else
in this file. A fix found later goes in a later section, never into an
earlier one.

## 2026-11-24: the history so far (from Gabriel's notes of 22 November)

Hours lost are the hours until the block was cleared, from the campaign's
report (`research/campaigns/NNNN-*/report.md`), where it shows them.

| Campaign and step | What stopped | Category | Hours lost | Fixed by |
| --- | --- | --- | --- | --- |
| 0014 s1 (#457) | The full test suite took about 123 s and the builder's shell stopped commands at 120 s, so the build could not show the suite passed. | plumbing | 5.6 | #476 (builder commands may run 15 minutes, tests run in parallel) |
| 0013 s1 (#451) | A Poisson fit failed on some synthetic seeds and the script wrote null. | agent | 7.7 | #476 (the robust helper `terrain.poisson.fepois`; synthetic tests pass on 5 seeds) |
| all campaigns | A failed verify or an unfinished build went straight to `needs-human`. | plumbing | - | decision 0019 (#484: one automatic fix round) |
| 0013 s5 (#456, #459) | The step was filed twice: the second tick's issue list did not yet show the issue the first tick had just filed. | plumbing | - | #484 (the tick skips filing when an open issue has the same task marker) |
| all campaigns | A tick's merge was refused while a required check was still in progress. | plumbing | - | #484 (a refused merge with a check in progress waits) |
| all campaigns | Untracked runner files were left in the checkout. | plumbing | - | #484 (checked) |
| records | Decisions were merged but still said `proposed`. | plumbing (records) | - | #509 |
| 0013 s1 (#451), 0014 s1 (#457) | No pull request 12 hours after the plan, and the builds were never started again: the build of #484 skipped its verify and publish jobs without saying so. | plumbing | 0.7 each, after 12 hours without a pull request | #502 (the tick restarts a stalled build) |
| 0014 s1 (#457), 0013 s1 (#451) | The rebuilds failed on a test another pull request had broken on main (`explore/0013_objects_main.py` called `pyfixest.fepois`; #476 and #479 merged against an older main). | plumbing | 21.9 (0014), 21.8 (0013) | #485 (the fix on main), #502 (red-main pause), decision 0021 (waiting for main, #511 and #512) |
| 0015 (#482) | A review must-fix item contradicted a Done-when item. | spec | - | #486, then decision 0021 |
| 0015 (#482) | A closed pull request blocked a newer plan. | plumbing | - | session E1's #514 |
| 0013, 0014 close-outs (#507, #508) | Two close-outs ran at once: both gave new notes the ids N008 to N010, and they conflicted in `research/agent-notes.md` and `research/lessons.md`. | plumbing | - | #515 (one close-out at a time, note ids chosen by the tick) |
| 0008 s9 | The planner asked for clarification on a thin draft. | spec | 16.8 | no harness change; note N004 |
| 0009 s5 | Data edge cases broke the build twice. | agent | - | decision 0016 (#434: the repair sees the failure; bounded data rules) |
| 0010, 0012 | Design choices killed the campaigns. | design | - | none needed |
| 0011 | Fork proposals were refused for citing only a contract. | spec | - | #435 (fork evidence files) |

## 2026-11-30: campaign 0015 (What allied towns get: amendment money by instrument and by the declared use of Pix)

Written by the campaign tick from the close-out's categorised friction facts. 1 plumbing stop, 13.2 hours lost.

| Step | Stop | Cause | Hours lost |
| --- | --- | --- | --- |
| s6 | block | a pull request was closed without merging: PR #483 was closed without merging | 13.2 |

## 2026-11-30: campaign 0016 (Did legislators' budget power end the incumbency curse? Seat holders' vote share and the mayor's party winning again, 2016 and 2020)

Written by the campaign tick from the close-out's categorised friction facts. No plumbing stop.

## 2026-11-30: campaign 0017 (Why did the incumbency curse reverse in 2020? Rivals to amendment money (race type, the pandemic cohort, the campaign fund) and a like-for-like Klasnja-Titiunik check)

Written by the campaign tick from the close-out's categorised friction facts. No plumbing stop.

## 2026-11-30: a review that could not run (found by hand, not by the tick)

Not in campaign 0015's close-out section above: the tick posted no block for it, which is the fault.

| Campaign and step | What stopped | Category | Hours lost | Fixed by |
| --- | --- | --- | --- | --- |
| 0015 s6 (#482, #513) | CI passed on #513, but every Agent review run stopped in its guard: GitHub's activity log for `agent/issue-482` still held the deletion of #483's branch. The guard posts nothing on the PR, so the step showed "in review" and nothing was "Waiting on you". | plumbing | 149 | #522 (review stall block; fresh build branch names) |
| 0015 close-out (#520) | Three tests from #515 pinned main's notes, Scoreboard and failure log as they were before any close-out, so the close-out's build failed them twice. | plumbing | 1.3 | #523 (the tests check the rules, not main's old state) |

## 2026-12-03: campaign 0018 (Same show, different price: does the gap in fees Paraná towns pay for the same artist follow election incentives, unmonitored money or buyer capacity?)

Written by the campaign tick from the close-out's categorised friction facts. No plumbing stop.

## 2026-12-04: campaign 0020 (Shows before the three-month cutoff: does the electoral timing rule move Paraná towns' show spending earlier in election years, or add to it?)

Written by the campaign tick from the close-out's categorised friction facts. 1 plumbing stop, 1.2 hours lost.

| Step | Stop | Cause | Hours lost |
| --- | --- | --- | --- |
| s9 | block | the agent review gave no verdict (its guard refused the branch, or it never ran): the agent review of 8af83ed10429 ended 'failure' without a verdict (run 47252022696) | 1.2 |

## 2026-12-04: campaign 0022 (Brokers on the ballot: do health-service-claim candidacies ('Zé da Ambulância') fall after a SAMU 192 ambulance is based in town?)

Written by the campaign tick from the close-out's categorised friction facts. 1 plumbing stop, 3.4 hours lost.

| Step | Stop | Cause | Hours lost |
| --- | --- | --- | --- |
| s7 | block | the agent review gave no verdict (its guard refused the branch, or it never ran): the agent review of f79c9dcf686e ended 'failure' without a verdict (run 47233885033) | 3.4 |

## 2026-12-04: campaign 0023 (Does political power grow churches? Close races of Pentecostal-party mayors and religious-titled councillors, and religious establishments opened in the term)

Written by the campaign tick from the close-out's categorised friction facts. No plumbing stop.

## 2026-12-04: campaign 0026 (Pentecostal mayors and culture: close races of PRB/Republicanos or PSC finalists and the culture share of municipal spending over the term)

Written by the campaign tick from the close-out's categorised friction facts. No plumbing stop.

## 2026-12-04: campaign 0019 (Landowners in office: do mayors who own rural land collect less rural land tax? Close races 2012-2020, gate first)

Written by the campaign tick from the close-out's categorised friction facts. 1 plumbing stop, 1.5 hours lost.

| Step | Stop | Cause | Hours lost |
| --- | --- | --- | --- |
| s7 | block | the agent review gave no verdict (its guard refused the branch, or it never ran): the agent review of bdf511ac3519 ended 'failure' without a verdict (run 47320438012) | 1.5 |

## 2026-12-04: campaign 0024 (Smoke and green platforms: did candidates with environmental platforms filed before the September 2024 smoke gain votes where the smoke was thicker?)

Written by the campaign tick from the close-out's categorised friction facts. No plumbing stop.

## 2026-12-05: campaign 0028 (Shows in January-April of an election year: is Paraná towns' early rise in show payments Carnival, or spending moved ahead of the May fiscal rule?)

Written by the campaign tick from the close-out's categorised friction facts. No plumbing stop.

## 2026-12-06: campaign 0027 (Brokers on the ballot, follow-up: do health-claim candidacies fall after a SAMU base, once towns served from next door are dropped, in shares and in counts?)

Written by the campaign tick from the close-out's categorised friction facts. 1 plumbing stop, 16.9 hours lost.

| Step | Stop | Cause | Hours lost |
| --- | --- | --- | --- |
| s7 | block | the agent review gave no verdict (its guard refused the branch, or it never ran): the agent review of 32c08de0823e ended 'failure' without a verdict (run 47419731102) | 16.9 |

## 2026-12-06: campaign 0032 (Paper 1 W2 (post hoc): does the money explain the reversal? Where amendment money weighs more in the town budget, did the mayor's party's re-election rise more after 2015?)

Written by the campaign tick from the close-out's categorised friction facts. No plumbing stop.

## 2026-12-06: campaign 0033 (Paper 1 W4: did rapporteur (RP9) money end the incumbency curse? The 2020 cohort's jump against the RP9 money its town hall got)

Written by the campaign tick from the close-out's categorised friction facts. No plumbing stop.

## 2026-12-07: campaign 0035 (Do towns adopt disaster-prevention tools after extreme rain? MUNIC instruments 2013-2025 against CHIRPS shocks (rules set after seeing; never for registration))

Written by the campaign tick from the close-out's categorised friction facts. No plumbing stop.

## 2026-12-07: campaign 0034 (The ban on paid shows before elections, in seven new states: does it cut town show payments or move them earlier, in municipal and in general election years? (post hoc))

Written by the campaign tick from the close-out's categorised friction facts. No plumbing stop.

## 2026-12-08: campaign 0037 (Do allied towns get their deputy's money as Pix rather than tied transfers? The close-race jump in Pix minus tied, cycles B and C (post hoc))

Written by the campaign tick from the close-out's categorised friction facts. No plumbing stop.

## 2026-12-08: campaign 0038 (Credit claiming on the floor: do federal deputies name the base towns their amendment money reaches?)

Written by the campaign tick from the close-out's categorised friction facts. No plumbing stop.

## 2026-12-08: campaign 0036 (Disasters in the base: do federal deputies name, pay and win votes in their base towns after extreme rain?)

Written by the campaign tick from the close-out's categorised friction facts. No plumbing stop.

## 2026-12-08: campaign 0039 (Claiming the secret budget: do federal deputies name the base towns whose town hall got rapporteur (RP9) money?)

Written by the campaign tick from the close-out's categorised friction facts. No plumbing stop.

## 2026-12-08: campaign 0040 (Money for mayors who can run: do federal deputies pay their base towns more in the municipal election year when the mayor is eligible for re-election?)

Written by the campaign tick from the close-out's categorised friction facts. No plumbing stop.

## 2026-12-08: campaign 0041 (Does Pix money buy the works it declares? Town spending on the official functions of visible Pix plans, 2020-2024)

Written by the campaign tick from the close-out's categorised friction facts. No plumbing stop.

## 2026-12-08: campaign 0042 (Is allied towns' extra Pix paid in the deputy's own election year? The close-race jump in election-year minus prior-year Pix, cycles B and C (post hoc))

Written by the campaign tick from the close-out's categorised friction facts. No plumbing stop.

## 2026-12-08: campaign 0043 (Does the weather vote? Extreme rain or drought in the year before a municipal election and the mayor's party keeping the town, 2008-2024)

Written by the campaign tick from the close-out's categorised friction facts. No plumbing stop.

## 2026-12-08: campaign 0044 (Do towns rebuild after extreme rain? Spending on public safety, urban works, housing, sanitation and transport in the shock year, 2019-2024)

Written by the campaign tick from the close-out's categorised friction facts. No plumbing stop.

## 2026-12-18: campaign 0045 (Do allied towns get more of the deputy's Pix before the mayor's re-run? The close-race jump in January 2023 to September 2024 Pix, cycle B (post hoc))

Written by the campaign tick from the close-out's categorised friction facts. No plumbing stop.

## 2026-12-19: campaign 0046 (Lame-duck money: do federal deputies who lost re-election stop paying their base towns in the year after the vote, 2014 and 2018 terms?)

Written by the campaign tick from the close-out's categorised friction facts. No plumbing stop.

## 2026-12-19: campaign 0048 (AI-written platforms: what share of the 2024 mayoral platforms did language models write, and did the gap between candidates narrow?)

Written by the campaign tick from the close-out's categorised friction facts. No plumbing stop.

## 2026-12-20: campaign 0047 (When the money lands: is the unmonitored real spent through procurement waivers? Town-month commitments by procurement mode after Pix payments, 2020-2025)

Written by the campaign tick from the close-out's categorised friction facts. No plumbing stop.
