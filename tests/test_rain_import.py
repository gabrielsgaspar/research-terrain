"""The Rain import: every record type, the outcome-safe split, and a second run that adds nothing.

Fixtures are written inside each test. Rain itself is not a dependency of this project, so the
importer is given a fake `log`; one test uses the real Rain when it is installed.
"""

import json
import textwrap
from pathlib import Path

import pytest

from terrain.rain_import import (
    MAP_PATH,
    REPORT_PATH,
    import_terrain,
    parse_campaign_ledger,
    split_results,
    status_lines,
    status_word,
)

IDEA = """\
---
id: "0007"
title: "Does gold move the ballot?"
status: dead
created: 2026-11-10
updated: 2026-11-12
datasets:
  - gold_panel
kill_criteria:
  - "Too few races: fewer than 300."
related: []
---

# 0007: Does gold move the ballot?

## Claim

Gold towns vote differently.

## Prediction (declared before any outcome was read)

A positive jump.

## Status

- 2026-11-10: proposed. First step is a count.
- 2026-11-11: exploring. Campaign 0007
  started (two lines).
- 2026-11-11: still exploring. Nothing new.
- 2026-11-11: campaign 0007 stopped at its gate.
- 2026-11-12: dead. Kill rule k1 was met.
"""

DECISION = """\
---
id: "{n}"
title: "Decision {n}"
status: accepted
date: 2026-11-0{d}
supersedes: {sup}
---

# {n}: Decision {n}
"""

RUN_MD = """\
# 0007_gold_gate, run 41000000001

- Script: `explore/0007_gold_gate.py` at `{commit}`
- Run: https://github.com/example/terrain/actions/runs/41000000001
- Date (UTC): 2026-11-11T10:00:00Z
- Sample: exploration half only

Text.

- [a.png](41000000001/figures/a.png)
- [late.png](41000000001/figures/late.png)
- [gone.png](41000000001/figures/gone.png)
- [idea](../../ideas/0007-gold.md)
"""

RUN_JSON = {
    "counts": {"races": 250, "e2008": 120},
    "design": {"h": 0.1, "seed": 7},
    "coverage": {"share_geolocated": 0.98},
    "balance": {"omnibus_p": 0.4},
    "power": {"mde": 0.3},
    "estimates": {"finite": True},
}

LEDGER = """\
# Campaign 0007 ledger

| Step | Kind | Status | Verdict | Links |
| --- | --- | --- | --- | --- |
| s1 | explore_run | done | killed | PR #1, run 41000000001, `0007/41000000001.md` |
| s2 | task | skipped | step s1 was killed |  |

Kill rules, as the tick applied them to the run records:

- s1: k1 (Too few races (under 300)): `counts.races < 300`, observed 250, met: killed
- s1: k2 (Some estimate is not finite): `estimates.finite != True`, observed True, not met
- s1: k3 garbled line
"""

LEDGER_NO_RUN = """\
# Campaign 0008 ledger

| Step | Kind | Status | Verdict | Links |
| --- | --- | --- | --- | --- |
| s1 | task | done | merged | #2, PR #3 |
| s2 | pipeline_run | done | ok | run 43000000003 |
"""

FAILURE_LOG = """\
# Failure log

Preamble.

## 2026-11-24: the history so far

| Campaign and step | What stopped | Category | Hours lost | Fixed by |
| --- | --- | --- | --- | --- |
| 0007 s1 (#1) | A test timed out. | plumbing | 5.6 | #476 |
| 0007 s2 | A fit failed. | agent | - | #477 |
| 0008 | Resolved by the tick. | handled | - | none |

## 2026-11-30: campaign 0008 (Gold, again)

Written by the campaign tick. 1 plumbing stop, 1.2 hours lost.

| Step | Stop | Cause | Hours lost |
| --- | --- | --- | --- |
| s9 | block | the review gave no verdict | 1.2 |
"""

COMMIT = "a" * 40


def write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def make_repo(root: Path) -> None:
    write(root, "research/ideas/0007-gold.md", IDEA)
    write(root, "research/ideas/TEMPLATE.md", "---\ntitle: T\n---\n")
    write(root, "research/decisions/0001-a.md", DECISION.format(n="0001", d=1, sup="null"))
    write(root, "research/decisions/0002-b.md", DECISION.format(n="0002", d=2, sup='"0001"'))
    write(root, "research/explore-runs/0007/41000000001.md", RUN_MD.format(commit=COMMIT))
    write(root, "research/explore-runs/0007/41000000001.json", json.dumps(RUN_JSON))
    write(root, "research/explore-runs/0007/41000000001/figures/a.png", "not really a png")
    write(root, "research/explore-runs/0007/41000000001/figures/b.png", "not linked")
    write(root, "research/explore-runs/0007/41000000001/figures/late.png", "added later")
    write(root, "research/explore-runs/0099/42000000002.json", "{}")  # no .md
    write(root, "research/campaigns/0007-gold/ledger.md", LEDGER)
    write(root, "research/campaigns/0008-gold-again/ledger.md", LEDGER_NO_RUN)
    write(root, "research/campaigns/0009-draft/campaign.md", "draft")
    write(root, "harness/failure-log.md", FAILURE_LOG)
    write(root, "confirm/pap/0018-x.md", "plan")
    write(root, "confirm/pap/README.md", "readme")
    write(root, "confirm/specs/0018-x.yaml", "spec: 1\n")
    write(root, "confirm/specs/TEMPLATE.yaml", "template: 1\n")


class FakeLog:
    def __init__(self) -> None:
        self.entries: list[tuple[str, dict, dict]] = []

    def __call__(self, kind, body, **kwargs):
        self.entries.append((kind, body, kwargs))
        return f"ID{len(self.entries):024d}"

    def of(self, kind):
        return [(body, kw) for k, body, kw in self.entries if k == kind]


def no_git(args):
    return None


RUN = "research/explore-runs/0007/41000000001"


def fake_git(args):
    """A repository where the run was recorded in one commit and its summary edited later."""
    if args[:2] == ["log", "--diff-filter=A"]:
        if args[2] == "--format=%H":
            return "c" * 40 + "\n"
        return "2026-11-20T10:00:00+00:00\n2026-11-15T09:00:00+00:00\n"
    if args[0] == "ls-tree":  # ls-tree -r --name-only <commit> -- <paths>
        return "\n".join(p for p in args[5:] if not p.endswith("late.png")) + "\n"
    if args[0] == "log":  # files changed after the commit that recorded the run
        return f"\n{RUN}.md\n"
    if args[0] in ("status", "cat-file"):
        return ""
    raise AssertionError(args)


def test_import_maps_every_record_type(tmp_path):
    make_repo(tmp_path)
    log = FakeLog()
    report = import_terrain(tmp_path, log, git=no_git)

    assert dict(report.written) == {
        "idea": 1,
        "status_change": 3,
        "decision": 5,  # 2 terrain decisions, 1 campaign summary, 2 registrations
        "run": 1,
        "agent_failure": 3,
    }
    assert not report.superseded  # no first import in this repository
    for _, body, kw in log.entries:
        assert "source_path" not in body and "source_date" not in body
        assert len(kw["origin"]["sha256"]) == 64

    [(idea, idea_kw)] = log.of("idea")
    assert idea["question"] == "Does gold move the ballot?"
    assert idea["kill_criteria_text"] == ["Too few races: fewer than 300."]
    assert idea["datasets"] == ["gold_panel"]
    assert idea["claim"] == "Gold towns vote differently."
    assert idea["prediction"] == "A positive jump."
    origin = idea_kw["origin"]
    assert (origin["path"], origin["date"]) == ("research/ideas/0007-gold.md", "2026-11-10")
    assert origin["date_kind"] == "front matter 'created'"

    changes = log.of("status_change")
    assert [(c.get("from"), c["to"], kw["origin"]["date"]) for c, kw in changes] == [
        (None, "proposed", "2026-11-10"),
        ("proposed", "exploring", "2026-11-11"),
        ("exploring", "dead", "2026-11-12"),
    ]  # "still" is no change; the front matter's "dead" is already the last line
    assert changes[1][0]["reason"] == "exploring. Campaign 0007 started (two lines)."
    assert all(kw["links"] == {"idea": "ID" + "1".zfill(24)} for _, kw in changes)

    decisions = {kw["origin"]["path"]: (body, kw) for body, kw in log.of("decision")}
    second, kw = decisions["research/decisions/0002-b.md"]
    assert second["kind"] == "terrain-decision"
    assert second["details"]["supersedes"] == "0001"
    assert kw["supersedes"] == ["ID" + "5".zfill(24)]  # entry 5: decision 0001
    assert kw["origin"]["date"] == "2026-11-02"
    summary, kw = decisions["research/campaigns/0008-gold-again/ledger.md"]
    assert summary["kind"] == "terrain-campaign-outcome"
    assert "date" not in kw["origin"]  # no git: the date is left out, not guessed
    pap, kw = decisions["confirm/pap/0018-x.md"]
    assert pap["kind"] == "registration" and "details" not in pap

    [(run, run_kw)] = log.of("run")
    assert run["kernel_mediated"] is False
    assert run["status"] == "killed"
    assert set(run["diagnostics"]) == {"counts", "design"}
    assert set(run["estimates"]) == {"coverage", "balance", "power", "estimates"}
    assert run["script"] == {"path": "explore/0007_gold_gate.py", "commit": COMMIT}
    assert "ended_at" not in run  # never stamped with the import time
    assert run["run_url"].endswith("/41000000001")
    assert run_kw["origin"]["path"] == f"{RUN}.json"
    assert run_kw["origin"]["date"] == "2026-11-11T10:00:00Z"
    assert "outputs" not in run  # no git: nothing can be shown unchanged, so nothing hashed
    assert {o["path"]: o["why"] for o in run["outputs_unhashed"]}[f"{RUN}/figures/b.png"] == (
        "not named in the run record"
    )
    assert run["campaigns"][0]["ledger_path"] == "research/campaigns/0007-gold/ledger.md"
    assert run["kill_rules"] == [
        {
            "id": "k1",
            "says": "Too few races (under 300)",
            "field": "counts.races",
            "op": "<",
            "value": 300,
            "observed": 250,
            "met": True,
        },
        {
            "id": "k2",
            "says": "Some estimate is not finite",
            "field": "estimates.finite",
            "op": "!=",
            "value": True,
            "observed": True,
            "met": False,
        },
    ]
    assert run_kw["links"] == {"idea": "ID" + "1".zfill(24)}

    failures = log.of("agent_failure")
    assert [f["cause"] for f, _ in failures] == ["plumbing", "agent", "plumbing"]
    assert failures[2][0]["what"] == "block: the review gave no verdict"
    assert failures[2][0]["details"]["where"] == "campaign 0008 s9"
    assert failures[2][1]["origin"]["date"] == "2026-11-30"

    skipped = dict(report.skipped)
    assert "confirm/pap/README.md" in skipped and "confirm/pap/README.md" not in report.files_read
    assert "research/explore-runs/0099/42000000002.json" in skipped
    assert "research/campaigns/0009-draft" in skipped
    assert "research/campaigns/0008-gold-again/ledger.md s2" in skipped  # a data run
    assert "decision.details.supersedes" not in report.left_out  # null is not missing
    assert report.left_out["run.kill_rules: rule line not parsed"] == 1
    assert "category 'handled'" in " ".join(report.left_out)
    assert (tmp_path / REPORT_PATH).is_file()


def test_second_run_adds_nothing(tmp_path):
    make_repo(tmp_path)
    first, second = FakeLog(), FakeLog()
    import_terrain(tmp_path, first, git=no_git)
    report = import_terrain(tmp_path, second, git=no_git)
    assert second.entries == [] and sum(report.written.values()) == 0
    mapped = json.loads((tmp_path / MAP_PATH).read_text(encoding="utf-8"))
    assert len(mapped) == len(first.entries)
    assert "| run | 0 | 0 | 1 |" in (tmp_path / REPORT_PATH).read_text(encoding="utf-8")


def test_first_import_entries_are_superseded_once(tmp_path):
    make_repo(tmp_path)
    old = {
        "research/ideas/0007-gold.md": {"id": "OLD-IDEA", "type": "idea"},
        f"{RUN}.json": {"id": "OLD-RUN", "type": "run"},
        "research/ideas/0006-gone.md": {"id": "OLD-GONE", "type": "idea"},
    }
    write(tmp_path, MAP_PATH, json.dumps(old))
    log = FakeLog()
    report = import_terrain(tmp_path, log, git=no_git)

    [(_, idea_kw)] = log.of("idea")
    [(_, run_kw)] = log.of("run")
    assert idea_kw["supersedes"] == ["OLD-IDEA"] and run_kw["supersedes"] == ["OLD-RUN"]
    assert all(kw["supersedes"] == [] for _, kw in log.of("status_change"))
    assert dict(report.superseded) == {"idea": 1, "run": 1}
    mapped = json.loads((tmp_path / MAP_PATH).read_text(encoding="utf-8"))
    assert mapped["research/ideas/0007-gold.md"]["supersedes"] == "OLD-IDEA"
    assert mapped["research/ideas/0006-gone.md"] == old["research/ideas/0006-gone.md"]
    text = (tmp_path / REPORT_PATH).read_text(encoding="utf-8")
    assert "## First-import entries not superseded (1)" in text and "OLD-GONE" in text

    again = FakeLog()
    assert sum(import_terrain(tmp_path, again, git=no_git).written.values()) == 0
    assert again.entries == []


def test_git_decides_which_outputs_are_hashed_and_dates_files(tmp_path):
    make_repo(tmp_path)
    log = FakeLog()
    report = import_terrain(tmp_path, log, git=fake_git)
    [(run, _)] = log.of("run")
    assert run["script"] == {"path": "explore/0007_gold_gate.py", "commit": COMMIT}
    assert [o["path"] for o in run["outputs"]] == [f"{RUN}.json", f"{RUN}/figures/a.png"]
    assert all(len(o["sha256"]) == 64 for o in run["outputs"])
    assert {o["path"]: o["why"] for o in run["outputs_unhashed"]} == {
        f"{RUN}.md": "changed since the commit that recorded the run",
        f"{RUN}/figures/b.png": "not named in the run record",
        f"{RUN}/figures/gone.png": "named in the run summary, not on disk",
        f"{RUN}/figures/late.png": "not in the commit that recorded the run",
    }
    assert report.outputs["hashed"] == 2
    pap = [kw for b, kw in log.of("decision") if kw["origin"]["path"] == "confirm/pap/0018-x.md"]
    assert pap[0]["origin"]["date"] == "2026-11-15T09:00:00+00:00"  # the file's first commit
    assert pap[0]["origin"]["date_kind"] == "git: first commit of the file"


def test_a_run_without_a_commit_has_no_script_hash(tmp_path):
    make_repo(tmp_path)
    md = RUN_MD.format(commit=COMMIT).replace(f" at `{COMMIT}`", "")
    write(tmp_path, f"{RUN}.md", md)
    log = FakeLog()
    report = import_terrain(tmp_path, log, git=fake_git)
    [(run, _)] = log.of("run")
    assert "script" not in run and run["script_path"] == "explore/0007_gold_gate.py"
    assert report.left_out["run.script: record names no commit, so no hash"] == 1


def test_split_sends_anything_doubtful_to_estimates():
    diagnostics, estimates = split_results(
        {
            "counts": {"races": 10, "win_rate": 0.5},  # a rate could use the outcome
            "sample": {"n_clusters": 40},
            "thresholds": {"mde_max": 0.2},
            "placebo": {"n_races": 9},  # not on the list
            "seed": 3,
        }
    )
    assert diagnostics == {"sample": {"n_clusters": 40}, "seed": 3}
    assert set(estimates) == {"counts", "thresholds", "placebo"}


def test_status_parsing():
    lines = status_lines("- 2026-11-01: parked (Gabriel's choice). More\n  text.\nnot a bullet\n")
    assert lines == [("2026-11-01", "parked (Gabriel's choice). More text.")]
    assert status_word("dead as a standalone design") == "dead"
    assert status_word("still exploring") is None
    assert status_word("campaign 0004 stopped") is None


def test_campaign_ledger_parsing_keeps_steps_without_runs():
    steps, rules, unread = parse_campaign_ledger(textwrap.dedent(LEDGER))
    assert [(s["step"], s["run"]) for s in steps] == [("s1", "41000000001"), ("s2", None)]
    assert [r["id"] for r in rules["s1"]] == ["k1", "k2"] and unread == 1


def test_real_rain_writes_valid_entries_once(tmp_path, monkeypatch):
    rain = pytest.importorskip("rain")
    from rain.ledger.store import Ledger
    from rain.ledger.verify import verify

    make_repo(tmp_path)
    write(tmp_path, "rain.toml", "")
    monkeypatch.setenv("RAIN_ACTOR_KIND", "kernel")
    monkeypatch.setenv("RAIN_ACTOR_NAME", "terrain-import")

    def log(kind, body, **kw):
        return rain.log(kind, body, root=tmp_path, **kw)

    first = import_terrain(tmp_path, log, git=fake_git)
    second = import_terrain(tmp_path, log, git=fake_git)
    ledger = Ledger(tmp_path)
    entries = list(ledger.entries())
    assert len(entries) == sum(first.written.values()) == 13
    assert sum(second.written.values()) == 0
    assert verify(ledger) == []
    assert {e["actor"]["kind"] for e in entries} == {"kernel"}
    assert {e["actor"]["name"] for e in entries} == {"terrain-import"}
    assert all(e["origin"]["path"] for e in entries)
    run = next(e for e in entries if e["type"] == "run")
    assert run["visibility"] == "outcome"

    # The run body matches what rain.log_run writes for the same past run.
    by_log_run = Ledger(tmp_path).get(
        rain.log_run(
            script=run["body"]["script"]["path"],
            script_commit=COMMIT,
            origin=run["origin"],
            root=tmp_path,
        )
    )["body"]
    assert by_log_run["script"] == run["body"]["script"]
    assert "ended_at" not in by_log_run and "ended_at" not in run["body"]
    assert by_log_run["kernel_mediated"] is run["body"]["kernel_mediated"] is False
