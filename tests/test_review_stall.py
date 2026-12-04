"""A task pull request whose agent review never gives a verdict is reported, not waited on.

Campaign 0015, step s6 (2026-11-24 to 2026-11-30): PR #513 passed CI, but every
Agent review run stopped in its guard, because GitHub's activity log for
agent/issue-482 still held the deletion of the earlier attempt's branch. The
guard posts nothing on the pull request, so the tick read the step as "in
review" for six days and the status page said nothing was waiting on the owner.

Two fixes, both tested here: the tick blocks such a step (with the owner
mentioned, and the step under "Waiting on you"), and a new build takes a branch
name with no history, so the guard never sees another attempt's deletion.
"""

from __future__ import annotations

import dataclasses
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from test_campaigns import (
    BOT,
    NOW,
    OWNER,
    SHA,
    FakeGitHub,
    ctx,
    make_repo,
    plan_comment,
    snap,
    step_issue,
    task_pr,
    tracking,
)

from terrain.campaigns import markers, tick
from terrain.campaigns.closeout import block_cause
from terrain.campaigns.facts import Comment, Run, review_run_title
from terrain.campaigns.gate import TASK_BRANCH, task_branches
from terrain.campaigns.spec import active_campaigns
from terrain.campaigns.tick import NEEDS_YOU, block_id, decide, live_pr

REPO = Path(__file__).resolve().parents[1]
WORKFLOWS = REPO / ".github" / "workflows"
CI_PASSED = "2026-11-10T11:00:00Z"  # an hour before NOW
GUARD_RUN = 45716135497

needs_bash = pytest.mark.skipif(sys.platform == "win32", reason="the step scripts are bash")


def ledger_issue():
    hidden = markers.ledger_marker("0001", ["started", "s1:filed"])
    return tracking([Comment(BOT, f"- x\n\n{hidden}", "2026-11-09T00:30:00Z")])


def in_review(root, **over):
    """Step s1's issue with an open PR at SHA: CI passed, no agent review of the head."""
    pr = task_pr(root, gate_status="pending", reviews=(), ci_test_at=CI_PASSED, **over)
    return step_issue(root, [plan_comment()], labels=("campaign", "explore"), pr=pr)


def review(conclusion: str, status: str = "completed", branch: str = "agent/issue-10") -> dict:
    run = Run(GUARD_RUN, "agent-review.yml", review_run_title(branch, SHA), status, conclusion, NOW)
    return {run.title: run}


def state_of(root, s):
    _, views = tick._advance(active_campaigns(root), s, ctx(root), root)
    return views[0].states["s1"]


def ledger_lines(actions) -> str:
    return "\n".join(a["body"] for a in actions if a["type"] == "comment")


# -- the tick reports the stall -----------------------------------------------------------


def test_a_review_stopped_by_its_guard_blocks_the_step_and_asks_the_owner(tmp_path):
    """The reproduction: CI passed on the head, the head's Agent review run failed in
    its guard, and no review comment exists. Before the fix the step stayed in review."""
    root = make_repo(tmp_path)
    s = snap([ledger_issue(), in_review(root)], review_runs=review("failure"))
    st = state_of(root, s)
    assert (st.status, st.cause) == ("blocked", "review_stalled")
    detail = f"the agent review of {SHA[:12]} ended 'failure' without a verdict (run {GUARD_RUN})"
    assert st.detail == detail
    assert block_cause(detail) == "review_stalled"

    actions = decide(active_campaigns(root), s, ctx(root), root)
    body = ledger_lines(actions)
    assert f"s1: **blocked**. Cause: {detail}. Needs you: {NEEDS_YOU['review_stalled']}" in body
    assert f"@{OWNER}" in body
    assert f"s1:blocked:{block_id(detail, '#10, PR #20')}" in markers.parse_ledger(body)[1]

    page = tick.render_status_page(active_campaigns(root), s, ctx(root), root)
    waiting = page.split("Waiting on you", 1)[1]
    assert "s1" in waiting and "the agent review of" in waiting


def test_no_verdict_after_the_review_timeout_blocks_even_without_a_failed_run(tmp_path):
    """Runs from before agent-review named the head in its title, or a review that never
    started: the step blocks `review_timeout_hours` (3) after CI passed, not before."""
    root = make_repo(tmp_path)
    issue = in_review(root)
    early = snap([ledger_issue(), issue], now="2026-11-10T13:59:00Z")
    assert state_of(root, early).status == "in_review"
    late = snap([ledger_issue(), issue], now="2026-11-10T14:00:01Z")
    st = state_of(root, late)
    assert (st.status, st.cause) == ("blocked", "review_stalled")
    assert st.detail == f"no agent review verdict on {SHA[:12]} 3 hours after CI passed"
    assert block_cause(st.detail) == "review_stalled"
    # the id keeps the hours out, so a new value in ops/limits.yaml posts no new block
    assert st.block_key == f"no agent review verdict on {SHA[:12]} after CI passed"
    limits = dataclasses.replace(late.limits, review_timeout_hours=4)
    assert state_of(root, dataclasses.replace(late, limits=limits)).status == "in_review"


@pytest.mark.parametrize(
    ("runs", "over"),
    [
        (review("failure", status="in_progress"), {}),  # still running
        (review("success"), {}),  # finished; its comment is not read yet
        (review("failure", branch="agent/issue-10-2"), {}),  # another branch's run
        (review("failure"), {"ci_test": None}),  # CI not finished on the head
        (review("failure"), {"ci_test": "failure"}),  # CI failed: the gate's block
    ],
)
def test_no_block_while_a_review_may_still_come(tmp_path, runs, over):
    root = make_repo(tmp_path)
    s = snap([ledger_issue(), in_review(root, **over)], review_runs=runs)
    st = state_of(root, s)
    assert st.cause != "review_stalled", st.detail  # a failed CI still blocks, as before


def test_a_review_of_the_head_ends_the_stall_check(tmp_path):
    """With a verdict on the head the gate decides, as before; a failed run is not read."""
    root = make_repo(tmp_path)
    issue = step_issue(root, [plan_comment()], labels=("campaign", "explore"), pr=task_pr(root))
    s = snap([ledger_issue(), issue], review_runs=review("failure"), now="2026-11-12T00:00:00Z")
    assert state_of(root, s).status == "mergeable"


def test_the_block_lifts_once_the_owner_merges(tmp_path):
    root = make_repo(tmp_path)
    detail = f"the agent review of {SHA[:12]} ended 'failure' without a verdict (run {GUARD_RUN})"
    event = f"s1:blocked:{block_id(detail, '#10, PR #20')}"
    hidden = markers.ledger_marker("0001", ["started", "s1:filed", event])
    t = tracking([Comment(BOT, f"- x\n\n{hidden}", "2026-11-09T00:30:00Z")])
    merged = task_pr(root, state="closed", merged=True, reviews=())
    issue = step_issue(root, [plan_comment()], labels=("campaign", "explore"), pr=merged)
    body = ledger_lines(decide(active_campaigns(root), snap([t, issue]), ctx(root), root))
    assert "s1: unblocked." in body and "s1: PR #20 merged." in body


# -- a new attempt takes a fresh branch ---------------------------------------------------


def test_task_branches_and_their_pattern():
    assert task_branches(482)[:3] == ["agent/issue-482", "agent/issue-482-2", "agent/issue-482-3"]
    assert len(task_branches(482)) == 9
    assert all(TASK_BRANCH.match(b).group(1) == "482" for b in task_branches(482))
    for bad in ("agent/issue-482-1", "agent/issue-482-10", "agent/issue-482-x", "agent/issue-"):
        assert TASK_BRANCH.match(bad) is None


def test_a_closed_later_attempt_is_an_earlier_attempt_too(tmp_path):
    root = make_repo(tmp_path)
    closed = task_pr(
        root, head_ref="agent/issue-10-2", state="closed", closed_at="2026-11-09T00:30:00Z"
    )
    issue = step_issue(root, [plan_comment()], pr=closed)  # the plan came after it closed
    assert live_pr(issue) is None
    other = dataclasses.replace(closed, head_ref="agent/issue-11-2")  # not this issue's
    assert live_pr(dataclasses.replace(issue, pr=other)) is other


def _pull(number: int, ref: str, state: str, merged: bool = False) -> dict:
    return {
        "number": number,
        "user": {"login": BOT},
        "head": {"ref": ref, "sha": SHA},
        "state": state,
        "merged": merged,
        "mergeable": True,
        "labels": [],
    }


def test_the_reader_follows_an_issue_to_its_newest_attempt():
    reads = {}
    for number, ref, state in ((20, "agent/issue-10", "closed"), (21, "agent/issue-10-2", "open")):
        reads |= {
            f"/pulls/{number}": _pull(number, ref, state),
            f"/pulls/{number}/files": [],
            f"/issues/{number}/comments": [],
            f"/pulls/{number}/reviews": [],
        }
    # the fake matches by substring, so the longer branch name comes first
    gh = FakeGitHub(
        {
            "/pulls?head=o%3Aagent%2Fissue-10-2": [{"number": 21}],
            "/pulls?head=o%3Aagent%2Fissue-10": [{"number": 20}],
            f"/commits/{SHA}/check-runs": {"check_runs": []},
            f"/commits/{SHA}/statuses": [],
            **reads,
        }
    )
    assert gh.task_pr(10).number == 21
    assert FakeGitHub({"/pulls?head=o%3Aagent%2Fissue-10": []}).task_pr(10) is None


# -- the workflows ------------------------------------------------------------------------


def _step(workflow: str, job: str, name: str) -> dict:
    jobs = yaml.safe_load((WORKFLOWS / workflow).read_text(encoding="utf-8"))["jobs"]
    return next(s for s in jobs[job]["steps"] if s.get("name") == name)


FAKE_GH = """\
#!/usr/bin/env bash
# gh api repos/o/r/activity?ref=refs/heads/<name>&per_page=1 --jq length
ref="${2#*ref=refs/heads/}"; ref="${ref%%&*}"
for used in ${USED}; do [ "${ref}" = "${used}" ] && { echo 1; exit 0; }; done
echo 0
"""


def pick(tmp_path: Path, used: str, pr_branch: str = "") -> tuple[int, str, str]:
    bindir = tmp_path / "bin"
    bindir.mkdir(exist_ok=True)
    (bindir / "gh").write_text(FAKE_GH, encoding="utf-8")
    (bindir / "gh").chmod(0o755)
    out, env_file = tmp_path / "out.txt", tmp_path / "env.txt"
    out.write_text("", encoding="utf-8")
    env_file.write_text("", encoding="utf-8")
    env = {
        **os.environ,
        "PATH": f"{bindir}{os.pathsep}{os.environ['PATH']}",
        "GITHUB_OUTPUT": str(out),
        "GITHUB_ENV": str(env_file),
        "REPO": "o/r",
        "ISSUE": "482",
        "PR_BRANCH": pr_branch,
        "USED": used,
    }
    script = _step("agent-build.yml", "build", "Choose the build branch")["run"]
    done = subprocess.run(["bash", "-c", script], env=env, capture_output=True, cwd=tmp_path)
    return done.returncode, out.read_text(encoding="utf-8"), env_file.read_text(encoding="utf-8")


@needs_bash
def test_agent_build_never_reuses_a_branch_name_with_history(tmp_path):
    """agent/issue-482 was created, then deleted by the owner: a new build takes -2."""
    assert pick(tmp_path, "")[1:] == ("branch=agent/issue-482\n", "BRANCH=agent/issue-482\n")
    code, out, env = pick(tmp_path, "agent/issue-482")
    assert code == 0 and out == "branch=agent/issue-482-2\n" and env == "BRANCH=agent/issue-482-2\n"
    code, out, _ = pick(tmp_path, " ".join(task_branches(482)))
    assert code == 1 and "used all nine build branch names" in out


@needs_bash
def test_agent_build_keeps_the_pull_requests_branch_for_a_review_fix_round(tmp_path):
    code, out, _ = pick(tmp_path, "agent/issue-482 agent/issue-482-2", "agent/issue-482-2")
    assert code == 0 and out == "branch=agent/issue-482-2\n"
    code, out, _ = pick(tmp_path, "", "agent/issue-999")  # another issue's branch
    assert code == 1 and "is not a build branch of #482" in out


def test_later_jobs_get_the_chosen_branch():
    jobs = yaml.safe_load((WORKFLOWS / "agent-build.yml").read_text(encoding="utf-8"))
    assert "BRANCH" not in jobs["env"]
    assert jobs["jobs"]["build"]["outputs"]["branch"] == "${{ steps.pick.outputs.branch }}"
    for job in ("verify", "publish"):
        assert jobs["jobs"][job]["env"]["BRANCH"] == "${{ needs.build.outputs.branch }}"
    steps = [s.get("id") for s in jobs["jobs"]["build"]["steps"]]
    assert steps.index("guard") < steps.index("pick") < steps.index("branch")


def test_agent_review_names_the_head_and_keeps_its_push_check():
    text = (WORKFLOWS / "agent-review.yml").read_text(encoding="utf-8")
    run_name = yaml.safe_load(text)["run-name"]
    branch, sha = (
        "${{ github.event.workflow_run.head_branch }}",
        "${{ github.event.workflow_run.head_sha }}",
    )
    assert run_name == review_run_title(branch, sha)
    guard = _step(
        "agent-review.yml",
        "review",
        "Guard - our App's PR, pushed only by our App, people with write",
    )["run"]
    assert "^agent/issue-([1-9][0-9]{0,8})(-[2-9])?$" in guard
    # unchanged: any activity but the App's own pushes and branch creation refuses
    assert (
        'select(.actor.login != $bot or (.activity_type != "push" and '
        '.activity_type != "branch_creation"))'
    ) in guard


def test_the_reader_reads_the_failure_log_of_a_task_pr_without_its_issue():
    """The tick reads task PRs with with_issue=False and attaches the issue body
    afterwards (campaign 0018's close-out blocked on this, 2026-12-03): the head
    text of harness/failure-log.md must be read all the same."""
    import base64

    from terrain.campaigns.closeout import FAILURE_LOG_PATH

    text = "# Failure log\n\n## a section\n"
    pull = _pull(21, "agent/issue-10", "open")
    gh = FakeGitHub(
        {
            "/pulls?head=o%3Aagent%2Fissue-10": [{"number": 21}],
            "/pulls/21": pull,
            "/pulls/21/files": [{"filename": FAILURE_LOG_PATH, "status": "modified"}],
            "/issues/21/comments": [],
            "/pulls/21/reviews": [],
            f"/commits/{SHA}/check-runs": {"check_runs": []},
            f"/commits/{SHA}/statuses": [],
            f"/contents/{FAILURE_LOG_PATH}": {
                "encoding": "base64",
                "content": base64.b64encode(text.encode()).decode(),
            },
        }
    )
    pr = gh.task_pr(10)
    assert pr is not None and pr.issue_body == ""
    assert dict(pr.added_texts).get(FAILURE_LOG_PATH) == text
