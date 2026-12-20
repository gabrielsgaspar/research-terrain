# Agent notes

Short advice from earlier campaigns about how to do the work, written by each
campaign's close-out task from its friction facts (decision 0013). Every agent
reads the notes for its role after `AGENTS.md`. They are advice, never rules:
`AGENTS.md` and the task's plan always win. A note that looks wrong or harmful
is not followed, and the agent says so in its result.

Shape of a note, one per bullet:
`- [N001] (role) Advice in one sentence. From: campaign NNNN, the friction fact in a few words. Added YYYY-MM-DD.`
The role is one of design, planner, builder, reviewer, closeout. At most 30
notes; the advice is at most 200 characters. `scripts/validate_records.py`
checks this file.

Notes learn only from agent, spec and design stops (the categories in
`src/terrain/campaigns/closeout.py`). A plumbing stop is the harness's fault:
it goes to `harness/failure-log.md`, never into a note. Ids are never reused:
the next note takes the number after the highest id named in this file. N009
to N013 were removed on 2026-11-24 because their causes were plumbing.

The Scoreboard's last two columns: stops for Gabriel (blocks and unblocks that
waited for him, and waits for a test broken on main) and, of those, plumbing
stops. "n/a" marks a number the campaign's ledger and report cannot show
(campaigns before 0015 only).

## Notes

- [N004] (planner) List each open question in the issue and your answer to it in the first plan, so the plan is never "Needs clarification". From: campaign 0008, s9 planner asked for clarification (16.8 hours). Added 2026-11-14.
- [N005] (builder) Before the first commit of a task that changes an estimator, list each rule the issue states for it and test each one, because s9 needed two fix rounds. From: campaign 0008, s9 had 2 fix rounds. Added 2026-11-14.
- [N006] (builder) Before a pipeline build is merged, run it on every fixture year and on the messiest real-file shape the issue describes, because s5 failed all four of its runs. From: campaign 0009, s5 had 4 runs, all failure. Added 2026-11-18.
- [N007] (design) When one build gates several later steps, split it into smaller builds, so one failure does not leave s7, s8 and s9 waiting. From: campaign 0009, s5 blocked and s7 to s9 waiting. Added 2026-11-18.
- [N008] (planner) Name in the plan every input the first task needs, with its path, so the build has no reason to stop and wait for a person. From: campaign 0013, s1 stopped for a person, 7.7 hours. Added 2026-11-23.
- [N014] (builder) When a task stops, post the one input a person must give, so the first stop is not followed by a second plan. From: campaign 0015, s6 stopped for a person for 22.4 hours. Added 2026-11-30.
- [N015] (planner) For a task whose first plan was not usable, name in the second plan what changed from the first, so the build starts from one clear list. From: campaign 0015, s6 had 2 plans. Added 2026-11-30.
- [N016] (design) Before a run step, check that every cell a fit needs has rows in the data; an empty cell gives a non-finite value and ends the step. From: campaign 0015, s5 ended on one empty cell (no_plan, cycle C). Added 2026-11-30.
- [N017] (design) Before filing a task draft, check that no two of its lines ask for different things of one output, because lines of equal rank that differ cannot be ranked. From: campaign 0017, s5 had two equal-rank lines that conflicted. Added 2026-11-30.
- [N018] (design) Profile the count that each scale or power rule reads before the campaign is filed, so a gate that cannot pass is found without a run. From: campaign 0018, s3 and s4 did not run after s2 stopped. Added 2026-12-03.
- [N019] (builder) Before the first commit of a script task, list each rule the issue states and test each one, then run ruff and pytest, because s1 needed 2 fix rounds. From: campaign 0018, s1 had 2 fix rounds. Added 2026-12-03.
- [N020] (planner) When a plan must be withheld, name the draft line or file-list entry that stops it and the one change that would free it, so the second plan edits only that. From: campaign 0020, s9 planner answered 'withheld' (4.7 hours). Added 2026-12-04.
- [N021] (builder) Before the first commit of a task that adds a fork script, list each rule the issue states for it and test each one, then run ruff and pytest, because a fix round cost one extra review. From: campaign 0022, s3 had 1 fix round. Added 2026-12-04.
- [N022] (design) Before filing, count the pairs each design gets at the widest window the idea allows, so a count that falls short is found before the run. From: campaign 0023, s3 and s4 did not run after s2 stopped. Added 2026-12-04.
- [N023] (design) Before declaring a power fork, check that its stand-in can lower the detectable effect at the race count the design has, so the fork is not a repeat of the stop. From: campaign 0026, s3 and s4 not run after s2 stopped. Added 2026-12-04.
- [N024] (builder) Before the first commit of a task that adds an explore script, list each rule the issue states for it and test each one, then run ruff and pytest, so no fix round is needed. From: campaign 0028, s3 had 1 fix round. Added 2026-12-05.
- [N025] (design) Before filing, bound the first-stage slope from an earlier record or a no-outcome profile, since the power bar scales with it and a flat slope ends the gate. From: campaign 0032, s3 and s4 did not run after s2 stopped on power. Added 2026-12-06.
- [N026] (design) When a step estimates nothing, list R4 among the referee rows that may be "Not applicable" in the campaign file before filing. From: campaign 0035, s1 block on referee R4 (12.7 hours). Added 2026-12-07.
- [N027] (builder) Before the first commit of a task that adds an explore script, list each rule the issue states for it and test each one, then run ruff and pytest, so no fix round is needed. From: campaign 0035, s1 fix round. Added 2026-12-07.
- [N028] (design) Profile the per-town spread of the outcome counts, not only the town-window counts, before filing, so a power gate that cannot pass is found without a run. From: campaign 0034, s5 and s6 not run after s4 stopped on power. Added 2026-12-07.
- [N029] (planner) For a repair task, read N002 first, then restate the failing run's error and the files it touches, so the answer is never "Needs clarification". From: campaign 0034, s2 repair answered 'Needs clarification' (23.1 hours). Added 2026-12-07.
- [N030] (builder) Before a pipeline build is merged, run it on the messiest real-file shape the issue describes, because the s2 build failed five runs in a row. From: campaign 0034, s2 runs ended in failure on the data. Added 2026-12-07.
- [N031] (builder) When a review sends a task back, fix every item it lists in one commit and rerun ruff and pytest before finishing, so a second fix round is not needed. From: campaign 0036, s1 and s5 had 2 fix rounds each. Added 2026-12-08.
- [N032] (builder) For a task that adds a main-run script, list every item the issue and the referee rows ask of it before the first commit and test each, because s3 needed 3 fix rounds. From: campaign 0040, s3 had 3 fix rounds. Added 2026-12-08.
- [N033] (design) Before filing a timing idea, read the sign of the earlier month-by-month jump on the same rows in its record, so a jump that is already negative is found without a run. From: campaign 0042, the campaign end on the against-the-idea rule. Added 2026-12-08.
- [N034] (builder) Before the first commit of a gate script, test that it reads only the columns the issue allows and writes every key the campaign's rules read, then run ruff and pytest. From: campaign 0044, s1 had 1 fix round. Added 2026-12-08.
- [N035] (builder) Before the first commit of a main-run script, write one test per reported line the issue lists and one for the printed reading, then run ruff and pytest. From: campaign 0044, s3 had 1 fix round. Added 2026-12-08.
- [N036] (builder) Before the first commit of a gate script, test each key the campaign's rules read and each reported line the issue lists, then run ruff and pytest, so no fix round is needed. From: campaign 0045, s1 fix round. Added 2026-12-18.
- [N037] (builder) Before the first commit of a main-run script, test each reported line and key the issue lists, then run ruff and pytest, so no stop for a person and no fix round follows. From: campaign 0046, s3 stopped for a person (4.3 hours) and had 1 fix round. Added 2026-12-19.
- [N038] (design) Before filing, profile the class shares a label map gives per state and year, so a map that puts every value in one class is found without a run. From: campaign 0047, s7 and s8 not run after s6 stopped. Added 2026-12-20.

## Scoreboard

| Campaign | Steps | Blocks | Fix rounds | Retries | Hours from start to finish | Notes added | Stops for Gabriel | Plumbing stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0007 | 23 | 8 | 1 | 15 | 45.1 | 3 | 8 | n/a |
| 0008 | 10 | 1 | 2 | 0 | 19.5 | 2 | 1 | 0 |
| 0009 | 9 | 2 | 0 | 3 | 50.5 | 2 | 2 | 0 |
| 0010 | 4 | 0 | 0 | 0 | 1.7 | 0 | 0 | 0 |
| 0011 | 6 | 0 | 0 | 0 | 6.3 | 0 | 0 | 0 |
| 0012 | 12 | 0 | 0 | 0 | 0.5 | 0 | 0 | 0 |
| 0013 | 12 | 3 | 0 | 0 | 32.0 | 3 | 3 | 2 |
| 0014 | 6 | 3 | 0 | 0 | 30.1 | 3 | 3 | 3 |
| 0015 | 7 | 2 | 0 | 0 | 187.2 | 3 | 2 | 1 |
| 0016 | 6 | 0 | 0 | 0 | 1.4 | 0 | 0 | 0 |
| 0017 | 8 | 0 | 0 | 0 | 2.7 | 1 | 0 | 0 |
| 0018 | 4 | 0 | 2 | 0 | 2.4 | 2 | 0 | 0 |
| 0020 | 10 | 2 | 0 | 0 | 8.8 | 1 | 2 | 1 |
| 0022 | 8 | 1 | 1 | 0 | 7.2 | 1 | 1 | 1 |
| 0023 | 6 | 0 | 0 | 0 | 1.4 | 1 | 0 | 0 |
| 0026 | 6 | 0 | 0 | 0 | 1.6 | 1 | 0 | 0 |
| 0019 | 10 | 1 | 0 | 0 | 3.6 | 0 | 1 | 1 |
| 0024 | 5 | 0 | 0 | 0 | 0.8 | 0 | 0 | 0 |
| 0028 | 6 | 0 | 1 | 0 | 6.0 | 1 | 0 | 0 |
| 0027 | 8 | 1 | 0 | 0 | 23.5 | 0 | 1 | 1 |
| 0032 | 4 | 0 | 0 | 0 | 0.9 | 1 | 0 | 0 |
| 0033 | 4 | 0 | 0 | 0 | 1.8 | 0 | 0 | 0 |
| 0035 | 4 | 1 | 1 | 0 | 14.9 | 2 | 1 | 0 |
| 0034 | 6 | 3 | 3 | 5 | 26.8 | 3 | 3 | 0 |
| 0037 | 4 | 0 | 2 | 0 | 2.9 | 0 | 0 | 0 |
| 0038 | 4 | 0 | 0 | 0 | 2.4 | 0 | 0 | 0 |
| 0036 | 6 | 0 | 5 | 0 | 6.3 | 1 | 0 | 0 |
| 0039 | 6 | 0 | 0 | 0 | 2.8 | 0 | 0 | 0 |
| 0040 | 4 | 0 | 3 | 0 | 3.4 | 1 | 0 | 0 |
| 0041 | 4 | 0 | 0 | 0 | 2.4 | 0 | 0 | 0 |
| 0042 | 4 | 0 | 0 | 0 | 2.4 | 1 | 0 | 0 |
| 0043 | 4 | 0 | 0 | 0 | 2.3 | 0 | 0 | 0 |
| 0044 | 4 | 0 | 2 | 0 | 3.8 | 2 | 0 | 0 |
| 0045 | 4 | 0 | 1 | 0 | 2.9 | 1 | 0 | 0 |
| 0046 | 4 | 1 | 1 | 0 | 6.7 | 1 | 1 | 0 |
| 0048 | 3 | 0 | 0 | 0 | 1.2 | 0 | 0 | 0 |
| 0047 | 8 | 0 | 0 | 0 | 3.0 | 1 | 0 | 0 |
