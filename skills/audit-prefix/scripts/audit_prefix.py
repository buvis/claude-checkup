#!/usr/bin/env python3
"""Measure the boot prefix of a Claude Code project and track its growth."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

# Bootstrap shared lib; fail loud if missing.
_LIB = Path(__file__).resolve().parents[3] / "lib"
if not _LIB.is_dir():
    sys.exit(f"claude-checkup: shared lib not found at {_LIB}")
if str(_LIB) not in sys.path:
    sys.path.insert(0, str(_LIB))

from claude_paths import config_dir
from findings import Finding, to_dict

DEFAULT_BUDGET = 50_000
USAGE_KEYS = ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")
PROBE_NOTE = "Measured from a fresh probe session; the probe costs one API call."
SKIP_NOTE = (
    "Read from the newest existing transcript; less controlled than a probe, "
    "because that session may have started under different conditions."
)


class ProbeError(Exception):
    """The live probe could not produce a transcript."""


def run_probe(project: Path) -> Path:
    """Start a fresh session in `project` and return its transcript."""
    project = project.absolute()
    transcripts = _project_dir(project)
    before = set(transcripts.glob("*.jsonl"))
    try:
        subprocess.run(
            ["claude", "-p", "reply ok"],
            cwd=project, timeout=120, check=True, capture_output=True,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise ProbeError(f"live probe failed: {error}") from error
    created = set(transcripts.glob("*.jsonl")) - before
    if not created:
        raise ProbeError(f"live probe wrote no transcript in {transcripts}")
    return max(created, key=lambda p: p.stat().st_mtime)


def _project_dir(project: Path) -> Path:
    return config_dir() / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(project))


def _newest_transcript(project: Path) -> Path:
    transcripts = list(_project_dir(project).glob("*.jsonl"))
    if not transcripts:
        raise ValueError(f"no transcript found for {project}")
    return max(transcripts, key=lambda p: p.stat().st_mtime)


def _json_objects(path: Path) -> list[dict]:
    rows = []
    for line in path.read_text(encoding="utf-8").split("\n"):
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def _prefix_tokens(transcript: Path) -> int:
    """Input-side tokens of the first assistant message."""
    rows = _json_objects(transcript)
    first = next((r for r in rows if r.get("type") == "assistant"), {})
    message = first.get("message")
    usage = message.get("usage") if isinstance(message, dict) else None
    if isinstance(usage, dict):
        counts = [usage.get(key, 0) for key in USAGE_KEYS]
        if all(isinstance(count, int) for count in counts) and sum(counts):
            return sum(counts)
    raise ValueError(f"no usable usage on the first assistant message in {transcript}")


def _size(path: Path) -> int:
    return path.stat().st_size if path.is_file() else 0


def _columns(project: Path) -> dict:
    config = config_dir()
    rules = [config / "CLAUDE.md", config / "AGENTS.md", *config.glob("rules/*.md")]
    settings_file = config / "settings.json"
    settings = (
        json.loads(settings_file.read_text(encoding="utf-8"))
        if settings_file.is_file()
        else {}
    )
    return {
        "rules_bytes": sum(_size(path) for path in rules),
        "memory_bytes": _size(_project_dir(project) / "memory" / "MEMORY.md"),
        "skill_count": sum(path.is_dir() for path in config.glob("skills/*")),
        "plugin_count": sum(
            v is True for v in settings.get("enabledPlugins", {}).values()),
    }


def _finding(severity: str, title: str, fix: str) -> dict:
    return to_dict(Finding(severity, title, fix, audit="prefix"))


def _findings(tokens: int, budget: int, previous: dict | None) -> list[dict]:
    findings = []
    if tokens > budget:
        findings.append(_finding(
            "MEDIUM",
            f"boot prefix {tokens} exceeds budget {budget}",
            "Trim rules, memory, skills or plugins, or raise the limit with --budget.",
        ))
    if previous is None:
        findings.append(_finding(
            "INFO",
            f"prefix baseline recorded: {tokens} tokens",
            "Run the audit again later to detect growth.",
        ))
    elif previous["tokens"] and tokens * 10 > previous["tokens"] * 11:
        percent = round((tokens / previous["tokens"] - 1) * 100)
        findings.append(_finding(
            "LOW",
            f"prefix creep +{percent}% since {previous['ts'][:10]}",
            "Review what was added to rules, memory, skills and plugins.",
        ))
    return findings


def _render(report: dict) -> str:
    columns = report["columns"]
    previous = report["previous"]
    lines = [
        f"Boot prefix: {report['tokens']:,} tokens (budget {report['budget']:,})",
        f"Previous: {'none' if previous is None else f'{previous:,} tokens'}",
        report["note"],
        "Contributors (size estimates, not token counts):",
        f"  rules: {columns['rules_bytes']:,} bytes",
        f"  memory: {columns['memory_bytes']:,} bytes",
        f"  skills: {columns['skill_count']}",
        f"  plugins: {columns['plugin_count']}",
    ]
    lines += [f"{f['severity']}: {f['title']}. {f['fix']}" for f in report["findings"]]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, help="default: the config dir")
    parser.add_argument("--budget", type=int, default=DEFAULT_BUDGET)
    parser.add_argument(
        "--history",
        type=Path,
        default=Path.home() / ".local/state/claude-checkup/prefix-history.jsonl",
    )
    parser.add_argument("--skip-probe", action="store_true")
    parser.add_argument("--json-only", action="store_true")
    args = parser.parse_args(argv)
    project = Path(os.path.abspath(args.project or config_dir()))

    try:
        find_transcript = _newest_transcript if args.skip_probe else run_probe
        tokens = _prefix_tokens(find_transcript(project))
        columns = _columns(project)
        rows = _json_objects(args.history) if args.history.exists() else []
        previous = next(
            (r for r in reversed(rows) if r.get("project") == str(project)), None)
        row = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "project": str(project),
            "tokens": tokens,
            "budget": args.budget,
            "mode": "skip-probe" if args.skip_probe else "probe",
        }
        args.history.parent.mkdir(parents=True, exist_ok=True)
        with args.history.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row) + "\n")
    except (ProbeError, OSError, ValueError) as error:
        print(f"audit-prefix: {error}", file=sys.stderr)
        return 1

    report = {
        "audit": "prefix",
        "tokens": tokens,
        "budget": args.budget,
        "previous": None if previous is None else previous["tokens"],
        "note": SKIP_NOTE if args.skip_probe else PROBE_NOTE,
        "columns": columns,
        "findings": _findings(tokens, args.budget, previous),
    }
    print(json.dumps(report) if args.json_only else _render(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
