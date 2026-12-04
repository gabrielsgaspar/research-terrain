"""GitHub API calls are spread out, and a rate limit is waited out, not a failure.

2026-12-03/04: the job token's hourly allowance, which every workflow of the
repository shares, ran out at least six times in 14 hours. Gate statuses were
not posted; three agent reviews stopped in their guard without a verdict
(runs 47233885033, 47252022696, 47320438012), which blocked their steps until
a person re-ran CI. Measured on 2026-12-04: 16 full ticks an hour on a quiet
morning and 42 in a burst, 184 requests each, 16 of the 17 pull requests a
tick read already merged.

The changes tested here:
- the GitHub reader waits as GitHub asks (`retry-after`, `x-ratelimit-reset`,
  or a minute and then two) while the wait is short, then raises RateLimited;
- the tick reads a closed pull request from its list entry and comments only;
- a tick started by an event waits until 5 minutes after the last one ended;
- workflow `gh` calls go through one retry function, and an agent review that
  stops on the rate limit before the model ran is run again by the tick.
"""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

import pytest
import yaml
from test_build_fix_round import act_script, run_python
from test_campaigns import (
    BOT,
    NOW,
    SHA,
    FakeGitHub,
    ctx,
    http_error,
    issue_body,
    load_campaign_script,
    make_repo,
    snap,
)
from test_review_stall import in_review, ledger_issue, state_of

from terrain.campaigns import github, markers, tick
from terrain.campaigns.facts import REVIEW_RATE_STEP, Run, review_run_title
from terrain.campaigns.github import (
    RETRY_BUDGET,
    RETRY_TRIES,
    TICK_GAP_MINUTES,
    GitHub,
    RateLimited,
    retry_wait,
    tick_wait,
)
from terrain.campaigns.spec import active_campaigns

REPO = Path(__file__).resolve().parents[1]
WORKFLOWS = REPO / ".github" / "workflows"
needs_bash = pytest.mark.skipif(sys.platform == "win32", reason="the step scripts are bash")


# -- the reader waits out short rate limits -------------------------------------------------


@pytest.mark.parametrize(
    "headers, tried, wait",
    [
        ({"retry-after": "30"}, 0, 30),
        ({"retry-after": "0"}, 0, 1),
        ({"retry-after": "600"}, 0, None),  # too long for a run: give up
        ({"x-ratelimit-remaining": "0", "x-ratelimit-reset": "1050"}, 0, 51),
        ({"x-ratelimit-remaining": "0", "x-ratelimit-reset": "4600"}, 0, None),  # an hour
        ({"x-ratelimit-remaining": "0"}, 0, None),  # no reset given
        ({}, 0, 60),  # a secondary limit without headers: a minute, then two
        ({}, 1, 120),
        ({}, 2, None),
        (None, 0, 60),
    ],
)
def test_retry_wait_follows_githubs_advice(headers, tried, wait):
    assert retry_wait(headers, 1000.0, tried) == wait


def reader(monkeypatch, answers: list) -> GitHub:
    """A reader whose requests get `answers` in turn (an exception, or JSON and headers)."""

    class Resp(io.BytesIO):
        def __init__(self, data, headers):
            super().__init__(data)
            self.headers = headers

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    left = list(answers)

    def urlopen(req, timeout=0):
        answer = left.pop(0)
        if isinstance(answer, Exception):
            raise answer
        data, headers = answer
        return Resp(json.dumps(data).encode(), headers)

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    gh = GitHub("o/r", token="t", api="https://api.github.com")
    gh.slept = []
    gh.sleep = gh.slept.append
    gh.clock = lambda: 1000.0
    return gh


def test_the_reader_tries_again_after_a_short_limit(monkeypatch, capsys):
    ok = ({"number": 1}, {"x-ratelimit-limit": "1000", "x-ratelimit-remaining": "5"})
    gh = reader(monkeypatch, [http_error(403, {"retry-after": "2"}), ok])
    assert gh.get("/pulls/1") == {"number": 1}
    assert gh.slept == [2] and gh.rate.waited == 2 and gh.rate.used == 2
    assert gh.rate.line().endswith("this run made 2. It waited 2 s for rate limits.")
    assert "trying again in 2 s" in capsys.readouterr().out


def test_the_reader_gives_up_after_its_tries(monkeypatch):
    gh = reader(monkeypatch, [http_error(429)] * RETRY_TRIES)
    with pytest.raises(RateLimited):
        gh.get("/pulls/1")
    assert gh.slept == [60, 120]  # three tries in all, waits between them


def test_the_reader_never_waits_long(monkeypatch):
    # the hourly allowance, renewing in an hour: no wait at all, as before
    gone = http_error(403, {"x-ratelimit-remaining": "0", "x-ratelimit-reset": "4600"})
    gh = reader(monkeypatch, [gone])
    with pytest.raises(RateLimited):
        gh.get("/pulls/1")
    assert gh.slept == []
    # its waits in all stay within RETRY_BUDGET
    gh = reader(monkeypatch, [http_error(403, {"retry-after": "100"})] * 3)
    gh.rate = github.Rate(waited=RETRY_BUDGET - 50)
    with pytest.raises(RateLimited):
        gh.get("/pulls/1")
    assert gh.slept == []


def test_other_refusals_are_not_tried_again(monkeypatch):
    gh = reader(monkeypatch, [http_error(403, {}, "Resource not accessible by integration")])
    with pytest.raises(urllib.error.HTTPError):
        gh.get("/pulls/1")
    assert gh.slept == []


# -- the tick reads closed pull requests light ------------------------------------------------


def closed_entry(number: int, ref: str, merged: bool = True) -> dict:
    return {
        "number": number,
        "user": {"login": BOT},
        "head": {"ref": ref, "sha": SHA},
        "state": "closed",
        "labels": [{"name": "agent-approved"}],
        "created_at": "2026-11-09T00:00:00Z",
        "closed_at": NOW,
        "merged_at": NOW if merged else None,
    }


REVIEW = (
    "## Agent review: Approve\n\nReviewed commit `aaaaaaaaaaaa` against x.\n\n"
    "| R1 | Exploration half only | OK | ok |\n"
)


def test_a_closed_pull_request_is_read_from_its_list_entry_and_comments():
    """Only the list and the comments are answered: any other read fails the test."""
    gh = FakeGitHub(
        {
            "/pulls?head=o%3Aagent%2Fissue-10": [closed_entry(20, "agent/issue-10")],
            "/issues/20/comments": [
                {"user": {"login": "github-actions[bot]"}, "body": REVIEW, "created_at": NOW}
            ],
        }
    )
    pr = gh.task_pr(10, closed_in_full=False)
    assert pr is not None and (pr.number, pr.merged, pr.state) == (20, True, "closed")
    assert (pr.head_ref, pr.head_sha, pr.merged_at, pr.closed_at) == (
        "agent/issue-10",
        SHA,
        NOW,
        NOW,
    )
    assert pr.labels == ("agent-approved",) and pr.agent_note is not None
    assert pr.review_of_head().verdict == "approve" and len(pr.reviews) == 1
    assert pr.files == () and pr.ci_test is None and pr.approvals == ()
    # closed without merging: still an earlier attempt's facts (closed_at, head)
    gh = FakeGitHub(
        {
            "/pulls?head=o%3Aagent%2Fissue-10-2": [],
            "/pulls?head=o%3Aagent%2Fissue-10": [closed_entry(20, "agent/issue-10", False)],
            "/issues/20/comments": [],
        }
    )
    pr = gh.task_pr(10, closed_in_full=False)
    assert pr is not None and not pr.merged and pr.closed_at == NOW


def test_the_gate_still_reads_a_closed_pull_request_in_full():
    gh = FakeGitHub({"/pulls?head=o%3Aagent%2Fissue-10": [closed_entry(20, "agent/issue-10")]})
    with pytest.raises(AssertionError, match="unexpected request /pulls/20"):
        gh.pr_for_branch("agent/issue-10")


def test_the_snapshot_reads_a_merged_task_pr_light(tmp_path):
    root = make_repo(tmp_path)
    title, body = issue_body(root)
    answers = {
        "/issues?labels=campaign": [
            {
                "number": 10,
                "title": title,
                "body": body,
                "state": "closed",
                "labels": [{"name": "campaign"}],
                "user": {"login": BOT},
                "created_at": NOW,
            }
        ],
        "/issues/10/comments": [],
        "/pulls?head=o%3Aagent%2Fissue-10": [closed_entry(20, "agent/issue-10")],
        "/issues/20/comments": [],
        "/actions/workflows/explore-run.yml/runs": {"workflow_runs": []},
        "/actions/workflows/data-pipeline.yml/runs": {"workflow_runs": []},
        "/actions/workflows/campaign-ideate.yml/runs": {"workflow_runs": []},
        "/actions/workflows/agent-build.yml/runs": {"workflow_runs": []},
        "/actions/workflows/agent-review.yml/runs": {"workflow_runs": []},
        "/commits/main/check-runs": {"check_runs": []},
        "/pulls?state=closed": [],
    }
    s = FakeGitHub(answers).snapshot(
        now=NOW, enabled=True, app_bot=BOT, since="2026-11-08", root=root
    )
    pr = s.issues[0].pr
    assert pr is not None and pr.merged and pr.issue_body == body


# -- ticks are spaced out ------------------------------------------------------------------


def tick_run(run_id: int, conclusion: str, ended: str, status: str = "completed") -> dict:
    return {"id": run_id, "status": status, "conclusion": conclusion, "updated_at": ended}


@pytest.mark.parametrize(
    "runs, wait",
    [
        ([], 0),
        ([tick_run(1, "success", "2026-11-10T11:58:00Z")], 180),  # ended 2 minutes ago
        ([tick_run(1, "failure", "2026-11-10T11:58:00Z")], 180),
        ([tick_run(1, "success", "2026-11-10T11:50:00Z")], 0),  # 10 minutes ago
        ([tick_run(1, "success", "2026-11-10T12:00:30Z")], 300),  # clock skew: never more
        # skipped (a gate run's tick), cancelled (a replaced pending one) and this run
        (
            [
                tick_run(9, "", "2026-11-10T11:59:50Z", status="in_progress"),
                tick_run(5, "skipped", "2026-11-10T11:59:00Z"),
                tick_run(4, "cancelled", "2026-11-10T11:59:00Z"),
                tick_run(3, "success", "2026-11-10T11:57:00Z"),
                tick_run(2, "success", "2026-11-10T11:40:00Z"),
            ],
            120,
        ),
    ],
)
def test_tick_wait(runs, wait):
    assert TICK_GAP_MINUTES == 5
    assert tick_wait(runs, 9, NOW, TICK_GAP_MINUTES) == wait


def test_the_wait_command_sleeps_and_never_fails(monkeypatch, capsys):
    cli = load_campaign_script()
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    monkeypatch.setenv("GITHUB_API_URL", "https://api.github.com")
    slept: list[int] = []
    monkeypatch.setattr(GitHub, "tick_wait_seconds", lambda self, run_id, now: 42)
    args = cli.argparse.Namespace(run_id="9")
    assert cli.cmd_wait(args, sleep=slept.append) == 0 and slept == [42]
    assert "waiting 42 s" in capsys.readouterr().out

    def limited(self, run_id, now):
        raise RateLimited("GitHub's API rate limit was reached (HTTP 429); try again later")

    monkeypatch.setattr(GitHub, "tick_wait_seconds", limited)
    assert cli.cmd_wait(args, sleep=slept.append) == 0 and slept == [42]
    assert "not waiting" in capsys.readouterr().out


def test_tick_wait_seconds_reads_the_tick_runs_once():
    gh = FakeGitHub(
        {
            "/actions/workflows/campaign-tick.yml/runs": {
                "workflow_runs": [tick_run(1, "success", "2026-11-10T11:59:00Z")]
            }
        }
    )
    assert gh.tick_wait_seconds(9, NOW) == 240


# -- a review stopped by the rate limit is run again --------------------------------------


def rate_review(attempt: int = 1, ended: str = "2026-11-10T11:40:00Z") -> dict:
    run = Run(
        777,
        "agent-review.yml",
        review_run_title("agent/issue-10", SHA),
        "completed",
        "failure",
        "2026-11-10T11:30:00Z",
        ended,
        attempt=attempt,
        rate_limited=True,
    )
    return {run.title: run}


def snapshot_with(root, runs):
    return snap([ledger_issue(), in_review(root)], review_runs=runs)


def test_a_rate_limited_review_is_run_again_not_blocked(tmp_path):
    root = make_repo(tmp_path)
    s = snapshot_with(root, rate_review())  # stopped 20 minutes ago
    st = state_of(root, s)
    assert st.status == "in_review" and st.cause == ""
    assert st.rerun_review is not None and st.rerun_review.id == 777
    actions = tick.decide(active_campaigns(root), s, ctx(root), root)
    assert {"type": "rerun_review", "run": 777} in actions
    ledger = "\n".join(a["body"] for a in actions if a["type"] == "comment")
    assert "stopped on GitHub's rate limit before the model ran (run 777)" in ledger
    assert "s1:review-rerun:777:1" in markers.parse_ledger(ledger)[1]


def test_a_rate_limited_review_waits_before_it_runs_again(tmp_path):
    root = make_repo(tmp_path)
    s = snapshot_with(root, rate_review(ended="2026-11-10T11:50:00Z"))  # 10 minutes ago
    st = state_of(root, s)
    assert st.status == "in_review" and st.rerun_review is None
    assert "runs again 15 minutes after it stopped" in st.detail
    actions = tick.decide(active_campaigns(root), s, ctx(root), root)
    assert not [a for a in actions if a["type"] == "rerun_review"]


def test_a_review_stopped_three_times_blocks_as_before(tmp_path):
    root = make_repo(tmp_path)
    st = state_of(root, snapshot_with(root, rate_review(attempt=3)))
    assert (st.status, st.cause) == ("blocked", "review_stalled")
    assert st.detail.endswith("ended 'failure' without a verdict (run 777)")


def test_no_rerun_while_main_is_red(tmp_path):
    from dataclasses import replace

    from terrain.campaigns.facts import MainCheck

    root = make_repo(tmp_path)
    s = replace(snapshot_with(root, rate_review()), main_ci=MainCheck("b" * 40, "failure"))
    actions = tick.decide(active_campaigns(root), s, ctx(root), root)
    assert not [a for a in actions if a["type"] == "rerun_review"]


# -- the act job re-runs only such a review run ---------------------------------------------


def run_act(tmp_path, monkeypatch, run: dict, steps: list[dict]):
    calls: list[tuple[str, str]] = []

    class Answer(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    def urlopen(req, timeout=0):
        path = req.full_url.removeprefix("https://api.github.com/repos/o/r")
        calls.append((req.get_method(), path))
        if path == "/actions/runs/777":
            return Answer(json.dumps(run).encode())
        if path.startswith("/actions/runs/777/jobs"):
            return Answer(json.dumps({"jobs": [{"steps": steps}]}).encode())
        return Answer(b"")

    file = tmp_path / "actions.json"
    file.write_text(json.dumps([{"type": "rerun_review", "run": 777}]), encoding="utf-8")
    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    env = {"REPO": "o/r", "APP_TOKEN": "t", "APP_BOT": BOT, "ACTIONS": str(file)}
    return run_python(act_script(), env, monkeypatch), calls


REVIEW_RUN = {
    "path": ".github/workflows/agent-review.yml",
    "status": "completed",
    "conclusion": "failure",
    "display_title": review_run_title("agent/issue-10", SHA),
}
STOPPED = [
    {"name": "Guard", "conclusion": "failure"},
    {"name": REVIEW_RATE_STEP, "conclusion": "failure"},
]


def test_act_reruns_the_failed_jobs_of_a_rate_limited_review(tmp_path, monkeypatch):
    code, calls = run_act(tmp_path, monkeypatch, REVIEW_RUN, STOPPED)
    assert code is None and calls[-1] == ("POST", "/actions/runs/777/rerun-failed-jobs")


@pytest.mark.parametrize(
    "run, steps",
    [
        (REVIEW_RUN, [{"name": "Guard", "conclusion": "failure"}]),  # not the rate limit
        (REVIEW_RUN, [{"name": REVIEW_RATE_STEP, "conclusion": "success"}]),
        ({**REVIEW_RUN, "path": ".github/workflows/agent-build.yml"}, STOPPED),
        ({**REVIEW_RUN, "conclusion": "success"}, STOPPED),
        ({**REVIEW_RUN, "status": "in_progress"}, STOPPED),
        ({**REVIEW_RUN, "display_title": "Agent review main " + SHA}, STOPPED),
    ],
)
def test_act_refuses_any_other_run(tmp_path, monkeypatch, run, steps):
    code, calls = run_act(tmp_path, monkeypatch, run, steps)
    assert code == 1 and not [c for c in calls if c[0] == "POST"]


# -- the workflows ---------------------------------------------------------------------------


def jobs(workflow: str) -> dict:
    return yaml.safe_load((WORKFLOWS / workflow).read_text(encoding="utf-8"))["jobs"]


RETRY_JOBS = (
    ("agent-plan.yml", "plan"),
    ("agent-review.yml", "review"),
    ("agent-review.yml", "post"),
    ("campaign-gate.yml", "evaluate"),
    ("campaign-gate.yml", "post"),
)
WRITER = "Write the gh retry function"


def writer_script() -> str:
    return next(s for s in jobs("agent-review.yml")["review"]["steps"] if s.get("name") == WRITER)[
        "run"
    ]


def test_every_gh_step_of_these_jobs_loads_one_retry_function():
    for workflow, job in RETRY_JOBS:
        steps = jobs(workflow)[job]["steps"]
        names = [s.get("name") for s in steps]
        assert names.count(WRITER) == 1, (workflow, job)
        assert steps[names.index(WRITER)]["run"] == writer_script(), (workflow, job)
        for k, step in enumerate(steps):
            run = step.get("run", "")
            if step.get("name") == WRITER or not any(
                word in run for word in ("gh api", "gh issue", "gh workflow")
            ):
                continue
            assert '. "${RUNNER_TEMP}/gh-retry.sh"' in run, (workflow, step.get("name"))
            assert k > names.index(WRITER), (workflow, step.get("name"))
            assert "--input -" not in run, (workflow, step.get("name"))


def test_the_review_stops_under_the_name_the_tick_reads():
    review = jobs("agent-review.yml")["review"]
    names = [s.get("name") for s in review["steps"]]
    k = names.index(REVIEW_RATE_STEP)
    assert review["steps"][k]["if"] == "failure()"
    # after every step that calls gh, before the model runs
    assert names.index("Fetch the diff and check its paths against the plan") < k
    assert k < names.index("Review")
    assert review["outputs"]["rate_limited"] == "${{ steps.ratelimit.outputs.stopped }}"
    post = jobs("agent-review.yml")["post"]
    assert REVIEW_RATE_STEP in [s.get("name") for s in post["steps"]]
    posting = next(s for s in post["steps"] if s.get("name") == "Post the review and set the label")
    assert "needs.review.outputs.rate_limited != 'true'" in posting["if"]
    assert f'RATE_STEP = "{REVIEW_RATE_STEP}"' in act_script()


def test_the_tick_waits_before_it_decides_unless_dispatched():
    steps = jobs("campaign-tick.yml")["decide"]["steps"]
    names = [s.get("name") for s in steps]
    k = names.index("Wait until 5 minutes after the last tick")
    assert k < names.index("Decide")
    assert steps[k]["if"] == "github.event_name != 'workflow_dispatch'"
    assert "scripts/campaign.py wait --run-id" in steps[k]["run"]


FAKE_GH = """\
#!/usr/bin/env bash
# answers from $ANSWERS: one line per call, "ok", "limit" or "missing"
n="$(cat "${COUNT}")"; echo $((n + 1)) > "${COUNT}"
answer="$(sed -n "$((n + 1))p" "${ANSWERS}")"
case "${answer}" in
  ok) echo "page 1"; echo "page 2" ;;
  limit) echo '{"message":"API rate limit exceeded for installation ID 1"}'
         echo "gh: API rate limit exceeded for installation ID 1 (HTTP 403)" >&2; exit 1 ;;
  missing) echo '{"message":"Not Found"}'; echo "gh: Not Found (HTTP 404)" >&2; exit 1 ;;
esac
"""


def run_retry(tmp_path: Path, answers: list[str]) -> tuple[int, str, list[str], bool]:
    """(exit code, output, sleeps, marker left) of one wrapped `gh api` call."""
    bindir = tmp_path / "bin"
    bindir.mkdir(exist_ok=True)
    (bindir / "gh").write_text(FAKE_GH, encoding="utf-8")
    (bindir / "gh").chmod(0o755)
    (tmp_path / "answers").write_text("\n".join(answers) + "\n", encoding="utf-8")
    (tmp_path / "count").write_text("0", encoding="utf-8")
    temp = tmp_path / "temp"
    temp.mkdir(exist_ok=True)
    (temp / "gh-rate-limited").unlink(missing_ok=True)
    env = {
        **os.environ,
        "PATH": f"{bindir}{os.pathsep}{os.environ['PATH']}",
        "RUNNER_TEMP": str(temp),
        "ANSWERS": str(tmp_path / "answers"),
        "COUNT": str(tmp_path / "count"),
        "SLEPT": str(tmp_path / "slept"),
    }
    (tmp_path / "slept").write_text("", encoding="utf-8")
    script = (
        writer_script()
        + '\nsleep() { echo "$1" >> "${SLEPT}"; }\n'
        + '. "${RUNNER_TEMP}/gh-retry.sh"\n'
        + 'set -euo pipefail\nout="$(gh api repos/o/r/x)" || { echo "failed: ${out}"; exit 3; }\n'
        + 'echo "${out}"\n'
    )
    done = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True)
    slept = (tmp_path / "slept").read_text(encoding="utf-8").split()
    return done.returncode, done.stdout, slept, (temp / "gh-rate-limited").exists()


@needs_bash
def test_the_retry_function_waits_out_a_rate_limit(tmp_path):
    code, out, slept, left = run_retry(tmp_path, ["limit", "limit", "ok"])
    assert code == 0 and out == "page 1\npage 2\n"  # only the try that worked, once
    assert slept == ["60", "120"] and not left


@needs_bash
def test_the_retry_function_gives_up_and_leaves_its_mark(tmp_path):
    code, out, slept, left = run_retry(tmp_path, ["limit"] * 4)
    assert code == 3 and "rate limit exceeded" in out
    assert slept == ["60", "120", "240"] and left


@needs_bash
def test_the_retry_function_passes_other_errors_through_at_once(tmp_path):
    code, out, slept, left = run_retry(tmp_path, ["missing", "ok"])
    assert code == 3 and out == 'failed: {"message":"Not Found"}\n'
    assert slept == [] and not left
