---
id: "0020"
title: "Do disasters put adaptation on the ballot? What mayoral platforms promise after floods, landslides and droughts"
status: parked
created: 2026-12-03
updated: 2026-12-04
datasets:
  - tse_platforms
  - platform_segments
  - tse_candidates
  - tse_results
  - municipalities
  - ibge_population_annual
  - mayor_incumbency_panel
  - chirps_monthly
  - rain_exposure
  - platform_adaptation
kill_criteria:
  - "Coverage (k1): under 85% of exploration-half mayoral platforms have extractable text in either cycle, 2020 or 2024; a platform is a filed PDF, so the denominator is candidacies with at least one PDF (decided by the planner under Gabriel's delegation of 2026-12-03; the reading was chosen on 2026-12-04 after the coverage counts were seen)."
  - "Measure quality (k2): the classifier's cross-validated macro-F1 on four groups (ADAPT_SPECIFIC; ADAPT_GENERIC and RELIEF; ENV_OTHER; NONE) is under 0.80, or two-pass Cohen's kappa on the codebook's classes is under 0.70; ADAPT_SPECIFIC's own F1 is reported with no kill rule (decided by the planner under Gabriel's delegation of 2026-12-03; changed from macro-F1 on the five classes before any label, because ADAPT_GENERIC and RELIEF are expected to be rare)."
  - "Power (k3): the minimum detectable effect on the adaptation-specific share of segments is above 25% of its mean, computed from design counts and the measure's spread in never-exposed towns, with no exposed-town outcome read (decided by the planner under Gabriel's delegation of 2026-12-03)."
related: ["0018"]
---

# 0020: Do disasters put adaptation on the ballot?

## Claim

After a town is hit by extreme rainfall or drought in the four years
before a municipal election, mayoral candidates commit to adaptation in
the platforms they file with the TSE, and they do it specifically
(drainage, slope containment, early warning, Defesa Civil, water
security, relocation), not only as relief or reconstruction. Candidates
who promise specific adaptation win more votes in hit towns than in
others.

## Prediction

Written before any platform or vote was read.

- Supply: the adaptation-specific share of a platform's segments rises in
  towns exposed in the four years before the election, against the same
  town in another cycle (town and cycle fixed effects).
- Relief, not prevention: voters reward relief more than preparedness
  (Healy and Malhotra 2009), so the reconstruction/relief share may rise
  more than the specific-adaptation share. A rise in relief only, with no
  rise in specific adaptation, counts against the "adaptation on the
  ballot" claim.
- Demand: the vote share of candidates who promise specific adaptation is
  higher in exposed towns than in unexposed ones. No difference counts
  against it.
- A null on supply in both cycles, with the measure passing k1 and k2 and
  k3 passing, counts against the idea.

## Why economists would care

- Political supply of public goods after shocks: whether office-seekers
  answer a salient local risk with prevention (a public good with
  delayed, invisible returns) or with relief (visible, targeted).
- Healy and Malhotra (2009, APSR): voters reward relief spending, not
  preparedness. Filed platforms let us see the supply side of that
  trade-off before anyone is elected.
- Climate adaptation and democracy: whether local elections create a
  demand for adaptation in the places that need it most.

## Closest work

From w-ideas' vetting (2026-12-03), re-checked by the designer (w-adapt)
on 2026-12-03 with Consensus and web searches in English and Portuguese.

- Le Pennec ("Promises, Policies, and Accountability: Evidence from
  Brazilian Mayors", CIREQ 2026): 46,000 platforms predict policy. Not
  about disasters or adaptation.
- Pianta et al. (2026, AJPS), "Global harms, local profits": large fires
  in Brazil raise support for green candidates only where the cleared
  land brings no gain. Votes, not platforms (unverified).
- Monteiro (FGV working paper, 2024), "Playing with fire": fires and votes
  for the greenest gubernatorial candidate, a weak negative link. Votes
  only.
- Vieira (2025, USP dissertation), "Voting green": disasters in the Atlas
  of Natural Disasters and party vote shares in the 2012-2020 municipal
  elections. Votes by party, not platforms; declared disasters, not
  physical exposure (unverified).
- Revista Sul-Americana de Ciência Política (UFPel, 2025): climate and
  environmental proposals in the platforms of mayors elected in 2024 in
  Rio Grande do Sul towns hit by the floods. Qualitative, winners only,
  one state (unverified).
- Greenpeace Brasil and Agência Pública's "Climômetro" (2024): reviews of
  capital-city platforms; most lacked adaptation proposals. Descriptive.
- Democracy Reporting International / FGV (2024): social-media posts of
  candidates; floods raised posting about reconstruction.
- Birch (2023, EJPR): floods in England reward parties by their
  environmental positions. Hilbig et al. (2023, JOP): the 2021 German
  flood barely moved Green support; voters asked for relief.
- Cooperman (2022, CPS): drought declarations in Brazil are strategic,
  so exposure here is physical (CHIRPS), never a declaration.
- Not done, as far as found: what filed platforms promise after physical
  disasters, nationally, and the vote return to adaptation promises.

## Scores (w-ideas vetting, 2026-12-03)

(1) economic question 4, (2) reach 5 (climate adaptation and democracy),
(3) novelty 4, (4) data 3 (platforms verified, extraction untested, about
35 GB for four cycles), (5) speed to a first gate 4. **Total 20.**

## Design

Decided by the planner under Gabriel's delegation of 2026-12-03.

- **Unit.** Mayoral candidacy (platform) in the ordinary municipal
  elections of 2020 and 2024; town and cycle for the supply side.
  Exploration half only. 2016 is added only if the gate survives (a fork
  or a later owner pull request).
- **Measure (decision 0018).** Platforms are cut into segments of one or
  two sentences. A model labels at most 15,000 exploration-half segments,
  stratified by exposure and state, against a written codebook (owner
  step, outside workflows, only after the planner's go). Classes:
  adaptation-specific (drainage, slope containment, early warning, Defesa
  Civil, water security, relocation), adaptation-generic,
  reconstruction/relief, environment-other, none. A plain classifier
  trained on the labels is applied to every segment (`platform_adaptation`).
  Outcome: the share of a platform's segments in each class, and whether it
  has any adaptation-specific segment.
  - Model-only measure until Gabriel's hand labels exist (decision 0018,
    point 7); every record of it says so.
  - k2 reads macro-F1 on four groups, with ADAPT_GENERIC and RELIEF
    pooled, because those two classes are expected to be rare: a macro-F1
    over five classes could fail on them alone while ADAPT_SPECIFIC is
    measured well. Changed before any label (the planner, under Gabriel's
    delegation of 2026-12-03).
  - Drainage is adaptation-specific only when framed against floods, rain,
    landslides or risk areas, or as storm-water works on their own;
    routine "pavimentação e drenagem" is none (the planner, same date).
- **Exposure.** CHIRPS daily precipitation (UCSB-CHG/CHIRPS/DAILY, Earth
  Engine), monthly municipal means 1981-2024 (`chirps_monthly`,
  `rain_exposure`).
  - Window: the 48 months that end with the month before the deadline
    for registering candidacies, because platforms are filed with the
    registration. 2016: 2012-08 to 2016-07; 2020: 2016-09 to 2020-08;
    2024: 2020-08 to 2024-07.
  - Thresholds come from the town's 1981-2010 normal only, so no
    exposure window sets its own threshold.
  - Exposed: any month in the window above the town's 99th percentile
    of its 1981-2010 monthly totals.
  - Drought: the 12-month anomaly, standardized on the 1981-2010 normal
    by calendar month, stays below -1.5 for at least 6 consecutive months
    within the window (a sustained severe drought).
  - The drought rule was tightened on 2026-12-03, before any labelling, by
    the planner under Gabriel's delegation of that date. The first rule
    ("any month below -1.5") marked 66-71% of towns in every window (first
    `rain_exposure` build, #635). That left about 1,000 towns per cycle
    with neither shock, for the comparison and for k3's spread.
  - Only treatment-side counts had been seen when the rule changed: towns
    exposed, in drought, both and neither, per window. No platform text,
    label or outcome had been read.
  - The rules are fixed in code before any platform is read.
  - Window and normal decided by the planner under Gabriel's delegation
    of 2026-12-03.
- **Comparison.** Town and cycle fixed effects: the same town's platforms
  in an exposed cycle against an unexposed one. Second stage: vote share
  of candidates who promise specific adaptation, exposed against
  unexposed towns.
- **Missing platforms (pre-stated check of the main run).** A candidacy's
  platform is missing if it has no PDF or no extractable text. The main
  run reports the difference in the missing share between exposed and
  unexposed towns, with its p-value. If p < 0.05, the vote-share stage
  reports its results twice: with missing-platform candidates dropped, and
  with them kept as "no adaptation". Decided by the planner under
  Gabriel's delegation of 2026-12-03, on 2026-12-04, because the 2020
  no-PDF share among eligible candidacies (8.1%) is far above 2024's
  (1.6%).
- **k1 reading (2026-12-04).** The denominator is filed PDFs, because k1
  tests text extraction. The planner chose this reading under Gabriel's
  delegation of 2026-12-03 **after seeing the coverage counts** below
  (first `platform_segments` build, #693; counts only, no text read).
  - Exploration half, text over candidacies with a PDF: 2020 7,685 /
    8,419 = 91.3%; 2024 7,163 / 7,694 = 93.1%. Both pass.
  - Over all candidacies: 2020 7,685 / 9,702 = 79.2%; 2024 7,163 / 7,821
    = 91.6%.
  - Stricter reading, eligible 2020 candidacies only (TSE status 12):
    7,681 / 9,152 = 83.9%. The other 2020 candidacies (status 3) are 546
    with no PDF and 4 with text. 2024 has no status code in the data.
- **Gate first.** Counts, coverage, measure quality and power, with no
  outcome read: k1-k3 in the front matter.

## Data needed

- New, this idea's owner pull requests:
  - `tse_platforms`: the TSE's `proposta_governo_<year>_<UF>.zip`, one zip
    per state and year (2020: 10.42 GB; 2024: 10.02 GB; largest zip SP
    2024, 1.43 GB; sizes by HEAD on 2026-12-03). Streamed one
    zip at a time; only the text extracted from each PDF and counts reach
    the bucket.
    - One acquire per year and block of states,
      `tse_platforms_<year>_<a-d>`, about 2.6 GB each. A whole year ran past
      the workflow's 180 minutes at the TSE server's 0.7 MB/s.
    - 2020 names have no part suffix (`<UF>/2020<UF><SQ>.pdf`), read as
      part 1. The first 2020 run recognised none of them.
    - Both decided by the planner under Gabriel's delegation of 2026-12-03.
  - `platform_segments`: segments of exploration-half mayoral platforms,
    with coverage counts.
  - `chirps_monthly` and `rain_exposure`: CHIRPS monthly precipitation
    1981-2024 and municipal exposure (second owner pull request).
- Already in the catalog: `tse_candidates`, `tse_results`,
  `municipalities`, `ibge_population_annual`, `mayor_incumbency_panel`.
- Checked 2026-12-03 on AC 2024 (63 PDFs, 1,166 pages): 61 of 63 PDF
  names match a mayoral candidacy of `consulta_cand_2024` by
  SQ_CANDIDATO; 59 of 63 PDFs have at least 150 non-space characters of
  text per page (pypdf). Counts only; no text was read.
- Owner steps: the PDF library `pypdf` added to `uv.lock` (first owner
  pull request); hand labels for decision 0018 point 7, which are
  Gabriel's, needed before any registration.
- Labelling route (decision 0018 owner step, outside workflows; decided by
  the planner under Gabriel's delegation of 2026-12-03):
  - The planner runs `scripts/platform_label_sample.py` once the builds
    exist, and gives the go; labelling starts only then.
  - The designer splits the sample into batch files of 100 numbered texts
    in its scratchpad, outside the repository. The 15,000 texts are shuffled
    into batches, and the 1,000 second-pass texts are re-shuffled into their
    own batches.
  - Each batch goes to a fresh subagent of the designer's Claude Code
    session (`claude-opus-5-5`, Gabriel's subscription). It gets only the
    codebook file and that batch file, and returns one line per text:
    number and class, nothing else.
  - No CLI or API call is made. The texts never enter Git; only keys and
    classes go to `data/reference/platform_adaptation_labels.yaml`, as in
    #470.
- Labels made (2026-12-04, after the planner's go of that date, under
  Gabriel's delegation of 2026-12-03): **16,000 model labels**, 15,000
  texts plus 1,000 second-pass texts, in 160 batches of 100 (150 first
  pass, 10 second pass), each by a fresh subagent on the route above.
  - The sample (`scripts/platform_label_sample.py`, run by the planner):
    2,860,915 exploration-half segments, 2,320,516 distinct keys; 7,500
    drawn from the 1,416,991 keys of exposed-or-drought towns and 7,500
    from the 903,525 keys of towns with neither.
  - The subagents were told to use only the Read and Write tools. The
    first subagent of one batch (p003) wrote its file with a shell loop
    instead; its answers were deleted unread and the batch was labelled
    again by a fresh subagent. Every other batch kept the rule.
  - Each answer file was checked for one well-formed line per text before
    the label file was written; the label keys equal the drawn sample, and
    the second-pass keys equal the drawn second-pass list.
  - Class shares seen mid-labelling, at 4,000 labels (recorded on the
    planner's instruction): NONE 3,651 (91.3%), ENV_OTHER 297 (7.4%),
    ADAPT_SPECIFIC 42 (1.05%), ADAPT_GENERIC 9, RELIEF 1. k2 looked at
    risk; the planner (under Gabriel's delegation of 2026-12-03) kept the
    classes, groups and sample as fixed before any label, so a k2 fail
    stands as a kill and is itself a finding about how rare adaptation
    promises are.
  - First-pass counts of the 15,000: NONE 13,726 (91.5%), ENV_OTHER 1,085
    (7.2%), ADAPT_SPECIFIC 143 (0.95%), ADAPT_GENERIC 37, RELIEF 9. Pooled
    over the stratified sample, not by exposure.
  - Two-pass Cohen's kappa on the 1,000: 0.9872 on classes and on the four
    groups. Both passes are the same model with the same codebook, so this
    is the model's consistency, not agreement between people.

## Provenance

- The question, theory, closest papers and scores are w-ideas' vetting
  (`_local/planner/ideas.md`, section 8, 2026-12-03).
- Cycles, codebook classes, labelling cap, exposure rules, design and kill
  rules k1-k3 were decided by the planner under Gabriel's delegation of
  2026-12-03.
- The novelty re-check, the AC 2024 counts and the data plan are the
  designer's (w-adapt, 2026-12-03).

## Status

- 2026-12-03: exploring. Data pull requests first; campaign 0021 once
  the data is built.
- 2026-12-04: labels made (16,000, model-only). Next: the
  `platform_adaptation` build and its quality numbers (k2), then the
  campaign 0021 pull request.
- 2026-12-04: parked 2026-12-04: measure killed by k2 as pre-stated:
  cross-validated macro-F1 0.689 on four groups (floor 0.80; SPECIFIC
  0.687, OTHER_RISK 0.281 on 46 labels, ENVIRONMENT 0.806, NONE 0.982);
  two-pass kappa 0.987 (same model: consistency only). Model-only measure.
  - Source: the first `platform_adaptation` build (run 47255679515,
    manifest PR #706), its `quality.json` as given in the manifest notes.
    Macro-F1 on the five classes 0.594 (ADAPT_GENERIC 0.296, RELIEF
    0.200).
  - Campaign 0021 was designed but not opened: its gate would die on k2,
    a number already known (planner, under Gabriel's delegation of
    2026-12-03). No vote and no outcome by exposure was read.
  - **Finding.** Under 1% of 2020 and 2024 mayoral platform segments carry
    specific adaptation promises (ADAPT_SPECIFIC 143 of the 15,000
    labelled segments, 0.95%, in a sample stratified by exposure). Relief
    and generic risk promises (37 and 9 labels, 46 together) are too rare
    to measure with 15,000 labels.
  - **Reopen conditions.** A measure fork chosen by Gabriel knowing these
    F1s (for example SPECIFIC against the rest), or more labels targeted
    at the rare classes.

## Log

- Owner pull request "Idea 0020 and the platform data (tse_platforms,
  platform_segments)": this file.
- 2026-12-04: first `platform_segments` build (#693), after the mask was
  applied again to joined lines (#687); k1 reading and the
  missing-platform check recorded (planner, under Gabriel's delegation of
  2026-12-03).
- 2026-12-04: sample drawn by the planner; 16,000 model labels by fresh
  subagents (owner step, decision 0018); owner pull request "Idea 0020:
  model labels of platform segments" (#698) adds
  `data/reference/platform_adaptation_labels.yaml` (keys and classes only).
- 2026-12-04: first `platform_adaptation` build (run 47255679515, #706);
  k2 fails (macro-F1 0.689 on four groups); idea parked by the planner
  under Gabriel's delegation of 2026-12-03; campaign 0021 not opened.
