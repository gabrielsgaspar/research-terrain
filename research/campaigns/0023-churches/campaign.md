---
id: "0023"
title: "Does political power grow churches? Close races of Pentecostal-party mayors and religious-titled councillors, and religious establishments opened in the term"
status: active           # set by the planner on 2026-12-04 with Gabriel's permission (slots freed after #728)
idea: "0022"
owner: gabrielsgaspar
created: 2026-12-03
end_by: 2026-12-17
budget:
  max_tasks: 2
  max_explore_runs: 2
  max_pipeline_runs: 0
  max_model_jobs: 10
referee_not_applicable_ok: [R5]
self_repair: false
forks:
  max_forks: 3
  per_point: 2
  max_new_datasets: 1
  max_steps_per_fork: 4
  types: [transform, sample, spec, measure, question]
  max_question_forks: 1
  on: [killed, survived]
  fork_points: all
  budget:
    max_tasks: 6
    max_explore_runs: 4
    max_pipeline_runs: 4
    max_model_jobs: 27
datasets: []
steps:
  # The gate: counts, the measure check, validity, placebo and power for both designs; no opening of a term is read
  - id: s1
    kind: task
    type: explore
    draft: drafts/s1.md
    allowed_paths:
      - explore/0022_churches_gate.py
      - tests/test_explore_churches_gate.py
    after: []
  - id: s2
    kind: explore_run
    script: 0022_churches_gate
    after: [s1]
    kill_rules:
      - id: k1
        says: "Fewer than 300 exploration-half mayoral races inside h = 0.135 (2008-2020) with exactly one PRB/Republicanos or PSC finalist AND fewer than 1,000 exploration-half council pairs within 0.50% (2008-2020) with exactly one religious-titled candidate"
        field: k1.both_below
        op: "=="
        value: 1
        confirmed: true
      - id: k2
        says: "Across exploration-half towns, the correlation of the 2022 stock of religious establishments per head with the 2022 Census evangelical share is below 0.3"
        field: k2a.corr
        op: "<"
        value: 0.3
        confirmed: true
      - id: k3
        says: "For every design that meets its count, the minimum detectable effect on openings per 10,000 inhabitants (80% power, 5% two-sided, from pre-period spread only) is above 25% of the pre-period mean"
        field: power.best_mde_share
        op: ">"
        value: 0.25
        confirmed: true
      - id: k4
        says: "For every design that meets its count, the decision 0017 validity omnibus randomisation p is below 0.05"
        field: validity.best_omnibus_p
        op: "<"
        value: 0.05
        confirmed: true
      - id: k5
        says: "For every design that meets its count, the jump in pre-period openings per 10,000 is larger than 25% of their mean and its randomisation p is below 0.05 (decision 0017 point 3)"
        field: placebo.all_fail
        op: "=="
        value: 1
        confirmed: true
      - id: k6
        says: "No design passes its count, validity, placebo and power rules together"
        field: design.n_usable
        op: "<"
        value: 1
        confirmed: true
      - id: k7
        says: "Some gate estimate, standard error or p-value is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
  # The main run: openings in the term at the cutoff, for the usable designs, with the declared robustness list
  - id: s3
    kind: task
    type: explore
    draft: drafts/s3.md
    allowed_paths:
      - explore/0022_churches_main.py
      - tests/test_explore_churches_main.py
    after: [s2]
  - id: s4
    kind: explore_run
    script: 0022_churches_main
    after: [s3]
    kill_rules:
      - id: k1
        says: "Some estimate, standard error or p-value of a usable design is not a finite number"
        field: estimates.finite
        op: "!="
        value: true
        confirmed: true
    on_kill: skip_dependents
---

# 0023: Does political power grow churches?

## Question

When a finalist of a party tied to Pentecostal churches (PRB/Republicanos,
PSC) narrowly wins a Brazilian mayoralty, or a council candidate with a
religious title ("Pastor", "Irmã", "Missionário", ...) narrowly wins a
seat, do more religious organizations open in the town during the term?
Office could bring permits, land, public events and attention that lower
the cost of opening a church.

The outcome is religious establishments opened per 10,000 inhabitants in
years e+1 to e+4, from the Receita Federal's CNPJ registry. Idea 0022
(`research/ideas/0022-churches.md`) declares the designs, outcome, sample
and signs before any outcome is read. Exploration half only (decisions
0003 and 0011; the idea is national).

Why economists would care: it asks whether local political power feeds
back into the religious market that helped elect it. The design is causal
and national, over four cycles. The closest study (Mello and Garcia 2026)
looks at the reverse direction or at other outcomes.

## Already known

Novelty check of 2026-12-03 (repository scan and web searches, unverified;
the idea file's "Closest work" holds the table):

| Part of the idea | Verdict | Evidence |
| --- | --- | --- |
| Pentecostal-party mayors, close races, local outcomes | partly explored (other outcomes) | Mello and Garcia (2026) |
| Church entry and religious competition in Brazil | explored (not political) | FGV/USP church-entry papers; Costa et al. (2023) |
| Religious candidates and titles on the ballot | explored (vote effects) | Boas (2014); Araújo (2025) |
| Registry counts of churches by town | descriptive | IPEA NT 123; Araújo, CEM (2023) |
| Close-race power of religious politicians → religious establishments opened | new, as far as found | no study found |

What this campaign adds: a causal estimate, from two designs, of whether
local office of Pentecostal-party mayors or religious-titled councillors
raises church openings, nationally from the CNPJ registry.

## Read before this runs

- **Mello and Garcia (2026)**, on PRB/Republicanos and PSC mayors in
  close races: the party set and the closest design. Gabriel: not asked
  (four steps).
- **Klašnja and Titiunik (2017)**, *APSR* 111(1): the bandwidth h = 0.135
  for Brazilian mayoral races, used by decision 0017's first campaign
  (0014). Gabriel: not asked.
- **Boas (2014)**, *Journal of Politics in Latin America* 6(2): religious
  titles on the ballot as signals. Gabriel: not asked.

## Steps and why

- **s1** (explore task): `explore/0022_churches_gate.py`. For both designs it computes the count, the validity omnibus by the design's own model (decision 0017), the lagged-outcome placebo and the power, all from the years before each election. It also computes the measure check k2a.
  - Design A reuses the 0012 gate's model (`explore/0012_incumbency_gate.py`) as it is.
  - Design B reuses idea 0006's pair code (`terrain.strongholds`) and the title rule `terrain.religioustitles` (PR #653).
  - It reads no opening of any election's term. Cheapest kill first.
- **s2** (run): dies on any of k1-k7 (k2 is the idea's k2a). Then s3 and s4 are skipped (`skip_dependents`), but the run is still a fork point (decision 0015).
- **s3** (explore task): `explore/0022_churches_main.py`.
  - The jump in openings per 10,000 in years e+1 to e+4, for each usable design. Main sample 2008-2016; 2020 is a check.
  - Secondary outcomes: head offices, natureza 3220, CNAE 9491, closings and the change from the pre-period.
  - The robustness bandwidths declared in the draft (decision 0017 point 5).
  - Splits by party (10, 20) and by Protestant against other titles, reported only.
  - It loads the gate's functions rather than copying them.
- **s4** (run): dies if an estimate of a usable design is not finite. A fork point.

No data step. The data were built by owner pull requests before this campaign, so `self_repair` does not apply:

- `receita_cnpj_religious` (#647, #651);
- `ibge_census_religion_2022` (#647);
- `religious_org_panel` (#654);
- `mayor_incumbency_panel` (campaign 0012).

## Kill rules and why

The brief's k1, k2a (here k2), k3 and k4 (decided by the planner under Gabriel's delegation of 2026-12-03). With two designs, each rule kills only when no design can go on. A design "meets its count" when it has at least 300 races (A) or 1,000 pairs (B).

- **k1** `k1.both_below == 1`: both designs are too small to see a jump in a count outcome. Design A's floor matches campaign 0014's per-cycle floor of 300 races at h = 0.135, here over four cycles together because one party pair is a fraction of all races. Design B's floor of 1,000 pairs follows idea 0006's pair counts at 0.50%.
- **k2** `k2a.corr < 0.3` (the idea's k2a): the stock per head across towns must track where evangelicals live (Censo 2022, SIDRA 9537), or the registry does not measure church presence. The bar is 0.3, not 0.5, because the stock also counts Catholic parishes.
- **k3** `power.best_mde_share > 0.25`. The MDE is 2.80 × the re-flip SD of the design's estimate, with pre-period openings per 10,000 (years e-4 to e-1) standing in for the term outcome, over their mean. It reads no opening of the term.
- **k4** `validity.best_omnibus_p < 0.05`: decision 0017 point 2. Predetermined covariates of the finalist or titled candidate and of the town, as listed in the draft.
- **k5** `placebo.all_fail == 1`: decision 0017 point 3, which makes a lagged-outcome jump a gate when it is both larger than a stated size and significant. The size, 25% of the pre-period mean (k3's scale), is the planner's choice.
- **k6** `design.n_usable < 1`: k3, k4 and k5 are each judged on the best design. So one design could pass k3 and fail k4, and the other the reverse, with no single design passing all. k6 catches that. The main run then uses only the usable designs.
- **k7** and **s4 k1** `estimates.finite != true`: the library rule `finite`.

No rule reads an estimate of the effect, so none stops a design because of its result.

## Budget and why

`max_model_jobs` 10 (the brief: "about 10"):

- `max_tasks` 2 and `max_explore_runs` 2 cover the four steps;
- 10 model jobs is two tasks at about 3 jobs each, plus a fix round each;
- `max_pipeline_runs` 0, because there is no data step;
- `end_by` 2026-12-17 (the brief), which leaves room for waiting on a free active slot.

The fork envelope is campaign 0022's (`max_forks` 3, the brief).

## New data

None inside the campaign. The new datasets were built before it, by owner pull requests:

- `receita_cnpj_religious` (raw). Hashed CNPJs, and organization names kept in raw only.
- `ibge_census_religion_2022`.
- `religious_org_panel`. Counts per town and year, split by half.

Ballot names are public TSE data. No script writes a name, only counts.

Decision 0018's denomination labels (stage 2: at most 15,000 exploration-half organization names, macro-F1 at least 0.80 and kappa at least 0.70) are an owner step outside this campaign. They come only after s2 survives and the planner says go.

## What would change the plan

- **Branches without a CNPJ.** A 2019 Receita rule lets church branches operate without their own CNPJ. Openings after 2019 understate branches, so 2020 is a check only.
- **Catholic parishes in the count.** They bias the estimate towards zero. A fork may use natureza 3220 or head offices only. Stage 2 would split denominations.
- **One snapshot.** Establishments deleted from the registry are not seen.
- **Registration is not founding.** A mayor's help with paperwork alone would show up the same way.
- **Design B's treatment is a title, not a church.** The title is a public claim of religious standing. A titled candidate's own church may open regardless of the seat.

## Provenance

Decided by the planner under Gabriel's delegation of 2026-12-03 (the
brief for this idea and the planner's later messages):

- **Design A:** decision 0017, h = 0.135, exactly one PRB/Republicanos (10) or PSC (20) finalist, cycles 2008-2020.
- **Design B:** close pairs at 0.50% as idea 0006, exactly one religious-titled candidate, a rule-based title list in code with tests, plus the TSE occupation.
- **Outcome:** natureza 3220 or CNAE 9491-0/00, openings per 10,000 in years e+1 to e+4, one snapshot, the name and state crosswalk with a 1% stop. The 17 reviewed variants (planner's message of 2026-12-03).
- **Sample:** 2008-2016 main, 2020 a check.
- **Kill rules k1-k4,** the stage 2 rule and its 15,000-name cap.
- **Combining the rules across two designs** (planner's answer of 2026-12-03): `k1.both_below`; k3 and k4 judged on the best design that meets its count; k6 (no single design passes count, validity, placebo and power together); the main run uses only the usable designs.
- **k5,** the decision 0017 point 3 placebo, at 25% of the pre-period mean with p < 0.05 (the size is the planner's choice).
- **k2 reads `k2a.corr`:** the validator needs ids like `k1`, so the idea's k2a is step s2's k2.
- **Budget:** about 10 model jobs, `end_by` 2026-12-17, `max_forks` 3.

Suggested by the designer (w-churches):

- **Gate details:**
  - pre-period openings (years e-4 to e-1) as the stand-in for k3 and the placebo;
  - the covariate lists for the omnibus;
  - design B as a difference in means with election dummies inside 0.50%, as in idea 0006;
  - the seed 20261203.
- **Main-run details:**
  - the robustness bandwidths (A: triangular 0.10 and 0.20, uniform 0.135; B: 0.25% and 1.00%);
  - the secondary outcomes;
  - the party and title splits.
- **Title rule details** (`terrain.religioustitles`): ambiguous words count as first word only; the plural TSE occupation text.
- **Envelope and referee:** the fork envelope copied from campaign 0022; `referee_not_applicable_ok: [R5]` as campaign 0014's gate.

Seen before this design:

- the acquire and build notes (counts only);
- 14 MB of `Estabelecimentos1.zip` and 5 MB of `Empresas1.zip` read while writing the acquire (field counts and CNAE shares only);
- the Receita and IBGE municipality names (for the crosswalk);
- the full `Empresas1.zip` streamed locally (line and company counts).

No ballot name was read, no title counted, and no opening was crossed with any election.

Closest paper: Mello and Garcia (2026). The campaign has four steps, so
Gabriel was not asked whether he has read it (skill, stage 3).

Builds dry-run: none locally (too slow on the local link). The acquire and build were checked on GitHub runners: acquire run 47218557657; the `religious_org_panel` build follows its manifest.
