# Idea candidates, wave 9, 2026-12-08: follow the one positive signal, with honest power

Worker w-ideas6, planner run of 2026-12-08 (decided by the planner under
Gabriel's delegation of 2026-12-03, extended 2026-12-05 and 2026-12-07).
The task: 4-8 candidates that build on campaign 0037's Pix-to-allies
signal or test Paper 1's open links, each with an MDE from the exact
planned model fitted to a pre-period or placebo outcome on the same units
(2.8 x that SE), and a margin MDE / smallest effect of at most 0.8. Two
pass and became ideas 0043 and 0044; both are post hoc.

## What the night showed, and the rule this wave adds

- Exploration half, 2026-12-07/08: campaign 0037 (post hoc) found allied
  towns get the deputy's money as Pix, not tied transfers (0.254 log
  points, 95% 0.163 to 0.345, `research/explore-runs/0038/47959494013.md`).
  0036 (disasters), 0039 (RP9 claiming) and 0040 (money for mayors who can
  run) were precise or well-powered nulls; 0038 (credit claiming) was
  underpowered; 0041 (Pix pass-through, 1.348 reais per real) is likely
  confounded (lead 0.20, flypaper 3.6) and its realised MDE was 0.394
  against a stand-in of 0.165 (`research/explore-runs/0041/48014369348.md`).
- Three gates overstated power (0038: 0.197 to 0.276; 0039: 0.200 to
  0.259; 0041: 0.165 to 0.394) because the base rate or SE came from another
  period, another row set or a stand-in outcome that did not share the
  design. So here every MDE is the clustered SE of the planned estimator,
  on the planned rows, with the planned fixed effects, for an outcome the
  treatment cannot have moved; and where a realised SE of a real outcome
  on the same rows is on record, the larger of the two binds.

## What was read, and what was not

- Records: both paper dossiers, `research/papers/paper1-stage1-draft.md`,
  the reports of campaigns 0036-0040, campaign 0041's file and main record
  `research/explore-runs/0041/48014369348.md`, the two earlier candidate
  files, the last 15 lessons, every idea's title and status, and
  `research/explore-runs/0013/45061701322.md` (to see what of the
  declared-use split was already read).
- Bucket, exploration half only (derived files): `amendments_panel` B and C,
  `amendments_objects` B and C (schema only), `amendments_monthly` B (pre
  window only: months up to 2020-09), `mayor_incumbency_panel` 2016 and
  2020 (the 2020 file without `party_wins_next` or money), and
  `function_spending_panel` 2016-2019. The only outcomes fitted are
  pre-period ones: pre-window money of cycle B (before the 2020 election),
  the 2016 cohort's `party_wins_next` (the 2020 re-run, read before in
  campaign 0014), and 2016-2019 town spending. Only SEs and counts were
  printed; no coefficient. Nothing of 2021-2026 money or spending, nothing
  sealed, nothing of the confirmation half.
- Scripts (outside the repository): `power_rd.py` and `power_town.py` in
  the worker's scratchpad
  (`/tmp/claude-1000/s/084868770828/scratchpad/code/`). Every number below
  is copied from their output.

## Table

MDE = 2.8016 x SE (80% power, 5% two-sided; decision 0007). Margin = MDE /
smallest effect worth knowing; it must be at most 0.8.

| # | Claim | Design | Main threat | Smallest effect worth knowing (source) | Honest-power MDE (exact model, placebo outcome, same units) | Formula or recorded MDE | Margin | Post hoc | Novelty (closest) | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C1 | Towns whose mayoralty the deputy's party narrowly won in 2020 get more of her Pix in Jan 2023-Sep 2024, the run-up to the mayor's re-run (where the curse reversed) | 0037's estimator on cycle B rows (3,894 rows, 806 races at h 7.5%), outcome ln(1 + late-window Pix / pop); needs cycle B months extended to 2024-10 (small owner build) | Carry-over of 2021-22 commitments (split by budget year reported); 2018 deputies not re-elected stop writing amendments | 0.223 log points, ln 1.25 (Gabriel's 25% rule, idea 0010, campaign 0011 k3) | Pre-window all money: SE 0.0477, MDE 0.134 (h 10%: 0.119) | Recorded realised SE of post-window Pix on cycle B: 0.0515, MDE 0.144 (`research/explore-runs/0013/45061701322.md`) | **0.65** (binding: recorded) | Yes (0037) | Partly new: Baião and Couto (2017), Brollo and Nannicini (2012), Gainza et al. (2021) | **Idea 0043** |
| C2 | Allied Pix is paid in the deputy's own election year (Jan-Sep of 2022, 2026) more than the year before: paying the broker | 0037's rows (B and C), outcome ln(1 + Pix Jan-Sep t1 / pop) - ln(1 + Pix of t1-1 / pop); `amendments_monthly`, no build | Plan-filing delays in newly allied towns; calendar rules hit both sides | 0.223 (as C1) | Pre-window timing placebo (Jan-Sep 2020 minus 2019, all money), cycle B alone: SE 0.0389, MDE 0.109 (h 5%: 0.128; 10%: 0.097) | Pooled B and C: about 0.79 x the B-only SE (recorded pooled-to-B ratio) | **0.49** (B alone; pooled lower) | Yes (0037) | Partly new: Baião and Couto (2017), Bueno (2021), Firpo et al. (2015), Novaes (2017) | **Idea 0044** |
| C3 | Allied towns' Pix is declared for visible uses (official function codes) more than other towns' | 0037's rows, ln(1 + visible Pix / pop) - ln(1 + other Pix / pop); a build to carry plan function codes onto payments (R-OFFICIAL) | Both linear terms on model labels were already read: visible 0.256 (SE 0.0397), fungible 0.0237 (SE 0.0123), `research/explore-runs/0013/45061701322.md` | 0.223 | Not computed: the only pre-period with Pix on these rows is cycle C's pre window, the outcome window of C1 | From recorded SEs: 0.116 (independent terms) to 0.146 (worst case) | 0.52-0.65 | Yes, and set after seeing | Low: the split was explored in campaign 0015 (idea 0013) | Not filed: every rule would be "set after seeing"; at most a confirmation-list line |
| C3b | (Same, on declared vagueness: no plan or vague plans) | As C3 | As C3 (fungible includes vague and no-plan) | 0.223 | As C3 | As C3 | - | Yes | Low | Not filed |
| C4 | Pix to allies precedes the incumbent party's gains: the 2020 cohort's re-election jump rises with the party's federal bench in the state (more deputies, more allied Pix) | `mayor_incumbency_panel` 2020, campaign 0014's estimator (triangular, h 0.135, clustered), win x bench (SD-standardised) | Bench size is a party trait (about 30 values); first stage on town money was flat (S5) | A third of the swing, 0.072, times CV(bench) inside h = 0.842: 0.0606 per SD (dossier, section 3) | Same model on the 2016 cohort (2,894 rows): SE of win x Z 0.0347, MDE 0.0972 per SD | Dossier rule: 0.104 per SD | **1.60** | Post hoc to campaign 0014 | Partly explored (S4, connected parties) | Fails |
| C5 | Fiscal-boom rival with a new source of variation: at FPM population brackets, more formula money raises the incumbent party's re-election, 2020 cohort | Winners' towns, local linear in ln population minus the nearest of 17 bracket thresholds (Decreto-Lei 1.881/1981), threshold effects, bandwidth 0.10-0.20 | Population sorting at brackets; tests the level of formula money, not the 2021-24 growth | 0.052: a third of the swing (0.072) carried by the 2020 term's 0.276 log points of formula growth (idea 0037's profile) is 0.26 per log point, times about 0.2 log points of FPM at a bracket (judgement on the coefficient table) | Same model on the 2016 cohort's re-run: SE 0.0466-0.0598, MDE 0.130-0.168 (1,173-1,569 towns; 2020 has 1,204-1,582) | - | **2.5-3.2** | Post hoc to campaign 0014 | Known design: Litschig and Morrison (2013), Brollo et al. (2013) (not re-read) | Fails |
| C6 | Allied towns spend more on visible functions in the election year: town-level close races where only one finalist's party has a federal bench | `mayor_incumbency_panel` 2020 (one bench finalist, 359 towns inside h 0.135), outcome ln visible spending (functions 13, 15, 20, 26, 27) of 2024 minus 2021-23 | The first stage is diluted: the extra Pix is a few reais per inhabitant | About 0.01-0.02 log points (judgement: extra allied Pix of a few reais per inhabitant against visible spending of hundreds) | Same model, 2019 minus 2016-2018: SE 0.224, MDE 0.627 | - | above 30 | Yes (0037) | Partly explored (idea 0032, W3) | Fails |

## Why C1 and C2

- **C1 (idea 0043)** is the open link of Paper 1 in its sharpest form:
  allied Pix in the 21 months before the 2024 re-run, the election where
  the curse reversed. It is the deputy-side counterpart of campaign 0040's
  null (deputies did not tilt election-year money toward eligible mayors
  in general): 0040 asked about any eligible mayor; C1 asks about allied
  ones, where 0037 found the money moves. It needs one small owner build
  (cycle B's months to 2024-10, budget year kept). Its binding MDE is a
  realised SE of a real Pix outcome on the same rows, so the gap that sank
  0038, 0039 and 0041 should not recur; the pre-window stand-in agrees
  (0.134), and the density of 2023-24 Pix rows in cycle C (7.8%) matches
  the recorded outcome's (7.3%).
- **C2 (idea 0044)** asks what the allied premium is for: payment to a
  broker before the deputy's own election, or something else. No build:
  `amendments_monthly` holds the months. Its stand-in is the same timing
  contrast one cycle earlier, on the same rows and model.
- Both are post hoc, so only one can hold the post-hoc slot at a time, and
  their results go to the confirmation list only. C2 can start at once; C1
  needs its build first. C2's gate must not use cycle C's pre window (2023
  to 2024), which is C1's outcome window.

## What failed, in one line each

C4 (bench dose) and C5 (FPM brackets) fail by factors of 1.6 and 2.5-3.2,
so the fiscal-boom rival still has no design at power on this half; C6
fails by more than 30; C3 passes on paper but its terms were already read,
so every rule would be set after seeing.

## Sources

- Baião and Couto (2017), "A eficácia do pork barrel", *Opinião Pública*
  23(3) (abstract):
  https://consensus.app/papers/details/w:2ced80f5-2389-40b5-88fd-e5620c304dd7/
- Brollo and Nannicini (2012), "Tying Your Enemy's Hands in Close Races",
  *APSR* 106(4) (abstract):
  https://consensus.app/papers/details/w:1f475f6b-9ffe-41bd-b076-9c2e71475211/
- Gainza et al. (2021), "The electoral bias", *Regional Studies*
  (abstract):
  https://consensus.app/papers/details/w:a18d6079-510d-4614-8ef1-0b0183e1f8e6/
- Ferreira et al. (2021), "Grants for Whom and Why?", *The Developing
  Economies* (abstract):
  https://consensus.app/papers/details/w:08986a7b-7876-48fd-a9bd-9b130e661407/
- Bueno (2021), "The Timing of Public Policies: Political Budget Cycles
  and Credit Claiming", *AJPS* (abstract):
  https://consensus.app/papers/details/w:0bd43e41-0a3a-442b-a516-ed7e77e1335b/
- Firpo et al. (2015), "The Relationship between Federal Budget Amendments
  and Local Electoral Power", *Journal of Development Economics*
  (abstract):
  https://consensus.app/papers/details/w:12528ff7-b301-4af2-bc6b-06487d04ecc3/
- Novaes (2017), "Disloyal Brokers and Weak Parties", *AJPS* (abstract, as
  cited in `research/papers/idea-candidates-2026-12-08.md`).
- Press counts of 2024 Pix and mayors' re-election (web, unverified,
  descriptive): Congresso em Foco,
  https://www.congressoemfoco.com.br/coluna/5838/emendas-reelegeram-90-dos-prefeitos-de-municipios-beneficiados ;
  Jornal Opção,
  https://www.jornalopcao.com.br/politica/prefeitos-em-busca-de-reeleicao-receberam-r-23-bilhoes-em-emendas-pix-634229/ ;
  Transparência Internacional's 2024 Pix report,
  https://transparencia.org.br/downloads/publicacoes/emendaspix2024.pdf .
- Litschig and Morrison (2013), *AEJ: Applied*; Brollo, Nannicini, Perotti
  and Tabellini (2013), *AER* (known; not re-read in this wave).
