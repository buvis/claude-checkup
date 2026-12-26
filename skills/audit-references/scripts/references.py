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
from dataclasses import dataclass, replace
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
_BARE_FOLDERS = ("scripts/", "references/", "reference/", "assets/")
_BARE_REASON = "the path may belong to another skill"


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
        self.skills_complete = True

    def report(self, path: Path, skills: bool = False) -> None:
        from findings import Finding

        if skills:
            self.skills_complete = False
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
                        self.report(folder, skills=True)
                        break
                    found.append(folder / entry.name)
        except (FileNotFoundError, NotADirectoryError):
            return []
        except OSError:
            self.report(folder, skills=True)
        return sorted(found)

    def is_folder(self, path: Path) -> bool:
        try:
            return stat.S_ISDIR(path.stat().st_mode)
        except FileNotFoundError:
            return False
        except OSError:
            self.report(path, skills=True)
            return False

    def read(self, path: Path, skills: bool = False) -> str | None:
        try:
            with path.open("rb") as handle:
                data = handle.read(MAX_FILE_BYTES + 1)
            if len(data) <= MAX_FILE_BYTES:
                return data.decode("utf-8")
        except (FileNotFoundError, NotADirectoryError):
            return None
        except (OSError, UnicodeDecodeError):
            pass
        self.report(path, skills)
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
            scan.report(child, skills=True)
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


def _section_lines(scan: _Scan, path: Path) -> list[tuple[int, str]]:
    """Numbered lines of the ## Dependencies section, outside fenced code."""
    section: list[tuple[int, str]] = []
    inside = fenced = False
    for number, line in enumerate((scan.read(path, skills=True) or "").split("\n"), 1):
        if line.lstrip().startswith("```"):
            fenced = not fenced
        elif not fenced and re.match(r"#{1,2}\s", line):
            inside = line.rstrip() == "## Dependencies"
        elif inside and not fenced:
            section.append((number, line))
    return section


def _items(section: list[tuple[int, str]]) -> list[tuple[int, list[str]]]:
    """Group section lines into list items (with continuation lines) and paragraphs."""
    items: list[tuple[int, list[str]]] = []
    current: list[str] | None = None
    for number, line in section:
        if re.match(r"\s*[-*]\s+", line):
            current = [line]
            items.append((number, current))
        elif line.strip():
            if current is None:
                current = [line]
                items.append((number, current))
            else:
                current.append(line)
        else:
            current = None
    return items


def _dependency_pointers(scan: _Scan, path: Path) -> list[Pointer]:
    pointers: list[Pointer] = []
    for start, item in _items(_section_lines(scan, path)):
        body = "\n".join(item)
        spans = _SPAN.findall(body)
        bare = {span for span in spans if span.startswith(_BARE_FOLDERS)}
        word = any(not span.startswith(_PATH_PREFIXES) and not re.search(r"\s", span) for span in spans)
        for target in _line_targets(body):
            reason = _BARE_REASON if word and target in bare else None
            pointers.append(Pointer("skill-dependency", str(path), start, target, reason, base=path.parent))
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


BUILTIN_SKILLS = frozenset(
    "init review security-review code-review simplify update-config keybindings-help loop schedule "
    "claude-api dataviz fewer-permission-prompts run".split()
)
_UNCHECKABLE = "$*?[{%<"
_SEVERITY = {"hook-script": "HIGH", "mcp-matcher": "MEDIUM", "skill-permission": "LOW",
             "enabled-plugin": "MEDIUM", "skill-dependency": "MEDIUM"}
_DANGLING_FIX = {
    "hook-script": "no file at the resolved path",
    "mcp-matcher": "no configured MCP server matches",
    "skill-permission": "the name may be a built-in skill newer than this plugin's list",
    "enabled-plugin": "not a key in the plugin manifest",
    "skill-dependency": "no file at the resolved path",
}


@dataclass(frozen=True)
class Env:
    config: Path
    project_dir: Path
    mcp_names: frozenset[str]
    mcp_complete: bool
    plugins: dict[str, tuple[Path, ...]] | None
    skills: frozenset[str]
    skills_complete: bool


def _expand_path(pointer: Pointer, env: Env) -> tuple[Path | None, str | None]:
    """Expand variables in a pointer target; (path, None) or (None, unverified reason)."""
    target = pointer.target
    if "${CLAUDE_SKILL_DIR}" in target:
        if pointer.base is None:
            return None, "no skill folder to expand ${CLAUDE_SKILL_DIR}"
        target = target.replace("${CLAUDE_SKILL_DIR}", str(pointer.base))
    home = os.path.expanduser("~")
    target = target.replace("${HOME}", home).replace("$HOME", home)
    for name, value in (("CLAUDE_CONFIG_DIR", env.config), ("CLAUDE_PROJECT_DIR", env.project_dir)):
        target = target.replace(f"${{{name}}}", str(value)).replace(f"${name}", str(value))
    if target.startswith("~/"):
        target = home + target[1:]
    if target.startswith("~"):
        return None, "another user's home cannot be checked"
    claude = posixpath.join(home, ".claude")
    if target == claude:
        target = str(env.config)
    elif target.startswith(claude + "/"):
        target = str(env.config / target[len(claude) + 1:])
    if any(char in target for char in _UNCHECKABLE):
        return None, "the path holds a variable, a pattern or an escape"
    path = Path(target)
    if not path.is_absolute():
        if pointer.kind == "skill-dependency" and pointer.base is not None:
            path = pointer.base / path
        else:
            return None, "a relative path cannot be checked"
    return path, None


def _resolve_path(pointer: Pointer, env: Env) -> tuple[str, str]:
    if pointer.kind == "hook-script" and pointer.unverified:
        return "unverified", pointer.unverified
    path, reason = _expand_path(pointer, env)
    if reason:
        return "unverified", reason
    try:
        os.stat(path)
    except (FileNotFoundError, NotADirectoryError):
        if pointer.unverified:
            return "unverified", pointer.unverified
        return "dangling", _DANGLING_FIX[pointer.kind]
    except (OSError, ValueError):
        return "unverified", "the path cannot be checked"
    return "ok", ""


def _resolve_mcp(pointer: Pointer, env: Env) -> tuple[str, str]:
    if pointer.unverified:
        return "unverified", pointer.unverified
    if pointer.prefix:
        found = any(name.startswith(pointer.target) for name in env.mcp_names)
    else:
        found = pointer.target in env.mcp_names
    if found:
        return "ok", ""
    if not env.mcp_complete:
        return "unverified", "the MCP server inventory is incomplete"
    if pointer.target.startswith("claude_ai_") or pointer.target in ("ide", "claude-in-chrome"):
        return "unverified", "built-in MCP server namespace"
    return "dangling", _DANGLING_FIX["mcp-matcher"]


def _plugin_names(env: Env) -> set[str]:
    return {key.partition("@")[0] for key in (env.plugins or {})}


def _declares_paths(env: Env, plugin: str) -> bool:
    """True when the plugin's plugin.json declares skills/commands paths, or cannot be read."""
    for key, roots in (env.plugins or {}).items():
        if key.partition("@")[0] != plugin:
            continue
        for root in roots:
            try:
                data = json.loads((root / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
            except FileNotFoundError:
                continue
            except (OSError, ValueError, RecursionError):
                return True
            if isinstance(data, dict) and ("skills" in data or "commands" in data):
                return True
    return False


def _resolve_skill(pointer: Pointer, env: Env) -> tuple[str, str]:
    name = pointer.target.split(" ", 1)[0]
    star = name.endswith(":*")
    if star:
        name = name[:-2]
    if name in env.skills or (star and name in _plugin_names(env)):
        return "ok", ""
    if "*" in name:
        return "unverified", "the name is a pattern, not a skill"
    if name in BUILTIN_SKILLS:
        return "unverified", "the name is a built-in skill"
    if not env.skills_complete:
        return "unverified", "the skill inventory is incomplete"
    if env.plugins is None:
        return "unverified", "the plugin manifest is missing or invalid"
    if ":" in name:
        namespace = name.split(":", 1)[0]
        if namespace in _plugin_names(env) and _declares_paths(env, namespace):
            return "unverified", "the plugin declares custom skill or command paths"
    elif any(_declares_paths(env, plugin) for plugin in _plugin_names(env)):
        return "unverified", "a plugin declares custom skill or command paths"
    return "dangling", _DANGLING_FIX["skill-permission"]


def _resolve_plugin(pointer: Pointer, env: Env) -> tuple[str, str]:
    if env.plugins is None:
        return "unverified", "the plugin manifest is missing or invalid"
    if pointer.target in env.plugins:
        return "ok", ""
    return "dangling", _DANGLING_FIX["enabled-plugin"]


def resolve(pointer: Pointer, env: Env) -> tuple[str, str]:
    """("ok" | "dangling" | "unverified", reason) for one pointer against the inventories."""
    if pointer.kind in ("hook-script", "skill-dependency"):
        return _resolve_path(pointer, env)
    if pointer.kind == "mcp-matcher":
        return _resolve_mcp(pointer, env)
    if pointer.kind == "skill-permission":
        return _resolve_skill(pointer, env)
    return _resolve_plugin(pointer, env)


def _normalize(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "_", name)


def _read_manifest(scan: _Scan, config: Path) -> dict[str, tuple[Path, ...]] | None:
    """{plugin key: install roots}; None when missing (silent) or invalid (one finding)."""
    path = config / "plugins" / "installed_plugins.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError, ValueError, RecursionError):
        scan.report(path)
        return None
    if not isinstance(data, dict) or not isinstance(data.get("plugins"), dict):
        scan.report(path)
        return None
    roots: dict[str, tuple[Path, ...]] = {}
    for key, records in data["plugins"].items():
        if isinstance(records, dict):
            entries = [records]
        elif isinstance(records, list) and records and all(isinstance(r, dict) for r in records):
            entries = records
        else:
            scan.report(path)
            return None
        found: list[Path] = []
        for entry in entries:
            install = entry.get("installPath")
            if isinstance(install, str) and install:
                found.append(Path(install))
            elif isinstance(entry.get("version"), str):
                name, _, market = key.partition("@")
                found.append(config / "plugins" / "cache" / market / name / entry["version"])
            else:
                scan.report(path)
                return None
        roots[key] = tuple(found)
    return roots


def _root_ok(scan: _Scan, root: Path) -> bool:
    try:
        if stat.S_ISDIR(root.stat().st_mode):
            return True
    except OSError:
        pass
    scan.report(root)
    scan.skills_complete = False
    return False


def _plugin_servers(scan: _Scan, root: Path, plugin: str) -> tuple[set[str], bool]:
    """Normalized plugin server names from a plugin root, and whether the read was complete."""
    names: set[str] = set()
    complete = True
    for path, wrapped in ((root / ".mcp.json", True), (root / ".claude-plugin" / "plugin.json", False)):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (FileNotFoundError, NotADirectoryError):
            continue
        except (OSError, UnicodeDecodeError, ValueError, RecursionError):
            scan.report(path)
            complete = False
            continue
        if not isinstance(data, dict):
            scan.report(path)
            complete = False
            continue
        servers = data.get("mcpServers", data) if wrapped else data.get("mcpServers")
        if servers is None:
            continue
        if not isinstance(servers, dict):
            complete = False
            continue
        for name, server in servers.items():
            if not isinstance(server, dict):
                complete = False
                continue
            names.add(_normalize(f"plugin_{plugin}_{name}"))
    return names, complete


def _relabel(scan: _Scan) -> None:
    """Drop findings iter_mcp_sources duplicated and give every finding this audit's label."""
    seen: set[tuple[str, str | None]] = set()
    kept: list[Finding] = []
    for finding in scan.problems:
        key = (finding.title, finding.file)
        if key in seen:
            continue
        seen.add(key)
        kept.append(finding if finding.audit == "references" else replace(finding, audit="references"))
    scan.problems[:] = kept


def _mcp_names(scan: _Scan, config: Path, project_dir: Path,
               plugins: dict[str, tuple[Path, ...]] | None) -> tuple[set[str], bool]:
    from checks_security import iter_mcp_sources

    names: set[str] = set()
    complete = True
    before = {(finding.title, finding.file) for finding in scan.problems}
    try:
        for label, servers in iter_mcp_sources(config, project_dir, scan.problems):
            if not label.startswith("plugin:"):
                names.update(_normalize(name) for name in servers)
    except OSError:
        scan.report(config / "plugins" / "cache")
    if any((finding.title, finding.file) not in before for finding in scan.problems):
        complete = False
    for key, roots in (plugins or {}).items():
        plugin = key.partition("@")[0]
        for root in roots:
            found, ok = _plugin_servers(scan, root, plugin)
            names.update(found)
            complete = complete and ok
    _relabel(scan)
    return names, complete


def _skill_names(scan: _Scan, config: Path, project_dir: Path,
                 plugins: dict[str, tuple[Path, ...]] | None) -> set[str]:
    from frontmatter import fields

    names: set[str] = set()

    def local(kind: str, path: Path) -> None:
        if kind == "command":
            names.add(path.stem)
            if path.parent.parent.name == "commands":
                names.add(f"{path.parent.name}:{path.stem}")
        else:
            names.add(path.parent.name)
            name = fields(scan.read(path, skills=True) or "").get("name")
            if name:
                names.add(name)

    for root, synced in ((config, True), (project_dir / ".claude", False)):
        for kind, path in _markdown_files(scan, root, synced):
            local(kind, path)
    for key, roots in (plugins or {}).items():
        plugin = key.partition("@")[0]
        names.add(f"{plugin}:*")
        for root in roots:
            for kind, path in _markdown_files(scan, root, False):
                name = path.parent.name if kind == "skill" else path.stem
                names.add(name)
                names.add(f"{plugin}:{name}")
    return names


def _inventory(scan: _Scan, config: Path, project_dir: Path) -> Env:
    plugins = _read_manifest(scan, config)
    names, mcp_ok = _mcp_names(scan, config, project_dir, plugins)
    checked = [_root_ok(scan, root) for roots in (plugins or {}).values() for root in roots]
    skills = _skill_names(scan, config, project_dir, plugins)
    return Env(config, project_dir, frozenset(names), plugins is not None and mcp_ok and all(checked),
               plugins, frozenset(skills), scan.skills_complete)


def _dedup(pointers: list[Pointer]) -> list[Pointer]:
    seen: set[Pointer] = set()
    unique: list[Pointer] = []
    for pointer in pointers:
        if pointer not in seen:
            seen.add(pointer)
            unique.append(pointer)
    return unique


def _pointer_finding(pointer: Pointer, status: str, reason: str) -> Finding:
    from findings import Finding

    state = "dangling" if status == "dangling" else "could not verify"
    severity = _SEVERITY[pointer.kind] if status == "dangling" else "INFO"
    return Finding(severity, f"{state} {pointer.kind}: {pointer.target}",
                   reason, pointer.source, pointer.line, audit="references")


def run(config: Path, project_dir: Path) -> dict:
    from findings import SEVERITIES, to_dict

    problems: list[Finding] = []
    scan = _Scan(problems)
    pointers = _dedup(_extract(scan, config, project_dir))
    env = _inventory(scan, config, project_dir)
    findings = list(problems)
    for kind in KINDS:
        for pointer in pointers:
            if pointer.kind != kind:
                continue
            status, reason = resolve(pointer, env)
            if status != "ok":
                findings.append(_pointer_finding(pointer, status, reason))
    summary = {sev: sum(1 for f in findings if f.severity == sev) for sev in SEVERITIES}
    return {
        "audit": "references",
        "header": HEADER,
        "scanned": {"config_dir": str(config), "project_dir": str(project_dir), "pointers": len(pointers)},
        "findings": [to_dict(f) for f in findings],
        "summary": summary,
    }


def main() -> int:
    import argparse

    from claude_paths import config_dir

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config-dir", type=Path, default=config_dir(),
                        help="Claude config dir (default: $CLAUDE_CONFIG_DIR or ~/.claude)")
    parser.add_argument("--project-dir", type=Path, default=Path.cwd(),
                        help="repo whose .claude/ holds project settings (default: cwd)")
    args = parser.parse_args()
    json.dump(run(args.config_dir, args.project_dir), sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
