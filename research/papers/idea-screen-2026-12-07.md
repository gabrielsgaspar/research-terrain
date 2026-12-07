# Idea screen, 2026-12-07: which idle promising ideas can become a powered campaign now?

Worker w-ideascout, planner run of 2026-12-07 (brief `w-ideascout`). Ideas
with status `promising` or `exploring` and no active campaign: 0010, 0013,
0017, 0019, 0021, 0030.

What was read: each idea file, its campaigns' reports and run records
(`research/campaigns/*/report.md`, `research/explore-runs/*/`), the follow-up
ideas (0026, 0027, 0029, 0032, 0034), `research/lessons.md` and
`research/agent-notes.md`. No confirmation-half or sealed data was read and
no new outcome estimate was computed. Every MDE below is 2.8016 x SE (80%
power, 5% two-sided; decision 0007; `terrain.power.mde_from_se`), from a
recorded SE of the same design or from treatment-side counts. Exploration
results quoted below come from finished, recorded runs.

One new count was made for idea 0030, from treatment-side data only:
`rain_monthly.parquet` (`data/derived/rain_exposure/38cf32cb2cceabf5/`, not
split by half, decision 0011) restricted to the national exploration lists
(2,783 towns), with `rain_exposure`'s rule (a month above the town's own
1981-2010 99th percentile). No MapBiomas value, no HAND value and no outcome
was read.

## Table

| Idea | Last blocked by (records) | Best design still open | Smallest effect worth knowing (stated first) | MDE (80%, 5%) | Novelty | Verdict |
| --- | --- | --- | --- | --- | --- | --- |
| 0010 amendments share of quota | Nothing failed. Campaigns 0011 and 0013 met no kill rule. Open: the registration decision (Gabriel's step); the quadratic fork's F 10.3 | Register campaign 0011's `log_pc` first stage and reduced form at h = 7.5% for the confirmation half, listing every fork tried | First stage 0.223 log points (25% more money); reduced form 0.0095 (25% of the mean deputy vote share, 0.0381). Both from Gabriel's brief of 2026-11-18 | First stage 0.101 (SE 0.0362); reduced form 0.0068 (SE 0.00242); quadratic first stage 0.149 | Partly explored (Baião and Couto 2017; Firpo, Ponczek and Sanfelice 2015). Adds the Pix-era cycles and a close-race reduced form on the deputy's votes | **GO** (registration) |
| 0013 what allies get | Main run killed (an empty cell); fork f1 survived. Visible minus fungible is underpowered by 18x (idea 0032). Classifier macro-F1 0.802 against 0.80 | Drop the declared-use split; linear Pix-minus-tied contrast in ln(1 + reais per inhabitant), cycles B and C (post hoc) | 0.223 log points (as 0010) | Linear Pix minus tied 0.133 (independent bound) to 0.183 (worst case); Poisson Pix minus tied 1.20 (SE 0.427); visible minus fungible 3.17 (SE 1.13) | Partly new: Pix studies are descriptive (Barbosa 2025); no close-race study of the instrument | **REDESIGN** |
| 0017 landowner mayors | Validity: e-1 placebo jump 0.233 (RI p 0.064); H1 has the wrong sign. Follow-up 0029 parked on R-POWER (MDE 0.345 for the placebo) | None that answers the validity question at power on this half | 0.15 log points of ITR per hectare (idea's k2: IPEA about 9%; Caldeira, Moreira and Silva's -13.6%) | Main run 0.136 (SE 0.0486); gate 0.11. Powered, but the 95% interval [-0.029, 0.161] already excludes -0.15 | Partly explored (Caldeira, Moreira and Silva 2023; Katovich and Moffette 2025) | **NO** |
| 0019 show timing | Neither declared reading fits; the rise sits in January-April. Follow-ups: 0027 parked (a general-election placebo shows a similar excess); 0034 killed on power in seven more states | Pool Paraná with more states once about 5,400 covered municipal town-windows exist (campaign 0034's lesson) | 10% of the baseline count (Bueno 2023, as idea 0034 states it) | Paraná alone 0.144 of baseline (realised); seven states 0.131; pooled about 0.097 to 0.109, depending on Paraná's formula | Partly new (no study of shows around the art. 75 cutoff found) | **NO** |
| 0021 brokers on the ballot | Sign opposite to the prediction and a pre-trend (trend p 0.029). Follow-up 0026 killed on power | None. With the trend, the 95% interval of the health share effect is [-0.00194, 0.00145], so a fall of 25% of baseline (0.0039) is already excluded | 25% of the baseline health-claim share 0.01552 (the main-run rule `power_mde_share`); no published size | 0.00187, or 0.12 of baseline (main run); 0.17 with the trend | New as far as found | **NO** |
| 0030 flood learning | Data: HAND (`merit_hand`) is not acquired, and needs a new Earth Engine mode; the MapBiomas cell panel needs a split build. Never gated | The idea's design, after the HAND acquire and the split build, with a counts-only gate (k1-k3) | 5 pp of the low-HAND share of new urban land (the planner's k3; no published anchor found) | Not computable yet. Worst case (SD 0.5) on the event counts below: 7.6 to 8.0 pp; 11.6 pp if only k1's 400 towns qualify | New as far as found (Kocornik-Mina et al. 2020 is global, night lights) | **REDESIGN** (data first) |

## Notes

### 0010: GO, as a confirmation registration

- **Last block.** Neither campaign 0011 nor campaign 0013 met a kill rule:
  `research/campaigns/0011-amendments-share-of-quota/report.md`,
  `research/campaigns/0013-amendments-mechanisms/report.md`. Two reports
  left one decision open: register one design for the confirmation half.
  0011 recommended registering after reading the by-cycle spread. 0013
  recommended waiting, because its quadratic fork f3 had F 10.3.
- **Power.** The registered half has its own rows. Its race count is not
  read here, so the MDE assumes about the same count as the exploration
  half (decision 0011 splits by municipality, nationally). The registration
  stays powered if the confirmation half has at least 476 close races at
  h = 7.5% (first stage) and 1,166 (reduced form); see the idea file. The
  quadratic, at its recorded SE 0.053, gives MDE 0.149, still under 0.223.
  So F 10.3 is a weaker instrument, not a design without power. The cycle C
  first stage alone (SE 0.0899, MDE 0.252) is not powered, so a registration
  must test the pooled estimate, not a single cycle.
- **Novelty.** Baião and Couto (2017) use a regression discontinuity on the
  mayor's party and find more amendments proposed to, and paid to,
  co-partisan mayors' towns. Their panel finds that only amendments paid as
  transfers to town halls bring votes, mostly where the mayor is a
  co-partisan (abstract). Firpo, Ponczek and Sanfelice (2015) use close
  Chamber races: deputies favour towns important to their election, and
  voters reward money brought home. Our design adds three things: the
  2016-2024 cycles, when the Pix instrument and mandatory amendments
  arrive; money measured per inhabitant; and the vote change as a
  close-race reduced form. Novelty is moderate.
- **Who acts.** Registration is Gabriel's step. The planner prepares it on a
  branch and never merges it (AGENTS.md, planner section). It must list
  every fork tried: campaign 0013's f1, f2 and f3 (decision 0015, F10).

### 0013: REDESIGN

- The declared contrast visible minus fungible cannot be powered: MDE 3.17
  log points against 0.17 (idea 0032's pre-check, from SE 1.13 in
  `research/explore-runs/0013/45061701322.md`). The services and fungible
  groups are thin (Pix first-stage F 1.75 and 3.72).
- The instrument contrast is powered in the linear scale. The recorded
  linear SEs are Pix (B and C) 0.0409 and tied 0.0244, pooled from B 0.0409
  and C 0.0304 (same record). That puts the MDE of Pix minus tied between
  0.133 (independent) and 0.183 (perfectly opposed), under 0.223. The
  Poisson version, as declared, has MDE 1.20.
- Both linear terms have been seen, so the linear contrast is post hoc
  (R-POSTHOC). It can count only on the confirmation half, for example as a
  secondary line of 0010's registration. The declared-use classes would
  also need an official anchor (R-OFFICIAL, decision 0022) before any reuse.

### 0017: NO

- The design is powered: MDE 0.136 at the main run's SE, against 0.15.
  But the exploration estimate is b 0.066 (SE 0.0486,
  `research/explore-runs/0017/47314039292.md`). Its 95% interval
  [-0.029, 0.161] already rules out the predicted cut of 0.15. The pre-term
  jump (0.233) is larger than the effect, and testing it is not powered
  (idea 0029: MDE 0.345). Novelty is lower than at filing:
  Katovich and Moffette (2025, *Economic Journal*) already use close
  mayoral races with landholders' properties, though on land use, not
  taxation.

### 0019: NO

- Paraná has been analysed in full. Its realised MDE share is 0.144
  (`research/explore-runs/0019/47194444515.md`), against the 10% that idea
  0034 took from Bueno (2023).
- The seven-state gate was killed at 0.1314
  (`research/explore-runs/0034/47910587974.md`). Pooling it with Paraná by
  inverse variance gives about 0.097 (with Paraná's realised 0.144) to
  0.109 (with its gate figure 0.1937). That is at the 10% bar at best. Half
  the pooled rows (Paraná) are post hoc, and campaign 0028's
  general-election placebo showed a similar January-April excess.
- What would reopen it: about 5,400 covered municipal town-windows from
  states not yet read (lesson of 2026-12-07, idea 0034).

### 0021: NO

- Powered (MDE 0.12 of baseline, `research/explore-runs/0021/47222098152.md`;
  0.17 with the trend, `research/explore-runs/0021/47265270333.md`), and the
  exploration estimate points the other way. With the treated-town trend,
  the effect is -0.000244 (SE 0.000864). Its interval excludes a fall of 25%
  of the 0.01552 baseline.
- The neighbour-free redesign (idea 0026, campaign 0027) was killed on power
  in both plan steps. No other open design is known.

### 0030: REDESIGN, data first

- Treatment-side counts (new, this screen). These are exploration-half towns
  by the year of their first month above the town's own 1981-2010 99th
  percentile, 2008-2024:

  | 2008 | 2009 | 2010 | 2011 | 2012 | 2013 | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021-2024 | none |
  | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
  | 553 | 595 | 199 | 166 | 46 | 183 | 119 | 71 | 117 | 44 | 29 | 19 | 25 | 217 | 400 |

  - 2,166 towns have a first event in 2008-2020.
  - 1,148 of them (53%) fall in 2008-2009, and 1,189 towns already had such
    a month in 2004-2007. Leaving those out, 1,367 towns have a clean first
    event in 2008-2020, 774 of them in 2008-2009.
  - Towns have 1.84 such months on average in 2008-2020 (median 1,
    75th percentile 3), so "first event" is often the first of several.
  - k1 (400 towns) is not binding on events. The binding counts are the
    fringe cells (at least 50 per town; designer's warning) and the late
    cohorts' controls.
- **Power cannot be closed yet.** The k3 MDE needs the 2004-2008 spread of
  the low-HAND share of new urban land, and HAND is not built.
  - Worst case (a share's SD of at most 0.5, 1,367 or 2,166 treated towns
    against the 400 never hit): MDE 8.0 or 7.6 pp, against 5 pp.
  - If only 400 towns pass the fringe floor: 11.6 pp.
  - Power needs the real SD to be at most about 0.3, or the within-town
    contrast of low- and high-HAND cells to remove most town-level noise.
- **The 5 pp has no published anchor.** It is the planner's k3. The next
  pre-check should state it from a source, or say it rests on judgement.
- **Before any build.**
  - Gabriel should know MERIT Hydro's co-authorship request (idea file).
  - The `merit_hand` acquire needs a new `terrain.earthengine` mode (an
    owner PR).
  - Then the split build of the MapBiomas cell panel, and a counts-only
    gate.
  - A rule worth fixing before that gate: require no 99th-percentile month
    in 2004-2007, so that "first" means first. This is not added to the
    idea here, because 0030 is not this screen's GO.

## Sources

- Baião and Couto (2017), "A eficácia do pork barrel: a
  importância de emendas orçamentárias e prefeitos aliados na eleição de
  deputados", *Opinião Pública* 23(3): 714-753, doi
  10.1590/1807-01912017233714
  (https://periodicos.sbu.unicamp.br/ojs/index.php/op/article/view/8651196;
  abstract read via Consensus, full text not read).
- Firpo, Ponczek and Sanfelice (2015), "The relationship
  between federal budget amendments and local electoral power", *Journal of
  Development Economics* 116: 186-198, doi 10.1016/j.jdeveco.2015.04.005
  (https://econpapers.repec.org/RePEc:eee:deveco:v:116:y:2015:i:c:p:186-198;
  abstract only).
- Barbosa (2025), "Transferências especiais 'PIX' para quem?",
  *Cadernos de Finanças Públicas* (abstract via Consensus,
  https://consensus.app/papers/details/w:c121a144-6f27-4d08-b891-e9b813f1bb90/):
  descriptive, 2020-2023.
- Caldeira, Moreira and Silva (2023), "Clientelismo
  e descentralização do imposto sobre terras rurais no Brasil", *Revista
  Brasileira de Ciência Política* 42, doi 10.1590/0103-3352.2023.42.272008.
- Katovich and Moffette (2025), "Does Local Politics Drive
  Tropical Land-Use Change? Property-Level Evidence from the Amazon", *The
  Economic Journal* (abstract via Consensus,
  https://consensus.app/papers/details/w:329399fd-72a4-423e-840d-30a01d944c82/).
- Bueno (2023), *American Journal of Political Science* (as cited in
  `research/ideas/0034-show-ban-eight-states.md`).
- Kocornik-Mina, McDermott, Michaels and Rauch (2020),
  "Flooded Cities", *AEJ: Applied* 12(2) (as cited in
  `research/ideas/0030-flood-learning.md`). A web search on 2026-12-07
  found no Brazil-specific study of urban growth after floods; the nearest
  are global descriptive studies of floodplain urbanisation (Environmental
  Research Letters 2022, https://doaj.org/article/69d20670305c4f369fb60896093e9360).
- Shows and the art. 75 cutoff: web search on 2026-12-07 found no study of
  spending timing around the cutoff.
- Ballot names and public provision: web search on 2026-12-07 found Boas's
  work on ballot titles (https://people.bu.edu/tboas/dynasties.pdf) and
  Pardelli and Peveri (2025,
  https://thedocs.worldbank.org/en/doc/ba22d404ef87ba9e207f09b4866b8a8b-0350012025/original/Julieta-Peveri-Pardelli-state-capacity-informality-clientelism-2025-01.pdf)
  on state capacity and patronage hiring; neither tests ballot-name brokers
  against service arrival.
