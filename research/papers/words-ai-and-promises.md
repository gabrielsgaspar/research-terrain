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

| Result the paper needs | State | Record |
| --- | --- | --- |
| The reference-based measure reads zero where the truth is zero | shown (exploration half): share 0.004, flags 0.028 | `research/explore-runs/0050/50516518214.md` |
| It finds model text and recovers known shares | shown, but only for text like the reference (Claude, written from prompts): recall 1.000, largest mixture error 0.022 | same |
| It finds text by the models candidates used in 2024 | **missing, and this is the weak point** | needs a reference from other model families |
| The 2024 share against 0.10 | pre-set reading "against": 0.006 (0.005 to 0.007). Not informative about other models | `research/explore-runs/0050/50519013484.md` |
| Excess vocabulary, no reference | tentative, post hoc: 100 words rise by more than 0.01 of chunks in 2024 against 30 in the placebo; the leaders are style words ("promovendo", "garantindo", "implementar") | same |
| The same, measured cleanly (split by towns; style-only markers; gerund rate) | missing | `explore/0050_aitext_style.py`, not yet run |
| Who uses it | missing (the flags of the main run are mostly drift) | |
| Levelling | untested: MDE 0.073 against 0.059; term 0.018 (SE 0.026) | both records |
| Sameness across towns | shown, descriptive: similarity rises every year, no break above trend in 2024 (-0.020, SE 0.002) | main record |
| Votes | untested by design | idea 0050, "Power" |
| Confirmation half | missing | needs a build with a sealed half and Gabriel's unblinding |

**Closest work.** Liang et al. (2025) for the measure in other texts;
Galdin and Silbert (2025) for the economics. No paper found on platforms.
Citations rest on abstracts and snippets; the PDFs were not opened.

**Honest weak points.** The reference is Claude-written, so the share is a
lower bound if candidates' models write differently. Two pre-years only.
Adoption is chosen, so "who" and "votes" are descriptive.

## Paper B: do promises become budgets? (idea 0051)

**Question.** In close races, does the budget move toward the winner's
stated priorities and away from the loser's?

| Result the paper needs | State | Record |
| --- | --- | --- |
| The Le Pennec and Ferraz draft does not already do this | missing | only Gabriel can get and read it |
| A label-free emphasis measure that tracks budgets | missing | no record |
| Power on the placebo outcome | missing | no record |
| The transmission estimate | missing | no record |

**Planner's view.** Not yet. A working paper by senior authors uses the
same corpus for the same question; the open ground is the causal contrast
only, and rigid budgets make a small effect likely.

## Log

- 2026-12-19: both ideas filed; campaign 0048 filed for A.
- 2026-12-19: campaign 0048 ran (build, gate passed, main). Pre-set reading: against.
  The planner does not trust the measure for models other than Claude and files a
  post hoc follow-up script.
