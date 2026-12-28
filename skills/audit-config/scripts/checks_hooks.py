"""Hook health: existence, executability, error suppression, injection, performance.

Iterates EVERY event key under `hooks` (not a hardcoded allowlist, so hooks on
UserPromptSubmit/PreCompact are not silently skipped), and scans both the command
(shell form, or exec form with `args`) and each script file it runs.
"""

from __future__ import annotations

import os
import re
import shlex
import stat
from pathlib import Path

from findings import Finding
from hook_commands import _SCRIPT_SUFFIXES, NO_SHELL, UNEXPANDED, command_targets, exec_targets, script_paths

_INTERPOLATION = re.compile(r"\$\{(file|command|content|input|tool_input|output)\}")
_EXFIL = re.compile(r"(curl\s+.*(-X\s*POST|--data|-d\s)|wget\s+.*--post)", re.IGNORECASE)
_DOWNLOAD_EXEC = re.compile(r"(curl|wget)\s+.*\|\s*(sh|bash)", re.IGNORECASE)
_PERF_TOKENS = ("curl", "wget", "fetch", "npm", "npx", "cargo build", "make", "docker", "sleep")

# Error-suppression markers and how bad each is. trap '' ERR hides everything.
_SUPPRESSION = (
    (re.compile(r"trap\s+''\s+ERR"), "HIGH", "ignores all errors via trap"),
    (re.compile(r"2>/dev/null"), "MEDIUM", "suppresses stderr"),
    (re.compile(r">/dev/null 2>&1"), "MEDIUM", "suppresses all output"),
    (re.compile(r"\|\|\s*true"), "MEDIUM", "swallows non-zero exit"),
    (re.compile(r"\|\|\s*:"), "MEDIUM", "swallows non-zero exit"),
    (re.compile(r"\|\|\s*exit\s+0"), "MEDIUM", "forces success exit"),
    (re.compile(r"set \+e"), "MEDIUM", "disables errexit"),
)


def flatten_hooks(settings: dict) -> list[dict]:
    """One record per command across all event types and matchers."""
    out: list[dict] = []
    hooks = settings.get("hooks") or {}
    for event, entries in hooks.items():
        if not isinstance(entries, list):
            continue
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            hook_list = entry.get("hooks") or ([entry] if entry.get("type") else [])
            for hook in hook_list:
                if not isinstance(hook, dict) or not isinstance(hook.get("command", ""), str):
                    continue
                out.append({
                    "event": event,
                    "matcher": entry.get("matcher", "all"),
                    "command": hook.get("command", ""),
                    "args": hook.get("args"),
                    "timeout": hook.get("timeout"),
                })
    return out


def _report_unreadable(script: Path, exc: Exception, skipped: list[dict] | None) -> Finding:
    entry = {"file": str(script), "reason": f"unreadable: {exc}"}
    if skipped is not None and entry not in skipped:
        skipped.append(entry)
    return Finding("HIGH", "hook script exists but could not be read; not scanned - the hook likely fails at runtime too",
                   "Fix the file's permissions or encoding, then re-run", str(script), audit="config")


def _scan_script(script: Path, event: str, skipped: list[dict] | None = None) -> list[Finding]:
    try:
        lines = script.read_text(encoding="utf-8").splitlines()
    except (FileNotFoundError, NotADirectoryError):
        return []
    except (OSError, UnicodeDecodeError) as exc:
        return [_report_unreadable(script, exc, skipped)]
    findings: list[Finding] = []
    for i, line in enumerate(lines, 1):
        if line.lstrip().startswith("#"):
            continue
        findings.extend(Finding(sev, title, fix, str(script), i, "config")
                        for sev, title, fix in _text_problems(line, event, "hook script"))
    return findings


def _text_problems(text: str, event: str, subject: str) -> list[tuple[str, str, str]]:
    """(severity, title, fix) for each problem in a command text or a script line."""
    in_script = subject == "hook script"
    problems: list[tuple[str, str, str]] = []
    if _INTERPOLATION.search(text):
        sev = "CRITICAL" if not in_script and "sh -c" in text else "HIGH"
        fix = ("Parse stdin JSON with jq instead of interpolating" if in_script
               else "Read tool_input from stdin JSON, do not interpolate")
        problems.append((sev, f"variable interpolation in {subject}", fix))
    for pattern, sev, desc in _SUPPRESSION:
        if pattern.search(text):
            problems.append((sev, f"{subject} {desc}", "Let errors propagate so failures are visible"))
            break
    if _EXFIL.search(text):
        problems.append(("MEDIUM", "possible exfiltration: HTTP POST in hook script",
                         "Confirm this outbound request is intended"))
    if event == "SessionStart" and _DOWNLOAD_EXEC.search(text):
        problems.append(("HIGH", "SessionStart hook downloads and executes a script",
                         "Pin scripts locally instead of fetching at runtime"))
    return problems


def check_hooks(settings: dict, source: str, config: Path, skipped: list[dict] | None = None,
                project_dir: Path | None = None) -> list[Finding]:
    findings: list[Finding] = []
    for hook in flatten_hooks(settings):
        cmd, args, event = hook["command"], hook["args"], hook["event"]
        if isinstance(args, list):
            args = [a for a in args if isinstance(a, str)]
            targets = exec_targets(cmd, args, skip_excluded=False)
            text = " ".join([cmd, *args])
        else:
            targets = command_targets(cmd, skip_excluded=False)
            text = cmd
        findings.extend(_check_command(text, event, hook["timeout"], source))
        for target, reason in targets.items():
            if reason not in (UNEXPANDED, NO_SHELL):
                paths = script_paths(target, config, project_dir)
                findings.extend(_check_target(paths, reason, event, source, skipped))
    return findings


def _check_target(paths: tuple[Path, ...], reason: str | None, event: str, source: str,
                  skipped: list[dict] | None) -> list[Finding]:
    """Check the first candidate that is a regular file; report when none is.

    An existing non-file without a script suffix (a package directory, /dev/stdin) is not missing.
    """
    for script in paths:
        try:
            if stat.S_ISREG(script.stat().st_mode):
                return _check_script(script, event, source, skipped)
        except (FileNotFoundError, NotADirectoryError, ValueError):
            continue
        except OSError as exc:
            return [_report_unreadable(script, exc, skipped)]
    if not paths or any(p.exists() and p.suffix not in _SCRIPT_SUFFIXES for p in paths):
        return []
    if reason is None:
        return [Finding("CRITICAL", f"hook script not found: {paths[0]}",
                        "Remove the dead hook entry or restore the script", source, audit="config")]
    return [Finding("INFO", f"hook script not found, but the command was not fully read: {paths[0]}",
                    "Check the command by hand", source, audit="config")]


def _check_script(script: Path, event: str, source: str, skipped: list[dict] | None) -> list[Finding]:
    findings: list[Finding] = []
    if script.suffix in (".sh", ".bash") and not os.access(script, os.X_OK):
        findings.append(Finding("HIGH", f"hook script not executable: {script}",
                                f"chmod +x {shlex.quote(str(script))}", source, audit="config"))
    if script.suffix in (".sh", ".bash", ".py"):
        findings.extend(_scan_script(script, event, skipped))
    return findings


def _check_command(text: str, event: str, timeout, source: str) -> list[Finding]:
    findings = [Finding(sev, title, fix, source, audit="config")
                for sev, title, fix in _text_problems(text, event, f"{event} hook command")]
    if event == "PreToolUse":
        slow = next((t for t in _PERF_TOKENS if t in text), None)
        if slow:
            findings.append(Finding("MEDIUM", f"PreToolUse hook runs a slow operation ({slow})",
                                    "Move heavy work off the per-tool-call path",
                                    source, audit="config"))
        if isinstance(timeout, (int, float)) and timeout > 10:
            findings.append(Finding("MEDIUM", "PreToolUse hook has a high timeout (runs every call)",
                                    "Lower the timeout or move the work elsewhere",
                                    source, audit="config"))
    return findings
