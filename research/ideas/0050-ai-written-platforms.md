---
id: "0050"
title: "Did language models write the 2024 mayoral platforms, and did they level the field?"
status: parked
created: 2026-12-19
updated: 2026-12-20
datasets:
  - tse_platforms
  - platform_docs
  - tse_candidates
  - tse_results
  - municipalities
kill_criteria:
  - "Coverage (gate, k1): fewer than 4,500 exploration-half platforms with at least 300 tokens in 2016 or in 2020. Set 2026-12-19 knowing only the counts of platforms with text (6,324 and 7,636 candidacies with votes, culture_war_races manifest), not their lengths. Decided by the planner under Gabriel's delegation of 2026-12-03 (extended 2026-12-05 and 2026-12-07)."
  - "Reference (gate, k2): fewer than 200 of the model-written reference documents are long enough to use (100 tokens). Same date and delegation."
  - "Truth zero, share (gate, k3): with 2016 as the human reference, the mixture share alpha of the 2020 platforms is above 0.05 (half the bar of 0.10). Four years of ordinary change in language would then pass for model-written text. Set before any platform was scored. Same date and delegation."
  - "Truth zero, flags (gate, k4): with the 2016 fit and its threshold, more than 0.05 of the 2020 platforms are flagged. Same date and delegation."
  - "Truth one (gate, k5): fewer than 0.80 of the held-out model-written reference documents are flagged by the 2020 fit. Same date and delegation."
  - "Known mixtures (gate, k6): for 2020 chunks mixed with held-out reference chunks at 5%, 10% and 25%, the largest absolute error of the estimated share is above 0.05. Same date and delegation."
  - "Against the idea (main, k7): the 95% interval (town bootstrap) of the 2024 mixture share alpha lies below 0.10: language models wrote less than a tenth of the text of the 2024 platforms. Same date and delegation."
  - "Any share, interval or flag rate a rule reads is not a finite number (the library rule `finite`)."
related: ["0016", "0020", "0023", "0024"]
---

# 0050: Did language models write the 2024 mayoral platforms?

Scout run of 2026-12-19 (issue #1036), theme "words". Decided by the planner
under Gabriel's delegation of 2026-12-03 (extended 2026-12-05 and
2026-12-07) and his words of 2026-12-19: "I want to run a parallel session
to test other ideas."

## Claim

Every mayoral candidate in Brazil must file a written platform (proposta de
governo) with the electoral court. The 2024 election was the first after
chat models became free and good at Portuguese. If the claim is right:

1. A material share of the text of the 2024 platforms, at least a tenth,
   was written by a language model. The platforms of 2016 and 2020 are a
   clean before: their true share is zero.
2. The candidates for whom writing is most costly use it most, and the gap
   in platform length between candidates with and without a college degree
   narrows in 2024.
3. Platforms become more alike across towns and carry less local content.

## Why economists would care

A platform is the costly written signal of politics, like a cover letter in
hiring. The labour papers find that language models erase the signal in
costly writing and compress quality from below; this asks the same of
political supply, for the universe of candidates in a mandatory document,
where the reader is the voter. If the gap between well- and poorly-resourced
campaigns' documents closes, the written platform stops being a barrier to
entry; if every town gets the same text, local politics loses local content.

## Prediction

Written on 2026-12-19, before any platform was scored and before the build
that holds the 2016 texts existed.

- **Share.** The mixture share alpha of 2024 is above 0.10, and the
  2016-to-2020 placebo is near zero. The main run reads the 95% interval of
  alpha against the bar of 0.10: above it supports the claim, below it
  counts against it, across it is undecided.
- **Who.** Flagged shares are higher for candidates without a college
  degree, in small towns and outside the largest parties. Descriptive: the
  candidates chose.
- **Levelling.** The no-college x 2024 term on ln(words) is positive (the
  gap closes) by at least a quarter of the 2020 gap. An interval inside
  minus to plus a quarter of the gap counts against levelling.
- **Sameness.** Similarity to other towns' platforms rises above the
  2016-2020 trend in 2024, and mentions of the town's own name fall below
  it. Descriptive.
- **Votes.** No prediction that can be tested with power; see "Votes".

## Closest work

Literature check of 2026-12-19 (web and Consensus searches by a worker;
arxiv.org and PubMed were outside the session's network, so every item
below rests on abstracts, search snippets and two GitHub READMEs read
directly; none is in `research/references/` yet; numbers must be checked
against the PDFs before they are cited in a paper).

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| The share of model-written text in election platforms or manifestos, any country | new, as far as found | no paper found on 2026-12-19; on Brazil only legal work on TSE Resolução 23.732/2024 and journalism |
| The share of model-written text in institutional writing | published, other texts | Liang et al. (2025), "The Widespread Adoption of Large Language Model-Assisted Writing Across Society": consumer complaints, press releases, job posts, UN releases |
| Model-written text in parliaments | preprints, other texts | Suvanto, McGlinchey, Barclay and Wahde (2026): Swedish motions and UK statements, a classifier trained on rewrites |
| Model-made content in campaigns | preprint, other media | Gueorguieva, Tran and Weber (2026): US campaigns; challengers use it more than incumbents |
| Language models compress writing quality and weaken writing as a signal | published or circulating, labour and science | Galdin and Silbert (2025), freelance proposals; Cui, Dias and Ye (2025), cover letters; Wiles, Munyikwa and Horton (2025), resumes; Kusumegi et al. (2025), science; Shin, Kim and Shin, consumer complaints |
| Model help makes content more alike | published, experiments | Doshi and Hauser (2024); Padmakumar and He (2024) |
| The same in political supply, tied to candidates' traits from administrative records and to votes | new, as far as found | this idea |

Methods: Kobak, González-Márquez, Horvát and Lause (2025, *Science
Advances*), excess vocabulary; Liang et al. (2024, ICML), the mixture share.
Closest paper: Liang et al. (2025).

**The strongest objections, and the answer each gets here.**

1. *Templates, consultants and copy-paste already made platforms alike.*
   The 2016-to-2020 placebo measures everything that is not a language
   model: it must be near zero (k3, k4).
2. *Two earlier points, and 2020 is a Covid year.* The scorer uses only
   words the model reference over-uses, never words that humans use and
   models do not, so Covid words leaving in 2024 cannot raise the share.
   The excess-vocabulary count is printed with both a trend and a flat
   counterfactual, next to its placebo.
3. *There is no list of Portuguese marker words.* The markers are chosen
   by code from a reference corpus written by models, and the words of the
   prompts that produced that corpus are never markers.
4. *The reference depends on the model and the prompt.* True; see
   "Limits". The excess-vocabulary measure needs no reference at all.
5. *Adoption is chosen.* Everything about who adopts and how they fare is
   reported as descriptive. Only the levelling contrast uses a
   predetermined trait, with a pre-trend placebo.

## Measure

No hand label and no model label of any platform is used (decision 0022).
The logic is in `src/terrain/aitext.py`, with tests.

- **Unit.** Text is cut into chunks of 100 tokens (words of three letters
  or more, lower case, accents removed). A word's frequency is the share
  of chunks that contain it, so long and short platforms are comparable.
  A platform needs 300 tokens to be scored.
- **Model-written reference.** `data/reference/ai_platform_reference.jsonl`:
  240 platforms and platform sections written on 2026-12-19 by four Claude
  models (60 each) from 240 prompts a candidate or an aide might type,
  drawn by a seeded grid over 16 made-up towns, town size, region, profile
  and themes. The models saw no platform and no data. Each line keeps its
  prompt. Half the documents fit the measure, the other half test it.
- **Markers.** Words in at least 2% of the reference chunks and at least
  twice as frequent there as in the human reference year. Words of the
  prompts are never markers.
- **Mixture share** (Liang et al.). The target year's chunks are a mixture
  (1 - alpha) human + alpha model over the markers; alpha by maximum
  likelihood, with a 95% interval from redrawing towns.
- **Flags.** A platform is flagged when its mean chunk log-likelihood
  ratio is above the 99th percentile of the human reference year's
  platforms of similar length (five length bins, fixed in the code: a
  short platform's mean is noisier, and one threshold would flag short
  platforms more often whoever wrote them). The flagged share is corrected for the placebo's false positive rate and
  the recall (Rogan and Gladen).
- **Excess vocabulary** (Kobak et al.). Words whose 2024 frequency exceeds
  the counterfactual by more than 0.01 or by a factor above 2; the
  counterfactual is the 2016-2020 trend (Kobak's rule) and, beside it, 2020
  flat. A set of excess words is chosen on half the towns and its excess is
  measured on the other half, so the selection does not inflate it.

**Validation without hand labels.**

- Truth zero: fit on 2016, read 2020. This is the same four-year step as
  fitting on 2020 and reading 2024, in years with no chat model.
- Truth one: the held-out half of the reference.
- Known mixtures at 5%, 10% and 25%.

## Design

Exploration half only (decisions 0001 and 0011). Mayoral candidacies of the
ordinary elections of 2016, 2020 and 2024 with a platform that has
extractable text.

- **Gate** (`explore/0050_aitext_gate.py`): reads 2016, 2020 and the
  reference only. It never opens the 2024 file. Rules k1 to k6.
- **Main** (`explore/0050_aitext_main.py`): refits the measure exactly as
  the gate did, then reads 2024.
  - A. The share (alpha, flags, excess vocabulary), each beside its
    placebo. Rule k7.
  - B. Who: flagged shares by schooling, sex, age (50 or more), party size
    (the five parties with the most mayoral candidacies) and town size
    (below the median of votes for mayor), and one linear probability
    model. Descriptive.
  - C. Levelling: `ln(words) ~ no_college + no_college x 2024 | town +
    year` over 2020 and 2024, errors clustered by town. The placebo is the
    same model over 2016 and 2020.
  - D. Sameness and local content: each platform's mean TF-IDF cosine
    similarity to the platforms of other towns in its year (words and
    weights fitted on 2020 and used for all three years), and mentions
    of its own town's name per 1,000 words; `outcome ~ t + y2024`, so the
    term is 2024 against the 2016-2020 line. Descriptive.
  - E. Votes: see below.

Not in the design, because no derived dataset holds it per candidacy:
incumbency (the candidate file has `st_reeleicao` only to 2016), first-time
candidates (needs a CPF link, never done in an explore script) and campaign
receipts (the receipts file is raw). Party size stands in for campaign
money: the public campaign fund is shared out by party.

## Power (R-POWER)

Smallest effect worth knowing first, then the MDE (80% power, 5%
two-sided), from counts only. No platform has been scored.

- **Share.** Worth knowing: 0.10 of the text (planner's choice: Liang et
  al. report shares of 0.10 to 0.24 in other institutional writing by 2024;
  below 0.10 the levelling and sameness questions have little to work
  with). Counts: 6,818 exploration-half 2024 platforms with text among
  candidacies with votes (`data/manifests/build/culture_war_races.json`).
  A share of platforms has an SE of at most sqrt(0.25 / 6,818) = 0.0061;
  doubled for town clustering and uneven lengths, 0.0121; MDE 0.034,
  against 0.8 x 0.10 = 0.08. **Passes.** The gate's placebo interval and
  the main run's bootstrap interval show the realised precision.
- **Levelling.** Worth knowing: a quarter of the 2020 gap in ln(words)
  between candidates with and without a college degree (planner's choice:
  with a tenth to a quarter of platforms model-written, closing a quarter
  of the gap is the most a full catch-up by adopters could do). The gap
  and the SD of ln(words) are not in any record, so the MDE cannot be
  computed from counts. For scale: with about 3,400 platforms a cell and
  an SD of 1 log point, the SE of the contrast is about 0.034 and the MDE
  0.094; that passes only if the gap is above 0.47 log points.
  **Not settled on paper.** The gate computes it from the 2016-2020 fit
  (the same model, the placebo term's SE) and writes `levelling.powered`.
  No rule stops the campaign on it: if it is 0, the main run prints the
  levelling term with the reading "untested".
- **Votes.** Worth knowing: 2 points of the round-1 vote share (planner's
  choice: about a tenth of the spread of mayoral vote shares; anything
  smaller changes few races). The only variation that is not the
  candidate's own choice is a predetermined trait that predicts adoption
  (schooling) x 2024. With about 7,000 candidacies a year, a vote-share SD
  near 0.2 and race effects, the reduced form's SE is about 0.007 and its
  MDE 0.019. Divided by a first stage of 0.2 (a 20-point gap in adoption
  by schooling would be large), the MDE on the effect of a model-written
  platform is 0.10, five times the effect worth knowing. **Fails.** The
  main run prints the reduced form, its placebo, the first stage and the
  implied MDE, and reads it "untested" unless the realised MDE is below
  0.8 x 0.02. The vote effect is untested, and this file says so.

## Not post hoc

No record on main compares platforms across years by wording, length or
similarity. Ideas 0020, 0023 and 0024 read platform segments for climate
and culture-war content; none read the 2024 texts against earlier years.
No number of this idea existed when the rules were written: the build
`platform_docs` is added by the same pull request as this file.

## Limits

- **The reference is written by Claude models.** Candidates in 2024 most
  likely used other chat models. Marker words differ across model
  families, so the recall measured on the reference may overstate the
  recall on what candidates used, and the share is then a lower bound.
  The excess-vocabulary measure does not depend on the reference.
- **Generated, not rewritten.** The reference was written from prompts. A
  reference made by rewriting old platforms (true share one, same content)
  needs a model to read platform text, which this cloud session could not
  do: it has no data access. It is an owner step for a later run
  (decision 0018: exploration-half texts only).
- **The interval of the share** redraws towns of the year read. It does
  not carry the sampling error of the marker frequencies (240 reference
  documents), so it is somewhat too narrow.
- **Light edits are missed** (Liang et al.): the share is of text
  substantially written by a model.
- **Scanned platforms have no text**: 15% of the 2016 platforms, 9% in
  2020, 7% in 2024 (idea 0024's counts).
- Nothing on the exploration half is a finding. `platform_docs` has no
  confirmation-half output; a registration needs its own build.

## Data needed

- `tse_platforms` (2016, 2020 and 2024 acquires, on main).
- `platform_docs` (new build, this pull request): exploration-half
  platforms as whole texts, three years. No sealed folder.
- `tse_candidates`, `tse_results`, `municipalities` (built).
- `data/reference/ai_platform_reference.jsonl` (this pull request).

## What would kill it

- The placebo fails (k3 or k4): ordinary change in platform language over
  four years is as large as the signal looked for. The measure would need
  a narrower marker set, or the idea is parked.
- The share is below 0.10 with a tight interval (k7): candidates did not
  hand their platforms to language models in 2024. That is itself a fact
  worth one paragraph, and the levelling and sameness questions end.

## Status

- 2026-12-19: exploring. Campaign 0048 filed with this file, the build,
  the reference corpus and both explore scripts in one pull request,
  because the scout session cannot merge and cannot read data: one merge
  by Gabriel starts the build and both runs.
- 2026-12-19: dead, the recommendation of campaign 0048's close-out report (`research/campaigns/0048-ai-written-platforms/report.md`); Gabriel accepts it by approving this pull request. The gate survived and the main run found a 2024 mixture share of 0.006 (95% interval 0.005 to 0.007), below the bar of 0.1, so k7 was met; levelling and votes read untested.

- 2026-12-19: campaign 0048 ran. Gate passed (run 50516518214). Main run
  50519013484: the 2024 share is 0.006 (0.005 to 0.007), read **against**
  the bar of 0.10 by the rule set before the run (kill criterion k7 met).
  The planner's caveat, written after the run: the measure finds text
  like the reference (Claude models, written from prompts in 2026) and
  has not been shown to find text by the models candidates used in 2024.
  The same record's reference-free block shows 100 words rising by more
  than 0.01 of chunks in 2024, against 30 in the placebo, led by style
  words ("promovendo", "garantindo", "implementar"). That is post hoc.
  `explore/0050_aitext_style.py` measures it cleanly; it is not a test.
  Status left at exploring for Gabriel to decide.

- 2026-12-20: **parked**, on Gabriel's instruction of 2026-12-20 to follow
  the scout's recommendation. This replaces the "dead" the close-out
  report of campaign 0048 wrote above: the campaign is done and its
  verdict stands, but the idea keeps one written way back. The verdict of the rule set before the run
  is recorded as it fell: **against** (kill criterion k7 met: the 2024
  share is 0.006, 95% interval 0.005 to 0.007, below the bar of 0.10; run
  50519013484). It is not marked dead, for one stated reason: the measure
  behind that verdict was validated only on text of the same kind as its
  reference, so the verdict says little about text by the models
  candidates used. Two post hoc runs (50526733729, 50536215622) show a
  shift in wording in 2024 with a clean 2016-2020 placebo: gerunds per
  1,000 words 15.82, 15.91, 18.01; a lower bound of 0.101 (0.092 to 0.116)
  on the share of platforms written differently, against 0.037 in the
  placebo. Post hoc results do not override the pre-set verdict. One step
  can reopen the idea: a matched reference (2020 exploration-half
  platforms rewritten by 2024-era models of several providers), with its
  own stop rule fixed before it runs. If that step fails its rule, the
  idea is dead.

## Log

- 2026-12-19: scout run issue #1036; dossier
  `research/papers/words-ai-and-promises.md`.
- 2026-12-20: the one step that can reopen the idea is written, not run:
  `scripts/aitext_matched_reference.py` (local, Gabriel's keys, makes the
  matched reference) and `explore/0050_aitext_matched.py`. The stop rule
  is in the explore script's opening text, fixed before the reference
  existed: three checks of the measure (truth zero at most 0.02; known
  mixtures within 0.05; a model the fit never saw within 0.05), then
  "reopen" only if the 95% interval of the 2024 excess lies above 0.03.
  Anything else closes the idea for good.
