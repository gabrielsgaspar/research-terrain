# Campaign 0016 report: Did legislators' budget power end the incumbency curse? Seat holders' vote share and the mayor's party winning again, 2016 and 2020

What we tested: whether, in close mayoral races on the exploration half in 2016 and 2020, the incumbency effect of a mayor's party is larger where the town's federal-deputy vote went to the party's seat holders (S) than where it did not, using a gate run, a main run and one fork of the gate.
What happened: the gate (s2) and the main run (s4) survived with no kill rule met, the main run's primary estimate (L1) was -0.0862 (randomisation p 0.112) and money per head did not rise with S, and fork f1 (s6), which defines high by S / P, also survived.
What it means: on the exploration half there is no sign that high S raises the incumbency effect, and because money per head is flat in S, S does not measure access to money here; nothing here is a finding.
Decisions for you: 2 decisions, the first being the idea's status, where the agent recommends `parked`.

## Summary

Step s1 was a task (#519, PR #521) and built the gate script. Step s2 ran the gate (PR #525, run 46432676397). It passed every kill rule: join rate 1.0, balance omnibus p 0.7251374312843578, no placebo failure, minimum detectable effect 0.16478410305689184 against a limit of 0.23, and 897 races in the smallest cell. Step s3 was a task (#526, PR #528). Step s4 ran the main run (PR #529, run 46438679466); its one kill rule (finite estimates) was not met. Its reading, declared before the run, is "undecided": L5 (money per head) is flat and L1 and L2 are not positive. Fork f1 (s5 and s6, PR #531 and PR #532, run 46442455893) re-ran the gate with high defined by R = S / P and passed every rule. The idea as first written met no kill criterion. Nothing here is a finding.

## What ran

From the tick's ledger (`research/campaigns/0016-budget-power-link/ledger.md`):

- s1 (task, #519, PR #521): done, merged.
- s2 (explore run, PR #525, run 46432676397): done, survived. Record: `research/explore-runs/0014/46432676397.md`.
- s3 (task, #526, PR #528): done, merged.
- s4 (explore run, PR #529, run 46438679466): done, survived. Record: `research/explore-runs/0014/46438679466.md`.
- s5 (f1, task, #530, PR #531): done, merged.
- s6 (f1, explore run, PR #532, run 46442455893): done, survived (fork). Record: `research/explore-runs/0014/46442455893.md`.

## Results and their limits

These are exploration-half results. Nothing here is a finding. A result from the exploration half is a reason to register a design, not a conclusion. The idea was formed after campaign 0014's main run, on the same exploration half, so this is a further look at data already analysed. Sources: `research/explore-runs/0014/46432676397.md`, `research/explore-runs/0014/46438679466.md` and `research/explore-runs/0014/46442455893.md`.

Gate (s2, `research/explore-runs/0014/46432676397.md`), h = 0.135:

- Join: 9100 of 9100 party cells of the amendment panel found in the incumbency panel (rate 1).
- Measure S: median 0.07222, terciles cut at 0.02299 and 0.1557.
- Races per cell inside h: 2016 low 946, 2016 high 998, 2020 low 940, 2020 high 897.
- Balance of high minus low: omnibus p 0.725; smallest p 0.228 (finalist_eligible).
- Placebos: party_held_mayor_lag b 0.0363 (randomisation p 0.485); pre_money_pc b 0.0783 (randomisation p 0.518). Neither fails.
- Power: minimum detectable effect 0.165, against the 0.23 limit.

Main run (s4, `research/explore-runs/0014/46438679466.md`), Holm-adjusted over three:

- L1 (party wins, high minus low): b -0.0862 (SE 0.0536, 95% interval [-0.191, 0.0189]), randomisation p 0.112, Holm p 0.336, 4843 rows in 2746 races.
- L2 (win x S_z): b -0.012 (SE 0.0681), randomisation p 0.864, Holm p 1.
- L3 (finalist wins, eligible rows): b -0.0119 (SE 0.0628), randomisation p 0.857, Holm p 1, 3697 rows.
- L4 (descriptive): 2016 high minus low -0.0369 (randomisation p 0.614); 2020 high minus low -0.135 (randomisation p 0.0785); 2020 minus 2016 -0.0985 (randomisation p 0.36).
- L5 (money per head, high minus low): pooled b 0.0417 (SE 0.167, randomisation p 0.806); 2016 -0.0401; 2020 0.123. The record says L5 is flat or negative: S does not measure access to money here, and L1 to L3 cannot be read as a link.
- L6 (six cells): the "low" cell b 0.11 (randomisation p 0.0055) and low minus none b 0.127 (randomisation p 0.0395). High minus none is 0.0412 (randomisation p 0.535). These are descriptive and were not Holm-adjusted.
- Robustness (no randomisation p): terciles t2 minus t0 -0.0758 (clustered p 0.249); uniform kernel at 10% b -0.109 (clustered p 0.0508); with controls b -0.0858.
- The reading declared before the run: l5_positive 0, link_positive 0, near_zero 1, verdict undecided.

Fork f1 (s6, `research/explore-runs/0014/46442455893.md`), high defined by R = S / P, median of R 0.9009: join rate 1; balance omnibus p 0.549; placebo.fail 0; minimum detectable effect 0.163; smallest cell 892 races. It is a gate only: it read no outcome at e+4. It is one of 1 fork tried at s2 (see "Forks").

Limits:

- One half of the municipalities, two elections (2016 and 2020), both after amendments became mandatory (2015), so there is no period without budget power to compare against.
- S is not randomised and may proxy for local party organisation. The balance and placebo tests that passed are not proof of balance.
- The money window ends in September of e+2, half-way through the mayor's term.
- L1's interval [-0.191, 0.0189] excludes 0.23, but the reading needs L5 positive for "against", and L5 is flat, so the reading is undecided.
- L6's "low" cell is the one cell that is clearly above zero. It is a descriptive line among six, outside the three declared estimates.
- The robustness fits have no randomisation p; the uniform kernel at 10% has clustered p 0.0508.

Unexplained differences (each pair is from the run records; none is resolved here):

- Rows inside h: 4845 rows in 2748 races in the gate (`research/explore-runs/0014/46432676397.md`) against 4843 rows in 2746 races for L1 in the main run (`research/explore-runs/0014/46438679466.md`). The main record gives 2 null-Y rows for L1, which accounts for them. The same pattern shows inside the main record for 2020: 2336 rows in 1337 races for L5, against 2334 rows in 1335 races for L4 (2 null-Y rows).
- Smallest cell: 897 races when high is defined by S (`research/explore-runs/0014/46432676397.md`) against 892 when it is defined by R = S / P (`research/explore-runs/0014/46442455893.md`). This differs by design (the fork's only change).
- The three records give the same joined rows per election (2016: 2509; 2020: 2336) and the same total of 4845 rows in 2748 races; the R-based cells differ in how those rows are split (for example 2020 low 940 races under S, 921 under R).
- No other quantity differs between the records.

## Kill rules applied

As the tick applied them to the run records (all outcomes match the Verdict column of the ledger):

- s2: k1 (Fewer than 90% of the amendment panel's party-town cells are found in the incumbency panel): `counts.join_rate < 0.9`, observed 1.0, not met
- s2: k2 (The omnibus randomisation p of the high-minus-low jump in the five predetermined covariates is below 0.05): `balance.omnibus_p < 0.05`, observed 0.7251374312843578, not met
- s2: k3 (For the lagged party win or pre-window money per inhabitant, the high-minus-low jump exceeds a quarter of its SD with randomisation p below 0.05): `placebo.fail == 1`, observed 0, not met
- s2: k4 (The design cannot detect 0.23, half the personal swing of 0.468 in run 45252259366): `power.mde_link > 0.23`, observed 0.16478410305689184, not met
- s2: k5 (Fewer than 300 races inside h in the smallest of the cells 2016 low, 2016 high, 2020 low, 2020 high): `counts.min_cell_races < 300`, observed 897, not met
- s2: k6 (Some gate estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met
- s4: k1 (Some main-run estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met
- s6: k1 (Fewer than 90% of the amendment panel's party-town cells are found in the incumbency panel): `counts.join_rate < 0.9`, observed 1.0, not met
- s6: k2 (The omnibus randomisation p of the high-minus-low jump in the five predetermined covariates is below 0.05): `balance.omnibus_p < 0.05`, observed 0.5487256371814093, not met
- s6: k3 (For the lagged party win or pre-window money per inhabitant, the high-minus-low jump exceeds a quarter of its SD with randomisation p below 0.05): `placebo.fail == 1`, observed 0, not met
- s6: k4 (The design cannot detect 0.23, half the personal swing of 0.468 in run 45252259366): `power.mde_link > 0.23`, observed 0.1630168382349219, not met
- s6: k5 (Fewer than 300 races inside h in the smallest of the cells 2016 low, 2016 high, 2020 low, 2020 high): `counts.min_cell_races < 300`, observed 892, not met
- s6: k6 (Some gate estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met

The verdicts are: s2 survived, s4 survived, s6 survived (fork), as in the ledger.

## Forks

The variants this campaign ran inside its envelope (decision 0015), how many
were tried at each fork point, and those refused or only suggested.

### Forks table

| Fork | Parent step | Type | What changed | Why | Steps | Verdict | The numbers its kill rules read |
| --- | --- | --- | --- | --- | --- | --- | --- |
| f1 | s2 | measure | measure of budget-power access: high = 1 when R = S / P (seat holders' share of the party's own federal-deputy vote) is at or above its median over joined rows inside h, instead of when S is at or abo | Run 46432676397 passed every s2 rule for the measure S, with the median of S at 0.0722 and terciles cut at 0.0230 and 0.156. But S moves closely with the party share P. In the run's bins, S and P hav… | s5, s6 | survived (fork) | k1 (Fewer than 90% of the amendment panel's party-town cells are found in the incumbency panel): `counts.join_rate < 0.9`, observed 1.0, not met; k2 (The omnibus randomisation p of the high-minus-low jump in the five predetermined covariates is below 0.05): `balance.omnibus_p < 0.05`, observed 0.5487256371814093, not met; k3 (For the lagged party win or pre-window money per inhabitant, the high-minus-low jump exceeds a quarter of its SD with randomisation p below 0.05): `placebo.fail == 1`, observed 0, not met; k4 (The design cannot detect 0.23, half the personal swing of 0.468 in run 45252259366): `power.mde_link > 0.23`, observed 0.1630168382349219, not met; k5 (Fewer than 300 races inside h in the smallest of the cells 2016 low, 2016 high, 2020 low, 2020 high): `counts.min_cell_races < 300`, observed 892, not met; k6 (Some gate estimate, standard error or p-value is not a finite number): `estimates.finite != True`, observed True, not met |

No fork adopted the plan's skipped steps.

### How many were tried

- s2: 1 proposed, 0 refused by the envelope check, 1 ran, 1 survived.

A pass among several variants is weaker evidence than one test set in advance: each
fork that survived is one of the number tried at its point, on the exploration half.

Fork f1 survived (fork): 1 fork tried at s2. A fork's result is never a finding.

### Refused and suggested variants

- s2: The link gate with the largest single deputy's share_t0 instead of the sum S (the campaign file's second fork variant): The envelope allows only one fork at s2, and s2 is the only fork point. S / P is preferred because it isolates the variation given P that the campaign's argument for identificatio…
- s2: The main run (L1 to L6) with S / P as the measure, if the fork's gate survives: It reads outcomes at e+4, so it would differ from the gate in more than one thing. A gate fork plus a main run would also need four steps, above the envelope's three steps per fork, and forks of forks are not allowed. I…

## Budget used

From the tick's ledger: max_explore_runs 2 of 2, max_model_jobs 6 of 26, max_pipeline_runs 0 of 0, max_tasks 2 of 2.

## Stops and blocks

What slowed the campaign down, counted by the tick from the ledger, the
issues, the plan and review comments, the pull requests and the runs. A fix
round is one agent review after the first.

### Blocks

None.

### Task steps with more than one plan or a fix round

None.

One plan and no fix round: s1, s3, s5.

### Run steps that took more than one run

None.

### Repairs

None.

### Time

Wall-clock time from `started` (2026-11-30T13:31:37Z) to the end of the work (`closeout:waiting:1`, 2026-11-30T14:53:55Z): 1.4 hours. The close-out then waited 0.8 hours for another campaign's close-out to merge (one close-out at a time), not counted here.

The three longest gaps between two ledger events:

| Hours | After | Before |
| --- | --- | --- |
| 0.3 | `s1:filed` (2026-11-30T13:32:37Z) | `s1:merged`, `s2:dispatched` (2026-11-30T13:51:28Z) |
| 0.2 | `s2:ideate:merged` (2026-11-30T14:10:35Z) | `s3:merged`, `s4:dispatched` (2026-11-30T14:24:53Z) |
| 0.2 | `s4:verdict` (2026-11-30T14:32:46Z) | `s5:merged`, `s6:dispatched` (2026-11-30T14:45:09Z) |

8 shorter gaps left out.

### Stops by cause

Every friction fact above, and the reason the campaign ended, with its cause
and category (`STOP_CAUSES` in `src/terrain/campaigns/closeout.py`).
"Needed you" says whether it waited for Gabriel; hours lost run until it was
unblocked, or until the work ended.

None.

## Checks not run

- Referee R5 was marked Not applicable in the review of step s1 (PR #521).
- Referee R5 was marked Not applicable in the review of step s3 (PR #528).
- Referee R5 was marked Not applicable in the review of step s5 (PR #531).

Every step finished and every kill rule was applied. The tick's list gives no reason beyond the row being marked "Not applicable" in the review of each task step.

## Proposed harness changes (at most three)

### Notes added

None. "Stops by cause" is "None.", so no row is of the agent, spec or design category, and no note answers one. No old note was merged or removed.

### Checks in code proposed

None. The friction facts show no block, fix round, extra run or repair to answer.

## Suggested next variants (not run)

These are suggestions only. None was run, and none is part of this campaign. They are the variants the tick refused or listed (see "Forks"):

- The link gate with the largest single deputy's share_t0 instead of the sum S.
- The main run (L1 to L6) with S / P as the measure. It reads outcomes at e+4, so it differs from the gate in more than one thing, and it would need a new plan (forks of forks are not allowed).

## Decisions for Gabriel

The recommendations below are the agent's, not Gabriel's.

1. What status should idea 0014 take?
   - Option A: `promising`.
   - Option B: `parked`.
   - Option C: `dead`.
   - Agent's recommendation: option B, `parked`. The idea as first written met no kill criterion, so `dead` does not apply. But the main run's reading is undecided: money per head is flat in S (L5 b 0.0417, randomisation p 0.806), so S does not measure access to money here, and L1 (b -0.0862, randomisation p 0.112) cannot be read as a link. Fork f1 is one of 1 tried at s2 and passed only a gate, which reads no outcome at e+4. Nothing here is a finding. `promising` is the close alternative if Gabriel wants the S / P main run tried.
2. Whether to open a follow-up campaign for the main run with S / P as the measure?
   - Option A: no.
   - Option B: yes, a short campaign that runs L1 to L6 with R = S / P, with a plan that names its own kill rules.
   - Agent's recommendation: option A, no, while L5 is flat under S. If Gabriel chooses `promising` in decision 1, option B is the way to test the fork's measure on outcomes; its registration, if ever made, would have to list every fork tried (decision 0015, F10): f1, one fork tried at s2. No design is recommended for the confirmation half. This campaign has not touched it.
