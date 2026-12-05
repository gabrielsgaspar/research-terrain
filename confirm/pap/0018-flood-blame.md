# Pre-analysis plan 0018: who gets blamed for the 2024 Rio Grande do Sul floods?

Registered specification: `confirm/specs/0018-flood-blame.yaml`. Registered analysis:
`src/terrain/registered/r0018/` (`0018_flood_blame`). Idea: `research/ideas/0018-flood-blame.md`.
Date: 2026-12-04.

Gabriel asked for this registration on 2026-12-04 ("Register RS-floods design"). The
design was decided by the planner under Gabriel's delegation of 2026-12-03, and written
here by a worker session. This is the repository's first registration under `confirm/`.

**What has been read before this plan.** For idea 0018, counts only: the number of
polling places and towns inside the flood layers, on the exploration half (the counts
check of 2026-12-03, in the idea file). **No vote outcome of this idea has been read on
either half.** No turnout, vote share or result was looked at for any polling place,
flooded or dry. No campaign ran on this idea, so no fork was tried (decision 0015, F10:
none to list).

## 1. Hypotheses and predicted signs

**H1 (primary, the only confirmatory test, `h1_flooded`).** Within a town of the Guaíba basin, the
change from 2020 to 2024 in the first-round mayoral vote share of the 2020 winner's
party, at polling places inside the validated Sentinel-2 flood extent of 6 and 8 May
2024, differs from the change at dry polling places of the same town.

The test is two-sided. Two theories predict opposite signs, and this plan favours
neither:

| Theory | Predicted sign of H1 | Reasoning |
| --- | --- | --- |
| Blind retrospection (Achen and Bartels 2016) | negative | Voters punish incumbents for harm no one controls. |
| Rewarding relief (Healy and Malhotra 2009; Bechtel and Hainmueller 2011, about +7 points after the 2002 Elbe flood) | positive | Voters reward the response to a disaster. |

The estimate's sign says which theory the data favour; section 7 says what counts
against each.

## 2. Outcome, unit, window and data

**Unit.** A polling place of 2024 in Rio Grande do Sul (`flood_places`, key: IBGE code,
zone, place number) that:

1. has a coordinate inside the Guaíba basin layer (`rhguaiba_bacia`), the area the
   flood layers cover;
2. has a Hidalgo `panel_id` that is also on a 2020 place of the same town (`polling_places`);
3. is in a town with at least one flooded and at least one dry such place;
4. is in a town where the party standing for the 2020 winner's party had a first-round
   mayoral candidacy with counted votes in 2024 (otherwise its 2024 share is 0 by
   construction, and the change says nothing about the flood);
5. has valid mayoral votes in both 2020 and 2024.

Rules 1-4 are fixed before any vote is read: rule 3 counts the places that meet rules 1
and 2, by the real flood flag, and rule 4 uses the list of candidacies only. The
votes of a unit in a year are the sum over every place of that year with its `panel_id`
in the same town (a panel place can be split or merged across years).

**Outcome** (`mayor_party_share_change`). Y = s2024 - s2020, where s is the first-round
mayoral share at the unit, in the ordinary election, of valid votes (candidate votes not
annulled in the results, `section_votes`):

- s2020: the share of the 2020 winner's party. The winner is the candidacy with the most
  counted votes (`tse_results`, summed over zones) in the town's deciding round (round 2
  where there was one); a tie goes to the smaller candidacy key (`sq_candidato`). A mayor runs under
  the party's number, so the party is the number voted for.
- s2024: the share of every 2024 party that stands for it: its successor through the
  mergers approved from 2021 to 2024 (`src/terrain/parties.py`, frozen in the registered
  code: PSL and DEM into União Brasil, PROS into Solidariedade, PTB and Patriota into PRD,
  PSC into Podemos, which took PSC's number), and every party of that successor's 2024 federation (from the 2024
  results file's party and federation numbers; for example PCdoB's 2020 mayor is followed
  by the PT, PCdoB or PV candidate of the Brasil da Esperança federation).

**Window.** The 2021-2024 term, in which the flood fell (April-May 2024): its start (the
October 2020 election) and its end (the October 2024 first round). In the specification,
`outcome.window: term_years`.

**Data** (all in `data/catalog.yaml`):

- `flood_places` (built from `ufrgs_flood_rhguaiba`, `polling_places` and
  `tse_polling_places`): treatment, panel and sections. Treatment only; it is not split by
  half (decision 0003).
- `section_votes` (2016, 2020, 2024, RS) and `tse_results` (`candidate_votes`, 2016, 2020,
  2024): votes. Both are treatment-side tables in decision 0003's sense, so their
  confirmation-half rows are in `data/derived/`, not `sealed/`. The protection is
  procedural: the registered code reads them only after the treatment is assigned
  (section 3), and nothing else reads them for this idea's outcome.
- `tse_general_sections_rs` (2022, 2026): only for S4 and S5.

Every input file is checked against its manifest's SHA-256 at run time.

## 3. Treatment, exposure and the counterfactual

**Treatment** (`flooded`). The 2024 coordinate of the place is inside the union of three
UFRGS layers (Zenodo record 12593168, v1.1): the validated Sentinel-2 water of 6 May 2024,
the Sentinel-2 mud of 6 May, and the validated Sinos-Gravataí water of 8 May (3,950 km²).
Points are tested in SIRGAS 2000 / UTM 22S; a point on the boundary is outside. These are
the rules of the counts check of 2026-12-03.

**Comparison.** Flooded against dry places of the same town (town fixed effects), so
everything common to a town (its mayor, its relief money, its campaign) is held fixed.
The counterfactual is the change the flooded places would have shown had they stayed dry,
estimated by the dry places' change in the same town.

**The shuffle** (`confirm-run`). The flood layers are public, so the blind is the
treatment, not the data. One row per 2024 basin place (both halves) goes through the
runner's `RunContext.assign` before any vote is read, with three pairs of sides:
(`flooded`, `dry`), (`flooded_100m`, `dry_100m`), (`flooded_ada`, `dry_ada`). In the
shuffled run each place's sides are swapped on one coin flip seeded by the
specification's hash, so the shuffled treatment is independent of the real one and of
every vote; a working pipeline finds nothing. In `unblind` the sides stay as they are.
The specification names this shuffle `close_pair_swap` because that is the runner's name
for it; there are no close races. The samples (rules 1-4, and their versions below) come
from the real flags and are the same in both runs.

## 4. Placebo

`placebo_flooded`: the same comparison one term earlier. Y = s2020 - s2016 for the party of
the 2016 winner (followed through the mergers to 2020; there were no federations), with
the unit rules applied to that panel: a `panel_id` on 2016, 2020 and 2024 places of the
town, a town with a flooded and a dry such place, and a 2020 candidacy of the party. The
treatment is the same 2024 flood flag. It should be about 0.

## 5. Inference

- **Estimator.** OLS of Y on `flooded` with town fixed effects, one row per unit,
  unweighted.
- **Confirmatory p value.** Randomisation inference: `flooded` is re-assigned within town
  by a uniform permutation (the number of flooded units in each town is kept), 2,000
  draws, numpy PCG64 with seed 20261204. Two-sided p = (1 + #{|b_draw| >= |b|}) / (2,000 +
  1).
- **Also reported, not used for the test.** Standard errors clustered by town (CR1:
  G/(G-1) x (N-1)/(N-2), pyfixest's default), their t(G-1) p value and 95% interval, and the
  mean change at dry units.
- **Alpha.** 0.05, one confirmatory test (no multiple-testing correction).
- **Power.** Not known. Computing it would need the spread of the outcome, which this plan
  never read on either half (kill rule k2 was never computed). On the exploration half the
  counts check found 113 flooded places in 18 towns, most in Porto Alegre; most of the
  worst-hit towns (Canoas, São Leopoldo, Eldorado do Sul, Encantado, Estrela, Roca Sales,
  Muçum, Arroio do Meio) are on the confirmation half. A null result must be read with
  its interval, not as evidence of no effect.

## 6. Secondary analyses, listed in full

None is confirmatory; each is reported with its randomisation p value, clustered SE and
counts. Anything else is exploratory and labelled so.

| Name | What changes from H1 |
| --- | --- |
| `s1_turnout` | Y = turnout 2024 - turnout 2020; turnout = every first-round mayoral vote cast at the unit (candidate, blank, null) over its registered voters (`QT_ELEITOR_SECAO` summed over its round-1 sections, `flood_sections`). Rule 4 is dropped; units need registered voters in both years. |
| `s2_flooded_100m` | Treatment: within 100 m of the extent; rule 3 with that flag. |
| `s3_flooded_ada` | Treatment: inside the directly affected area layer (ADA) of 6 May; rule 3 with that flag. |
| `s4_pt_president` | Y = PT's share (number 13) of valid presidential votes, round 1, 2026 - 2022. Unit: every 2024 basin place with a coordinate, in a town with a flooded and a dry one (no panel needed); the 2022 and 2026 sections are linked to the 2024 place of the same (TSE town code, zone, section). Valid = every number but 95-98. |
| `s5_governor_party` | As S4 for governor: in 2022, Eduardo Leite's PSDB (45); in 2026, the candidate Leite's party backed. Leite was in the PSD from 2025; the PSD ran no RS governor candidate in 2026 and is in the coalition of MDB's candidate (15), per the TSE 2026 candidate file read on 2026-12-04 (candidacies and coalitions only, no result). So Y = share(15, 2026) - share(45, 2022). |
| `x_h1_flooded_explore`, `x_placebo_flooded_explore` | H1 and the placebo on the exploration half. |
| `x_h1_flooded_both`, `x_placebo_flooded_both` | H1 and the placebo on both halves pooled. |

S4 and S5 run only if `tse_general_sections_rs` has been acquired before the run;
otherwise they are recorded as not estimable and `general_data` is 0.

**The exploration half.** It was never used for any outcome of this idea, so it is a
second, untouched sample. The worker recommended reporting it (alone and pooled with the
confirmation half) as labelled secondary estimates in the same run, because the event is
unique and the pooled sample has about twice the flooded places. Decision 0001 is kept:
the confirmatory test is on the confirmation half only. The planner may remove these four
rows before registering; if it does, this paragraph and the table change with them.

**Counts reported with every run** (numbers only): units, towns with variation and
flooded units of each estimate; towns where the party standing for the winner's party did
not run; 2020 basin places of the confirmation half flooded by their 2020 coordinate whose
`panel_id` is on no 2024 place of the town (`flooded_2020_places_not_in_2024_panel`:
attrition from places moved after the flood); 2024 sections the TSE records as moved from
another place (`sections_moved_2024`); and for S4 and S5, the 2022 and 2026 sections with
no 2024 section.

## 7. What counts against each theory

- **H1 significant and negative** (RI p < 0.05): evidence for blind retrospection and
  against rewarding relief, at the scale of the mayor's party.
- **H1 significant and positive**: evidence for rewarding relief and against blind
  retrospection.
- **H1 not significant**: neither theory is supported at the polling-place level. With
  power unknown, the 95% interval says which effect sizes are ruled out; an interval that
  excludes ±7 points counts against an Elbe-sized effect in either direction.
- **Placebo fails** (|placebo| above 2 points and RI p < 0.05, idea 0018's k3): flooded and
  dry places were already trending apart, and H1 is reported as not credible whatever
  its p value.
- **The shuffled run finds something** (a confirmatory p < 0.05 with shuffled treatment):
  the pipeline is checked before `unblind`, as the runner requires.

## 8. Limits

- **One event.** One flood, one state, one basin, the largest in the state's records, in
  towns where the flood dominated the campaign. The result would say little about smaller
  or repeated disasters, or other states.
- **Moved places.** The TRE-RS moved about 57 polling places in 27 towns after the flood.
  A flooded place that moved and got a new `panel_id` leaves the panel; its voters may
  vote at a dry place in 2024. Both bias H1 towards zero. The counts above measure it;
  nothing is re-weighted.
- **Within-town comparison.** Relief that reached the whole town (the federal Auxílio
  Reconstrução, the state's civil defence) is held fixed; H1 measures the extra response of
  flooded neighbourhoods, not the town-level effect.
- **Party, not candidate.** Where the 2020 mayor's party ran someone else in 2024, H1
  measures the party.

## 9. How it runs

1. The data: the `ufrgs_flood_rhguaiba` and `tse_general_sections_rs` acquires and the
   `flood_places` build (owner data PR), each recorded in `data/manifests/`.
2. `confirm-run` (shuffled) on `confirm/specs/0018-flood-blame.yaml`, after Gabriel
   approves the `unblind` environment; its ledger entry is merged.
3. `unblind` (real, once), dispatched by Gabriel only.

Neither run is part of this registration.
