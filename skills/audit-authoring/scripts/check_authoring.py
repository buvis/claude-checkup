"""Deterministic authoring checks over personal and active plugin skills."""

from __future__ import annotations

import ast
import json
import os
import re
import shlex
import stat
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING

# Bootstrap the shared lib onto sys.path before it is imported (inside the
# functions below). Fail loud if it is missing.
_SCRIPTS = Path(__file__).resolve().parent
_LIB = _SCRIPTS.parents[2] / "lib"
if not _LIB.is_dir():
    sys.exit(f"claude-checkup: shared lib not found at {_LIB}")
if str(_LIB) not in sys.path:
    sys.path.insert(0, str(_LIB))

if TYPE_CHECKING:
    from findings import Finding

_FENCE = re.compile(r"(`{3,}|~{3,})(.*)")
_SPAN = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)")
_SKILL_DIR = "${CLAUDE_SKILL_DIR}/"
_PLUGIN_ROOT = "${CLAUDE_PLUGIN_ROOT}/"
_PREFIXES = (
    _SKILL_DIR,
    _PLUGIN_ROOT,
    "scripts/",
    "references/",
    "reference/",
    "assets/",
)
# A settings deny entry that blocks every use of one command word.
_BLANKET = re.compile(r"Bash\(([^\s:()*]+)(?::\*| \*|\*)\)")
# Escapes and quoted strings are consumed so that only a bare `#` is captured.
_COMMENT = re.compile(r"""\\.|'[^']*'|"(?:\\.|[^"\\])*"|((?<!\S)#)""")


def _body(skill_dir: Path) -> list[tuple[int, str]]:
    """Numbered SKILL.md lines after the frontmatter; [] if it cannot be read."""
    try:
        text = (skill_dir / "SKILL.md").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    lines = text.split("\n")
    start = 0
    if lines[0].rstrip() == "---":
        closers = (i for i, line in enumerate(lines) if i and line.rstrip() == "---")
        start = next(closers, -1) + 1
    return list(enumerate(lines[start:], start + 1))


def _scan(skill_dir: Path) -> Iterator[tuple[int, str | None, str]]:
    """Yield the code in a SKILL.md body as (line number, language, text).

    A fenced line carries its fence language ("" if none); an inline code span
    outside fences carries None.
    """
    fence = language = ""
    for number, line in _body(skill_dir):
        stripped = line.strip()
        if fence:
            if stripped.startswith(fence) and not stripped.strip(fence[0]):
                fence = ""
            else:
                yield number, language, line
            continue
        opened = _FENCE.match(stripped)
        if opened and not (opened[1][0] == "`" and "`" in opened[2]):
            fence = opened[1]
            language = (opened[2].split() or [""])[0].lower()
            continue
        for span in _SPAN.finditer(line):
            yield number, None, span[2]


def discover_skills(config: Path) -> list[tuple[Path, Path | None]]:
    """Skill dirs with their plugin root (None for a personal skill)."""
    from plugins import enumerate_plugins, read_installed_plugins

    found: list[tuple[Path, Path | None]] = [
        (skill.parent, None) for skill in sorted(config.glob("skills/*/SKILL.md"))
    ]
    cache = config / "plugins" / "cache"
    for info in enumerate_plugins(cache, read_installed_plugins(config)):
        if info.active_version is None:
            continue
        root = info.cache_dir / info.active_version
        found += [
            (skill.parent, root) for skill in sorted(root.glob("skills/*/SKILL.md"))
        ]
    return found


def _exists(path: Path) -> bool | None:
    """None when the filesystem cannot answer."""
    try:
        path.stat()
    except (FileNotFoundError, NotADirectoryError):
        return False
    except (OSError, ValueError):
        return None
    return True


def _path_word(word: str) -> str:
    """Drop surrounding punctuation, then a line number or anchor."""
    word = word.lstrip("\"'([{").rstrip("\"'.,;:)]}")
    return re.sub(r"(:\d+|#[^#]*)$", "", word)


def _target(word: str, skill_dir: Path, plugin_root: Path | None) -> Path | None:
    """Where a path word points; None if it is not a checkable path."""
    if not word.startswith(_PREFIXES):
        return None
    root: Path | None = skill_dir
    relative = word
    if word.startswith(_PLUGIN_ROOT):
        root, relative = plugin_root, word[len(_PLUGIN_ROOT) :]
    elif word.startswith(_SKILL_DIR):
        relative = word[len(_SKILL_DIR) :]
    if root is None or any(char in relative for char in "<*{"):
        return None
    # Plain concatenation: a leading slash in `relative` must not replace root.
    return Path(f"{root}/{relative}")


def dead_references(skill_dir: Path, plugin_root: Path | None) -> list[Finding]:
    """Paths the SKILL.md code names that do not exist, and a stray CHANGELOG."""
    from findings import Finding

    found: list[Finding] = []
    seen: set[tuple[str, int]] = set()
    for number, _, text in _scan(skill_dir):
        for word in map(_path_word, text.split()):
            target = _target(word, skill_dir, plugin_root)
            if target is None or (word, number) in seen:
                continue
            seen.add((word, number))
            if _exists(target) is False:
                found.append(
                    Finding(
                        severity="HIGH",
                        title=f"skill references missing path {word}",
                        fix="create the file or correct the path",
                        file=str(skill_dir / "SKILL.md"),
                        line=number,
                        audit="authoring",
                    )
                )
    changelog = skill_dir / "CHANGELOG.md"
    if _exists(changelog):
        found.append(
            Finding(
                severity="LOW",
                title="skill dir holds CHANGELOG.md",
                fix="move the history to the repo CHANGELOG and delete this file",
                file=str(changelog),
                audit="authoring",
            )
        )
    return found


def _run_target(word: str, skill_dir: Path, plugin_root: Path | None) -> Path | None:
    """The file an absolute or placeholder command word names; None if no match."""
    word = word.replace(_SKILL_DIR[:-1], str(skill_dir))
    if plugin_root is not None:
        word = word.replace(_PLUGIN_ROOT[:-1], str(plugin_root))
    word = os.path.expanduser(word)
    if "$" in word or not os.path.isabs(word):
        return None
    try:
        return Path(word).resolve()
    except (OSError, RuntimeError, ValueError):
        return None


def non_executable_scripts(
    skill_dir: Path, plugin_root: Path | None = None
) -> list[Finding]:
    """Scripts a fenced line runs by path that have no execute bit."""
    from findings import Finding

    words = {
        text.split()[0].strip("\"'")
        for _, language, text in _scan(skill_dir)
        if language is not None and text.strip()
    }
    targets = {_run_target(word, skill_dir, plugin_root) for word in words}
    found: list[Finding] = []
    for file in sorted((skill_dir / "scripts").rglob("*")):
        try:
            mode = file.stat().st_mode
        except OSError:
            continue
        if not stat.S_ISREG(mode) or mode & 0o111:
            continue
        rel = file.relative_to(skill_dir).as_posix()
        if words.isdisjoint((rel, f"./{rel}")) and file.resolve() not in targets:
            continue
        found.append(
            Finding(
                severity="LOW",
                title=f"script {rel} is run by path but is not executable",
                fix=f"chmod +x {shlex.quote(str(file))}",
                file=str(file),
                audit="authoring",
            )
        )
    return found


def _note(title: str, file: Path) -> Finding:
    from findings import Finding

    return Finding(severity="INFO", title=title, file=str(file), audit="authoring")


def _read_settings(config: Path) -> object:
    """Parsed settings.json: {} if it is missing, None if it cannot be read."""
    try:
        return json.loads((config / "settings.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, RecursionError):
        return None


def _settings_words(settings: object) -> list[str] | None:
    """Words the blanket deny rules block; None if the shape is wrong."""
    if not isinstance(settings, dict):
        return None
    permissions = settings.get("permissions", {})
    if not isinstance(permissions, dict):
        return None
    deny = permissions.get("deny", [])
    if not isinstance(deny, list):
        return None
    matches = (_BLANKET.fullmatch(rule) for rule in deny if isinstance(rule, str))
    return [match[1] for match in matches if match]


def _deny_table(hook: Path) -> tuple[list[str], bool]:
    """Literal keys of the hook's DENY dict, and whether that is all of it."""
    try:
        tree = ast.parse(hook.read_text(encoding="utf-8"))
    except (SyntaxError, ValueError, RecursionError, OSError):
        return [], False
    table = None
    for node in tree.body:
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, ast.AnnAssign):
            targets = [node.target]
        else:
            continue
        if any(isinstance(t, ast.Name) and t.id == "DENY" for t in targets):
            table = node.value
    if not isinstance(table, ast.Dict):
        return [], False
    words = [
        key.value
        for key in table.keys
        if isinstance(key, ast.Constant) and isinstance(key.value, str)
    ]
    return words, len(words) == len(table.keys)


def deny_words(config: Path) -> tuple[dict[str, str], list[Finding]]:
    """Command words that settings or aegis deny, each with its source, and notes."""
    from plugins import enumerate_plugins, read_installed_plugins

    notes: list[Finding] = []
    listed = _settings_words(_read_settings(config))
    if listed is None:
        title = "settings.json unreadable; its deny rules are not checked"
        notes.append(_note(title, config / "settings.json"))
    words = dict.fromkeys(listed or [], "settings")
    cache = config / "plugins" / "cache"
    for info in enumerate_plugins(cache, read_installed_plugins(config)):
        if info.name != "aegis" or info.active_version is None:
            continue
        hook = info.cache_dir / info.active_version / "hooks" / "prefer_tools.py"
        table, complete = _deny_table(hook)
        if not complete:
            title = "aegis deny table unreadable; only settings deny rules are checked"
            notes.append(_note(title, hook))
        for word in table:
            both = words.get(word, "aegis") != "aegis"
            words[word] = "settings and aegis" if both else "aegis"
    return words, notes


def _uncommented(line: str) -> str:
    """The line up to its shell comment, if it has one."""
    for match in _COMMENT.finditer(line):
        if match[1]:
            return line[: match.start()]
    return line


def _commands(skill_dir: Path) -> Iterator[tuple[int, str]]:
    """Logical lines of bash and sh fences, numbered by their first line."""
    start = last = 0
    joined = ""
    for number, language, line in _scan(skill_dir):
        if language not in ("bash", "sh"):
            continue
        # A gap in the numbering is a fence end: nothing joins across it.
        if joined and number != last + 1:
            yield start, joined
            joined = ""
        if not joined:
            start = number
        last = number
        text = _uncommented(line)
        if text.endswith("\\"):
            joined += text[:-1]
            continue
        yield start, joined + text
        joined = ""
    if joined:
        yield start, joined


def denied_instructions(skill_dir: Path, deny_words: dict[str, str]) -> list[Finding]:
    """Commands in shell fences whose first word is denied."""
    from findings import Finding

    found: list[Finding] = []
    for number, command in _commands(skill_dir):
        for segment in re.split(r"\|\||&&|\||;", command):
            word = next(iter(segment.split()), "")
            if word not in deny_words:
                continue
            source = deny_words[word]
            fix = "use a form the rule allows"
            if word in ("head", "tail") and "aegis" in source:
                fix += "; newer aegis allows head/tail after a pipe with no file operand"
            found.append(
                Finding(
                    severity="MEDIUM",
                    title=f"instruction runs {word}, denied by {source}",
                    fix=fix,
                    file=str(skill_dir / "SKILL.md"),
                    line=number,
                    audit="authoring",
                )
            )
    return found
