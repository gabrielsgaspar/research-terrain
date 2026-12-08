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


def fake_git(args):
    if args[0] == "show":
        return "print('gold')\n"
    return "2026-11-20T10:00:00+00:00\n2026-11-15T09:00:00+00:00\n"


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

    [(idea, _)] = log.of("idea")
    assert idea["question"] == "Does gold move the ballot?"
    assert idea["kill_criteria_text"] == ["Too few races: fewer than 300."]
    assert idea["datasets"] == ["gold_panel"]
    assert idea["claim"] == "Gold towns vote differently."
    assert idea["prediction"] == "A positive jump."
    assert idea["source_path"] == "research/ideas/0007-gold.md"
    assert idea["source_date"] == "2026-11-10"

    changes = [body for body, _ in log.of("status_change")]
    assert [(c.get("from"), c["to"], c["source_date"]) for c in changes] == [
        (None, "proposed", "2026-11-10"),
        ("proposed", "exploring", "2026-11-11"),
        ("exploring", "dead", "2026-11-12"),
    ]  # "still" is no change; the front matter's "dead" is already the last line
    assert changes[1]["reason"] == "exploring. Campaign 0007 started (two lines)."
    assert all(kw["links"] == {"idea": "ID" + "1".zfill(24)} for _, kw in log.of("status_change"))

    decisions = {body["source_path"]: (body, kw) for body, kw in log.of("decision")}
    second, kw = decisions["research/decisions/0002-b.md"]
    assert second["kind"] == "terrain-decision"
    assert second["details"]["supersedes"] == "0001"
    assert kw["supersedes"] == ["ID" + "5".zfill(24)]  # entry 5: decision 0001
    summary, _ = decisions["research/campaigns/0008-gold-again/ledger.md"]
    assert summary["kind"] == "terrain-campaign-outcome"
    assert "source_date" not in summary  # no git: the date is left out, not guessed
    pap, _ = decisions["confirm/pap/0018-x.md"]
    assert pap["kind"] == "registration" and len(pap["details"]["sha256"]) == 64

    [(run, run_kw)] = log.of("run")
    assert run["kernel_mediated"] is False
    assert run["status"] == "killed"
    assert set(run["diagnostics"]) == {"counts", "design"}
    assert set(run["estimates"]) == {"coverage", "balance", "power", "estimates"}
    assert run["script_path"] == "explore/0007_gold_gate.py"
    assert run["script_commit"] == COMMIT and "script" not in run
    assert run["run_url"].endswith("/41000000001")
    assert run["source_date"] == "2026-11-11T10:00:00Z"
    assert [o["path"] for o in run["outputs"]][-1].endswith("figures/a.png")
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

    failures = [body for body, _ in log.of("agent_failure")]
    assert [f["cause"] for f in failures] == ["plumbing", "agent", "plumbing"]
    assert failures[2]["what"] == "block: the review gave no verdict"
    assert failures[2]["details"]["where"] == "campaign 0008 s9"
    assert failures[2]["source_date"] == "2026-11-30"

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
    assert "| run | 0 | 1 |" in (tmp_path / REPORT_PATH).read_text(encoding="utf-8")


def test_git_fills_script_hash_and_file_dates(tmp_path):
    make_repo(tmp_path)
    log = FakeLog()
    import_terrain(tmp_path, log, git=fake_git)
    [(run, _)] = log.of("run")
    assert run["script"]["path"] == "explore/0007_gold_gate.py"
    assert len(run["script"]["sha256"]) == 64
    pap = [b for b, _ in log.of("decision") if b["source_path"] == "confirm/pap/0018-x.md"][0]
    assert pap["source_date"] == "2026-11-15T09:00:00+00:00"  # the oldest: the file's first commit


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

    first = import_terrain(tmp_path, log, git=no_git)
    second = import_terrain(tmp_path, log, git=no_git)
    ledger = Ledger(tmp_path)
    entries = list(ledger.entries())
    assert len(entries) == sum(first.written.values()) == 13
    assert sum(second.written.values()) == 0
    assert verify(ledger) == []
    assert {e["actor"]["kind"] for e in entries} == {"kernel"}
    assert {e["actor"]["name"] for e in entries} == {"terrain-import"}
    run = next(e for e in entries if e["type"] == "run")
    assert run["visibility"] == "outcome"
