---
id: "0016"
title: "Strategic vagueness: does mandated disclosure discipline political discretion or move it into vague language?"
status: parked
created: 2026-12-03
updated: 2026-12-03
datasets:
  - cgu_amendments
  - amendments_panel
  - amendments_objects
kill_criteria:
  - "Weak measure: less than 85% of exploration-half Pix reais have a usable vagueness measure, weighted by reais (stated by Gabriel, planner prompt, 2026-12-03)."
  - "Weak first stage: the Pix first-stage F is below 10 (stated by Gabriel, planner prompt, 2026-12-03)."
  - "Too little power (k3): the minimum detectable effect is above half the alliance premium found in campaign 0013 (research/explore-runs/0010/45248303745.md, step s2), computed from design counts only, with no outcome of this idea (stated by Gabriel, planner prompt, 2026-12-03)."
related: ["0010", "0013"]
---

# 0016: Strategic vagueness

## Claim

A transparency rule that makes politicians write down what discretionary
money is for can work in two ways:

- **Discipline.** Allied recipients write plans as specific as anyone else's.
- **Substitution.** Allied recipients comply in form but write vaguer
  plans, so the discretion moves from whether to disclose to how vaguely.

This is the "hydraulic" view of discretion: squeeze it in one place and it
moves elsewhere (Issacharoff and Karlan 1999, "The Hydraulics of Campaign
Finance Reform", Texas Law Review 77, on campaign money; not yet checked in
`research/references/`). It is also strategic ambiguity: politicians who
gain from keeping their aims unclear choose vague announcements (Alesina and
Cukierman 1990, QJE 105(4)).

## Prediction

Written before any data of this idea was read.

- **Substitution:** after the rule, the alliance premium in vague Pix per
  inhabitant rises relative to before, and the premium in specific Pix does
  not. Allied money is described more vaguely.
- **Discipline (counts against the idea):** no change in the vague
  premium after the rule, with an interval that excludes half the alliance
  premium.
- No estimate was run: the design was stopped by rule k3 (below).

## Why economists would care

- **Disclosure is a cheap, popular policy tool.** If the people it binds can
  answer it with vague text, its effect on discretion is smaller than its
  compliance rate suggests. The point holds well beyond Brazil:
  procurement, earmarks and grant reporting all have it.
- **It tests a theory with a clean prediction.** Strategic ambiguity
  predicts that vagueness rises where discretion pays, which here means
  towns aligned with the deputy who sends the money. Discipline predicts no
  gap.
- **Distributive politics.** The project's earlier campaigns (ideas 0010
  and 0013) found, on the exploration half, that deputies send more Pix
  money to towns their party narrowly won. Whether the rule changed how
  that money is described is the next question about the same transfers.

## The rule (facts verified from official sources, 2026-12-03)

| # | Fact | Source |
| --- | --- | --- |
| 1 | 1 Aug 2024, Justice Flávio Dino (ADI 7688, joined to ADPF 854): Pix amendment money may be released only once a work plan, a cost estimate and a deadline are entered in Transferegov.br; audits within 90 days. | https://noticias.stf.jus.br/postsnoticias/stf-determina-transparencia-nas-emendas-pix-e-da-90-dias-para-auditoria-e-divulgacao-de-valores-recebidos/ |
| 2 | 8 Aug 2024 (ADI 7695): the rule reaffirmed, with exceptions for works under way and declared calamities. 16 Aug 2024: the plenary upheld it unanimously. | https://noticias.stf.jus.br/postsnoticias/decisoes-do-stf-reforcam-transparencia-na-destinacao-de-emendas-parlamentares/ |
| 3 | 2 Dec 2024 (ADPF 854): from 2025, money is released only with a prior work plan and its own bank account. Transfers of 2020-2024 got 60 days to file plans, or payment would be suspended again. The plenary confirmed it on 3 Dec 2024. | https://noticias.stf.jus.br/postsnoticias/stf-libera-pagamento-de-emendas-parlamentares-condicionado-a-criterios/ ; https://noticias.stf.jus.br/postsnoticias/stf-tem-maioria-para-confirmar-liberacao-de-emendas-parlamentares/ |
| 4 | 18 Feb 2025: CGU to audit about R$469 million of 2024 tied to 644 plans never entered; a missing plan blocks payment. | https://noticias.stf.jus.br/postsnoticias/stf-manda-cgu-inspecionar-uso-de-r-469-mi-em-emendas-pix-sem-plano-de-trabalho-cadastrado/ |
| 5 | 25 Aug 2025: TCU to list amendments tied to 964 unregistered plans of 2020-2024 (about R$694.7 million) and send the list to the Federal Police. | https://noticias.stf.jus.br/postsnoticias/stf-determina-que-tcu-identifique-e-envie-a-pf-lista-com-emendas-parlamentares-sem-plano-de-trabalho/ |
| 6 | Lei Complementar 210 of 25 Nov 2024: the author states the object and amount (art. 7); the beneficiary sends the work plan to its legislature and court of accounts within 30 days (art. 8, sole paragraph); no stated object blocks payment (art. 10, XXV). | https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp210.htm |
| 7 | Portaria Conjunta MPO/MF/MGI/SRI-PR nº 2 of 23 Apr 2025: a missing or late plan blocks payment (art. 5); authors should preferably choose a standardised object from the ministries' list (art. 8 §7). | https://www.gov.br/transferegov/pt-br/legislacao/portarias/portaria-conjunta-mpo-mf-mgi-sri-pr-no-2-de-23-de-abril-de-2025 |
| 8 | The 2026 budget guidelines law is Lei 15.321 of 31 Dec 2025. The part read mentions Pix transfers only in art. 18 §1 IV e; no object-list rule was found there. | https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/l15321.htm |
| 9 | Transferegov's "Lista de Objetos Padronizados – Transferências Especiais – 1º Ciclo/2026" lists standard objects by ministry. Codes 998 and 999 are non-standard objects that need a written description: 998 "Objeto Único Não Padronizado – Obras e Serviços de Engenharia", 999 "Objeto Único Não Padronizado – Demais" (labels as the Transferegov API gives them). | https://www.gov.br/transferegov/pt-br/manuais/transferegov/especiais/orientacoes-gerais/objetos-padronizados-por-orgao_primeiro-ciclo-2026.pdf/@@display-file/file ; https://api-publica.transferegov.gestao.gov.br/especiais/ |
| 10 | **Unverified:** the act that created the 2026 list. Search results name a Portaria Conjunta MPO/MGI/SRI-PR nº 2 of 15 Jan 2026, amended by nº 3 of 21 Sep 2026; the official page returned 404 and neither text was read. | (not confirmed) |

## Measurement

What the data can and cannot measure, checked on 2026-12-03 from the
catalog, the manifests, committed run records and the publishers' headers.
No outcome of this idea was read.

- **The object codes are not in the repository's data.**
  - The CGU work-plan file (`EmendasParlamentares_PlanodeTrabalhoTransferenciasEspeciais.csv`
    in `cgu_amendments`) has 11 columns. Plans are free text
    (`Detalhamento do Objeto`), with no object code, no IBGE code and no
    year column (header read from the public zip on 2026-12-03; the same
    columns are pinned in `tests/test_build_amendments_objects.py`).
  - The codes are only in Transferegov's public API
    (`api-publica.transferegov.gestao.gov.br/especiais/`, `planos-acao-especiais`,
    field `id_objeto`). It has no IBGE code: municipalities would need a
    CNPJ crosswalk or a name and state match. No GitHub runner has fetched
    from it.
- **998/999 marks an off-list category, not vagueness.**
  - A 998/999 plan must describe its object in writing, so it can be very
    specific.
  - A listed code can itself be broad (for example "Apoio a gestão dos
    sistemas de saneamento básico").
  - Code 998 also groups all engineering works.
  - At best it is a proxy, whose link to vagueness would have to be checked
    against the text.
- **No measure exists from before the rule.**
  - The codes start with the 2025 plans; sampled 2020 and 2024 plans have no
    `id_objeto`.
  - The text measure exists for 2020-2024, but those plans are legacy
    filings. Plans filed as "Legado ADPF 854" are 0.965 to 0.997 of plan rows
    for each amendment year 2020-2024 and 0 for 2025 and 2026
    (`research/explore-runs/0013/46428349852.json`,
    `composition.legacy_share_rows`).
  - The "before" plans were written after the 2 Dec 2024 order, about money
    already spent. A before/after comparison would set these
    after-the-fact descriptions against plans written in advance, and the
    filing regime coincides with the mayoral cycle.
- **The text measure has almost no vague mass after the rule.**
  - The classifier's specificity (decision 0018; codebook
    `data/reference/pix_object_codebook.md`: 0 means no identifiable object)
    exists for every plan.
  - Specificity-0 money is near 1% of exploration-half plan value in 2025
    and 2026 (same record, `composition.measurement.specificity_value_share`;
    all plans, not split by any treatment).
  - A "vague = specificity 0" outcome would be nearly empty after the rule.
- **No person's hand labels exist.**
  - Decision 0018 (point 7) asks for at least 200 texts labelled by Gabriel.
  - The sample of PR #549 was labelled by a model with his permission, for
    class only, and nothing was committed.
  - Restricted to hand labels, the vagueness measure covers 0 plans and R$0.
  - With the classifier's prediction, coverage is 0.911 (cycle B) and 0.961
    (cycle C) of exploration-half post-window Pix reais
    (`research/explore-runs/0013/45058610219.md`, `measure.pix_value_with_plan_by_cycle`).

## Design (as stated) and why it was not run

**The design, from Gabriel's planner prompt of 2026-12-03:**
- the close-race alignment design of campaigns 0011 and 0013: one row per
  cycle, federal deputy and municipality where the deputy's party had a
  mayoral finalist, with treatment the party winning the close race;
- outcomes: vague and specific Pix per inhabitant, defined for every pair;
- the main estimate: before against after the rule, which with these data
  is cycle C (mayors 2024, money 2025-2026) minus cycle B (mayors 2020,
  money 2021-2022);
- placebo: municipal capacity.

**Killed at design by Gabriel's rule k3 before any data of this idea was
read.**

**Design counts** (`research/explore-runs/0010/45248303745.json`, `counts`):
- window h = 7.5%;
- cycle B: 3,971 pairs in 806 races;
- cycle C: 4,400 pairs in 623 races.

This idea would use the same rows: `amendments_objects` has exactly the
rows of `amendments_panel`.

**The premium (the only result values used, as Gabriel's rule names them).**
From `research/explore-runs/0010/45248303745.md` (campaign 0013, step s2,
run 45248303745):
- **Pix, cycles B and C pooled, linear level: 5.17 reais per inhabitant
  (SE 1.18)**, section "(b) Levels", row `pooled_bc`. It is taken because it
  has the same instrument, unit, rows and window as this idea's outcomes.
  Half of it is **2.585**.
- The same record gives the premium on two other scales. The rule is
  applied on each:
  - ln(1 + reais per inhabitant): Pix pooled 0.27 (SE 0.0409), section
    "(a) Instruments", so half is 0.135;
  - Poisson: Pix pooled premium 372%, section (a), that is ln(4.72) =
    1.552 log points, so half is 0.776.

**Formula.**
- MDE = 2.8 × SE: 80% power, two-sided 5%, the factor of decision 0007.
- No outcome of this idea exists, so the SE of each contrast is the Pix SE
  the same record reports on the same rows.
- This assumes vague (or specific) Pix varies about as much as all Pix.
  That is an approximation, not a bound.

**The before/after contrast (C minus B), cycles treated as independent:**

| Scale | Standard errors used (record section) | SE of C − B | MDE | Half the premium | k3 |
| --- | --- | --- | --- | --- | --- |
| Reais per inhabitant | B 1.36, C 2.01 ((b) Levels, Pix) | √(1.36² + 2.01²) = 2.427 | 6.80 | 2.585 | met: killed |
| ln(1 + reais per inhabitant) | Pix c_minus_b 0.0818 ((a) Instruments) | 0.0818 | 0.229 | 0.135 | met: killed |
| Poisson log points | Pix c_minus_b, from its 95% interval: (ln upper − ln lower) / 3.92 ((a) Instruments) | 0.621 | 1.74 | 0.776 | met: killed |

**Designs without the before/after contrast:**

| Design | MDE | Half the premium | k3 |
| --- | --- | --- | --- |
| Cycle C alone, reais (2.8 × 2.01) | 5.63 | 2.585 | killed |
| Cycle C alone, log scale (2.8 × 0.0638, Pix C in (a)) | 0.179 | 0.135 | killed |
| Cycles B and C pooled, reais (2.8 × 1.18) | 3.30 | 2.585 | killed |
| Cycles B and C pooled, log scale (2.8 × 0.0409) | 0.115 | 0.135 | passes |

The pooled design on the log scale passes k3, but it is a level design, not
a test of the rule, and cycle B's plans are legacy filings.

The cheapest kill was taken: no task, run, acquire or build was spent.

## What would reopen it

- **Gabriel states a source of variance for the vague component** that does
  not read this idea's outcomes (for example the spread of a predetermined
  variable), and k3 is applied again with it.
- **Enough post-rule cycles.** Mayors elected in 2028, with money paid
  under the rule and the standard list, would give a before/after contrast
  with plans written in advance on both sides. It would also give more
  pairs.
- Either way, before the vagueness measure is used:
  - the object codes need a Transferegov acquire and a municipality
    crosswalk (owner pull requests with dry runs);
  - the link between 998/999 and the text's specificity needs checking;
  - decision 0018's hand labels must exist before any registration.

## Data needed

- Already built: `cgu_amendments`, `amendments_panel`, `amendments_objects`.
- New, not in the catalog: Transferegov transferências especiais plans
  (`planos-acao-especiais`, `beneficiarios-especiais`) and a CNPJ to IBGE
  crosswalk for municipalities.

## Provenance

- The question, design, outcome, placebo and gate rules were stated by
  Gabriel in the planner prompt of 2026-12-03.
- The data check, the choice of the premium (Pix, pooled B and C, linear
  level) and the MDE computation are the worker session's (w-vague,
  2026-12-03).
- Option A (stop at design, park the idea, no campaign) was chosen by the
  planner on Gabriel's delegation, 2026-12-03. The idea is parked, not
  dead, because the obstacle is power and timing, not a refutation.

## Status

- 2026-12-03: parked at design. Gabriel's rule k3 was met by computation
  from design counts and campaign 0013's run record, before any data of this
  idea was read; no campaign was opened (planner, on Gabriel's delegation).

## Log

- Owner pull request "Idea 0016: strategic vagueness, parked at design": this file.
