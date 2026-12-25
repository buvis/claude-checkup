#!/usr/bin/env python3
"""Mine Claude Code transcripts to show which tool errors and hook blocks recur."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Bootstrap shared lib; fail loud if missing.
_LIB = Path(__file__).resolve().parents[3] / "lib"
if not _LIB.is_dir():
    sys.exit(f"claude-checkup: shared lib not found at {_LIB}")
if str(_LIB) not in sys.path:
    sys.path.insert(0, str(_LIB))

from claude_paths import config_dir, parse_iso
from findings import SEVERITIES, Finding, sort_findings, to_dict

DEFAULT_DAYS = 30
HOOK_BLOCK_LIMIT = 20
MODIFIED_FILE_LIMIT = 20
NOT_READ_LIMIT = 20
TOP_EDITED_FILES = 10
TOP_REPORT_MESSAGES = 20
REPORT_DIR = Path("docs/dev/project-management/audit-results")

EDIT_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
NOT_READ = "has not been read yet"
MODIFIED = "modified since read"
CLASSES = (NOT_READ, MODIFIED)
TALLY_KEYS = ("errors_by_tool", "error_classes", "modified_since_read_files",
              "edits_by_file", "blocked_hooks", "raw_blocks")

HOOK_PREFIX = re.compile(r"PreToolUse:\S+ hook error:")
HOOK_COMMAND = re.compile(r" \[([^\n]*?)\]: ")
SCRIPT = re.compile(r"""[^\s"']+\.(?:py|sh|bash|js|mjs|cjs|ts|rb|pl|ps1)(?![\w.-])""")
PLUGIN = re.compile(r"/plugins/cache/[^/]+/([^/]+)/[^/]+/")
BLOCKED_COMMAND = re.compile(r"Blocked bash `([^`]+)`")

EVIDENCE_NOTE = (
    "Only is_error tool_results are counted; a string found elsewhere is not an event. "
    "On 2026-07-14, string counts of subagent_prompt_overrun looked like events "
    "until the sampled task_aborts[] arrays proved empty."
)
PRIVACY_NOTE = (
    "The messages are verbatim tool output and can hold private data. "
    "Review this file before you commit or share it."
)


class Scan:
    """Running totals of one walk; holds no transcript rows."""

    def __init__(self, cutoff: datetime) -> None:
        self.cutoff = cutoff
        self.files = 0
        self.error_events = 0
        self.unparseable_lines = 0
        self.unreadable_files = []
        self.seen_uses = set()
        self.seen_results = set()
        self.projects = {}  # project -> {tally key: Counter}
        self.messages = {}  # message -> {"tools": Counter, "projects": Counter}


def _new_tally() -> dict:
    return {key: Counter() for key in TALLY_KEYS}


def _in_window(scan: Scan, row: dict) -> bool:
    moment = parse_iso(row.get("timestamp"))
    if moment is None:
        return True
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment >= scan.cutoff


def _error_text(content: object) -> str:
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    return "\n".join(
        block["text"] for block in content
        if isinstance(block, dict) and block.get("type") == "text"
        and isinstance(block.get("text"), str))


def _add_use(scan: Scan, block: dict, counted: bool, tally: dict, uses: dict) -> None:
    name = str(block.get("name") or "?")
    data = block.get("input")
    key = "notebook_path" if name == "NotebookEdit" else "file_path"
    path = data.get(key) if isinstance(data, dict) else None
    path = path if isinstance(path, str) else None
    tool_id = block.get("id")
    if isinstance(tool_id, str):
        uses[tool_id] = (name, path)
        if not counted or tool_id in scan.seen_uses:
            return
        scan.seen_uses.add(tool_id)
    if counted and name in EDIT_TOOLS and path is not None:
        tally["edits_by_file"][path] += 1


def _read_line(scan: Scan, line: str, tally: dict, uses: dict, errors: list) -> None:
    try:
        row = json.loads(line)
    except (ValueError, RecursionError):
        row = None
    if not isinstance(row, dict):
        scan.unparseable_lines += 1
        return
    kind = row.get("type")
    message = row.get("message")
    if kind not in ("assistant", "user") or not isinstance(message, dict):
        return
    content = message.get("content")
    if not isinstance(content, list):
        return
    counted = _in_window(scan, row)
    for block in content:
        if not isinstance(block, dict):
            continue
        if kind == "assistant" and block.get("type") == "tool_use":
            _add_use(scan, block, counted, tally, uses)
        elif (kind == "user" and counted and block.get("type") == "tool_result"
              and block.get("is_error") is True):
            errors.append((block.get("tool_use_id"), _error_text(block.get("content"))))


def _add_hook_block(tally: dict, text: str, start: int) -> None:
    bracket = HOOK_COMMAND.match(text, start)
    script = SCRIPT.search(bracket.group(1)) if bracket else None
    if script is None:
        tally["raw_blocks"][text] += 1
        return
    plugin = PLUGIN.search(script.group(0))
    command = BLOCKED_COMMAND.search(text, bracket.end())
    key = (plugin.group(1) if plugin else None,
           os.path.basename(script.group(0)),
           command.group(1) if command else None)
    tally["blocked_hooks"][key] += 1


def _add_error(scan: Scan, project: str, tool: str, path: str | None, text: str) -> None:
    tally = scan.projects[project]
    scan.error_events += 1
    tally["errors_by_tool"][tool] += 1
    entry = scan.messages.setdefault(text, {"tools": Counter(), "projects": Counter()})
    entry["tools"][tool] += 1
    entry["projects"][project] += 1
    hook = HOOK_PREFIX.match(text)
    if hook:
        _add_hook_block(tally, text, hook.end())
        return
    if tool not in EDIT_TOOLS and tool != "?":
        return
    for name in CLASSES:
        if name in text:
            tally["error_classes"][name] += 1
    if MODIFIED in text and path is not None:
        tally["modified_since_read_files"][path] += 1


def _add_file(scan: Scan, path: Path, project: str) -> None:
    tally = scan.projects.setdefault(project, _new_tally())
    uses = {}
    errors = []
    try:
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    _read_line(scan, line, tally, uses, errors)
    except (OSError, UnicodeDecodeError) as error:
        scan.unreadable_files.append({"file": str(path), "reason": str(error)})
    for tool_id, text in errors:
        tool_id = tool_id if isinstance(tool_id, str) else None
        if tool_id in uses:
            # Forked and resumed sessions copy rows into another file.
            if tool_id in scan.seen_results:
                continue
            scan.seen_results.add(tool_id)
        tool, edited = uses.get(tool_id, ("?", None))
        _add_error(scan, project, tool, edited, text)


def _transcripts(scan: Scan, root: Path, wanted: str) -> list:
    """Every *.jsonl below a project; unlike glob, records unreadable directories."""
    def record(error: OSError) -> None:
        # A stray file or a dangling link under root holds no transcripts.
        if not isinstance(error, (NotADirectoryError, FileNotFoundError)):
            scan.unreadable_files.append({"file": error.filename, "reason": str(error)})

    # Walking each project, not root, keeps symlinked project directories.
    # No is_dir() filter: it hides (3.14) or raises (3.9) on an unreachable link target.
    return sorted(Path(folder) / name
                  for project in root.glob("*") if wanted in project.name
                  for folder, _, names in os.walk(project, onerror=record)
                  for name in names if name.endswith(".jsonl"))


def _walk(root: Path, cutoff: datetime, project: str | None) -> Scan:
    scan = Scan(cutoff)
    wanted = (project or "").replace("/", "-").replace(".", "-")
    for path in _transcripts(scan, root, wanted):
        try:
            if path.stat().st_mtime < cutoff.timestamp():
                continue
        except OSError as error:
            scan.unreadable_files.append({"file": str(path), "reason": str(error)})
            continue
        scan.files += 1
        _add_file(scan, path, path.relative_to(root).parts[0])
    return scan


def _check_scan(scan: Scan, root: Path, project: str | None) -> None:
    """Refuse to report on a scan that read nothing."""
    if not scan.files:
        match = f" for project {project!r}" if project is not None else ""
        raise ValueError(f"no transcript scanned under {root}{match}")


def _ranked(counts: dict) -> list:
    # str() orders hook keys, whose parts can be None.
    return sorted(counts.items(), key=lambda item: (-item[1], str(item[0])))


def _tally_metrics(tally: dict) -> dict:
    def rows(key: str, label: str) -> list:
        return [{label: value, "count": count} for value, count in _ranked(tally[key])]

    return {
        "errors_by_tool": dict(_ranked(tally["errors_by_tool"])),
        "error_classes": {name: tally["error_classes"][name] for name in CLASSES},
        "modified_since_read_files": rows("modified_since_read_files", "file"),
        "edits_by_file": rows("edits_by_file", "file")[:TOP_EDITED_FILES],
        "blocked_hooks": [
            {"plugin": plugin, "script": script, "command": command, "count": count}
            for (plugin, script, command), count in _ranked(tally["blocked_hooks"])
        ],
        "raw_blocks": rows("raw_blocks", "message"),
    }


def _metrics(scan: Scan) -> dict:
    total = _new_tally()
    for tally in scan.projects.values():
        for key in TALLY_KEYS:
            total[key].update(tally[key])
    counts = {text: sum(entry["tools"].values()) for text, entry in scan.messages.items()}
    metrics = _tally_metrics(total)
    metrics["messages"] = [
        {"message": text, "count": count,
         "tools": dict(scan.messages[text]["tools"]),
         "projects": dict(scan.messages[text]["projects"])}
        for text, count in _ranked(counts)
    ]
    metrics["projects"] = {
        name: _tally_metrics(tally) for name, tally in sorted(scan.projects.items())}
    return metrics


def _finding(severity: str, title: str, fix: str) -> Finding:
    return Finding(severity, title, fix, audit="frictions")


def _threshold_findings(metrics: dict) -> list:
    commands = Counter()
    for block in metrics["blocked_hooks"]:
        if block["command"] is not None:
            commands[block["command"]] += block["count"]
    findings = [
        _finding("LOW", f"hook-blocked `{command}` x{count} (>={HOOK_BLOCK_LIMIT})",
                 "add prompt-side prophylaxis (dispatch-prologue precedent)")
        for command, count in _ranked(commands) if count >= HOOK_BLOCK_LIMIT]
    findings += [
        _finding("MEDIUM",
                 f"file {entry['file']} hit modified-since-read x{entry['count']} "
                 f"(>={MODIFIED_FILE_LIMIT})",
                 "shared-writer contention, route writes through one owner (statectl precedent)")
        for entry in metrics["modified_since_read_files"]
        if entry["count"] >= MODIFIED_FILE_LIMIT]
    for name, project in metrics["projects"].items():
        count = project["error_classes"][NOT_READ]
        if count >= NOT_READ_LIMIT:
            findings.append(_finding(
                "LOW", f"Edit-before-Read x{count} (>={NOT_READ_LIMIT}) in {name}",
                "read-first gap"))
    return findings


def _findings(scanned: dict, metrics: dict) -> list:
    findings = _threshold_findings(metrics)
    skipped = (scanned["unparseable_lines"], len(scanned["unreadable_files"]))
    if any(skipped):
        findings.append(_finding(
            "INFO",
            "incomplete scan: {} unparseable lines, {} unreadable files".format(*skipped),
            "Counts leave this input out; check the scanned counts."))
    return sort_findings(findings)


def _report(scan: Scan, config: Path, days: int, as_of: str, project: str | None) -> dict:
    scanned = {
        "config_dir": str(config),
        "as_of": as_of,
        "days": days,
        "project": project,
        "projects": len(scan.projects),
        "files": scan.files,
        "error_events": scan.error_events,
        "unparseable_lines": scan.unparseable_lines,
        "unreadable_files": scan.unreadable_files,
        "string_presence_is_not_evidence": EVIDENCE_NOTE,
    }
    metrics = _metrics(scan)
    findings = _findings(scanned, metrics)
    counts = Counter(finding.severity for finding in findings)
    return {
        "audit": "frictions",
        "scanned": scanned,
        "findings": [to_dict(finding) for finding in findings],
        "summary": {severity: counts[severity] for severity in SEVERITIES},
        "metrics": metrics,
    }


def _cell(value: object) -> str:
    text = "n/a" if value is None else str(value)
    return " ".join(text.replace("|", "\\|").splitlines())


def _table(title: str, header: tuple, rows: list) -> list:
    if not rows:
        return []
    lines = ["", f"### {title}", "", "| " + " | ".join(header) + " |",
             "|" + " --- |" * len(header)]
    lines += ["| " + " | ".join(_cell(cell) for cell in row) + " |" for row in rows]
    return lines


def _finding_lines(findings: list) -> list:
    if not findings:
        return ["", "Frictions audit: clean."]
    lines = []
    for severity in SEVERITIES:
        group = [f for f in findings if f["severity"] == severity]
        if group:
            lines += ["", f"## {severity}", ""]
            lines += [f"- {f['title']}. {f['fix']}" for f in group]
    return lines


def _project_lines(name: str, metrics: dict) -> list:
    lines = ["", f"## Project {name}"]
    for title, key, label in (("Errors by tool", "errors_by_tool", "tool"),
                              ("Error classes", "error_classes", "class")):
        lines += _table(title, (label, "count"), list(metrics[key].items()))
    for title, key, header in (
            ("Modified since read", "modified_since_read_files", ("file", "count")),
            ("Most edited files", "edits_by_file", ("file", "count")),
            ("Blocked hooks", "blocked_hooks", ("plugin", "script", "command", "count")),
            ("Unparsed hook blocks", "raw_blocks", ("message", "count"))):
        lines += _table(title, header,
                        [tuple(entry[column] for column in header) for entry in metrics[key]])
    return lines


def _message_lines(messages: list) -> list:
    lines = ["", "## Most frequent messages", "", PRIVACY_NOTE]
    for entry in messages[:TOP_REPORT_MESSAGES]:
        runs = re.findall(r"`+", entry["message"])
        fence = "`" * max([3] + [len(run) + 1 for run in runs])
        lines += ["", f"Count: {entry['count']}", "", fence, entry["message"], fence]
    more = max(len(messages) - TOP_REPORT_MESSAGES, 0)
    lines += ["", f"The JSON output holds {more} more distinct messages."]
    return lines


def _render(report: dict) -> str:
    scanned = report["scanned"]
    lines = [f"# Frictions audit {scanned['as_of']}", "",
             scanned["string_presence_is_not_evidence"]]
    lines += _finding_lines(report["findings"])
    for name, metrics in report["metrics"]["projects"].items():
        lines += _project_lines(name, metrics)
    lines += _message_lines(report["metrics"]["messages"])
    lines += ["", "## Scanned"]
    lines += _table("Totals", ("item", "value"), [
        (name, len(value) if name == "unreadable_files" else value)
        for name, value in scanned.items() if name != "string_presence_is_not_evidence"])
    lines += [f"- unreadable: {u['file']}: {u['reason']}" for u in scanned["unreadable_files"]]
    return "\n".join(lines) + "\n"


def _positive_int(text: str) -> int:
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=_positive_int, default=DEFAULT_DAYS)
    parser.add_argument("--project")
    parser.add_argument("--json-only", action="store_true")
    args = parser.parse_args(argv)
    config = config_dir()
    root = config / "projects"
    now = datetime.now(timezone.utc)
    as_of = now.date().isoformat()

    try:
        scan = _walk(root, now - timedelta(days=args.days), args.project)
        _check_scan(scan, root, args.project)
        report = _report(scan, config, args.days, as_of, args.project)
        if not args.json_only:
            target = Path.cwd() / REPORT_DIR / f"audit-frictions-{as_of}.md"
            target.parent.mkdir(parents=True, exist_ok=True)
            # Truncated tool output can hold lone surrogates, which UTF-8 rejects.
            target.write_text(_render(report), encoding="utf-8", errors="backslashreplace")
            print(f"audit-frictions: report written to {target}", file=sys.stderr)
    except (OSError, ValueError, OverflowError) as error:
        print(f"audit-frictions: {error}", file=sys.stderr)
        return 1

    print(json.dumps(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
