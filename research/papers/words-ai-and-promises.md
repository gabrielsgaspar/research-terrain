# Words: AI-written platforms, and promises against budgets

Dossier of the scout run of 2026-12-19 (issue #1036). Kept current by the
scout planner. Every number here must come from a run record on main; where
there is none yet, the line says "no record".

## Paper A: did language models write the 2024 platforms? (idea 0050)

**Question.** What share of the 2024 mayoral platforms was written by a
language model, who used it, and did it narrow the gap between candidates?

**Why an outside economist would care.** A platform is the costly written
signal of politics. Labour papers show language models erase the signal in
costly writing; nobody has measured this for political supply, and Brazil
has a mandatory document for every candidate with a clean before.

**Where it stands (2026-12-19). Not yet a paper.** Everything below is on
the exploration half; nothing is a finding. Records are under
`research/explore-runs/0050/`: gate `50516518214`, main `50519013484`,
style follow-up `50526733729`, bound follow-up `50536215622`. The two
follow-ups are post hoc: they were written after the main run was read.

| Result the paper needs | State | Record |
| --- | --- | --- |
| Platform language was stable before chat models | shown: gerunds per 1,000 words 15.82 (2016) and 15.91 (2020); 14 words confirmed as rising by more than 0.01 of chunks, led by "que", "por", "pandemia" | `50526733729` |
| It shifted in 2024 toward the way chat models write | tentative, post hoc: gerunds 18.01 in 2024, a break of 2.01 (SE 0.19) from the earlier line; 84 words confirmed on held-out towns, led by "implementar", "promovendo", "garantindo"; largest rise 0.073 of chunks against 0.036 in the placebo | `50526733729` |
| At least what share of platforms changed | tentative, post hoc: lower bound 0.101 (0.092 to 0.116) from gerund forms, against 0.037 (0.027 to 0.052) in the placebo; 0.317 against 0.202 from the excess-word index. It bounds "written differently", whatever the cause | `50536215622` |
| The change is due to language models and not to templates, consultants or fashion | **missing** | needs a reference that matches what candidates used: 2020 platforms rewritten by 2024-era models of several providers |
| A reference-based share | the pre-set reading is "against": 0.006 (0.005 to 0.007) against a bar of 0.10; with style markers only, 0.006. The reference (Claude models, written from prompts in 2026) passed its own validation (placebo 0.004, recall 1.000, mixture error 0.022) but does not match the platforms | `50516518214`, `50519013484`, `50526733729` |
| Who uses it | tentative, post hoc: no gradient by schooling. Gerund-heavy platforms: 10.6% without a degree, 11.3% with one (term -0.007, SE 0.009); bounds 0.102 and 0.102 | `50526733729`, `50536215622` |
| Levelling of platform length | untested: MDE 0.073 against 0.059; term 0.018 (SE 0.026); the 2016-2020 placebo is not clean (-0.056, SE 0.026) | `50516518214`, `50519013484` |
| Sameness across towns, local content | shown, descriptive: similarity rises every year (0.387, 0.436, 0.465) with no break above trend in 2024 (-0.020, SE 0.002); town-name mentions flat | `50519013484` |
| Votes | untested by design: the paper MDE is 0.10 against 0.02 worth knowing | idea 0050, "Power" |
| Confirmation half | missing | needs a build with a sealed half, a registration and Gabriel's unblinding |

**What a registration should fix, learned from the exploration half.** The
gerund rule and the split excess-word count, with the 2016-2020 placebo,
are the measures that held up. Both can be registered as written and run
once on the confirmation half. The reference-based share should not be
registered with the current reference.

**Closest work.** Liang et al. (2025) for the measure in other texts;
Kobak et al. (2025) for excess vocabulary; Galdin and Silbert (2025) for
the economics. No paper found on platforms. Citations rest on abstracts
and snippets; the PDFs were not opened.

**Honest weak points.** The shift is modest and the cause is not
identified. The economics the idea hoped for (levelling, who adopts,
sameness) shows nothing so far, so what exists is a descriptive fact about
language, not yet a result about political competition. Two pre-years only.

## Paper B: do promises become budgets? (idea 0051)

**Question.** In close races, does the budget move toward the winner's
stated priorities and away from the loser's?

| Result the paper needs | State | Record |
| --- | --- | --- |
| The Le Pennec and Ferraz draft does not already do this | missing | only Gabriel can get and read it |
| A label-free emphasis measure that tracks budgets | **failed** its rule: rank correlation 0.061, minimum 0.10. Official words only; by function from -0.06 to 0.25 | `research/explore-runs/0051/50568690335.md` |
| Power on the placebo outcome | passed: MDE 0.074 with races of 2020, 0.053 projected with both years, limit 0.08. Placebo b -0.047 (SE 0.026), interval -0.099 to 0.004 | same record |
| The transmission estimate | missing | no record |

**Planner's view.** Not yet. A working paper by senior authors uses the
same corpus for the same question; the open ground is the causal contrast
only, and rigid budgets make a small effect likely. After the pre-check of
2026-12-20: the design has the power, the word list does not have the
validity. By the rule set before the run, the reading is stop.

## Log

- 2026-12-19: both ideas filed; campaign 0048 filed for A.
- 2026-12-19: campaign 0048 ran (build, gate passed, main). Pre-set reading: against.
  The planner does not trust the measure for models other than Claude and files a
  post hoc follow-up script.
- 2026-12-19: two post hoc follow-ups ran (style, bound). The wording shifted in 2024
  with a clean placebo; the cause and the economics are open.
- 2026-12-20: idea 0050 parked; its matched-reference step is written with a stop rule
  and not run. Idea 0051's pre-check ran (50568690335): powered, validity failed, stop.
- 2026-12-20: idea 0051 marked dead by its own validity rule, on Gabriel's go-ahead.
