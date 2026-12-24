"""Permission-grant risk classification and unused-grant detection.

Merges the risk tables from the old audit-permissions skill with scan.py's
pattern matching into one deterministic classifier. Unused-grant detection is
telemetry-gated: with no usage data, it reports "cannot determine" rather than
recommending removal (the dangerous false positive in a cleanup tool).
"""

from __future__ import annotations

import fnmatch
import re
from pathlib import Path

from claude_paths import any_usage_telemetry, iter_jsonl
from findings import Finding

SENSITIVE_PATHS = ("~/.ssh", "~/.aws", "~/.gnupg", "/etc")
DESTRUCTIVE_BASH = frozenset({"docker", "kubectl", "git", "rm", "dd", "shred"})
_BARE_GRADED = frozenset({"Bash", "Write", "Edit", "Read", "WebFetch"})
_UNRESTRICTED = re.compile(r"^(Bash|Write|Edit|Read)\(\*{1,2}(:\*)?\)$")
_ROOT_WILDCARD = re.compile(r"^[A-Za-z_]+\(/\*\)$")
_MCP_WILDCARD = re.compile(r"^mcp__[^_]+__\*$|^mcp__\*")
_BOUNDED_BASH = re.compile(r"^Bash\([^*]+:\*\)$|^Bash\([^*]+ \*\)$")
_BROAD_READ = re.compile(r"^Read\((~|\.).*\*\*\)$")
_NARROW = re.compile(r"^(Grep|Glob|WebSearch)(\(\*?\))?$")
_SCOPED_WRITE = re.compile(
    r"^(?:Write|Edit)\((?:\./|~/)"   # relative or home anchor
    r"[\w-]+"                        # first segment is a literal directory name
    r"(?:/\*\*)?"                    # optional one-time gap: ~/git/**/...
    r"(?:/[\w-]+)+"                  # at least one more literal directory name
    r"/\*\*\)\Z"                     # grants a directory tree, never a single file
)


def split_permission(entry: str) -> tuple[str, str | None]:
    """`Bash(npm:*)` -> ("Bash", "npm:*"); `WebSearch` -> ("WebSearch", None)."""
    match = re.match(r"^([A-Za-z_]+)\((.*)\)$", entry)
    if match:
        return match.group(1), match.group(2)
    return entry, None


def _bash_tool(entry: str) -> str:
    """`Bash(git push:*)` -> "git"; the leading command word of a Bash grant."""
    _tool, pattern = split_permission(entry)
    return re.split(r"[ :]", (pattern or "").strip())[0]


def _is_broad_write(entry: str) -> bool:
    """A Write/Edit grant whose wildcard sits <=1 segment under a broad anchor.

    HIGH: Edit(./**), Write(~/git/**), Edit(/tmp/**) -- write a whole broad tree.
    Not broad: Write(./docs/dev/project-management/**), Write(~/git/**/docs/dev/project-management/**) -- scoped to a
    named subdirectory, so they fall through to LOW like the old skill judged.
    """
    if not (entry.startswith("Write(") or entry.startswith("Edit(")):
        return False
    _tool, pattern = split_permission(entry)
    if not pattern or "*" not in pattern:
        return False
    # Count specific (non-wildcard) path segments anywhere in the pattern. A grant
    # confined to a named subdir (./docs/dev/project-management/**, ~/git/**/docs/dev/project-management/**) has >=2;
    # a whole-tree grant (./**, ~/git/**, /tmp/**) has <=1.
    segments = [s for s in pattern.split("/") if s not in ("", "~", ".", "..") and "*" not in s]
    return len(segments) <= 1


def _grants_sensitive_path(entry: str) -> bool:
    """True when a sensitive dir appears at a path boundary anywhere in `entry`.

    Boundary means the dir is followed by `/`, `)`, or end-of-string, so
    `~/.sshconfig-backup` does not match `~/.ssh`, while `~/.ssh/id_rsa` and a
    Bash grant embedding the path (`Bash(cat ~/.ssh/id_rsa:*)`) do.
    """
    for sp in SENSITIVE_PATHS:
        idx = entry.find(sp)
        while idx != -1:
            after = entry[idx + len(sp):]
            if after == "" or after[0] in "/)":
                return True
            idx = entry.find(sp, idx + 1)
    return False


def classify_permission(entry: str) -> tuple[str, str, str]:
    """Return (severity, reason, fix) for one allow-list entry."""
    if entry in _BARE_GRADED:
        return classify_permission(f"{entry}(*)")
    if _grants_sensitive_path(entry):
        return ("HIGH", f"grants access to a sensitive path: {entry}",
                "Remove the sensitive path unless strictly required")
    if _UNRESTRICTED.match(entry):
        return ("CRITICAL", f"{entry} grants unrestricted access",
                "Restrict to specific commands or paths")
    if _ROOT_WILDCARD.match(entry):
        return ("HIGH", f"{entry} uses a wildcard root path",
                "Restrict to specific directories")
    if entry.startswith("Bash(sudo"):
        return ("HIGH", f"{entry} permits privileged commands",
                "Avoid blanket sudo grants")
    if entry.startswith("Bash(") and _bash_tool(entry) in DESTRUCTIVE_BASH:
        return ("HIGH", f"{entry} grants all args to a destructive tool",
                "Scope to specific subcommands")
    if _is_broad_write(entry) or _MCP_WILDCARD.match(entry):
        return ("HIGH", f"{entry} is a broad write/tool wildcard",
                "Scope to specific paths or tools")
    if _BROAD_READ.match(entry) or _BOUNDED_BASH.match(entry) or entry.startswith("WebFetch("):
        return ("MEDIUM", f"{entry} is broad but bounded",
                "Tighten the scope if this grant is not exercised")
    if _NARROW.match(entry):
        return ("LOW", f"{entry} is narrow and read/search-only", "")
    if _SCOPED_WRITE.match(entry):
        return ("LOW", f"{entry} is a scoped write", "")
    return ("INFO", f"unrecognized grant shape: {entry} - classifier cannot grade it",
            "Review manually; report the shape upstream if legitimate")


def _find_line(raw_text: str, entry: str) -> int | None:
    lines = raw_text.splitlines()
    # start at the allow list: a hook matcher above it can quote the same name
    start = next((i for i, line in enumerate(lines, 1) if '"allow":' in line), 1)
    for i, line in enumerate(lines[start - 1:], start):
        if f'"{entry}"' in line:
            return i
    return None


def check_permissions(settings: dict, source: str, raw_text: str) -> list[Finding]:
    perms = settings.get("permissions", {})
    allow = perms.get("allow", []) or []
    deny = perms.get("deny", []) or []
    findings: list[Finding] = []

    for entry in allow:
        severity, reason, fix = classify_permission(entry)
        if severity == "LOW":
            continue  # narrow grants are not worth reporting individually
        findings.append(
            Finding(severity=severity, title=reason, fix=fix, file=source,
                    line=_find_line(raw_text, entry), audit="config")
        )

    for entry in allow:
        for denied in deny:
            if fnmatch.fnmatch(entry, denied):
                findings.append(Finding(
                    severity="CRITICAL",
                    title=f"allow entry {entry} is also denied ({denied}); deny should win",
                    fix="Remove the conflicting allow entry",
                    file=source, line=_find_line(raw_text, entry), audit="config"))

    if allow and not deny:
        findings.append(Finding(
            severity="MEDIUM",
            title="allow list present but no deny list defined",
            fix="Add a deny list for secrets/.env/credentials/SSH keys",
            file=source, audit="config"))
    return findings


def check_unused_permissions(allow: list[str], config: Path) -> list[Finding]:
    """Flag grants with no usage in telemetry; downgrade to INFO when no telemetry."""
    if not allow:
        return []
    if not any_usage_telemetry(config):
        return [Finding(
            severity="INFO",
            title=f"{len(allow)} permission grants present; usage telemetry absent, "
                  "cannot determine which are unused",
            fix="No action -- do not remove grants based on missing usage data",
            audit="config")]

    used_tools = _observed_tools(config)
    findings: list[Finding] = []
    for entry in allow:
        tool, _pattern = split_permission(entry)
        if tool not in used_tools:
            findings.append(Finding(
                severity="LOW",
                title=f"permission {entry} has no usage in tracked history",
                fix="Consider removing if intentionally unused",
                audit="config"))
    return findings


def _observed_tools(config: Path) -> set[str]:
    tools: set[str] = set()
    obs_dir = config / "instincts" / "projects"
    if obs_dir.is_dir():
        for jsonl in obs_dir.glob("*/observations.jsonl"):
            for row in iter_jsonl(jsonl):
                if row.get("tool"):
                    tools.add(str(row["tool"]))
    return tools
