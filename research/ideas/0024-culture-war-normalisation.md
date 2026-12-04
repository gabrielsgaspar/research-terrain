---
id: "0024"
title: "Does winning normalise culture-war politics? Close mayoral races and what rivals promise next time"
status: exploring
created: 2026-12-04
updated: 2026-12-04
datasets:
  - tse_platforms
  - tse_candidates
  - tse_results
  - tse_parties
  - municipalities
  - mayor_incumbency_panel
kill_criteria:
  - "Scale (k1): fewer than 400 exploration-half close races (decision 0017 bandwidth 0.135) with exactly one culture-war finalist, summed over 2016 and 2020 (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Power (k2): the minimum detectable effect on the rivals' culture-war share of platform segments at e+4 is above 0.25 SD of that share, the SD taken from towns where neither finalist carried the content, with no treated outcome read (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Validity (k3): the decision 0017 validity omnibus has p below 0.05 (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Coverage (k4): under 85% of exploration-half mayoral platforms have extractable text in any cycle used, 2016, 2020 or 2024 (decided by the planner under Gabriel's delegation of 2026-12-03)."
  - "Measure quality (stage 2, decision 0018, only after the gate survives and the planner says go): the classifier's cross-validated macro-F1 is under 0.80 or two-pass Cohen's kappa is under 0.70 (decided by the planner under Gabriel's delegation of 2026-12-03)."
related: ["0012", "0020"]
---

# 0024: Does winning normalise culture-war politics?

## Claim

When a mayoral finalist whose filed platform carries national culture-war
content narrowly wins, the town's next platforms, filed by candidates of
other parties four years later, carry more of it. A local win shows what
voters accept and makes the message acceptable to say, so rivals copy it.

## Prediction

Written before any platform was read.

- Main: in close races (2016 and 2020) with exactly one culture-war
  finalist, the culture-war share of the next election's platform segments
  (2020 and 2024) of candidates of other parties than that finalist's is
  higher when the culture-war finalist won than when they lost.
- Secondary: the chance that any rival platform at e+4 carries culture-war
  content is higher when the culture-war finalist won.
- A null on both, with the gate passed (enough races, enough power, a
  valid design, readable text), counts against the idea. A negative jump
  (backlash: rivals move away after the win) counts against it too and is
  reported as such.

## Why economists would care

- Social norms and political supply: Bursztyn, Egorov and Fiorin (2020,
  *AER*) show that Trump's win made xenophobic expression more acceptable.
  Valentim (2024, *The Normalization of the Radical Right*, OUP) gives the
  same norm mechanism for parties. Here the reaction is measured in what
  other politicians commit to in writing, in every town, not in surveys.
- Party competition: parties follow successful rivals' positions (Adams
  and Somer-Topcu 2009, *BJPS*). A close race separates a local win from
  the national climate, which both sides of the cutoff share.

## Closest work

From w-ideas' vetting (`_local/planner/ideas.md`, section 10, 2026-12-03),
re-checked by the designer (w-culture) on 2026-12-04: repository scan
(`novelty_scan.py`: culture war, ideologia de gênero, Escola sem Partido,
normalization, rivals, conservative, populis, platforms; nothing on the
question) and web searches in English and Portuguese. Web finds are
unverified.

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| A narrow far-right win normalises the far right (votes, expressed views) | partly explored | Belguise (2025), "The Normalization of the Far-Right: When the Salience of Victories Matters", Warwick WP 1587 / NICEP WP 2026-09: French two-round elections, a narrow round-one lead raises far-right votes in round two and later, and normalises anti-immigration expression (web, unverified) |
| Close municipal races and far-right outcomes elsewhere | partly explored | Spain: Vox support after left-held mayoralties; Italy: radical-right mayors and volunteering backlash (Bocconi WP); Sweden: Sweden Democrat seats and attitudes (web, unverified) |
| Shocks and the content of Brazilian mayoral platforms | partly explored | Desai, Frey and Tyson, "Partisan Leaning and Platform Polarization" (COVID, 95 largest cities); Lezama (job-market paper, about 2025: audits push 2012 manifestos toward anti-elite rhetoric) (web, unverified) |
| Platforms predict policy | explored, not this question | Le Pennec, "Promises, Policies, and Accountability" (CIREQ 2026) |
| A narrow culture-war win and rivals' platform content in the next election | new, as far as found | no study found on 2026-12-03 or 2026-12-04 |

Closest paper: Belguise (2025), unverified. It reads votes and
expression, not what rival candidates promise.

## Scores (w-ideas vetting, 2026-12-03)

(1) economic question 4, (2) reach 4, (3) novelty 4, (4) data 3 (2016
platforms needed; extraction quality not yet measured), (5) speed to a
first gate 3 (the platforms acquire must run before any count). **Total
18.** Thesis bonus: the measure reads political content that no code or
survey records, in every town.

## Design

Decided by the planner under Gabriel's delegation of 2026-12-03, unless
marked as the designer's.

- **Races.** Exploration half only (decision 0001). Mayoral races of 2016
  and 2020 with two finalists of different parties
  (`mayor_incumbency_panel`'s races, rebuilt with its code).
- **Treatment.** Exactly one finalist's platform carries culture-war
  content (at least one segment flagged by the measure); running variable:
  that finalist's margin (votes minus the other finalist's, over valid
  votes of the deciding round); treated: the margin is above 0.
- **Outcome.** At e+4 (2020 resp. 2024), the culture-war share of the
  platform segments of the rivals: round-1 mayoral candidacies with votes
  in the same town whose party, followed through mergers and federations
  to e+4, is not the culture-war finalist's, leaving out the finalist
  themself (linked in memory by CPF or título, as the incumbency panel
  does). Segments are pooled over the rivals' platforms with extractable
  text. Secondary: any rival platform with culture-war content (0/1).
  Spillover to neighbouring towns is out of scope.
- **Estimator (decision 0017).** Local linear in the margin, triangular
  kernel, h = 0.135 (Klašnja and Titiunik's, as idea 0012 uses), errors
  clustered by municipality, randomisation inference by re-flipping races
  (2,000 draws). Robustness bandwidths, declared now and all reported:
  0.0675 and 0.27 (half and double; the designer's).
- **Measure, stage 1 (the gate): a keyword rule in code with tests**
  (`terrain.culturewar`). Phrases: "ideologia de gênero", "Escola sem
  Partido", "família tradicional", "valores cristãos", "doutrinação",
  "kit gay", "aborto", armed self-defence ("porte de armas", "armamento da
  população"), "anticomunis-", "conservador", and close variants. Text is
  matched without accents and case. False matches named in tests and
  left out: "desarmamento", arming the municipal guard, "Partido
  Comunista", "tratamento conservador", "Bolsa Família" and other
  "família" programmes.
- **Measure, stage 2 (after the gate survives and the planner's go).** Its
  own codebook: culture-war, populist/anti-elite, other, none. At most
  15,000 exploration-half segments, labelled by the designer's own Agent
  subagents (fresh per batch of 100; codebook and texts only; no nested
  CLI and no API call), a plain classifier applied to every segment
  (decision 0018). Kill rule: macro-F1 under 0.80 or kappa under 0.70.
  Model-only measure until Gabriel's hand labels exist (decision 0018,
  point 7).
- **Gate first.** Counts, coverage, design validity and power with no
  treated outcome read: k1-k4 in the front matter.

## Data needed

- `tse_platforms` (catalog): the platform text of 2020 and 2024 (idea
  0020's acquires) and of 2016, added for this idea: four more block
  targets `tse_platforms_2016_a` to `_d` with the same code and blocks.
  2016: 8.47 GB in 26 zips, 17,262 PDFs named like 2020 (checked on
  2026-12-04 by HEAD and the zips' central directories; no PDF opened).
- `tse_results`, `tse_candidates`, `tse_parties`, `municipalities`,
  `mayor_incumbency_panel` (catalog).
- New build (owner pull request): a race panel with each finalist's
  platform measure and the rivals' at e and e+4, split by half.
- Owner steps: hand labels (decision 0018, point 7) before any
  registration.

## Status

- 2026-12-04: exploring. Data pull requests first; campaign 0025 once the
  2016 platforms are acquired and the race panel builds.

## Log

- Owner pull request "Idea 0024: 2016 platforms acquire": this file and
  the four 2016 targets.
