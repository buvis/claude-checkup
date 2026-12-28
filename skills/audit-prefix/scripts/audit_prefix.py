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

from claude_paths import config_dir, iter_jsonl_numbered
from findings import Finding, to_dict
from tokens import BOOT_PREFIX_BUDGET

DEFAULT_BUDGET = BOOT_PREFIX_BUDGET
ERROR_TAIL = 2000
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
            stdin=subprocess.DEVNULL,
        )
    except (OSError, subprocess.SubprocessError) as error:
        output = getattr(error, "stderr", None) or getattr(error, "stdout", None)
        tail = (output or "")[-ERROR_TAIL:]
        if isinstance(tail, bytes):
            tail = tail.decode("utf-8", errors="replace")
        raise ProbeError(f"live probe failed: {error}\n{tail}".rstrip()) from error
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


def _first_assistant(transcript: Path) -> dict:
    """First assistant record; a malformed line before it is an error."""
    with transcript.open(encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(
                    f"malformed line {line_no} in {transcript}") from error
            if isinstance(row, dict) and row.get("type") == "assistant":
                return row
    return {}


def _prefix_tokens(transcript: Path) -> int:
    """Input-side tokens of the first assistant message."""
    message = _first_assistant(transcript).get("message")
    usage = message.get("usage") if isinstance(message, dict) else None
    if isinstance(usage, dict):
        counts = [usage.get(key, 0) for key in USAGE_KEYS]
        if all(type(count) is int and count >= 0 for count in counts) and sum(counts):
            return sum(counts)
    raise ValueError(f"no usable usage on the first assistant message in {transcript}")


def _size(path: Path) -> int:
    return path.stat().st_size if path.is_file() else 0


def _plugin_count(settings_file: Path) -> int:
    """Enabled plugins; an unusable settings file warns and counts as zero."""
    if not settings_file.is_file():
        return 0
    try:
        settings = json.loads(settings_file.read_text(encoding="utf-8"))
        if not isinstance(settings, dict):
            raise ValueError("not a JSON object")
        plugins = settings.get("enabledPlugins", {})
        if not isinstance(plugins, dict):
            raise ValueError("enabledPlugins is not an object")
    except (OSError, ValueError) as error:
        print(f"audit-prefix: ignoring {settings_file}: {error}", file=sys.stderr)
        return 0
    return sum(value is True for value in plugins.values())


def _columns(project: Path) -> dict:
    config = config_dir()
    rules = [config / "CLAUDE.md", config / "AGENTS.md", *config.glob("rules/*.md")]
    return {
        "rules_bytes": sum(_size(path) for path in rules),
        "memory_bytes": _size(_project_dir(project) / "memory" / "MEMORY.md"),
        "skill_count": sum(path.is_dir() for path in config.glob("skills/*")),
        "plugin_count": _plugin_count(config / "settings.json"),
    }


def _finding(severity: str, title: str, fix: str) -> dict:
    return to_dict(Finding(severity, title, fix, audit="prefix"))


def _findings(tokens: int, budget: int, previous: dict | None) -> list[dict]:
    if previous is None:
        over = f", exceeds budget {budget}" if tokens > budget else ""
        return [_finding(
            "INFO",
            f"prefix baseline recorded: {tokens} tokens{over}",
            "Run the audit again later to detect growth.",
        )]
    findings = []
    if tokens > budget:
        findings.append(_finding(
            "MEDIUM",
            f"boot prefix {tokens} exceeds budget {budget}",
            "Trim rules, memory, skills or plugins, or raise the limit with --budget.",
        ))
    if previous["tokens"] and tokens * 10 > previous["tokens"] * 11:
        percent = round((tokens / previous["tokens"] - 1) * 100)
        findings.append(_finding(
            "LOW",
            f"prefix creep +{percent}% since {previous['ts'][:10]}",
            "Review what was added to rules, memory, skills and plugins.",
        ))
    return findings


def _previous_row(history: Path, project: str) -> dict | None:
    """Newest history row of `project` with a usable token count and timestamp."""
    previous = None
    if history.exists():
        for _, row in iter_jsonl_numbered(history):
            if (row.get("project") == project
                    and type(row.get("tokens")) is int
                    and isinstance(row.get("ts"), str)):
                previous = row
    return previous


def _append_row(history: Path, row: dict) -> None:
    history.parent.mkdir(parents=True, exist_ok=True)
    with history.open("a+b") as handle:
        if handle.tell():
            handle.seek(-1, os.SEEK_END)
            if handle.read(1) != b"\n":
                handle.write(b"\n")
        handle.write((json.dumps(row) + "\n").encode("utf-8"))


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
    project = Path(os.path.realpath(args.project or config_dir()))

    try:
        find_transcript = _newest_transcript if args.skip_probe else run_probe
        tokens = _prefix_tokens(find_transcript(project))
        columns = _columns(project)
        previous = _previous_row(args.history, str(project))
        row = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "project": str(project),
            "tokens": tokens,
            "budget": args.budget,
            "mode": "skip-probe" if args.skip_probe else "probe",
        }
        report = {
            "audit": "prefix",
            "tokens": tokens,
            "budget": args.budget,
            "previous": None if previous is None else previous["tokens"],
            "note": SKIP_NOTE if args.skip_probe else PROBE_NOTE,
            "columns": columns,
            "findings": _findings(tokens, args.budget, previous),
        }
        _append_row(args.history, row)
    except (ProbeError, OSError, ValueError) as error:
        print(f"audit-prefix: {error}", file=sys.stderr)
        return 1

    print(json.dumps(report) if args.json_only else _render(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
