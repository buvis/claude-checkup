#!/usr/bin/env python3
"""Find pointers in the Claude config surface: hooks, permissions, plugins, skill dependencies."""

from __future__ import annotations

import json
import os
import posixpath
import re
import stat
import sys
from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TYPE_CHECKING

# Bootstrap the shared lib and the audit-config modules onto sys.path before they
# are imported (below and inside the functions). Fail loud if either is missing.
_SKILLS = Path(__file__).resolve().parents[2]
for _entry in (_SKILLS.parent / "lib", _SKILLS / "audit-config" / "scripts"):
    if not _entry.is_dir():
        sys.exit(f"claude-checkup: shared modules not found at {_entry}")
    if str(_entry) not in sys.path:
        sys.path.insert(0, str(_entry))

from hook_commands import command_targets, exec_targets, is_excluded, script_paths

if TYPE_CHECKING:
    from findings import Finding

KINDS = ("hook-script", "mcp-matcher", "skill-permission", "enabled-plugin", "skill-dependency")
HEADER = "Config surface only. Paths cited in rule text and claims in project memory are not checked here."
MAX_ENTRIES = 20000
MAX_FILE_BYTES = 5 * 1024 * 1024

_PATTERN = "matcher is a pattern, not a server name"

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


def _read_text(path: Path) -> str:
    """Text of a regular file; ValueError for another type, over MAX_FILE_BYTES or not UTF-8."""
    if not stat.S_ISREG(path.stat().st_mode):
        raise ValueError("not a regular file")  # opening a FIFO would block
    with path.open("rb") as handle:
        data = handle.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise ValueError("file too large")
    return data.decode("utf-8")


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
        return self._is_type(path, stat.S_ISDIR)

    def is_file(self, path: Path) -> bool:
        return self._is_type(path, stat.S_ISREG)

    def _is_type(self, path: Path, check: Callable[[int], bool]) -> bool:
        try:
            return check(path.stat().st_mode)
        except (FileNotFoundError, NotADirectoryError):
            return False
        except OSError:
            self.report(path, skills=True)
            return False

    def read(self, path: Path, skills: bool = False) -> str | None:
        try:
            return _read_text(path)
        except (FileNotFoundError, NotADirectoryError):
            return None
        except (OSError, ValueError):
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
        elif child.suffix == ".md" and scan.is_file(child):
            yield "command", child


def _namespaced_commands(scan: _Scan, namespace: Path) -> Iterator[tuple[str, Path]]:
    for child in scan.list_folder(namespace):
        if scan.is_folder(child):
            scan.report(child, skills=True)
        elif child.suffix == ".md" and scan.is_file(child):
            yield "command", child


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
            if self.typed(entry, dict):
                self.walk_entry(entry)

    def walk_entry(self, entry: dict) -> None:
        command = entry.get("command", "")
        if not self.typed(command, str):
            return
        args = entry.get("args")
        if "args" in entry and self.typed(args, list):
            targets = exec_targets(command, [arg for arg in args if self.typed(arg, str)])
        else:
            targets = command_targets(command)
        line = self.line_of("hooks", command)
        for target, reason in targets.items():
            self.add("hook-script", line, target, reason)

    def add_matcher(self, matcher: str) -> None:
        line = self.line_of("hooks", matcher)
        for part in matcher.split("|"):
            if "mcp__" not in part or part == "mcp__.*" or is_excluded(part):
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
                if skill and skill[1] != "*" and not is_excluded(skill[1]):
                    self.add("skill-permission", line, skill[1])

    def walk_plugins(self, plugins: object) -> None:
        if not self.typed(plugins, dict):
            return
        for name, enabled in plugins.items():
            if enabled is True and not is_excluded(name):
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


def _is_path_span(span: str) -> bool:
    """True for a path pointer; a lone `/word` is a command, not a path."""
    return span.startswith(_PATH_PREFIXES) and (not span.startswith("/") or span.count("/") > 1)


def _line_targets(line: str) -> list[str]:
    spans = [span for span in _SPAN.findall(line) if _is_path_span(span) and not re.search(r"\s", span)]
    links = [link.split("#")[0] for link in _LINK.findall(line) if not _URL.match(link)]
    return [target for target in dict.fromkeys(spans + links) if target and not is_excluded(target, True)]


def _section_lines(scan: _Scan, path: Path) -> list[tuple[int, str]]:
    """Numbered lines of the ## Dependencies section, outside fenced code."""
    section: list[tuple[int, str]] = []
    inside = False
    fence = ""  # the opening run of the fenced block we are in
    for number, line in enumerate((scan.read(path, skills=True) or "").split("\n"), 1):
        run = re.match(r"\s*(`{3,}|~{3,})", line)
        if run and not fence:
            fence = run[1]
        elif run and run[1].startswith(fence):
            fence = ""
        elif not fence and re.match(r"#{1,2}\s", line):
            inside = line.rstrip() == "## Dependencies"
        elif inside and not fence:
            section.append((number, line))
    return section


def _items(section: list[tuple[int, str]]) -> list[list[tuple[int, str]]]:
    """Group numbered section lines into list items (with continuation lines) and paragraphs."""
    items: list[list[tuple[int, str]]] = []
    current: list[tuple[int, str]] | None = None
    for number, line in section:
        if re.match(r"\s*([-*+]|\d+[.)])\s+", line):
            current = [(number, line)]
            items.append(current)
        elif line.strip():
            if current is None:
                current = [(number, line)]
                items.append(current)
            else:
                current.append((number, line))
        else:
            current = None
    return items


def _dependency_pointers(scan: _Scan, path: Path) -> list[Pointer]:
    pointers: list[Pointer] = []
    for item in _items(_section_lines(scan, path)):
        spans = _SPAN.findall("\n".join(line for _, line in item))
        bare = {span for span in spans if span.startswith(_BARE_FOLDERS)}
        word = any(not _is_path_span(span) and not re.search(r"\s", span) for span in spans)
        for number, line in item:
            for target in _line_targets(line):
                reason = _BARE_REASON if word and target in bare else None
                pointers.append(Pointer("skill-dependency", str(path), number, target, reason, base=path.parent))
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
_UNCHECKABLE = "$*?[{<"
_VARIABLE = re.compile(r"\$(?:\{(HOME|CLAUDE_CONFIG_DIR|CLAUDE_PROJECT_DIR)\}"
                       r"|(HOME|CLAUDE_CONFIG_DIR|CLAUDE_PROJECT_DIR)(?!\w))")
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
    values = {"HOME": home, "CLAUDE_CONFIG_DIR": str(env.config), "CLAUDE_PROJECT_DIR": str(env.project_dir)}
    target = _VARIABLE.sub(lambda found: values[found[1] or found[2]], target)
    if target.startswith("~/"):
        target = home + target[1:]
    if target.startswith("~"):
        return None, "another user's home cannot be checked"
    claude = posixpath.join(home, ".claude")
    own_dir = any(name in pointer.target for name in ("CLAUDE_CONFIG_DIR", "CLAUDE_PROJECT_DIR", "CLAUDE_SKILL_DIR"))
    if not own_dir and target == claude:
        target = str(env.config)
    elif not own_dir and target.startswith(claude + "/"):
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


def _resolve_hook(pointer: Pointer, env: Env) -> tuple[str, str]:
    if pointer.unverified:
        return "unverified", pointer.unverified
    paths = script_paths(pointer.target, env.config, env.project_dir)
    if not paths:
        return "unverified", _expand_path(pointer, env)[1] or "the path cannot be checked"
    for path in paths:
        try:
            os.stat(path)
        except (FileNotFoundError, NotADirectoryError):
            continue
        except (OSError, ValueError):
            return "unverified", "the path cannot be checked"
        return "ok", ""
    return "dangling", _DANGLING_FIX["hook-script"]


def _resolve_path(pointer: Pointer, env: Env) -> tuple[str, str]:
    if pointer.kind == "hook-script":
        return _resolve_hook(pointer, env)
    path, reason = _expand_path(pointer, env)
    if reason:
        return "unverified", reason
    try:
        os.stat(path)
    except (FileNotFoundError, NotADirectoryError):
        if pointer.unverified:
            return "unverified", pointer.unverified
        if pointer.kind == "skill-dependency" and "%" in pointer.target:
            return "unverified", "the path may hold an escape"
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
                data = json.loads(_read_text(root / ".claude-plugin" / "plugin.json"))
            except FileNotFoundError:
                continue
            except (OSError, ValueError, RecursionError):
                return True
            if not isinstance(data, dict) or "skills" in data or "commands" in data:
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


def _install_root(config: Path, key: str, entry: dict) -> Path | None:
    install = entry.get("installPath")
    if isinstance(install, str) and install:
        return Path(install)
    if isinstance(entry.get("version"), str):
        name, _, market = key.partition("@")
        return config / "plugins" / "cache" / market / name / entry["version"]
    return None


def _read_manifest(scan: _Scan, config: Path) -> dict[str, tuple[Path, ...]] | None:
    """{plugin key: install roots}; None when missing (silent) or invalid (one finding)."""
    path = config / "plugins" / "installed_plugins.json"
    try:
        data = json.loads(_read_text(path))
    except FileNotFoundError:
        return None
    except (OSError, ValueError, RecursionError):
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
            root = _install_root(config, key, entry)
            if root is None or "\0" in str(root):
                scan.report(path)
                return None
            found.append(root)
        roots[key] = tuple(found)
    return roots


def _root_ok(scan: _Scan, root: Path) -> bool:
    try:
        if stat.S_ISDIR(root.stat().st_mode):
            return True
    except OSError:
        pass
    scan.report(root, skills=True)
    return False


def _plugin_servers(scan: _Scan, root: Path, plugin: str) -> tuple[set[str], bool]:
    """Normalized plugin server names from a plugin root, and whether the read was complete."""
    names: set[str] = set()
    complete = True
    for path, wrapped in ((root / ".mcp.json", True), (root / ".claude-plugin" / "plugin.json", False)):
        try:
            data = json.loads(_read_text(path))
        except (FileNotFoundError, NotADirectoryError):
            continue
        except (OSError, ValueError, RecursionError):
            scan.report(path)
            complete = False
            continue
        if not isinstance(data, dict):
            scan.report(path)
            complete = False
            continue
        if not wrapped and "mcpServers" not in data:
            continue
        servers = data.get("mcpServers", data)
        if not wrapped and isinstance(servers, (str, list)):
            complete = False  # a legal form that this audit does not follow
            continue
        if not isinstance(servers, dict):
            scan.report(path)
            complete = False
            continue
        for name, server in servers.items():
            if not isinstance(server, dict):
                scan.report(path)
                complete = False
                continue
            names.add(_normalize(f"plugin_{plugin}_{name}"))
    return names, complete


def _mcp_names(scan: _Scan, config: Path, project_dir: Path,
               plugins: dict[str, tuple[Path, ...]] | None) -> tuple[set[str], bool]:
    from checks_security import iter_mcp_sources

    names: set[str] = set()
    complete = True
    reported: list[Finding] = []
    try:
        for label, servers in iter_mcp_sources(config, project_dir, reported):
            if not label.startswith("plugin:"):
                names.update(_normalize(name) for name in servers)
    except OSError:
        scan.report(config / "plugins" / "cache")
        complete = False
    complete = complete and not reported
    for key, roots in (plugins or {}).items():
        plugin = key.partition("@")[0]
        for root in roots:
            found, ok = _plugin_servers(scan, root, plugin)
            names.update(found)
            complete = complete and ok
    seen = {(finding.title, finding.file) for finding in scan.problems}
    for finding in reported:
        if (finding.title, finding.file) not in seen:
            seen.add((finding.title, finding.file))
            scan.problems.append(replace(finding, audit="references"))
    return names, complete


def _skill_names(scan: _Scan, config: Path, project_dir: Path,
                 plugins: dict[str, tuple[Path, ...]] | None) -> set[str]:
    from frontmatter import fields

    names: set[str] = set()

    def add(plugin: str, kind: str, path: Path) -> None:
        if kind == "command":
            own = [path.stem]
            if path.parent.parent.name == "commands":
                own.append(f"{path.parent.name}:{path.stem}")
        else:
            text = scan.read(path, skills=True)
            if text is None:
                return
            own = [path.parent.name, fields(text).get("name")]
        for name in filter(None, own):
            names.add(name)
            if plugin:
                names.add(f"{plugin}:{name}")

    for root, synced in ((config, True), (project_dir / ".claude", False)):
        for kind, path in _markdown_files(scan, root, synced):
            add("", kind, path)
    for key, roots in (plugins or {}).items():
        for root in roots:
            for kind, path in _markdown_files(scan, root, False):
                add(key.partition("@")[0], kind, path)
    return names


def _inventory(scan: _Scan, config: Path, project_dir: Path) -> Env:
    plugins = _read_manifest(scan, config)
    names, mcp_ok = _mcp_names(scan, config, project_dir, plugins)
    checked = [_root_ok(scan, root) for roots in (plugins or {}).values() for root in roots]
    skills = _skill_names(scan, config, project_dir, plugins)
    return Env(config, project_dir, frozenset(names), plugins is not None and mcp_ok and all(checked),
               plugins, frozenset(skills), scan.skills_complete)


def _pointer_finding(pointer: Pointer, status: str, reason: str) -> Finding:
    from findings import Finding

    state = "dangling" if status == "dangling" else "could not verify"
    severity = _SEVERITY[pointer.kind] if status == "dangling" else "INFO"
    return Finding(severity, f"{state} {pointer.kind}: {pointer.target}",
                   reason, pointer.source, pointer.line, audit="references")


def run(config: Path, project_dir: Path) -> dict:
    from findings import SEVERITIES, to_dict

    config, project_dir = config.absolute(), project_dir.absolute()
    problems: list[Finding] = []
    scan = _Scan(problems)
    pointers = list(dict.fromkeys(_extract(scan, config, project_dir)))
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
