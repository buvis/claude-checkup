#!/usr/bin/env python3
"""Mine Claude Code transcripts to show where tokens went."""

from __future__ import annotations

import argparse
import json
import os
import statistics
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

# Token class -> transcript usage field.
USAGE_FIELDS = {
    "input": "input_tokens",
    "output": "output_tokens",
    "cache_read": "cache_read_input_tokens",
    "cache_write": "cache_creation_input_tokens",
}
# Relative Opus-weighted cost per token; yields shares, not dollars.
WEIGHTS = {"input": 15, "output": 75, "cache_read": 1.5, "cache_write": 18.75}
DEFAULT_DAYS = 14
DEFAULT_BUDGET_PREFIX = 50_000
SESSION_SHARE_LIMIT = 0.05
TOP_TIER_LIMIT = 0.60
TOP_TIER_MARKERS = ("opus", "fable")
TOP_SESSIONS = 5
REPORT_DIR = Path("docs/dev/project-management/audit-results")


class Scan:
    """Running totals of one walk; holds no transcript rows."""

    def __init__(self, cutoff: datetime) -> None:
        self.cutoff = cutoff
        self.files = 0
        self.projects = set()
        self.session_ids = set()
        self.unparseable_lines = 0
        self.invalid_usage_rows = 0
        self.unreadable_files = []
        self.seen_ids = set()
        self.totals = [0] * len(USAGE_FIELDS)
        self.models = Counter()
        self.sidechain_turns = 0
        self.sidechain_cost = 0.0
        self.sessions = {}  # (project, session) -> [turns, cost]
        self.first_contexts = []


def _cost(tokens) -> float:
    return sum(count * WEIGHTS[name] for name, count in zip(USAGE_FIELDS, tokens))


def _turn(row: dict, message: dict) -> tuple | None:
    """(timestamp, model, sidechain, token counts), or None if unusable."""
    usage = message.get("usage")
    if not isinstance(usage, dict):
        return None
    tokens = tuple(usage.get(field) for field in USAGE_FIELDS.values())
    if not all(type(count) is int and count >= 0 for count in tokens):
        return None
    moment = parse_iso(row.get("timestamp"))
    if moment is None:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    model = str(message.get("model") or "unknown")
    return moment, model, row.get("isSidechain") is True, tokens


def _read_line(scan: Scan, line: str, number: int, turns: dict) -> None:
    try:
        row = json.loads(line)
    except (ValueError, RecursionError):
        row = None
    if not isinstance(row, dict):
        scan.unparseable_lines += 1
        return
    if row.get("type") != "assistant":
        return
    message = row.get("message")
    if not isinstance(message, dict):
        scan.invalid_usage_rows += 1
        return
    if message.get("model") == "<synthetic>":
        return
    turn = _turn(row, message)
    if turn is None:
        scan.invalid_usage_rows += 1
        return
    msg_id = message.get("id")
    # A row without an id is its own turn, keyed by its line number.
    turns[msg_id if isinstance(msg_id, str) else number] = turn


def _read_turns(scan: Scan, path: Path) -> dict:
    """Turns of one file by message id; the last row of an id wins."""
    turns = {}
    try:
        with path.open(encoding="utf-8") as handle:
            for number, line in enumerate(handle):
                if line.strip():
                    _read_line(scan, line, number, turns)
    except (OSError, UnicodeDecodeError) as error:
        scan.unreadable_files.append({"file": str(path), "reason": str(error)})
    return turns


def _add_file(scan: Scan, path: Path, project: str, session: str, main_file: bool) -> None:
    first_pending = main_file
    for key, (moment, model, sidechain, tokens) in _read_turns(scan, path).items():
        is_first = first_pending and not sidechain
        if is_first:
            first_pending = False
        if moment < scan.cutoff or key in scan.seen_ids:
            continue
        if isinstance(key, str):
            scan.seen_ids.add(key)
        cost = _cost(tokens)
        scan.totals = [total + count for total, count in zip(scan.totals, tokens)]
        scan.models[model] += 1
        if sidechain:
            scan.sidechain_turns += 1
            scan.sidechain_cost += cost
        entry = scan.sessions.setdefault((project, session), [0, 0.0])
        entry[0] += 1
        entry[1] += cost
        if is_first:
            # Boot context is everything sent in: all classes but output.
            scan.first_contexts.append(sum(tokens) - tokens[1])


def _transcripts(scan: Scan, root: Path) -> list:
    """Every *.jsonl below a project; unlike glob, records unreadable directories."""
    def record(error: OSError) -> None:
        # A stray file or a dangling link under root holds no transcripts.
        if not isinstance(error, (NotADirectoryError, FileNotFoundError)):
            scan.unreadable_files.append({"file": error.filename, "reason": str(error)})

    # Walking each project, not root, keeps symlinked project directories.
    # No is_dir() filter: it hides (3.14) or raises (3.9) on an unreachable link target.
    return sorted(Path(folder) / name
                  for project in root.glob("*")
                  for folder, _, names in os.walk(project, onerror=record)
                  for name in names if name.endswith(".jsonl"))


def _walk(root: Path, cutoff: datetime) -> Scan:
    scan = Scan(cutoff)
    for path in _transcripts(scan, root):
        parts = path.relative_to(root).parts
        main_file = len(parts) == 2
        session = path.stem if main_file else parts[1]
        try:
            if path.stat().st_mtime < cutoff.timestamp():
                continue
        except OSError as error:
            scan.unreadable_files.append({"file": str(path), "reason": str(error)})
            continue
        scan.files += 1
        scan.projects.add(parts[0])
        scan.session_ids.add(session)
        _add_file(scan, path, parts[0], session, main_file)
    return scan


def _check_scan(scan: Scan, root: Path) -> None:
    """Refuse to report on a scan that cannot be trusted."""
    if not scan.projects:
        raise ValueError(f"no projects scanned under {root}")
    if not scan.sessions:
        raise ValueError(f"no usable turn in the window under {root}")
    running = os.environ.get("CLAUDE_CODE_SESSION_ID")
    if running and running not in scan.session_ids:
        raise ValueError(f"running session {running} not found under {root}")


def _share(part: float, whole: float) -> float:
    return part / whole if whole else 0.0


def _first_turn_context(contexts: list) -> dict:
    ordered = sorted(contexts)
    count = len(ordered)
    if not count:
        return {"count": 0, "median": None, "p90": None}
    nearest_rank = (9 * count + 9) // 10
    return {
        "count": count,
        "median": int(statistics.median(ordered)),
        "p90": ordered[nearest_rank - 1],
    }


def _rankings(scan: Scan, total_cost: float) -> tuple:
    """Top sessions and the per-project rollup, largest cost first."""
    sessions = []
    projects = {}
    for (project, session), (turns, cost) in sorted(scan.sessions.items()):
        sessions.append({"session": session, "project": project, "turns": turns,
                         "weighted_cost": cost, "share": _share(cost, total_cost)})
        rollup = projects.setdefault(
            project, {"project": project, "sessions": 0, "turns": 0, "weighted_cost": 0.0})
        rollup["sessions"] += 1
        rollup["turns"] += turns
        rollup["weighted_cost"] += cost
    for rollup in projects.values():
        rollup["share"] = _share(rollup["weighted_cost"], total_cost)

    def by_cost(item: dict) -> float:
        return -item["weighted_cost"]

    return sorted(sessions, key=by_cost)[:TOP_SESSIONS], sorted(projects.values(), key=by_cost)


def _metrics(scan: Scan) -> dict:
    total_cost = _cost(scan.totals)
    turns = sum(scan.models.values())
    top_sessions, projects = _rankings(scan, total_cost)
    return {
        "totals": dict(zip(USAGE_FIELDS, scan.totals)),
        "weighted_shares": {
            name: _share(count * WEIGHTS[name], total_cost)
            for name, count in zip(USAGE_FIELDS, scan.totals)
        },
        "first_turn_context": _first_turn_context(scan.first_contexts),
        "model_mix": {
            model: {"turns": count, "share": count / turns}
            for model, count in scan.models.most_common()
        },
        "sidechain": {
            "turns": scan.sidechain_turns,
            "turn_share": scan.sidechain_turns / turns,
            "weighted_share": _share(scan.sidechain_cost, total_cost),
        },
        "top_sessions": top_sessions,
        "projects": projects,
    }


def _finding(severity: str, title: str, fix: str) -> Finding:
    return Finding(severity, title, fix, audit="spend")


def _findings(scanned: dict, metrics: dict, budget: int) -> list:
    findings = []
    median = metrics["first_turn_context"]["median"]
    if median is not None and median > budget:
        findings.append(_finding(
            "MEDIUM",
            f"boot prefix median {median} exceeds budget {budget}",
            "Put the boot prefix on a diet: trim rules, memory, skills and plugins.",
        ))
    largest = metrics["top_sessions"][0]["share"]
    if largest > SESSION_SHARE_LIMIT:
        findings.append(_finding(
            "LOW",
            f"single session holds {largest * 100:.1f}% "
            f"(>{SESSION_SHARE_LIMIT:.0%}) of window spend",
            "Use session hand-off: start a fresh session before the context grows large.",
        ))
    top_tier = sum(
        entry["turns"] for model, entry in metrics["model_mix"].items()
        if any(marker in model for marker in TOP_TIER_MARKERS))
    tier_share = top_tier / scanned["turns"]
    if tier_share > TOP_TIER_LIMIT:
        findings.append(_finding(
            "LOW",
            f"top-tier models carry {tier_share * 100:.1f}% "
            f"(>{TOP_TIER_LIMIT:.0%}) of turns - tiering gap",
            "Use tier routing: send routine work to a cheaper model tier.",
        ))
    skipped = (scanned["unparseable_lines"], scanned["invalid_usage_rows"],
               len(scanned["unreadable_files"]))
    if any(skipped):
        findings.append(_finding(
            "INFO",
            "incomplete scan: {} unparseable lines, {} invalid usage rows, "
            "{} unreadable files".format(*skipped),
            "Totals leave this input out; check the scanned counts.",
        ))
    return sort_findings(findings)


def _report(scan: Scan, config: Path, days: int, as_of: str, budget: int) -> dict:
    scanned = {
        "config_dir": str(config),
        "as_of": as_of,
        "days": days,
        "projects": len(scan.projects),
        "files": scan.files,
        "sessions": len(scan.sessions),
        "turns": sum(scan.models.values()),
        "unparseable_lines": scan.unparseable_lines,
        "invalid_usage_rows": scan.invalid_usage_rows,
        "unreadable_files": scan.unreadable_files,
    }
    metrics = _metrics(scan)
    findings = _findings(scanned, metrics, budget)
    counts = Counter(finding.severity for finding in findings)
    return {
        "audit": "spend",
        "scanned": scanned,
        "findings": [to_dict(finding) for finding in findings],
        "summary": {severity: counts[severity] for severity in SEVERITIES},
        "metrics": metrics,
    }


def _table(title: str, header: tuple, rows: list) -> list:
    lines = ["", f"## {title}", "", "| " + " | ".join(header) + " |",
             "|" + " --- |" * len(header)]
    lines += ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]
    return lines


def _finding_lines(findings: list) -> list:
    if not findings:
        return ["", "Spend audit: clean."]
    lines = []
    for severity in SEVERITIES:
        group = [f for f in findings if f["severity"] == severity]
        if group:
            lines += ["", f"## {severity}", ""]
            lines += [f"- {f['title']}. {f['fix']}" for f in group]
    return lines


def _metric_lines(metrics: dict) -> list:
    context = metrics["first_turn_context"]
    side = metrics["sidechain"]
    lines = _table("Token classes", ("class", "tokens", "share"), [
        (name, f"{count:,}", f"{metrics['weighted_shares'][name]:.1%}")
        for name, count in metrics["totals"].items()])
    lines += _table("First-turn context", ("sessions", "median", "p90"),
                    [tuple("n/a" if context[key] is None else context[key]
                           for key in ("count", "median", "p90"))])
    lines += _table("Model mix", ("model", "turns", "share"), [
        (model, entry["turns"], f"{entry['share']:.1%}")
        for model, entry in metrics["model_mix"].items()])
    lines += _table("Sidechain", ("turns", "turn share", "weighted share"), [
        (side["turns"], f"{side['turn_share']:.1%}", f"{side['weighted_share']:.1%}")])
    lines += _table("Top sessions", ("session", "project", "turns", "share"), [
        (s["session"], s["project"], s["turns"], f"{s['share']:.1%}")
        for s in metrics["top_sessions"]])
    lines += _table("Projects", ("project", "sessions", "turns", "share"), [
        (p["project"], p["sessions"], p["turns"], f"{p['share']:.1%}")
        for p in metrics["projects"]])
    return lines


def _render(report: dict) -> str:
    scanned = report["scanned"]
    lines = [f"# Spend audit {scanned['as_of']}", "",
             "Shares are relative Opus-weighted units, not dollars."]
    lines += _finding_lines(report["findings"])
    lines += _metric_lines(report["metrics"])
    lines += _table("Scanned", ("item", "value"), [
        (name, len(value) if name == "unreadable_files" else value)
        for name, value in scanned.items()])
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
    parser.add_argument("--budget-prefix", type=_positive_int, default=DEFAULT_BUDGET_PREFIX)
    parser.add_argument("--json-only", action="store_true")
    args = parser.parse_args(argv)
    config = config_dir()
    root = config / "projects"
    now = datetime.now(timezone.utc)
    as_of = now.date().isoformat()

    try:
        scan = _walk(root, now - timedelta(days=args.days))
        _check_scan(scan, root)
        report = _report(scan, config, args.days, as_of, args.budget_prefix)
        if not args.json_only:
            target = Path.cwd() / REPORT_DIR / f"audit-spend-{as_of}.md"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(_render(report), encoding="utf-8")
            print(f"audit-spend: report written to {target}", file=sys.stderr)
    except (OSError, ValueError, OverflowError) as error:
        print(f"audit-spend: {error}", file=sys.stderr)
        return 1

    print(json.dumps(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
