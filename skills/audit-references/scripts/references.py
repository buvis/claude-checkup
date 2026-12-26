#!/usr/bin/env python3
"""Find pointers in the Claude config surface: hooks, permissions, plugins, skill dependencies."""

from __future__ import annotations

import json
import os
import posixpath
import re
import shlex
import stat
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

# Bootstrap the shared lib and the audit-config modules onto sys.path before they
# are imported (inside the functions below). Fail loud if either is missing.
_SKILLS = Path(__file__).resolve().parents[2]
for _entry in (_SKILLS.parent / "lib", _SKILLS / "audit-config" / "scripts"):
    if not _entry.is_dir():
        sys.exit(f"claude-checkup: shared modules not found at {_entry}")
    if str(_entry) not in sys.path:
        sys.path.insert(0, str(_entry))

if TYPE_CHECKING:
    from findings import Finding

KINDS = ("hook-script", "mcp-matcher", "skill-permission", "enabled-plugin", "skill-dependency")
HEADER = "Config surface only. dev/local citations and project-memory claims are not checked here: see home PRD 00081."
MAX_ENTRIES = 20000
MAX_FILE_BYTES = 5 * 1024 * 1024

_UNRECOGNIZED = "compound command or unrecognized launcher"
_UNEXPANDED = "single-quoted variable is not expanded"
_PATTERN = "matcher is a pattern, not a server name"

_SHELL_SYNTAX = frozenset(";&|<>()`\n\\")
_INTERPRETERS = frozenset(("python", "python3", "node", "bun", "bash", "sh", "zsh"))
_SCRIPT_SUFFIXES = (".sh", ".bash", ".py", ".mjs", ".js", ".cjs", ".ts")
_ASSIGNMENT = re.compile(r"[A-Za-z_]\w*=")
_QUOTED = re.compile(r""""[^"]*"|'([^']*)'""")
_PART_BREAK = re.compile(r"""[\s="']+""")
_SCRIPT_BREAK = re.compile(r"""[\s="';&|<>()`]+""")
_NAMESPACE = re.compile(r"mcp__((?:[A-Za-z0-9-]|_(?!_))+)(__\.\*|__[A-Za-z0-9_-]+)?")
_SKILL_RULE = re.compile(r"Skill\((.+)\)")
_SPAN = re.compile(r"`([^`]+)`")
_LINK = re.compile(r"""\[[^\]]*\]\(([^)\s]+)(?:\s+"[^"]*")?\)""")
_URL = re.compile(r"[A-Za-z][\w+.-]+:|//")
_PATH_PREFIXES = ("~/", "/", "$", "./", "../", "scripts/", "references/", "reference/", "assets/")


@dataclass(frozen=True)
class Pointer:
    kind: str
    source: str
    line: int | None
    target: str  # a single extracted name or path, never a raw command or segment
    unverified: str | None = None  # reason decided at extraction
    base: Path | None = None  # skill folder, for skill-dependency
    prefix: bool = False  # mcp-matcher only: target came from a bare `mcp__<ns>` part


class _Scan:
    """One run's shared read budget, completeness flag and input findings."""

    def __init__(self, problems: list[Finding]) -> None:
        self.problems = problems
        self.entries = 0
        self.complete = True

    def report(self, path: Path) -> None:
        from findings import Finding

        self.complete = False
        finding = Finding("HIGH", "audit input unparseable; results incomplete",
                          "Repair or reduce the input, then re-run the audit", str(path), audit="references")
        if finding not in self.problems:
            self.problems.append(finding)

    def list_folder(self, folder: Path) -> list[Path]:
        if self.entries > MAX_ENTRIES:
            return []
        found: list[Path] = []
        try:
            with os.scandir(folder) as entries:
                for entry in entries:
                    self.entries += 1
                    if self.entries > MAX_ENTRIES:
                        self.report(folder)
                        break
                    found.append(folder / entry.name)
        except (FileNotFoundError, NotADirectoryError):
            return []
        except OSError:
            self.report(folder)
        return sorted(found)

    def is_folder(self, path: Path) -> bool:
        try:
            return stat.S_ISDIR(path.stat().st_mode)
        except FileNotFoundError:
            return False
        except OSError:
            self.report(path)
            return False

    def read(self, path: Path) -> str | None:
        try:
            with path.open("rb") as handle:
                data = handle.read(MAX_FILE_BYTES + 1)
            if len(data) <= MAX_FILE_BYTES:
                return data.decode("utf-8")
        except (FileNotFoundError, NotADirectoryError):
            return None
        except (OSError, UnicodeDecodeError):
            pass
        self.report(path)
        return None


def _markdown_files(scan: _Scan, root: Path, synced: bool) -> Iterator[tuple[str, Path]]:
    """Yield ("skill" | "command", path) from the fixed-depth locations under root.

    A yielded skill path may not exist: reading it settles that.
    """
    skills = root / "skills"
    for folder in scan.list_folder(skills):
        yield "skill", folder / "SKILL.md"
    if synced:
        for account in scan.list_folder(skills / "synced"):
            for folder in scan.list_folder(account):
                yield "skill", folder / "SKILL.md"
    for child in scan.list_folder(root / "commands"):
        if scan.is_folder(child):
            yield from _namespaced_commands(scan, child)
        elif child.suffix == ".md":
            yield "command", child


def _namespaced_commands(scan: _Scan, namespace: Path) -> Iterator[tuple[str, Path]]:
    for child in scan.list_folder(namespace):
        if scan.is_folder(child):
            scan.report(child)
        elif child.suffix == ".md":
            yield "command", child


def _is_excluded(raw: str, dependency: bool = False) -> bool:
    home = os.path.expanduser("~")
    for part in filter(None, _PART_BREAK.split(raw)):
        expanded = re.sub(r"^(\$HOME(?!\w)|\$\{HOME\})", lambda _: home, os.path.expanduser(part))
        path = posixpath.normpath(expanded)
        names = path.split("/")
        if ("dev", "local") in zip(names, names[1:]):
            return True
        if any(a == "projects" and b == "memory" for a, b in zip(names, names[2:])):
            return True
        if names[-1] == "MEMORY.md":
            return True
        if dependency and not path.startswith("/") and names[0] == "memory":
            return True
    return False


def _split_command(command: str) -> tuple[list[str], bool]:
    """Return (words, plain); only a plain command's words can be checked."""
    try:
        words = shlex.split(command)
    except ValueError:
        return command.split(), False
    return words, not _SHELL_SYNTAX.intersection(command)


def _skip_assignments(words: list[str], start: int) -> int:
    while start < len(words) and _ASSIGNMENT.match(words[start]):
        start += 1
    return start


def _launch_targets(command: str, words: list[str]) -> list[tuple[str, str, str | None]]:
    """Return (raw word, target, unverified reason) for the program a plain command launches."""
    start = _skip_assignments(words, 0)
    if words[start:start + 1] == ["env"]:
        start = _skip_assignments(words, start + 1)
    head = words[start:start + 2]
    if not head:
        return []
    literal = [span for span in _QUOTED.findall(command) if "$" in span]

    def path_target(word: str) -> tuple[str, str, str | None]:
        return word, word, _UNEXPANDED if any(span in word for span in literal) else None

    found = [path_target(head[0])] if "/" in head[0] else []
    program = posixpath.basename(head[0])
    if program in _INTERPRETERS and len(head) > 1:
        if head[1].startswith("-"):
            found.append((head[0], program, _UNRECOGNIZED))
        elif "/" in head[1]:
            found.append(path_target(head[1]))
    return found


def _command_targets(command: str) -> dict[str, str | None]:
    """Map each script target in a hook command to its unverified reason."""
    words, plain = _split_command(command)
    launched = _launch_targets(command, words) if plain else []
    targets = {target: reason for raw, target, reason in launched if not _is_excluded(raw)}
    launch_words = {target for _, target, _ in launched}
    for word in words:
        if word in launch_words or _is_excluded(word):
            continue
        for part in _SCRIPT_BREAK.split(word):
            if part.endswith(_SCRIPT_SUFFIXES) and not _is_excluded(part):
                targets.setdefault(part, _UNRECOGNIZED)
    return targets


class _Settings:
    """Pointers of one parsed settings file."""

    def __init__(self, scan: _Scan, path: Path, text: str) -> None:
        self.scan = scan
        self.path = path
        self.text = text
        self.cursors: dict[tuple[str, str], int] = {}
        self.pointers: list[Pointer] = []

    def typed(self, value: object, kind: type) -> bool:
        if isinstance(value, kind):
            return True
        self.scan.report(self.path)
        return False

    def line_of(self, owner: str, value: str) -> int | None:
        quoted = json.dumps(value, ensure_ascii=False)
        start = self.cursors.get((owner, quoted))
        if start is None:
            key = re.search(rf'"{owner}"\s*:', self.text)
            start = key.end() if key else 0
        found = self.text.find(quoted, start)
        if found < 0:
            return None
        self.cursors[(owner, quoted)] = found + len(quoted)
        return self.text.count("\n", 0, found) + 1

    def add(self, kind: str, line: int | None, target: str, unverified: str | None = None,
            prefix: bool = False) -> None:
        self.pointers.append(Pointer(kind, str(self.path), line, target, unverified, prefix=prefix))

    def walk_hooks(self, hooks: object) -> None:
        if not self.typed(hooks, dict):
            return
        for groups in hooks.values():
            if not self.typed(groups, list):
                continue
            for group in groups:
                if self.typed(group, dict):
                    self.walk_group(group)

    def walk_group(self, group: dict) -> None:
        matcher = group.get("matcher", "")
        if self.typed(matcher, str):
            self.add_matcher(matcher)
        entries = group.get("hooks", [])
        if not self.typed(entries, list):
            return
        for entry in entries:
            if not self.typed(entry, dict):
                continue
            command = entry.get("command", "")
            if not self.typed(command, str):
                continue
            line = self.line_of("hooks", command)
            for target, reason in _command_targets(command).items():
                self.add("hook-script", line, target, reason)

    def add_matcher(self, matcher: str) -> None:
        line = self.line_of("hooks", matcher)
        for part in matcher.split("|"):
            if "mcp__" not in part or part == "mcp__.*" or _is_excluded(part):
                continue
            named = _NAMESPACE.fullmatch(part)
            if named:
                self.add("mcp-matcher", line, named[1], prefix=named[2] is None)
            else:
                self.add("mcp-matcher", line, part, _PATTERN)

    def walk_permissions(self, permissions: object) -> None:
        if not self.typed(permissions, dict):
            return
        for decision in ("allow", "deny", "ask"):
            rules = permissions.get(decision, [])
            if not self.typed(rules, list):
                continue
            for rule in rules:
                if not self.typed(rule, str):
                    continue
                line = self.line_of("permissions", rule)
                skill = _SKILL_RULE.fullmatch(rule)
                if skill and skill[1] != "*" and not _is_excluded(skill[1]):
                    self.add("skill-permission", line, skill[1])

    def walk_plugins(self, plugins: object) -> None:
        if not self.typed(plugins, dict):
            return
        for name, enabled in plugins.items():
            if enabled is True and not _is_excluded(name):
                self.add("enabled-plugin", self.line_of("enabledPlugins", name), name)


def _settings_pointers(scan: _Scan, path: Path) -> list[Pointer]:
    text = scan.read(path)
    if text is None:
        return []
    try:
        data = json.loads(text)
    except (ValueError, RecursionError):
        data = None
    if not isinstance(data, dict):
        scan.report(path)
        return []
    settings = _Settings(scan, path, text)
    walkers = (("hooks", settings.walk_hooks), ("permissions", settings.walk_permissions),
               ("enabledPlugins", settings.walk_plugins))
    for key, walk in walkers:
        if key in data:
            walk(data[key])
    return settings.pointers


def _line_targets(line: str) -> list[str]:
    spans = [
        span for span in _SPAN.findall(line)
        if span.startswith(_PATH_PREFIXES) and not re.search(r"\s", span)
        and (not span.startswith("/") or span.count("/") > 1)
    ]
    links = [link.split("#")[0] for link in _LINK.findall(line) if not _URL.match(link)]
    return [target for target in dict.fromkeys(spans + links) if target and not _is_excluded(target, True)]


def _dependency_pointers(scan: _Scan, path: Path) -> list[Pointer]:
    pointers: list[Pointer] = []
    inside = fenced = False
    for number, line in enumerate((scan.read(path) or "").split("\n"), 1):
        if line.lstrip().startswith("```"):
            fenced = not fenced
        elif not fenced and re.match(r"#{1,2}\s", line):
            inside = line.rstrip() == "## Dependencies"
        elif inside and not fenced:
            pointers.extend(Pointer("skill-dependency", str(path), number, target, base=path.parent)
                            for target in _line_targets(line))
    return pointers


def _extract(scan: _Scan, config: Path, project_dir: Path) -> list[Pointer]:
    from checks_security import settings_files

    pointers: list[Pointer] = []
    for _, path in settings_files(config, project_dir):
        pointers.extend(_settings_pointers(scan, path))
    for root, synced in ((config, True), (project_dir / ".claude", False)):
        for kind, path in _markdown_files(scan, root, synced):
            if kind == "skill":
                pointers.extend(_dependency_pointers(scan, path))
    return pointers


def extract_pointers(config: Path, project_dir: Path, problems: list[Finding]) -> list[Pointer]:
    """Every pointer of the config surface; unreadable or malformed inputs go to problems."""
    return _extract(_Scan(problems), config, project_dir)
