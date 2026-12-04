"""The one module that talks to GitHub: reads facts for the gate and the tick.

Read-only. It uses the token in GH_TOKEN (the workflow's GITHUB_TOKEN with
read scopes), the API address in GITHUB_API_URL (set on every Actions
runner; code here holds no URL, as tests/test_acquire.py requires) and the
standard library only. Nothing here writes to GitHub:
the gate workflow posts its status with a fixed `gh api` call, and the tick's
actions are carried out by a separate job that runs no repository code.

GitHub limits how many requests a token may make (an hourly allowance, and
short "secondary" limits on bursts). An answer that says a limit was reached
(HTTP 429, or 403 with no allowance left or naming a rate limit) raises
`RateLimited`, never a crash with a stack trace: the gate then posts
`pending` and the tick does nothing this run, and both try again later
(`scripts/campaign.py`). `GitHub.rate` keeps the allowance the last answer
reported, which each run prints in its summary.

The tick's snapshot reads only what it needs: issues of active campaigns in
full, and of finished campaigns only their tracking issue and, while that is
open, the close-out's pull request.
"""

from __future__ import annotations

import base64
import datetime as dt
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from terrain import datarule
from terrain.campaigns import markers, repair
from terrain.campaigns.closeout import FAILURE_LOG_PATH
from terrain.campaigns.facts import (
    UNBLOCKS_LINE,
    Comment,
    Issue,
    LabelEvent,
    LogFacts,
    MainCheck,
    PullRequest,
    Run,
    Snapshot,
    Unblock,
    parse_review,
    review_run_title,
)
from terrain.campaigns.gate import (
    FORK_BRANCH,
    MANIFEST_BRANCH,
    RECORD_BRANCH,
    TASK_BRANCH,
    task_branches,
)
from terrain.campaigns.limits import load as load_limits
from terrain.need import need

_NEXT = re.compile(r'<([^>]+)>;\s*rel="next"')
REVIEW_BOT = "github-actions[bot]"
LOG_TAIL_BYTES = 64 * 1024  # of a job log, kept while reading; the rest is dropped
LOG_TAIL_LINES = 200
FAILED = ("failure", "timed_out")
IDEATE_WORKFLOW = "campaign-ideate.yml"
BUILD_WORKFLOW = "agent-build.yml"
REVIEW_WORKFLOW = "agent-review.yml"
MAX_FORK_PLAN_FILES = 40  # a fork plan adds at most a few forks' files
RESTART_LABELS = ("agent-build", "needs-human")  # the label events the tick restarts from
UNBLOCK_PRS = 50  # recently updated closed pull requests read for `Unblocks #<n>` lines


class RateLimited(RuntimeError):  # noqa: N818 (a state to wait out, not a fault)
    """GitHub answered that a rate limit was reached: try again later."""

    def __init__(self, message: str, rate: Rate | None = None) -> None:
        super().__init__(message)
        self.rate = rate


@dataclass(frozen=True)
class Rate:
    """The request allowance GitHub reported in its last answer."""

    limit: int | None = None
    remaining: int | None = None
    reset: int | None = None  # Unix time when the allowance renews
    used: int = 0  # requests this reader made

    def line(self) -> str:
        """One line for a run's summary, such as `GitHub API: 812 of 1000 requests left ...`."""
        if self.remaining is None or self.limit is None:
            return f"GitHub API: {self.used} requests made; no allowance was reported."
        when = (
            dt.datetime.fromtimestamp(self.reset, dt.UTC).strftime("%H:%M UTC")
            if self.reset
            else "unknown"
        )
        return (
            f"GitHub API: {self.remaining} of {self.limit} requests left this hour "
            f"(renews at {when}); this run made {self.used}."
        )


def _int(value: str | None) -> int | None:
    try:
        return int(value) if value is not None else None
    except ValueError:
        return None


def rate_limited(code: int, headers: Any, body: str) -> bool:
    """Does this error answer say a rate limit was reached?

    429 always does. GitHub also answers 403 for the hourly allowance (with
    `x-ratelimit-remaining: 0`) and for secondary limits (a `retry-after`
    header, or a message naming the rate limit); any other 403 is a real
    refusal and stays an error.
    """
    if code == 429:
        return True
    if code != 403:
        return False
    get = headers.get if headers is not None else (lambda _k, _d=None: None)
    return (
        get("x-ratelimit-remaining") == "0"
        or get("retry-after") is not None
        or "rate limit" in body.lower()
    )


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Return redirects as errors, so the token is never sent to the address they name."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001, ARG002
        return None


class GitHub:
    def __init__(self, repo: str, token: str | None = None, api: str | None = None) -> None:
        self.repo = repo
        self.token = token if token is not None else os.environ.get("GH_TOKEN", "")
        self.api = (api if api is not None else os.environ.get("GITHUB_API_URL", "")).rstrip("/")
        if not self.api:
            raise RuntimeError("GITHUB_API_URL is not set (Actions sets it on every runner)")
        self.rate = Rate()
        # the last pull request whose head this reader saw: (number, head sha), so a
        # gate stopped by a rate limit half-way can still post `pending` on it
        self.seen_head: tuple[int, str] | None = None

    def _note_rate(self, headers: Any) -> None:
        """Keep the allowance an answer reports, and count the request."""
        get = headers.get if headers is not None else (lambda _k, _d=None: None)
        remaining = _int(get("x-ratelimit-remaining"))
        self.rate = Rate(
            limit=_int(get("x-ratelimit-limit")) if remaining is not None else self.rate.limit,
            remaining=remaining if remaining is not None else self.rate.remaining,
            reset=_int(get("x-ratelimit-reset")) if remaining is not None else self.rate.reset,
            used=self.rate.used + 1,
        )

    def _refused(self, exc: urllib.error.HTTPError) -> Exception:
        """A rate-limit answer as `RateLimited`; any other error as it is."""
        try:
            body = exc.read().decode("utf-8", errors="replace")[:2000]
        except (OSError, ValueError):
            body = ""
        self._note_rate(exc.headers)
        if rate_limited(exc.code, exc.headers, body):
            return RateLimited(
                f"GitHub's API rate limit was reached (HTTP {exc.code}); try again later",
                self.rate,
            )
        return exc

    def _open(self, req: urllib.request.Request, opener: Any = None) -> Any:
        try:
            if opener is not None:
                return opener.open(req, timeout=30)
            return urllib.request.urlopen(req, timeout=30)  # noqa: S310 (fixed https host)
        except urllib.error.HTTPError as exc:
            if exc.code in (301, 302, 307):
                raise  # a log download's redirect, followed by the caller
            raise self._refused(exc) from exc

    def _request(self, url: str) -> tuple[Any, str]:
        req = urllib.request.Request(url)
        req.add_header("Accept", "application/vnd.github+json")
        req.add_header("X-GitHub-Api-Version", "2022-11-28")
        if self.token:
            req.add_header("Authorization", f"Bearer {self.token}")
        with self._open(req) as resp:
            self._note_rate(resp.headers)
            link = resp.headers.get("Link", "")
            return json.loads(resp.read().decode("utf-8") or "null"), link

    def _text_tail(self, url: str, scanner: repair.LogScanner | None = None) -> str:
        """The end of a plain-text download, such as a job log.

        GitHub answers a log request with a redirect to a short-lived storage
        address that carries its own signature; that address is read without
        the token. Only the last LOG_TAIL_BYTES are kept; `scanner`, if
        given, sees every line on the way (decision 0016).
        """
        req = urllib.request.Request(url)
        req.add_header("X-GitHub-Api-Version", "2022-11-28")
        if self.token:
            req.add_header("Authorization", f"Bearer {self.token}")
        try:
            resp = self._open(req, urllib.request.build_opener(_NoRedirect))
            self._note_rate(resp.headers)
        except urllib.error.HTTPError as exc:
            location = exc.headers.get("Location", "") if exc.code in (301, 302, 307) else ""
            if urllib.parse.urlsplit(location).scheme != "https":
                raise
            self._note_rate(exc.headers)
            resp = urllib.request.urlopen(location, timeout=60)  # noqa: S310 (https only)
        tail = rest = b""
        with resp:
            while chunk := resp.read(LOG_TAIL_BYTES):
                tail = (tail + chunk)[-LOG_TAIL_BYTES:]
                if scanner is not None:
                    *whole, rest = (rest + chunk).split(b"\n")
                    for raw in whole:
                        scanner.feed(raw.decode("utf-8", errors="replace"))
                    rest = rest[-LOG_TAIL_BYTES:]  # a longer line is cut, never kept whole
        if scanner is not None and rest:
            scanner.feed(rest.decode("utf-8", errors="replace"))
        lines = tail.decode("utf-8", errors="replace").splitlines()
        return "\n".join(lines[-LOG_TAIL_LINES:])

    def failed_job_log(self, run_id: int, scanner: repair.LogScanner | None = None) -> str:
        """The last lines the failed job of run `run_id` printed ("" if none failed).

        `scanner` reads the job's whole log on the way."""
        jobs = self.get(f"/actions/runs/{run_id}/jobs", filter="latest", per_page=100)
        jobs = (jobs or {}).get("jobs", [])
        job = next((j for j in jobs if j.get("conclusion") == "failure"), None) or next(
            (j for j in jobs if j.get("conclusion") in ("timed_out", "cancelled")), None
        )
        if job is None:
            return ""
        return self._text_tail(
            f"{self.api}/repos/{self.repo}/actions/jobs/{job['id']}/logs", scanner
        )

    def get(self, path: str, **params: Any) -> Any:
        query = f"?{urllib.parse.urlencode(params)}" if params else ""
        data, _ = self._request(f"{self.api}/repos/{self.repo}{path}{query}")
        return data

    def pages(self, path: str, key: str | None = None, limit: int = 10, **params: Any) -> list:
        """Every item of a paginated list (at most `limit` pages of 100)."""
        params.setdefault("per_page", 100)
        url = f"{self.api}/repos/{self.repo}{path}?{urllib.parse.urlencode(params)}"
        out: list = []
        for _ in range(limit):
            data, link = self._request(url)
            out.extend(data[key] if key else data)
            m = _NEXT.search(link or "")
            if not m:
                break
            url = m.group(1)
        return out

    # -- pull requests -------------------------------------------------------

    def comments(self, number: int) -> tuple[Comment, ...]:
        raw = self.pages(f"/issues/{number}/comments")
        return tuple(Comment(c["user"]["login"], c.get("body") or "", c["created_at"]) for c in raw)

    def pull_request(self, number: int, with_issue: bool = True) -> PullRequest:
        pr = self.get(f"/pulls/{number}")
        head_ref, head_sha = pr["head"]["ref"], pr["head"]["sha"]
        self.seen_head = (number, head_sha)
        raw_files = self.pages(f"/pulls/{number}/files", limit=5)
        files = tuple(f["filename"] for f in raw_files)
        changes = tuple((f["filename"], str(f.get("status", ""))) for f in raw_files) + tuple(
            (f["previous_filename"], "renamed-from")
            for f in raw_files
            if f.get("previous_filename")
        )
        checks = self.get(f"/commits/{head_sha}/check-runs", check_name="test").get(
            "check_runs", []
        )
        ci, ci_at = None, ""
        if checks:
            newest = max(checks, key=lambda c: c.get("id", 0))  # a re-run replaces older runs
            if newest.get("status") == "completed":
                ci, ci_at = newest.get("conclusion"), str(newest.get("completed_at") or "")
        statuses = self.pages(f"/commits/{head_sha}/statuses", limit=1)
        gate = next((s["state"] for s in statuses if s.get("context") == "campaign-gate"), None)
        notes = [c for c in self.comments(number) if c.author == REVIEW_BOT]
        reviews = tuple(
            r for c in notes for r in [parse_review(c.body, c.created_at)] if r is not None
        )
        latest: dict[str, str] = {}
        for rv in self.pages(f"/pulls/{number}/reviews", limit=3):
            if rv.get("commit_id") == head_sha and rv.get("state") in (
                "APPROVED",
                "CHANGES_REQUESTED",
            ):
                latest[rv["user"]["login"]] = rv["state"]
        approvals = tuple(sorted(u for u, s in latest.items() if s == "APPROVED"))
        issue_body = issue_title = run_title = run_workflow = ""
        run_conclusion = None
        added: tuple[tuple[str, str], ...] = ()
        m = TASK_BRANCH.match(head_ref)
        if m and with_issue:
            issue = self.get(f"/issues/{m.group(1)}")
            issue_body, issue_title = issue.get("body") or "", issue.get("title") or ""
        m = RECORD_BRANCH.match(head_ref) or MANIFEST_BRANCH.match(head_ref)
        m = m or FORK_BRANCH.match(head_ref)
        if m:
            run = self.get(f"/actions/runs/{m.group(need(m.lastindex, 'the run id'))}")
            run_title, run_conclusion = run.get("display_title", ""), run.get("conclusion")
            run_workflow = str(run.get("path", ""))
        if FORK_BRANCH.match(head_ref):
            added = self._added_texts(changes, head_sha)
        elif FAILURE_LOG_PATH in files:
            # The gate checks that a close-out only appends its section (closeout.py).
            # Read the log whenever the pull request touches it, not only when the
            # issue body is at hand: the tick reads task PRs without their issue
            # (task_pr, with_issue=False) and attaches the body afterwards, so a
            # close-out's log looked unreadable and every close-out blocked.
            text = self._text_at(FAILURE_LOG_PATH, head_sha)
            added = ((FAILURE_LOG_PATH, text),) if text is not None else ()
        return PullRequest(
            number=number,
            author=pr["user"]["login"],
            head_ref=head_ref,
            head_sha=head_sha,
            state=pr["state"],
            merged=bool(pr.get("merged")),
            mergeable=pr.get("mergeable"),
            files=files,
            ci_test=ci,
            gate_status=gate,
            labels=tuple(lb["name"] for lb in pr.get("labels", [])),
            reviews=reviews,
            approvals=approvals,
            issue_body=issue_body,
            issue_title=issue_title,
            run_title=run_title,
            run_conclusion=run_conclusion,
            created_at=pr.get("created_at", ""),
            merged_at=pr.get("merged_at") or "",
            closed_at=pr.get("closed_at") or "",
            changes=changes,
            run_workflow=run_workflow,
            added_texts=added,
            agent_note=max(notes, key=lambda c: c.created_at) if notes else None,
            ci_test_at=ci_at,
        )

    def _added_texts(
        self, changes: tuple[tuple[str, str], ...], sha: str
    ) -> tuple[tuple[str, str], ...]:
        """(path, text) of the files a fork plan adds under a campaign's forks/, at `sha`.

        Read through the contents API, so the gate never checks out the pull
        request. At most MAX_FORK_PLAN_FILES; a file that cannot be decoded is
        left out (and then missing, which the checks refuse).
        """
        out = []
        for path, status in changes[:MAX_FORK_PLAN_FILES]:
            if status != "added" or "/forks/" not in path:
                continue
            text = self._text_at(path, sha)
            if text is not None:
                out.append((path, text))
        return tuple(out)

    def _text_at(self, path: str, sha: str) -> str | None:
        """The text of `path` at commit `sha`, through the contents API (never a
        checkout); None if it cannot be read as UTF-8."""
        got = self.get(f"/contents/{urllib.parse.quote(path)}", ref=sha)
        if isinstance(got, dict) and got.get("encoding") == "base64":
            try:
                return base64.b64decode(got.get("content", "")).decode("utf-8")
            except (ValueError, UnicodeDecodeError):
                return None
        return None

    def pr_for_branch(self, branch: str, with_issue: bool = True) -> PullRequest | None:
        owner = self.repo.split("/")[0]
        found = self.get("/pulls", state="all", head=f"{owner}:{branch}", per_page=10)
        if not found:
            return None
        newest = max(found, key=lambda p: p["number"])
        return self.pull_request(newest["number"], with_issue=with_issue)

    def task_pr(self, number: int) -> PullRequest | None:
        """Issue `number`'s newest build pull request: from agent/issue-<n>, or from a
        later attempt's agent/issue-<n>-<k> once the one before was closed unmerged."""
        found = None
        for branch in task_branches(number):
            pr = self.pr_for_branch(branch, with_issue=False)
            if pr is None:
                break
            found = pr
            if pr.merged or pr.state == "open":
                break
        return found

    # -- the tick's snapshot -------------------------------------------------

    def runs(self, workflow: str, created_since: str) -> list[Run]:
        raw = self.pages(
            f"/actions/workflows/{workflow}/runs",
            key="workflow_runs",
            limit=3,
            event="workflow_dispatch",
            created=f">={created_since}",
        )
        return [
            Run(
                r["id"],
                workflow,
                r.get("display_title", ""),
                r["status"],
                r.get("conclusion"),
                r["created_at"],
                r.get("updated_at", ""),
            )
            for r in raw
        ]

    def run_logs(
        self,
        runs: list[Run],
        campaigns: frozenset[str],
        facts: dict[int, LogFacts] | None = None,
    ) -> dict[int, str]:
        """Log tails of failed data-pipeline runs of `campaigns`: the newest run of each
        step, when it failed. A log that cannot be read gives "". If `facts` is given,
        it gets each read log's error line and profile, from the whole log."""
        newest: dict[str, Run] = {}
        for r in runs:
            found = markers.parse_run_title(r.title)
            if r.workflow == "data-pipeline.yml" and found and found[0] in campaigns:
                if r.title not in newest or r.created_at > newest[r.title].created_at:
                    newest[r.title] = r
        logs: dict[int, str] = {}
        for r in newest.values():
            if r.status != "completed" or r.conclusion not in FAILED:
                continue
            scanner = repair.LogScanner()
            try:
                logs[r.id] = self.failed_job_log(r.id, scanner)
            except (OSError, ValueError):  # HTTP and network errors, a bad answer
                logs[r.id] = ""
                continue
            if facts is not None:
                facts[r.id] = scanner.facts()
        return logs

    def review_runs(self, created_since: str) -> dict[str, Run]:
        """The newest Agent review run of each pull request head, by its title, leaving
        out skipped runs (CI runs twice per push; only one of them starts a review)."""
        raw = self.pages(
            f"/actions/workflows/{REVIEW_WORKFLOW}/runs",
            key="workflow_runs",
            limit=3,
            created=f">={created_since}",
        )
        newest: dict[str, Run] = {}
        for r in raw:
            title = str(r.get("display_title", ""))
            parts = title.split(" ")  # Agent review <branch> <sha>; older runs: Agent review
            if r.get("conclusion") == "skipped" or len(parts) != 4:
                continue
            if title != review_run_title(parts[2], parts[3]):
                continue
            run = Run(
                r["id"],
                REVIEW_WORKFLOW,
                title,
                r["status"],
                r.get("conclusion"),
                r["created_at"],
                r.get("updated_at", ""),
            )
            if title not in newest or run.id > newest[title].id:
                newest[title] = run
        return newest

    # -- restarts and the red-main pause -------------------------------------

    def builds_in_flight(self, now: str) -> int:
        """Agent build runs queued or in progress, for any issue, created in the last day.

        A run is not tied to its issue: a label's run is titled after the issue,
        but a fix round's run (a dispatch) carries no issue number at all."""
        start = dt.datetime.fromisoformat(now.replace("Z", "+00:00")) - dt.timedelta(days=1)
        raw = self.pages(
            f"/actions/workflows/{BUILD_WORKFLOW}/runs",
            key="workflow_runs",
            limit=3,
            created=f">={start.strftime('%Y-%m-%dT%H:%M:%SZ')}",
        )
        return sum(1 for r in raw if r.get("status") != "completed")

    def main_check(self) -> MainCheck:
        """CI's `test` check on main's head commit: failure, success or pending.

        Only a check that ended 'failure' or 'timed_out' is red; one still
        running, cancelled or not there yet counts as pending."""
        checks = self.get("/commits/main/check-runs", check_name="test").get("check_runs", [])
        if not checks:
            return MainCheck("", "pending")
        newest = max(checks, key=lambda c: c.get("id", 0))  # a re-run replaces older runs
        state = "pending"
        if newest.get("status") == "completed":
            state = {"failure": "failure", "timed_out": "failure", "success": "success"}.get(
                newest.get("conclusion") or "", "pending"
            )
        return MainCheck(str(newest.get("head_sha", "")), state, str(newest.get("html_url", "")))

    def label_events(self, number: int) -> tuple[LabelEvent, ...]:
        """Issue `number`'s agent-build and needs-human label events, oldest first."""
        raw = self.pages(f"/issues/{number}/events", limit=5)
        return tuple(
            LabelEvent(
                e["label"]["name"],
                e["event"],
                (e.get("actor") or {}).get("login", ""),
                e["created_at"],
                int(e.get("id") or 0),
            )
            for e in raw
            if e.get("event") in ("labeled", "unlabeled")
            and (e.get("label") or {}).get("name") in RESTART_LABELS
        )

    def unblocks(self) -> tuple[Unblock, ...]:
        """`Unblocks #<n>` lines of the repository owner's recently merged pull requests.

        Only pull requests the owner opened are kept; for those, who merged it
        is read from the pull request itself (the list does not say)."""
        owner = self.repo.split("/")[0]
        raw = self.get(
            "/pulls", state="closed", sort="updated", direction="desc", per_page=UNBLOCK_PRS
        )
        out: list[Unblock] = []
        for p in raw or []:
            found = UNBLOCKS_LINE.findall((p.get("body") or "").replace("\r\n", "\n"))
            author = (p.get("user") or {}).get("login", "")
            if not found or not p.get("merged_at") or author != owner:
                continue
            merged_by = (self.get(f"/pulls/{p['number']}").get("merged_by") or {}).get("login", "")
            out.extend(
                Unblock(p["number"], int(n), author, merged_by, p["merged_at"]) for n in found
            )
        return tuple(out)

    def snapshot(
        self,
        now: str,
        enabled: bool,
        app_bot: str,
        since: str,
        root: Path,
        log_campaigns: frozenset[str] = frozenset(),
        repo_url: str = "",
        active: frozenset[str] | None = None,
        ended: frozenset[str] = frozenset(),
    ) -> Snapshot:
        """Everything the tick reads, in one pass.

        With `active` (the ids of the active campaigns) it reads only what is
        needed (`_needs`); without it, every campaign issue in full, as before.
        `ended` holds the ids of done and stopped campaigns.

        Builds in flight are read first: a build that ends while the rest is
        read then shows up with its pull request or its needs-human label.
        """
        # ops/limits.yaml first: a bad file stops the tick before it reads GitHub
        limits = load_limits(root)
        building = self.builds_in_flight(now)
        raw_issues = [r for r in self.pages("/issues", state="all", labels="campaign")]
        raw_issues = [r for r in raw_issues if "pull_request" not in r]
        needs = _needs(raw_issues, app_bot, active, ended)
        issues: list[Issue] = []
        label_events: dict[int, tuple[LabelEvent, ...]] = {}
        for raw in raw_issues:
            number = raw["number"]
            comments, with_pr = needs.get(number, (False, False))
            body, title = raw.get("body") or "", raw.get("title") or ""
            names = {lb["name"] for lb in raw.get("labels", [])}
            if with_pr and raw["state"] == "open" and names & set(RESTART_LABELS):
                label_events[number] = self.label_events(number)
            pr = self.task_pr(number) if with_pr else None
            if pr is not None:
                pr = replace(pr, issue_body=body, issue_title=title)
            issues.append(
                Issue(
                    number=number,
                    title=title,
                    body=body,
                    state=raw["state"],
                    labels=tuple(lb["name"] for lb in raw.get("labels", [])),
                    author=raw["user"]["login"],
                    created_at=raw["created_at"],
                    comments=self.comments(number) if comments else (),
                    pr=pr,
                )
            )
        runs = self.runs("explore-run.yml", since) + self.runs("data-pipeline.yml", since)
        ideations = self.runs(IDEATE_WORKFLOW, since)
        fork_prs: dict[int, PullRequest] = {}
        for r in ideations:
            found = markers.parse_run_title(r.title)
            if not found or (active is not None and found[0] not in active):
                continue
            pr = self.pr_for_branch(f"forks/{found[0]}-{found[1]}-{r.id}")
            if pr:
                fork_prs[r.id] = pr
        record_prs: dict[int, PullRequest] = {}
        for r in runs:
            if r.status != "completed" or r.conclusion != "success" or " campaign " not in r.title:
                continue
            found = markers.parse_run_title(r.title)
            if active is not None and (not found or found[0] not in active):
                continue  # a finished campaign's run: the tick no longer reads it
            if r.workflow == "explore-run.yml":
                script = r.title.split(" ")[1]
                branch = f"explore/{script}-{r.id}"
            else:
                parts = r.title.split(" ")  # Data pipeline <stage> <target> campaign ...
                branch = f"data/{parts[2]}-{parts[3]}-{r.id}"
            pr = self.pr_for_branch(branch)
            if pr:
                record_prs[r.id] = pr
        results: dict[str, object] = {}
        runs_dir = root / "research" / "explore-runs"
        for path in sorted(runs_dir.glob("*/*.json")) if runs_dir.is_dir() else []:
            try:
                results[path.relative_to(root).as_posix()] = json.loads(
                    path.read_text(encoding="utf-8")
                )
            except ValueError:
                continue
        on_main = (
            frozenset(
                p.relative_to(root).as_posix()
                for p in (root / "data" / "manifests").rglob("*.json")
            )
            if (root / "data" / "manifests").is_dir()
            else frozenset()
        )
        run_facts: dict[int, LogFacts] = {}
        logs = self.run_logs(runs, log_campaigns, run_facts) if log_campaigns else {}
        data_rules: dict[str, tuple[str, ...]] = {}
        for rel in sorted(on_main):
            try:
                notes = json.loads((root / rel).read_text(encoding="utf-8")).get("notes")
            except (OSError, ValueError, AttributeError):
                continue
            if found := datarule.rules_in_notes(notes):
                data_rules[rel] = found
        snap = Snapshot(
            now,
            enabled,
            app_bot,
            issues,
            runs + ideations,
            record_prs,
            results,
            on_main,
            logs,
            repo_url,
            fork_prs,
            run_facts,
            data_rules,
        )
        return replace(
            snap,
            label_events=label_events,
            builds_in_flight=building,
            main_ci=self.main_check(),
            unblocks=self.unblocks(),
            limits=limits,
            review_runs=self.review_runs(since),
        )


def _needs(
    raw_issues: list[dict],
    app_bot: str,
    active: frozenset[str] | None,
    ended: frozenset[str],
) -> dict[int, tuple[bool, bool]]:
    """Issue number -> (read its comments, read its pull request).

    Without `active`, every issue in full. Otherwise only the App's issues:
    - an active campaign's issues: comments, and the pull request of each
      step, repair and close-out issue (a tracking issue has none);
    - a finished campaign's tracking issue: its comments (the ledger, for the
      status page); its close-out: the pull request, while the tracking
      issue is still open (the tick closes it once that PR is merged);
    - anything else (older step issues, the status issue): neither.
    """
    if active is None:
        return {r["number"]: (True, True) for r in raw_issues}
    out: dict[int, tuple[bool, bool]] = {}
    open_tracking: set[str] = set()
    mine = [r for r in raw_issues if r["user"]["login"] == app_bot]
    for r in mine:
        cid = markers.parse_tracking(r.get("body") or "")
        if cid and r["state"] == "open":
            open_tracking.add(cid)
    for r in mine:
        body = r.get("body") or ""
        step, repair = markers.parse_step(body), markers.parse_repair(body)
        tracking, closeout = markers.parse_tracking(body), markers.parse_closeout(body)
        cid = (step or repair or ("",))[0] or tracking or closeout
        if cid and cid in active:
            out[r["number"]] = (True, not tracking)  # a tracking issue has no pull request
        elif tracking and tracking in ended:
            out[r["number"]] = (True, False)
        elif closeout and closeout in ended and closeout in open_tracking:
            out[r["number"]] = (False, True)
    return out


def safe_snapshot(gh: GitHub, **kw: Any) -> Snapshot:
    """`snapshot`, turning HTTP errors into a clear exception message.

    `RateLimited` passes through as it is: the caller waits for the next run.
    """
    try:
        return gh.snapshot(**kw)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"GitHub API error {exc.code} on {exc.url}") from exc
