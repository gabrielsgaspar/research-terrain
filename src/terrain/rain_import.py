"""Import research-terrain's records into a Rain ledger (logic for `scripts/rain_import.py`).

Rain is not a dependency of this project, so this module never imports it: the script
passes `rain.log` in as `log`. Every entry is keyed by its source in a map file, so a
second run writes nothing. A field that cannot be read is left out and counted, never
guessed. Where the source is in the envelope's `origin` (path, date, what the date is, the
file's SHA-256), never in the body.

The first import (research-terrain PR #1017) was merged before Rain had `origin`. Its
entries cannot be edited, so each one this import writes again supersedes it: a map value
with `"import": 2` is final, any other is a first-import entry still to supersede.
"""

from __future__ import annotations

import hashlib
import json
import posixpath
import re
import subprocess
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

MAP_PATH = "research/rain-import-map.json"
REPORT_PATH = "research/rain-import-report.md"
STATUSES = {
    "proposed",
    "exploring",
    "promising",
    "parked",
    "dead",
    "registered",
    "confirmed",
    "rejected",
}
CAUSES = ("plumbing", "agent", "spec", "design")
UNRECORDED = "unrecorded"  # for a field Rain requires that terrain's record does not hold

# Top-level keys of a run's results that may be diagnostics: checks that do not use the
# outcome. A key goes there only if no leaf under it looks like an estimate (below).
DIAGNOSTIC_KEYS = {
    "counts",
    "sample",
    "coverage",
    "design",
    "thresholds",
    "seed",
    "draws",
    "elections",
}
ESTIMATE_LEAF = re.compile(
    r"^(b|se|t|z|p|p\d+|.*_p|p_.*|.*ri_p.*|estimate.*|coef.*|beta.*|mean.*|median.*|"
    r"diff.*|.*rate|effect.*|.*mde.*|ci_.*|.*share.*|.*power.*)$"
)

Log = Callable[..., str]
Git = Callable[[list[str]], str | None]


def run_git(root: Path) -> Git:
    def git(args: list[str]) -> str | None:
        try:
            return subprocess.run(
                ["git", *args], cwd=root, capture_output=True, check=True
            ).stdout.decode("utf-8")
        except (OSError, subprocess.CalledProcessError):
            return None

    return git


@dataclass
class Report:
    written: Counter = field(default_factory=Counter)
    superseded: Counter = field(default_factory=Counter)
    files_read: list[str] = field(default_factory=list)
    skipped: list[tuple[str, str]] = field(default_factory=list)
    left_out: Counter = field(default_factory=Counter)
    routed: Counter = field(default_factory=Counter)
    outputs: Counter = field(default_factory=Counter)  # "hashed" or why only the path is kept


# ---------- parsing (pure) ----------


def front_matter(text: str) -> tuple[dict[str, Any], str]:
    """Front matter and the text after it. Raises ValueError if there is none."""
    match = re.match(r"---\n(.*?)\n---\n?(.*)", text, re.S)
    if not match:
        raise ValueError("no front matter")
    meta = yaml.safe_load(match.group(1))
    if not isinstance(meta, dict):
        raise ValueError("front matter is not a mapping")
    return meta, match.group(2)


def section(body: str, heading: str) -> str | None:
    match = re.search(rf"^## {re.escape(heading)}\b[^\n]*\n(.*?)(?=^## |\Z)", body, re.S | re.M)
    return match.group(1).strip() if match else None


def status_lines(status_text: str) -> list[tuple[str, str]]:
    """Dated bullets of a Status section: (date, full text), continuation lines joined."""
    items: list[tuple[str, str]] = []
    for line in status_text.splitlines():
        start = re.match(r"^- (\d{4}-\d{2}-\d{2}): (.*)", line)
        if start:
            items.append((start.group(1), start.group(2).strip()))
        elif items and line.startswith("  ") and line.strip():
            items[-1] = (items[-1][0], f"{items[-1][1]} {line.strip()}")
    return items


def status_word(text: str) -> str | None:
    """The status a line sets: its first word, if that is a status ("still x" is no change)."""
    word = re.match(r"[A-Za-z]+", text)
    return word.group(0).lower() if word and word.group(0).lower() in STATUSES else None


def scalar(text: str) -> Any:
    text = text.strip()
    if text in ("True", "False"):
        return text == "True"
    if text == "None":
        return None
    try:
        return json.loads(text)
    except ValueError:
        return text


RULE_LINE = re.compile(r"^- (s\d+): (\S+) \((.*)\): `([^`]*)`, observed (.*), (met|not met)\b")
RULE_EXPR = re.compile(r"^(\S+) (<=|>=|==|!=|<|>) (.+)$")


def parse_campaign_ledger(text: str) -> tuple[list[dict[str, Any]], dict[str, list[dict]], int]:
    """Steps of the ledger table, kill rules by step, and the number of rule lines not read."""
    steps = []
    for row in re.findall(r"^\| (s\d+[^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|", text, re.M):
        name, kind, status, verdict, links = (cell.strip() for cell in row)
        run = re.search(r"\brun (\d{8,})", links)
        steps.append(
            {
                "step": name.split()[0],
                "label": name,
                "kind": kind,
                "status": status,
                "verdict": verdict,
                "run": run.group(1) if run else None,
            }
        )
    rules: dict[str, list[dict]] = {}
    unread = 0
    for line in text.splitlines():
        if not re.match(r"^- s\d+: ", line):
            continue
        match = RULE_LINE.match(line)
        expr = RULE_EXPR.match(match.group(4)) if match else None
        if not match or not expr:
            unread += 1
            continue
        rules.setdefault(match.group(1), []).append(
            {
                "id": match.group(2),
                "says": match.group(3),
                "field": expr.group(1),
                "op": expr.group(2),
                "value": scalar(expr.group(3)),
                "observed": scalar(match.group(5)),
                "met": match.group(6) == "met",
            }
        )
    return steps, rules, unread


def run_header(md: str) -> dict[str, str]:
    """Script, commit, run URL and date from a run summary's header lines."""
    found = {}
    patterns = {
        "name": r"^# (.+), run \d+$",
        "script": r"^- Script: `([^`]+)`(?: at `([0-9a-f]{40})`)?$",
        "url": r"^- Run: (https?:\S+)$",  # src/ may hold no literal URL (tests/test_acquire.py)
        "date": r"^- Date \(UTC\): (\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z)$",
        "sample": r"^- Sample: (.+)$",
    }
    for key, pattern in patterns.items():
        match = re.search(pattern, md, re.M)
        if match and key == "script":
            found["script_path"] = match.group(1)
            if match.group(2):
                found["script_commit"] = match.group(2)
        elif match:
            found[key] = match.group(1)
    return found


def leaf_names(value: Any) -> list[str]:
    if isinstance(value, dict):
        return [n for k, v in value.items() for n in [str(k), *leaf_names(v)]]
    if isinstance(value, list):
        return [n for v in value for n in leaf_names(v)]
    return []


def split_results(results: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """(diagnostics, estimates). Anything not clearly outcome-free goes to estimates."""
    diagnostics, estimates = {}, {}
    for key, value in results.items():
        safe = key in DIAGNOSTIC_KEYS and not any(
            ESTIMATE_LEAF.match(name.lower()) for name in leaf_names(value)
        )
        (diagnostics if safe else estimates)[key] = value
    return diagnostics, estimates


def failure_rows(text: str) -> list[dict[str, str]]:
    """Rows of the failure log's tables, each with its section's date and heading."""
    rows = []
    date = heading = ""
    header: list[str] = []
    for line in text.splitlines():
        sec = re.match(r"^## (\d{4}-\d{2}-\d{2}): (.*)", line)
        if sec:
            date, heading, header = sec.group(1), sec.group(2), []
            continue
        if not line.startswith("|"):
            header = []
            continue
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
        if not header:
            header = cells
        elif not set("".join(cells)) <= set("- "):
            rows.append(
                {
                    "date": date,
                    "heading": heading,
                    "line": line,
                    **dict(zip(header, cells, strict=False)),
                }
            )
    return rows


def failure_entry(row: dict[str, str]) -> tuple[str | None, dict[str, Any]]:
    """(cause or None if not one of the four, details) for one failure-log row."""
    if "Category" in row:  # the history tables: the category is a column
        raw = row["Category"]
        what, where, fixed = (
            row.get("What stopped", ""),
            row.get("Campaign and step", ""),
            row.get("Fixed by"),
        )
    else:  # per-campaign sections list plumbing stops only (failure-log.md, its preamble)
        raw = "plumbing"
        what = ": ".join(x for x in (row.get("Stop"), row.get("Cause")) if x)
        where = " ".join(x for x in (row["heading"].split(" (")[0], row.get("Step", "")) if x)
        fixed = None
    cause = raw.split()[0] if raw else ""
    details = {"terrain_category": raw, "where": where, "hours_lost": row.get("Hours lost")}
    if fixed:
        details["fixed_by"] = fixed
    return (cause if cause in CAUSES else None), {"what": what, "details": details}


# ---------- the import ----------


class Importer:
    def __init__(self, root: Path, log: Log, git: Git | None = None) -> None:
        self.root, self.log = root, log
        self.git = git or run_git(root)
        self.map_file = root / MAP_PATH
        self.map: dict[str, dict[str, Any]] = (
            json.loads(self.map_file.read_text(encoding="utf-8")) if self.map_file.exists() else {}
        )
        self.report = Report()
        self.shas: dict[str, str] = {}

    def read(self, rel: str) -> str:
        self.report.files_read.append(rel)
        return (self.root / rel).read_text(encoding="utf-8")

    def skip(self, rel: str, why: str) -> None:
        self.report.skipped.append((rel, why))

    def missing(self, what: str, n: int = 1) -> None:
        self.report.left_out[what] += n

    def sha(self, rel: str) -> str:
        if rel not in self.shas:
            self.shas[rel] = hashlib.sha256((self.root / rel).read_bytes()).hexdigest()
        return self.shas[rel]

    def origin(self, rel: str, date: Any, date_kind: str, what: str) -> dict[str, str]:
        """The envelope's origin: the source file, its SHA-256 and, if known, its date."""
        found = {"path": rel, "sha256": self.sha(rel)}
        if date:
            found["date"], found["date_kind"] = str(date), date_kind
        else:
            self.missing(f"{what}: origin.date")
        return found

    def put(
        self,
        key: str,
        entry_type: str,
        body: dict[str, Any],
        origin: dict[str, str],
        supersedes: list[str] | None = None,
        **kwargs: Any,
    ) -> str:
        """Write one entry unless this import already wrote it. Returns its id.

        A first-import entry under the same key is superseded by the new one.
        """
        old = self.map.get(key)
        if old and old.get("import") == 2:
            return old["id"]
        replaces = [old["id"]] if old else []
        entry_id = self.log(
            entry_type, body, origin=origin, supersedes=replaces + (supersedes or []), **kwargs
        )
        self.map[key] = {"id": entry_id, "type": entry_type, "import": 2}
        if old:
            self.map[key]["supersedes"] = old["id"]
            self.report.superseded[entry_type] += 1
        self.report.written[entry_type] += 1
        # Saved after every entry, so a crash mid-run never leads to a second write.
        self.map_file.parent.mkdir(parents=True, exist_ok=True)
        self.map_file.write_text(
            json.dumps(self.map, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
        )
        return entry_id

    def git_lines(self, args: list[str]) -> list[str] | None:
        out = self.git(args)
        return None if out is None else [line for line in out.splitlines() if line.strip()]

    def added_in(self, rel: str, fmt: str) -> str | None:
        """`fmt` of the commit that first added the file (the oldest), or None."""
        lines = self.git_lines(["log", "--diff-filter=A", f"--format={fmt}", "--", rel])
        return lines[-1] if lines else None

    def rels(self, pattern: str) -> list[str]:
        return sorted(p.relative_to(self.root).as_posix() for p in self.root.glob(pattern))

    # ideas -> idea + status_change

    def ideas(self) -> dict[str, str]:
        by_number: dict[str, str] = {}
        for rel in self.rels("research/ideas/*.md"):
            if not re.match(r"\d{4}-", Path(rel).name):
                self.skip(rel, "not an idea record (template or readme)")
                continue
            try:
                meta, body = front_matter(self.read(rel))
            except (ValueError, yaml.YAMLError) as error:
                self.skip(rel, f"front matter not readable: {error}")
                continue
            if not meta.get("title"):
                self.skip(rel, "no title in front matter")
                continue
            entry: dict[str, Any] = {"question": str(meta["title"])}
            optional = {
                "claim": section(body, "Claim"),
                "prediction": section(body, "Prediction"),
                "kill_criteria_text": meta.get("kill_criteria") or None,
                "datasets": meta.get("datasets") or None,
                "terrain_id": str(meta["id"]) if meta.get("id") else None,
                "related": meta.get("related") or None,
            }
            for name, value in optional.items():
                if value is None:
                    self.missing(f"idea.{name}")
                else:
                    entry[name] = value
            origin = self.origin(rel, meta.get("created"), "front matter 'created'", "idea")
            idea_id = self.put(rel, "idea", entry, origin)
            by_number[Path(rel).name[:4]] = idea_id
            self.statuses(rel, idea_id, meta, section(body, "Status") or "")
        return by_number

    def statuses(self, rel: str, idea_id: str, meta: dict[str, Any], text: str) -> None:
        last = None
        for date, line in status_lines(text):
            to = status_word(line)
            if to is None:
                if not line.lower().startswith("still"):
                    self.missing("status_change: dated status line without a status word")
                continue
            if to == last:
                continue
            body = {"target": idea_id, "to": to, "reason": line}
            if last:
                body["from"] = last
            self.missing("status_change.triggered_by")
            origin = self.origin(rel, date, "dated line of the idea's Status section", "")
            self.put(
                f"{rel}#status/{date}/{to}",
                "status_change",
                body,
                origin,
                links={"idea": idea_id},
            )
            last = to
        current = str(meta.get("status", "")).strip()
        if current not in STATUSES:
            self.missing("status_change: current status not in Rain's list")
            return
        if current == last:
            return
        body = {
            "target": idea_id,
            "to": current,
            "reason": "Status in the idea's front matter at import.",
        }
        if last:
            body["from"] = last
        self.missing("status_change.triggered_by")
        origin = self.origin(
            rel,
            meta.get("updated"),
            "front matter 'updated': the status held on this date",
            "status_change (current status)",
        )
        self.put(
            f"{rel}#status/current/{current}",
            "status_change",
            body,
            origin,
            links={"idea": idea_id},
        )

    # decisions

    def decisions(self) -> None:
        by_number: dict[str, str] = {}
        for rel in self.rels("research/decisions/*.md"):
            if not re.match(r"\d{4}-", Path(rel).name):
                self.skip(rel, "not a decision record (template)")
                continue
            try:
                meta, _ = front_matter(self.read(rel))
            except (ValueError, yaml.YAMLError) as error:
                self.skip(rel, f"front matter not readable: {error}")
                continue
            details = {}
            for name in ("id", "title", "status", "supersedes"):
                if name not in meta:
                    self.missing(f"decision.details.{name}")
                elif meta[name] is not None:
                    details["number" if name == "id" else name] = str(meta[name])
            supersedes = [by_number[s] for s in [details.get("supersedes")] if s in by_number]
            body = {
                "what": details.get("title", rel),
                "by": UNRECORDED,
                "kind": "terrain-decision",
                "details": details,
            }
            self.missing("decision.by (terrain-decision)")
            origin = self.origin(rel, meta.get("date"), "front matter 'date'", "decision")
            by_number[Path(rel).name[:4]] = self.put(
                rel, "decision", body, origin, supersedes=supersedes
            )

    # campaigns, then runs (a run's kill rules come from its campaign's ledger)

    def campaigns(self) -> tuple[dict[str, list[dict]], list[tuple[str, dict, list]]]:
        by_run: dict[str, list[dict]] = {}
        unmatched: list[tuple[str, dict, list]] = []
        for folder in self.rels("research/campaigns/*/"):
            rel = f"{folder}/ledger.md"
            if not (self.root / rel).is_file():
                self.skip(folder, "no ledger.md (campaign not run yet, or ledger not written)")
                continue
            steps, rules, unread = parse_campaign_ledger(self.read(rel))
            if unread:
                self.missing("run.kill_rules: rule line not parsed", unread)
            campaign = Path(folder).name
            matched = False
            for step in steps:
                if step["run"] and step["kind"] != "explore_run":
                    self.skip(f"{rel} {step['label']}", f"{step['kind']} step: not an explore run")
                elif step["run"]:
                    record = {
                        "campaign": campaign,
                        "step": step["label"],
                        "verdict": step["verdict"],
                        "rules": rules.get(step["step"], []),
                        "ledger_path": rel,
                    }
                    by_run.setdefault(step["run"], []).append(record)
                    matched = True
            if not matched:
                unmatched.append((rel, {"campaign": campaign}, steps))
        return by_run, unmatched

    def outputs(self, rel: str, md_rel: str, md: str) -> tuple[list[dict], list[dict]]:
        """(hashed, path only). A file is hashed only if the run record names it and Git
        shows it unchanged since the commit that recorded the run."""
        folder = rel[: -len(".json")]
        base = posixpath.dirname(md_rel)
        linked = {
            posixpath.normpath(posixpath.join(base, link))
            for link in re.findall(r"\]\(([^)\s]+)\)", md)
            if "://" not in link
        }
        named = {rel, md_rel} | {p for p in linked if p.startswith(folder + "/")}
        on_disk = {rel, md_rel, *self.rels(f"{folder}/**/*.*")}
        paths = sorted(named | on_disk)
        commit = self.added_in(rel, "%H")
        present = changed = set()
        if commit:
            present = set(
                self.git_lines(["ls-tree", "-r", "--name-only", commit, "--", *paths]) or []
            )
            changed = set(
                self.git_lines(["log", "--format=", "--name-only", f"{commit}..HEAD", "--", *paths])
                or []
            )
            changed |= {
                line[3:] for line in self.git_lines(["status", "--porcelain", "--", *paths]) or []
            }
        hashed, path_only = [], []
        for path in paths:
            if path not in named:
                why = "not named in the run record"
            elif path not in on_disk:
                why = "named in the run summary, not on disk"
            elif not commit:
                why = "no Git history for the run record"
            elif path not in present:
                why = "not in the commit that recorded the run"
            elif path in changed:
                why = "changed since the commit that recorded the run"
            else:
                why = None
            self.report.outputs[why or "hashed"] += 1
            if why:
                path_only.append({"path": path, "why": why})
            else:
                hashed.append({"path": path, "sha256": self.sha(path)})
        return hashed, path_only

    def runs(self, ideas: dict[str, str], campaigns: dict[str, list[dict]]) -> set[str]:
        imported: set[str] = set()
        for rel in self.rels("research/explore-runs/*/*.json"):
            md_rel = rel[:-5] + ".md"
            if not (self.root / md_rel).is_file():
                self.skip(rel, "no matching .md summary")
                continue
            try:
                results = json.loads(self.read(rel))
            except ValueError as error:
                self.skip(rel, f"not valid JSON: {error}")
                continue
            if not isinstance(results, dict):
                self.skip(rel, "results are not a JSON object")
                continue
            md = self.read(md_rel)
            header = run_header(md)
            run_id = Path(rel).stem
            diagnostics, estimates = split_results(results)
            for key in diagnostics:
                self.report.routed[("diagnostics", key)] += 1
            for key in estimates:
                self.report.routed[("estimates", key)] += 1
            # The body rain.log_run writes for a past run: the script pinned by the commit it
            # ran at, never hashed from today's file, and no ended_at stamped at import time.
            body: dict[str, Any] = {
                "status": "ok",
                "kernel_mediated": False,
                "terrain_run_id": run_id,
            }
            if diagnostics:
                body["diagnostics"] = diagnostics
            if estimates:
                body["estimates"] = estimates
            for key, name in (("name", "script_name"), ("url", "run_url"), ("sample", "sample")):
                if key in header:
                    body[name] = header[key]
                else:
                    self.missing(f"run.{name}")
            script, commit = header.get("script_path"), header.get("script_commit")
            if script and commit:
                body["script"] = {"path": script, "commit": commit}
                if self.git(["cat-file", "-e", f"{commit}:{script}"]) is None:
                    self.missing("run.script: not found at its recorded commit (kept as recorded)")
            elif script:
                body["script_path"] = script
                self.missing("run.script: record names no commit, so no hash")
            else:
                self.missing("run.script")
            hashed, path_only = self.outputs(rel, md_rel, md)
            if hashed:
                body["outputs"] = hashed
            if path_only:
                body["outputs_unhashed"] = path_only
            matches = campaigns.get(run_id, [])
            if matches:
                body["campaigns"] = [{k: v for k, v in m.items() if k != "rules"} for m in matches]
                rules = [r for m in matches for r in m["rules"]]
                if rules:
                    body["kill_rules"] = rules
                if any("killed" in m["verdict"] for m in matches):
                    body["status"] = "killed"
            else:
                self.missing("run.campaigns (run in no campaign ledger)")
            for absent in ("rows", "started_at", "ended_at", "seed"):
                self.missing(f"run.{absent} (not in terrain's run records)")
            idea = ideas.get(Path(rel).parent.name)
            if idea is None:
                self.missing("run.links.idea (no idea file for the run's folder)")
            origin = self.origin(rel, header.get("date"), "run summary 'Date (UTC)'", "run")
            self.put(rel, "run", body, origin, links={"idea": idea} if idea else None)
            imported.add(run_id)
        return imported

    def campaign_summaries(self, unmatched: list[tuple[str, dict, list]]) -> None:
        for rel, details, steps in unmatched:
            verdicts = Counter(f"{s['kind']}: {s['verdict'] or s['status']}" for s in steps)
            what = f"Campaign {details['campaign']}: " + (
                "; ".join(f"{n} x {v}" for v, n in sorted(verdicts.items())) or "no steps"
            )
            body = {
                "what": what,
                "by": "terrain campaign tick (ledger.md)",
                "kind": "terrain-campaign-outcome",
                "details": {**details, "steps": steps},
            }
            origin = self.origin(
                rel,
                self.added_in(rel, "%cI"),
                "git: first commit of the file",
                "decision (campaign ledger)",
            )
            self.put(rel, "decision", body, origin)

    def failures(self) -> None:
        rel = "harness/failure-log.md"
        if not (self.root / rel).is_file():
            self.skip(rel, "missing")
            return
        for row in failure_rows(self.read(rel)):
            cause, entry = failure_entry(row)
            if cause is None:
                self.missing(
                    f"agent_failure: row skipped, category {entry['details']['terrain_category']!r}"
                )
                continue
            body = {
                "role": UNRECORDED,
                "cause": cause,
                "what": entry["what"],
                "details": entry["details"],
            }
            self.missing("agent_failure.role")
            self.missing("agent_failure.how_caught")
            key = hashlib.sha256(row["line"].encode("utf-8")).hexdigest()[:16]
            origin = self.origin(rel, row["date"], "date of the failure log's section", "")
            self.put(f"{rel}#row/{key}", "agent_failure", body, origin)

    def registrations(self) -> None:
        # Only numbered files; nothing else under confirm/ is opened (hard limit).
        for pattern in ("confirm/pap/*.md", "confirm/specs/*.yaml"):
            for rel in self.rels(pattern):
                if not re.match(r"\d{4}-", Path(rel).name):
                    self.skip(rel, "not a registration (readme or template); not opened")
                    continue
                self.report.files_read.append(rel)
                body = {
                    "what": f"Registration file {rel}",
                    "by": UNRECORDED,
                    "kind": "registration",
                }
                self.missing("decision.by (registration)")
                origin = self.origin(
                    rel,
                    self.added_in(rel, "%cI"),
                    "git: first commit of the file",
                    "decision (registration)",
                )
                self.put(f"{rel}@{origin['sha256']}", "decision", body, origin)

    def run(self) -> Report:
        ideas = self.ideas()
        self.decisions()
        by_run, unmatched = self.campaigns()
        imported = self.runs(ideas, by_run)
        for run_id, records in sorted(by_run.items()):
            if run_id not in imported:
                for record in records:
                    self.missing("kill rules: campaign step names a run with no record")
                    unmatched.append(
                        (record["ledger_path"], {"campaign": record["campaign"], "run": run_id}, [])
                    )
        self.campaign_summaries(unmatched)
        self.failures()
        self.registrations()
        return self.report


def render_report(report: Report, map_: dict[str, dict[str, Any]]) -> str:
    in_ledger = Counter(v["type"] for v in map_.values())
    left = sorted(k for k, v in map_.items() if v.get("import") != 2)
    lines = [
        "# Rain import of research-terrain's records",
        "",
        "Written by `scripts/rain_import.py`. Every entry's actor is"
        " `{kind: kernel, name: terrain-import}`. Its envelope's `origin` holds the source"
        " file's path and SHA-256 and, where the record has one, the record's own date and"
        " what that date is. The map from source to entry id is"
        f" `{MAP_PATH}`.",
        "",
        "The first import (PR #1017) kept the source in the body. Each entry written again"
        " here supersedes the first import's entry for the same source (`supersedes` in the"
        " envelope, and in the map).",
        "",
        "## Entries by type",
        "",
        "| Type | Written this run | Of these, superseding a first-import entry"
        " | From this import, in total |",
        "| --- | --- | --- | --- |",
    ]
    for kind in sorted(in_ledger | report.written):
        lines.append(
            f"| {kind} | {report.written[kind]} | {report.superseded[kind]} | {in_ledger[kind]} |"
        )
    lines += ["", f"## First-import entries not superseded ({len(left)})", ""]
    lines += [
        "Their source no longer gives the same key (a file changed or was removed). They"
        " stay in the ledger as they were written.",
        "",
    ]
    lines += [f"- `{k}`: {map_[k]['id']}" for k in left]
    lines += ["", f"## Fields left out ({sum(report.left_out.values())} in all)", ""]
    lines += ["| Field | Times |", "| --- | --- |"]
    lines += [f"| {k} | {n} |" for k, n in sorted(report.left_out.items())]
    lines += ["", "## Run outputs", ""]
    lines += [
        "A file is hashed only if the run record names it (the results JSON, the summary,"
        " or a file the summary links to under the run's folder) and Git shows it unchanged"
        " since the commit that recorded the run. Any other file is kept by path only, under"
        " `outputs_unhashed`, with the reason.",
        "",
        "| Output | Files |",
        "| --- | --- |",
    ]
    lines += [f"| {k} | {n} |" for k, n in sorted(report.outputs.items())]
    lines += ["", "## Run results: where each top-level key went", ""]
    lines += [
        "Diagnostics hold only keys from a fixed list (counts, sample, coverage, design,"
        " thresholds, seed, draws, elections) with no leaf named like an estimate,"
        " p-value, mean, share, rate, MDE or power. Everything else is under estimates.",
        "",
        "| Field | Key | Runs |",
        "| --- | --- | --- |",
    ]
    lines += [f"| {w} | `{k}` | {n} |" for (w, k), n in sorted(report.routed.items())]
    lines += ["", f"## Files skipped ({len(report.skipped)})", ""]
    lines += [f"- `{rel}`: {why}" for rel, why in report.skipped]
    lines += ["", f"## Files read ({len(report.files_read)})", ""]
    lines += [f"- `{rel}`" for rel in report.files_read]
    return "\n".join(lines) + "\n"


def import_terrain(root: Path, log: Log, git: Git | None = None) -> Report:
    importer = Importer(root, log, git)
    report = importer.run()
    (root / REPORT_PATH).write_text(
        render_report(report, importer.map), encoding="utf-8", newline="\n"
    )
    return report
