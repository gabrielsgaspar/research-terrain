# Harness lessons

What setting up and running the agent pipeline, GitHub and GCP has taught
us. Research and data findings live in `research/lessons.md`. Newest first,
same format.

## Rules of thumb (read these first)

- Before a campaign is approved, check every task step against the tests that pin what it changes. (2026-11-10)
- Size a step to about 8 files and one clear change. Hitting the turn cap is a size problem. (2026-11-10)
- Every stop states the real cause in one plain line, and what happens next. (2026-11-10)
- Test each outside source from a GitHub runner before a campaign is approved, and name a fallback. (2026-11-10)
- A campaign's ledger records every block and every repair, including fixes merged outside it. (2026-11-10)
- A kill-criterion verdict states the condition as the idea writes it, with one test case each way. (2026-11-07)
- Put every test you want in "Done when" before `agent-build`; send later fixes back as a fix round, not a hand push. (2026-11-07)
- Check a task's facts (columns, values, thresholds and their units) on the real files for every state and year. (2026-11-02)
- A build writes everything locally and uploads only after every check passes. (2026-11-02)
- A build's output path hashes every module that reads or transforms its data. (2026-11-02)
- When a task mirrors something, say exactly which parts: agents read ambiguous tasks literally. (2026-11-02)
- After a workflow change, start a new run. "Re-run" replays the old commit. (2026-11-01)

## Patterns so far (2026-11-02)

About twenty failures in the first two days. None put bad code on main or
bad data in the bucket: each was stopped by a check, a blocked build or a
plan review. They fall into five groups:

| Group | Examples | Share | What prevents it now |
| --- | --- | --- | --- |
| Mistakes in what a person or chat assistant wrote (tasks, fixtures, workflow scripts) | quoting bug, unanchored `build/`, fixtures that hid bad dates, ambiguous "same as X", over-broad Done when | largest | the checklists in `harness/issue-drafts/README.md`; workflow scripts run under bash before merging |
| A pipeline limit met for the first time | offline installs, no `rm`, literal plan paths, turn limits | second | limits written down in AGENTS.md and in each workflow's comments |
| One-time setup | nested action allowlist, App not installed, GCS list prefix | done | GCS smoke test; setup steps recorded here |
| Process slips | issue not updated, duplicate issue | small | the filing checklist |
| Outside us | GitHub API error | rare | start a new run later |

Expect the rate to fall: each first use of a capability (first build, first
deletion, first big task) has now happened once.

## 2026-11-30: A review that could not run held campaign 0015 for six days, and nobody was told (#482, #513)
- Tried: #483, the first build of 0015's step s6, was closed unmerged on 23
  November and its branch `agent/issue-482` deleted, as the tick's block asked.
  A new plan came, the tick restarted the build, and agent-build pushed a new
  `agent/issue-482` and opened #513 on 24 November.
- Result: CI passed, but every Agent review run stopped in its guard: "Someone
  other than terrain-agent[bot] pushed to agent/issue-482, or it was
  force-pushed." The guard posts nothing on the pull request, so the tick read
  the step as "in review" and the status page said nothing was waiting on
  Gabriel. It waited six days, until an owner-side review and a manual merge.
- Why: GitHub's activity log keeps a branch's history after the branch is
  deleted. The guard refuses any activity but the App's own pushes, so the
  owner's deletion counted against the new branch of the same name. The tick
  only had timeouts for steps with no pull request, none for a review.
- Implication: a new build takes the first branch name with no activity at all
  (`agent/issue-<n>`, then `-2` to `-9`); the guard stays as strict. The tick
  blocks a task whose head passed CI with no review verdict, at once when the
  review run failed and after `review_timeout_hours` otherwise, and mentions
  Gabriel. Never reuse a branch name a guard reads history for.

## 2026-11-23: Two pull requests each passed CI against an older main, and main broke (#476, #479, #457)
- Tried: merging #476 (it added the test that forbids a direct `pf.fepois`
  call) and #479 (it added such a call) on 22 November.
- Result: each passed CI against the main it started from; together they
  made CI's `test` fail on main. #457's rebuild then failed on that test
  until #485 fixed main, and builds stopped for a person to restart.
- Why: GitHub checks a pull request against the main it was tested on, not
  the main it merges into. "Require branches to be up to date" would catch
  it, but it is not used: the gate needs the agent review of the head
  commit, and updating a branch changes the head, so every update would need
  a new review (two more model jobs) before the tick could merge.
- Implication: the tick reads CI's `test` on main's head and, while it
  failed, merges, files, builds and runs nothing; a build that stopped
  meanwhile is started again once main is green (the tick's restarts).

## 2026-11-10: A campaign step's allowed files missed a test that its own change breaks (campaign 0005, #292)
- Tried: campaign 0005 step s1, which changed the number of TSE vote files.
- Result: `tests/test_acquire.py` pins that number, and it was not in the
  step's allowed files. The planner caught it (#292). A running campaign
  cannot change, so 0005 was stopped and re-issued as 0006.
- Why: nobody checked the step against the tests that pin what it changes,
  and a campaign's own files are owned while it runs.
- Implication: before a campaign is approved, check every task step against
  the tests that pin what it changes.

## 2026-11-10: A build finished in 106 turns against a cap of 100, and its work was thrown away (run 42825610230)
- Tried: campaign 0006 step s1 (#295), with the builder capped at 100 turns.
- Result: the builder finished its work in 106 turns. The run was rejected
  ("exceeding the configured maximum of 100") and the work was thrown away.
  The cap was raised to 160 in #296.
- Why: the step was too big for the cap.
- Implication: size a step to about 8 files and one clear change. Hitting the
  turn cap is a size problem, not a glitch.

## 2026-11-10: The failure message hid the cause
- Tried: finding out from the issue why a build had stopped.
- Result: the issue said only "The builder did not return a usable result".
- Why: `agent-build` posts that one fixed line whenever the builder returns
  nothing it can read, whatever the cause.
- Implication: every stop states the real cause in one plain line, and what
  happens next.

## 2026-11-10: Outside sources refused GitHub's runners (INEP, IBAMA)
- Tried: downloading INEP's school data and IBAMA's portal data from
  GitHub's runners.
- Result: INEP's server reset the connections and IBAMA's portal returned
  403. Base dos Dados on BigQuery solved both (#310, #311).
- Why: the servers refuse requests from GitHub's runners. This showed only
  when the campaign's steps ran.
- Implication: test each outside source from a runner before a campaign is
  approved, and name a fallback in the plan.

## 2026-11-10: A resumable Earth Engine export sat blocked for hours
- Tried: a national Earth Engine export, waited on for up to 160 minutes.
- Result: the wait ran out with 16 of 21 parts done. The step was marked
  blocked and sat for hours, although the message said "run again to resume".
- Why: nothing in the system starts the run again; a person has to.
- Implication: failures that can resume should be re-run by the system a
  bounded number of times, and resuming must not depend on the calendar day.

## 2026-11-10: One run at a time across all campaigns made unrelated work wait
- Tried: the rule "one run at a time across all campaigns".
- Result: unrelated work waited hours behind one long export.
- Why: the rule exists only because record pull requests race on
  `research/INDEX.md` (next entry).
- Implication: not decided yet. The limit protects one generated file, not
  the runs themselves.

## 2026-11-10: Open pull requests conflict on `research/INDEX.md`
- Tried: having more than one record pull request open at a time.
- Result: two open pull requests conflict on `research/INDEX.md`.
- Why: many pull requests regenerate it.
- Implication: not decided yet. Until then, it is the reason for the
  one-run limit above.

## 2026-11-10: Campaign 0006's ledger missed two repairs (#310, #311)
- Tried: closing out campaign 0006 from its ledger.
- Result: the report's "Stops and blocks" says "None recorded in the
  ledger", although steps s8 and s12 needed repairs.
- Why: the fixes (#310, #311) were merged outside the campaign, so the
  ledger never saw them.
- Implication: the ledger must record blocks and repairs.

## 2026-11-07: A verdict and its test were inverted together, and the review passed them (PR #226)
- Tried: issue #223 asked the script to report "whether drafted kill
  criterion 1 (200 each) is met". Its Done when had no item on the
  verdict's direction.
- Result: the builder set `met` to true when both counts reached 200, and
  wrote a test asserting the same, so CI and the reviewer (Approve, R3 OK)
  passed it. The record said "met" for 1,414 and 1,446, the opposite of the
  criterion. It was caught when the record PR was read against the idea
  file, before merging.
- Why: "(200 each) is met" reads as "the 200 bar is met". A kill criterion
  is met when the idea fails. The reviewer checks the code against the plan
  and the tests, so a mistake made the same way in both passes.
- Implication: an issue that reports a kill-criterion verdict states the
  condition as written in the idea ("met if fewer than 200 ...") and has a
  Done-when item with one case each way. A record's verdict is read against
  the idea's text before its PR is merged. Fixed by #229 / #231; the bad
  record (#227) was closed, not edited.

## 2026-11-07: Tests asked for after `agent-build` need a human push the reviewer never sees (PR #203)
- Tried: on PR #203 (issue #201), two more tests (the exp10 helper, the
  2020-only Y3) and a report-order fix were asked for after the build. They
  were added by a person's commit on the agent branch.
- Result: the reviewer had already approved the builder's commit, and a
  human push does not start a new review. So the commit that was merged was
  never reviewed by the reviewer or the referee.
- Why: agent-review runs after CI on `agent/` branches, and its guard
  accepts only pushes by the GitHub App (`.github/workflows/agent-review.yml`).
  A person's push fails the guard, which only removes `agent-approved`. So
  anything added after the build sits outside the review loop.
- Implication: put every test you want into the issue's "Done when" list
  before adding `agent-build`, so the builder writes it and the reviewer
  checks it. If something is still needed after the review, send it back as
  a fix round (`agent-build` with a review comment) instead of pushing by
  hand. A hand push is the exception, and it is recorded on the PR as
  unreviewed.

## 2026-11-04: Figures now go through one style module (handoff 2)
- Tried: the first five paper figures, each drawn with its own colours,
  sizes, legend placement and PDF settings in `terrain.figures`.
- Result: they disagreed (water missing in figure 2, a log colour bar in
  `10^n`, a viridis scale next to magma, an inset over the map), PDFs ran
  over the workflow's size limit, and the runner had no Latin Modern, so
  fonts differed between Windows and CI without any message.
- Why: each figure task restated the style in its own draft, and nothing
  shared or checked it.
- Implication: `src/terrain/style.py` holds the whole style (fonts with a
  warned fallback, sizes, base map layers, one-hue scales, comma numbers,
  bottom legends, insets, PNG-only `save_png`), `figures/STYLE.md` documents
  it, and tests check every script imports it and none writes a PDF or calls
  `savefig`. `figures-run` installs `fonts-lmodern` and accepts PNG only.
  New figures change the style module first, never a figure alone.

## 2026-11-04: Explore-run records failed CI on the index test (PR #87)
- Tried: the record PR of the kill-criterion-1 run.
- Result: CI failed: the PR added a run record, but `research/INDEX.md`
  (which lists runs) was not regenerated.
- Why: the index generator (task 12) came after the explore-run workflow, and
  nothing tied them together.
- Implication: the record job now regenerates the index before it asks for
  the App token, so record PRs pass CI. Adding the lessons entry and idea
  status still needs a rerun of `build_index.py`, as the PR body says.

## 2026-11-03: The `explore` label now does something (typed tasks and referee)
- Tried: labelling the census issue `explore`.
- Result: the label was only a marker; no workflow read it. The census was
  protected by the explore-run path and its test, not by the label.
- Why: typed tasks and the referee (build plan 3.4, 3.5) were not built.
- Implication: on an `explore` issue the planner withholds a plan with files
  outside `explore/` and `tests/test_explore*`, verify and the reviewer
  reject such changes, the builder is told so, and the review adds R1-R7
  referee checks whose problems become must-fix items for the fix loop.
  Planners and reviewers also read `research/INDEX.md` and cite records.
  Tested on every inline script, in both directions, before merging.

## 2026-11-02: Two builds store the same key with different types
- Tried: joining section votes to polling-place types for the census.
- Result: the join failed: `nr_zona` is text in `section_votes` and an
  integer in `polling_place_types` (and `polling_places`).
- Why: each build typed its keys on its own.
- Implication: task 10 casts both sides. A later task should give shared keys
  one type everywhere (documented in each contract), at the cost of
  rebuilding the tables that change.

## 2026-11-02: Validate on every state, not one (section votes)
- Tried: task 07b and its first fix, both checked on Pará only.
- Result: the build failed twice on the full Legal Amazon: first on
  annulled candidacies, then on four states' incomplete 2004 files.
- Why: Pará was complete and representative for one check, not for all.
- Implication: before shipping a build or its fix, run it on the real files
  for every state and year it covers, exactly as the pipeline will. The
  coverage fix was run that way (54 state-year files) before it was sent.

## 2026-11-02: A task's facts were checked on one case, not the general one (07b)
- Tried: task 07b, whose draft said annulled votes show as 0 in the results.
- Result: true for 2012 only; other years omit those candidacies, so the
  build stopped on its unmatched check.
- Why: the draft generalised from the 2012 Pará check.
- Implication: when a task states how the data behaves, check every year it
  covers, not the first one that shows the pattern.

## 2026-11-02: Review findings now go back to the builder (fix loop)
- Tried: three must-fix findings (PRs #38, #52 and the results build) each
  needed a person to patch the branch.
- Result: agent-review now dispatches agent-build for a fix round when its
  verdict is "Changes needed", at most three rounds per PR.
- Why: the findings were specific and within the plan's files; a person
  added nothing but copying.
- Implication: a fix round checks out the existing branch at the reviewed
  commit, reads the review's Must fix list as data, may change only the
  plan's files, and passes the same verify over all the branch's commits.
  The review comment is accepted only if it is agent-review's own verdict for
  the current head. After three rounds, a failed dispatch or any failure, the
  PR or issue gets needs-human.

## 2026-11-02: A task's threshold used the wrong unit, and a failed build left files behind (tse_results)
- Tried: the first real run of the candidate-votes build.
- Result: it stopped on 2008: 1,834 of 646,941 rows unmatched (0.28%) against
  a 0.1% limit. It had already uploaded the 2000 and 2004 files, which stay
  in the bucket without a manifest.
- Why: the draft quoted "140 SQs unmatched in 2008" (distinct SQ values,
  which repeat across municipalities before 2012) next to a limit on rows.
  The true figure is 1,458 candidacies (0.43%), a real gap in the TSE's 2008
  candidate file. Separately, the build uploaded each year as it went.
- Implication: thresholds state their unit and are checked against the real
  number in the same unit before a task is filed; this one now counts
  candidacies and allows 1%. Every build writes all outputs locally and
  uploads only after every check passes (the polling-places build already
  did). Reproduced end to end on the real files before shipping the fix.

## 2026-11-02: A test passed on Linux CI and failed on Windows (tse_parties)
- Tried: running the full suite locally on Windows.
- Result: `test_changing_the_source_of_tse_candidates_changes_the_path` failed
  with a UnicodeDecodeError; CI on Linux passed.
- Why: `Path.write_text(text)` without an encoding writes cp1252 on Windows,
  so accented characters in the copied module were not valid UTF-8 when read
  back. Nine calls in the tests had no explicit encoding.
- Implication: every text read, write and `open()` names its encoding; a
  repository test walks the code and fails on any call that does not.

## 2026-11-02: The secret scan flagged ordinary Python as a credential (issue #44)
- Tried: building task 06a.
- Result: verify stopped on a line in `src/terrain/builds/tse_results.py`
  matching "KEY= or TOKEN= assignment with a long value". Nothing was pushed.
- Why: that pattern matched any name ending in KEY followed by 16
  non-space characters, so a line such as
  `TURNOUT_KEY = CANDIDATE_VOTES_KEY[:3]` looked like a secret. Builds with
  composite keys name constants that way.
- Implication: the pattern now needs a secret-like value (20+ token
  characters with at least one digit and one letter, ending the
  assignment), case-insensitive, and also covers SECRET and PASSWORD. It
  still catches `.env`-style and quoted secrets, and fires on no current
  code. Known token prefixes are checked separately, unchanged.

## 2026-11-02: A task named a column that is in a different file (issue #46)
- Tried: task 07a, which asked for Hidalgo's `panel_id`.
- Result: the planner found `panel_id` is not in the geocoded file and made
  "add a fixture or drop the column" a step for a person; the builder
  stopped without guessing. Nothing was built.
- Why: the draft was written from the README's description of the release,
  not from the files; `panel_id` lives in `panel_ids.csv.gz`, joined on
  `local_id`.
- Implication: every column a task names is checked against the real file
  first (the filing checklist's step 2 covers columns, not just values).
  Fixture and draft fixed.

## 2026-11-02: Exploration needed its own runner (explore-run)
- Tried: planning the feasibility census.
- Result: there was nowhere to run it: `data-pipeline` runs only acquire and
  build scripts, as the acquire and build accounts.
- Why: exploration was designed (split sample, analysis account, `explore/`)
  but not built.
- Implication: `explore-run` runs a merged `explore/` script as
  `terrain-analysis`, and opens a PR recording every run in
  `research/explore-runs/`. `terrain.explore` holds the contract; a test
  fails if a script does not restrict to the exploration half.

## 2026-11-02: Allowlists were not enforced inside the sandbox (PR #38)
- Tried: the reviewer on task 05, allowed only `git log`.
- Result: it reported running `ls` and `cat` as well. Nothing changed, but
  the allowlist did not hold.
- Why: Claude Code's sandbox defaults to `autoAllowBashIfSandboxed: true`,
  which runs any sandboxed command without checking `--allowedTools`. The
  same was true for the planner and the builder (inherited from Alteram).
  The sandbox itself still limited files, network and secrets.
- Implication: `autoAllowBashIfSandboxed` is false in `.claude/settings.json`
  and in each workflow's settings. Watch the first builder run after the
  change: a command it relied on but is not listed (for example `tail` in a
  pipe) is now refused. Apply the same change to Alteram.

## 2026-11-02: A build's output path must hash every module it relies on (PR #38)
- Tried: the municipalities build, whose path hashed only its own module.
- Result: the reviewer flagged that a fix to `terrain.ods`, which parses both
  IBGE inputs, would keep the same path, so a rebuild would report
  `unchanged` and keep the old output.
- Why: the hash covered the build file, not the code it imports.
- Implication: builds hash their own code and every data-handling module they
  import, with input SHA-256s sorted (AGENTS.md). Drafts 06a and 06b import
  helpers from the candidates build, so they must hash it too.

## 2026-11-02: The plan's file list is now structured data
- Tried: two plans in a row had file lists verify could not read (brace
  shorthand; a deletion mentioned only in a step).
- Result: both were caught by reading the plan, not by a check.
- Why: verify parsed a Markdown section the planner wrote freely.
- Implication: the planner returns `files` (path, add / modify / delete,
  why); the workflow validates every path, prints the list, and embeds it as
  JSON that verify and the reviewer read. A bad list, an empty result or a
  credential match now posts a "withheld" notice on the issue instead of
  failing silently. Old plans still work through the Markdown fallback.

## 2026-11-02: The planner ran out of turns on a large task (issue #26)
- Tried: planning task 04 (16 files: a new module, six scripts, deletions,
  tests).
- Result: the planner finished its plan in 21 turns, but the limit was 20,
  so the action failed and nothing was posted.
- Why: the limits (planner 20, reviewer 30, builder 60) were sized for
  Alteram's small tasks; data tasks read and touch more files.
- Implication: limits raised to planner 40, reviewer 50, builder 100. Tasks
  stay small enough to finish well inside them: aim for at most about ten
  files changed, and split larger work into separate issues.

## 2026-11-02: A plan listed files with brace shorthand (issue #26)
- Tried: re-planning task 04.
- Result: the plan listed five new scripts as
  `pipeline/acquire/{a,b,c,d,e}.py` and mentioned deleting
  `src/terrain/sources/__init__.py` only inside a step. Verify matches
  plan paths exactly, so the build would have failed on six files. Caught
  in plan review, before building.
- Why: nothing told the planner the file list is parsed literally.
- Implication: AGENTS.md now requires one full path per bullet, deletions
  included. The durable fix is BUILD_PLAN item 0.2 (a JSON file list in the
  plan, parsed instead of markdown).

## 2026-11-02: A plan asked the builder for a command it did not have (issue #26)
- Tried: task 04, whose plan deletes `src/terrain/sources/tse.py` and its
  test after moving the logic.
- Result: the builder wrote most of the work, then stopped as blocked: its
  allowed commands could not delete a file. It also flagged that "Done
  when" item 5 would wrongly catch the root prefixes in `manifest.py`.
- Why: neither the planner nor the task knew the builder's command list.
- Implication: `git rm` is now allowed (verify still rejects unplanned or
  protected deletions), the builder's full command list is in AGENTS.md so
  plans stay within it, and the task's item 5 now exempts the root
  prefixes.

## 2026-11-02: An unanchored `build/` in .gitignore hid two project folders (candidates build)
- Tried: recording the first `build` manifest.
- Result: `git add` refused `data/manifests/build/`. The same pattern also
  hid `pipeline/build/`, so ruff never checked the merged build script (it
  had a lint error) and `git add -A` would silently skip new files there.
- Why: `build/` in .gitignore matches a folder of that name anywhere, not
  only the Python build folder at the root.
- Implication: directory patterns are anchored (`/build/`), and
  `tests/test_repo_rules.py` lists paths that must stay committable and
  paths that must stay ignored. Rule in AGENTS.md.

## 2026-11-02: A failed record step left data in GCS that main did not know about
- Tried: rerunning a build after its PR step failed.
- Result: the rerun would have reported `unchanged` and opened no PR, so the
  manifest would never reach main.
- Why: the record step skipped every `unchanged` run.
- Implication: an `unchanged` run is now recorded when main has no manifest
  for that output, so rerunning repairs a failed record step.

## 2026-11-02: Test zips with the current time made a hash test flaky (issue #18)
- Tried: running the suite repeatedly.
- Result: `test_same_inputs_give_the_same_path` failed about one run in
  three: two zips built from the same fixture a second apart had different
  SHA-256s, so different output paths.
- Why: `ZipFile.writestr(name, ...)` stamps entries with the current time.
- Implication: test zips use a fixed timestamp. Rule in AGENTS.md.

## 2026-11-02: Search issues before filing a draft (issue #23)
- Tried: filing task 08 a second time.
- Result: the planner answered "duplicate of #21, done in PR #22"; posting
  its comment then failed on a transient GitHub API error.
- Why: the draft had already been filed and built.
- Implication: before filing, run `gh issue list --state all --search
  "<title words>"`. GitHub API errors ("Something went wrong") are
  transient: start a new run a few minutes later.

## 2026-11-02: Anonymised fixtures hid a real-data defect (candidates build)
- Tried: the first real run of the candidates build, after all tests passed.
- Result: it stopped on 17 invalid birth dates (such as 29 February 1950)
  in the 2000 file. Nothing was written.
- Why: the fixtures set every birth date to 1 July to anonymise them, which
  also removed the invalid ones; the build parsed dates strictly.
- Implication: before writing a build task, profile the real files for
  values the build will reject, and put the counts in the task. Builds
  decide per column between stopping and null-plus-count (AGENTS.md).

## 2026-11-02: Workflow scripts need the same testing as Python code (data-pipeline)
- Tried: the first real `data-pipeline` acquire run.
- Result: the data was downloaded and verified, but the PR step failed on a
  Python f-string with escaped quotes inside a shell string.
- Why: inline scripts in workflow YAML are not covered by pytest.
- Implication: run every inline script under bash locally before merging a
  workflow change. Moving checks into tested Python is on the roadmap.

## 2026-11-02: Check the issue text, not the draft, before re-planning (issue #11)
- Tried: re-planning task 2 after improving its draft.
- Result: the plan matched the old draft. Issue #11 still had the old text,
  and the local main was behind the merged draft.
- Why: editing a draft file does not edit the issue.
- Implication: `git pull`, then `gh issue edit N --body-file <draft>`, then
  check the issue (`gh issue view N`) before adding `agent-plan`.

## 2026-11-02: Ambiguous tasks get literal readings (issue #6)
- Tried: asking the manifest validator to apply "the same rules" as the
  workflow's manifest check.
- Result: the builder copied the workflow's credential regex as well.
- Why: "the same as X" did not say which parts of X.
- Implication: tasks that mirror something say exactly which parts.

## 2026-11-02: A plan that greps for token prefixes cannot be posted (issue #6)
- Tried: re-planning issue #6 after adding the "no prefixes in code" rule.
- Result: the planner obeyed the rule for code, then added a Done-when check
  that grepped for the prefixes by name; the comment step's scan refused to
  post the plan.
- Why: the rule named code only, so the planner tried to enforce it with a
  check that contained the very strings it banned.
- Implication: the rule now covers plans, comments, checks and commands, and
  says the workflows' scan is the only credential check.

## 2026-11-02: Token prefixes in code trip the secret scan (issue #6)
- Tried: the storage-helpers task, which asked manifest validation to apply
  "the same rules" as the workflow's manifest check.
- Result: verify failed. The builder copied the workflow's credential regex
  into `src/terrain/manifest.py`, and the literal prefixes in it matched the
  secret scan (the escaped ones did not).
- Why: the task was ambiguous; the scan cannot tell a pattern from a secret.
- Implication: credential scanning stays in the workflows; tasks that mirror
  a workflow check say which parts to mirror. Rule added to AGENTS.md.

## 2026-11-02: Agents cannot add dependencies (issue #6)
- Tried: the storage-helpers task, whose plan added `google-cloud-storage`.
- Result: the builder stopped as blocked. It installs offline
  (`UV_OFFLINE=1`) from what `uv.lock` lists, so a new package cannot be
  resolved.
- Why: by design. The builder's sandbox has no general network, so an agent
  can never pull a package nobody approved.
- Implication: a person adds dependencies in their own PR before the task;
  tasks and plans never list `pyproject.toml` or `uv.lock`. Rule added to
  AGENTS.md.

## 2026-11-01: "Re-run" replays the old workflow (gcs-smoke)
- Tried: re-running the GCS smoke test after fixing it on main.
- Result: it kept failing with the old code; the path showed the old run ID.
- Why: re-running a run uses that run's original commit.
- Implication: after a workflow change, start a new run (Run workflow or
  `gh workflow run`), never Re-run.

## 2026-11-01: GCS listings drop the trailing slash (gcs-smoke)
- Tried: prefix-scoped IAM conditions on `data/raw/`.
- Result: creating objects worked, listing `data/raw/` was refused.
- Why: `gcloud storage ls` sends the prefix as `data/raw`.
- Implication: conditions allow both `data/raw/...` and exactly `data/raw`
  (`scripts/gcp/setup_gcs.sh`).

## 2026-11-01: A GitHub App must be installed, not just created (issue #3)
- Tried: publishing the first agent PR.
- Result: a 404 from the installation lookup.
- Why: the App existed but was not installed on the repository.
- Implication: check https://github.com/settings/installations when an App
  token step fails with 404.

## 2026-11-01: Action allowlists cover nested actions (agent-plan)
- Tried: allowlisting the actions the workflows call.
- Result: the planner was blocked on `oven-sh/setup-bun`, which
  `anthropics/claude-code-action` calls internally.
- Why: the policy applies to every action in the run, not just top-level.
- Implication: read each action's `action.yml` before writing an allowlist.
